import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.core.config import get_settings
from app.core.deps import DbSession
from app.core.redis import close_redis, get_redis, init_redis
from app.db.session import engine
from app.routers import admin, attempts, auth, categories, mock, notes, questions
from app.services.ai_service import AIServiceError

settings = get_settings()
logger = logging.getLogger("app")


@asynccontextmanager
async def lifespan(_: FastAPI):
    await init_redis()
    yield
    await close_redis()
    await engine.dispose()


app = FastAPI(
    title=settings.APP_NAME,
    lifespan=lifespan,
    # Hide interactive docs in production.
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,  # needed for the refresh-token cookie
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(AIServiceError)
async def ai_error_handler(_: Request, exc: AIServiceError):
    # Log the provider error for us; don't leak its details to clients.
    logger.error("AI service error: %s", exc)
    return JSONResponse(
        status_code=503,
        content={"detail": "The AI service is temporarily unavailable. Please try again."},
    )


app.include_router(auth.router)
app.include_router(categories.router)
app.include_router(questions.router)
app.include_router(attempts.router)
app.include_router(mock.router)
app.include_router(notes.router)
app.include_router(admin.router)


@app.get("/health", tags=["health"])
async def health(db: DbSession):
    await db.execute(text("SELECT 1"))
    await get_redis().ping()
    return {"status": "ok"}
