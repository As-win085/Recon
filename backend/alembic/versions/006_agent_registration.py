"""Phase 8: Agent registration and identity.

Creates the ``agents`` table and links agents to owners (users).

Revision ID: 006_agent_registration
Revises: 005_phase7_audit_immutability
Branch Labels: None
Depends On: None
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID


# revision identifiers, used by Alembic.
revision = "006_agent_registration"
down_revision = "005_phase7_audit_immutability"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "agents",
        sa.Column(
            "id",
            PostgreSQLUUID(),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("owner_id", PostgreSQLUUID(), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column(
            "kind",
            sa.String(50),
            nullable=False,
            server_default="coding",
        ),
        sa.Column(
            "capabilities",
            sa.JSON(),
            nullable=False,
            server_default=sa.text("'{}'::json"),
        ),
        sa.Column(
            "credential_hash",
            sa.String(255),
            nullable=False,
        ),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default="true",
        ),
        sa.Column(
            "last_activity_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["owner_id"], ["users.id"], ondelete="CASCADE"
        ),
    )
    op.create_index(
        "ix_agents_owner_id",
        "agents",
        ["owner_id"],
    )
    op.create_index(
        "ix_agents_name_kind",
        "agents",
        ["name", "kind"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_table("agents")