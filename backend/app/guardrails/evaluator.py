import uuid
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.guardrails.intent import extract_intent
from app.guardrails.policy_matcher import match_policies
from app.guardrails.rules import evaluate_rules
from app.guardrails.explanations import build_explanation
from app.knowledge.embeddings import get_embedding_provider
from app.models.audit import GuardrailAuditLog
from app.policy_resolver import resolve_policies
from app.schemas.guardrails import (
    GuardrailEvaluationResponse,
    GuardrailIntent,
    GuardrailReason,
    PolicyEvidence,
)
from app.services.redaction import redaction, redact_sensitive_values


def _as_uuid(value):
    if value is None:
        return None
    try:
        return uuid.UUID(str(value))
    except (ValueError, TypeError):
        return None


async def evaluate_request(
    session: AsyncSession,
    message: str,
    actor: str | None = None,
    organization_id: str | None = None,
    workspace_id: str | None = None,
    repository_id: str | None = None,
) -> GuardrailEvaluationResponse:
    """Evaluate a guardrail request through the full pipeline.

    Pipeline: extract intent → resolve policy versions (tenant-scoped) →
    retrieve policy evidence → apply deterministic rules → explain → audit.

    The LLM is not involved in the final rule decision.

    Every decision's audit record stores the exact resolved policy version
    IDs and checksums used (policy snapshot).
    """
    request_id = uuid.uuid4()
    evaluated_at = datetime.now(timezone.utc)

    # Step 0: Resolve applicable policy versions (tenant-scoped snapshot).
    try:
        resolution = await resolve_policies(
            session=session,
            organization_id=organization_id,
            workspace_id=workspace_id,
            repository_id=repository_id,
        )
    except Exception:
        resolution = {
            "policy_versions": [],
            "effective_policy_versions": [],
            "mandatory_constraints": [],
            "conflicts": [],
        }

    # Step 1: Extract intent
    intent = extract_intent(message)

    # Step 2: Retrieve policy evidence
    provider = get_embedding_provider()
    evidence = await match_policies(
        session=session,
        provider=provider,
        intent=intent,
        message=message,
        organization_id=organization_id,
    )

    # Step 3: Apply deterministic rules
    rule_evaluation = evaluate_rules(intent, evidence)

    # Step 4: Build explanation
    explanation = build_explanation(intent, rule_evaluation.reasons, evidence, rule_evaluation.decision)

    # Step 5: Persist audit log with exact policy version snapshot
    # Redact sensitive fields from input and explanation before persisting
    redacted_message = redaction.redact_value(message)
    redacted_explanation = redaction.redact_value(explanation)

    reasons_serialized = [
        {
            "code": r.code,
            "message": r.message,
            "severity": r.severity,
            "policy_id": r.policy_id,
        }
        for r in rule_evaluation.reasons
    ]

    policy_snapshot = resolution.get("effective_policy_versions", [])

    audit_log = GuardrailAuditLog(
        request_id=request_id,
        actor=actor,
        input_message=redacted_message,
        intent=intent.model_dump(),
        decision=rule_evaluation.decision,
        reasons=reasons_serialized,
        matched_policies=[p.model_dump() for p in evidence],
        explanation=redacted_explanation,
        organization_id=_as_uuid(organization_id),
        policy_version_snapshot=policy_snapshot,
    )

    session.add(audit_log)
    await session.flush()

    return GuardrailEvaluationResponse(
        request_id=request_id,
        decision=rule_evaluation.decision,
        intent=intent,
        explanation=explanation,  # Unexplained response still available to caller
        reasons=rule_evaluation.reasons,
        matched_policies=evidence,
        evaluated_at=evaluated_at,
    )