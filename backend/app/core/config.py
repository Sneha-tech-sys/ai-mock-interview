from functools import lru_cache

from pydantic import Field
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

    # AI
    OPENAI_API_KEY: str = ""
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


@lru_cache
def get_settings() -> Settings:
    return Settings()
