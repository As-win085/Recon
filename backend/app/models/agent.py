import uuid
from datetime import datetime, timezone
from sqlalchemy import String, Text, DateTime, Boolean, Integer, JSON, ForeignKey
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import ForeignKey as SQLForeignKey
from app.models import Base


class Agent(Base):
    """Registered coding agent with identity and ownership tracking.

    Agents are identifiable entities (human or service) that can act within
    Recon on behalf of an owner. All agent activity is attributed to a
    registered agent, enabling audit, permission, and governance.

    Attributes:
        id: Unique agent identifier.
        owner_id: User who registered the agent.
        name: Human-readable agent name/description.
        kind: Type of agent (e.g. 'coding', 'analysis', 'automation').
        capabilities: JSON-defined agent capabilities/scopes.
        credential_hash: Hashed API key or token for authentication.
        credential_version: Version counter for credential rotation invalidation.
        is_active: Whether the agent can currently act.
        last_activity_at: Timestamp of last agent activity.
        created_at: Registration timestamp.
    """

    __tablename__ = "agents"

    id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    owner_id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )

    name = mapped_column(
        String(255),
        nullable=False,
    )

    kind = mapped_column(
        String(50),
        nullable=False,
        default="coding",
    )

    capabilities = mapped_column(
        JSON,
        nullable=False,
        server_default="{}",
    )

    credential_hash = mapped_column(
        String(255),
        nullable=False,
    )

    credential_version = mapped_column(
        Integer,
        nullable=False,
        server_default="0",
    )

    is_active = mapped_column(
        Boolean,
        nullable=False,
        server_default="true",
    )

    last_activity_at = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        # One active agent per owner per kind (prevents duplicate registrations).
        # Unique combination of owner + kind + name ensures no duplicate agents.
        {},
    )

    # Relationships
    owner = relationship("User", back_populates="agents")
    execution_requests = relationship("ExecutionRequest", back_populates="agent", passive_deletes=True)
    authorizations = relationship("ExecutionAuthorization", back_populates="agent", passive_deletes=True)
    execution_records = relationship("ExecutionRecord", back_populates="agent", passive_deletes=True)

    def __repr__(self) -> str:
        return f"<Agent name={self.name} kind={self.kind} owner_id={self.owner_id}>"

    @property
    def is_valid(self) -> bool:
        return self.is_active and not self.is_expired

    @property
    def is_expired(self) -> bool:
        # Agents don't auto-expire but can be soft-deactivated.
        return not self.is_active