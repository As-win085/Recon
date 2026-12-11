"""Phase 6.4: Workspace and repository tables.

Creates the workspace/repository hierarchy that policy scoping depends on.
These models existed without a migration; adding them here fixes the foreign
keys referenced by the Phase 7 policy tables. Migration 004 deliberately does
**not** create or recreate these tables.

Revision ID: 003b_workspaces_repositories
Revises: 003_organizations_management
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "003b_workspaces_repositories"
down_revision = "003_organizations_management"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())

    if not inspector.has_table("workspaces"):
        op.create_table(
            "workspaces",
            sa.Column("id", sa.Uuid(), nullable=False),
            sa.Column("name", sa.String(200), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("organization_id", sa.Uuid(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                      server_default=sa.text("now()")),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                      server_default=sa.text("now()")),
            sa.ForeignKeyConstraint(
                ["organization_id"], ["organizations.id"], ondelete="CASCADE"
            ),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(
            "ix_workspaces_organization_id", "workspaces", ["organization_id"]
        )

    if not inspector.has_table("workspace_members"):
        op.create_table(
            "workspace_members",
            sa.Column("id", sa.Uuid(), nullable=False),
            sa.Column("workspace_id", sa.Uuid(), nullable=False),
            sa.Column("user_id", sa.Uuid(), nullable=False),
            sa.Column("role", sa.String(50), nullable=False,
                      server_default="member"),
            sa.Column("status", sa.String(20), nullable=False,
                      server_default="active"),
            sa.Column("joined_at", sa.DateTime(timezone=True), nullable=False,
                      server_default=sa.text("now()")),
            sa.Column("left_at", sa.DateTime(timezone=True), nullable=True),
            sa.ForeignKeyConstraint(
                ["workspace_id"], ["workspaces.id"], ondelete="CASCADE"
            ),
            sa.ForeignKeyConstraint(
                ["user_id"], ["users.id"], ondelete="CASCADE"
            ),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(
            "ix_workspace_members_workspace_id",
            "workspace_members",
            ["workspace_id"],
        )
        op.create_index(
            "ix_workspace_members_user_id", "workspace_members", ["user_id"]
        )

    if not inspector.has_table("repositories"):
        op.create_table(
            "repositories",
            sa.Column("id", sa.Uuid(), nullable=False),
            sa.Column("name", sa.String(200), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("workspace_id", sa.Uuid(), nullable=False),
            sa.Column("default_branch", sa.String(100), nullable=True,
                      server_default="main"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                      server_default=sa.text("now()")),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                      server_default=sa.text("now()")),
            sa.ForeignKeyConstraint(
                ["workspace_id"], ["workspaces.id"], ondelete="CASCADE"
            ),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(
            "ix_repositories_workspace_id", "repositories", ["workspace_id"]
        )

    if not inspector.has_table("repository_commits"):
        op.create_table(
            "repository_commits",
            sa.Column("id", sa.Uuid(), nullable=False),
            sa.Column("repository_id", sa.Uuid(), nullable=False),
            sa.Column("commit_hash", sa.String(40), nullable=False),
            sa.Column("author", sa.String(255), nullable=True),
            sa.Column("message", sa.Text(), nullable=True),
            sa.Column("committed_at", sa.DateTime(timezone=True), nullable=False,
                      server_default=sa.text("now()")),
            sa.ForeignKeyConstraint(
                ["repository_id"], ["repositories.id"], ondelete="CASCADE"
            ),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(
            "ix_repository_commits_repository_id",
            "repository_commits",
            ["repository_id"],
        )


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    for table in (
        "repository_commits",
        "repositories",
        "workspace_members",
        "workspaces",
    ):
        if inspector.has_table(table):
            op.drop_table(table)
