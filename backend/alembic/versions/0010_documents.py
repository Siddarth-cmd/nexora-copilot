"""Immutable studio versions and private approvals."""

from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def ready(rev):
    op.execute(f"""CREATE OR REPLACE FUNCTION nexora_private.schema_current() RETURNS boolean
    LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog
    AS $$ SELECT (SELECT version_num FROM public.alembic_version) = '{rev}' $$""")


def upgrade():
    op.execute("""CREATE TABLE studio_documents(
    id uuid PRIMARY KEY,student_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    kind text NOT NULL CHECK(kind IN ('resume','letter')),job_id uuid REFERENCES opportunities(id),
    title text NOT NULL,head int NOT NULL DEFAULT 0, archived boolean NOT NULL DEFAULT false,
    request_id uuid NOT NULL,created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE(student_id,request_id),UNIQUE(student_id,id))""")
    op.execute("""CREATE TABLE studio_versions(
    student_id uuid NOT NULL,document_id uuid NOT NULL,number int NOT NULL CHECK(number>0),
    content jsonb NOT NULL,digest text NOT NULL,created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY(student_id,document_id,number),
    FOREIGN KEY(student_id,document_id) REFERENCES studio_documents(student_id,id) ON DELETE CASCADE)""")
    op.execute("""CREATE TABLE studio_reviews(
    student_id uuid NOT NULL,document_id uuid NOT NULL,number int NOT NULL,
    digest text NOT NULL,report jsonb NOT NULL,approved_at timestamptz,application_id uuid REFERENCES tracked_applications(id),
    PRIMARY KEY(student_id,document_id,number),
    FOREIGN KEY(student_id,document_id,number) REFERENCES studio_versions(student_id,document_id,number) ON DELETE CASCADE)""")
    for table in ["studio_documents", "studio_versions", "studio_reviews"]:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"""CREATE POLICY own ON {table} FOR ALL TO nexora_app
        USING(student_id=NULLIF(current_setting('request.jwt.claim.sub',true),'')::uuid)
        WITH CHECK(student_id=NULLIF(current_setting('request.jwt.claim.sub',true),'')::uuid)""")
        op.execute(f"GRANT SELECT,INSERT ON {table} TO nexora_app")
    op.execute("GRANT UPDATE(head,archived) ON studio_documents TO nexora_app")
    op.execute("GRANT UPDATE(report,approved_at,application_id) ON studio_reviews TO nexora_app")
    ready("0010")


def downgrade():
    op.execute("""DO $$ BEGIN IF EXISTS(SELECT 1 FROM studio_documents) THEN
        RAISE EXCEPTION 'Cannot discard studio records'; END IF; END $$""")
    op.execute("DROP TABLE studio_reviews,studio_versions,studio_documents")
    ready("0009")
