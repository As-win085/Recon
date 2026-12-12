import uuid
from datetime import datetime, timezone
from sqlalchemy import String, Text, DateTime, JSON, ForeignKey, text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models import Base


class ExecutionRequest(Base):
    """Tracked governed action request.

    Created when an agent requests execution of an action.
    Passes through policy resolution, guardrails evaluation,
    and optional human approval before authorization is granted.
    """

    __tablename__ = "execution_requests"

    id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    agent_id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("agents.id", ondelete="CASCADE"),
        nullable=False,
    )

    actor_id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    organisation_id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("organisations.id", ondelete="SET NULL"),
        nullable=True,
    )

    workspace_id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="SET NULL"),
        nullable=True,
    )

    repository_id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="SET NULL"),
        nullable=True,
    )

    operation = mapped_column(
        String(100),
        nullable=False,
    )

    resource_identifier = mapped_column(
        String(255),
        nullable=False,
    )

    action_fingerprint = mapped_column(
        String(64),
        nullable=False,
    )

    idempotency_key = mapped_column(
        String(255),
        nullable=True,
    )

    payload_hash = mapped_column(
        String(64),
        nullable=True,
    )

    repository_commit = mapped_column(
        String(40),
        nullable=True,
    )

    policy_version_ids = mapped_column(
        JSON,
        nullable=True,
    )

    guardrails_decision_id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=True,
    )

    status = mapped_column(
        String(50),
        nullable=False,
        server_default="requested",
    )

    requested_at = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
    )

    expires_at = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    consumed_at = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    revoked_at = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    details = mapped_column(
        JSON,
        nullable=True,
        server_default=text("'{}'::json"),
    )

    __table_args__ = (
        UniqueConstraint(
            "agent_id", "organisation_id", "operation", "resource_identifier", "idempotency_key",
            name="uq_execution_requests_idempotency",
        ),
    )

    # Relationships - simplified, no back_populates to avoid mapping issues
    agent = relationship("Agent", foreign_keys=[agent_id])
    # organisation relationship removed to avoid SQLAlchemy join detection issues

    def __repr__(self) -> str:
        return f"<ExecutionRequest id={self.id} agent={self.agent_id} op={self.operation} status={self.status}>"