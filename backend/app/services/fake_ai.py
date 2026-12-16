"""Offline AI provider for local development and demos (AI_PROVIDER=fake).

No network calls and no API key. Behaviour is deterministic and simple, but every
code path works end to end:

- embed: hashed bag-of-words vectors, so texts sharing words are close (dedupe still works).
- chat_json: questions built from the topic in the prompt; answers graded by how many
  words of each rubric point appear in the answer.
- transcribe: returns a fixed sentence (it cannot hear audio).

Refuses to start when ENV=production.
"""

import hashlib
import math
import random
import re

from pydantic import BaseModel

from app.core.config import get_settings
from app.schemas.ai import AnswerEvaluation, ExtractedQuestions, GeneratedQuestion, RubricCheck
from app.schemas.job import JobProfile
from app.schemas.resume import ResumeProfile, ResumeProject
from app.services.ai_service import AIProvider, AIServiceError, T

_WORD = re.compile(r"[a-z0-9]+")
_STOP = {
    "the", "a", "an", "and", "or", "of", "to", "in", "on", "for", "is", "are", "it", "its", "with",
    "how", "what", "why", "when", "that", "this", "be", "as", "by", "you", "your", "can", "do",
}
_ANGLES = [
    ("Explain {t} in simple terms and give one real example.", "definition and a concrete example"),
    ("What problem does {t} solve, and what are its trade-offs?", "the problem, the solution, the trade-offs"),
    ("How would you debug a production issue related to {t}?", "symptoms, tools, root cause, fix"),
    ("Compare two common approaches to {t}. When would you pick each?", "both approaches, criteria, a recommendation"),
    ("What are the most common mistakes people make with {t}?", "mistakes, why they happen, how to avoid them"),
    ("Walk me through how {t} works under the hood.", "the main steps, the data involved, the edge cases"),
    ("Describe a time {t} mattered in a project you worked on.", "situation, action, result, lesson"),
    ("What are the performance costs of {t}?", "time and space costs, bottlenecks, measurements"),
]


def _words(text: str) -> list[str]:
    return [w for w in _WORD.findall(text.lower()) if w not in _STOP and len(w) > 1]


def _between(text: str, start: str, end: str) -> str:
    i = text.find(start)
    j = text.find(end, i + len(start))
    return text[i + len(start) : j].strip() if i != -1 and j != -1 else ""


class FakeAIProvider(AIProvider):
    embedding_id = "fake:hashed-bow"

    def __init__(self) -> None:
        self.dim = get_settings().EMBEDDING_DIM

    async def embed(self, texts: list[str]) -> list[list[float]]:
        out = []
        for text in texts:
            vec = [0.0] * self.dim
            for w in _words(text) or ["empty"]:
                h = int.from_bytes(hashlib.sha256(w.encode()).digest()[:8], "big")
                vec[h % self.dim] += 1.0 if (h >> 32) & 1 else -1.0
            norm = math.sqrt(sum(v * v for v in vec)) or 1.0
            out.append([v / norm for v in vec])
        return out

    async def transcribe(self, audio: bytes, filename: str) -> str:
        return (
            "Offline mode cannot hear audio, so this is a placeholder transcript. "
            "In this answer I would define the concept, explain how it works, give an example "
            "and discuss the trade-offs."
        )

    async def chat_json(self, system: str, user: str, schema: type[T], temperature: float = 0.2) -> T:
        if schema is GeneratedQuestion:
            return self._question(system, user)  # type: ignore[return-value]
        if schema is AnswerEvaluation:
            return self._evaluate(user)  # type: ignore[return-value]
        if schema is ResumeProfile:
            return self._profile(user)  # type: ignore[return-value]
        if schema is JobProfile:
            return self._job(user)  # type: ignore[return-value]
        if schema is ExtractedQuestions:
            return ExtractedQuestions(questions=[])  # type: ignore[return-value]
        raise AIServiceError(f"Offline AI mode can't produce {schema.__name__}")

    def _question(self, system: str, user: str) -> BaseModel:
        given = re.search(r"^Question: (.+)$", user, re.M)  # question collector: fill in details
        topic_match = re.search(r"interview question about (.+?)\.\n", system)
        topic = topic_match.group(1) if topic_match else "this topic"
        avoid = _between(user, "<avoid>", "</avoid>")
        angles = [a for a in _ANGLES if a[0].format(t=topic) not in avoid] or _ANGLES
        template, covers = random.choice(angles)
        question = given.group(1) if given else template.format(t=topic)
        points = [f"Covers {part.strip()} for {topic}" for part in covers.split(",")]
        return GeneratedQuestion(
            question=question,
            reference_answer=(
                f"A strong answer about {topic} covers {covers}. It starts with a short definition, "
                f"then explains how {topic} works step by step, gives a concrete example from a real "
                "system, and ends with the main trade-offs and when to choose an alternative."
            ),
            rubric_points=points,
            expected_keywords=_words(topic)[:5] or [topic],
            estimated_time_sec=120,
            follow_up_question=f"How would your answer change at ten times the scale for {topic}?",
        )

    def _evaluate(self, user: str) -> BaseModel:
        answer = _between(user, "<candidate_answer>", "</candidate_answer>")
        answer_words = set(_words(answer))
        rubric_block = _between(user, "Rubric points:\n", "\n\nExpected keywords")
        points = [re.sub(r"^\d+\.\s*", "", line).strip() for line in rubric_block.splitlines() if line.strip()]
        if rubric_block == "(none)":
            points = []

        coverage = []
        for p in points:
            pw = set(_words(p))
            hit = len(pw & answer_words) / len(pw) if pw else 0
            status = "covered" if hit >= 0.5 else "partial" if hit >= 0.2 else "missing"
            coverage.append(RubricCheck(point=p, status=status))

        n_words = len(answer.split())
        covered = sum(c.status == "covered" for c in coverage) + 0.5 * sum(c.status == "partial" for c in coverage)
        score = round(10 * covered / len(points)) if points else min(10, n_words // 15)
        missing = [c.point for c in coverage if c.status != "covered"]
        reference = _between(user, "Reference answer: ", "\n\nRubric points")
        return AnswerEvaluation(
            rubric_coverage=coverage,
            incorrect_statements=[],
            score=max(0, min(10, score)),
            correct_answer=reference or "A complete answer defines the idea, explains it and gives an example.",
            simple_explanation=(
                "Offline grading: this score counts how many of the interviewer's key points your answer "
                "mentions. Add the missing points below, in your own words, to score higher."
            ),
            missing_points=missing[:5],
            improved_answer=(
                (answer.strip() + " " if n_words >= 5 else "")
                + "To make it complete: "
                + (reference or "define the idea, explain how it works and give an example.")
            ),
            improvement_tips=[
                "Start with a one-sentence definition.",
                "Give a concrete example from a project.",
                "Finish with a trade-off or limitation.",
            ],
            communication_score=7 if 40 <= n_words <= 250 else 5,
            confidence_level="medium" if n_words >= 40 else "low",
        )

    def _profile(self, user: str) -> BaseModel:
        """Spot known technology names in the resume; lines starting with "Project" become projects."""
        from app.core.topics import TOPICS

        text = _between(user, "<resume>", "</resume>")
        found = {c: [t for t in topics if _mentions(text, t)] for c, topics in TOPICS.items() if c != "hr"}
        projects = []
        for line in text.splitlines():
            m = re.match(r"\s*project\s*[:\-]\s*(.+)", line, re.I)
            if m:
                name, _, desc = m.group(1).partition(" - ")
                stack = [t for ts in found.values() for t in ts if _mentions(line, t)]
                projects.append(ResumeProject(name=name.strip()[:120], description=desc.strip()[:600], stack=stack))
        return ResumeProfile(
            summary="Offline profile: technologies were matched by name; connect OpenAI for a full reading.",
            level="junior",
            languages=found.get("languages", []),
            frontend=found.get("frontend", []),
            backend=found.get("backend", []),
            databases=found.get("databases", []),
            devops=found.get("devops", []),
            projects=projects[:10],
        )

    def _job(self, user: str) -> BaseModel:
        """Known technology names in the posting; "preferred"/"plus"/"bonus" lines are nice-to-have."""
        from app.core.topics import TOPICS

        text = _between(user, "<job>", "</job>")
        must, nice = [], []
        for line in text.splitlines():
            bonus = re.search(r"prefer|plus|bonus|nice to have", line, re.I)
            for c, topics in TOPICS.items():
                if c == "hr":
                    continue
                for t in topics:
                    if _mentions(line, t) and t not in must and t not in nice:
                        (nice if bonus else must).append(t)
        years = re.search(r"(\d+)\+?\s*years", text, re.I)
        n = int(years.group(1)) if years else 0
        seniority = "senior" if n >= 5 else "mid" if n >= 2 else "junior"
        first = next((ln.strip() for ln in text.splitlines() if ln.strip()), "Software Engineer")
        return JobProfile(title=first[:120], seniority=seniority, must_have=must[:25], nice_to_have=nice[:25])


def _mentions(text: str, name: str) -> bool:
    """Whole-name match: "Java" must not match "JavaScript", nor "Git" match "GitHub".

    Short names like "Go" are matched case-sensitively, so the verb "go" doesn't count.
    """
    flags = 0 if len(name) <= 2 else re.I
    return re.search(rf"(?<![\w.+#]){re.escape(name)}(?![\w+#])", text, flags) is not None
