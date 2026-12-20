"""Account preferences used by provider and workspace controls."""

from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import text


class StudentSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    provider: Literal["default", "groq", "gemini", "deterministic"] = "default"
    timezone: str = Field("Asia/Kolkata", min_length=1, max_length=64)
    interview_difficulty: Literal["beginner", "intermediate", "advanced"] = "intermediate"
    interview_feedback: Literal["practice", "simulation"] = "practice"
    show_notifications: bool = True

    @field_validator("timezone")
    @classmethod
    def timezone_exists(cls, value):
        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError:
            raise ValueError("Choose a valid IANA timezone.") from None
        return value


async def get_student_settings(db, uid):
    row = (
        (
            await db.execute(
                text("""SELECT provider,timezone,interview_difficulty,
        interview_feedback,show_notifications FROM student_settings WHERE student_id=:uid"""),
                {"uid": uid},
            )
        )
        .mappings()
        .first()
    )
    return StudentSettings.model_validate(dict(row)) if row else StudentSettings()


async def effective_settings(db, uid, configured):
    preference = await get_student_settings(db, uid)
    if preference.provider == "default":
        return configured
    return configured.model_copy(update={"ai_provider": preference.provider})
