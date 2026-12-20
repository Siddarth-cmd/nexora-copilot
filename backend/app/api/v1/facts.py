"""Student-owned profile facts and their immutable revision history."""

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Query, Response
from pydantic import BaseModel

from app.ai.resume_intelligence.qualification import legacy_candidate_supported
from app.api.deps import CurrentUser
from app.core.errors import AppError
from app.db.repositories.student_data import FactInUseError, ProfileFactRepository
from app.db.session import DbSession
from app.schemas.student_data import (
    ConfirmFactsIn,
    ConfirmFactsOut,
    FactStatus,
    FactType,
    ProfileFactCreate,
    ProfileFactEdit,
    ProfileFactOut,
    ProfileFactRevisionOut,
)
from app.services.career import checked_record, lock_facts
from app.services.reconciliation import compare, compatible, record

router = APIRouter(prefix="/profile/facts", tags=["profile facts"])


def _student_id(user: CurrentUser) -> uuid.UUID:
    try:
        return uuid.UUID(user.id)
    except ValueError:
        raise AppError(401, "UNAUTHENTICATED", "The access token is invalid.") from None


@router.get("", response_model=list[ProfileFactOut])
async def list_facts(
    user: CurrentUser,
    db: DbSession,
    fact_type: Annotated[FactType | None, Query(alias="type")] = None,
    status: FactStatus | None = None,
) -> list[ProfileFactOut]:
    rows = await ProfileFactRepository(db).list_for_student(
        _student_id(user), fact_type=fact_type, status=status
    )
    return [ProfileFactOut.from_fact(row) for row in rows]


@router.post("", response_model=ProfileFactOut, status_code=201)
async def create_fact(body: ProfileFactCreate, user: CurrentUser, db: DbSession) -> ProfileFactOut:
    if not body.data:
        raise AppError(422, "VALIDATION_ERROR", "Fact data must be a non-empty object.")
    rows = await lock_facts(db, _student_id(user))
    data = checked_record(body.type, body.data.model_dump(mode="json"), rows)
    fact = await ProfileFactRepository(db).create(
        _student_id(user), fact_type=body.type, data=data, source="student"
    )
    return ProfileFactOut.from_fact(fact)


@router.patch("/{fact_id}", response_model=ProfileFactOut)
async def edit_fact(
    fact_id: uuid.UUID, body: ProfileFactEdit, user: CurrentUser, db: DbSession
) -> ProfileFactOut:
    if not body.data:
        raise AppError(422, "VALIDATION_ERROR", "Fact data must be a non-empty object.")
    rows = await lock_facts(db, _student_id(user))
    existing = next((r for r in rows if r.id == fact_id), None)
    if not existing:
        raise AppError(404, "NOT_FOUND", "Fact unavailable.")
    if body.expected_revision != existing.revision:
        raise AppError(409, "STALE", "This record changed. Reload before editing.")
    body.data = checked_record(existing.fact_type, body.data, rows, existing)
    if body.data == existing.data:
        return ProfileFactOut.from_fact(existing)
    fact = await ProfileFactRepository(db).edit_data(_student_id(user), fact_id, body.data)
    if fact is None:
        raise AppError(404, "NOT_FOUND", "Profile fact was not found or is archived.")
    await record(db, fact, "corrected")
    return ProfileFactOut.from_fact(fact)


@router.post("/{fact_id}/archive", response_model=ProfileFactOut)
async def archive_fact(
    fact_id: uuid.UUID, user: CurrentUser, db: DbSession, expected_revision: int | None = None
) -> ProfileFactOut:
    rows = await lock_facts(db, _student_id(user))
    if any(
        r.id == fact_id and expected_revision is not None and r.revision != expected_revision
        for r in rows
    ):
        raise AppError(409, "STALE", "This record changed. Reload before archiving.")
    fact = await ProfileFactRepository(db).archive(_student_id(user), fact_id)
    if fact is None:
        raise AppError(404, "NOT_FOUND", "Profile fact was not found or is archived.")
    await record(db, fact, "archived")
    return ProfileFactOut.from_fact(fact)


@router.post("/{fact_id}/restore", response_model=ProfileFactOut)
async def restore_fact(
    fact_id: uuid.UUID, expected_revision: int, user: CurrentUser, db: DbSession
) -> ProfileFactOut:
    uid = _student_id(user)
    rows = await lock_facts(db, uid)
    repo = ProfileFactRepository(db)
    existing = await repo.get(uid, fact_id)
    if not existing or existing.status != "archived" or existing.source != "resume":
        raise AppError(404, "NOT_FOUND", "Archived resume fact unavailable.")
    if existing.revision != expected_revision:
        raise AppError(409, "STALE", "Reload this fact before restoring.")
    # Older extracted professional records carried null fields that are not
    # part of the current editable schema (for example email).
    data = {key: value for key, value in existing.data.items() if value is not None}
    checked_record(existing.fact_type, data, rows, existing)
    relation, target = compare(existing.fact_type, data, rows)
    if relation in {"exact", "normalized"} or any(
        (row.source_ref or {}).get("restored_from") == str(existing.id) for row in rows
    ):
        raise AppError(409, "DUPLICATE", "This evidence is already active or awaiting review.")
    restored = await repo.create(
        uid, fact_type=existing.fact_type, data=data, confidence=existing.confidence,
        source="resume", source_ref={
            **(existing.source_ref or {}), "restored_from": str(existing.id),
            "restored_revision": existing.revision, "relation": relation,
            "target_id": str(target.id) if target else None,
            "target_revision": target.revision if target else None,
            "existing": target.data if target else None,
        },
    )
    await record(db, restored, "restored", existing.id)
    return ProfileFactOut.from_fact(restored)


@router.delete("/{fact_id}", status_code=204)
async def delete_fact(fact_id: uuid.UUID, user: CurrentUser, db: DbSession) -> Response:
    await lock_facts(db, _student_id(user))
    try:
        deleted = await ProfileFactRepository(db).delete_uncited(_student_id(user), fact_id)
    except FactInUseError:
        raise AppError(
            409, "FACT_IN_USE", "A cited fact cannot be deleted; archive it instead."
        ) from None
    if not deleted:
        raise AppError(404, "NOT_FOUND", "Profile fact was not found.")
    return Response(status_code=204)


@router.get("/{fact_id}/revisions", response_model=list[ProfileFactRevisionOut])
async def fact_revisions(
    fact_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> list[ProfileFactRevisionOut]:
    repository = ProfileFactRepository(db)
    if await repository.get(_student_id(user), fact_id) is None:
        raise AppError(404, "NOT_FOUND", "Profile fact was not found.")
    rows = await repository.revisions(_student_id(user), fact_id)
    return [ProfileFactRevisionOut.model_validate(row) for row in rows]


def check_original_qualification(row):
    excerpt = (row.source_ref or {}).get("excerpt")
    if row.source == "resume" and excerpt and not legacy_candidate_supported(
        row.fact_type, row.data, excerpt
    ):
        raise AppError(409, "UNSUPPORTED_EVIDENCE", "The original excerpt does not support this qualification.")


@router.post("/confirm", response_model=ConfirmFactsOut)
async def confirm_facts(body: ConfirmFactsIn, user: CurrentUser, db: DbSession) -> ConfirmFactsOut:
    if len(body.fact_ids) != len(set(body.fact_ids)):
        raise AppError(422, "VALIDATION_ERROR", "fact_ids must not contain duplicates.")
    rows = await lock_facts(db, _student_id(user))
    if body.expected_revisions is not None:
        versions = {r.id: r.revision for r in rows}
        if any(
            i not in versions or versions[i] != body.expected_revisions.get(i)
            for i in body.fact_ids
        ):
            raise AppError(409, "STALE", "Review the latest record before confirming.")
    selected = [row for row in rows if row.id in body.fact_ids]
    for row in selected:
        if row.status == "pending_confirmation":
            check_original_qualification(row)
            if (row.source_ref or {}).get("relation") in {
                "possible",
                "conflict",
                "profile_conflict",
            } and not any(d["action"] in {"accept", "separate"} for d in row.decisions):
                raise AppError(409, "CONFLICT", "Resolve the comparison first.")
            await record(db, row, "confirmed")
    await db.flush()
    confirmed = await ProfileFactRepository(db).confirm_many(_student_id(user), body.fact_ids)
    return ConfirmFactsOut(confirmed=confirmed)


class Resolution(BaseModel):
    action: Literal["keep", "accept", "separate", "merge", "reject"]
    expected_revision: int


@router.post("/{fact_id}/resolve", response_model=ProfileFactOut)
async def resolve(fact_id: uuid.UUID, body: Resolution, user: CurrentUser, db: DbSession):
    uid = _student_id(user)
    rows = await lock_facts(db, uid)
    row = next((r for r in rows if r.id == fact_id and r.source == "resume"), None)
    if not row:
        raise AppError(404, "NOT_FOUND", "Candidate unavailable.")
    if row.revision != body.expected_revision or row.status != "pending_confirmation":
        raise AppError(409, "STALE", "Reload before deciding.")
    ref = row.source_ref or {}
    target = next((r for r in rows if str(r.id) == ref.get("target_id")), None)
    repo = ProfileFactRepository(db)
    action = body.action
    if action in {"accept", "separate", "merge"}:
        check_original_qualification(row)
    if action in {"accept", "merge"}:
        if not target or target.revision != ref.get("target_revision"):
            raise AppError(409, "STALE", "The original changed. Review both records separately.")
        if action == "merge":
            try:
                data = compatible(target.data, row.data)
            except ValueError:
                raise AppError(
                    409, "CONFLICT", "Different values cannot be combined automatically."
                ) from None
            data = checked_record(row.fact_type, data, [r for r in rows if r != row], target)
            if data != target.data:
                target = await repo.edit_data(uid, target.id, data)
            await repo.confirm_many(uid, [target.id])
        else:
            target = await repo.archive(uid, target.id)
        await record(db, target, action, row.id)
    if action in {"reject", "keep", "merge"}:
        row = await repo.archive(uid, row.id)
    else:
        await repo.confirm_many(uid, [row.id])
        await db.refresh(row)
    await record(db, row, action, ref.get("target_id"))
    return ProfileFactOut.from_fact(row)
