"""Phase 7.1: Policy foundation tables.

Creates policies, policy versions, assignments and exceptions.

Key guarantees:
* ``policy_versions`` has a real PostgreSQL UNIQUE (policy_id, version_number)
  constraint (``uq_policy_version_number``).
* Enum-like columns use VARCHAR, matching the ORM models, so enum type
  creation/ordering cannot break a fresh migration.
* Workspace/repository tables are owned by migration
  ``003b_workspaces_repositories``; this migration never creates them.

Revision ID: 004_policy_foundation
Revises: 003b_workspaces_repositories
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID


# revision identifiers, used by Alembic.
revision = "004_policy_foundation"
down_revision = "003b_workspaces_repositories"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())

    if not inspector.has_table("policies"):
        op.create_table(
            "policies",
            sa.Column(
                "id", PostgreSQLUUID(), primary_key=True,
                server_default=sa.text("gen_random_uuid()"),
            ),
            sa.Column("name", sa.String(255), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("policy_key", sa.String(100), nullable=False),
            sa.Column("scope", sa.String(50), nullable=False),
            sa.Column("organization_id", PostgreSQLUUID(), nullable=True),
            sa.Column("workspace_id", PostgreSQLUUID(), nullable=True),
            sa.Column("repository_id", PostgreSQLUUID(), nullable=True),
            sa.Column("status", sa.String(20), nullable=False,
                      server_default="draft"),
            sa.Column("created_by", PostgreSQLUUID(), nullable=True),
            sa.Column("updated_by", PostgreSQLUUID(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                      server_default=sa.text("now()")),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                      server_default=sa.text("now()")),
            sa.ForeignKeyConstraint(
                ["organization_id"], ["organizations.id"], ondelete="CASCADE"
            ),
            sa.ForeignKeyConstraint(
                ["workspace_id"], ["workspaces.id"], ondelete="SET NULL"
            ),
            sa.ForeignKeyConstraint(
                ["repository_id"], ["repositories.id"], ondelete="SET NULL"
            ),
            sa.ForeignKeyConstraint(
                ["created_by"], ["users.id"], ondelete="SET NULL"
            ),
            sa.ForeignKeyConstraint(
                ["updated_by"], ["users.id"], ondelete="SET NULL"
            ),
            sa.UniqueConstraint(
                "policy_key", "scope", "organization_id",
                name="uq_policy_key_scope_org",
            ),
        )
        op.create_index("ix_policies_organization_id", "policies",
                        ["organization_id"])
        op.create_index("ix_policies_workspace_id", "policies", ["workspace_id"])
        op.create_index("ix_policies_repository_id", "policies",
                        ["repository_id"])
        op.create_index("ix_policies_scope_org", "policies",
                        ["scope", "organization_id"])

    if not inspector.has_table("policy_versions"):
        op.create_table(
            "policy_versions",
            sa.Column(
                "id", PostgreSQLUUID(), primary_key=True,
                server_default=sa.text("gen_random_uuid()"),
            ),
            sa.Column("policy_id", PostgreSQLUUID(), nullable=False),
            sa.Column("version_number", sa.Integer(), nullable=False),
            sa.Column("content", sa.Text(), nullable=False),
            sa.Column("structured_rules", sa.JSON(), nullable=False,
                      server_default=sa.text("'{}'::json")),
            sa.Column("severity", sa.String(50), nullable=True),
            sa.Column("enforcement_mode", sa.String(50), nullable=True),
            sa.Column("checksum", sa.String(64), nullable=True),
            sa.Column("status", sa.String(20), nullable=False,
                      server_default="draft"),
            sa.Column("published_by", PostgreSQLUUID(), nullable=True),
            sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                      server_default=sa.text("now()")),
            sa.ForeignKeyConstraint(
                ["policy_id"], ["policies.id"], ondelete="CASCADE"
            ),
            sa.ForeignKeyConstraint(
                ["published_by"], ["users.id"], ondelete="SET NULL"
            ),
            # Real database-level uniqueness (not application-only).
            sa.UniqueConstraint(
                "policy_id", "version_number",
                name="uq_policy_version_number",
            ),
        )
        op.create_index("ix_policy_versions_policy_id", "policy_versions",
                        ["policy_id"])
        op.create_index("ix_policy_versions_policy_status", "policy_versions",
                        ["policy_id", "status"])

    if not inspector.has_table("policy_assignments"):
        op.create_table(
            "policy_assignments",
            sa.Column(
                "id", PostgreSQLUUID(), primary_key=True,
                server_default=sa.text("gen_random_uuid()"),
            ),
            sa.Column("policy_id", PostgreSQLUUID(), nullable=False),
            sa.Column("organization_id", PostgreSQLUUID(), nullable=True),
            sa.Column("workspace_id", PostgreSQLUUID(), nullable=True),
            sa.Column("repository_id", PostgreSQLUUID(), nullable=True),
            sa.Column("is_active", sa.Boolean(), nullable=False,
                      server_default="true"),
            sa.Column("assigned_by", PostgreSQLUUID(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                      server_default=sa.text("now()")),
            sa.ForeignKeyConstraint(
                ["policy_id"], ["policies.id"], ondelete="CASCADE"
            ),
            sa.ForeignKeyConstraint(
                ["organization_id"], ["organizations.id"], ondelete="CASCADE"
            ),
            sa.ForeignKeyConstraint(
                ["workspace_id"], ["workspaces.id"], ondelete="SET NULL"
            ),
            sa.ForeignKeyConstraint(
                ["repository_id"], ["repositories.id"], ondelete="SET NULL"
            ),
            sa.ForeignKeyConstraint(
                ["assigned_by"], ["users.id"], ondelete="SET NULL"
            ),
            sa.UniqueConstraint(
                "policy_id", "organization_id", "workspace_id",
                "repository_id", name="uq_policy_assignment_scope",
            ),
        )
        op.create_index("ix_policy_assignments_policy_id", "policy_assignments",
                        ["policy_id"])
        op.create_index("ix_policy_assignments_organization_id",
                        "policy_assignments", ["organization_id"])
        op.create_index("ix_policy_assignments_workspace_id",
                        "policy_assignments", ["workspace_id"])
        op.create_index("ix_policy_assignments_repository_id",
                        "policy_assignments", ["repository_id"])

    if not inspector.has_table("policy_exceptions"):
        op.create_table(
            "policy_exceptions",
            sa.Column(
                "id", PostgreSQLUUID(), primary_key=True,
                server_default=sa.text("gen_random_uuid()"),
            ),
            sa.Column("policy_id", PostgreSQLUUID(), nullable=False),
            sa.Column("policy_version_id", PostgreSQLUUID(), nullable=True),
            sa.Column("organization_id", PostgreSQLUUID(), nullable=True),
            sa.Column("workspace_id", PostgreSQLUUID(), nullable=True),
            sa.Column("repository_id", PostgreSQLUUID(), nullable=True),
            sa.Column("reason", sa.Text(), nullable=False),
            sa.Column("requested_by", PostgreSQLUUID(), nullable=False),
            sa.Column("approved_by", PostgreSQLUUID(), nullable=True),
            sa.Column("status", sa.String(20), nullable=False,
                      server_default="pending"),
            sa.Column("starts_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                      server_default=sa.text("now()")),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                      server_default=sa.text("now()")),
            sa.ForeignKeyConstraint(
                ["policy_id"], ["policies.id"], ondelete="CASCADE"
            ),
            sa.ForeignKeyConstraint(
                ["policy_version_id"], ["policy_versions.id"],
                ondelete="SET NULL",
            ),
            sa.ForeignKeyConstraint(
                ["organization_id"], ["organizations.id"], ondelete="CASCADE"
            ),
            sa.ForeignKeyConstraint(
                ["workspace_id"], ["workspaces.id"], ondelete="SET NULL"
            ),
            sa.ForeignKeyConstraint(
                ["repository_id"], ["repositories.id"], ondelete="SET NULL"
            ),
            sa.ForeignKeyConstraint(
                ["requested_by"], ["users.id"], ondelete="SET NULL"
            ),
            sa.ForeignKeyConstraint(
                ["approved_by"], ["users.id"], ondelete="SET NULL"
            ),
        )
        op.create_index("ix_policy_exceptions_policy_id", "policy_exceptions",
                        ["policy_id"])
        op.create_index("ix_policy_exceptions_organization_id",
                        "policy_exceptions", ["organization_id"])
        op.create_index("ix_policy_exceptions_status", "policy_exceptions",
                        ["status"])


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    for table in (
        "policy_exceptions",
        "policy_assignments",
        "policy_versions",
        "policies",
    ):
        if inspector.has_table(table):
            op.drop_table(table)
