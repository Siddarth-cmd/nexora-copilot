"""Allow privacy deletion to erase the stored message context."""

from alembic import op

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None


def ready(rev):
    op.execute(f"""CREATE OR REPLACE FUNCTION nexora_private.schema_current() RETURNS boolean
    LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog
    AS $$ SELECT (SELECT version_num FROM public.alembic_version) = '{rev}' $$""")


def upgrade():
    op.execute("GRANT UPDATE(context) ON copilot_messages TO nexora_app")
    ready("0016")


def downgrade():
    op.execute("REVOKE UPDATE(context) ON copilot_messages FROM nexora_app")
    ready("0015")
