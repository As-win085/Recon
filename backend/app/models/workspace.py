import uuid
from datetime import datetime, timezone
from sqlalchemy import String, Text, DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models import Base


class Workspace(Base):
    """Represents a workspace within an organisation."""

    __tablename__ = "workspaces"

    id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    name = mapped_column(
        String(200),
        nullable=False,
    )

    description = mapped_column(
        Text,
        nullable=True,
    )

    organization_id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )

    # Timestamps
    created_at = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )

    updated_at = mapped_column(
        DateTime(timezone.utc),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    organization = relationship("Organization", back_populates="workspaces")
    policies = relationship("Policy", back_populates="workspace")
    members = relationship("WorkspaceMember", back_populates="workspace", cascade="all, delete-orphan")
    assignments = relationship("PolicyAssignment", back_populates="workspace")
    repositories = relationship("Repository", back_populates="workspace", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<Workspace name={self.name} org_id={self.organization_id} id={self.id}>"


class WorkspaceMember(Base):
    """Represents a user's membership of a workspace."""

    __tablename__ = "workspace_members"

    id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    workspace_id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
    )

    user_id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )

    # Role: owner, admin, developer, viewer
    role = mapped_column(
        String(50),
        nullable=False,
        default="member",
    )

    # Membership status
    status = mapped_column(
        String(20),
        nullable=False,
        default="active",
    )

    # Timestamps
    joined_at = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )

    left_at = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Relationships
    workspace = relationship("Workspace", back_populates="members")
    user = relationship("User", back_populates="workspace_memberships")

    def __repr__(self) -> str:
        return f"<WorkspaceMember user_id={self.user_id} workspace_id={self.workspace_id} role={self.role} status={self.status}>"