from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.config import settings
from app.assistant.harness import chat
from app.knowledge.embeddings import get_embedding_provider
from app.schemas.assistant import AssistantChatRequest, AssistantChatResponse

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
    provider: ... = Depends(get_embedding_provider),
) -> AssistantChatResponse:
    """Chat with Recon's LLM Harness.

    Takes a natural-language message, evaluates it against Northwind policies
    using the deterministic Guardrails Engine, and returns a grounded explanation
    from the LLM harness.

    The decision is always the deterministic Recon decision. The LLM provides
    a grounded explanation using the retrieved policy evidence.
    """
    try:
        result = await chat(
            session=session,
            provider=provider,
            message=request.message,
            actor=request.actor,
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