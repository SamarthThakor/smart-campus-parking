"""Store short-lived email verification challenges."""

from alembic import op
import sqlalchemy as sa

revision = "0005_email_codes"
down_revision = "0004_profile_name"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "email_code",
        sa.Column("key_hash", sa.String(64), primary_key=True),
        sa.Column("binding_hash", sa.String(64), nullable=False),
        sa.Column("code_hash", sa.String(64), nullable=False),
        sa.Column("issued_at", sa.Integer, nullable=False),
        sa.Column("expires_at", sa.Integer, nullable=False),
        sa.Column("attempts_left", sa.Integer, nullable=False),
    )
    op.create_index("ix_email_code_expiry", "email_code", ["expires_at"])


def downgrade():
    op.drop_table("email_code")
