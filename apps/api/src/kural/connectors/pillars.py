"""Pillar subreddit map and keyword expansion for research and radar."""

from __future__ import annotations

PILLAR_SUBREDDITS: dict[str, list[str]] = {
    "frontend": ["Frontend", "reactjs", "webdev", "javascript"],
    "backend": ["backend", "golang", "node", "django", "java"],
    "system_design": ["systemdesign", "ExperiencedDevs", "softwarearchitecture"],
    "dsa": ["leetcode", "algorithms", "cscareerquestions"],
    "ai_ml": ["MachineLearning", "LocalLLaMA", "artificial"],
    "infra": ["devops", "kubernetes", "aws", "selfhosted"],
    "databases": ["PostgreSQL", "Database", "dataengineering"],
}

PILLAR_KEYWORDS: dict[str, list[str]] = {
    "frontend": ["react", "css", "javascript", "frontend"],
    "backend": ["api", "golang", "backend", "django"],
    "system_design": ["system design", "architecture", "scalability"],
    "dsa": ["leetcode", "algorithms", "data structures"],
    "ai_ml": ["llm", "machine learning", "pytorch"],
    "infra": ["kubernetes", "devops", "aws"],
    "databases": ["postgres", "sql", "database"],
}

PILLAR_DEVTO_TAGS: dict[str, str] = {
    "frontend": "react",
    "backend": "backend",
    "system_design": "architecture",
    "dsa": "algorithms",
    "ai_ml": "ai",
    "infra": "devops",
    "databases": "database",
}

ALL_PILLARS = tuple(PILLAR_SUBREDDITS)


def subreddits_for(pillar: str | None) -> list[str]:
    if pillar and pillar in PILLAR_SUBREDDITS:
        return list(PILLAR_SUBREDDITS[pillar])
    names: list[str] = []
    for group in PILLAR_SUBREDDITS.values():
        names.extend(group)
    return names


def keywords_for(pillar: str | None) -> list[str]:
    if pillar and pillar in PILLAR_KEYWORDS:
        return list(PILLAR_KEYWORDS[pillar])
    return ["software engineering", "programming", "open source"]


def guess_pillar(text: str) -> str | None:
    lowered = text.lower()
    best: str | None = None
    hits = 0
    for pillar, words in PILLAR_KEYWORDS.items():
        count = sum(1 for word in words if word in lowered)
        if count > hits:
            hits = count
            best = pillar
    return best
