"""Deterministic scoring helpers (no AI calls), easy to unit-test."""

import re
from collections.abc import Sequence

from app.schemas.ai import RubricCheck

DIFFICULTY_ORDER = ["easy", "medium", "hard"]
STATUS_POINTS = {"covered": 1.0, "partial": 0.5, "missing": 0.0}
MAX_ERROR_PENALTY = 3

# Single words are matched as whole words; phrases as exact phrases. "like" is left out
# because it is usually a real word, not a filler.
FILLER_WORDS = ["um", "umm", "uh", "uhh", "erm", "hmm", "you know", "basically", "actually",
                "sort of", "kind of", "i mean"]


def rubric_score(
    coverage: Sequence[RubricCheck], rubric_points: Sequence[str], incorrect_statements: Sequence[str]
) -> int | None:
    """Score 0-10 from rubric coverage, minus 1 per wrong claim (max 3).

    Returns None if the model did not grade every rubric point, so the caller can fall
    back to the model's own score.
    """
    if not rubric_points or len(coverage) != len(rubric_points):
        return None
    earned = sum(STATUS_POINTS[c.status] for c in coverage)
    score = round(10 * earned / len(rubric_points))
    score -= min(len(incorrect_statements), MAX_ERROR_PENALTY)
    return max(0, min(10, score))


def speech_stats(transcript: str, duration_sec: int | None) -> dict:
    text = transcript.lower()
    words = re.findall(r"[a-z0-9']+", text)
    fillers: dict[str, int] = {}
    for filler in FILLER_WORDS:
        n = len(re.findall(rf"\b{re.escape(filler)}\b", text))
        if n:
            fillers[filler] = n
    wpm = round(len(words) / (duration_sec / 60), 1) if duration_sec and duration_sec > 0 else None
    return {
        "word_count": len(words),
        "words_per_minute": wpm,
        "filler_words": fillers,
        "filler_count": sum(fillers.values()),
    }


def suggest_next_difficulty(current: str, recent_scores: Sequence[int]) -> str:
    """Move up after consistently strong answers, down after weak ones.

    `recent_scores` are the user's latest scores in this category, newest first,
    including the attempt just made.
    """
    window = list(recent_scores[:3])
    if not window:
        return current
    avg = sum(window) / len(window)
    i = DIFFICULTY_ORDER.index(current)
    if avg >= 8 and i < len(DIFFICULTY_ORDER) - 1:
        return DIFFICULTY_ORDER[i + 1]
    if avg <= 4 and i > 0:
        return DIFFICULTY_ORDER[i - 1]
    return current
