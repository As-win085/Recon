import uuid
from datetime import datetime, timezone
from sqlalchemy import String, DateTime, JSON, ForeignKey, text
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models import Base


class ExecutionApproval(Base):
    """Human approval workflow record.

    Created when an execution request requires approval before
    authorization can be granted. Tracked per-authorization.
    """

    __tablename__ = "execution_approvals"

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

    approver_id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=False,
    )

    status = mapped_column(
        String(50),
        nullable=False,
        server_default="pending",
    )

    approved_at = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    rejected_at = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    approval_details = mapped_column(
        JSON,
        nullable=True,
        server_default=text("'{}'::json"),
    )

    created_at = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
    )

    # Relationships - simplified
    authorization = relationship("ExecutionAuthorization", foreign_keys=[authorization_id])
    approver = relationship("User", foreign_keys=[approver_id])

    def __repr__(self) -> str:
        return f"<ExecutionApproval id={self.id} auth={self.authorization_id} status={self.status}>"