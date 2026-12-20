"""HTTP contract for the manual application tracker."""

import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    HttpUrl,
    StringConstraints,
    field_validator,
    model_validator,
)

Stage = Literal[
    "Interested",
    "Preparing",
    "Applied",
    "Assessment",
    "Interview",
    "Offer",
    "Rejected",
    "Withdrawn",
    "Ready for review",
    "Approved",
    "Offer accepted",
    "Offer declined",
    "Closed",
]
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Note = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]


class ApplicationFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    deadline: date | None = None
    posting_url: HttpUrl | None = None
    note: Note | None = None

    @field_validator("posting_url")
    @classmethod
    def validate_posting_url(cls, value: HttpUrl | None) -> HttpUrl | None:
        if value is not None and (value.username is not None or value.password is not None):
            raise ValueError("Posting URL cannot include credentials.")
        return value


class ApplicationCreate(ApplicationFields):
    company: Label
    role: Label
    stage: Stage = "Interested"


class ApplicationUpdate(ApplicationFields):
    company: Label | None = None
    role: Label | None = None
    stage: Stage
    expected_updated_at: datetime | None = None

    @model_validator(mode="after")
    def validate_labels(self) -> "ApplicationUpdate":
        if any(getattr(self, key) is None for key in self.model_fields_set & {"company", "role"}):
            raise ValueError("Company and role cannot be empty.")
        return self


class ApplicationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    company: str
    role: str
    deadline: date | None
    posting_url: str | None
    stage: Stage
    updated_at: datetime


class ApplicationEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    stage: Stage
    note: str | None
    created_at: datetime


class ApplicationDetail(ApplicationOut):
    history: list[ApplicationEventOut]
    allowed_stages: list[Stage]
