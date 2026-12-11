from typing import List
from sqlalchemy.ext.asyncio import AsyncSession
from app.knowledge.embeddings import EmbeddingProvider
from app.knowledge.retriever import search_knowledge
from app.schemas.guardrails import PolicyEvidence
from app.core.dependencies import get_organization_context


def build_policy_query(intent: "GuardrailIntent", message: str) -> str:
    """Build a search query from the extracted intent and original message.

    This helps focus the semantic search on relevant policy areas.
    """
    parts = [message, intent.action, intent.environment]
    if intent.deployment_day:
        parts.append(intent.deployment_day)
    if intent.service:
        parts.append(intent.service)
    # Add policy-specific keywords based on action
    if intent.action == "deploy":
        parts.extend(
            [
                "production release policy",
                "on-call engineer approval",
                "automated tests",
                "code review",
                "rollback plan",
                "deployment summary",
            ]
        )
    return " ".join(part for part in parts if part and part != "unknown")


async def match_policies(
    session: AsyncSession,
    provider: EmbeddingProvider,
    intent: "GuardrailIntent",
    message: str,
    top_k: int = 10,
    organization_id: str | None = None,
) -> List[PolicyEvidence]:
    """Search the Phase 2 pgvector knowledge base and convert results
    into typed policy evidence.

    Retrieval note: This uses the Phase 2 search_knowledge() result shape.
    If your implementation returns ORM rows or uses different dictionary keys,
    adapt this mapping to the actual result. Do not silently replace missing
    evidence with invented policy text.

    Tenant isolation: filters results by organisation if organization_id is provided.
    """
    query = build_policy_query(intent, message)
    results = await search_knowledge(
        session=session,
        query=query,
        provider=provider,
        top_k=top_k,
        organization_id=organization_id,
    )

    evidence: List[PolicyEvidence] = []
    for item in results:
        # The Phase 2 retriever returns dicts with these keys:
        # policy_id, title, department, priority, source_path, chunk_id,
        # chunk_index, content, similarity
        evidence.append(
            PolicyEvidence(
                policy_id=item.get("policy_id", "unknown"),
                title=item.get("title", "Unknown Policy"),
                department=item.get("department", "Unknown"),
                priority=item.get("priority", "low"),
                source_path=item.get("source_path", "unknown"),
                chunk_id=str(item.get("chunk_id", "unknown")),
                chunk_index=item.get("chunk_index", 0),
                content=item.get("content", ""),
                similarity=float(item.get("similarity", 0.0)),
            )
        )
    return evidence