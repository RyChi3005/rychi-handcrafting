"""slug redirects for merged-away items

Revision ID: 0002
Revises: 0001
"""
import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("slug_history", sa.Column("old_item_id", sa.Integer(), nullable=True))
    op.create_index(op.f("ix_slug_history_old_item_id"), "slug_history", ["old_item_id"])
    op.create_index(op.f("ix_slug_history_slug"), "slug_history", ["slug"])


def downgrade() -> None:
    op.drop_index(op.f("ix_slug_history_slug"), table_name="slug_history")
    op.drop_index(op.f("ix_slug_history_old_item_id"), table_name="slug_history")
    op.drop_column("slug_history", "old_item_id")
