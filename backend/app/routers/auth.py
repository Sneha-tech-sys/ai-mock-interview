from typing import Annotated

from fastapi import APIRouter, Cookie, HTTPException, Response, status
from fastapi.concurrency import run_in_threadpool
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.config import get_settings
from app.core.deps import CurrentUser, DbSession, RedisDep
from app.core.security import (
    TokenError,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.models.user import User
from app.schemas.auth import LoginRequest, SignupRequest, TokenResponse, UserOut
from app.services import token_store

router = APIRouter(prefix="/auth", tags=["auth"])

REFRESH_COOKIE = "refresh_token"


def _cookie_kwargs() -> dict:
    return {
        "httponly": True,
        "secure": get_settings().COOKIE_SECURE,
        "samesite": "lax",
        "path": get_settings().COOKIE_PATH,  # sent only to the auth endpoints
    }


async def _issue_tokens(response: Response, user: User, redis: Redis) -> TokenResponse:
    access = create_access_token(user.id, user.role)
    refresh = create_refresh_token(user.id)
    await token_store.save(redis, user.id, refresh.jti, refresh.ttl_seconds)
    response.set_cookie(
        REFRESH_COOKIE, refresh.token, max_age=refresh.ttl_seconds, **_cookie_kwargs()
    )
    return TokenResponse(access_token=access.token, expires_in=access.ttl_seconds)


def _clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(REFRESH_COOKIE, **_cookie_kwargs())


@router.post("/signup", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def signup(body: SignupRequest, response: Response, db: DbSession, redis: RedisDep):
    if await db.scalar(select(User.id).where(User.email == body.email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")

    hashed = await run_in_threadpool(hash_password, body.password)  # bcrypt is CPU-bound
    user = User(email=body.email, hashed_password=hashed, full_name=body.full_name)
    db.add(user)
    try:
        await db.commit()
    except IntegrityError:  # lost a race with a concurrent signup
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered") from None
    await db.refresh(user)
    return await _issue_tokens(response, user, redis)


@router.post("/login", response_model=TokenResponse)
async def login(body: LoginRequest, response: Response, db: DbSession, redis: RedisDep):
    user = await db.scalar(select(User).where(User.email == body.email))
    ok = await run_in_threadpool(
        verify_password, body.password, user.hashed_password if user else None
    )
    if not ok or user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password")
    return await _issue_tokens(response, user, redis)


@router.post("/refresh", response_model=TokenResponse)
async def refresh(
    response: Response,
    db: DbSession,
    redis: RedisDep,
    refresh_token: Annotated[str | None, Cookie(alias=REFRESH_COOKIE)] = None,
):
    unauthorized = HTTPException(status.HTTP_401_UNAUTHORIZED, "Session expired")
    if not refresh_token:
        raise unauthorized
    try:
        payload = decode_token(refresh_token, "refresh")
    except TokenError:
        raise unauthorized from None

    user_id = int(payload["sub"])
    if not await token_store.consume(redis, user_id, payload["jti"]):
        # Valid signature but already used or revoked: possible theft, end all sessions.
        await token_store.revoke_all(redis, user_id)
        raise unauthorized

    user = await db.get(User, user_id)
    if user is None or not user.is_active:
        raise unauthorized
    return await _issue_tokens(response, user, redis)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    redis: RedisDep,
    refresh_token: Annotated[str | None, Cookie(alias=REFRESH_COOKIE)] = None,
):
    if refresh_token:
        try:
            payload = decode_token(refresh_token, "refresh")
            await token_store.revoke(redis, int(payload["sub"]), payload["jti"])
        except TokenError:
            pass
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    _clear_refresh_cookie(response)
    return response


@router.get("/me", response_model=UserOut)
async def me(user: CurrentUser):
    return user
