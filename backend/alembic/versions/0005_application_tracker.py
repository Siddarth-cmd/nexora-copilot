"""Persist manually tracked applications and their history."""

import sqlalchemy as sa

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

CURRENT_UID = "NULLIF(current_setting('request.jwt.claim.sub', true), '')::uuid"
STAGES = "'Interested', 'Preparing', 'Applied', 'Assessment', 'Interview', 'Offer', 'Rejected', 'Withdrawn'"


def upgrade() -> None:
    op.create_table(
        "tracked_applications",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "student_id",
            sa.Uuid(),
            sa.ForeignKey("profiles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("company", sa.String(200), nullable=False),
        sa.Column("role", sa.String(200), nullable=False),
        sa.Column("deadline", sa.Date()),
        sa.Column("posting_url", sa.String(2048)),
        sa.Column("stage", sa.String(20), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("student_id", "id"),
        sa.CheckConstraint(f"stage IN ({STAGES})", name="ck_tracked_application_stage"),
    )
    op.create_index(
        "ix_tracked_applications_student_updated",
        "tracked_applications",
        ["student_id", "updated_at"],
    )
    op.create_table(
        "tracked_application_events",
        sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column("student_id", sa.Uuid(), nullable=False),
        sa.Column("application_id", sa.Uuid(), nullable=False),
        sa.Column("stage", sa.String(20), nullable=False),
        sa.Column("note", sa.String(1000)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["student_id", "application_id"],
            ["tracked_applications.student_id", "tracked_applications.id"],
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(f"stage IN ({STAGES})", name="ck_tracked_application_event_stage"),
    )
    op.create_index(
        "ix_tracked_application_events_owner_application",
        "tracked_application_events",
        ["student_id", "application_id", "id"],
    )
    for table in ("tracked_applications", "tracked_application_events"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON {table} FROM PUBLIC, anon, authenticated, service_role")
        op.execute(f"GRANT SELECT, INSERT ON {table} TO nexora_app")
        op.execute(
            f"CREATE POLICY select_own ON {table} FOR SELECT TO nexora_app USING (student_id = {CURRENT_UID})"
        )
        op.execute(
            f"CREATE POLICY insert_own ON {table} FOR INSERT TO nexora_app WITH CHECK (student_id = {CURRENT_UID})"
        )
    op.execute(
        "GRANT UPDATE (company, role, deadline, posting_url, stage, updated_at) "
        "ON tracked_applications TO nexora_app"
    )
    op.execute(
        "CREATE POLICY update_own ON tracked_applications FOR UPDATE TO nexora_app "
        f"USING (student_id = {CURRENT_UID}) WITH CHECK (student_id = {CURRENT_UID})"
    )


def downgrade() -> None:
    op.drop_table("tracked_application_events")
    op.drop_table("tracked_applications")
