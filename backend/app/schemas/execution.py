#!/usr/bin/env python
"""Phase 9: Execution Authorization Schemas.

Pydantic schemas for execution governance:
- ExecutionRequest: Request a governed action
- AuthorizationConsume: Consume authorization before execution
- ExecutionExecute: Execute authorized action
- ExecutionApprove: Human approve execution
- ExecutionReject: Reject execution
- AuthorizationResponse: Authorization grant/reponse
- ExecutionResult: Execution result response
"""

from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, validator
import uuid


# ============================================================
# 9.1 Execution Request Schema
# ============================================================

class ExecutionRequest(BaseModel):
    """Request a governed action through Recon."""
    
    agent_id: uuid.UUID = Field(
        ..., description="Authenticated agent UUID"
    )
    operation: str = Field(
        ..., min_length=1, max_length=100,
        description="Operation type: file.read, file.write, command.execute, etc."
    )
    resource_identifier: str = Field(
        ..., min_length=1, max_length=255,
        description="Target resource path or identifier"
    )
    action_fingerprint: str = Field(
        ..., description="SHA256 hash of the proposed action payload"
    )
    organisation_id: uuid.UUID = Field(
        ..., description="Organisation ID"
    )
    workspace_id: Optional[uuid.UUID] = Field(
        None, description="Workspace ID where applicable"
    )
    repository_id: Optional[uuid.UUID] = Field(
        None, description="Repository ID where applicable"
    )
    payload_hash: Optional[str] = Field(
        None, length=64, description="SHA256 hash of payload (optional)"
    )
    repository_commit: Optional[str] = Field(
        None, length=40, description="Git commit SHA (optional)"
    )
    policy_version_ids: Optional[List[uuid.UUID]] = Field(
        None, description="Applicable policy version IDs (optional)"
    )
    guardrails_decision_id: Optional[uuid.UUID] = Field(
        None, description="Guardrails decision ID (optional)"
    )
    details: Optional[Dict[str, Any]] = Field(
        default_factory=dict, description="Additional metadata (optional)"
    )
    
    @validator("operation")
    def validate_operation(cls, v):
        """Validate operation is one of the allowed types."""
        allowed = [
            "file.read", "file.write", "file.create", "file.delete",
            "command.execute", "dependency.install",
            "git.branch.create", "git.commit", "git.push",
            "repository.operation"
        ]
        if v not in allowed:
            raise ValueError(f"Operation must be one of: {allowed}")
        return v
    
    @validator("action_fingerprint")
    def validate_fingerprint(cls, v):
        """Validate fingerprint is a valid SHA256 hex string."""
        if len(v) != 64:
            raise ValueError("Action fingerprint must be 64-char SHA256 hex string")
        return v


# ============================================================
# 9.2 Authorization Consume Schema
# ============================================================

class AuthorizationConsume(BaseModel):
    """Consume authorization before execution."""
    
    authorization_id: uuid.UUID = Field(
        ..., description="Authorization ID to consume"
    )
    action_fingerprint: str = Field(
        ..., description="Must match the approved action fingerprint"
    )
    
    @validator("action_fingerprint")
    def validate_fingerprint(cls, v):
        if len(v) != 64:
            raise ValueError("Action fingerprint must be 64-char SHA256 hex string")
        return v


# ============================================================
# 9.3 Execution Execution Schema
# ============================================================

class ExecutionExecute(BaseModel):
    """Execute an authorized action."""
    
    authorization_id: uuid.UUID = Field(
        ..., description="Consumed authorization ID"
    )
    execution_context: Dict[str, Any] = Field(
        ..., description="Sandbox/context configuration"
    )
    
    @validator("execution_context")
    def validate_context(cls, v):
        """Validate execution context has required fields."""
        required = ["sandbox_id", "working_directory"]
        for r in required:
            if r not in v:
                raise ValueError(f"Missing required context field: {r}")
        return v


# ============================================================
# 9.4 Approval Schemas
# ============================================================

class ExecutionApprove(BaseModel):
    """Human approve a pending execution."""
    
    approver_id: uuid.UUID = Field(
        ..., description="Human owner or admin approver UUID"
    )
    comment: Optional[str] = Field(
        None, description="Optional approval reason"
    )


class ExecutionReject(BaseModel):
    """Reject a pending execution."""
    
    execution_id: uuid.UUID = Field(..., description="Execution ID to reject")
    reason: str = Field(..., description="Rejection reason")


# ============================================================
# 9.5 Authorization Response Schemas
# ============================================================

class AuthorizationGrant(BaseModel):
    """Authorization grant response."""
    
    authorization_id: str = Field(..., description="Authorization UUID as string")
    authorization_token: str = Field(..., description="Token for execution gateway")
    expires_at: datetime = Field(..., description="Expiration timestamp")
    status: str = Field(..., description="Authorization status")
    requires_approval: bool = Field(..., description="Whether approval is needed")
    guardrails_decision: str = Field(..., description="Guardrails decision")
    
    model_config = {
        "from_attributes": True
    }


class AuthorizationConsumeResponse(BaseModel):
    """Authorization consumption response."""
    
    authorization_id: str = Field(..., description="Authorization UUID")
    agent_id: str = Field(..., description="Agent UUID")
    organisation_id: str = Field(..., description="Organisation UUID")
    operation: str = Field(..., description="Authorized operation")
    resource: str = Field(..., description="Authorized resource")
    expires_at: datetime = Field(..., description="Expiration")
    consumed: bool = Field(..., description="Whether consumed")
    remaining_usages: int = Field(..., description="Remaining usages")


# ============================================================
# 9.5 Execution Result Schemas
# ============================================================

class ExecutionResult(BaseModel):
    """Execution result response."""
    
    execution_id: str = Field(..., description="Execution UUID")
    status: str = Field(..., description="Result status: succeeded, failed, timeout, blocked")
    output: Optional[str] = Field(None, description="Execution output")
    execution_time_ms: Optional[int] = Field(None, description="Execution time in ms")
    sandbox_id: str = Field(..., description="Sandbox ID")
    completed_at: datetime = Field(..., description="Completion timestamp")
    audit_snapshot: Dict[str, Any] = Field(
        ..., description="Audit snapshot for immutability"
    )


# ============================================================
# 9.5 Approval Schemas
# ============================================================

class ApprovalResponse(BaseModel):
    """Approval response."""
    
    execution_id: str = Field(..., description="Execution UUID")
    status: str = Field(..., description="Approved/rejected")
    authorized_at: Optional[datetime] = Field(None, description="Authorization timestamp")
    authorization_id: Optional[str] = Field(None, description="Generated authorization ID")


# ============================================================
# 9.6 MCP Integration Schemas
# ============================================================

class MCPExecutionRequest(BaseModel):
    """MCP-compatible execution authorization request."""
    
    agent_id: str = Field(..., description="Agent identifier")
    operation: str = Field(..., description="Governed operation")
    resource_identifier: str = Field(..., description="Target resource")
    action_fingerprint: str = Field(..., description="Action fingerprint")
    organisation_id: str = Field(..., description="Organisation ID")
    workspace_id: Optional[str] = Field(None, description="Workspace ID")
    repository_id: Optional[str] = Field(None, description="Repository ID")


class MCPExecutionResponse(BaseModel):
    """MCP-compatible execution authorization response."""
    
    authorization_id: str = Field(..., description="Authorization ID")
    authorization_token: str = Field(..., description="Auth token")
    expires_at: datetime = Field(..., description="Expiration")
    requires_approval: bool = Field(..., description="Whether approval needed")
    guardrails_decision: str = Field(..., description="Guardrails decision")


class MCPExecutionExecute(BaseModel):
    """MCP-compatible execute authorized action."""
    
    authorization_id: str = Field(..., description="Auth ID")
    execution_context: Dict[str, Any] = Field(..., description="Sandbox config")


class MCPExecutionStatus(BaseModel):
    """MCP-compatible execution status."""
    
    execution_id: str = Field(..., description="Execution ID")
    status: str = Field(..., description="Status: pending, authorized, executing, succeeded, failed")
    output: Optional[str] = Field(None, description="Execution output")
    completed_at: Optional[datetime] = Field(None, description="Completion time")


# ============================================================
# 9.7 Sandbox Configuration Schema
# ============================================================

class SandboxConfig(BaseModel):
    """Sandbox configuration for execution gateway."""
    
    sandbox_id: str = Field(..., description="Sandbox identifier")
    mount_path: str = Field(..., description="Filesystem mount path")
    max_execution_time_ms: int = Field(
        30000, description="Maximum execution time in milliseconds"
    )
    max_output_bytes: int = Field(
        1048576, description="Maximum output bytes"
    )
    restricted_paths: List[str] = Field(
        default_factory=lambda: [
            "/etc", "/proc", "/sys", "/admin", "/secrets"
        ],
        description="Restricted filesystem paths"
    )
    allowed_commands: List[str] = Field(
        default_factory=lambda: ["ls", "cat", "head", "tail", "wc"],
        description="Allowed command whitelist"
    )
    network_restricted: bool = Field(
        True, description="Whether network access is restricted"
    )