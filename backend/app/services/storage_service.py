"""Optional Cloudinary storage for answer recordings (off unless STORE_AUDIO_RECORDINGS=true)."""

import io
import logging
import uuid
from urllib.parse import urlparse

import cloudinary
import cloudinary.uploader
from fastapi.concurrency import run_in_threadpool

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.models.attempt import Attempt

logger = logging.getLogger(__name__)
_configured = False


def audio_storage_enabled() -> bool:
    s = get_settings()
    return s.STORE_AUDIO_RECORDINGS and bool(s.CLOUDINARY_URL)


def _configure() -> None:
    global _configured
    if _configured:
        return
    # cloudinary://<api_key>:<api_secret>@<cloud_name>
    url = urlparse(get_settings().CLOUDINARY_URL)
    if url.scheme != "cloudinary" or not (url.hostname and url.username and url.password):
        raise ValueError("CLOUDINARY_URL must look like cloudinary://key:secret@cloud_name")
    cloudinary.config(
        cloud_name=url.hostname, api_key=url.username, api_secret=url.password, secure=True
    )
    _configured = True


def _upload(data: bytes, user_id: int) -> str:
    _configure()
    result = cloudinary.uploader.upload(
        io.BytesIO(data),
        resource_type="video",  # Cloudinary stores audio under "video"
        folder=f"interview-answers/{user_id}",
        public_id=uuid.uuid4().hex,  # unguessable URL
    )
    return result["secure_url"]


async def store_answer_audio(attempt_id: int, user_id: int, data: bytes) -> None:
    """Background task: upload the recording, then save its URL on the attempt."""
    try:
        url = await run_in_threadpool(_upload, data, user_id)
    except Exception as exc:  # storage is best-effort; the attempt is already saved
        logger.warning("Audio upload failed for attempt %s: %s", attempt_id, exc)
        return
    async with SessionLocal() as db:
        attempt = await db.get(Attempt, attempt_id)
        if attempt is not None:
            attempt.audio_url = url
            await db.commit()
