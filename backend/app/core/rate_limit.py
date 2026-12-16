"""Per-user daily quotas stored in Redis.

slowapi limits by IP by default, which is wrong for logged-in users (shared NAT,
mobile IPs). This counts per user per UTC day instead.
"""

from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, status
from redis.asyncio import Redis


def _key(bucket: str, user_id: int) -> str:
    today = datetime.now(UTC).date().isoformat()
    return f"quota:{bucket}:{user_id}:{today}"


def _seconds_until_utc_midnight() -> int:
    now = datetime.now(UTC)
    tomorrow = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    return max(1, int((tomorrow - now).total_seconds()))


async def consume_daily_quota(redis: Redis, user_id: int, bucket: str, limit: int) -> int:
    """Use one unit of quota. Returns remaining units, or raises 429."""
    key = _key(bucket, user_id)
    count = await redis.incr(key)
    if count == 1:
        await redis.expire(key, 2 * 24 * 3600)
    if count > limit:
        await redis.decr(key)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Daily limit of {limit} reached for {bucket}. Resets at 00:00 UTC.",
            headers={"Retry-After": str(_seconds_until_utc_midnight())},
        )
    return limit - count


async def refund_daily_quota(redis: Redis, user_id: int, bucket: str) -> None:
    """Give a unit back when the AI call failed, so users aren't charged for errors."""
    key = _key(bucket, user_id)
    if int(await redis.get(key) or 0) > 0:
        await redis.decr(key)


async def hit_window_limit(redis: Redis, key: str, limit: int, window_sec: int, message: str) -> None:
    """Fixed-window counter for anonymous endpoints (login, signup). Raises 429 when over."""
    full_key = f"rl:{key}"
    count = await redis.incr(full_key)
    if count == 1:
        await redis.expire(full_key, window_sec)
    if count > limit:
        ttl = await redis.ttl(full_key)
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            message,
            headers={"Retry-After": str(max(1, ttl if ttl and ttl > 0 else window_sec))},
        )


async def clear_window_limit(redis: Redis, key: str) -> None:
    await redis.delete(f"rl:{key}")
