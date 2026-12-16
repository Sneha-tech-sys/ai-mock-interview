from datetime import datetime

from pydantic import BaseModel


class TopicStat(BaseModel):
    category: str
    category_name: str
    topic: str
    attempts: int
    avg_score: float
    last_attempt_at: datetime


class GroupStat(BaseModel):
    key: str
    label: str
    attempts: int
    avg_score: float


class WeekStat(BaseModel):
    week_start: datetime
    attempts: int
    avg_score: float


class AnalyticsOut(BaseModel):
    total_attempts: int
    avg_score: float | None
    avg_communication: float | None
    attempts_last_7_days: int
    mock_interviews_completed: int
    by_category: list[GroupStat]
    by_difficulty: list[GroupStat]
    by_topic: list[TopicStat]
    weekly: list[WeekStat]
    weak_topics: list[TopicStat]
    strong_topics: list[TopicStat]
