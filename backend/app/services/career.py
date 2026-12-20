"""Single read projection and serialization of student fact mutations."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, JsonValue, ValidationError
from sqlalchemy import text

from app.core.errors import AppError
from app.db.repositories.student_data import ProfileFactRepository
from app.schemas.career import RECORDS, Completeness, Details, Preferences
from app.schemas.profile import ProfileOut
from app.schemas.student_data import FactStatus, FactType, ProfileFactOut


def skill_names(data):
    if data.get("name"):
        return {str(data["name"]).strip().casefold()}
    return {
        v.strip().casefold()
        for values in data.values()
        if isinstance(values, list)
        for v in values
        if isinstance(v, str) and v.strip()
    }


async def lock_facts(db, uid):
    await db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"), {"key": str(uid)}
    )
    return await ProfileFactRepository(db).list_for_student(uid)


def checked_record(kind, data, rows, existing=None):
    if existing and existing.fact_type == "skill" and "name" not in existing.data:
        # Preserve the grouped shape of legacy resume skill snapshots.
        if (
            set(data) != set(existing.data)
            or not skill_names(data)
            or any(
                not isinstance(values, list)
                or len(values) > 100
                or any(
                    not isinstance(v, str) or not v.strip() or len(v) > 160 or "<" in v or ">" in v
                    for v in values
                )
                for values in data.values()
            )
        ):
            raise AppError(422, "VALIDATION_ERROR", "Invalid grouped skills.")
        result = data
    else:
        try:
            result = RECORDS[kind].model_validate(data).model_dump(mode="json", exclude_none=True)
        except ValidationError as error:
            first = error.errors(include_input=False)[0]
            field = str(first["loc"][0]) if first["loc"] else kind
            raise AppError(422, "VALIDATION_ERROR", f"Check {field}: {first['msg']}") from None
    if not result:
        raise AppError(422, "VALIDATION_ERROR", "Enter at least one value.")
    if kind == "skill":
        active = {
            str(row.id) for row in rows if row.fact_type == "project" and row.status == "confirmed"
        }
        if not set(result.get("projects", [])) <= active:
            raise AppError(422, "VALIDATION_ERROR", "Select your active projects.")
        if any(
            row is not existing
            and row.fact_type == "skill"
            and skill_names(result) & skill_names(row.data)
            for row in rows
        ):
            raise AppError(
                409, "DUPLICATE", "This skill is already in your profile or awaiting review."
            )
    return result


def progress(profile, counts):
    sections = [
        (
            "Personal and academic",
            profile.full_name
            and (profile.branch or profile.details.degree or profile.details.institution),
            "Add your name and degree, branch or college.",
        ),
        (
            "Career direction",
            profile.preferences.roles or profile.preferences.goals,
            "Add a target role or career goal.",
        ),
        ("Summary", profile.details.summary, "Write a short professional summary."),
        ("Skills", counts["skill"], "Add or confirm a skill."),
        (
            "Practical work",
            counts["project"] or counts["experience"],
            "Describe a course project or practical experience.",
        ),
    ]
    done = [name for name, value, _ in sections if value]
    return Completeness(
        percentage=20 * len(done),
        completed=done,
        incomplete=[name for name, value, _ in sections if not value],
        recommendations=[tip for _, value, tip in sections if not value],
    )


class CareerFact(BaseModel):
    id: UUID
    type: FactType
    revision: int
    status: FactStatus
    source: Literal["student","resume"]
    data: dict[str,JsonValue]
    resume_id: UUID | None


class CareerProfile(BaseModel):
    details: Details
    preferences: Preferences
    branch: str | None
    batch_year: int | None
    cgpa: str | None
    grading_scale: str
    backlogs: int | None
    eligible_locations: list[str]
    facts: list[CareerFact]
    counts: dict[str, int]
    completeness: Completeness


class Workspace(BaseModel):
    profile: ProfileOut
    facts: list[ProfileFactOut]
    counts: dict[str, int]
    completeness: Completeness


def workspace(profile, rows):
    profile = ProfileOut.model_validate(profile)
    facts = [ProfileFactOut.from_fact(r) for r in rows if r.status != "archived"]
    confirmed = [f for f in facts if f.status == "confirmed"]
    counts = {k: sum(f.type == k for f in confirmed) for k in RECORDS}
    counts["skill"] = len(
        {name for f in confirmed if f.type == "skill" for name in skill_names(f.data)}
    )
    return Workspace(
        profile=profile, facts=facts, counts=counts, completeness=progress(profile, counts)
    )


def career(view):
    p = view.profile
    active_projects = {
        str(f.id) for f in view.facts if f.type == "project" and f.status == "confirmed"
    }
    records = []
    for f in view.facts:
        data = f.data.copy()
        if f.type == "skill" and "projects" in data:
            data["projects"] = [x for x in data["projects"] if x in active_projects]
        records.append(
            CareerFact(
                id=f.id,
                type=f.type,
                revision=f.revision,
                status=f.status,
                source=f.source,
                data=data,
                resume_id=(f.source_ref or {}).get("resume_id"),
            )
        )
    return CareerProfile(
        details=p.details.model_copy(update={"phone": None}),
        preferences=p.preferences.model_copy(
            update={"compensation": None, "currency": None, "period": None}
        ),
        branch=p.branch,
        batch_year=p.batch_year,
        cgpa=str(p.cgpa) if p.cgpa is not None else None,
        grading_scale=str(p.grading_scale),
        backlogs=p.backlogs,
        eligible_locations=p.eligible_locations or [],
        facts=records,
        counts=view.counts,
        completeness=view.completeness,
    )
