"""Add LIU Post destinations and raise simulated lot capacities to 100."""

from alembic import op

from app.campus_catalog_v1 import apply_campus_catalog


revision = "0006_campus_catalog"
down_revision = "0005_email_codes"
branch_labels = None
depends_on = None


def upgrade():
    apply_campus_catalog(op.get_bind())


def downgrade():
    raise RuntimeError("Restore a pre-upgrade backup to roll back the campus catalog.")
