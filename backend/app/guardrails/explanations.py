from app.schemas.guardrails import (
    GuardrailIntent,
    GuardrailReason,
    PolicyEvidence,
)


def build_explanation(
    intent: GuardrailIntent,
    reasons: list[GuardrailReason],
    evidence: list[PolicyEvidence],
    decision: str,
) -> str:
    """Build an explanation using only the extracted intent,
    evaluated reasons and retrieved policy evidence.

    The explanation does not ask an LLM to invent a policy citation
    or manufacture a justification. It uses the actual retrieved
    policy identifiers and the deterministic rule results.
    """
    if not evidence:
        return (
            "Recon could not find relevant policy evidence. "
            "It cannot confirm that this request complies with Northwind policy. "
            "Check with the appropriate policy owner before proceeding."
        )

    # Start with the decision
    explanation_parts = [f"Decision: {decision}"]

    # Add matched policy information
    seen_policies = set()
    policy_details = []
    for item in evidence:
        key = (item.policy_id, item.source_path)
        if key in seen_policies:
            continue
        seen_policies.add(key)
        policy_details.append(
            f"- {item.policy_id}: {item.title} ({item.source_path})"
        )

    if policy_details:
        explanation_parts.append("Matching policies:")
        explanation_parts.extend(policy_details)

    # Add the triggered reasons
    if reasons:
        explanation_parts.append("Triggered rules:")
        for reason in reasons:
            explanation_parts.append(
                f"  [{reason.severity}] {reason.code}: {reason.message}"
            )

    # Add intent summary
    explanation_parts.append("Request intent:")
    explanation_parts.append(
        f"  Action: {intent.action}, Environment: {intent.environment}"
    )
    if intent.deployment_day:
        explanation_parts.append(f"  Day: {intent.deployment_day}")
    if intent.service:
        explanation_parts.append(f"  Service: {intent.service}")
    if intent.on_call_approval != "unknown":
        explanation_parts.append(
            f"  On-call approval: {intent.on_call_approval}"
        )
    if intent.additional_review_status != "unknown":
        explanation_parts.append(
            f"  Additional review: {intent.additional_review_status}"
        )

    return "\n".join(explanation_parts)