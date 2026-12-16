"""Web search via the Tavily API, cached in Redis.

Web search is optional: if no key is set or the call fails, it returns no results
instead of failing the request.
"""

import hashlib
import json
import logging
from dataclasses import asdict, dataclass
from datetime import UTC, datetime

from redis.asyncio import Redis
from tavily import AsyncTavilyClient

from app.core.config import get_settings

logger = logging.getLogger(__name__)

MAX_SNIPPET_CHARS = 1500


@dataclass
class WebResult:
    title: str
    url: str
    content: str


def interview_query(topic: str, category_name: str) -> str:
    year = datetime.now(UTC).year
    return f"{topic} {category_name} interview questions {year}"


class WebSearchService:
    def __init__(self, redis: Redis | None = None) -> None:
        self.settings = get_settings()
        self.redis = redis
        self._client: AsyncTavilyClient | None = None

    @property
    def enabled(self) -> bool:
        return bool(self.settings.TAVILY_API_KEY)

    def _cache_key(self, query: str, max_results: int) -> str:
        digest = hashlib.sha256(f"{query.strip().lower()}|{max_results}".encode()).hexdigest()
        return f"websearch:{digest}"

    async def search(self, query: str, max_results: int | None = None) -> list[WebResult]:
        if not self.enabled:
            return []
        max_results = max_results or self.settings.WEB_SEARCH_MAX_RESULTS
        key = self._cache_key(query, max_results)

        if self.redis is not None:
            cached = await self.redis.get(key)
            if cached:
                return [WebResult(**r) for r in json.loads(cached)]

        if self._client is None:
            self._client = AsyncTavilyClient(api_key=self.settings.TAVILY_API_KEY)
        try:
            resp = await self._client.search(
                query, search_depth="basic", max_results=max_results, timeout=20
            )
        except Exception as exc:  # Tavily raises several error types; search is optional
            logger.warning("Web search failed for %r: %s", query, exc)
            return []

        results = [
            WebResult(
                title=(r.get("title") or "")[:300],
                url=r.get("url") or "",
                content=(r.get("content") or "")[:MAX_SNIPPET_CHARS],
            )
            for r in resp.get("results", [])
            if r.get("content")
        ]
        if self.redis is not None and results:
            await self.redis.set(
                key,
                json.dumps([asdict(r) for r in results]),
                ex=self.settings.WEB_SEARCH_CACHE_TTL_SEC,
            )
        return results
