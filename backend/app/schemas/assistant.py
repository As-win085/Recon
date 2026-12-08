from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, Field
from app.schemas.guardrails import (
    DecisionType,
    GuardrailIntent,
    GuardrailReason,
    PolicyEvidence,
)


class AssistantChatRequest(BaseModel):
    """Request to send a message to the Recon assistant."""
    message: str = Field(min_length=3, max_length=10000)
    actor: str | None = Field(default=None, max_length=255)


class AssistantChatResponse(BaseModel):
    """Response from the Recon assistant chat."""
    request_id: UUID
    decision: DecisionType
    answer: str
    intent: GuardrailIntent
    reasons: list[GuardrailReason]
    matched_policies: list[PolicyEvidence]
    evaluated_at: datetime
    llm_used: bool