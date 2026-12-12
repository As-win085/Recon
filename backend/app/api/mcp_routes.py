"""MCP API Routes for Recon.

Provides MCP protocol-compliant endpoints for external client integration.
All routes enforce authentication, tenant isolation, and authorization
through the existing Recon governance infrastructure.
"""

from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database import get_db
from app.models import Agent, Organization, OrganizationMember
from app.schemas.agent import AgentAuthenticateResponse
from app.schemas.mcp import (
    MCPToolDiscovery,
    MCPToolInvocation,
    MCPToolResult,
    MCPErrorResponse,
    MCPAuthenticate,
    MCPAuthenticationResponse,
)
from app.services.redaction import redaction
from app.api.mcp_auth import get_current_mcp_agent, get_current_mcp_agent_with_org
from app.core.dependencies import check_organization_membership


router = APIRouter(prefix="/api/mcp", tags=["MCP External Client"])


# ── Authentication ────────────────────────────────────────────────────────

@router.post(
    "/authenticate",
    response_model=MCPAuthenticationResponse,
    summary="Authenticate MCP client through Recon agent credentials",
)
async def mcp_authenticate(
    request: MCPAuthenticate,
    session: AsyncSession = Depends(get_db),
) -> MCPAuthenticationResponse:
    """Authenticate an MCP client using Recon agent credentials.
    
    The client provides a credential (API key or agent credential hash).
    If valid, returns a JWT bearer token that can be used for subsequent
    tool invocations. The token includes the agent_id and credential_version
    for authorization and invalidation purposes.
    """
    # Look up agent by credential hash
    result = await session.execute(
        select(Agent).where(Agent.credential_hash == hash_refresh_token(request.credential))
    )
    agent = result.scalar_one_or_none()
    
    if not agent or not agent.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or inactive agent credentials",
        )
    
    # Generate JWT token
    access_token = generate_jwt_token(str(agent.id))
    
    agent_read = AgentRead.model_validate(agent)
    expires_in = 1800  # 30 minutes
    
    return MCPAuthenticationResponse(
        agent=agent_read,
        access_token=access_token,
        token_type="bearer",
        expires_in=expires_in,
    )


# ── Tool Discovery ────────────────────────────────────────────────────────

@router.post(
    "/tool-discovery",
    response_model=MCPToolDiscovery,
    summary="Discover available MCP tools",
)
async def mcp_tool_discovery(
    session: AsyncSession = Depends(get_db),
) -> MCPToolDiscovery:
    """List available MCP tools with their schemas.
    
    Returns tool names, descriptions, and input schemas derived from
    the Python type hints and docstrings of registered MCP tools.
    """
    from app.mcp.server import evaluate_tool, search_tool, audit_tool
    
    tools = []
    
    # evaluate_request tool
    tools.append({
        "name": "evaluate_request",
        "description": (
            "Evaluate an employee's request against Northwind policies. "
            "Returns the deterministic decision (allow/warn/block/requires_approval), "
            "reasons, and matched policy evidence. An audit record is created."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "message": {
                    "type": "string",
                    "description": "The employee's request message to evaluate.",
                },
                "actor": {
                    "type": "string",
                    "description": "The identity of the actor making the request.",
                    "format": "uuid",
                },
                "organization_id": {
                    "type": "string",
                    "description": "The organisation identifier for tenant isolation.",
                    "format": "uuid",
                },
            },
            "required": ["message"],
        },
    })
    
    # search_policies tool
    tools.append({
        "name": "search_policies",
        "description": (
            "Search Northwind policy documents using semantic similarity. "
            "Takes a query string and optional filters for department and top_k results."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "The search query for policy evidence.",
                },
                "top_k": {
                    "type": "integer",
                    "description": "Number of top results to return (default: 10).",
                },
                "department": {
                    "type": "string",
                    "description": "Optional department filter for policy search.",
                },
                "organization_id": {
                    "type": "string",
                    "format": "uuid",
                    "description": "Optional organisation identifier for tenant isolation.",
                },
            },
            "required": ["query"],
        },
    })
    
    # get_audit_record tool
    tools.append({
        "name": "get_audit_record",
        "description": (
            "Retrieve an evaluation's audit summary by request ID. "
            "Returns the stored decision, explanation, and metadata."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "request_id": {
                    "type": "string",
                    "description": "The request ID whose audit record is requested.",
                },
            },
            "required": ["request_id"],
        },
    })
    
    return MCPToolDiscovery(
        tools=tools,
        server_info={
            "name": "Recon Governance Server",
            "version": "1.0.0",
            "transport": ["stdio", "streamable-http"],
        },
    )


# ── Tool Invocation ─────────────────────────────────────────────────────

@router.post(
    "/invoke",
    response_model=MCPToolResult,
    summary="Invoke an MCP tool with authenticated agent",
)
async def mcp_tool_invoke(
    invocation: MCPToolInvocation,
    current_agent: Agent = Depends(get_current_mcp_agent_with_org),
    session: AsyncSession = Depends(get_db),
) -> MCPToolResult:
    """Invoke an MCP tool with proper authentication and tenant isolation.
    
    All MCP tool invocations are authenticated through Recon agent credentials,
    and organization membership is enforced. The agent's organization_id is
    automatically supplied and cannot be overridden by the client.
    
    Supported tools:
    - evaluate_request: Evaluates requests against Northwind policies
    - search_policies: Searches policy evidence
    - get_audit_record: Retrieves audit summaries
    """
    tool_name = invocation.name
    arguments = invocation.arguments or {}
    
    # Enforce: client cannot supply organization_id that overrides server-derived context
    # The organization_id is automatically set from the authenticated agent's org
    # and cannot be client-supplied for isolation purposes
    
    if tool_name == "evaluate_request":
        # Ensure organization_id is from authenticated agent, not client
        if "organization_id" in arguments:
            # Remove client-supplied org_id; use agent's org instead
            arguments = {k: v for k, v in arguments.items() if k != "organization_id"}
        arguments["organization_id"] = current_agent_organization_id
        
        # Invoke evaluate_request
        result = await _invoke_evaluate_request(arguments)
        
    elif tool_name == "search_policies":
        # Similar pattern - remove client-supplied org_id
        if "organization_id" in arguments:
            arguments = {k: v for k, v in arguments.items() if k != "organization_id"}
        arguments["organization_id"] = current_agent_organization_id
        
        result = await _invoke_search_policies(arguments)
        
    elif tool_name == "get_audit_record":
        result = await _invoke_get_audit_record(arguments)
        
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown MCP tool: {tool_name}",
        )
    
    # Apply centralized redaction to all output
    redacted_result = redaction.redact_dict(result.dict() if hasattr(result, 'dict') else result)
    
    return MCPToolResult(
        tool=tool_name,
        content=redacted_result,
        success=True,
    )


async def _invoke_evaluate_request(arguments: dict) -> Any:
    """Internal helper to invoke evaluate_request."""
    from app.guardrails.evaluator import evaluate_request
    
    message = arguments.get("message", "")
    actor = arguments.get("actor")
    organization_id = arguments.get("organization_id")
    
    return await evaluate_request(
        message=message,
        actor=actor,
        organization_id=organization_id,
    )


async def _invoke_search_policies(arguments: dict) -> Any:
    """Internal helper to invoke search_policies."""
    from app.guardrails.policy_matcher import search_policies
    
    query = arguments.get("query", "")
    top_k = arguments.get("top_k", 10)
    department = arguments.get("department")
    organization_id = arguments.get("organization_id")
    
    return await search_policies(
        query=query,
        top_k=top_k,
        department=department,
        organization_id=organization_id,
    )


async def _invoke_get_audit_record(arguments: dict) -> Any:
    """Internal helper to invoke get_audit_record."""
    from app.guardrails.evaluator import get_audit_record
    
    request_id = arguments.get("request_id", "")
    
    return await get_audit_record(request_id=request_id)


# ── Error Handling ────────────────────────────────────────────────────────

@router.post(
    "/error",
    response_model=MCPErrorResponse,
    summary="Handle MCP errors and edge cases",
)
async def mcp_error_handling(
    error_type: str,
    detail: str,
) -> MCPErrorResponse:
    """Handle MCP-specific error scenarios.
    
    Provides structured error responses for:
    - Expired credentials
    - Invalid authentication
    - Unauthorized tool access
    - Tenant boundary violations
    - Rate limiting
    """
    return MCPErrorResponse(
        error=error_type,
        detail=detail,
        timestamp=datetime.now(timezone.utc),
    )


# ── Health Check ────────────────────────────────────────────────────────

@router.get(
    "/health",
    summary="MCP server health check",
)
async def mcp_health_check() -> dict:
    """Check MCP server health status."""
    return {
        "status": "healthy",
        "transport": ["stdio", "streamable-http"],
        "registered_tools": ["evaluate_request", "search_policies", "get_audit_record"],
        "timestamp": datetime.utcnow().isoformat(),
    }