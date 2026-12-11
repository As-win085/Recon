from typing import Literal
from uuid import UUID
from pydantic import BaseModel, Field
from datetime import datetime


# The four deterministic decisions, in precedence order:
# block > requires_approval > warn > allow
DecisionType = Literal["allow", "warn", "block", "requires_approval"]


class PolicyEvidence(BaseModel):
    """Evidence from a matched Northwind policy document."""
    policy_id: str
    title: str
    department: str
    priority: str
    source_path: str
    chunk_id: str
    chunk_index: int
    content: str
    similarity: float = Field(default=0.0, ge=0.0, le=1.0)


class GuardrailReason(BaseModel):
    """A single rule reason with code, message and severity."""
    code: str
    message: str
    severity: Literal["info", "warning", "critical"]
    policy_id: str | None = None


class GuardrailIntent(BaseModel):
    """Structured intent extracted from a natural-language request."""
    action: str = "unknown"
    environment: str = "unknown"
    deployment_day: str | None = None
    service: str | None = None
    on_call_approval: str = "unknown"
    additional_review_status: str = "unknown"


class GuardrailEvaluationRequest(BaseModel):
    """Request to evaluate a guardrail decision."""
    message: str = Field(min_length=3, max_length=10000)
    actor: str | None = Field(default=None, max_length=255)
    organization_id: str | None = Field(
        default=None, max_length=36,
        description="Organisation UUID for tenant isolation (optional)"
    )


class GuardrailEvaluationResponse(BaseModel):
    """Full evaluation response with decision and explanation."""
    request_id: UUID
    decision: str
    intent: GuardrailIntent
    explanation: str
    reasons: list[GuardrailReason]
    matched_policies: list[PolicyEvidence]
    evaluated_at: datetime


class AuditLogResponse(BaseModel):
    """Audit log record response."""
    id: UUID
    request_id: UUID
    actor: str | None
    decision: str
    explanation: str
    created_at: datetime
    organization_id: UUID | None = None
    policy_version_snapshot: list[dict] | None = None