"""Typed commands for the persistent application workspace."""

from datetime import date, datetime
from typing import Any, Literal
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator, model_validator


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_updated_at: datetime


class Settings(Command):
    notes: str = Field("", max_length=10000)
    employment: str = Field("", max_length=200)
    location: str = Field("", max_length=200)
    required_resume: bool = True
    required_letter: bool = False
    offer_deadline: date | None = None


class Item(Command):
    label: str | None = Field(None, min_length=1, max_length=200)
    done: bool = False
    required: bool = False


class Attachment(Command):
    document_id: UUID | None = None
    version: int | None = Field(None, ge=1)

    @model_validator(mode="after")
    def both(self):
        if (self.document_id is None) != (self.version is None):
            raise ValueError("Document ID and version must be supplied together.")
        return self


class Approve(Command):
    fingerprint: str = Field(min_length=64, max_length=64)


class Submission(Command):
    confirmed: Literal[True]
    historical: bool = False
    submitted_at: datetime
    reference: str | None = Field(None, max_length=200)
    notes: str = Field("", max_length=2000)

    @field_validator("submitted_at")
    @classmethod
    def aware(cls, value):
        if value.tzinfo is None:
            raise ValueError("Use a timezone-aware timestamp.")
        return value


class Event(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=200)
    kind: Literal[
        "Assessment",
        "Technical interview",
        "HR interview",
        "Recruiter call",
        "Group discussion",
        "Interview",
        "Custom",
        "Mock interview",
        "Study session",
        "Offer deadline",
    ]
    start: datetime | date
    timezone: str = "Asia/Kolkata"
    all_day: bool = False
    duration: int = Field(60, ge=1, le=1440)
    mode: str = Field("", max_length=100)
    meeting_url: HttpUrl | None = None
    location: str = Field("", max_length=300)
    interviewer: str = Field("", max_length=200)
    notes: str = Field("", max_length=2000)
    outcome: str = Field("", max_length=2000)
    status: Literal["scheduled", "completed", "cancelled"] = "scheduled"

    @model_validator(mode="after")
    def validate_event(self):
        try:
            zone = ZoneInfo(self.timezone)
        except ZoneInfoNotFoundError:
            raise ValueError("Choose a valid IANA timezone.") from None
        if self.all_day == isinstance(self.start, datetime):
            raise ValueError("Use a date for all-day events and a timestamp for timed events.")
        if isinstance(self.start, datetime) and self.start.tzinfo is None:
            raise ValueError("Timed events must include an offset.")
        if (
            isinstance(self.start, datetime)
            and self.start.utcoffset() != self.start.astimezone(zone).utcoffset()
        ):
            raise ValueError("Timestamp offset does not match the selected timezone.")
        if self.meeting_url and (self.meeting_url.username or self.meeting_url.password):
            raise ValueError("Meeting URL cannot include credentials.")
        return self


class Interview(Command):
    event: Event


class CalendarUpdate(Event):
    expected_updated_at: datetime | None = None


class FollowUp(Command):
    kind: Literal[
        "status inquiry",
        "recruiter introduction",
        "post-interview thank-you",
        "requested documents",
        "offer clarification",
        "interview confirmation",
        "custom",
    ]
    due: date
    status: Literal["pending", "completed", "cancelled", "archived"] = "pending"
    notes: str = Field("", max_length=2000)


class Draft(Command):
    action: Literal["generate", "save", "sent"]
    text: str = Field("", max_length=4000)
    assist: bool = False


class ReadinessOut(BaseModel):
    ready: bool
    blockers: list[str]
    recommendations: list[str]
    fingerprint: str
    package: dict[str, Any]
    eligibility: str
    compatibility: float | None


class SnapshotOut(BaseModel):
    id: UUID
    kind: Literal["approval", "submission", "revocation"]
    payload: dict[str, Any]
    created_at: datetime


class WorkspaceOut(BaseModel):
    id: UUID
    stage: str
    updated_at: datetime
    workspace: dict[str, Any]
    opportunity: dict[str, Any] | None
    readiness: ReadinessOut
    approved: bool
    snapshots: list[SnapshotOut]
    transitions: list[str]


class AnalyticsRow(BaseModel):
    id: UUID
    company: str
    role: str
    stage: str
    transitions: list[str]
    deadline: date | None
    updated_at: datetime
    archived: bool
    employment: str | None
    location: str | None
    approval: str | None
    eligibility: str
    ready: bool
    compatibility: float | None
    followups: list[dict[str, Any]]
    submitted: bool


class AnalyticsOut(BaseModel):
    applications: list[AnalyticsRow]
    counts: dict[str, int]
    tracked: int
    pending_followups: int
    approved_packages: int
    pending_reviews: int
    recorded_submissions: int


class CalendarEventOut(BaseModel):
    model_config = ConfigDict(extra="allow")
    id: str
    title: str
    kind: str
    start: str
    timezone: str
    all_day: bool
    duration: int
    status: str


class NoticeOut(BaseModel):
    key: str
    title: str
    status: Literal["read", "unread", "dismissed"]
    application_id: str | None = None
