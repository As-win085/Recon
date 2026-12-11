from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.guardrails import (
    GuardrailEvaluationRequest,
    GuardrailEvaluationResponse,
    AuditLogResponse,
)
from app.guardrails.evaluator import evaluate_request
from app.core.dependencies import get_optional_current_user, get_organization_context

router = APIRouter(
    prefix="/api/guardrails",
    tags=["Guardrails Engine"],
)


def _audit_response(item) -> AuditLogResponse:
    return AuditLogResponse(
        id=item.id,
        request_id=item.request_id,
        actor=item.actor,
        decision=item.decision,
        explanation=item.explanation,
        created_at=item.created_at,
        organization_id=item.organization_id,
        policy_version_snapshot=item.policy_version_snapshot,
    )


@router.post(
    "/evaluate",
    response_model=GuardrailEvaluationResponse,
    summary="Evaluate a guardrail request against Northwind policies",
)
async def evaluate_guardrail(
    request: GuardrailEvaluationRequest,
    session: AsyncSession = Depends(get_db),
    current_user = Depends(get_optional_current_user),
) -> GuardrailEvaluationResponse:
    """Evaluate a guardrail request against Northwind policies.

    Takes a natural-language message (e.g. "Can I deploy my billing fix
    to production this Friday?"), extracts the intent, retrieves relevant
    policies, applies deterministic rules, and returns a decision with
    explanation and evidence.

    Decision values: allow, warn, block, requires_approval

    Tenant isolation: the user's active organisation context is applied.
    A request-supplied ``organization_id`` is never trusted; it is derived
    from the authenticated user's active membership only.
    """
    # Derive tenant context server-side; ignore any client-supplied org id.
    organization_id = None
    if current_user is not None:
        org_context = await get_organization_context(
            current_user=current_user,
            session=session,
        )
        organization_id = org_context.get("organization_id")

    try:
        result = await evaluate_request(
            session=session,
            message=request.message,
            actor=request.actor,
            organization_id=organization_id,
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
    current_user = Depends(get_optional_current_user),
) -> list[AuditLogResponse]:
    """List recent audit log entries for guardrail evaluations.

    Limits: 1-200 entries returned, newest first.

    Tenant isolation: non-platform users only see audit records for their
    own organisation. Platform administrators see all records.
    """
    if limit < 1 or limit > 200:
        raise HTTPException(
            status_code=400,
            detail="limit must be between 1 and 200",
        )

    from app.models import GuardrailAuditLog
    from app.models import User

    statement = select(GuardrailAuditLog)

    is_platform_admin = bool(
        current_user is not None
        and isinstance(current_user, User)
        and getattr(current_user, "is_superuser", False)
    )
    if not is_platform_admin:
        organization_id = None
        if current_user is not None:
            org_context = await get_organization_context(
                current_user=current_user,
                session=session,
            )
            organization_id = org_context.get("organization_id")
        if organization_id is None:
            # Anonymous or organisation-less users see no tenant records.
            return []
        statement = statement.where(
            GuardrailAuditLog.organization_id == organization_id
        )

    statement = (
        statement.order_by(GuardrailAuditLog.created_at.desc()).limit(limit)
    )
    result = await session.execute(statement)
    logs = result.scalars().all()
    return [_audit_response(item) for item in logs]


@router.get(
    "/audit/{request_id}",
    response_model=AuditLogResponse,
    summary="Retrieve a specific audit log entry by request ID",
)
async def get_audit_log(
    request_id: str,
    session: AsyncSession = Depends(get_db),
    current_user = Depends(get_optional_current_user),
) -> AuditLogResponse:
    """Retrieve a specific audit log entry by its request ID.

    Tenant isolation: records belonging to another organisation are treated
    as not found so their existence is not disclosed.
    """
    from uuid import UUID

    from app.models import GuardrailAuditLog, User

    try:
        uuid_obj = UUID(request_id)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid request ID format",
        ) from None

    statement = select(GuardrailAuditLog).where(
        GuardrailAuditLog.id == uuid_obj
    )
    result = await session.execute(statement)
    item = result.scalar_one_or_none()

    if item is None:
        raise HTTPException(
            status_code=404,
            detail="Audit log entry not found",
        ) from None

    is_platform_admin = bool(
        current_user is not None
        and isinstance(current_user, User)
        and getattr(current_user, "is_superuser", False)
    )
    if not is_platform_admin:
        organization_id = None
        if current_user is not None:
            org_context = await get_organization_context(
                current_user=current_user,
                session=session,
            )
            organization_id = org_context.get("organization_id")
        if (
            organization_id is None
            or item.organization_id is None
            or str(item.organization_id) != str(organization_id)
        ):
            raise HTTPException(
                status_code=404,
                detail="Audit log entry not found",
            ) from None

    return _audit_response(item)
