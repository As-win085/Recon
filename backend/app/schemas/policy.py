from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


# ── Policy schemas ──────────────────────────────────────────────────────────

class PolicyCreate(BaseModel):
    """Request body for creating a policy."""
    name: str = Field(..., min_length=1, max_length=200, description="Policy name")
    description: Optional[str] = Field(None, max_length=500, description="Policy description")
    policy_key: str = Field(..., min_length=1, max_length=100, description="Unique policy key")
    scope: str = Field(..., description="Policy scope: platform, organisation, workspace, repository")
    organization_id: Optional[str] = Field(None, description="Organisation ID (for org scope)")
    workspace_id: Optional[str] = Field(None, description="Workspace ID (for workspace scope)")
    repository_id: Optional[str] = Field(None, description="Repository ID (for repo scope)")


class PolicyUpdate(BaseModel):
    """Request body for editing a policy.

    If ``content`` is supplied and the policy already has a published version,
    the edit creates a new **draft** version. The published version remains
    immutable and continues to govern decisions until the draft is published.
    """
    name: Optional[str] = Field(None, min_length=1, max_length=200, description="Policy name")
    description: Optional[str] = Field(None, max_length=500, description="Policy description")
    status: Optional[str] = Field(None, description="Policy status: draft, published, superseded, archived")
    content: Optional[str] = Field(None, description="New policy content; creates a new draft version")
    structured_rules: Optional[dict] = Field(None, description="Structured rules for the new draft")
    severity: Optional[str] = Field(None, description="Severity for the new draft")
    enforcement_mode: Optional[str] = Field(None, description="Enforcement mode for the new draft")


class PolicyPublishRequest(BaseModel):
    """Request body for publishing a policy version."""
    version_number: int = Field(..., ge=1, description="Version number to publish")


class PolicyRead(BaseModel):
    """Read model for policy information."""
    id: str = Field(..., description="Policy UUID as string")
    name: str = Field(..., description="Policy name")
    description: Optional[str] = Field(None, description="Policy description")
    policy_key: str = Field(..., description="Unique policy key")
    scope: str = Field(..., description="Policy scope: platform, organisation, workspace, repository")
    organization_id: Optional[str] = Field(None, description="Organisation ID")
    workspace_id: Optional[str] = Field(None, description="Workspace ID")
    repository_id: Optional[str] = Field(None, description="Repository ID")
    status: str = Field(..., description="Policy status")
    created_at: Optional[datetime] = Field(None, description="Creation timestamp")
    updated_at: Optional[datetime] = Field(None, description="Last update timestamp")

    model_config = {
        "from_attributes": True,
    }


# ── Policy Version schemas ──────────────────────────────────────────────────

class PolicyVersionCreate(BaseModel):
    """Request body for creating a policy version."""
    version_number: int = Field(..., ge=1, description="Version number")
    content: str = Field(..., description="Policy content")
    structured_rules: Optional[dict] = Field(None, description="Structured rules")
    severity: Optional[str] = Field(None, description="Severity level")
    enforcement_mode: Optional[str] = Field(None, description="Enforcement mode")


class PolicyVersionRead(BaseModel):
    """Read model for policy version."""
    id: str = Field(..., description="Version UUID as string")
    policy_id: str = Field(..., description="Policy UUID as string")
    version_number: int = Field(..., description="Version number")
    content: str = Field(..., description="Policy content")
    structured_rules: dict = Field(..., description="Structured rules")
    severity: Optional[str] = Field(None, description="Severity level")
    enforcement_mode: Optional[str] = Field(None, description="Enforcement mode")
    checksum: Optional[str] = Field(None, description="Content checksum")
    status: str = Field(..., description="Version status: draft, published, superseded, archived")
    published_by: Optional[str] = Field(None, description="User who published")
    published_at: Optional[datetime] = Field(None, description="Publication timestamp")
    created_at: Optional[datetime] = Field(None, description="Creation timestamp")

    model_config = {
        "from_attributes": True,
    }


# ── Policy Assignment schemas ───────────────────────────────────────────────

class PolicyAssignmentCreate(BaseModel):
    """Request body for assigning a policy."""
    scope: str = Field(..., description="Assignment scope: platform, organisation, workspace, repository")
    organization_id: Optional[str] = Field(None, description="Organisation ID")
    workspace_id: Optional[str] = Field(None, description="Workspace ID")
    repository_id: Optional[str] = Field(None, description="Repository ID")
    is_active: bool = Field(True, description="Whether assignment is active")


class PolicyAssignmentRead(BaseModel):
    """Read model for policy assignment."""
    id: str = Field(..., description="Assignment UUID as string")
    policy_id: str = Field(..., description="Policy UUID as string")
    organization_id: Optional[str] = Field(None, description="Organisation ID")
    workspace_id: Optional[str] = Field(None, description="Workspace ID")
    repository_id: Optional[str] = Field(None, description="Repository ID")
    is_active: bool = Field(..., description="Whether assignment is active")
    assigned_by: Optional[str] = Field(None, description="User who assigned")
    created_at: Optional[datetime] = Field(None, description="Assignment timestamp")

    model_config = {
        "from_attributes": True,
    }


# ── Policy Exception schemas ────────────────────────────────────────────────

class PolicyExceptionCreate(BaseModel):
    """Request body for creating a policy exception."""
    policy_version_id: Optional[str] = Field(None, description="Policy version ID")
    organization_id: Optional[str] = Field(None, description="Organisation ID")
    workspace_id: Optional[str] = Field(None, description="Workspace ID")
    repository_id: Optional[str] = Field(None, description="Repository ID")
    reason: str = Field(..., description="Exception reason")
    expires_at: datetime = Field(..., description="Expiry date/time")


class PolicyExceptionRead(BaseModel):
    """Read model for policy exception."""
    id: str = Field(..., description="Exception UUID as string")
    policy_id: str = Field(..., description="Policy UUID as string")
    policy_version_id: Optional[str] = Field(None, description="Policy version UUID")
    organization_id: Optional[str] = Field(None, description="Organisation ID")
    workspace_id: Optional[str] = Field(None, description="Workspace ID")
    repository_id: Optional[str] = Field(None, description="Repository ID")
    reason: str = Field(..., description="Exception reason")
    requested_by: Optional[str] = Field(None, description="User who requested")
    approved_by: Optional[str] = Field(None, description="User who approved")
    status: str = Field(..., description="Exception status: pending, approved, revoked")
    starts_at: Optional[datetime] = Field(None, description="Start date/time")
    expires_at: Optional[datetime] = Field(None, description="Expiry date/time")
    created_at: Optional[datetime] = Field(None, description="Creation timestamp")

    model_config = {
        "from_attributes": True,
    }


class PolicyExceptionApprove(BaseModel):
    """Request body for approving a policy exception."""
    pass


class PolicyExceptionReject(BaseModel):
    """Request body for rejecting a policy exception."""
    pass