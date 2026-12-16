"""RAG question service.

Flow for "give me a question":
1. Pool first: an active stored question in this category/difficulty the user has
   never been shown or attempted. Cheap and instant.
2. Otherwise generate: retrieve related notes (pgvector) and similar questions, add
   optional web results, ask the model for a new question, then reject it if its
   embedding is too close to any stored question (cosine similarity >= threshold)
   and try again, up to MAX_GENERATION_RETRIES.

The new question is embedded before it is saved (the embedding is needed for the
duplicate check anyway), so no background embedding job is required.
"""

import logging
import random
from collections.abc import Sequence

from redis.asyncio import Redis
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.topics import TOPICS, canonical_topic
from app.models.attempt import Attempt
from app.models.question import Category, Document, Question
from app.schemas.ai import GeneratedQuestion
from app.services.ai_service import AIProvider, AIServiceError, embed_cached
from app.services.prompts import build_generation_prompt, generation_system_prompt
from app.services.web_search_service import WebResult, WebSearchService, interview_query

logger = logging.getLogger(__name__)

SERVED_TTL_SEC = 60 * 60 * 24 * 90  # remember questions shown (not just answered) for 90 days
MAX_AVOID = 40  # past questions sent to the model as "do not repeat"
CONTEXT_CHUNKS = 5
MIN_CONTEXT_SIMILARITY = 0.25  # don't feed unrelated notes into the prompt
WEAK_SCORE_THRESHOLD = 7.0


class CategoryNotFoundError(Exception):
    pass


class DuplicateQuestionError(AIServiceError):
    """Every generated candidate was too similar to an existing question."""


async def max_similarity(
    db: AsyncSession, vec: Sequence[float], category_id: int
) -> tuple[float, str | None]:
    """Highest cosine similarity between `vec` and any stored question in the category."""
    dist = Question.embedding.cosine_distance(vec)
    row = (
        await db.execute(
            select(Question.text, dist.label("distance"))
            .where(
                Question.category_id == category_id,
                Question.embedding.is_not(None),
                Question.owner_user_id.is_(None),
            )
            .order_by(dist)
            .limit(1)
        )
    ).first()
    if row is None:
        return 0.0, None
    return 1.0 - float(row.distance), row.text


def tag_for(topic: str) -> str:
    return "-".join(topic.lower().split())


class RagService:
    def __init__(
        self, db: AsyncSession, redis: Redis, ai: AIProvider, web: WebSearchService
    ) -> None:
        self.db = db
        self.redis = redis
        self.ai = ai
        self.web = web
        self.settings = get_settings()

    # ---------- basics ----------

    async def embed(self, texts: list[str]) -> list[list[float]]:
        return await embed_cached(self.redis, self.ai, texts)

    async def get_category(self, slug: str, *, listed_only: bool = True) -> Category:
        """A category by slug. Internal ones (mixed stack, resume) only with listed_only=False."""
        category = await self.db.scalar(select(Category).where(Category.slug == slug))
        if category is None or (listed_only and not category.is_listed):
            raise CategoryNotFoundError(slug)
        return category

    # ---------- what the user has already seen ----------

    def _served_key(self, user_id: int) -> str:
        return f"served:{user_id}"

    async def mark_served(self, user_id: int, question_id: int) -> None:
        key = self._served_key(user_id)
        await self.redis.sadd(key, question_id)
        await self.redis.expire(key, SERVED_TTL_SEC)

    async def seen_question_ids(self, user_id: int) -> set[int]:
        attempted = await self.db.scalars(
            select(Attempt.question_id).where(Attempt.user_id == user_id).distinct()
        )
        served = await self.redis.smembers(self._served_key(user_id))
        return set(attempted.all()) | {int(x) for x in served}

    async def _texts_for(self, ids: set[int], category_id: int) -> list[str]:
        if not ids:
            return []
        rows = await self.db.scalars(
            select(Question.text)
            .where(Question.id.in_(ids), Question.category_id == category_id)
            .order_by(Question.id.desc())
            .limit(MAX_AVOID)
        )
        return list(rows.all())

    # ---------- topic choice ----------

    async def weak_topics(self, user_id: int, category_id: int, limit: int = 3) -> list[str]:
        avg = func.avg(Attempt.score)
        rows = await self.db.execute(
            select(Question.topic, avg.label("avg_score"))
            .join(Attempt, Attempt.question_id == Question.id)
            .where(
                Attempt.user_id == user_id,
                Question.category_id == category_id,
                Attempt.score.is_not(None),
            )
            .group_by(Question.topic)
            .order_by(avg)
            .limit(limit)
        )
        return [r.topic for r in rows if float(r.avg_score) < WEAK_SCORE_THRESHOLD]

    async def pick_topic(self, user_id: int, category: Category, requested: str | None) -> str:
        if requested and requested.strip():
            return canonical_topic(category.slug, requested)
        weak = await self.weak_topics(user_id, category.id)
        # Mostly practise weak topics, but keep some variety.
        if weak and random.random() < 0.6:
            return random.choice(weak)
        options = TOPICS.get(category.slug)
        if not options:
            rows = await self.db.scalars(
                select(Question.topic).where(Question.category_id == category.id).distinct()
            )
            options = list(rows.all())
        return random.choice(options) if options else category.name

    # ---------- pool ----------

    async def pick_unseen(
        self, user_id: int, category: Category, difficulty: str, topic: str | None = None
    ) -> Question | None:
        seen = await self.seen_question_ids(user_id)
        stmt = select(Question).where(
            Question.category_id == category.id,
            Question.difficulty == difficulty,
            Question.is_active.is_(True),
            Question.owner_user_id.is_(None),
        )
        if seen:
            stmt = stmt.where(Question.id.not_in(seen))
        if topic and topic.strip():
            stmt = stmt.where(
                func.lower(Question.topic) == canonical_topic(category.slug, topic).lower()
            )
        question = await self.db.scalar(stmt.order_by(func.random()).limit(1))
        if question is not None:
            await self.mark_served(user_id, question.id)
        return question

    # ---------- retrieval ----------

    async def retrieve_context(self, query_vec: Sequence[float], k: int = CONTEXT_CHUNKS) -> list[str]:
        dist = Document.embedding.cosine_distance(query_vec)
        rows = await self.db.execute(
            select(Document.content, dist.label("distance"))
            .where(Document.embedding.is_not(None))
            .order_by(dist)
            .limit(k)
        )
        return [r.content for r in rows if 1.0 - float(r.distance) >= MIN_CONTEXT_SIMILARITY]

    async def similar_question_texts(
        self, query_vec: Sequence[float], category_id: int, k: int = 5
    ) -> list[str]:
        dist = Question.embedding.cosine_distance(query_vec)
        rows = await self.db.scalars(
            select(Question.text)
            .where(
                Question.category_id == category_id,
                Question.embedding.is_not(None),
                Question.owner_user_id.is_(None),
            )
            .order_by(dist)
            .limit(k)
        )
        return list(rows.all())

    # ---------- generation ----------

    async def generate_question(
        self,
        user_id: int,
        category: Category,
        difficulty: str,
        topic: str | None = None,
        use_web_search: bool = False,
    ) -> Question:
        topic = await self.pick_topic(user_id, category, topic)
        seen = await self.seen_question_ids(user_id)
        avoid = await self._texts_for(seen, category.id)

        [query_vec] = await self.embed([f"{category.name} {topic} {difficulty} interview question"])
        context = await self.retrieve_context(query_vec)
        # Stored questions nearest to this topic: the model must not repeat these either.
        avoid += [t for t in await self.similar_question_texts(query_vec, category.id) if t not in avoid]

        web: list[WebResult] = []
        if use_web_search:
            web = await self.web.search(interview_query(topic, category.name))

        system = generation_system_prompt(category.name, topic, difficulty)
        threshold = self.settings.DEDUP_SIMILARITY_THRESHOLD

        for attempt in range(1, self.settings.MAX_GENERATION_RETRIES + 1):
            user_prompt = build_generation_prompt(avoid[-MAX_AVOID:], context, web)
            generated = await self.ai.chat_json(system, user_prompt, GeneratedQuestion, temperature=0.9)

            [vec] = await self.embed([generated.question])
            similarity, closest = await max_similarity(self.db, vec, category.id)
            if similarity >= threshold:
                logger.info(
                    "Rejected duplicate (attempt %d, sim=%.3f): %r ~ %r",
                    attempt, similarity, generated.question, closest,
                )
                avoid.append(generated.question)
                continue

            question = Question(
                category_id=category.id,
                difficulty=difficulty,
                topic=topic[:100],
                text=generated.question,
                reference_answer=generated.reference_answer,
                rubric_points=generated.rubric_points,
                expected_keywords=generated.expected_keywords,
                tags=[tag_for(topic)],
                estimated_time_sec=generated.estimated_time_sec,
                follow_up_question=generated.follow_up_question,
                embedding=vec,
                is_ai_generated=True,
                source="rag+web" if web else "rag",
            )
            self.db.add(question)
            try:
                await self.db.commit()
            except IntegrityError:  # exact duplicate text (unique index)
                await self.db.rollback()
                avoid.append(generated.question)
                continue
            await self.db.refresh(question)
            await self.mark_served(user_id, question.id)
            return question

        raise DuplicateQuestionError(
            f"No unique question after {self.settings.MAX_GENERATION_RETRIES} attempts "
            f"({category.slug}/{topic}/{difficulty})"
        )
