import uuid

from fastapi import APIRouter
from sqlalchemy import select

from app.api.deps import CurrentUser
from app.core.errors import AppError
from app.core.security import unauthenticated
from app.db.models.profile import Profile
from app.db.repositories.profile import ProfileRepository
from app.db.repositories.student_data import ProfileFactRepository
from app.db.session import DbSession
from app.schemas.profile import ProfileOut, ProfilePatch
from app.services.career import CareerProfile, Workspace, career, workspace

router = APIRouter(prefix="/profile", tags=["profile"])


@router.get("/me", response_model=ProfileOut)
async def get_my_profile(user: CurrentUser, db: DbSession) -> Profile:
    """Return the caller's profile, creating an empty one on first use.

    The student id comes only from the verified token. RLS is a second layer.
    """
    try:
        uid = uuid.UUID(user.id)
    except ValueError:
        raise unauthenticated() from None

    return await ProfileRepository(db).get_or_create(uid, user.email)


@router.patch("/me", response_model=ProfileOut)
async def update_my_profile(body: ProfilePatch, user: CurrentUser, db: DbSession) -> Profile:
    try:
        uid = uuid.UUID(user.id)
    except ValueError:
        raise unauthenticated() from None
    current = await db.scalar(select(Profile).where(Profile.id == uid).with_for_update())
    if current is None:
        raise AppError(404, "NOT_FOUND", "Open your profile before editing.")
    if body.expected_updated_at and body.expected_updated_at != current.updated_at:
        raise AppError(409, "STALE", "Profile changed in another session. Reload before saving.")
    fields = body.model_dump(exclude_unset=True, exclude={"expected_updated_at"})
    for key in ("details", "preferences", "grading_scale", "onboarding_step"):
        if key in fields and fields[key] is None:
            raise AppError(422, "VALIDATION_ERROR", "Invalid profile section.")
    for key in ("details", "preferences"):
        if key in fields:
            fields[key] = getattr(body, key).model_dump(mode="json")
    grade = fields.get("cgpa", current.cgpa)
    if grade is not None and grade > fields.get("grading_scale", current.grading_scale):
        raise AppError(422, "VALIDATION_ERROR", "CGPA exceeds the grading scale.")
    step = fields.get("onboarding_step", current.onboarding_step)
    if step > current.onboarding_step + 1:
        raise AppError(422, "VALIDATION_ERROR", "Complete the previous step first.")
    if step > 1 and not fields.get("full_name", current.full_name):
        raise AppError(422, "VALIDATION_ERROR", "Enter your full name first.")
    if "onboarding_step" in fields:
        fields["onboarding_step"] = max(current.onboarding_step, step)
    if not fields:
        raise AppError(422, "VALIDATION_ERROR", "At least one profile field is required.")
    profile = await ProfileRepository(db).update_fields(uid, fields)
    if profile is None:
        raise AppError(404, "NOT_FOUND", "Profile was not found.")
    return profile


@router.get("/me/workspace")
async def get_workspace(user: CurrentUser, db: DbSession) -> Workspace:
    profile = await get_my_profile(user, db)
    rows = await ProfileFactRepository(db).list_for_student(profile.id)
    return workspace(profile, rows)


@router.get("/me/career", response_model_exclude_none=True)
async def get_career(user: CurrentUser, db: DbSession) -> CareerProfile:
    return career(await get_workspace(user, db))
