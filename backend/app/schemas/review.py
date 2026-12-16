from datetime import datetime

from pydantic import BaseModel


class ReviewItem(BaseModel):
    category: str
    category_name: str
    topic: str
    attempts: int
    recent_avg: float
    last_score: int
    last_practised: datetime
    due_at: datetime
    interval_days: int
    overdue_days: int
    mastered: bool
    reason: str


class ReviewPlan(BaseModel):
    due: list[ReviewItem]  # weakest first, at most 8
    due_count: int
    upcoming: list[ReviewItem]
    topics_tracked: int
    mastered: int
    streak_days: int
    practised_today: bool
