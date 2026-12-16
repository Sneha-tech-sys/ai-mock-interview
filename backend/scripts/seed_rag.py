"""Seed the RAG store.

Run from the backend/ folder:
    python -m scripts.seed_rag                     # question bank + notes + embeddings
    python -m scripts.seed_rag --web               # ...and collect questions from the web
    python -m scripts.seed_rag --web --dry-run     # preview web questions, save nothing
    python -m scripts.seed_rag --web --categories hr --topics "Leadership,Teamwork" --per-topic 3

Steps:
1. Question bank: data/question_bank/*.json -> questions table (skips existing ones).
2. Notes: data/notes/*.md -> notes table, and 500-token chunks (50 overlap) -> documents.
3. Web (--web): Tavily search per topic -> extract + rewrite questions -> dedupe ->
   model-written answer keys -> questions table. Needs TAVILY_API_KEY + OPENAI_API_KEY.
4. Embeddings: every question/document without an embedding gets one. Needs OPENAI_API_KEY;
   skipped with a warning if it is missing (re-run later to fill them in).

Safe to run repeatedly.
"""

import argparse
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from redis.asyncio import Redis  # noqa: E402
from sqlalchemy import select  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncSession  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.core.topics import TOPICS  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.models.question import Category  # noqa: E402
from app.schemas.ingest import SeedFile  # noqa: E402
from app.services.ai_service import AIProvider, embed_cached, get_ai_provider  # noqa: E402
from app.services.ingest_service import (  # noqa: E402
    IngestError,
    embed_missing,
    ingest_document,
    ingest_question_bank,
    title_from_markdown,
    upsert_note,
)
from app.services.question_collector import CollectStats, collect_topic  # noqa: E402
from app.services.web_search_service import WebSearchService  # noqa: E402

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


async def seed_question_bank(db: AsyncSession, categories: dict[str, Category]) -> None:
    added = skipped = 0
    for path in sorted((DATA_DIR / "question_bank").glob("*.json")):
        seed = SeedFile.model_validate(json.loads(path.read_text(encoding="utf-8")))
        try:
            a, s = await ingest_question_bank(db, categories, seed, f"question_bank/{path.name}", None)
        except IngestError as exc:
            print(f"  ! {path.name}: {exc}, skipped")
            continue
        added, skipped = added + a, skipped + s
    await db.commit()
    print(f"Question bank: {added} added, {skipped} already present")


async def seed_notes(db: AsyncSession) -> None:
    files = sorted((DATA_DIR / "notes").glob("*.md"))
    total_chunks = 0
    for path in files:
        content = path.read_text(encoding="utf-8")
        title = title_from_markdown(content, path.stem.replace("-", " ").title())
        await upsert_note(db, path.stem, title, content)
        # Embeddings are filled in by the embed step below.
        total_chunks += await ingest_document(db, None, title, f"notes/{path.name}", path.stem, content)
    await db.commit()
    print(f"Notes: {len(files)} notes, {total_chunks} document chunks")


async def collect_from_web(
    db: AsyncSession,
    ai: AIProvider,
    web: WebSearchService,
    embed,
    categories: dict[str, Category],
    only_categories: list[str] | None,
    only_topics: list[str] | None,
    per_topic: int,
    dry_run: bool,
) -> None:
    stats = CollectStats()
    for slug, topics in TOPICS.items():
        if only_categories and slug not in only_categories:
            continue
        category = categories.get(slug)
        if category is None:
            continue
        wanted = topics
        if only_topics:
            lowered = {t.lower() for t in only_topics}
            wanted = [t for t in topics if t.lower() in lowered]
        for topic in wanted:
            print(f"[{slug}] {topic}")
            await collect_topic(db, ai, web, embed, category, topic, per_topic, dry_run, stats)
    verb = "would add" if dry_run else "added"
    print(
        f"Web: {stats.searches} searches, {stats.found} candidates, {verb} {stats.added}, "
        f"{stats.duplicates} duplicates skipped, {stats.failed} failed"
    )


async def connect_redis() -> Redis | None:
    try:
        redis = Redis.from_url(get_settings().REDIS_URL, decode_responses=True)
        await redis.ping()
        return redis
    except Exception as exc:
        print(f"(Redis unavailable, continuing without cache: {exc})")
        return None


async def run(args: argparse.Namespace) -> int:
    settings = get_settings()
    redis = await connect_redis()
    has_openai = bool(settings.OPENAI_API_KEY) or settings.AI_PROVIDER == "fake"

    if args.web and not (has_openai and settings.TAVILY_API_KEY):
        print("--web needs both OPENAI_API_KEY and TAVILY_API_KEY in .env")
        return 1

    ai = get_ai_provider() if has_openai else None

    async def embed(texts: list[str]) -> list[list[float]]:
        if redis is not None:
            return await embed_cached(redis, ai, texts)
        return await ai.embed(texts)

    try:
        async with SessionLocal() as db:
            categories = {c.slug: c for c in (await db.scalars(select(Category))).all()}
            if not categories:
                print("No categories found. Run `alembic upgrade head` first.")
                return 1

            if not args.skip_bank:
                await seed_question_bank(db, categories)
            if not args.skip_notes:
                await seed_notes(db)
            if args.web:
                await collect_from_web(
                    db, ai, WebSearchService(redis), embed, categories,
                    args.categories, args.topics, args.per_topic, args.dry_run,
                )
            if has_openai:
                counts = await embed_missing(db, embed)
                print("Embeddings: " + ", ".join(f"{n} {t}" for t, n in counts.items()))
            else:
                print("OPENAI_API_KEY not set: skipped embeddings. Re-run once it is set.")
    finally:
        if redis is not None:
            await redis.aclose()
        await engine.dispose()
    return 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    split = lambda s: [x.strip() for x in s.split(",") if x.strip()]  # noqa: E731
    p = argparse.ArgumentParser(description="Seed questions, notes and embeddings.")
    p.add_argument("--web", action="store_true", help="also collect questions from web search")
    p.add_argument("--dry-run", action="store_true", help="with --web: print, don't save")
    p.add_argument("--per-topic", type=int, default=5, help="max new web questions per topic")
    p.add_argument("--categories", type=split, help="comma-separated category slugs")
    p.add_argument("--topics", type=split, help="comma-separated topic names")
    p.add_argument("--skip-bank", action="store_true", help="skip data/question_bank")
    p.add_argument("--skip-notes", action="store_true", help="skip data/notes")
    return p.parse_args(argv)


if __name__ == "__main__":
    sys.exit(asyncio.run(run(parse_args())))
