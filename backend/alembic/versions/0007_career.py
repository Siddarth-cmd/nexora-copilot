"""Extend the RLS-protected profile without copying any facts."""

from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def readiness(version):
    op.execute(f"""
        CREATE OR REPLACE FUNCTION nexora_private.schema_current() RETURNS boolean
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog
        AS $$ SELECT (SELECT version_num FROM public.alembic_version) = '{version}' $$
    """)


def upgrade():
    op.execute("""
        ALTER TABLE profiles
          ADD COLUMN details jsonb NOT NULL DEFAULT '{}' CHECK (jsonb_typeof(details)='object'),
          ADD COLUMN preferences jsonb NOT NULL DEFAULT '{}' CHECK (jsonb_typeof(preferences)='object'),
          ADD COLUMN onboarding_step integer NOT NULL DEFAULT 1 CHECK (onboarding_step BETWEEN 1 AND 6),
          ADD COLUMN grading_scale numeric(5,2) NOT NULL DEFAULT 10 CHECK (grading_scale BETWEEN 1 AND 100),
          DROP CONSTRAINT ck_profiles_cgpa,
          ALTER COLUMN cgpa TYPE numeric(5,2)
    """)
    op.execute(
        "ALTER TABLE profiles ADD CONSTRAINT ck_profiles_grade CHECK (cgpa BETWEEN 0 AND grading_scale)"
    )
    readiness("0007")


def downgrade():
    op.execute("""
        DO $$ BEGIN
          IF EXISTS (SELECT 1 FROM profiles WHERE details <> '{}' OR preferences <> '{}'
                     OR onboarding_step <> 1 OR grading_scale <> 10) THEN
            RAISE EXCEPTION 'Cannot discard career data';
          END IF;
        END $$
    """)
    op.execute("""
        ALTER TABLE profiles DROP CONSTRAINT ck_profiles_grade,
          DROP COLUMN grading_scale, DROP COLUMN details, DROP COLUMN preferences,
          DROP COLUMN onboarding_step, ALTER COLUMN cgpa TYPE numeric(4,2),
          ADD CONSTRAINT ck_profiles_cgpa CHECK (cgpa BETWEEN 0 AND 10)
    """)
    readiness("0006")
