"""Phase 7.2: Audit snapshots and published-version immutability.

1. Adds ``guardrail_audit_logs.policy_version_snapshot`` (exact policy version
   IDs / numbers / checksums used for each decision).
2. Creates ``policy_action_audit`` for policy lifecycle and exception actions.
3. Installs a PostgreSQL trigger that rejects any change to the content,
   checksum, policy_id or version_number of a non-draft policy version. This
   protects published history even from code paths that bypass the API.

Revision ID: 005_phase7_audit_immutability
Revises: 004_policy_foundation
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID


# revision identifiers, used by Alembic.
revision = "005_phase7_audit_immutability"
down_revision = "004_policy_foundation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())

    # ── Guardrail audit snapshot ──────────────────────────────────────────
    if inspector.has_table("guardrail_audit_logs"):
        columns = {
            c["name"] for c in inspector.get_columns("guardrail_audit_logs")
        }
        if "policy_version_snapshot" not in columns:
            op.add_column(
                "guardrail_audit_logs",
                sa.Column("policy_version_snapshot", sa.JSON(), nullable=True),
            )

    # ── Policy action audit ───────────────────────────────────────────────
    if not inspector.has_table("policy_action_audit"):
        op.create_table(
            "policy_action_audit",
            sa.Column("id", PostgreSQLUUID(), primary_key=True,
                      server_default=sa.text("gen_random_uuid()")),
            sa.Column("policy_id", PostgreSQLUUID(), nullable=False),
            sa.Column("exception_id", PostgreSQLUUID(), nullable=True),
            sa.Column("action", sa.String(50), nullable=False),
            sa.Column("actor_id", PostgreSQLUUID(), nullable=True),
            sa.Column("organization_id", PostgreSQLUUID(), nullable=True),
            sa.Column("details", sa.JSON(), nullable=False,
                      server_default=sa.text("'{}'::json")),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                      server_default=sa.text("now()")),
            sa.ForeignKeyConstraint(
                ["policy_id"], ["policies.id"], ondelete="CASCADE"
            ),
            sa.ForeignKeyConstraint(
                ["exception_id"], ["policy_exceptions.id"], ondelete="SET NULL"
            ),
            sa.ForeignKeyConstraint(
                ["actor_id"], ["users.id"], ondelete="SET NULL"
            ),
            sa.ForeignKeyConstraint(
                ["organization_id"], ["organizations.id"], ondelete="SET NULL"
            ),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(
            "ix_policy_action_audit_policy_id",
            "policy_action_audit",
            ["policy_id"],
        )
        op.create_index(
            "ix_policy_action_audit_created_at",
            "policy_action_audit",
            ["created_at"],
        )

    # ── Published version immutability trigger ────────────────────────────
    op.execute(
        """
        CREATE OR REPLACE FUNCTION recon_policy_version_immutable()
        RETURNS trigger AS $$
        BEGIN
            IF OLD.status IN ('published', 'superseded', 'archived') THEN
                IF NEW.content IS DISTINCT FROM OLD.content
                   OR NEW.checksum IS DISTINCT FROM OLD.checksum
                   OR NEW.policy_id IS DISTINCT FROM OLD.policy_id
                   OR NEW.version_number IS DISTINCT FROM OLD.version_number
                THEN
                    RAISE EXCEPTION
                        'Published policy version % is immutable', OLD.id;
                END IF;
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        "DROP TRIGGER IF EXISTS trg_policy_version_immutable "
        "ON policy_versions"
    )
    op.execute(
        "CREATE TRIGGER trg_policy_version_immutable "
        "BEFORE UPDATE ON policy_versions "
        "FOR EACH ROW EXECUTE FUNCTION recon_policy_version_immutable()"
    )


def downgrade() -> None:
    op.execute(
        "DROP TRIGGER IF EXISTS trg_policy_version_immutable "
        "ON policy_versions"
    )
    op.execute("DROP FUNCTION IF EXISTS recon_policy_version_immutable()")

    inspector = sa.inspect(op.get_bind())
    if inspector.has_table("policy_action_audit"):
        op.drop_table("policy_action_audit")
    if inspector.has_table("guardrail_audit_logs"):
        columns = {
            c["name"] for c in inspector.get_columns("guardrail_audit_logs")
        }
        if "policy_version_snapshot" in columns:
            op.drop_column("guardrail_audit_logs", "policy_version_snapshot")
