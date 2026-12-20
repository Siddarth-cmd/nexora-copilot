from datetime import UTC, datetime
from difflib import SequenceMatcher

from app.services.career import skill_names

ALIASES = {"amazon web services": "aws", "google cloud platform": "gcp", "postgresql": "postgres"}


def key(v):
    return " ".join(str(v or "").casefold().split())


def compare(kind, data, rows, profile=None):
    candidate = None
    name = key(
        data.get("name") or data.get("company") or data.get("institution") or data.get("title")
    )
    for row in rows:
        if row.fact_type != kind or row.status == "archived":
            continue
        old = row.data
        if data == old:
            return "exact", row
        if kind == "skill":
            if name in skill_names(old):
                return "normalized", row
            if any(ALIASES.get(x, x) == ALIASES.get(name, name) for x in skill_names(old)):
                candidate = ("possible", row)
            continue
        prior = key(
            old.get("name") or old.get("company") or old.get("institution") or old.get("title")
        )
        if (
            (name and name == prior)
            or kind == "professional"
            or (
                kind == "education"
                and data.get("graduation_year")
                and old.get("graduation_year") != data["graduation_year"]
            )
        ):
            if {k: key(v) for k, v in data.items() if v} == {
                k: key(v) for k, v in old.items() if v
            }:
                return "normalized", row
            candidate = ("conflict", row)
        elif (
            name and prior and not candidate and SequenceMatcher(None, name, prior).ratio() >= 0.78
        ):
            candidate = ("possible", row)
    if candidate:
        return candidate
    if (
        profile
        and kind == "education"
        and profile.batch_year
        and data.get("graduation_year") not in (None, profile.batch_year)
    ):
        return "profile_conflict", None
    return "new", None


async def record(db, row, action, other=None):
    from sqlalchemy import update

    from app.db.models.student_data import ProfileFact

    events = [
        *(row.decisions or []),
        {
            "action": action,
            "revision": row.revision,
            "at": datetime.now(UTC).isoformat(),
            "related": str(other) if other else None,
        },
    ]

    await db.execute(
        update(ProfileFact)
        .where(ProfileFact.id == row.id, ProfileFact.student_id == row.student_id)
        .values(decisions=events)
    )
    await db.refresh(row)


def compatible(old, new):
    result = dict(old)
    for k, value in new.items():
        if value is None or value == []:
            continue
        if isinstance(value, list) and isinstance(old.get(k), list):
            result[k] = list(dict.fromkeys(old[k] + value))
        elif old.get(k) and key(old[k]) != key(value):
            raise ValueError("Conflicting fields")
        else:
            result[k] = value
    return result
