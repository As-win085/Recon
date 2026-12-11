from datetime import datetime, timezone
import uuid
from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    String,
    Integer,
    Text,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    Index,
    JSON,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    mapped_column,
    relationship,
)


class Base(DeclarativeBase):
    pass


class KnowledgeDocument(Base):
    __tablename__ = "knowledge_documents"

    id = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    policy_id = mapped_column(String(100), nullable=False, unique=True)
    title = mapped_column(String(200), nullable=False)
    department = mapped_column(String(100), nullable=False)
    priority = mapped_column(String(50), nullable=False)
    version = mapped_column(Integer, nullable=False, default=1)
    source_path = mapped_column(String(500), nullable=False)
    content = mapped_column(Text, nullable=False)
    checksum = mapped_column(String(64), nullable=False, unique=True)
    custom_metadata = mapped_column(JSON, nullable=True, default={})
    created_at = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Organization ownership
    organization_id = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=True,
    )

    # Relationship to chunks
    chunks = relationship(
        "KnowledgeChunk",
        back_populates="document",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("ix_knowledge_documents_policy_id", "policy_id"),
        Index("ix_knowledge_documents_department", "department"),
        Index("ix_knowledge_documents_organization_id", "organization_id"),
    )


class KnowledgeChunk(Base):
    __tablename__ = "knowledge_chunks"

    id = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    document_id = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("knowledge_documents.id", ondelete="CASCADE"),
        nullable=False,
    )

    chunk_index = mapped_column(Integer, nullable=False)
    content = mapped_column(Text, nullable=False)
    embedding = mapped_column(Vector(1536), nullable=False)
    created_at = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )

    # Relationship back to document
    document = relationship(
        "KnowledgeDocument",
        back_populates="chunks",
    )

    # Organization ownership
    organization_id = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=True,
    )

    __table_args__ = (
        Index("ix_knowledge_chunks_document_id", "document_id"),
        Index("ix_knowledge_chunks_chunk_index", "chunk_index"),
        Index("ix_knowledge_chunks_organization_id", "organization_id"),
    )