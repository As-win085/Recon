from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.config import settings
from app.assistant.harness import chat
from app.knowledge.embeddings import get_embedding_provider
from app.schemas.assistant import AssistantChatRequest, AssistantChatResponse
from app.core.dependencies import get_current_user, get_organization_context

router = APIRouter(
    prefix="/api/assistant",
    tags=["LLM Harness"],
)


@router.post(
    "/chat",
    response_model=AssistantChatResponse,
    summary="Chat with Recon's LLM Harness",
)
async def assistant_chat(
    request: AssistantChatRequest,
    session: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_user),
) -> AssistantChatResponse:
    """Chat with Recon's LLM Harness.

    Takes a natural-language message, evaluates it against Northwind policies
    using the deterministic Guardrails Engine, and returns a grounded explanation
    from the LLM harness.

    The decision is always the deterministic Recon decision. The LLM provides
    a grounded explanation using the retrieved policy evidence.
    """
    # Get user's organisation context for tenant isolation
    org_context = await get_organization_context(
        current_user=current_user,
        session=session,
    )
    organization_id = org_context.get("organization_id")

    try:
        result = await chat(
            session=session,
            provider=None,
            message=request.message,
            actor=request.actor,
            organization_id=organization_id,
        )
        return result
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Assistant chat failed.",
        ) from exc