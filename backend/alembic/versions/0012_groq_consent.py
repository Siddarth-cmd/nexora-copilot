"""Separate Groq grant. Existing Gemini grants stay scoped to Google."""

from alembic import op

revision = "0012"
down_revision = "0011"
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
    state("0012", "'resume_processing','external_ai','external_groq'")


def downgrade():
    op.execute("""DO $$ BEGIN IF EXISTS(SELECT FROM profile_consents WHERE consent_type='external_groq') THEN
        RAISE EXCEPTION 'Preserve Groq consent history'; END IF; END $$""")
    state("0011", "'resume_processing','external_ai'")
