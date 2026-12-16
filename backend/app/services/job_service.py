"""Target a real job: read a job description, compare it with the resume, plan an interview.

The AI only *extracts* skills from the posting. The comparison with the resume is plain,
deterministic matching, so the match score is explainable and the same every time
(an LLM asked "how well do I match?" gives a different number on every call).
"""

import re

from app.core.topics import TOPICS
from app.schemas.job import JobMatch, JobProfile
from app.schemas.resume import ResumeProfile, StackPick
from app.services.ai_service import AIProvider
from app.services.prompts import job_profile_system_prompt, job_profile_user_prompt

MAX_PLAN = 20
# Common spellings that mean the same skill.
ALIASES = {
    "js": "javascript", "es6": "javascript", "ts": "typescript", "reactjs": "react", "react js": "react",
    "nodejs": "node js", "node": "node js", "expressjs": "express", "express js": "express",
    "nextjs": "next js", "postgres": "postgresql", "psql": "postgresql", "mongo": "mongodb",
    "k8s": "kubernetes", "golang": "go", "py": "python", "aws": "cloud aws", "amazon web services": "cloud aws",
    "ci cd": "ci cd", "cicd": "ci cd", "github actions": "ci cd", "tailwind": "tailwind css",
    "rest": "rest apis", "restful": "rest apis", "rest api": "rest apis", "sql": "sql queries",
    "oop": "oop", "object oriented programming": "oop", "dsa": "data structures",
}
SENIORITY_DIFFICULTY = {"intern": "easy", "junior": "easy", "mid": "medium", "senior": "hard", "lead": "hard"}
BEHAVIOURAL_TOPIC = StackPick(category="hr", topic="Teamwork")


# "PostgreSQL 16", "CI/CD pipelines", "REST API development" still mean the base skill.
_SAME_SKILL_SUFFIX = re.compile(r"^(v?\d[\d.x]*|pipelines?|apis?|framework|basics|fundamentals|development)$")


def norm(skill: str) -> str:
    s = skill.lower().replace(".js", "js").replace("c++", "cpp").replace("c#", "csharp")
    s = re.sub(r"[^a-z0-9#+]+", " ", s).strip()
    s = ALIASES.get(s, s)
    return ALIASES.get(s.replace(" ", ""), s)


def _same(a: str, b: str) -> bool:
    """Same skill after normalising, allowing a version or generic suffix on one side.
    "React Native" is NOT "React", and "Java" is NOT "JavaScript"."""
    if not a or not b:
        return False
    if a == b:
        return True
    short, long_ = sorted((a, b), key=len)
    if not long_.startswith(short + " "):
        return False
    return _SAME_SKILL_SUFFIX.match(long_[len(short):].strip()) is not None


_ALTERNATIVES = re.compile(r"\s*(?:/|\bor\b)\s*", re.I)


def alternatives(skill: str) -> list[str]:
    """ "PostgreSQL / MySQL" -> ["PostgreSQL", "MySQL"]: knowing any one is enough."""
    parts = [p for p in _ALTERNATIVES.split(skill) if p.strip()]
    # "CI/CD" is one skill, not two alternatives.
    return [skill] if len(parts) < 2 or all(len(p) <= 2 for p in parts) else parts


def resume_skills(profile: ResumeProfile) -> list[str]:
    skills = [*profile.languages, *profile.frontend, *profile.backend, *profile.databases,
              *profile.devops, *profile.other_skills]
    skills += [s for p in profile.projects for s in p.stack]
    return skills


def resume_evidence(profile: ResumeProfile) -> str:
    """Free text where skills are often only mentioned in passing ("built REST APIs")."""
    parts = [profile.summary]
    parts += [f"{p.name} {p.description}" for p in profile.projects]
    parts += [f"{e.role} {' '.join(e.highlights)}" for e in profile.experience]
    return f" {norm(' '.join(parts))} "


def _mentioned_in(skill_norm: str, evidence: str) -> bool:
    # Short names ("go", "c") would match ordinary words, so only lists count for them.
    if len(skill_norm) < 3:
        return False
    singular = skill_norm.removesuffix("s")
    return f" {skill_norm} " in evidence or f" {singular} " in evidence


def _topic_for(skill: str) -> StackPick | None:
    for alt in alternatives(skill):
        n = norm(alt)
        for category, topics in TOPICS.items():
            if category == "hr":
                continue
            for topic in topics:
                if _same(n, norm(topic)):
                    return StackPick(category=category, topic=topic)
    return None


def match_job(job: JobProfile, resume: ResumeProfile | None) -> JobMatch:
    """Pure: job profile (+ optional resume profile) -> match report and interview plan."""
    have = [norm(s) for s in resume_skills(resume)] if resume else []
    evidence = resume_evidence(resume) if resume else ""

    def has(skill: str) -> bool:
        return any(
            _same(norm(alt), h) or _mentioned_in(norm(alt), evidence)
            for alt in alternatives(skill) for h in have or [""]
        )

    must = list(dict.fromkeys(job.must_have))  # de-duplicate, keep order
    nice = [s for s in dict.fromkeys(job.nice_to_have) if s not in must]
    matched = [s for s in must + nice if has(s)] if resume else []
    missing_must = [s for s in must if not has(s)] if resume else list(must)
    missing_nice = [s for s in nice if not has(s)] if resume else list(nice)

    match_percent = None
    if resume:
        total = 2 * len(must) + len(nice)
        got = 2 * sum(has(s) for s in must) + sum(has(s) for s in nice)
        match_percent = round(100 * got / total) if total else None

    # Interview what they're missing first (the real risk), then what they claim to know.
    ordered = missing_must + [s for s in must if s not in missing_must] + missing_nice
    plan: list[StackPick] = []
    for skill in ordered:
        pick = _topic_for(skill)
        if pick and pick not in plan:
            plan.append(pick)
    if job.soft_skills or job.responsibilities:
        plan.append(BEHAVIOURAL_TOPIC)

    advice = []
    if resume and missing_must:
        advice.append(f"Required skills not on your resume: {', '.join(missing_must[:5])}. "
                      "Learn the basics and be ready to say how you'd pick them up.")
    elif not resume and must:
        advice.append(f"Make sure you can explain the core required skills: {', '.join(must[:5])}.")
    if matched:
        advice.append(f"Prepare a project story for {', '.join(matched[:3])}: "
                      "what you built, a trade-off, a problem you solved.")
    for r in job.responsibilities[:2]:
        advice.append(f"Expect a scenario question on: {r}")
    if not resume:
        advice.append("Upload your resume to see which of these skills you already cover.")

    return JobMatch(
        profile=job,
        has_resume=resume is not None,
        match_percent=match_percent,
        matched=matched,
        missing_must=missing_must,
        missing_nice=missing_nice,
        interview_plan=plan[:MAX_PLAN],
        suggested_difficulty=SENIORITY_DIFFICULTY[job.seniority],
        advice=advice[:5],
    )


async def extract_job_profile(ai: AIProvider, description: str) -> JobProfile:
    return await ai.chat_json(
        job_profile_system_prompt(), job_profile_user_prompt(description), JobProfile, temperature=0
    )
