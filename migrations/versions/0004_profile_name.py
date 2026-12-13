"""Add an optional display name without changing existing account identifiers."""
from alembic import op
import sqlalchemy as sa

revision = "0004_profile_name"
down_revision = "0003_alpha_security"
branch_labels = depends_on = None


def upgrade():
    op.add_column("user", sa.Column("display_name", sa.String(80), nullable=False, server_default=""))


def downgrade():
    with op.batch_alter_table("user") as batch:
        batch.drop_column("display_name")
