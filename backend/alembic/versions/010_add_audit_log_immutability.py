"""Add audit log immutability triggers on guardrail_audit_logs.

Revision ID: 010_add_audit_log_immutability
Revises: 009_add_credential_version_to_agents
Create Date: 2026-12-12 00:00:00.000000
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "010_add_audit_log_immutability"
down_revision = "009_add_credential_version_to_agents"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── Create function to reject UPDATE on guardrail_audit_logs ────────────
    op.execute(
        """
        CREATE OR REPLACE FUNCTION recon_audit_log_immutable()
        RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION
                'Guardrail audit log % is immutable once recorded', OLD.id;
        END;
        $$ LANGUAGE plpgsql;
        """
    )

    # ── Create trigger to reject UPDATE on guardrail_audit_logs ────────────
    op.execute(
        "DROP TRIGGER IF EXISTS trg_audit_log_immutable ON guardrail_audit_logs"
    )
    op.execute(
        "CREATE TRIGGER trg_audit_log_immutable "
        "BEFORE UPDATE ON guardrail_audit_logs "
        "FOR EACH ROW EXECUTE FUNCTION recon_audit_log_immutable()"
    )

    # ── Revoke UPDATE/DELETE from public/application role, re-grant INSERT ─
    op.execute(
        "REVOKE UPDATE ON guardrail_audit_logs FROM public"
    )
    op.execute(
        "REVOKE DELETE ON guardrail_audit_logs FROM public"
    )

    # Grant INSERT back if it was revoked (audit workflow needs it)
    op.execute(
        "GRANT INSERT ON guardrail_audit_logs TO public"
    )


def downgrade() -> None:
    # ── Drop trigger ───────────────────────────────────────────────────────
    op.execute(
        "DROP TRIGGER IF EXISTS trg_audit_log_immutable ON guardrail_audit_logs"
    )
    op.execute(
        "DROP FUNCTION IF EXISTS recon_audit_log_immutable()"
    )

    # ── Restore UPDATE/DELETE to public role ───────────────────────────────
    op.execute(
        "GRANT UPDATE ON guardrail_audit_logs TO public"
    )
    op.execute(
        "GRANT DELETE ON guardrail_audit_logs TO public"
    )
