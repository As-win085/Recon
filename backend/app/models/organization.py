import uuid
from datetime import datetime, timezone
from sqlalchemy import String, Text, DateTime, Boolean, JSON, ForeignKey
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models import Base


class Organization(Base):
    """Organisation account in Recon multi-tenant platform."""

    __tablename__ = "organizations"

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

    created_at = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )

    updated_at = mapped_column(
        DateTime(timezone.utc),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Creator - user who created the organisation
    creator_id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=False,
    )

    # Status
    is_active = mapped_column(
        Boolean,
        nullable=False,
        server_default="true",
    )

    # Relationships
    creator = relationship(
        "User",
        primaryjoin="Organization.creator_id == User.id",
        foreign_keys="Organization.creator_id",
        back_populates="created_organizations",
    )
    members = relationship("OrganizationMember", back_populates="organization", cascade="all, delete-orphan")
    invitations = relationship("Invitation", back_populates="organization", cascade="all, delete-orphan")
    rule_changes = relationship("RuleChange", back_populates="organization", cascade="all, delete-orphan")
    workspaces = relationship("Workspace", back_populates="organization", cascade="all, delete-orphan")
    policies = relationship("Policy", back_populates="organization")
    assignments = relationship("PolicyAssignment", back_populates="organization")

    def __repr__(self) -> str:
        return f"<Organization name={self.name} id={self.id}>"

    @property
    def member_count(self) -> int:
        """Count of active members."""
        return sum(1 for m in self.members if m.status == "active")


class OrganizationMember(Base):
    """User membership in an organisation.

    Role field is for audit/compliance tracking only.
    Access control is based on membership status, not role permissions.
    """

    __tablename__ = "organization_members"

    id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    organization_id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )

    user_id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )

    # Role is for audit/compliance tracking only.
    # Values: creator, admin, developer, viewer, member
    # These are stored for history but do not govern authorization.
    role = mapped_column(
        String(50),
        nullable=False,
        server_default="member",
    )

    # Membership status
    status = mapped_column(
        String(20),
        nullable=False,
        server_default="active",
    )

    joined_at = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )

    left_at = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Relationships
    organization = relationship("Organization", back_populates="members")
    user = relationship("User", back_populates="organizations")

    def __repr__(self) -> str:
        return f"<OrganizationMember user_id={self.user_id} org_id={self.organization_id} role={self.role} status={self.status}>"


class Invitation(Base):
    """Organisation invitation - single-use, expiring token."""

    __tablename__ = "invitations"

    id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    organization_id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )

    email = mapped_column(
        String(255),
        nullable=False,
    )

    # Role assigned upon acceptance (for audit tracking)
    role = mapped_column(
        String(50),
        nullable=False,
        server_default="member",
    )

    token_hash = mapped_column(
        String(255),
        nullable=False,
    )

    expires_at = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    used = mapped_column(
        Boolean,
        nullable=False,
        server_default="false",
    )

    used_at = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    invited_by = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=True,
    )

    # Relationships
    organization = relationship("Organization", back_populates="invitations")
    invited_by_user = relationship(
        "User",
        primaryjoin="Invitation.invited_by == User.id",
        foreign_keys="Invitation.invited_by",
        back_populates="sent_invitations",
    )

    def __repr__(self) -> str:
        return f"<Invitation email={self.email} org_id={self.organization_id}>"

    @property
    def is_expired(self) -> bool:
        from datetime import datetime as _dt
        return _dt.now(timezone.utc) > self.expires_at


class RuleChange(Base):
    """Audit trail for rule changes - tracks who changed rules and what changed."""

    __tablename__ = "rule_changes"

    id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    organization_id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )

    rule_id = mapped_column(
        String(100),
        nullable=False,
    )

    changed_by = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=False,
    )

    changes = mapped_column(
        JSON,
        nullable=False,
        default=dict,
    )

    summary = mapped_column(
        String(500),
        nullable=True,
    )

    changed_at = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    organization = relationship("Organization", back_populates="rule_changes")

    def __repr__(self) -> str:
        return f"<RuleChange rule_id={self.rule_id} org_id={self.organization_id} changed_by={self.changed_by}>"