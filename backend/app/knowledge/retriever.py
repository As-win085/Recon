import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.knowledge import KnowledgeDocument, KnowledgeChunk
from app.knowledge.embeddings import get_embedding_provider, EmbeddingProvider


async def search_knowledge(
    session: AsyncSession,
    query: str,
    provider: EmbeddingProvider | None = None,
    top_k: int = 5,
    department: str | None = None,
    policy_id: str | None = None,
    similarity_threshold: float | None = None,
    organization_id: str | None = None,
) -> list[dict[str, Any]]:
    """Search the knowledge base using semantic vector similarity.

    Performs the following:
    1. Embed the query text
    2. Search for similar chunks using cosine distance
    3. Return relevant policy sections with metadata

    The search respects tenant isolation - only chunks from the
    user's organisation are returned. If organization_id is None,
    all accessible chunks are returned (backward compatibility).

    Returns a list of matching results, each containing:
    - The policy section content
    - Source document metadata (policy_id, title, department)
    - Similarity score
    """
    if not query or not query.strip():
        raise ValueError("Search query cannot be empty")

    if top_k < 1 or top_k > 20:
        raise ValueError("top_k must be between 1 and 20")

    provider = provider or get_embedding_provider()

    # Embed the query
    query_embedding = await provider.embed_query(query)

    # Build the search query
    # We'll search for chunks with similar embeddings
    stmt = select(
        KnowledgeChunk,
        KnowledgeDocument,
    ).join(
        KnowledgeDocument,
        KnowledgeChunk.document_id == KnowledgeDocument.id,
    )

    # Apply organisation scoping for tenant isolation
    # If organization_id is provided, filter to only that organisation's resources
    # This ensures users cannot access another organisation's knowledge
    if organization_id is not None:
        try:
            organization_uuid = uuid.UUID(str(organization_id))
        except (ValueError, TypeError):
            organization_uuid = None
        if organization_uuid is not None:
            stmt = stmt.where(
                KnowledgeDocument.organization_id == organization_uuid
            )
        else:
            # Fail closed: an invalid tenant id must not return other tenants.
            return []

    # Apply filters
    if department:
        stmt = stmt.where(KnowledgeDocument.department == department)
    if policy_id:
        stmt = stmt.where(KnowledgeDocument.policy_id == policy_id)

    # Execute the query
    result = await session.execute(stmt)
    rows = result.all()

    # Calculate similarity for each result
    from math import sqrt

    def cosine_similarity(a, b):
        """Calculate cosine similarity between two vectors."""
        if not a or not b:
            return 0.0
        dot_product = sum(x * y for x, y in zip(a, b))
        magnitude_a = sqrt(sum(x * x for x in a))
        magnitude_b = sqrt(sum(y * y for y in b))
        if magnitude_a == 0 or magnitude_b == 0:
            return 0.0
        return dot_product / (magnitude_a * magnitude_b)

    # Build results with similarity scores
    results = []
    for chunk, document in rows:
        chunk_embedding = chunk.embedding
        if chunk_embedding is None:
            continue

        similarity = cosine_similarity(query_embedding, chunk_embedding)

        # Apply similarity threshold
        threshold = similarity_threshold or settings.knowledge_similarity_threshold
        if similarity < threshold:
            continue

        results.append({
            "similarity": float(similarity),
            "policy_id": document.policy_id,
            "title": document.title,
            "department": document.department,
            "priority": document.priority,
            "version": document.version,
            "source_path": document.source_path,
            "content": chunk.content,
            "chunk_index": chunk.chunk_index,
        })

    # Sort by similarity (highest first)
    results.sort(key=lambda x: x["similarity"], reverse=True)

    # Return top_k results
    return results[:top_k]