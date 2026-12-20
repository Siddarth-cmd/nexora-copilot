"""Private opportunities and versioned match snapshots."""

from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def ready(rev):
    op.execute(f"""CREATE OR REPLACE FUNCTION nexora_private.schema_current() RETURNS boolean
    LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog
    AS $$ SELECT (SELECT version_num FROM public.alembic_version) = '{rev}' $$""")


def upgrade():
    op.execute("""CREATE TABLE opportunities (
    id uuid PRIMARY KEY, student_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    source text NOT NULL CHECK(source IN ('manual','Remotive')), external_id text NOT NULL,
    job jsonb NOT NULL CHECK(jsonb_typeof(job)='object'), revision integer NOT NULL DEFAULT 1 CHECK(revision>0),
    saved boolean NOT NULL DEFAULT false, archived boolean NOT NULL DEFAULT false,
    result jsonb, application_id uuid REFERENCES tracked_applications(id) ON DELETE SET NULL,
    snapshot jsonb, created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE(student_id,source,external_id))""")
    op.execute(
        "CREATE INDEX opportunities_owner ON opportunities(student_id,archived,created_at DESC)"
    )
    op.execute("ALTER TABLE opportunities ENABLE ROW LEVEL SECURITY")
    op.execute("""CREATE POLICY own_opportunities ON opportunities FOR ALL TO nexora_app
    USING(student_id=NULLIF(current_setting('request.jwt.claim.sub',true),'')::uuid)
    WITH CHECK(student_id=NULLIF(current_setting('request.jwt.claim.sub',true),'')::uuid)""")
    op.execute(
        "GRANT SELECT,INSERT,UPDATE(job,revision,saved,archived,result,application_id,snapshot) ON opportunities TO nexora_app"
    )
    ready("0009")


def downgrade():
    op.execute("""DO $$ BEGIN IF EXISTS(SELECT 1 FROM opportunities) THEN
        RAISE EXCEPTION 'Cannot discard student opportunities'; END IF; END $$""")
    op.execute("DROP TABLE opportunities")
    ready("0008")
