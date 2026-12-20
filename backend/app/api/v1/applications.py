"""Manual placement application tracker."""

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter
from sqlalchemy import func, select, text

from app.api.deps import CurrentUser
from app.core.errors import AppError
from app.core.security import unauthenticated
from app.db.models.applications import TrackedApplication, TrackedApplicationEvent
from app.db.repositories.profile import ProfileRepository
from app.db.session import DbSession
from app.schemas.applications import (
    ApplicationCreate,
    ApplicationDetail,
    ApplicationEventOut,
    ApplicationOut,
    ApplicationUpdate,
)
from app.services.application_workflow import TRANSITIONS, state, transition_allowed

router = APIRouter(prefix="/applications", tags=["applications"])


def _student_id(user: CurrentUser) -> uuid.UUID:
    try:
        return uuid.UUID(user.id)
    except ValueError:
        raise unauthenticated() from None


async def _get_owned(
    db: DbSession, student_id: uuid.UUID, application_id: uuid.UUID, *, lock: bool = False
) -> TrackedApplication:
    query = select(TrackedApplication).where(
        TrackedApplication.student_id == student_id, TrackedApplication.id == application_id
    )
    row = await db.scalar(query.with_for_update() if lock else query)
    if row is None:
        raise AppError(404, "NOT_FOUND", "Application was not found.")
    return row


async def _detail(db: DbSession, row: TrackedApplication) -> ApplicationDetail:
    events = await db.scalars(
        select(TrackedApplicationEvent)
        .where(
            TrackedApplicationEvent.student_id == row.student_id,
            TrackedApplicationEvent.application_id == row.id,
        )
        .order_by(TrackedApplicationEvent.id.desc())
    )
    return ApplicationDetail(
        **ApplicationOut.model_validate(row).model_dump(),
        history=[ApplicationEventOut.model_validate(event) for event in events],
        allowed_stages=sorted(TRANSITIONS.get(row.stage, set())),
    )


def _append_event(db: DbSession, row: TrackedApplication, note: str | None) -> None:
    db.add(
        TrackedApplicationEvent(
            student_id=row.student_id,
            application_id=row.id,
            stage=row.stage,
            note=note,
            created_at=row.updated_at,
        )
    )


@router.get("", response_model=list[ApplicationOut])
async def list_applications(user: CurrentUser, db: DbSession) -> list[ApplicationOut]:
    rows = await db.scalars(
        select(TrackedApplication)
        .where(TrackedApplication.student_id == _student_id(user))
        .order_by(TrackedApplication.updated_at.desc(), TrackedApplication.id)
    )
    return [ApplicationOut.model_validate(row) for row in rows]


@router.post("", response_model=ApplicationOut, status_code=201)
async def create_application(
    body: ApplicationCreate, user: CurrentUser, db: DbSession
) -> ApplicationOut:
    student_id = _student_id(user)
    await ProfileRepository(db).get_or_create(student_id, user.email)
    await db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:key,61))"), {"key": str(student_id)}
    )
    if body.stage not in ("Interested", "Preparing"):
        raise AppError(
            422, "STAGE", "Create an application before recording an external submission."
        )
    duplicate = await db.scalar(
        select(TrackedApplication.id).where(
            TrackedApplication.student_id == student_id,
            func.lower(TrackedApplication.company) == body.company.lower(),
            func.lower(TrackedApplication.role) == body.role.lower(),
            TrackedApplication.posting_url == (str(body.posting_url) if body.posting_url else None),
        )
    )
    if duplicate:
        raise AppError(409, "DUPLICATE", "This application is already tracked.")
    row = TrackedApplication(
        student_id=student_id,
        company=body.company,
        role=body.role,
        deadline=body.deadline,
        posting_url=str(body.posting_url) if body.posting_url else None,
        stage=body.stage,
        updated_at=datetime.now(UTC),
    )
    db.add(row)
    await db.flush()
    _append_event(db, row, body.note)
    return ApplicationOut.model_validate(row)


@router.get("/{application_id}", response_model=ApplicationDetail)
async def get_application(
    application_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> ApplicationDetail:
    return await _detail(db, await _get_owned(db, _student_id(user), application_id))


@router.patch("/{application_id}", response_model=ApplicationDetail)
async def update_application(
    application_id: uuid.UUID, body: ApplicationUpdate, user: CurrentUser, db: DbSession
) -> ApplicationDetail:
    row = await _get_owned(db, _student_id(user), application_id, lock=True)
    if body.expected_updated_at is not None and row.updated_at != body.expected_updated_at:
        raise AppError(
            409, "APPLICATION_CHANGED", "This application changed. Reload it before saving."
        )
    fields = body.model_dump(exclude_unset=True, exclude={"note", "expected_updated_at"})
    if body.posting_url is not None:
        fields["posting_url"] = str(body.posting_url)
    if state(row)["archived"]:
        raise AppError(409, "ARCHIVED", "Restore this application before editing.")
    # The original tracker explicitly recorded a student's application using this
    # documented confirmation note. Current clients use the dedicated submission API.
    legacy_confirmation = (
        body.stage == "Applied"
        and body.note == "Applied externally"
        and row.stage in ("Interested", "Preparing")
    )
    if body.stage == "Applied" and row.stage != "Applied" and not legacy_confirmation:
        raise AppError(409, "SUBMISSION", "Use explicit submission recording.")
    if not legacy_confirmation and not transition_allowed(row.stage, body.stage):
        raise AppError(409, "STAGE", "This stage transition is not allowed.")
    if legacy_confirmation:
        from app.api.v1.application_workflow import snapshot

        data = state(row)
        data["submission"] = await snapshot(
            db,
            row,
            "submission",
            {
                "approval": None,
                "documents": {},
                "requirements": [],
                "submitted_at": datetime.now(UTC).isoformat(),
                "reference": None,
                "notes": body.note,
                "historical": True,
                "source": "student-recorded",
            },
        )
        row.workspace = data
    changed = {key: value for key, value in fields.items() if getattr(row, key) != value}
    if changed or body.note is not None:
        if set(changed) & {"company", "role", "posting_url", "deadline"} or (
            row.stage == "Approved" and body.stage == "Preparing"
        ):
            from app.api.v1.application_workflow import invalidate

            data = state(row)
            await invalidate(db, row, data, "Application package details changed.")
            row.workspace = data
        for key, value in changed.items():
            setattr(row, key, value)
        row.updated_at = datetime.now(UTC)
        _append_event(
            db,
            row,
            body.note or ("Updated application details." if "stage" not in changed else None),
        )
    return await _detail(db, row)
