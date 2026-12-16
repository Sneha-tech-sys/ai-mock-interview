from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.question import Difficulty, QuestionOut


class ResumeProject(BaseModel):
    name: str = Field(max_length=120)
    description: str = Field(default="", max_length=600)
    stack: list[str] = Field(default_factory=list, max_length=20)


class ResumeExperience(BaseModel):
    role: str = Field(max_length=120)
    organisation: str = Field(default="", max_length=120)
    highlights: list[str] = Field(default_factory=list, max_length=6)


class ResumeProfile(BaseModel):
    """What the AI reads from a resume. No contact details are extracted."""

    summary: str = Field(default="", max_length=600)
    level: str = Field(default="junior", description="student, junior, mid or senior")
    languages: list[str] = Field(default_factory=list, max_length=20)
    frontend: list[str] = Field(default_factory=list, max_length=20)
    backend: list[str] = Field(default_factory=list, max_length=20)
    databases: list[str] = Field(default_factory=list, max_length=20)
    devops: list[str] = Field(default_factory=list, max_length=20)
    other_skills: list[str] = Field(default_factory=list, max_length=30)
    projects: list[ResumeProject] = Field(default_factory=list, max_length=10)
    experience: list[ResumeExperience] = Field(default_factory=list, max_length=10)


class StackPick(BaseModel):
    category: str
    topic: str


class ResumeOut(BaseModel):
    filename: str
    updated_at: datetime
    profile: ResumeProfile
    # Profile skills matched to the app's categories/topics, to preselect "My stack".
    suggested_stack: list[StackPick]


class ResumeQuestionRequest(BaseModel):
    difficulty: Difficulty = Difficulty.medium
    focus: str | None = Field(default=None, max_length=120, description="A project or skill; random if empty")


class ResumeQuestionServed(BaseModel):
    question: QuestionOut
    focus: str
