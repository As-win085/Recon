"""Phase 6.2: Add authentication tables (users, user_sessions).

This migration:
1. Creates ``users`` and ``user_sessions``
2. Adds the deferred ``organization_members.user_id`` foreign key now that
   ``users`` exists

Each step is guarded so the migration is safe on a database that already has
these objects.

Revision ID: 002_auth_tables
Revises: 001_organizations_migration
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "002_auth_tables"
down_revision = "001_organizations_migration"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if not inspector.has_table("users"):
        op.create_table(
            "users",
            sa.Column("id", sa.Uuid(), nullable=False),
            sa.Column("email", sa.String(255), nullable=False),
            sa.Column("hashed_password", sa.String(255), nullable=False),
            sa.Column("is_active", sa.Boolean(), nullable=False,
                      server_default="true"),
            sa.Column("is_superuser", sa.Boolean(), nullable=False,
                      server_default="false"),
            sa.Column("is_verified", sa.Boolean(), nullable=False,
                      server_default="false"),
            sa.Column("full_name", sa.String(200), nullable=True),
            sa.Column("organization_id", sa.Uuid(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                      server_default=sa.text("now()")),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                      server_default=sa.text("now()")),
            sa.ForeignKeyConstraint(
                ["organization_id"], ["organizations.id"], ondelete="SET NULL"
            ),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("email"),
        )
        op.create_index("ix_users_organization_id", "users", ["organization_id"])

    if not inspector.has_table("user_sessions"):
        op.create_table(
            "user_sessions",
            sa.Column("id", sa.Uuid(), nullable=False),
            sa.Column("user_id", sa.Uuid(), nullable=False),
            sa.Column("token_id", sa.String(64), nullable=False),
            sa.Column("refresh_token_hash", sa.String(255), nullable=False),
            sa.Column("device_info", sa.Text(), nullable=True),
            sa.Column("ip_address", sa.String(45), nullable=True),
            sa.Column("is_revoked", sa.Boolean(), nullable=False,
                      server_default="false"),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                      server_default=sa.text("now()")),
            sa.ForeignKeyConstraint(
                ["user_id"], ["users.id"], ondelete="CASCADE"
            ),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(
            "ix_user_sessions_user_id", "user_sessions", ["user_id"]
        )
        op.create_index(
            "ix_user_sessions_token_id", "user_sessions", ["token_id"]
        )
        op.create_index(
            "ix_user_sessions_expires_at", "user_sessions", ["expires_at"]
        )

    # Deferred FK from organization_members to users.
    if inspector.has_table("organization_members"):
        existing_fks = {
            tuple(fk["constrained_columns"])
            for fk in inspector.get_foreign_keys("organization_members")
        }
        if ("user_id",) not in existing_fks:
            op.create_foreign_key(
                "fk_organization_members_user_id",
                "organization_members",
                "users",
                ["user_id"],
                ["id"],
                ondelete="CASCADE",
            )


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if inspector.has_table("organization_members"):
        existing_fks = {
            fk["name"]
            for fk in inspector.get_foreign_keys("organization_members")
        }
        if "fk_organization_members_user_id" in existing_fks:
            op.drop_constraint(
                "fk_organization_members_user_id",
                "organization_members",
                type_="foreignkey",
            )
    if inspector.has_table("user_sessions"):
        op.drop_table("user_sessions")
    if inspector.has_table("users"):
        op.drop_table("users")
