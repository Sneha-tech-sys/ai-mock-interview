"""Canonical topics per category.

Used to pick a topic when the user doesn't give one, to normalise user-typed topics
("python" -> "Python") so analytics group correctly, and by the web collector.
"""

TOPICS: dict[str, list[str]] = {
    "languages": ["Python", "JavaScript", "Java", "C++", "TypeScript", "Go"],
    "cs-fundamentals": [
        "Operating Systems",
        "DBMS",
        "Computer Networks",
        "Data Structures",
        "Algorithms",
        "OOP",
    ],
    "system-design": [
        "Scalability",
        "Caching",
        "Databases",
        "Load Balancing",
        "Message Queues",
        "Distributed Systems",
        "API Design",
    ],
    "frontend": ["React", "Redux", "Zustand", "Next.js", "HTML", "CSS", "Tailwind CSS", "Web Performance"],
    "backend": [
        "Node.js",
        "Express",
        "FastAPI",
        "Django",
        "Next.js API Routes",
        "REST APIs",
        "Authentication",
        "GraphQL",
    ],
    "databases": ["PostgreSQL", "SQLite", "MongoDB", "Redis", "SQL Queries", "Indexing", "ORMs"],
    "devops": [
        "Docker",
        "Kubernetes",
        "CI/CD",
        "Git",
        "Linux",
        "Cloud (AWS)",
        "Monitoring and Logging",
        "Nginx",
        "Production Readiness",
    ],
    "hr": [
        "Self Introduction",
        "Teamwork",
        "Conflict Resolution",
        "Leadership",
        "Failure and Learning",
        "Career Goals",
        "Time Management",
    ],
}


def canonical_topic(category_slug: str, topic: str) -> str:
    """Return the canonical spelling if the topic is known, else the trimmed input."""
    cleaned = " ".join(topic.split())
    for known in TOPICS.get(category_slug, []):
        if known.lower() == cleaned.lower():
            return known
    return cleaned
