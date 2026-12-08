from pathlib import Path
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.database import get_db
from app.schemas.guardrails import (
    GuardrailEvaluationRequest,
    GuardrailEvaluationResponse,
    AuditLogResponse,
)
from app.guardrails.evaluator import evaluate_request
from app.knowledge.embeddings import get_embedding_provider

router = APIRouter(
    prefix="/api/guardrails",
    tags=["Guardrails Engine"],
)


@router.post(
    "/evaluate",
    response_model=GuardrailEvaluationResponse,
    summary="Evaluate a guardrail request against Northwind policies",
)
async def evaluate_guardrail(
    request: GuardrailEvaluationRequest,
    session: AsyncSession = Depends(get_db),
    provider: ... = Depends(get_embedding_provider),
) -> GuardrailEvaluationResponse:
    """Evaluate a guardrail request against Northwind policies.

    Takes a natural-language message (e.g. "Can I deploy my billing fix
    to production this Friday?"), extracts the intent, retrieves relevant
    policies, applies deterministic rules, and returns a decision with
    explanation and evidence.

    Decision values: allow, warn, block, requires_approval
    """
    try:
        result = await evaluate_request(
            session=session,
            message=request.message,
            actor=request.actor,
        )
        return result
    except ValueError as exc:
        await session.rollback()
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        await session.rollback()
        raise HTTPException(
            status_code=500,
            detail="Guardrails evaluation failed.",
        ) from exc


@router.get(
    "/audit",
    response_model=list[AuditLogResponse],
    summary="List audit log entries for guardrail evaluations",
)
async def list_audit_logs(
    limit: int = 50,
    session: AsyncSession = Depends(get_db),
) -> list[AuditLogResponse]:
    """List recent audit log entries for guardrail evaluations.

    Limits: 1-200 entries returned, newest first.
    """
    if limit < 1 or limit > 200:
        raise HTTPException(
            status_code=400,
            detail="limit must be between 1 and 200",
        )

    from app.models import GuardrailAuditLog

    statement = (
        select(GuardrailAuditLog)
        .order_by(GuardrailAuditLog.created_at.desc())
        .limit(limit)
    )
    result = await session.execute(statement)
    logs = result.scalars().all()

    return [
        AuditLogResponse(
            id=item.id,
            request_id=item.request_id,
            actor=item.actor,
            decision=item.decision,
            explanation=item.explanation,
            created_at=item.created_at,
        )
        for item in logs
    ]


@router.get(
    "/audit/{request_id}",
    response_model=AuditLogResponse,
    summary="Retrieve a specific audit log entry by request ID",
)
async def get_audit_log(
    request_id: str,
    session: AsyncSession = Depends(get_db),
) -> AuditLogResponse:
    """Retrieve a specific audit log entry by its request ID."""
    from uuid import UUID

    try:
        uuid_obj = UUID(request_id)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid request ID format",
        ) from None

    from app.models import GuardrailAuditLog

    statement = select(GuardrailAuditLog).where(GuardrailAuditLog.id == uuid_obj)
    result = await session.execute(statement)
    item = result.scalar_one_or_none()

    if item is None:
        raise HTTPException(
            status_code=404,
            detail="Audit log entry not found",
        ) from None

    return AuditLogResponse(
        id=item.id,
        request_id=item.request_id,
        actor=item.actor,
        decision=item.decision,
        explanation=item.explanation,
        created_at=item.created_at,
    )