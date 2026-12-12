"""MCP Schemas for External Client Compatibility.

Defines the data structures for MCP protocol communication,
including authentication, tool discovery, invocation, and error handling.
"""

from datetime import datetime, timezone
from pydantic import BaseModel, Field, validator
from typing import Optional, Dict, Any, List
from uuid import UUID


# ─── Authentication Schemas ────────────────────────────────────────────────

class MCPAuthenticate(BaseModel):
    """Credential for MCP client authentication through Recon agent system."""
    credential: str = Field(
        ...,
        description="Agent credential (API key, refresh token, or agent-specific credential). "
                    "Will be verified against the agent's stored credential hash.",
    )
    
    @validator("credential")
    def credential_not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Credential must not be empty")
        return v


class MCPAuthenticationResponse(BaseModel):
    """Response from MCP client authentication."""
    agent: Any  # AgentRead model - the authenticated agent details
    access_token: str  # JWT bearer token for subsequent tool invocations
    token_type: str = "bearer"
    expires_in: int = Field(
        default=1800,
        description="Token expiry time in seconds (default: 1800 = 30 minutes).",
    )


# ─── Tool Discovery Schemas ───────────────────────────────────────────────

class MCPToolInputSchema(BaseModel):
    """JSON schema for a single MCP tool's input parameters."""
    type: str = "object"
    properties: Dict[str, Any] = Field(
        default={},
        description="JSON schema properties for tool inputs.",
    )
    required: List[str] = Field(
        default=[],
        description="List of required property names.",
    )


class MCPToolMetadata(BaseModel):
    """Metadata for a single MCP tool."""
    name: str = Field(..., description="Tool name identifier.")
    description: str = Field(..., description="Human-readable tool description.")
    inputSchema: MCPToolInputSchema = Field(
        ..., description="JSON schema describing tool inputs."
    )


class MCPToolDiscovery(BaseModel):
    """Response from MCP tool discovery endpoint."""
    tools: List[MCPToolMetadata] = Field(
        ..., description="List of available MCP tools with schemas.",
    )
    server_info: Dict[str, Any] = Field(
        default_factory=dict,
        description="Server identification and capability information.",
    )


# ─── Tool Invocation Schemas ─────────────────────────────────────────────

class MCPToolInvocation(BaseModel):
    """Request to invoke an MCP tool."""
    name: str = Field(..., description="Name of the MCP tool to invoke.")
    arguments: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Tool-specific input arguments conforming to the tool's schema.",
    )
    
    @validator("name")
    def tool_name_not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Tool name must not be empty")
        return v
    
    @validator("arguments")
    def arguments_must_be_dict(cls, v: Any) -> Any:
        if v is not None and not isinstance(v, dict):
            raise ValueError("Tool arguments must be a dictionary/object")
        return v


class MCPToolResult(BaseModel):
    """Result from an MCP tool invocation."""
    tool: str = Field(..., description="Name of the invoked MCP tool.")
    content: Dict[str, Any] = Field(
        ...,
        description="Tool output content - decision, evidence, metadata, etc.",
    )
    success: bool = Field(
        default=True,
        description="Whether the tool invocation succeeded.",
    )
    error: Optional[str] = Field(
        default=None,
        description="Error message if invocation failed (when success=False).",
    )
    timestamp: datetime = Field(
        default_factory=datetime.utcnow,
        description="ISO 8601 timestamp of the invocation.",
    )


class MCPErrorResponse(BaseModel):
    """Structured error response for MCP protocol errors."""
    error: str = Field(..., description="Error type/category identifier.")
    detail: str = Field(..., description="Human-readable error description.")
    timestamp: datetime = Field(
        default_factory=datetime.utcnow,
        description="ISO 8601 timestamp when the error occurred.",
    )


# ─── Authorization and Organizational Schemas ──────────────────────────────

class MCPOrgContext(BaseModel):
    """Organization context for MCP tool invocations."""
    organization_id: UUID = Field(
        ...,
        description="Organisation identifier for tenant isolation.",
    )
    organization_role: str = Field(
        default="member",
        description="Agent's role within the organisation (audit tracking).",
    )
    in_membership: bool = Field(
        default=False,
        description="Whether the agent is an active member of the organisation.",
    )


# ─── Rate Limiting Schemas ───────────────────────────────────────────────

class RateLimitInfo(BaseModel):
    """Rate limit information for MCP client."""
    limit: int = Field(
        default=100,
        description="Rate limit per organisation per minute.",
    )
    remaining: int = Field(
        default=100,
        description="Remaining requests in current window.",
    )
    reset: Optional[float] = Field(
        default=None,
        description="Unix timestamp when the rate limit resets.",
    )


# ─── Consent and Audit Schemas ───────────────────────────────────────────

class MCPConsent(BaseModel):
    """Consent record for MCP tool invocation audit logging."""
    actor: UUID = Field(..., description="Identity of the actor making the request.")
    organisation: UUID = Field(..., description="Organisation identifier.")
    action: str = Field(..., description="MCP tool action performed.")
    outcome: str = Field(..., description="Result of the action (allow/block/requires_approval).")
    timestamp: datetime = Field(
        default_factory=datetime.utcnow,
        description="ISO 8601 timestamp of the action.",
    )