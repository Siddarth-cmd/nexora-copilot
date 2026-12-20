from uuid import UUID

from fastapi import APIRouter
from sqlalchemy import text

from app.api.deps import CurrentUser
from app.core.config import get_settings
from app.db.repositories.profile import ProfileRepository
from app.db.session import DbSession
from app.services.ai_gateway import configured, consent, request_ai, selection
from app.services.student_settings import StudentSettings, effective_settings, get_student_settings

router = APIRouter(prefix="/ai", tags=["AI controls"])


@router.get("/status")
async def status(user: CurrentUser, db: DbSession):
    uid = UUID(user.id)
    s = await effective_settings(db, uid, get_settings())
    state = configured(s)
    label, model, kind = selection(s)
    rows = (
        await db.execute(
            text(
                """SELECT created_at,metadata FROM ai_usage WHERE student_id=:uid AND metadata IS NOT NULL AND metadata->>'configured_model'=:model AND (metadata->>'provider'=:label OR (metadata->>'provider' IS NULL AND :label='Gemini')) ORDER BY created_at DESC LIMIT 50"""
            ),
            {"uid": uid, "model": model, "label": label},
        )
    ).all()
    success = next((r.created_at for r in rows if r.metadata["outcome"] == "success"), None)
    if state == "Configured" and rows:
        state = (
            "Connectivity verified"
            if rows[0].metadata["outcome"] == "success"
            else rows[0].metadata["reason"] or "Temporarily unavailable"
        )
    return {
        "preferences": (await get_student_settings(db, uid)).model_dump(),
        "state": state,
        "enabled": s.ai_enabled and kind is not None,
        "configured": configured(s) == "Configured",
        "model": model
        if model
        and model not in (s.groq_api_key, s.gemini_api_key)
        and not model.startswith(("gsk_", "AIza"))
        and (label == "Groq" or "gemini_model" in s.model_fields_set)
        and state != "Invalid configuration"
        else None,
        "provider": label,
        "consent_type": kind,
        "minute_limit": s.ai_minute_limit,
        "consent": bool(await consent(db, uid, kind)),
        "last_success": success,
        "latest": rows[0].metadata if rows else None,
        "limit": s.ai_daily_limit,
    }


@router.post("/check")
async def check(user: CurrentUser):
    _, meta = await request_ai(
        UUID(user.id),
        "check",
        "Return the sum of the two numbers as answer.",
        [2, 3],
        lambda result: result.answer == 5,
    )
    return meta


@router.get("/preferences", response_model=StudentSettings)
async def preferences(user: CurrentUser, db: DbSession):
    return await get_student_settings(db, UUID(user.id))


@router.put("/preferences", response_model=StudentSettings)
async def save_preferences(body: StudentSettings, user: CurrentUser, db: DbSession):
    uid = UUID(user.id)
    await ProfileRepository(db).get_or_create(uid, user.email)
    await db.execute(
        text("""INSERT INTO student_settings(student_id,provider,timezone,interview_difficulty,interview_feedback,show_notifications)
        VALUES(:uid,:provider,:timezone,:interview_difficulty,:interview_feedback,:show_notifications)
        ON CONFLICT(student_id) DO UPDATE SET provider=excluded.provider,timezone=excluded.timezone,
        interview_difficulty=excluded.interview_difficulty,interview_feedback=excluded.interview_feedback,
        show_notifications=excluded.show_notifications,updated_at=now()"""),
        {"uid": uid, **body.model_dump()},
    )
    return body
