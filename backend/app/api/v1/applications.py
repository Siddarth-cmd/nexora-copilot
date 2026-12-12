"""Manual placement application tracker."""

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter
from sqlalchemy import select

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
    changed = {key: value for key, value in fields.items() if getattr(row, key) != value}
    if changed or body.note is not None:
        for key, value in changed.items():
            setattr(row, key, value)
        row.updated_at = datetime.now(UTC)
        _append_event(
            db,
            row,
            body.note or ("Updated application details." if "stage" not in changed else None),
        )
    return await _detail(db, row)
