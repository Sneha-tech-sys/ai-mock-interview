"""Collect real interview questions from the web into the question pool.

Search (Tavily) -> the model extracts and rewrites questions from the result snippets
-> near-duplicates are dropped with embeddings -> the model writes its own reference
answer and rubric -> saved with the source URL.

Only the question (rewritten) and the URL are taken from websites; answers are written
by the model, so third-party answer text is not copied into the database.
"""

import logging
import math
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.question import Category, Question
from app.schemas.ai import ExtractedQuestions, GeneratedQuestion
from app.services.ai_service import AIProvider, AIServiceError
from app.services.prompts import (
    details_system_prompt,
    extraction_system_prompt,
    web_results_block,
)
from app.services.rag_service import max_similarity, tag_for
from app.services.web_search_service import WebSearchService, interview_query

logger = logging.getLogger(__name__)

EmbedFn = Callable[[list[str]], Awaitable[list[list[float]]]]


@dataclass
class CollectStats:
    searches: int = 0
    found: int = 0
    added: int = 0
    duplicates: int = 0
    failed: int = 0


def cosine(a: Sequence[float], b: Sequence[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return dot / norm if norm else 0.0


async def collect_topic(
    db: AsyncSession,
    ai: AIProvider,
    web: WebSearchService,
    embed: EmbedFn,
    category: Category,
    topic: str,
    per_topic: int = 5,
    dry_run: bool = False,
    stats: CollectStats | None = None,
    log: Callable[[str], None] = print,
) -> CollectStats:
    stats = stats or CollectStats()
    threshold = get_settings().DEDUP_SIMILARITY_THRESHOLD

    results = await web.search(interview_query(topic, category.name))
    stats.searches += 1
    if not results:
        log(f"  no web results for {topic}")
        return stats

    max_candidates = per_topic * 2  # extra, because some will be duplicates
    extracted = await ai.chat_json(
        extraction_system_prompt(category.name, topic, max_candidates),
        web_results_block(results),
        ExtractedQuestions,
        temperature=0,
    )
    candidates = extracted.questions[:max_candidates]
    stats.found += len(candidates)
    if not candidates:
        return stats

    vectors = await embed([c.text for c in candidates])
    accepted: list[list[float]] = []
    added_here = 0

    for cand, vec in zip(candidates, vectors, strict=True):
        if added_here >= per_topic:
            break
        similarity, _ = await max_similarity(db, vec, category.id)
        if similarity >= threshold or any(cosine(vec, v) >= threshold for v in accepted):
            stats.duplicates += 1
            continue
        accepted.append(vec)

        source = results[cand.source_index].url if cand.source_index < len(results) else None
        if dry_run:
            log(f"  + [{cand.difficulty}] {cand.text}  <{source}>")
            stats.added += 1
            added_here += 1
            continue

        try:
            details = await ai.chat_json(
                details_system_prompt(category.name, topic, cand.difficulty),
                f"Question: {cand.text}",
                GeneratedQuestion,
                temperature=0.2,
            )
        except AIServiceError as exc:
            logger.warning("Answer key generation failed for %r: %s", cand.text, exc)
            stats.failed += 1
            continue

        db.add(
            Question(
                category_id=category.id,
                difficulty=cand.difficulty,
                topic=topic[:100],
                text=cand.text,
                reference_answer=details.reference_answer,
                rubric_points=details.rubric_points,
                expected_keywords=details.expected_keywords,
                tags=[tag_for(topic), "web"],
                estimated_time_sec=details.estimated_time_sec,
                follow_up_question=details.follow_up_question,
                embedding=vec,
                is_ai_generated=True,
                source=(source or "web")[:500],
            )
        )
        try:
            await db.commit()
        except IntegrityError:
            await db.rollback()
            stats.duplicates += 1
            continue
        log(f"  + [{cand.difficulty}] {cand.text}")
        stats.added += 1
        added_here += 1

    return stats
