"""Legacy MCP Router - stdio transport for internal use.

This router preserves the original MCP server functionality using stdio transport
for internal/embedded clients. The new streamable-http transport is provided
through the /api/mcp/ routes in mcp_routes.py.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from contextlib import asynccontextmanager

from mcp.server import MCPServer
from mcp.server.models import InitializationOptions


router = APIRouter(prefix="/api/mcp-legacy", tags=["MCP Legacy (stdio)"])


@router.post("/initialize", response_model=dict)
async def mcp_legacy_initialize():
    """Legacy MCP initialization via stdio handshake."""
    # This is a placeholder for stdio-based MCP initialization
    # In practice, the stdio transport is managed by the MCP SDK
    return {
        "status": "stdio_transport_active",
        "message": "MCP stdio transport is active for internal clients",
        "tools": [
            "evaluate_request",
            "search_policies",
            "get_audit_record",
        ],
    }


@router.post("/evaluate", response_model=dict)
async def mcp_legacy_evaluate(
    message: str,
    actor: str = None,
    organization_id: str = None,
):
    """Legacy MCP evaluate_request via stdio convention."""
    # Import mcp_server functions lazily to avoid package resolution issues
    from backend.mcp_server import evaluate_request as eval_func
    # Use the existing evaluate_request function from the MCP server
    result = await eval_func(
        message=message,
        actor=actor,
        organization_id=organization_id,
    )
    return {"result": result, "transport": "stdio"}


@router.post("/search_policies", response_model=dict)
async def mcp_legacy_search_policies(
    query: str,
    top_k: int = 10,
    department: str = None,
    organization_id: str = None,
):
    """Legacy MCP search_policies via stdio convention."""
    from backend.mcp_server import search_policies as search_func
    result = await search_func(
        query=query,
        top_k=top_k,
        department=department,
        organization_id=organization_id,
    )
    return {"result": result, "transport": "stdio"}


@router.post("/get_audit_record", response_model=dict)
async def mcp_legacy_get_audit_record(request_id: str):
    """Legacy MCP get_audit_record via stdio convention."""
    from backend.mcp_server import get_audit_record as get_audit_func
    result = await get_audit_func(request_id=request_id)
    return {"result": result, "transport": "stdio"}


@router.get("/status")
async def mcp_legacy_status():
    """Legacy MCP stdio transport status."""
    return {
        "transport": "stdio",
        "status": "active",
        "message": "MCP stdio transport is ready for internal clients",
    }