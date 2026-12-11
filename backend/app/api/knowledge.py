from pathlib import Path
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
)
from sqlalchemy import select, func, false
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import Settings
from app.database import get_db
from app.core.dependencies import get_optional_current_user, get_organization_context
from app.schemas.knowledge import (
    IngestionResultItem,
    IngestionResponse,
    KnowledgeSearchRequest,
    KnowledgeSearchResponse,
    DocumentSummary,
    ListDocumentsResponse,
)
from app.models.knowledge import KnowledgeDocument, KnowledgeChunk
from app.knowledge.embeddings import get_embedding_provider, EmbeddingProvider
from app.knowledge.ingestion import ingest_directory
from app.knowledge.retriever import search_knowledge

router = APIRouter(prefix="/api/knowledge", tags=["knowledge"])


@router.post(
    "/ingest",
    response_model=IngestionResponse,
    summary="Ingest Markdown documents into knowledge base",
)
async def ingest_knowledge(
    session: AsyncSession = Depends(get_db),
) -> IngestionResponse:
    """Ingest all Markdown documents from the knowledge base directory.

    Scans the knowledge base directory, parses each file,
    and ingests new or changed documents.
    Unchanged documents are skipped to avoid redundant embedding generation.

    Returns a summary of the ingestion operation including
    how many files were processed, created, updated, or skipped.
    """
    provider = get_embedding_provider()
    result = await ingest_directory(session, provider=provider)

    successful = sum(
        1 for r in result["results"] if r["status"] in ("created", "updated")
    )
    skipped = sum(1 for r in result["results"] if r["status"] == "skipped")
    failed = sum(1 for r in result["results"] if r["status"] == "failed")

    return IngestionResponse(
        total_files=result["total_files"],
        successful=successful,
        skipped=skipped,
        failed=failed,
        results=[
            IngestionResultItem(
                status=r["status"],
                source_path=r["source_path"],
                reason=r.get("reason"),
                policy_id=r.get("policy_id"),
                chunks=r.get("chunks", 0),
            )
            for r in result["results"]
        ],
    )


@router.post(
    "/search",
    response_model=KnowledgeSearchResponse,
    summary="Search knowledge base using semantic similarity",
)
async def search_knowledge_endpoint(
    request: KnowledgeSearchRequest,
    session: AsyncSession = Depends(get_db),
    current_user = Depends(get_optional_current_user),
) -> KnowledgeSearchResponse:
    """Search the knowledge base using semantic vector similarity.

    Takes an employee query and returns the most relevant
    policy sections with source metadata and similarity scores.

    The search can be filtered by department or specific policy ID,
    and a similarity threshold can be set to control result relevance.

    Tenant isolation: only returns knowledge from the user's organisation.
    """
    provider = get_embedding_provider()

    # Get user's organisation context for tenant isolation
    organization_id = None
    if current_user is not None:
        org_context = await get_organization_context(
            current_user=current_user,
            session=session,
        )
        organization_id = org_context.get("organization_id")

    matches = await search_knowledge(
        session=session,
        query=request.query,
        provider=provider,
        top_k=request.top_k,
        department=request.department,
        policy_id=request.policy_id,
        similarity_threshold=request.similarity_threshold,
        organization_id=organization_id,
    )

    return KnowledgeSearchResponse(
        query=request.query,
        total_matches=len(matches),
        matches=matches,
    )


@router.get(
    "/documents",
    response_model=ListDocumentsResponse,
    summary="List all ingested knowledge documents",
)
async def list_documents(
    session: AsyncSession = Depends(get_db),
    current_user = Depends(get_optional_current_user),
) -> ListDocumentsResponse:
    """List all documents currently in the knowledge base.

    Returns summary information for each document including
    policy ID, title, department, priority, version, and chunk count.
    Tenant isolation: only returns knowledge from the user's organisation.
    """
    # Get user's organisation context for tenant isolation
    organization_id = None
    if current_user is not None:
        org_context = await get_organization_context(
            current_user=current_user,
            session=session,
        )
        organization_id = org_context.get("organization_id")

    query = select(KnowledgeDocument).options(
        selectinload(KnowledgeDocument.chunks)
    )
    if organization_id:
        import uuid as _uuid

        try:
            query = query.where(
                KnowledgeDocument.organization_id
                == _uuid.UUID(str(organization_id))
            )
        except (ValueError, TypeError):
            query = query.where(false())

    result = await session.execute(query)
    documents = result.scalars().all()

    doc_summaries = []
    for doc in documents:
        chunk_count = len(doc.chunks) if doc.chunks else 0
        doc_summaries.append(
            DocumentSummary(
                policy_id=doc.policy_id,
                title=doc.title,
                department=doc.department,
                priority=doc.priority,
                version=doc.version,
                source_path=doc.source_path,
                chunks=chunk_count,
                created_at=doc.created_at,
            )
        )

    return ListDocumentsResponse(
        total_documents=len(doc_summaries),
        documents=doc_summaries,
    )