"""Give an existing user the admin role.

Run from the backend/ folder:
    python -m scripts.make_admin you@example.com
"""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.db.session import SessionLocal, engine  # noqa: E402
from app.models.user import User  # noqa: E402


async def main(email: str) -> int:
    try:
        async with SessionLocal() as db:
            user = await db.scalar(select(User).where(User.email == email.strip().lower()))
            if user is None:
                print(f"No user with email {email}. Sign up first.")
                return 1
            user.role = "admin"
            await db.commit()
            print(f"{user.email} is now an admin.")
            return 0
    finally:
        await engine.dispose()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python -m scripts.make_admin <email>")
        sys.exit(2)
    sys.exit(asyncio.run(main(sys.argv[1])))
