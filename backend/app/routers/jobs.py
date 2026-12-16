from fastapi import APIRouter
from sqlalchemy import select

from app.core.config import get_settings
from app.core.deps import CurrentUser, DbSession, RedisDep
from app.core.rate_limit import consume_daily_quota, refund_daily_quota
from app.models.resume import Resume
from app.schemas.job import JobAnalyzeRequest, JobMatch
from app.schemas.resume import ResumeProfile
from app.services import job_service
from app.services.ai_service import AIServiceError, get_ai_provider

router = APIRouter(prefix="/jobs", tags=["jobs"])
JOB_BUCKET = "job"


@router.post("/analyze", response_model=JobMatch)
async def analyze(body: JobAnalyzeRequest, user: CurrentUser, db: DbSession, redis: RedisDep):
    """Read a job posting, compare it with the user's resume and plan a targeted mock interview.

    The posting is not stored: only the result is returned.
    """
    resume = await db.scalar(select(Resume).where(Resume.user_id == user.id))
    resume_profile = ResumeProfile.model_validate(resume.profile_json) if resume else None
    await db.commit()  # free the DB connection during the AI call

    charge = user.role != "admin"
    if charge:
        await consume_daily_quota(redis, user.id, JOB_BUCKET, get_settings().FREE_TIER_DAILY_JOB_ANALYSES)
    try:
        job = await job_service.extract_job_profile(get_ai_provider(), body.description)
    except AIServiceError:
        if charge:
            await refund_daily_quota(redis, user.id, JOB_BUCKET)
        raise
    return job_service.match_job(job, resume_profile)
