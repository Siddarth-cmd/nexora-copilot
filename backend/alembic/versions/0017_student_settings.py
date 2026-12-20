"""Owner-scoped persistent operational settings."""

from alembic import op

revision = "0017"
down_revision = "0016"
branch_labels = None
depends_on = None


def ready(rev):
    op.execute(f"""CREATE OR REPLACE FUNCTION nexora_private.schema_current() RETURNS boolean
    LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog
    AS $$ SELECT (SELECT version_num FROM public.alembic_version) = '{rev}' $$""")


def upgrade():
    op.execute("""CREATE TABLE student_settings (
      student_id uuid PRIMARY KEY REFERENCES profiles(id) ON DELETE CASCADE,
      provider text NOT NULL DEFAULT 'default' CHECK(provider IN ('default','groq','gemini','deterministic')),
      timezone text NOT NULL DEFAULT 'Asia/Kolkata',
      interview_difficulty text NOT NULL DEFAULT 'intermediate' CHECK(interview_difficulty IN ('beginner','intermediate','advanced')),
      interview_feedback text NOT NULL DEFAULT 'practice' CHECK(interview_feedback IN ('practice','simulation')),
      show_notifications boolean NOT NULL DEFAULT true,
      updated_at timestamptz NOT NULL DEFAULT now())""")
    op.execute("ALTER TABLE student_settings ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE student_settings FORCE ROW LEVEL SECURITY")
    op.execute("""CREATE POLICY own ON student_settings FOR ALL TO nexora_app
      USING(student_id=NULLIF(current_setting('request.jwt.claim.sub',true),'')::uuid)
      WITH CHECK(student_id=NULLIF(current_setting('request.jwt.claim.sub',true),'')::uuid)""")
    op.execute("GRANT SELECT,INSERT,UPDATE ON student_settings TO nexora_app")
    ready("0017")


def downgrade():
    op.execute("""DO $$ BEGIN IF EXISTS (SELECT 1 FROM student_settings) THEN
      RAISE EXCEPTION 'Refusing rollback while student settings exist'; END IF; END $$""")
    op.execute("DROP TABLE student_settings")
    ready("0016")
