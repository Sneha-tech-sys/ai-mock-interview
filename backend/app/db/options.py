from uuid import uuid4


def connect_args(pooler_mode: bool) -> dict:
    """asyncpg options. Behind a transaction pooler, statement names must be unique and
    unprepared statements must not be cached, or they collide across server sessions."""
    if not pooler_mode:
        return {}
    return {"statement_cache_size": 0, "prepared_statement_name_func": lambda: f"__stmt_{uuid4().hex}__"}
