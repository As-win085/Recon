from dataclasses import dataclass
from typing import List
from app.schemas.guardrails import (
    GuardrailIntent,
    GuardrailReason,
    PolicyEvidence,
)


@dataclass
class RuleEvaluation:
    """Result of applying deterministic rules to policy evidence."""
    decision: str
    reasons: List[GuardrailReason]


def evaluate_rules(
    intent: GuardrailIntent,
    evidence: List[PolicyEvidence],
) -> RuleEvaluation:
    """Apply deterministic rules grounded in retrieved Northwind policies.

    Decision precedence: block > requires_approval > warn > allow

    Key rules:
    - No evidence means we cannot grant permission (cautious warning).
    - Friday production deployments require on-call engineer approval.
    - Billing/payments/customer-data changes require additional review.
    - Failed tests or missing mandatory code review take precedence.
    - A missing policy match must never become 'allow'.
    """
    reasons: List[GuardrailReason] = []
    decisions: List[str] = []

    policy_ids = {item.policy_id for item in evidence}
    release_policy_found = "NW-ENG-001" in policy_ids

    # Rule: No evidence means cautious warning, not permission
    if not evidence:
        return RuleEvaluation(
            decision="warn",
            reasons=[
                GuardrailReason(
                    code="NO_POLICY_EVIDENCE",
                    message="Recon could not find relevant policy evidence for this request. "
                    "It cannot confirm that this request complies with Northwind policy. "
                    "Check with the appropriate policy owner before proceeding.",
                    severity="warning",
                    policy_id=None,
                )
            ],
        )

    # Rule: Friday production deployments require on-call approval
    if (
        intent.action == "deploy"
        and intent.environment == "production"
        and intent.deployment_day == "friday"
    ):
        if intent.on_call_approval == "unknown":
            decisions.append("requires_approval_on_call")
            reasons.append(
                GuardrailReason(
                    code="FRIDAY_ON_CALL_APPROVAL_REQUIRED",
                    message=(
                        "Friday production deployments require approval from "
                        "the designated on-call engineer. The request does not "
                        "confirm that on-call approval has been obtained."
                    ),
                    severity="critical",
                    policy_id="NW-ENG-001" if release_policy_found else None,
                )
            )
        elif intent.on_call_approval == "not_approved":
            decisions.append("block_friday_no_approval")
            reasons.append(
                GuardrailReason(
                    code="FRIDAY_ON_CALL_DENIED",
                    message="Friday production deployment is blocked: on-call "
                    "engineer explicitly denied approval.",
                    severity="critical",
                    policy_id="NW-ENG-001" if release_policy_found else None,
                )
            )
        elif intent.on_call_approval == "approved":
            # Approved - continue checking other rules
            decisions.append("on_call_approved")

    # Rule: Billing/payments/customer-data require additional review
    sensitive_services = {"billing", "payments", "customer-data"}
    if intent.service in sensitive_services:
        if intent.additional_review_status != "passed":
            decisions.append("requires_additional_review")
            reasons.append(
                GuardrailReason(
                    code="SENSITIVE_SERVICE_ADDITIONAL_REVIEW",
                    message=(
                        f"The change involves {intent.service}. The release policy "
                        "requires additional review for billing, payments or "
                        "customer-data changes. The request does not confirm that "
                        "this review has been completed."
                    ),
                    severity="critical",
                    policy_id="NW-ENG-001" if release_policy_found else None,
                )
            )
        else:
            decisions.append("additional_review_passed")

    # Rule: Failed automated tests block the request
    # Check if any evidence mentions test failures
    has_test_failure = any(
        "test" in (r.content or "").lower() and "fail" in (r.content or "").lower()
        for r in evidence
    )
    if has_test_failure:
        decisions.append("tests_failed")
        reasons.append(
            GuardrailReason(
                code="AUTOMATED_TESTS_FAILED",
                message="Automated test suite failed for the requested change. "
                "Production deployment cannot proceed until tests pass.",
                severity="critical",
                policy_id="NW-ENG-001" if release_policy_found else None,
            )
        )

    # Rule: Missing mandatory code review block
    has_code_review = any(
        "code review" in (r.content or "").lower() and "approved" in (r.content or "").lower()
        for r in evidence
    )
    if intent.action in {"deploy", "modify"} and not has_code_review:
        decisions.append("no_code_review")
        reasons.append(
            GuardrailReason(
                code="MISSING_CODE_REVIEW",
                message="A required code review has not been approved for this "
                "change. Production deployment requires an approved code "
                "review before merging.",
                severity="critical",
                policy_id="NW-ENG-001" if release_policy_found else None,
            )
        )

    # Determine final decision based on precedence
    # precedence: block > requires_approval > warn > allow
    if "block_friday_no_approval" in decisions:
        decision = "block"
    elif "tests_failed" in decisions:
        decision = "block"
    elif "no_code_review" in decisions:
        decision = "block"
    elif "requires_approval_on_call" in decisions:
        decision = "requires_approval"
    elif "requires_additional_review" in decisions:
        decision = "requires_approval"  # Additional review is a type of approval needed
    elif "additional_review_passed" in decisions and all(
        d not in decisions for d in ["blocks_friday_no_approval", "tests_failed", "no_code_review"]
    ):
        decision = "allow"
    elif not decisions:
        # Default when we have evidence but no specific rule matches
        decision = "warn"
    else:
        # Fallback: if any critical reason exists, block or require approval
        has_critical = any(r.severity == "critical" for r in reasons)
        has_warning = any(r.severity == "warning" for r in reasons)
        if has_critical:
            decision = "block" if "block" in decisions else "requires_approval"
        elif has_warning and decision != "requires_approval":
            decision = "warn"
        else:
            decision = "allow"

    return RuleEvaluation(decision=decision, reasons=reasons)