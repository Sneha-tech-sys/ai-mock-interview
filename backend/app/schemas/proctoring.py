from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

# Everything the browser can report. Keep in sync with frontend/src/proctoring/events.js.
ProctorEventType = Literal[
    "tab_hidden",            # switched tab or minimised the browser
    "window_blur",           # focus moved to another app/window (e.g. a chat or notes app)
    "fullscreen_exit",       # left the full-screen interview view
    "no_face",               # nobody in front of the camera
    "multiple_faces",        # more than one person in view
    "looking_away",          # head turned away from the screen for a while
    "excessive_movement",    # moving around / leaving the frame repeatedly
    "background_voice",      # speech picked up while the candidate wasn't answering
    "camera_off",            # camera track ended or was blocked mid-interview
    "mic_off",               # microphone track ended mid-interview
    "screen_share_stopped",  # required entire-screen share was stopped
    "screen_share_not_full", # shared a window/tab instead of the entire screen
    "multiple_monitors",     # a second display is connected
    "paste",                 # pasted text into the answer box
    "copy",                  # copied the question text
    "devtools_shortcut",     # pressed a developer-tools / view-source shortcut
]


class ProctorEventIn(BaseModel):
    type: ProctorEventType
    at: datetime | None = Field(default=None, description="Client time the event started")
    question_index: int | None = Field(default=None, ge=0, le=19)
    duration_ms: int | None = Field(default=None, ge=0, le=3_600_000)
    detail: str | None = Field(default=None, max_length=200)


class ProctorBatch(BaseModel):
    events: list[ProctorEventIn] = Field(min_length=1, max_length=50)


class ProctorBatchResult(BaseModel):
    accepted: int
    dropped: int


class IntegrityFlag(BaseModel):
    type: ProctorEventType
    count: int
    total_ms: int
    penalty: int
    label: str


class IntegritySummary(BaseModel):
    score: int = Field(ge=0, le=100, description="100 = no integrity concerns")
    level: Literal["clean", "review", "flagged"]
    total_events: int
    time_away_sec: int = Field(description="Time the interview tab was hidden or out of focus")
    flags: list[IntegrityFlag]
    note: str
