"""Phase 6.3: Add invitation and rule change audit tables.

1. Creates ``invitations`` (single-use, expiring invitations)
2. Creates ``rule_changes`` (governance audit trail)

The original version of this migration declared an ``invitations.user_id``
foreign key that does not exist on the model and used an invalid JSON server
default. Both are corrected here; the migration is guarded so it is safe on a
database that already contains these tables.

Revision ID: 003_organizations_management
Revises: 002_auth_tables
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "003_organizations_management"
down_revision = "002_auth_tables"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())

    if not inspector.has_table("invitations"):
        op.create_table(
            "invitations",
            sa.Column("id", sa.Uuid(), nullable=False),
            sa.Column("organization_id", sa.Uuid(), nullable=False),
            sa.Column("email", sa.String(255), nullable=False),
            sa.Column("role", sa.String(50), nullable=False,
                      server_default="member"),
            sa.Column("token_hash", sa.String(255), nullable=False),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("used", sa.Boolean(), nullable=False,
                      server_default="false"),
            sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("invited_by", sa.Uuid(), nullable=True),
            sa.ForeignKeyConstraint(
                ["organization_id"], ["organizations.id"], ondelete="CASCADE"
            ),
            sa.ForeignKeyConstraint(
                ["invited_by"], ["users.id"], ondelete="SET NULL"
            ),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(
            "ix_invitations_organization_id", "invitations", ["organization_id"]
        )
        op.create_index(
            "ix_invitations_email_token",
            "invitations",
            ["email", "token_hash"],
            unique=True,
        )
        op.create_index(
            "ix_invitations_expires_at", "invitations", ["expires_at"]
        )

    if not inspector.has_table("rule_changes"):
        op.create_table(
            "rule_changes",
            sa.Column("id", sa.Uuid(), nullable=False),
            sa.Column("organization_id", sa.Uuid(), nullable=False),
            sa.Column("rule_id", sa.String(100), nullable=False),
            sa.Column("changed_by", sa.Uuid(), nullable=False),
            sa.Column("changes", sa.JSON(), nullable=False,
                      server_default=sa.text("'{}'::json")),
            sa.Column("summary", sa.String(500), nullable=True),
            sa.Column("changed_at", sa.DateTime(timezone=True), nullable=False,
                      server_default=sa.text("now()")),
            sa.ForeignKeyConstraint(
                ["organization_id"], ["organizations.id"], ondelete="CASCADE"
            ),
            sa.ForeignKeyConstraint(
                ["changed_by"], ["users.id"], ondelete="SET NULL"
            ),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(
            "ix_rule_changes_organization_id", "rule_changes", ["organization_id"]
        )
        op.create_index("ix_rule_changes_rule_id", "rule_changes", ["rule_id"])
        op.create_index(
            "ix_rule_changes_changed_at", "rule_changes", ["changed_at"]
        )


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if inspector.has_table("rule_changes"):
        op.drop_table("rule_changes")
    if inspector.has_table("invitations"):
        op.drop_table("invitations")
