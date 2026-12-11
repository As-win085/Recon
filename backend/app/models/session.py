import uuid
from datetime import datetime, timezone
from sqlalchemy import String, Text, DateTime, Boolean, JSON, ForeignKey
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models import Base


class UserSession(Base):
    """Active user session for token-based authentication."""

    __tablename__ = "user_sessions"

    id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    user_id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )

    # Token identifier (JTI or hashed refresh token)
    token_id = mapped_column(
        String(64),
        nullable=False,
        unique=True,
    )

    # Refresh token hash (never store plaintext)
    refresh_token_hash = mapped_column(
        String(255),
        nullable=False,
    )

    # Session metadata
    device_info = mapped_column(
        Text,
        nullable=True,
    )

    ip_address = mapped_column(
        String(45),
        nullable=True,
    )

    # Session status
    is_revoked = mapped_column(
        Boolean,
        nullable=False,
        server_default="false",
    )

    expires_at = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    created_at = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    user = relationship(
        "User",
        back_populates="sessions",
    )

    def __repr__(self) -> str:
        return f"<UserSession user_id={self.user_id} revoked={self.is_revoked}>"

    @property
    def is_expired(self) -> bool:
        from datetime import datetime as _dt
        return _dt.now(timezone.utc) > self.expires_at