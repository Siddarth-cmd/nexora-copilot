"""Application workspace, immutable snapshots and career calendar."""

from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None

OLD = "'Interested','Preparing','Applied','Assessment','Interview','Offer','Rejected','Withdrawn'"
NEW = OLD + ",'Ready for review','Approved','Offer accepted','Offer declined','Closed'"
UID = "NULLIF(current_setting('request.jwt.claim.sub',true),'')::uuid"


def stages(values):
    for table, constraint in [
        ("tracked_applications", "ck_tracked_application_stage"),
        ("tracked_application_events", "ck_tracked_application_event_stage"),
    ]:
        op.execute(f"ALTER TABLE {table} DROP CONSTRAINT {constraint}")
        op.execute(f"ALTER TABLE {table} ADD CONSTRAINT {constraint} CHECK(stage IN ({values}))")


def ready(rev):
    op.execute(f"""CREATE OR REPLACE FUNCTION nexora_private.schema_current() RETURNS boolean
    LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog
    AS $$ SELECT (SELECT version_num FROM public.alembic_version) = '{rev}' $$""")


def upgrade():
    stages(NEW)
    # Bind the legacy Studio attachment to its owner and allow owner-account
    # cascades without leaving a review that references a deleted application.
    op.execute("ALTER TABLE studio_reviews DROP CONSTRAINT studio_reviews_application_id_fkey")
    op.execute("""ALTER TABLE studio_reviews ADD CONSTRAINT studio_reviews_application_id_fkey
        FOREIGN KEY(student_id,application_id) REFERENCES tracked_applications(student_id,id)
        ON DELETE SET NULL (application_id)""")
    op.execute(
        "ALTER TABLE tracked_applications ADD COLUMN workspace jsonb NOT NULL DEFAULT '{}'::jsonb CHECK(jsonb_typeof(workspace)='object')"
    )
    op.execute("GRANT UPDATE(workspace) ON tracked_applications TO nexora_app")
    # Preserve attachments made using the earlier Studio-to-tracker operation.
    op.execute("""UPDATE tracked_applications a SET workspace=jsonb_build_object('attachments', links.attachments)
        FROM (SELECT student_id,application_id,jsonb_object_agg(kind,jsonb_build_object('id',document_id::text,'version',number)) AS attachments
              FROM (SELECT DISTINCT ON (r.student_id,r.application_id,d.kind)
                  r.student_id,r.application_id,d.kind,r.document_id,r.number
                  FROM studio_reviews r JOIN studio_documents d ON d.student_id=r.student_id AND d.id=r.document_id
                  WHERE r.application_id IS NOT NULL ORDER BY r.student_id,r.application_id,d.kind,r.approved_at DESC NULLS LAST,r.number DESC) chosen
              GROUP BY student_id,application_id) links
        WHERE a.student_id=links.student_id AND a.id=links.application_id""")

    op.execute("""CREATE TABLE application_snapshots (
        id uuid PRIMARY KEY, student_id uuid NOT NULL, application_id uuid NOT NULL,
        kind text NOT NULL CHECK(kind IN ('approval','submission','revocation')),
        payload jsonb NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
        FOREIGN KEY(student_id,application_id) REFERENCES tracked_applications(student_id,id) ON DELETE CASCADE
    )""")
    op.execute(
        "CREATE INDEX application_snapshots_owner ON application_snapshots(student_id,application_id,created_at)"
    )
    op.execute("""CREATE TABLE career_calendar (
        id uuid PRIMARY KEY, student_id uuid NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
        payload jsonb NOT NULL, updated_at timestamptz NOT NULL DEFAULT now()
    )""")
    op.execute("CREATE INDEX career_calendar_owner ON career_calendar(student_id)")
    op.execute("""CREATE TABLE career_notifications (
        student_id uuid NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
        key text NOT NULL, status text NOT NULL CHECK(status IN ('unread','read','dismissed')),
        PRIMARY KEY(student_id,key)
    )""")
    for table in ("application_snapshots", "career_calendar", "career_notifications"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON {table} FROM PUBLIC, anon, authenticated, service_role")
        op.execute(f"GRANT SELECT,INSERT ON {table} TO nexora_app")
        op.execute(
            f"CREATE POLICY own ON {table} FOR ALL TO nexora_app USING(student_id={UID}) WITH CHECK(student_id={UID})"
        )
    op.execute("GRANT UPDATE(payload,updated_at) ON career_calendar TO nexora_app")
    op.execute("GRANT UPDATE(status) ON career_notifications TO nexora_app")
    ready("0013")


def downgrade():
    op.execute("""DO $$ BEGIN IF EXISTS(SELECT 1 FROM application_snapshots)
        OR EXISTS(SELECT 1 FROM career_calendar) OR EXISTS(SELECT 1 FROM career_notifications)
        OR EXISTS(SELECT 1 FROM tracked_applications WHERE workspace<>'{}'::jsonb OR stage NOT IN ('Interested','Preparing','Applied','Assessment','Interview','Offer','Rejected','Withdrawn'))
        OR EXISTS(SELECT 1 FROM tracked_application_events WHERE stage NOT IN ('Interested','Preparing','Applied','Assessment','Interview','Offer','Rejected','Withdrawn'))
        THEN RAISE EXCEPTION 'Preserve Phase 6 application history'; END IF; END $$""")
    op.execute("DROP TABLE career_notifications,career_calendar,application_snapshots")
    op.execute("ALTER TABLE tracked_applications DROP COLUMN workspace")
    stages(OLD)
    op.execute("ALTER TABLE studio_reviews DROP CONSTRAINT studio_reviews_application_id_fkey")
    op.execute("""ALTER TABLE studio_reviews ADD CONSTRAINT studio_reviews_application_id_fkey
        FOREIGN KEY(application_id) REFERENCES tracked_applications(id)""")
    ready("0012")
