import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    String,
    Text,
    DateTime,
    JSON,
    ForeignKey,
)
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column
from app.models import Base


class GuardrailAuditLog(Base):
    """Audit log record for every guardrail evaluation."""

    __tablename__ = "guardrail_audit_logs"

    id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    request_id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=False,
    )

    actor = mapped_column(
        String(255),
        nullable=True,
    )

    input_message = mapped_column(
        Text,
        nullable=False,
    )

    intent = mapped_column(
        JSON,
        nullable=False,
    )

    decision = mapped_column(
        String(30),
        nullable=False,
        index=True,
    )

    reasons = mapped_column(
        JSON,
        nullable=False,
    )

    matched_policies = mapped_column(
        JSON,
        nullable=False,
    )

    # Exact policy version snapshot (ids, numbers, checksums) used for the decision.
    policy_version_snapshot = mapped_column(
        JSON,
        nullable=True,
        default=list,
    )

    explanation = mapped_column(
        Text,
        nullable=False,
    )

    created_at = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Organization ownership
    organization_id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="SET NULL"),
        nullable=True,
    )

    __table_args__ = {}


class PolicyActionAudit(Base):
    """Audit trail for policy lifecycle and exception decisions.

    Records who performed which governance action (approve/reject/revoke/
    publish/archive/edit) against a policy or exception.
    """

    __tablename__ = "policy_action_audit"

    id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    policy_id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("policies.id", ondelete="CASCADE"),
        nullable=False,
    )

    exception_id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("policy_exceptions.id", ondelete="SET NULL"),
        nullable=True,
    )

    action = mapped_column(String(50), nullable=False)

    actor_id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    organization_id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="SET NULL"),
        nullable=True,
    )

    details = mapped_column(JSON, nullable=False, default=dict)

    created_at = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    def __repr__(self) -> str:
        return f"<PolicyActionAudit action={self.action} policy={self.policy_id}>"
