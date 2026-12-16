from functools import lru_cache
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All configuration comes from environment variables / .env. No hardcoded keys."""

    # Reads backend/.env first, then the project-root .env (later file wins).
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    ENV: str = "development"
    APP_NAME: str = "AI Mock Interview API"

    # Database / cache
    DATABASE_URL: str
    REDIS_URL: str = "redis://localhost:6379/0"
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20
    # Set true behind a transaction-mode pooler (PgBouncer, Supabase/Neon poolers), which
    # can't keep server-side prepared statements between transactions.
    DB_POOLER_MODE: bool = False

    # Auth
    JWT_SECRET: str = Field(min_length=32)
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    COOKIE_SECURE: bool = False
    # Path the refresh cookie is scoped to. "/api/auth" when the API is served under /api
    # (the frontend Docker image proxies it there).
    COOKIE_PATH: str = "/auth"

    # CORS (comma-separated)
    CORS_ORIGINS: str = "http://localhost:5173"

    # AI. "fake" = offline provider for local development (refused when ENV=production).
    AI_PROVIDER: Literal["openai", "fake"] = "openai"
    # Explicit opt-in to run a public demo with the offline provider (no OpenAI key yet).
    ALLOW_OFFLINE_AI: bool = False
    OPENAI_API_KEY: str = ""
    # Any OpenAI-compatible API. For OpenRouter: https://openrouter.ai/api/v1 and model
    # names with a vendor prefix (openai/gpt-4o-mini). Empty = api.openai.com.
    OPENAI_BASE_URL: str = ""
    OPENAI_CHAT_MODEL: str = "gpt-4o-mini"
    OPENAI_EMBEDDING_MODEL: str = "text-embedding-3-small"
    OPENAI_TRANSCRIBE_MODEL: str = "whisper-1"
    EMBEDDING_DIM: int = 1536
    EMBEDDING_CACHE_TTL_SEC: int = 60 * 60 * 24 * 30

    # RAG / generation
    TAVILY_API_KEY: str = ""
    DEDUP_SIMILARITY_THRESHOLD: float = 0.9
    MAX_GENERATION_RETRIES: int = 3
    WEB_SEARCH_CACHE_TTL_SEC: int = 60 * 60 * 24
    WEB_SEARCH_MAX_RESULTS: int = 5

    # Limits
    FREE_TIER_DAILY_EVALS: int = 5
    FREE_TIER_DAILY_GENERATIONS: int = 20
    # Mock interviews per day; answers inside one don't use FREE_TIER_DAILY_EVALS.
    FREE_TIER_DAILY_MOCKS: int = 3
    # Resume uploads (each one is an AI call to build the profile).
    FREE_TIER_DAILY_RESUME_UPLOADS: int = 5
    # Job-description analyses per day (one AI call each).
    FREE_TIER_DAILY_JOB_ANALYSES: int = 10
    MAX_RESUME_MB: int = 5

    # Storage
    CLOUDINARY_URL: str = ""
    # Keep users' answer recordings in Cloudinary (off by default for privacy).
    STORE_AUDIO_RECORDINGS: bool = False
    MAX_AUDIO_MB: int = 25  # Whisper's upload limit

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.ENV.lower() == "production"

    @model_validator(mode="after")
    def _safe_in_production(self) -> "Settings":
        """Refuse to start production with settings that would be insecure."""
        if not self.is_production:
            return self
        problems = []
        if not self.COOKIE_SECURE:
            problems.append("COOKIE_SECURE must be true (refresh cookie over HTTPS only)")
        if self.AI_PROVIDER == "fake" and not self.ALLOW_OFFLINE_AI:
            problems.append("AI_PROVIDER=fake is for local development (set ALLOW_OFFLINE_AI=true for a demo)")
        if "change" in self.JWT_SECRET.lower() or len(set(self.JWT_SECRET)) < 10:
            problems.append("JWT_SECRET looks like a placeholder; generate a random one")
        if any(o == "*" or "localhost" in o for o in self.cors_origins):
            problems.append("CORS_ORIGINS must list your real site, not * or localhost")
        if problems:
            raise ValueError("Unsafe production settings: " + "; ".join(problems))
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
