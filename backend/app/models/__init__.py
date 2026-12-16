# Import every model here so Alembic autogenerate sees all tables.
from app.models.attempt import Attempt
from app.models.mock_session import MockSession
from app.models.note import Note
from app.models.proctor_event import ProctorEvent
from app.models.question import Category, Document, Question
from app.models.resume import Resume
from app.models.user import User

__all__ = ["Attempt", "Category", "Document", "MockSession", "Note", "ProctorEvent", "Question", "Resume", "User"]
