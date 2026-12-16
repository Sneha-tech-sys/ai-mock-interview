"""Answer submission: validate -> (transcribe) -> grade -> store. Shared by
POST /attempts/{question_id}/submit and POST /mock/{session_id}/answer."""

import uuid

from fastapi import BackgroundTasks, HTTPException, UploadFile, status
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.rate_limit import consume_daily_quota, refund_daily_quota
from app.models.attempt import Attempt
from app.models.question import Question
from app.models.user import User
from app.schemas.attempt import AttemptResult
from app.services import attempt_service
from app.services.ai_service import AIServiceError, get_ai_provider
from app.services.evaluation_service import evaluate_answer
from app.services.scoring import speech_stats, suggest_next_difficulty
from app.services.storage_service import audio_storage_enabled, store_answer_audio

EVAL_BUCKET = "eval"
MAX_TEXT_CHARS = 5000

# Formats Whisper accepts. MediaRecorder usually sends audio/webm (Chrome/Firefox) or audio/mp4 (Safari).
AUDIO_EXTENSIONS = {
    "audio/webm": "webm",
    "video/webm": "webm",
    "audio/ogg": "ogg",
    "audio/mpeg": "mp3",
    "audio/mp3": "mp3",
    "audio/mp4": "m4a",
    "audio/x-m4a": "m4a",
    "video/mp4": "mp4",
    "audio/wav": "wav",
    "audio/x-wav": "wav",
    "audio/wave": "wav",
    "audio/flac": "flac",
}


def audio_extension(upload: UploadFile) -> str:
    content_type = (upload.content_type or "").split(";")[0].strip().lower()
    ext = AUDIO_EXTENSIONS.get(content_type)
    if ext is None:
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            f"Unsupported audio type '{content_type}'. Use webm, ogg, mp3, m4a, wav or flac.",
        )
    return ext


async def read_limited(upload: UploadFile, max_bytes: int) -> bytes:
    data = await upload.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise HTTPException(413, f"Recording is larger than {max_bytes // (1024 * 1024)} MB.")
    if not data:
        raise HTTPException(422, "Audio file is empty.")
    return data


def build_result(attempt: Attempt, question: Question, remaining: int | None = None) -> AttemptResult:
    fb = attempt.feedback_json or {}
    return AttemptResult(
        attempt_id=attempt.id,
        question_id=question.id,
        question_text=question.text,
        answer_mode=attempt.answer_mode,
        user_answer=attempt.user_answer,
        transcript=attempt.transcript,
        audio_url=attempt.audio_url,
        score=attempt.score or 0,
        communication_score=attempt.communication_score or 0,
        confidence_level=fb.get("confidence_level", "medium"),
        rubric_coverage=fb.get("rubric_coverage", []),
        incorrect_statements=fb.get("incorrect_statements", []),
        correct_answer=fb.get("correct_answer", ""),
        simple_explanation=fb.get("simple_explanation", ""),
        missing_points=fb.get("missing_points", []),
        improvement_tips=fb.get("improvement_tips", []),
        improved_answer=fb.get("improved_answer", ""),
        corrections=fb.get("corrections", []),
        reference_answer=question.reference_answer,
        follow_up_question=question.follow_up_question,
        speech_stats=fb.get("speech_stats"),
        next_difficulty=fb.get("next_difficulty", question.difficulty),
        remaining_evals_today=remaining,
        created_at=attempt.created_at,
    )


async def submit_answer(
    *,
    db: AsyncSession,
    redis: Redis,
    background: BackgroundTasks,
    user: User,
    question_id: int,
    answer_text: str | None,
    audio: UploadFile | None,
    duration_sec: int | None,
    mock_session_id: uuid.UUID | None,
) -> AttemptResult:
    settings = get_settings()
    text = (answer_text or "").strip()
    if bool(text) == bool(audio):
        raise HTTPException(422, "Send exactly one of answer_text or audio.")

    question = await db.get(Question, question_id)
    if question is None or not question.is_active or not question.visible_to(user.id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question not found")
    if mock_session_id and not await attempt_service.valid_mock_session(
        db, mock_session_id, user.id, question_id
    ):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid or finished mock session")

    # Validate the upload before spending quota on it.
    audio_bytes, ext = None, None
    if audio is not None:
        ext = audio_extension(audio)
        audio_bytes = await read_limited(audio, settings.MAX_AUDIO_MB * 1024 * 1024)

    # Answers inside a mock interview are covered by the mock-session quota instead.
    charge = user.role != "admin" and mock_session_id is None
    remaining = None
    if charge:
        remaining = await consume_daily_quota(redis, user.id, EVAL_BUCKET, settings.FREE_TIER_DAILY_EVALS)

    ai = get_ai_provider()
    try:
        transcript = None
        if audio_bytes is not None:
            transcript = (await ai.transcribe(audio_bytes, f"answer.{ext}")).strip()
            if not transcript:
                raise HTTPException(422, "We couldn't hear any speech in the recording. Please try again.")
        answer = transcript if transcript is not None else text
        evaluation, score = await evaluate_answer(ai, question, answer, is_transcript=transcript is not None)
    except (AIServiceError, HTTPException):
        if charge:
            await refund_daily_quota(redis, user.id, EVAL_BUCKET)
        raise

    recent = await attempt_service.recent_scores(db, user.id, question.category_id, limit=2)
    feedback = evaluation.model_dump()
    feedback["model_score"] = evaluation.score
    feedback["next_difficulty"] = suggest_next_difficulty(question.difficulty, [score, *recent])
    feedback["speech_stats"] = speech_stats(transcript, duration_sec) if transcript else None

    attempt = Attempt(
        user_id=user.id,
        question_id=question.id,
        mock_session_id=mock_session_id,
        answer_mode="audio" if audio_bytes is not None else "text",
        user_answer=text or None,
        transcript=transcript,
        score=score,
        communication_score=evaluation.communication_score,
        feedback_json=feedback,
        duration_sec=duration_sec,
    )
    db.add(attempt)
    await db.commit()
    await db.refresh(attempt)

    if audio_bytes is not None and audio_storage_enabled():
        background.add_task(store_answer_audio, attempt.id, user.id, audio_bytes)

    return build_result(attempt, question, remaining)
