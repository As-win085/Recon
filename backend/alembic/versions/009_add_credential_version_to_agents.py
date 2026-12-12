"""Add credential_version to agents table.

Revision ID: 009_add_credential_version_to_agents
Revises: 008_idempotency_key
Create Date: 2026-12-12 00:00:00.000000
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "009_add_credential_version_to_agents"
down_revision = "008_idempotency_key"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "agents",
        sa.Column(
            "credential_version",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
    )


def downgrade() -> None:
    op.drop_column("agents", "credential_version")
