"""Deterministic experience relevance and a conservative time lower bound."""

import re
from datetime import date

from app.ai.resume_intelligence.qualification import positive_excerpt

KINDS = {
    "professional": "Professional employment",
    "employment": "Professional employment",
    "professional employment": "Professional employment",
    "full-time": "Professional employment",
    "internship": "Internship",
    "intern": "Internship",
    "freelance": "Freelance",
    "research": "Research",
    "research experience": "Research",
}


def fact_category(fact):
    kind = str(fact["data"].get("kind") or "").strip().casefold()
    category = KINDS.get(kind)
    if category:
        return category
    role = str(fact["data"].get("position") or "")
    if re.search(r"\bintern(?:ship)?\b", role, re.IGNORECASE):
        return "Internship"
    return "Unclassified experience"


def experience_assessment(facts, job, duration_years):
    focus = job.get("experience_focus") or ""
    required_kind = job.get("experience_kind")
    expression = re.compile(r"(?<![\w+#])" + re.escape(focus) + r"(?![\w+#])", re.IGNORECASE)
    intervals = []
    undated = []
    references = []
    missing = []
    for fact in facts:
        if fact["type"] != "experience":
            continue
        data = fact["data"]
        category = fact_category(fact)
        if required_kind and required_kind != category:
            continue
        statements = [
            data.get("position"),
            *data.get("technologies", []),
            *data.get("responsibilities", []),
        ]
        excerpt = next(
            (
                value
                for value in statements
                if value and (not focus or expression.search(positive_excerpt(value)))
            ),
            None,
        )
        if focus and not excerpt:
            continue
        references.append(
            {
                "id": fact.get("id"),
                "revision": fact.get("revision"),
                "category": category,
                "excerpt": excerpt or data.get("company") or "",
            }
        )
        try:
            start = date.fromisoformat(data.get("start") or "")
            end = date.fromisoformat(data.get("end") or "")
        except ValueError:
            start = end = None
        if start and end and start <= end:
            intervals.append((start, end))
        else:
            years = duration_years(str(data.get("duration")))
            if years is not None:
                undated.append(years)
            missing.append(data.get("position") or "Experience entry")
    periods = []
    for start, end in sorted(intervals):
        if periods and start <= periods[-1][1]:
            periods[-1][1] = max(end, periods[-1][1])
        else:
            periods.append([start, end])
    years = max(
        sum((end - start).days for start, end in periods) / 365.2425, max(undated, default=0)
    )
    return {
        "years": years,
        "references": references,
        "missing_dates": missing,
        "kind": required_kind,
        "focus": focus or None,
    }
