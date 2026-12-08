import hashlib
from pathlib import Path
from typing import Any

from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.models.knowledge import KnowledgeDocument, KnowledgeChunk
from app.knowledge.parser import parse_markdown, DocumentParseError
from app.knowledge.chunker import split_into_chunks
from app.knowledge.embeddings import get_embedding_provider, EmbeddingProvider


def calculate_checksum(content: str) -> str:
    """Calculate SHA-256 checksum for document content."""
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


async def ingest_document(
    session: AsyncSession,
    file_path: Path,
    provider: EmbeddingProvider,
    source_path: str | None = None,
) -> dict[str, Any]:
    """Ingest a single Markdown document into the knowledge base.

    Handles:
    - Parsing markdown and extracting metadata
    - Checking for unchanged documents (checksum comparison)
    - Chunking document content
    - Generating embeddings
    - Saving to database
    """
    relative_path = source_path or file_path.name

    # Parse the markdown document
    try:
        parsed = parse_markdown(file_path)
    except DocumentParseError as e:
        return {
            "status": "failed",
            "source_path": relative_path,
            "reason": str(e),
            "policy_id": None,
            "chunks": 0,
        }

    policy_id = parsed.get("policy_id", "unknown")

    # Calculate checksum to detect changes
    checksum = calculate_checksum(parsed["content"])

    # Check if document already exists with same checksum
    result = await session.execute(
        select(KnowledgeDocument).where(
            KnowledgeDocument.policy_id == policy_id
        )
    )
    document = result.scalar_one_or_none()

    is_existing = document is not None

    if document is not None:
        # Check if content has changed
        if document.checksum == checksum:
            # Unchanged document - skip embedding generation
            return {
                "status": "skipped",
                "source_path": relative_path,
                "policy_id": document.policy_id,
                "chunks": len(document.chunks) if document.chunks else 0,
            }

        # Document has changed - delete old chunks
        await session.execute(
            delete(KnowledgeChunk).where(
                KnowledgeChunk.document_id == document.id
            )
        )
        await session.flush()

    # Create or update the document record
    if document is None:
        document = KnowledgeDocument(
            policy_id=policy_id,
            title=parsed.get("title", "Untitled"),
            department=parsed.get("department", "Unknown"),
            priority=parsed.get("priority", "medium"),
            version=parsed.get("version", 1),
            source_path=relative_path,
            content=parsed["content"],
            checksum=checksum,
            custom_metadata={},
        )
        session.add(document)
        await session.flush()
        status = "created"
    else:
        # Update existing document
        document.title = parsed.get("title", document.title)
        document.department = parsed.get("department", document.department)
        document.priority = parsed.get("priority", document.priority)
        document.version = parsed.get("version", document.version)
        document.source_path = relative_path
        document.content = parsed["content"]
        document.checksum = checksum
        status = "updated"

    # Chunk the document
    chunks = split_into_chunks(
        parsed["content"],
        chunk_size=settings.knowledge_chunk_size,
        overlap=settings.knowledge_chunk_overlap,
    )

    # Generate embeddings for chunks
    embedding_provider = get_embedding_provider()

    # Process chunks in batches
    chunk_embeddings = await embedding_provider.embed_documents(chunks)

    # Create chunk records
    for index, (chunk_text, embedding) in enumerate(zip(chunks, chunk_embeddings)):
        chunk = KnowledgeChunk(
            document_id=document.id,
            chunk_index=index,
            content=chunk_text,
            embedding=embedding,
        )
        session.add(chunk)

    await session.flush()

    return {
        "status": status,
        "source_path": relative_path,
        "policy_id": document.policy_id,
        "chunks": len(chunks),
    }


async def ingest_directory(
    session: AsyncSession,
    directory: Path = None,
    provider: EmbeddingProvider | None = None,
) -> dict[str, Any]:
    """Ingest all Markdown documents from a directory.

    Scans the knowledge base directory, parses each file,
    and ingests changed or new documents.
    """
    if directory is None:
        directory = Path(settings.knowledge_base_path)

    if not directory.exists():
        raise ValueError(f"Knowledge base directory does not exist: {directory}")

    provider = provider or get_embedding_provider()

    # Find all Markdown files
    md_files = sorted(directory.rglob("*.md"))

    if not md_files:
        return {
            "total_files": 0,
            "successful": 0,
            "skipped": 0,
            "failed": 0,
            "results": [],
        }

    results = []
    successful = 0
    skipped = 0
    failed = 0

    for file_path in md_files:
        result = await ingest_document(session, file_path, provider)
        results.append(result)

        if result["status"] in ("created", "updated"):
            successful += 1
        elif result["status"] == "skipped":
            skipped += 1
        else:
            failed += 1

    return {
        "total_files": len(md_files),
        "successful": successful,
        "skipped": skipped,
        "failed": failed,
        "results": results,
    }