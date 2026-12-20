"""Typed interview commands and owner-visible session records."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

Mode = Literal[
    "general",
    "technical",
    "hr",
    "behavioral",
    "project",
    "resume",
    "job",
    "coding",
    "mixed",
    "weakness",
]
Difficulty = Literal["beginner", "intermediate", "advanced"]
Status = Literal["draft", "in_progress", "paused", "completed", "abandoned"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Create(Strict):
    request_id: UUID
    mode: Mode
    role: str = Field("", max_length=120)
    experience: Literal["fresher", "internship", "early career", "experienced"] = "fresher"
    difficulty: Difficulty = "intermediate"
    topics: list[str] = Field(default_factory=list, max_length=25)
    minutes: int = Field(20, ge=1, le=120)
    questions: int = Field(5, ge=1, le=30)
    feedback: Literal["practice", "simulation"] = "practice"
    job_id: UUID | None = None
    application_id: UUID | None = None
    event_id: UUID | None = None
    assist: bool = False
    retry_session_id: UUID | None = None
    retry_question_id: str | None = Field(None, max_length=120)

    @field_validator("topics")
    @classmethod
    def bounded_topics(cls, values):
        if any(not v.strip() or len(v) > 120 for v in values):
            raise ValueError("Topics must contain 1–120 characters.")
        return list(dict.fromkeys(v.strip() for v in values))


class Revision(Strict):
    revision: int = Field(ge=1)


class Transition(Revision):
    action: Literal["start", "pause", "resume", "complete", "abandon"]
    confirmed: bool = False


class Answer(Revision):
    question_id: str = Field(min_length=1, max_length=120)
    answer: str = Field("", max_length=12000)
    code: str = Field("", max_length=20000)
    language: Literal["Python", "Java", "JavaScript"] | None = None
    skip: bool = False


class Recommendation(Revision):
    topic: str = Field(min_length=1, max_length=120)
    done: bool


class Schedule(Revision):
    time: datetime
    timezone: str = "Asia/Kolkata"


class SessionSummary(BaseModel):
    id: UUID
    status: Status
    config: dict[str, Any]
    created_at: datetime
    updated_at: datetime
    revision: int
    report: dict[str, Any] | None = None


class SessionOut(SessionSummary):
    context: dict[str, Any]
    current_question: dict[str, Any] | None
    draft: dict[str, Any]
    turns: list[dict[str, Any]]
    elapsed_seconds: int
    remaining_questions: int
    recommendations: list[dict[str, Any]]


class AnalyticsOut(BaseModel):
    count: int
    completed: int
    incomplete: int
    average: float | None
    recent_scores: list[float]
    trend: str
    mode_performance: dict[str, dict[str, Any]]
    topics: dict[str, dict[str, Any]]
    difficulty: dict[str, int]
    modes: dict[str, int]
    misconceptions: dict[str, int]
    practice_last_7_days: int
    recommendations: list[dict[str, Any]]


class OptionsOut(BaseModel):
    modes: dict[str, str]
    topics: list[str]


class ScheduleOut(BaseModel):
    id: UUID
    practice_session_id: UUID
