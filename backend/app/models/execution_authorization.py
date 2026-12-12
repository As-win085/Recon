import uuid
from datetime import datetime, timezone
from sqlalchemy import String, Text, DateTime, Integer, JSON, ForeignKey, text
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models import Base


class ExecutionAuthorization(Base):
    """Short-lived single-use authorization token.

    Generated when an execution request does not require human approval.
    Can be consumed exactly once through the execution gateway.
    """

    __tablename__ = "execution_authorizations"

    id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    request_id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=False,
    )

    agent_id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("agents.id", ondelete="CASCADE"),
        nullable=False,
    )

    organisation_id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("organisations.id", ondelete="CASCADE"),
        nullable=False,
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

    policy_version_ids = mapped_column(
        JSON,
        nullable=False,
    )

    guardrails_decision_id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=False,
    )

    approval_id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=True,
    )

    issued_at = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
    )

    expires_at = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    consumed_at = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    revoked_at = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    usage_count = mapped_column(
        Integer,
        nullable=False,
        server_default=text("0"),
    )

    max_usages = mapped_column(
        Integer,
        nullable=False,
        server_default=text("1"),
    )

    authorization_token = mapped_column(
        String(510),
        nullable=False,
        unique=True,
    )

    nonce = mapped_column(
        String(128),
        nullable=True,
    )

    # Relationships - simplified, no back_populates
    agent = relationship("Agent", foreign_keys=[agent_id])

    def __repr__(self) -> str:
        return f"<ExecutionAuthorization id={self.id} token={self.authorization_token[:8]}...>"