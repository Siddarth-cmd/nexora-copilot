"""Student-owned application tracker records."""

import uuid
from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Identity,
    Index,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

_VALID_STAGE = "stage IN ('Interested', 'Preparing', 'Applied', 'Assessment', 'Interview', 'Offer', 'Rejected', 'Withdrawn', 'Ready for review', 'Approved', 'Offer accepted', 'Offer declined', 'Closed')"


class TrackedApplication(Base):
    __tablename__ = "tracked_applications"
    __table_args__ = (
        UniqueConstraint("student_id", "id"),
        Index("ix_tracked_applications_student_updated", "student_id", "updated_at"),
        CheckConstraint(_VALID_STAGE, name="ck_tracked_application_stage"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("profiles.id", ondelete="CASCADE")
    )
    company: Mapped[str] = mapped_column(String(200))
    role: Mapped[str] = mapped_column(String(200))
    deadline: Mapped[date | None] = mapped_column(Date)
    posting_url: Mapped[str | None] = mapped_column(String(2048))
    stage: Mapped[str] = mapped_column(String(20))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    workspace: Mapped[dict] = mapped_column(JSONB, default=dict, server_default="{}")


class TrackedApplicationEvent(Base):
    __tablename__ = "tracked_application_events"
    __table_args__ = (
        ForeignKeyConstraint(
            ["student_id", "application_id"],
            ["tracked_applications.student_id", "tracked_applications.id"],
            ondelete="CASCADE",
        ),
        Index(
            "ix_tracked_application_events_owner_application", "student_id", "application_id", "id"
        ),
        CheckConstraint(_VALID_STAGE, name="ck_tracked_application_event_stage"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    student_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    application_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    stage: Mapped[str] = mapped_column(String(20))
    note: Mapped[str | None] = mapped_column(String(1000))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
