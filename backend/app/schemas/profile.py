import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.career import Details, Preferences


class ProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str | None = None
    full_name: str | None = None
    batch_year: int | None = None
    cgpa: Decimal | None = None
    backlogs: int | None = None
    branch: str | None = None
    eligible_locations: list[str] | None = None
    details: Details = Details()
    preferences: Preferences = Preferences()
    grading_scale: Decimal = Decimal(10)
    onboarding_step: int = 1
    created_at: datetime
    updated_at: datetime


class ProfilePatch(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    details: Details | None = None
    preferences: Preferences | None = None
    grading_scale: Decimal | None = Field(None, ge=1, le=100, max_digits=5, decimal_places=2)
    onboarding_step: int | None = Field(None, ge=1, le=6, strict=True)
    expected_updated_at: datetime | None = None

    full_name: str | None = Field(default=None, min_length=1, max_length=200)
    batch_year: int | None = Field(default=None, ge=2000, le=2100, strict=True)
    cgpa: Decimal | None = Field(default=None, ge=0, le=100, max_digits=5, decimal_places=2)
    backlogs: int | None = Field(default=None, ge=0, le=2147483647, strict=True)
    branch: str | None = Field(default=None, min_length=1, max_length=120)
    eligible_locations: list[str] | None = Field(default=None, min_length=1, max_length=20)

    @field_validator("full_name", "branch")
    @classmethod
    def clean(cls, v):
        if v and any(c in v for c in "<>\x00"):
            raise ValueError("Enter plain text")
        return v

    @field_validator("eligible_locations")
    @classmethod
    def validate_locations(cls, value: list[str] | None) -> list[str] | None:
        if value is not None and any(
            not item.strip() or len(item) > 100 or any(c in item for c in "<>\x00")
            for item in value
        ):
            raise ValueError("locations must contain 1 to 100 characters")
        return value
