"""Add idempotency key to execution requests.

Revision ID: 008_idempotency_key
Revises: 007_executed_authorization
Create Date: 2026-12-11 16:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "008_idempotency_key"
down_revision = "007_executed_authorization"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Add idempotency_key column to execution_requests table
    op.add_column(
        "execution_requests",
        sa.Column(
            "idempotency_key",
            sa.String(255),
            nullable=True,
        ),
    )


def downgrade() -> None:
    # Remove idempotency_key column from execution_requests table
    op.drop_column("execution_requests", "idempotency_key")