"""Typed Copilot requests, persistent learning plans and action commands."""

from datetime import date, datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

Intent = Literal[
    "career",
    "resume",
    "discovery",
    "matching",
    "eligibility",
    "gaps",
    "applications",
    "preparation",
    "interview",
    "interview_analysis",
    "roadmap",
    "progress",
    "deadlines",
    "followup",
    "profile",
    "general",
]
ActionKind = Literal[
    "save_opportunity",
    "track_application",
    "recalculate_match",
    "followup_draft",
    "schedule_mock",
    "targeted_practice",
    "create_roadmap",
    "revise_roadmap",
    "add_activity",
    "update_goal",
    "resume_draft",
    "calendar_reminder",
    "schedule_study",
]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Context(Strict):
    scope: Literal[
        "auto", "profile", "job", "application", "interview", "resume", "roadmap", "calendar"
    ] = "auto"
    job_id: UUID | None = None
    application_id: UUID | None = None
    interview_id: UUID | None = None
    document_id: UUID | None = None
    document_version: int | None = Field(None, ge=1)
    roadmap_id: UUID | None = None

    @model_validator(mode="after")
    def target(self):
        if self.document_version and not self.document_id:
            raise ValueError("Select a document with its version.")
        return self


class ConversationCreate(Strict):
    title: str = Field("New conversation", min_length=1, max_length=120)
    context: Context = Field(default_factory=Context)


class ConversationPatch(Strict):
    title: str | None = Field(None, min_length=1, max_length=120)
    context: Context | None = None
    archived: bool | None = None


class MessageCreate(Strict):
    request_id: UUID
    text: str = Field(min_length=1, max_length=4000)
    intent: Intent | None = None
    assist: bool = False


class Goal(Strict):
    roles: list[str] = Field(default_factory=list, max_length=10)
    primary: str | None = Field(None, max_length=120)
    experience: Literal["fresher", "internship", "intermediate", "advanced"] = "fresher"
    technologies: list[str] = Field(default_factory=list, max_length=20)
    weekly_hours: int = Field(5, ge=1, le=40)
    target_date: date | None = None
    interview_deadline: date | None = None
    resource_types: list[str] = Field(default_factory=list, max_length=10)
    budget: Literal["free-first", "flexible"] = "free-first"
    priorities: list[str] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def validate_values(self):
        for group in (self.roles, self.technologies, self.resource_types, self.priorities):
            if any(not item.strip() or len(item) > 120 for item in group):
                raise ValueError("Use nonempty labels up to 120 characters.")
        if self.primary and self.primary not in self.roles:
            raise ValueError("Primary role must be selected.")
        return self


class GoalUpdate(Goal):
    revision: int = Field(ge=0)


class ProposalCreate(Strict):
    request_id: UUID
    kind: ActionKind
    context: Context = Field(default_factory=Context)
    conversation_id: UUID | None = None
    title: str | None = Field(None, max_length=180)
    topic: str | None = Field(None, max_length=120)
    time: datetime | None = None
    timezone: str = "Asia/Kolkata"
    hours: int | None = Field(None, ge=1, le=40)
    assist: bool = False


class RoadmapPreview(Strict):
    request_id: UUID
    roadmap_id: UUID | None = None
    job_id: UUID | None = None
    assist: bool = False


class ActivityUpdate(Strict):
    revision: int = Field(ge=1)
    status: Literal["not_started", "in_progress", "completed", "skipped", "blocked"] | None = None
    notes: str | None = Field(None, max_length=2000)
    hours: int | None = Field(None, ge=1, le=40)
    week: int | None = Field(None, ge=1, le=520)
    reason: str | None = Field(None, max_length=300)
    evidence_id: UUID | None = None


class RoadmapUpdate(Strict):
    revision: int = Field(ge=1)
    title: str | None = Field(None, min_length=1, max_length=180)
    status: Literal["active", "paused", "archived"] | None = None


class ConversationOut(BaseModel):
    id: UUID
    title: str
    context: Context
    archived: bool
    deleted_at: datetime | None
    created_at: datetime
    updated_at: datetime


class MessageOut(BaseModel):
    id: UUID
    request_id: UUID
    role: Literal["student", "assistant"]
    content: str
    status: str
    context: dict[str, Any]
    result: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class ProposalOut(BaseModel):
    id: UUID
    kind: ActionKind
    payload: dict[str, Any]
    status: str
    result: dict[str, Any] | None
    created_at: datetime
    updated_at: datetime


class RoadmapOut(BaseModel):
    id: UUID
    title: str
    status: str
    revision: int
    context: dict[str, Any]
    activities: list[dict[str, Any]]
    created_at: datetime
    updated_at: datetime
