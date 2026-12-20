"""Allow the application to check compatibility without reading migration metadata."""

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE FUNCTION nexora_private.schema_current() RETURNS boolean
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog
        AS $$ SELECT (SELECT version_num FROM public.alembic_version) = '0006' $$
    """)
    op.execute("REVOKE ALL ON FUNCTION nexora_private.schema_current() FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION nexora_private.schema_current() TO nexora_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION IF EXISTS nexora_private.schema_current()")
