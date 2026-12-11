from datetime import datetime
from pydantic import BaseModel, Field
from typing import Any, Literal


class IngestionResultItem(BaseModel):
    """Individual result from a document ingestion operation."""
    status: Literal["created", "updated", "skipped", "failed"]
    source_path: str
    reason: str | None = None
    policy_id: str | None = None
    chunks: int = 0

    class Config:
        from_attributes = True


class IngestionResponse(BaseModel):
    """Response from the knowledge base ingestion endpoint."""
    total_files: int
    successful: int
    skipped: int
    failed: int
    results: list[IngestionResultItem]

    class Config:
        from_attributes = True


class KnowledgeSearchRequest(BaseModel):
    """Request format for knowledge base semantic search."""
    query: str = Field(
        min_length=1,
        max_length=2000,
        description="The employee's question or search query",
    )
    top_k: int = Field(
        default=5,
        ge=1,
        le=20,
        description="Number of top results to return",
    )
    department: str | None = Field(
        default=None,
        description="Filter results by department",
    )
    policy_id: str | None = Field(
        default=None,
        description="Filter results by specific policy ID",
    )
    similarity_threshold: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Minimum similarity threshold (0-1)",
    )

    class Config:
        from_attributes = True


class KnowledgeSearchResponse(BaseModel):
    """Response from knowledge base search endpoint."""
    query: str
    total_matches: int
    matches: list[dict[str, Any]]

    class Config:
        from_attributes = True


class DocumentSummary(BaseModel):
    """Summary of an ingested document."""
    policy_id: str
    title: str
    department: str
    priority: str
    version: int
    source_path: str
    chunks: int
    created_at: datetime | None = None

    class Config:
        from_attributes = True


class ListDocumentsResponse(BaseModel):
    """Response from listing all ingested documents."""
    total_documents: int
    documents: list[DocumentSummary]

    class Config:
        from_attributes = True