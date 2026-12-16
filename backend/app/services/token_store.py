"""Refresh-token allowlist in Redis, with rotation and reuse detection.

Each refresh token's jti is stored until it expires. Using a refresh token deletes
its jti and issues a new one. If a validly signed token arrives whose jti is gone,
it was already used (likely stolen), so every session for that user is revoked.
"""

from redis.asyncio import Redis


def _key(jti: str) -> str:
    return f"refresh:{jti}"


def _user_key(user_id: int) -> str:
    return f"user_refresh:{user_id}"


async def save(redis: Redis, user_id: int, jti: str, ttl_seconds: int) -> None:
    async with redis.pipeline(transaction=True) as pipe:
        pipe.set(_key(jti), user_id, ex=ttl_seconds)
        pipe.sadd(_user_key(user_id), jti)
        pipe.expire(_user_key(user_id), ttl_seconds)
        await pipe.execute()


async def consume(redis: Redis, user_id: int, jti: str) -> bool:
    """Atomically take the token. True only the first time it is used."""
    stored = await redis.getdel(_key(jti))
    await redis.srem(_user_key(user_id), jti)
    return stored is not None and int(stored) == user_id


async def revoke(redis: Redis, user_id: int, jti: str) -> None:
    await redis.delete(_key(jti))
    await redis.srem(_user_key(user_id), jti)


async def revoke_all(redis: Redis, user_id: int) -> None:
    jtis = await redis.smembers(_user_key(user_id))
    if jtis:
        await redis.delete(*[_key(j) for j in jtis])
    await redis.delete(_user_key(user_id))
