"""Version metadata and review events on existing student-owned rows."""

from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None
OWNER = "student_id = NULLIF(current_setting('request.jwt.claim.sub', true), '')::uuid"


def version(enabled):
    kinds = "'education','skill','project','experience','achievement','certification'"
    if enabled:
        kinds += ",'professional'"
    op.execute("ALTER TABLE profile_facts DROP CONSTRAINT ck_profile_facts_type")
    op.execute(
        f"ALTER TABLE profile_facts ADD CONSTRAINT ck_profile_facts_type CHECK(fact_type IN ({kinds}))"
    )
    target = "0008" if enabled else "0007"
    op.execute(f"""CREATE OR REPLACE FUNCTION nexora_private.schema_current() RETURNS boolean
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog
        AS $$ SELECT (SELECT version_num FROM public.alembic_version) = '{target}' $$""")


def upgrade():
    op.execute("""ALTER TABLE resumes ADD COLUMN fingerprint text,
      ADD COLUMN report jsonb NOT NULL DEFAULT '{}' CHECK(jsonb_typeof(report)='object'),
      ADD COLUMN active boolean NOT NULL DEFAULT false,
      ADD COLUMN archived_at timestamptz,
      ADD CONSTRAINT ck_resume_active CHECK(NOT active OR archived_at IS NULL)""")
    op.execute(
        "CREATE UNIQUE INDEX uq_resume_digest ON resumes(student_id,fingerprint) WHERE fingerprint IS NOT NULL"
    )
    op.execute("CREATE UNIQUE INDEX uq_resume_active ON resumes(student_id) WHERE active")
    op.execute(
        f"CREATE POLICY resumes_update_own ON resumes FOR UPDATE USING ({OWNER}) WITH CHECK ({OWNER})"
    )
    op.execute("GRANT UPDATE(report,active,archived_at) ON resumes TO nexora_app")
    op.execute("""ALTER TABLE profile_facts ADD COLUMN decisions jsonb NOT NULL DEFAULT '[]'
           CHECK(jsonb_typeof(decisions)='array')""")
    version(True)


def downgrade():
    op.execute("""DO $$ BEGIN
      IF EXISTS(SELECT 1 FROM resumes WHERE fingerprint IS NOT NULL OR report <> '{}' OR active OR archived_at IS NOT NULL)
      OR EXISTS(SELECT 1 FROM profile_facts WHERE decisions <> '[]') THEN
        RAISE EXCEPTION 'Cannot discard resume review history';
      END IF;
    END $$""")
    version(False)
    op.execute("DROP POLICY resumes_update_own ON resumes")
    op.execute(
        "ALTER TABLE resumes DROP COLUMN fingerprint,DROP COLUMN report,DROP COLUMN active,DROP COLUMN archived_at"
    )
    op.execute("ALTER TABLE profile_facts DROP COLUMN decisions")
