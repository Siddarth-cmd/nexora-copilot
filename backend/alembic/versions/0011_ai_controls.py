"""Separate external processing consent and private, content-free usage history."""

from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def state(version, allowed):
    op.execute("ALTER TABLE profile_consents DROP CONSTRAINT ck_profile_consents_supported_type")
    op.execute(
        f"ALTER TABLE profile_consents ADD CONSTRAINT ck_profile_consents_supported_type CHECK(consent_type IN ({allowed}))"
    )
    op.execute(f"""CREATE OR REPLACE FUNCTION nexora_private.schema_current() RETURNS boolean
    LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog
    AS $$ SELECT (SELECT version_num FROM public.alembic_version) = '{version}' $$""")


def upgrade():
    state("0011", "'resume_processing','external_ai'")
    op.execute("""CREATE TABLE ai_usage(id uuid PRIMARY KEY, student_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    operation text NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),metadata jsonb)""")
    op.execute("CREATE INDEX ai_usage_owner ON ai_usage(student_id,created_at DESC)")
    op.execute("ALTER TABLE ai_usage ENABLE ROW LEVEL SECURITY")
    op.execute("""CREATE POLICY own ON ai_usage FOR ALL TO nexora_app
    USING(student_id=NULLIF(current_setting('request.jwt.claim.sub',true),'')::uuid)
    WITH CHECK(student_id=NULLIF(current_setting('request.jwt.claim.sub',true),'')::uuid)""")
    op.execute("GRANT SELECT,INSERT,UPDATE(metadata) ON ai_usage TO nexora_app")


def downgrade():
    op.execute("""DO $$ BEGIN IF EXISTS(SELECT FROM ai_usage) OR EXISTS(SELECT FROM profile_consents WHERE consent_type='external_ai') THEN
        RAISE EXCEPTION 'Preserve consent and usage history'; END IF; END $$""")
    op.execute("DROP TABLE ai_usage")
    state("0010", "'resume_processing'")
