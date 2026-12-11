import uuid
from datetime import datetime, timezone
from sqlalchemy import String, Text, DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models import Base


class Repository(Base):
    """Represents a repository within a workspace."""

    __tablename__ = "repositories"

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

    workspace_id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
    )

    # Default branch or identifier
    default_branch = mapped_column(
        String(100),
        nullable=True,
        default="main",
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
    workspace = relationship("Workspace", back_populates="repositories")
    policies = relationship("Policy", back_populates="repository")
    commits = relationship("RepositoryCommit", back_populates="repository", cascade="all, delete-orphan")
    assignments = relationship("PolicyAssignment", back_populates="repository")

    def __repr__(self) -> str:
        return f"<Repository name={self.name} workspace_id={self.workspace_id} id={self.id}>"


class RepositoryCommit(Base):
    """Represents a commit in a repository."""

    __tablename__ = "repository_commits"

    id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    repository_id = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
    )

    commit_hash = mapped_column(
        String(40),
        nullable=False,
    )

    author = mapped_column(
        String(255),
        nullable=True,
    )

    message = mapped_column(
        Text,
        nullable=True,
    )

    committed_at = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    repository = relationship("Repository", back_populates="commits")

    def __repr__(self) -> str:
        return f"<RepositoryCommit hash={self.commit_hash[:8]} repo_id={self.repository_id} at={self.committed_at}>"