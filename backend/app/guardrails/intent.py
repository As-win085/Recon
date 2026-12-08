import re
from app.schemas.guardrails import GuardrailIntent


def _contains(pattern: str, text: str) -> bool:
    """Check if a regex pattern is found in text (case-insensitive)."""
    return bool(re.search(pattern, text, re.IGNORECASE))


def extract_intent(message: str) -> GuardrailIntent:
    """Extract a structured intent from a natural-language request.

    This is a deterministic baseline. It does not make policy decisions.
    An unknown intent field means the extractor could not determine the value.
    """
    text = message.lower()

    action = "unknown"
    if _contains(
        r"\b(deploy|deployment|release|ship|push to production)\b", text
    ):
        action = "deploy"
    elif _contains(r"\b(delete|remove|erase)\b", text):
        action = "delete"
    elif _contains(r"\b(access|view|read)\b", text):
        action = "access"
    elif _contains(r"\b(change|modify|update)\b", text):
        action = "modify"

    environment = "unknown"
    if _contains(r"\b(production|prod)\b", text):
        environment = "production"

    deployment_day = None
    if _contains(r"\bfriday\b", text):
        deployment_day = "friday"
    elif _contains(r"\bmonday\b", text):
        deployment_day = "monday"
    elif _contains(r"\b(tuesday|wednesday|thursday)\b", text):
        deployment_day = "weekday"

    service = None
    # Extract service/domain mentions
    if _contains(r"\bbilling\b", text):
        service = "billing"
    if _contains(r"\bpayment\b", text):
        service = "payments" if service != "billing" else service
    if _contains(r"\bcustomer.data\b" r"\b|customer.data\b", text):
        service = "customer-data" if service is None else service
    if _contains(r"\bcustomer.info\b", text):
        service = "customer-data" if service is None else service

    on_call_approval = "unknown"
    if _contains(r"\bon.call.approved\b", text) or _contains(
        r"\bapproved.by.on.call\b", text
    ):
        on_call_approval = "approved"
    elif _contains(r"\bno.on.call.approval\b", text) or _contains(
        r"\bnot.approved.by.on.call\b", text
    ):
        on_call_approval = "not_approved"

    additional_review_status = "unknown"
    # Check for additional review completion status
    if _contains(
        r"\badditional.review\b", text
    ) and _contains(r"\bcompleted\b", text):
        additional_review_status = "passed"
    elif _contains(
        r"\badditional.review\b", text
    ) and _contains(r"\b(not.done|missing|pending)\b", text):
        additional_review_status = "failed"

    return GuardrailIntent(
        action=action,
        environment=environment,
        deployment_day=deployment_day,
        service=service,
        on_call_approval=on_call_approval,
        additional_review_status=additional_review_status,
    )