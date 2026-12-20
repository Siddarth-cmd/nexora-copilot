"""Persistent adaptive interview sessions and immutable answer turns."""

from alembic import op

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None
UID = "NULLIF(current_setting('request.jwt.claim.sub',true),'')::uuid"


def ready(rev):
    op.execute(f"""CREATE OR REPLACE FUNCTION nexora_private.schema_current() RETURNS boolean
    LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog
    AS $$ SELECT (SELECT version_num FROM public.alembic_version) = '{rev}' $$""")


def upgrade():
    op.execute("""CREATE TABLE interview_sessions(
        id uuid PRIMARY KEY, student_id uuid NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
        request_id uuid NOT NULL, status text NOT NULL CHECK(status IN ('draft','in_progress','paused','completed','abandoned')),
        config jsonb NOT NULL, context jsonb NOT NULL, question_pool jsonb NOT NULL,
        current_question jsonb, draft jsonb NOT NULL DEFAULT '{}'::jsonb,
        revision integer NOT NULL DEFAULT 1 CHECK(revision>0),
        elapsed_seconds integer NOT NULL DEFAULT 0 CHECK(elapsed_seconds>=0),
        active_since timestamptz, report jsonb, recommendations jsonb NOT NULL DEFAULT '[]'::jsonb,
        created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
        UNIQUE(student_id,id), UNIQUE(student_id,request_id),
        CHECK(status <> 'completed' OR report IS NOT NULL))""")
    op.execute("""CREATE TABLE interview_turns(
        id uuid PRIMARY KEY, student_id uuid NOT NULL, session_id uuid NOT NULL,
        ordinal integer NOT NULL CHECK(ordinal>0), question_id text NOT NULL,
        question jsonb NOT NULL, response jsonb NOT NULL, evaluation jsonb NOT NULL,
        created_at timestamptz NOT NULL DEFAULT now(),
        FOREIGN KEY(student_id,session_id) REFERENCES interview_sessions(student_id,id) ON DELETE CASCADE,
        UNIQUE(student_id,session_id,ordinal), UNIQUE(student_id,session_id,question_id))""")
    op.execute(
        "CREATE INDEX interview_owner_updated ON interview_sessions(student_id,updated_at DESC)"
    )
    for table in ("interview_sessions", "interview_turns"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON {table} FROM PUBLIC, anon, authenticated, service_role")
        op.execute(f"GRANT SELECT,INSERT ON {table} TO nexora_app")
        op.execute(
            f"CREATE POLICY own ON {table} FOR ALL TO nexora_app USING(student_id={UID}) WITH CHECK(student_id={UID})"
        )
    op.execute(
        "GRANT UPDATE(status,current_question,draft,revision,elapsed_seconds,active_since,report,recommendations,updated_at) ON interview_sessions TO nexora_app"
    )
    ready("0014")


def downgrade():
    op.execute("""DO $$ BEGIN IF EXISTS(SELECT 1 FROM interview_sessions)
    THEN RAISE EXCEPTION 'Preserve interview history'; END IF; END $$""")
    op.execute("DROP TABLE interview_turns,interview_sessions")
    ready("0013")
