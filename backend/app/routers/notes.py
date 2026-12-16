from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.core.deps import CurrentUser, DbSession
from app.models.note import Note
from app.schemas.ingest import NoteOut, NoteSummary

router = APIRouter(prefix="/notes", tags=["notes"])


@router.get("", response_model=list[NoteSummary])
async def list_notes(db: DbSession, _: CurrentUser):
    result = await db.scalars(select(Note).order_by(Note.title))
    return result.all()


@router.get("/{topic}", response_model=NoteOut)
async def get_note(topic: str, db: DbSession, _: CurrentUser):
    note = await db.scalar(select(Note).where(Note.topic == topic.lower()))
    if note is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Note not found")
    return note
