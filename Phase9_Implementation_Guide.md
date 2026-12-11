# Phase 9: Governed Agent Execution — Implementation Guide

## **Overview**

This guide provides the complete implementation plan for Phase 9 — Governed Agent Execution. It covers all six subphases, API design, database models, security requirements, and testing requirements.

---

## **1. Database Inspection & Migration Setup**

### **1.1 Existing Schema Verification**

Before implementing Phase 9, verify the current database state:

```sql
-- Check current migration head
SELECT version_num FROM alembic_version;

-- Verify existing tables
SELECT table_name FROM information_schema.tables 
WHERE table_schema = 'public' ORDER BY table_name;

-- Check agent table structure (from Phase 8)
\d agents

-- Check policy tables
\d policies
\d policy_versions
\d policy_exceptions
```

### **1.2 New Migration Creation**

Create migration `007_executed_authorization` after the current head `006_agent_registration`:

```python
"""Phase 9.1: Execution authorization engine tables.

Creates tables for execution authorization lifecycle:
- execution_requests
- execution_authorizations
- execution_approvals
- execution_records

Revision ID: 007_executed_authorization
Revises: 006_agent_registration
Branch Labels: None
Depends On: None
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID, JSON as PostgreSQLJSON

# revision identifiers, used by Alembic.
revision = "007_executed_authorization"
down_revision = "006_agent_registration"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # execution_requests: tracked governed action requests
    op.create_table(
        "execution_requests",
        sa.Column(
            "id", PostgreSQLUUID(), primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("agent_id", PostgreSQLUUID(), nullable=False),
        sa.Column("actor_id", PostgreSQLUUID(), nullable=True),
        sa.Column("organisation_id", PostgreSQLUUID(), nullable=True),
        sa.Column("workspace_id", PostgreSQLUUID(), nullable=True),
        sa.Column("repository_id", PostgreSQLUUID(), nullable=True),
        sa.Column("operation", sa.String(100), nullable=False),
        sa.Column("resource_identifier", sa.String(255), nullable=False),
        sa.Column("action_fingerprint", sa.String(64), nullable=False),
        sa.Column("payload_hash", sa.String(64), nullable=True),
        sa.Column("repository_commit", sa.String(40), nullable=True),
        sa.Column("policy_version_ids", PostgreSQLJSON(), nullable=True),
        sa.Column("guardrails_decision_id", PostgreSQLUUID(), nullable=True),
        sa.Column("status", sa.String(50), nullable=False,
                  server_default="requested"),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("details", PostgreSQLJSON(), nullable=True,
                  server_default=sa.text("'{}'::json")),
        sa.ForeignKeyConstraint(["agent_id"], ["agents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint ([ "organisation_id"], ["organisations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["repository_id"], ["repositories.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["guardrails_decision_id"], ["guardrail_audit_logs.id"], ondelete="SET NULL"),
        sa.Index("ix_execution_requests_agent_id", "agent_id"),
        sa.Index("ix_execution_requests_org_id", "organisation_id"),
        sa.Index("ix_execution_requests_op", "operation"),
        sa.Index("ix_execution_requests_status", "status"),
    )

    # execution_authorizations: short-lived single-use tokens
    op.create_table(
        "execution_authorizations",
        sa.Column(
            "id", PostgreSQLUUID(), primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("request_id", PostgreSQLUUID(), nullable=False),
        sa.Column("agent_id", PostgreSQLUUID(), nullable=False),
        sa.Column("organisation_id", PostgreSQLUUID(), nullable=False),
        sa.Column("workspace_id", PostgreSQLUUID(), nullable=True),
        sa.Column("repository_id", PostgreSQLUUID(), nullable=True),
        sa.Column("operation", sa.String(100), nullable=False),
        sa.Column("resource_identifier", sa.String(255), nullable=False),
        sa.Column("action_fingerprint", sa.String(64), nullable=False),
        sa.Column("policy_version_ids", PostgreSQLJSON(), nullable=False),
        sa.Column("guardrails_decision_id", PostgreSQLUUID(), nullable=False),
        sa.Column("approval_id", PostgreSQLUUID(), nullable=True),
        sa.Column("issued_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("usage_count", sa.Integer(), nullable=False,
                  server_default=sa.text("0")),
        sa.Column("max_usages", sa.Integer(), nullable=False,
                  server_default=sa.text("1")),
        sa.Column("authorization_token", sa.String(510), nullable=False,
                  unique=True),
        sa.Column("nonce", sa.String(128), nullable=True),
        sa.ForeignKeyConstraint(["agent_id"], ["agents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint ([ "organisation_id"], ["organisations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["request_id"], ["execution_requests.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.Index("ix_execution_authorizations_token", "authorization_token", unique=True),
        sa.Index("ix_execution_authorizations_agent_id", "agent_id"),
        sa.Index("ix_execution_authorizations_org_id", "organisation_id"),
        sa.Index("ix_execution_authorizations_expires", "expires_at"),
    )

    # execution_approvals: human approval workflow
    op.create_table(
        "execution_approvals",
        sa.Column(
            "id", PostgreSQLUUID(), primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("authorization_id", PostgreSQLUUID(), nullable=False),
        sa.Column("approver_id", PostgreSQLUUID(), nullable=False),
        sa.Column("status", sa.String(50), nullable=False,
                  server_default="pending"),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rejected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("approval_details", PostgreSQLJSON(), nullable=True,
                  server_default=sa.text("'{}'::json")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.ForeignKeyConstraint(["authorization_id"], ["execution_authorizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["approver_id"], ["users.id"], ondelete="SET NULL"),
        sa.Index("ix_execution_approvals_auth_id", "authorization_id"),
        sa.Index("ix_execution_approvals_approver_id", "approver_id"),
        sa.Index("ix_execution_approvals_status", "status"),
    )

    # execution_records: completed action outcomes
    op.create_table(
        "execution_records",
        sa.Column(
            "id", PostgreSQLUUID(), primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("authorization_id", PostgreSQLUUID(), nullable=False),
        sa.Column("agent_id", PostgreSQLUUID(), nullable=False),
        sa.Column("actor_id", PostgreSQLUUID(), nullable=True),
        sa.Column("organisation_id", PostgreSQLUUID(), nullable=True),
        sa.Column("workspace_id", PostgreSQLUUID(), nullable=True),
        sa.Column("repository_id", PostgreSQLUUID(), nullable=True),
        sa.Column("operation", sa.String(100), nullable=False),
        sa.Column("resource_identifier", sa.String(255), nullable=False),
        sa.Column("action_fingerprint", sa.String(64), nullable=False),
        sa.Column("payload_before", PostgreSQLJSON(), nullable=True),
        sa.Column("result", sa.String(50), nullable=False,
                 server_default="pending"),
        sa.Column("output", Text(), nullable=True),
        "error", Text(), nullable=True),
        sa.Column("execution_time_ms", sa.Integer(), nullable=True),
        sa.Column("sandbox_id", sa.String(100), nullable=True),
        ca.Column("started_at", sa.DateTime(timezone=True), nullable=False,
                 server_default=sa.text("now()")),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("audit_snapshot", PostgreSQLJSON(), nullable=True),
        sa.ForeignKeyConstraint(["authorization_id"], ["execution_authorizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["agent_id"], ["agents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint ([ "organisation_id"], ["organisations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["repository_id"], ["repositories.id"], ondelete="SET NULL"),
        sa.Index("ix_execution_records_auth_id", "authorization_id"),
        sa.Index("ix_execution_records_agent_id", "agent_id"),
        sa.Index("ix_execution_records_op", "operation"),
        sa.Index("ix_execution_records_result", "result"),
    )

    # Unique constraint: one authorization per fingerprint+resource
    op.create_unique_constraint(
        "uq_execution_auth_fingerprint_resource",
        "execution_authorizations",
        ["organisation_id", "operation", "resource_identifier", "action_fingerprint"]
    )


def downgrade() -> None:
    op.drop_table("execution_records")
    op.drop_table("execution_approvals")
    op.drop_table("execution_authorizations")
    op.drop_table("execution_requests")