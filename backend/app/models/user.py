import uuid
from datetime import datetime, timezone
from sqlalchemy import String, Text, DateTime, Boolean, JSON, ForeignKey
from sqlalchemy.orm import relationship, Mapped, mapped_column, foreign
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column
from app.models import Base


class User(Base):
    """Recon user account with organisation membership."""

    __tablename__ = "users"

    id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    email = mapped_column(
        String(255),
        nullable=False,
        unique=True,
    )

    hashed_password = mapped_column(
        String(255),
        nullable=False,
    )

    is_active = mapped_column(
        Boolean,
        nullable=False,
        server_default="true",
    )

    is_superuser = mapped_column(
        Boolean,
        nullable=False,
        server_default="false",
    )

    is_verified = mapped_column(
        Boolean,
        nullable=False,
        server_default="false",
    )

    full_name = mapped_column(
        String(200),
        nullable=True,
    )

    # Organisation relationship - user belongs to one primary organisation
    organization_id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="SET NULL"),
        nullable=True,
    )

    # Timestamps
    created_at = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )

    updated_at = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    # Memberships in organisations (a user can be in multiple organisations)
    organizations = relationship(
        "OrganizationMember",
        back_populates="user",
        cascade="all, delete-orphan",
    )

    # Sessions owned by this user
    sessions = relationship(
        "UserSession",
        back_populates="user",
        cascade="all, delete-orphan",
    )

    # Organisations this user created (creator_id has no DB-level FK, so the
    # join is declared explicitly).
    created_organizations = relationship(
        "Organization",
        primaryjoin="User.id == Organization.creator_id",
        foreign_keys="Organization.creator_id",
        back_populates="creator",
    )

    # Invitations this user sent.
    sent_invitations = relationship(
        "Invitation",
        primaryjoin="User.id == foreign(Invitation.invited_by)",
        back_populates="invited_by_user",
    )

    # Workspace memberships.
    workspace_memberships = relationship(
        "WorkspaceMember",
        back_populates="user",
        cascade="all, delete-orphan",
    )

    # Policy ownership / lifecycle audit links.
    policies_created = relationship(
        "Policy",
        primaryjoin="User.id == foreign(Policy.created_by)",
        back_populates="creator",
    )
    policy_assignments_made = relationship(
        "PolicyAssignment",
        primaryjoin="User.id == foreign(PolicyAssignment.assigned_by)",
        back_populates="assignee",
    )
    exceptions_requested = relationship(
        "PolicyException",
        primaryjoin="User.id == foreign(PolicyException.requested_by)",
        back_populates="requester",
    )
    exceptions_approved = relationship(
        "PolicyException",
        primaryjoin="User.id == foreign(PolicyException.approved_by)",
        back_populates="approver",
    )

    # Registered agents owned by this user.
    agents = relationship(
        "Agent",
        back_populates="owner",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<User email={self.email} id={self.id}>"

    @property
    def is_staff(self) -> bool:
        return self.is_superuser

    @property
    def full_name_or_email(self) -> str:
        return self.full_name or self.email