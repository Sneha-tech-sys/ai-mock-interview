from fastapi import APIRouter

from app.core.deps import CurrentUser, DbSession
from app.schemas.review import ReviewPlan
from app.services.review_service import review_plan

router = APIRouter(prefix="/practice", tags=["practice"])


@router.get("/plan", response_model=ReviewPlan)
async def plan(user: CurrentUser, db: DbSession):
    """Spaced-repetition plan: topics due for review today (weakest first) and coming up next."""
    return await review_plan(db, user.id)
