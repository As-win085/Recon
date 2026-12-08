import uuid
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.guardrails.intent import extract_intent
from app.guardrails.policy_matcher import match_policies
from app.guardrails.rules import evaluate_rules
from app.guardrails.explanations import build_explanation
from app.knowledge.embeddings import get_embedding_provider
from app.models.audit import GuardrailAuditLog
from app.schemas.guardrails import (
    GuardrailEvaluationResponse,
    GuardrailIntent,
    GuardrailReason,
    PolicyEvidence,
)


async def evaluate_request(
    session: AsyncSession,
    message: str,
    actor: str | None = None,
) -> GuardrailEvaluationResponse:
    """Evaluate a guardrail request through the full pipeline.

    The pipeline sequence is:
    1. Extract intent from the natural-language message (deterministic).
    2. Retrieve relevant Northwind policy evidence from pgvector (Phase 2).
    3. Apply deterministic rules to the intent + evidence.
    4. Build an evidence-based explanation.
    5. Persist an audit log record.

    The LLM is not involved in the final rule decision. This separation
    makes it possible to replace or improve the intent extractor later
    without changing the policy rules.
    """
    request_id = uuid.uuid4()
    evaluated_at = datetime.now(timezone.utc)

    # Step 1: Extract intent
    intent = extract_intent(message)

    # Step 2: Retrieve policy evidence
    provider = get_embedding_provider()
    evidence = await match_policies(
        session=session,
        provider=provider,
        intent=intent,
        message=message,
    )

    # Step 3: Apply deterministic rules
    rule_evaluation = evaluate_rules(intent, evidence)

    # Step 4: Build explanation
    explanation = build_explanation(intent, rule_evaluation.reasons, evidence, rule_evaluation.decision)

    # Step 5: Persist audit log
    reasons_serialized = [
        {
            "code": r.code,
            "message": r.message,
            "severity": r.severity,
            "policy_id": r.policy_id,
        }
        for r in rule_evaluation.reasons
    ]

    audit_log = GuardrailAuditLog(
        request_id=request_id,
        actor=actor,
        input_message=message,
        intent=intent.model_dump(),
        decision=rule_evaluation.decision,
        reasons=reasons_serialized,
        matched_policies=[p.model_dump() for p in evidence],
        explanation=explanation,
    )

    session.add(audit_log)
    await session.flush()

    return GuardrailEvaluationResponse(
        request_id=request_id,
        decision=rule_evaluation.decision,
        intent=intent,
        explanation=explanation,
        reasons=rule_evaluation.reasons,
        matched_policies=evidence,
        evaluated_at=evaluated_at,
    )