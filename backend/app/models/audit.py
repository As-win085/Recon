import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    String,
    Text,
    DateTime,
    JSON,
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

    explanation = mapped_column(
        Text,
        nullable=False,
    )

    created_at = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    __table_args__ = {}