import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    String,
    Text,
    Integer,
    Boolean,
    DateTime,
    JSON,
    ForeignKey,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models import Base


class Policy(Base):
    """Represents a governance policy independently of its published versions."""

    __tablename__ = "policies"

    id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    name = mapped_column(
        String(255),
        nullable=False,
    )

    description = mapped_column(
        Text,
        nullable=True,
    )

    policy_key = mapped_column(
        String(100),
        nullable=False,
    )

    # Scope: platform, organisation, workspace, repository
    scope = mapped_column(
        String(50),
        nullable=False,
    )

    # Optional scope assignments
    organization_id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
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

    # Policy status: draft, published, superseded, archived
    status = mapped_column(
        String(20),
        nullable=False,
    )

    # Ownership
    created_by = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=True,
    )

    updated_by = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=True,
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
    creator = relationship(
        "User",
        primaryjoin="Policy.created_by == User.id",
        foreign_keys="Policy.created_by",
        back_populates="policies_created",
    )
    organization = relationship("Organization", back_populates="policies")
    workspace = relationship("Workspace", back_populates="policies")
    repository = relationship("Repository", back_populates="policies")
    versions = relationship("PolicyVersion", back_populates="policy", cascade="all, delete-orphan")
    assignments = relationship("PolicyAssignment", back_populates="policy", cascade="all, delete-orphan")
    exceptions = relationship("PolicyException", back_populates="policy", cascade="all, delete-orphan")

    __table_args__ = (
        UniqueConstraint(
            "policy_key",
            "scope",
            "organization_id",
            name="uq_policy_key_scope_org",
        ),
    )

    def __repr__(self) -> str:
        return f"<Policy name={self.name} key={self.policy_key} scope={self.scope} id={self.id}>"


class PolicyVersion(Base):
    """Represents an immutable snapshot of a policy."""

    __tablename__ = "policy_versions"

    id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    policy_id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("policies.id", ondelete="CASCADE"),
        nullable=False,
    )

    version_number = mapped_column(
        Integer,
        nullable=False,
    )

    content = mapped_column(
        Text,
        nullable=False,
    )

    structured_rules = mapped_column(
        JSON,
        nullable=False,
        default=dict,
    )

    severity = mapped_column(
        String(50),
        nullable=True,
    )

    enforcement_mode = mapped_column(
        String(50),
        nullable=True,
    )

    checksum = mapped_column(
        String(64),
        nullable=True,
    )

    # Status: draft, published, superseded, archived
    status = mapped_column(
        String(20),
        nullable=False,
    )

    # Ownership
    published_by = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=True,
    )

    # Publication metadata
    published_at = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Timestamps
    created_at = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    policy = relationship("Policy", back_populates="versions")
    exceptions = relationship("PolicyException", back_populates="policy_version", cascade="all, delete-orphan")

    # Version numbers are unique per policy, enforced by PostgreSQL.
    __table_args__ = (
        UniqueConstraint(
            "policy_id",
            "version_number",
            name="uq_policy_version_number",
        ),
    )

    def __repr__(self) -> str:
        return f"<PolicyVersion policy={self.policy_id} version={self.version_number} status={self.status} id={self.id}>"


class PolicyAssignment(Base):
    """Associates policies with scopes."""

    __tablename__ = "policy_assignments"

    id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    policy_id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("policies.id", ondelete="CASCADE"),
        nullable=False,
    )

    # Scope assignments - only one of organization/workspace/repository should be set
    organization_id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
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

    # Assignment metadata
    is_active = mapped_column(
        Boolean,
        nullable=False,
        default=True,
    )

    assigned_by = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=True,
    )

    # Timestamps
    created_at = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    policy = relationship("Policy", back_populates="assignments")
    organization = relationship("Organization", back_populates="assignments")
    workspace = relationship("Workspace", back_populates="assignments")
    repository = relationship("Repository", back_populates="assignments")
    assignee = relationship(
        "User",
        primaryjoin="PolicyAssignment.assigned_by == User.id",
        foreign_keys="PolicyAssignment.assigned_by",
        back_populates="policy_assignments_made",
    )

    def __repr__(self) -> str:
        return f"<PolicyAssignment policy={self.policy_id} scope={self.organization_id or self.workspace_id or self.repository_id} active={self.is_active}>"


class PolicyException(Base):
    """Represents an authorised exception to an existing policy."""

    __tablename__ = "policy_exceptions"

    id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    policy_id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("policies.id", ondelete="CASCADE"),
        nullable=False,
    )

    policy_version_id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("policy_versions.id", ondelete="SET NULL"),
        nullable=True,
    )

    # Scope
    organization_id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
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

    # Exception metadata
    reason = mapped_column(
        Text,
        nullable=False,
    )

    # Ownership
    requested_by = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=False,
    )

    approved_by = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=True,
    )

    # Exception status: pending, approved, revoked
    status = mapped_column(
        String(20),
        nullable=False,
    )

    # Validity period
    starts_at = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    expires_at = mapped_column(
        DateTime(timezone=True),
        nullable=True,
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
    policy = relationship("Policy", back_populates="exceptions")
    policy_version = relationship("PolicyVersion", back_populates="exceptions", foreign_keys=[policy_version_id])
    requester = relationship(
        "User",
        primaryjoin="PolicyException.requested_by == User.id",
        foreign_keys="PolicyException.requested_by",
        back_populates="exceptions_requested",
    )
    approver = relationship(
        "User",
        primaryjoin="PolicyException.approved_by == User.id",
        foreign_keys="PolicyException.approved_by",
        back_populates="exceptions_approved",
    )

    def __repr__(self) -> str:
        return f"<PolicyException policy={self.policy_id} status={self.status} id={self.id}>"