from fastapi import APIRouter, File, HTTPException, Response, UploadFile, status
from sqlalchemy import select

from app.core.config import get_settings
from app.core.deps import CurrentUser, DbSession, RedisDep
from app.core.rate_limit import consume_daily_quota, refund_daily_quota
from app.models.resume import Resume
from app.schemas.question import QuestionOut
from app.schemas.resume import ResumeOut, ResumeQuestionRequest, ResumeQuestionServed
from app.services import resume_service
from app.services.ai_service import AIServiceError, embed_cached, get_ai_provider

router = APIRouter(prefix="/resume", tags=["resume"])


async def _own_resume(db: DbSession, user_id: int) -> Resume:
    resume = await db.scalar(select(Resume).where(Resume.user_id == user_id))
    if resume is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Upload your resume first.")
    return resume


@router.get("", response_model=ResumeOut)
async def get_resume(user: CurrentUser, db: DbSession):
    return resume_service.to_out(await _own_resume(db, user.id))


@router.post("", response_model=ResumeOut, status_code=status.HTTP_201_CREATED)
async def upload_resume(user: CurrentUser, db: DbSession, redis: RedisDep, file: UploadFile = File(...)):
    """Read a PDF/DOCX/TXT resume and build the profile. Replaces any previous resume."""
    settings = get_settings()
    max_bytes = settings.MAX_RESUME_MB * 1024 * 1024
    data = await file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise HTTPException(413, f"Resume must be under {settings.MAX_RESUME_MB} MB.")
    try:
        text = resume_service.extract_resume_text(file.filename or "", data)
    except resume_service.ResumeError as exc:
        raise HTTPException(422, str(exc)) from None

    charge = user.role != "admin"
    if charge:
        await consume_daily_quota(redis, user.id, "resume", settings.FREE_TIER_DAILY_RESUME_UPLOADS)
    try:
        profile = await resume_service.build_profile(get_ai_provider(), text)
    except AIServiceError:
        if charge:
            await refund_daily_quota(redis, user.id, "resume")
        raise
    resume = await resume_service.save_resume(db, user, file.filename or "resume", text, profile)
    return resume_service.to_out(resume)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
async def delete_resume(user: CurrentUser, db: DbSession):
    resume = await db.scalar(select(Resume).where(Resume.user_id == user.id))
    if resume is not None:
        await db.delete(resume)
        await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/question", response_model=ResumeQuestionServed, status_code=status.HTTP_201_CREATED)
async def resume_question(body: ResumeQuestionRequest, user: CurrentUser, db: DbSession, redis: RedisDep):
    """A new personal question about the user's own projects and skills."""
    resume = await _own_resume(db, user.id)
    settings = get_settings()
    charge = user.role != "admin"
    if charge:
        await consume_daily_quota(redis, user.id, "generate", settings.FREE_TIER_DAILY_GENERATIONS)
    ai = get_ai_provider()
    try:
        question, focus = await resume_service.generate_resume_question(
            db, ai, lambda texts: embed_cached(redis, ai, texts), user.id, resume, body.difficulty.value, body.focus
        )
    except AIServiceError:
        if charge:
            await refund_daily_quota(redis, user.id, "generate")
        raise
    return ResumeQuestionServed(question=QuestionOut.model_validate(question), focus=focus)
