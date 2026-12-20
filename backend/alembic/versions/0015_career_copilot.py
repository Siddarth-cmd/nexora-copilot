"""Persistent career Copilot, confirmed action proposals and learning plans."""

from alembic import op

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None
UID = "NULLIF(current_setting('request.jwt.claim.sub',true),'')::uuid"


def ready(rev):
    op.execute(f"""CREATE OR REPLACE FUNCTION nexora_private.schema_current() RETURNS boolean
    LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog
    AS $$ SELECT (SELECT version_num FROM public.alembic_version) = '{rev}' $$""")


def upgrade():
    op.execute("""CREATE TABLE copilot_conversations(
        id uuid PRIMARY KEY, student_id uuid NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
        title text NOT NULL, context jsonb NOT NULL, archived boolean NOT NULL DEFAULT false,
        deleted_at timestamptz, created_at timestamptz NOT NULL DEFAULT now(),
        updated_at timestamptz NOT NULL DEFAULT now(), UNIQUE(student_id,id))""")
    op.execute("""CREATE TABLE copilot_messages(
        id uuid PRIMARY KEY, student_id uuid NOT NULL, conversation_id uuid NOT NULL,
        request_id uuid NOT NULL, role text NOT NULL CHECK(role IN ('student','assistant')),
        content text NOT NULL, status text NOT NULL CHECK(status IN ('complete','pending','failed','cancelled','deleted')),
        attempt uuid, context jsonb NOT NULL, result jsonb NOT NULL DEFAULT '{}'::jsonb,
        created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
        FOREIGN KEY(student_id,conversation_id) REFERENCES copilot_conversations(student_id,id) ON DELETE CASCADE,
        UNIQUE(student_id,conversation_id,request_id,role))""")
    op.execute("""CREATE TABLE career_goals(
        student_id uuid PRIMARY KEY REFERENCES profiles(id) ON DELETE CASCADE,
        revision integer NOT NULL DEFAULT 1, config jsonb NOT NULL, updated_at timestamptz NOT NULL DEFAULT now())""")
    op.execute("""CREATE TABLE career_roadmaps(
        id uuid PRIMARY KEY, student_id uuid NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
        title text NOT NULL, status text NOT NULL CHECK(status IN ('active','paused','archived')),
        revision integer NOT NULL CHECK(revision>0), context jsonb NOT NULL, activities jsonb NOT NULL,
        created_at timestamptz NOT NULL DEFAULT now(),updated_at timestamptz NOT NULL DEFAULT now(),
        UNIQUE(student_id,id))""")
    op.execute(
        "CREATE UNIQUE INDEX one_active_roadmap ON career_roadmaps(student_id) WHERE status='active'"
    )
    op.execute("""CREATE TABLE career_roadmap_revisions(
        student_id uuid NOT NULL, roadmap_id uuid NOT NULL, revision integer NOT NULL,
        snapshot jsonb NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
        PRIMARY KEY(student_id,roadmap_id,revision),
        FOREIGN KEY(student_id,roadmap_id) REFERENCES career_roadmaps(student_id,id) ON DELETE CASCADE)""")
    op.execute("""CREATE TABLE copilot_proposals(
        id uuid PRIMARY KEY, student_id uuid NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
        conversation_id uuid, kind text NOT NULL, request_id uuid NOT NULL, payload jsonb NOT NULL,
        fingerprint text NOT NULL, status text NOT NULL CHECK(status IN ('proposed','confirmed','executed','failed','expired','cancelled')),
        result jsonb, created_at timestamptz NOT NULL DEFAULT now(),updated_at timestamptz NOT NULL DEFAULT now(),
        FOREIGN KEY(student_id,conversation_id) REFERENCES copilot_conversations(student_id,id) ON DELETE CASCADE,
        UNIQUE(student_id,request_id))""")
    op.execute("""CREATE TABLE career_dismissals(
        student_id uuid NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
        key text NOT NULL, dismissed boolean NOT NULL, PRIMARY KEY(student_id,key))""")
    for table, columns in (
        ("copilot_conversations", "student_id,updated_at DESC"),
        ("copilot_messages", "student_id,conversation_id,created_at"),
        ("career_roadmaps", "student_id,updated_at DESC"),
        ("copilot_proposals", "student_id,created_at DESC"),
    ):
        op.execute(f"CREATE INDEX {table}_owner ON {table}({columns})")
    for table in (
        "copilot_conversations",
        "copilot_messages",
        "career_goals",
        "career_roadmaps",
        "career_roadmap_revisions",
        "copilot_proposals",
        "career_dismissals",
    ):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON {table} FROM PUBLIC,anon,authenticated,service_role")
        op.execute(f"GRANT SELECT,INSERT ON {table} TO nexora_app")
        op.execute(
            f"CREATE POLICY own ON {table} FOR ALL TO nexora_app USING(student_id={UID}) WITH CHECK(student_id={UID})"
        )
    for table, cols in (
        ("copilot_conversations", "title,context,archived,deleted_at,updated_at"),
        ("copilot_messages", "content,status,attempt,result,updated_at"),
        ("career_goals", "revision,config,updated_at"),
        ("career_roadmaps", "title,status,revision,context,activities,updated_at"),
        ("copilot_proposals", "status,result,updated_at"),
        ("career_dismissals", "dismissed"),
    ):
        op.execute(f"GRANT UPDATE({cols}) ON {table} TO nexora_app")
    ready("0015")


def downgrade():
    op.execute("""DO $$ BEGIN IF EXISTS(SELECT 1 FROM copilot_conversations)
      OR EXISTS(SELECT 1 FROM career_goals) OR EXISTS(SELECT 1 FROM career_roadmaps)
      OR EXISTS(SELECT 1 FROM copilot_proposals) OR EXISTS(SELECT 1 FROM career_dismissals)
      THEN RAISE EXCEPTION 'Preserve Copilot and roadmap records'; END IF; END $$""")
    op.execute(
        "DROP TABLE copilot_messages,copilot_proposals,copilot_conversations,career_roadmap_revisions,career_roadmaps,career_goals,career_dismissals"
    )
    ready("0014")
