"""API representations for consents, resume metadata, and background tasks."""

import uuid
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.career import (
    Achievement,
    Certification,
    Education,
    Experience,
    Project,
    Skill,
    Strict,
)


class ConsentOut(BaseModel):
    consent_type: str
    granted: bool
    granted_at: datetime | None
    withdrawn_at: datetime | None


class ConsentUpdate(BaseModel):
    granted: bool


FactType = Literal[
    "professional", "education", "skill", "project", "experience", "achievement", "certification"
]
FactStatus = Literal["pending_confirmation", "confirmed", "archived"]


class SkillInput(Strict):
    type: Literal["skill"]
    data: Skill


class ProjectInput(Strict):
    type: Literal["project"]
    data: Project


class ExperienceInput(Strict):
    type: Literal["experience"]
    data: Experience


class CertificationInput(Strict):
    type: Literal["certification"]
    data: Certification


class AchievementInput(Strict):
    type: Literal["achievement"]
    data: Achievement


class EducationInput(Strict):
    type: Literal["education"]
    data: Education


ProfileFactCreate = Annotated[
    SkillInput
    | ProjectInput
    | ExperienceInput
    | CertificationInput
    | AchievementInput
    | EducationInput,
    Field(discriminator="type"),
]


class ProfileFactEdit(BaseModel):
    expected_revision: int = Field(ge=1)
    model_config = ConfigDict(extra="forbid")
    data: dict[str, Any]


class ProfileFactOut(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: uuid.UUID
    type: FactType
    data: dict[str, Any]
    status: FactStatus
    source: Literal["student", "resume"]
    revision: int
    decisions: list[dict] = []
    ever_cited: bool
    confidence: str | None
    source_ref: dict[str, Any] | None
    archived_at: datetime | None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_fact(cls, fact: Any) -> "ProfileFactOut":
        return cls(
            id=fact.id,
            type=fact.fact_type,
            data=fact.data,
            status=fact.status,
            source=fact.source,
            revision=fact.revision,
            decisions=getattr(fact, "decisions", []) or [],
            ever_cited=fact.ever_cited,
            confidence=fact.confidence,
            source_ref=fact.source_ref,
            archived_at=fact.archived_at,
            created_at=fact.created_at,
            updated_at=fact.updated_at,
        )


class ConfirmFactsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    fact_ids: list[uuid.UUID] = Field(min_length=1, max_length=100)
    expected_revisions: dict[uuid.UUID, int] | None = None


class ConfirmFactsOut(BaseModel):
    confirmed: list[uuid.UUID]


class ProfileFactRevisionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    revision: int
    data: dict[str, Any]
    created_at: datetime


class ResumeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    filename: str
    content_type: str
    size_bytes: int
    report: dict = {}
    active: bool = False
    archived_at: datetime | None = None
    extracted_fact_count: int | None = None
    created_at: datetime


class TaskOut(BaseModel):
    id: uuid.UUID
    kind: str
    status: str
    trigger: str
    resource: dict[str, Any]
    attempt: int
    retry_of: uuid.UUID | None
    error: dict[str, Any] | None
    timeout_seconds: int
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


def task_out(task: Any) -> TaskOut:
    error_messages = {
        "STUDIO_FAILED":"Generation failed. Check your profile and retry.",
        "OCR_UNAVAILABLE": "Local OCR is unavailable. Install English language data or upload selectable text.",
        "OCR_UNREADABLE": "OCR could not read the scan. Try a clearer, upright scan or selectable text.",
        "OCR_REQUIRED": "No selectable text. OCR is required. Upload a text-based PDF or DOCX.",
        "PROTECTED": "Remove the document password or export an unlocked copy.",
        "DOCUMENT_LIMIT": "Document exceeds the page or expanded text limit. Upload a shorter copy.",
        "AI_TIMEOUT": "Resume processing took too long. Upload the file again.",
        "PARSE_FAILED": "The resume could not be parsed. Check the file and upload again.",
        "CONSENT_REVOKED": "Resume processing consent was withdrawn before processing finished.",
        "INTERNAL_ERROR": "The resume could not be processed. Upload the file again.",
    }
    return TaskOut(
        id=task.id,
        kind=task.kind,
        status=task.status,
        trigger=task.trigger,
        resource={"type": task.resource_type, "id": task.resource_id},
        attempt=task.attempt,
        retry_of=task.retry_of,
        error=(
            {
                "code": task.error_code,
                "message": error_messages.get(task.error_code, "The task failed."),
                "retryable": task.retryable,
            }
            if task.error_code is not None
            else None
        ),
        timeout_seconds=task.timeout_seconds,
        created_at=task.created_at,
        started_at=task.started_at,
        finished_at=task.finished_at,
    )


class ResumeUploadOut(BaseModel):
    duplicate: bool = False
    resume: ResumeOut
    task: TaskOut


class TaskStatusQuery(BaseModel):
    status: Literal["queued", "running", "succeeded", "failed"] | None = None
    kind: str | None = None
