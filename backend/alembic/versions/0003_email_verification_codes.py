"""Phase 10+: email_verification_codes for 6-digit login OTP

Revision ID: 0003_email_otp
Revises: 0002_domain_tables
Create Date: 2026-12-10
"""
from alembic import op
import sqlalchemy as sa

revision = "0003_email_otp"
down_revision = "0002_domain_tables"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "email_verification_codes",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("code_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_evc_user", "email_verification_codes", ["user_id"])
    op.create_index("idx_evc_expires", "email_verification_codes", ["expires_at"])


def downgrade() -> None:
    op.drop_index("idx_evc_expires", table_name="email_verification_codes")
    op.drop_index("idx_evc_user", table_name="email_verification_codes")
    op.drop_table("email_verification_codes")
