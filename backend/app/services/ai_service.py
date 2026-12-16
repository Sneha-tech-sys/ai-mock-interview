"""Provider-agnostic AI layer.

Routers and services depend on `AIProvider`, never on the OpenAI SDK directly, so the
provider can be swapped by writing another subclass and changing `get_ai_provider`.
"""

import hashlib
import json
import logging
from abc import ABC, abstractmethod
from functools import lru_cache
from typing import TypeVar

from openai import AsyncOpenAI, OpenAIError
from pydantic import BaseModel, ValidationError
from redis.asyncio import Redis

from app.core.config import get_settings

T = TypeVar("T", bound=BaseModel)
logger = logging.getLogger(__name__)


class AIServiceError(Exception):
    """The AI provider failed or returned unusable output."""


class AIProvider(ABC):
    # Identifies the embedding space; part of the embedding cache key.
    embedding_id: str = "unknown"

    @abstractmethod
    async def chat_json(
        self, system: str, user: str, schema: type[T], temperature: float = 0.2
    ) -> T:
        """Return the model's reply parsed and validated as `schema`."""

    @abstractmethod
    async def embed(self, texts: list[str]) -> list[list[float]]:
        """Return one embedding per input text, in order."""

    @abstractmethod
    async def transcribe(self, audio: bytes, filename: str) -> str:
        """Speech-to-text."""


class OpenAIProvider(AIProvider):
    MAX_JSON_ATTEMPTS = 2

    def __init__(self) -> None:
        s = get_settings()
        if not s.OPENAI_API_KEY:
            raise AIServiceError("OPENAI_API_KEY is not set")
        self.client = AsyncOpenAI(
            api_key=s.OPENAI_API_KEY, base_url=s.OPENAI_BASE_URL or None, timeout=60, max_retries=2
        )
        self.chat_model = s.OPENAI_CHAT_MODEL
        self.embedding_model = s.OPENAI_EMBEDDING_MODEL
        self.embedding_id = f"openai:{s.OPENAI_EMBEDDING_MODEL}"
        self.transcribe_model = s.OPENAI_TRANSCRIBE_MODEL

    async def chat_json(
        self, system: str, user: str, schema: type[T], temperature: float = 0.2
    ) -> T:
        schema_hint = json.dumps(schema.model_json_schema())
        messages: list[dict[str, str]] = [
            {
                "role": "system",
                "content": f"{system}\n\nRespond with ONLY a JSON object matching this JSON Schema:\n{schema_hint}",
            },
            {"role": "user", "content": user},
        ]
        last_error: Exception | None = None
        for _ in range(self.MAX_JSON_ATTEMPTS):
            try:
                resp = await self.client.chat.completions.create(
                    model=self.chat_model,
                    messages=messages,
                    temperature=temperature,
                    response_format={"type": "json_object"},
                )
            except OpenAIError as exc:
                raise AIServiceError(f"Chat request failed: {exc}") from exc

            content = resp.choices[0].message.content or ""
            try:
                return schema.model_validate_json(content)
            except ValidationError as exc:
                # Show the model its mistake and ask once more.
                last_error = exc
                messages += [
                    {"role": "assistant", "content": content},
                    {
                        "role": "user",
                        "content": "That JSON did not match the schema: "
                        f"{exc.errors(include_url=False)}. Return corrected JSON only.",
                    },
                ]
        raise AIServiceError(f"Model returned invalid JSON: {last_error}")

    async def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        try:
            resp = await self.client.embeddings.create(model=self.embedding_model, input=texts)
        except OpenAIError as exc:
            raise AIServiceError(f"Embedding request failed: {exc}") from exc
        return [d.embedding for d in sorted(resp.data, key=lambda d: d.index)]

    async def transcribe(self, audio: bytes, filename: str) -> str:
        try:
            resp = await self.client.audio.transcriptions.create(
                model=self.transcribe_model, file=(filename, audio)
            )
        except OpenAIError as exc:
            raise AIServiceError(f"Transcription failed: {exc}") from exc
        return resp.text


@lru_cache
def get_ai_provider() -> AIProvider:
    s = get_settings()
    if s.AI_PROVIDER == "fake":
        if s.is_production and not s.ALLOW_OFFLINE_AI:
            raise AIServiceError("AI_PROVIDER=fake is for local development only")
        from app.services.fake_ai import FakeAIProvider  # local import: fake_ai imports this module

        logger.warning("AI_PROVIDER=fake: using the offline AI provider (no real grading)")
        return FakeAIProvider()
    return OpenAIProvider()


async def embed_cached(redis: Redis, provider: AIProvider, texts: list[str]) -> list[list[float]]:
    """Embed texts, reusing Redis-cached vectors for texts seen before."""
    s = get_settings()
    space = getattr(provider, "embedding_id", f"openai:{s.OPENAI_EMBEDDING_MODEL}")
    keys = [f"emb:{space}:{hashlib.sha256(t.encode()).hexdigest()}" for t in texts]
    cached = await redis.mget(keys) if keys else []
    result: list[list[float] | None] = [json.loads(c) if c else None for c in cached]

    missing = [i for i, v in enumerate(result) if v is None]
    if missing:
        fresh = await provider.embed([texts[i] for i in missing])
        async with redis.pipeline(transaction=False) as pipe:
            for i, vec in zip(missing, fresh, strict=True):
                result[i] = vec
                pipe.set(keys[i], json.dumps(vec), ex=s.EMBEDDING_CACHE_TTL_SEC)
            await pipe.execute()
    return [v for v in result if v is not None]
