from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.resume import StackPick


class JobProfile(BaseModel):
    """What the AI reads from a job description. Every field is validated."""

    title: str = Field(default="Software Engineer", max_length=120)
    seniority: Literal["intern", "junior", "mid", "senior", "lead"] = "junior"
    must_have: list[str] = Field(default_factory=list, max_length=25, description="Required technical skills")
    nice_to_have: list[str] = Field(default_factory=list, max_length=25, description="Preferred / bonus skills")
    responsibilities: list[str] = Field(default_factory=list, max_length=8)
    soft_skills: list[str] = Field(default_factory=list, max_length=8)


class JobAnalyzeRequest(BaseModel):
    description: str = Field(min_length=150, max_length=15_000, description="The job posting text")


class JobMatch(BaseModel):
    profile: JobProfile
    has_resume: bool
    # Weighted: required skills count double. None without a resume.
    match_percent: int | None = Field(default=None, ge=0, le=100)
    matched: list[str]
    missing_must: list[str]
    missing_nice: list[str]
    # Mock-interview plan for "stack" mode: missing required skills first.
    interview_plan: list[StackPick]
    suggested_difficulty: Literal["easy", "medium", "hard"]
    advice: list[str]
