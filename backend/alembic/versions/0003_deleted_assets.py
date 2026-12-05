"""deleted assets: Immich assets sync must not re-import

Revision ID: 0003
Revises: 0002
"""
import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "deleted_assets",
        sa.Column("immich_asset_id", sa.String(length=64), nullable=False),
        sa.Column(
            "deleted_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.PrimaryKeyConstraint("immich_asset_id"),
    )


def downgrade() -> None:
    op.drop_table("deleted_assets")
