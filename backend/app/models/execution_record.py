import uuid
from datetime import datetime, timezone
from sqlalchemy import String, Text, DateTime, Integer, JSON, ForeignKey, text
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models import Base


class ExecutionRecord(Base):
    """Completed action outcome record.

    Persists the result of executed authorized actions for
    audit, metrics, and governance purposes.
    """

    __tablename__ = "execution_records"

    id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    authorization_id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("execution_authorizations.id", ondelete="CASCADE"),
        nullable=False,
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

    payload_before = mapped_column(
        JSON,
        nullable=True,
    )

    result = mapped_column(
        String(50),
        nullable=False,
        server_default="pending",
    )

    output = mapped_column(
        Text,
        nullable=True,
    )

    error = mapped_column(
        Text,
        nullable=True,
    )

    execution_time_ms = mapped_column(
        Integer,
        nullable=True,
    )

    sandbox_id = mapped_column(
        String(100),
        nullable=True,
    )

    started_at = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
    )

    completed_at = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    audit_snapshot = mapped_column(
        JSON,
        nullable=True,
    )

    # Relationships - simplified
    agent = relationship("Agent", foreign_keys=[agent_id])
    authorization = relationship("ExecutionAuthorization", foreign_keys=[authorization_id])

    def __repr__(self) -> str:
        return f"<ExecutionRecord id={self.id} op={self.operation} res={self.result}>"