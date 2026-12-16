"""Proctored mock interviews: store browser integrity events and score them.

Detection happens in the browser (camera, microphone, focus, full screen). The server
only keeps event metadata and turns it into an integrity score for the report. Signals
from a browser can be faked by a determined user, so the score is advisory: it flags
sessions for a human to review, it never fails someone on its own.
"""

import uuid

from fastapi import HTTPException, status
from redis.asyncio import Redis
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rate_limit import hit_window_limit
from app.models.proctor_event import ProctorEvent
from app.schemas.proctoring import IntegrityFlag, IntegritySummary, ProctorBatch, ProctorBatchResult

MAX_EVENTS_PER_SESSION = 500
BATCHES_PER_MINUTE = 30
COUNTER_TTL_SEC = 2 * 24 * 3600

# type -> (penalty per occurrence, max occurrences counted, label shown in the report)
WEIGHTS: dict[str, tuple[int, int, str]] = {
    "multiple_faces": (15, 3, "Another person was in view"),
    "screen_share_stopped": (10, 3, "Screen sharing was stopped"),
    "screen_share_not_full": (10, 1, "A window was shared instead of the entire screen"),
    "camera_off": (10, 3, "Camera turned off"),
    "tab_hidden": (8, 5, "Switched tab or minimised the browser"),
    "no_face": (8, 5, "No face in front of the camera"),
    "paste": (8, 5, "Pasted text into an answer"),
    "background_voice": (6, 5, "Voice heard while not answering"),
    "mic_off": (6, 3, "Microphone turned off"),
    "fullscreen_exit": (5, 5, "Left full screen"),
    "multiple_monitors": (5, 1, "Second display connected"),
    "window_blur": (4, 5, "Focus moved to another app"),
    "devtools_shortcut": (4, 3, "Developer-tools shortcut pressed"),
    "looking_away": (3, 5, "Looked away from the screen"),
    "excessive_movement": (2, 5, "Moved around a lot"),
    "copy": (2, 3, "Copied question text"),
}
AWAY_TYPES = ("tab_hidden", "window_blur")


def _counter_key(session_id: uuid.UUID) -> str:
    return f"proctor_events:{session_id}"


async def record_events(
    db: AsyncSession, redis: Redis, session_id: uuid.UUID, user_id: int, batch: ProctorBatch
) -> ProctorBatchResult:
    """Store a batch, up to MAX_EVENTS_PER_SESSION per session (the rest is dropped)."""
    await hit_window_limit(
        redis, f"proctor:{session_id}", BATCHES_PER_MINUTE, 60, "Too many proctoring updates. Slow down."
    )
    key = _counter_key(session_id)
    total = await redis.incrby(key, len(batch.events))
    if total == len(batch.events):
        await redis.expire(key, COUNTER_TTL_SEC)
    over = max(0, total - MAX_EVENTS_PER_SESSION)
    keep = batch.events[: max(0, len(batch.events) - over)]
    if over:
        await redis.decrby(key, len(batch.events) - len(keep))
    for e in keep:
        db.add(ProctorEvent(
            session_id=session_id, user_id=user_id, type=e.type, question_index=e.question_index,
            duration_ms=e.duration_ms, detail=e.detail, client_at=e.at,
        ))
    if keep:
        await db.commit()
    return ProctorBatchResult(accepted=len(keep), dropped=len(batch.events) - len(keep))


def build_integrity(counts: dict[str, tuple[int, int]]) -> IntegritySummary:
    """Pure: {type: (count, total_ms)} -> integrity summary. Repeats are capped per type,
    so one noisy detector can't sink the score on its own."""
    flags, penalty_total = [], 0
    for event_type, (count, total_ms) in counts.items():
        weight, cap, label = WEIGHTS.get(event_type, (1, 1, event_type))
        penalty = weight * min(count, cap)
        penalty_total += penalty
        flags.append(IntegrityFlag(type=event_type, count=count, total_ms=total_ms, penalty=penalty, label=label))
    flags.sort(key=lambda f: (-f.penalty, f.type))
    score = max(0, 100 - penalty_total)
    level = "clean" if score >= 85 else "review" if score >= 60 else "flagged"
    away_ms = sum(counts.get(t, (0, 0))[1] for t in AWAY_TYPES)
    notes = {
        "clean": "No meaningful integrity concerns.",
        "review": "Some signals worth a look. They can have innocent causes (a notification, poor lighting).",
        "flagged": "Several strong signals. A reviewer should check this interview before trusting the score.",
    }
    return IntegritySummary(
        score=score, level=level, total_events=sum(c for c, _ in counts.values()),
        time_away_sec=away_ms // 1000, flags=flags, note=notes[level],
    )


async def integrity_for(db: AsyncSession, session_id: uuid.UUID) -> IntegritySummary:
    rows = await db.execute(
        select(ProctorEvent.type, func.count(), func.coalesce(func.sum(ProctorEvent.duration_ms), 0))
        .where(ProctorEvent.session_id == session_id)
        .group_by(ProctorEvent.type)
    )
    return build_integrity({t: (int(c), int(ms)) for t, c, ms in rows.all()})


def require_proctored_in_progress(session) -> None:
    if not session.proctored:
        raise HTTPException(status.HTTP_409_CONFLICT, "This mock interview isn't proctored.")
    if session.status != "in_progress":
        raise HTTPException(status.HTTP_409_CONFLICT, "This mock interview has already finished.")

