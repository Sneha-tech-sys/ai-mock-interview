from fastapi import APIRouter
from sqlalchemy import select

from app.core.deps import DbSession
from app.core.topics import TOPICS
from app.models.question import Category
from app.schemas.question import CategoryOut

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get("", response_model=list[CategoryOut])
async def list_categories(db: DbSession):
    listed = select(Category).where(Category.is_listed.is_(True))
    result = await db.scalars(listed.order_by(Category.sort_order, Category.id))
    return [
        CategoryOut(
            id=c.id, slug=c.slug, name=c.name, description=c.description,
            topics=TOPICS.get(c.slug, []),
        )
        for c in result.all()
    ]
