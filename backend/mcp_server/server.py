"""Recon MCP Server - exposes Guardrails Engine as MCP tools."""

import os
from typing import Any

import httpx
from mcp.server import MCPServer
from mcp.server.models import InitializationOptions
from mcp.server.streamablehttp import StreamableHTTPServer transport  # type: ignore

RECON_API_URL = os.getenv(
    "RECON_API_URL",
    "http://localhost:8000",
).rstrip("/")

HTTP_TIMEOUT = float(
    os.getenv("RECON_MCP_TIMEOUT_SECONDS", "45"),
)

mcp = MCPServer(
    "Recon Governance Server",
    instructions=(
        "You are connected to Recon, Northwind's policy governance "
        "service. Use evaluate_request to evaluate employee requests "
        "against Northwind policies. Use search_policies to retrieve "
        "policy evidence. Never claim that a request is approved merely "
        "because it was evaluated. Respect the decision returned by Recon. "
        "All requests respect tenant isolation - users can only access "
        "policies and knowledge from their own organisation."
    ),
    version="1.0.0",
)


async def _api_request(
    method: str,
    path: str,
    *,
    json_body: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Make a request to the Recon FastAPI backend."""
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as client:
        url = f"{RECON_API_URL}{path}"
        response = await client.request(method, url, json=json_body)
        if response.status_code != 200:
            return {"error": response.status_code, "detail": response.text}
        return response.json()


async def evaluate_request(
    message: str,
    actor: str | None = None,
    organization_id: str | None = None,
) -> dict[str, Any]:
    """Evaluate a request against Northwind policies.

    Returns the deterministic decision, reasons, and policy evidence.
    This tool writes an audit record.
    Tenant isolation: only policies from the specified organisation are evaluated.
    """
    json_body: dict[str, Any] = {"message": message, "actor": actor, "organization_id": organization_id}
    return await _api_request("POST", "/api/guardrails/evaluate", json_body=json_body)


async def search_policies(
    query: str,
    top_k: int = 10,
    department: str | None = None,
    organization_id: str | None = None,
) -> dict[str, Any]:
    """Search Northwind policy documents using semantic similarity.

    Returns matching policy evidence with similarity scores.
    Tenant isolation: only returns policy evidence from the specified organisation.
    """
    json_body: dict[str, Any] = {
        "query": query,
        "top_k": top_k,
        "department": department,
        "organization_id": organization_id,
    }
    return await _api_request("POST", "/api/knowledge/search", json_body=json_body)


async def get_audit_record(request_id: str) -> dict[str, Any]:
    """Retrieve an evaluation's audit summary.

    Returns the stored decision, explanation, and metadata for a
    given request ID.
    """
    json_body: dict[str, Any] = {"request_id": request_id}
    return await _api_request("GET", "/api/guardrails/audit/{request_id}", json_body={"request_id": request_id})


# ---------------------------------------------------------------------------
# MCP tool registration
# ---------------------------------------------------------------------------

# The SDK derives each tool's input schema from Python type hints and docstrings.
# We register the tools with the MCP server instance.

evaluate_tool = mcp.tool(
    name="evaluate_request",
    description=(
        "Evaluate an employee's request against Northwind policies. "
        "Returns the deterministic decision (allow/warn/block/requires_approval), "
        "reasons, and matched policy evidence. An audit record is created."
    ),
)(evaluate_request)

search_tool = mcp.tool(
    name="search_policies",
    description=(
        "Search Northwind policy documents using semantic similarity. "
        "Takes a query string and optional filters for department and top_k results."
    ),
)(search_policies)

audit_tool = mcp.tool(
    name="get_audit_record",
    description=(
        "Retrieve an evaluation's audit summary by request ID. "
        "Returns the stored decision, explanation, and metadata."
    ),
)(get_audit_record)


# ---------------------------------------------------------------------------
# Server entry points
# ---------------------------------------------------------------------------

def main_stdio() -> None:
    """Run the MCP server with stdio transport (for local/embedded clients)."""
    mcp.run(transport="stdio")


def main_streamablehttp(
    host: str = "0.0.0.0",
    port: int = 8000,
) -> None:
    """Run the MCP server with streamable HTTP transport (for external clients).

    Args:
        host: Host address to bind.
        port: Port number to listen on.
    """
    mcp.run(transport="streamable-http", host=host, port=port)


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "--http":
        main_streamablehttp()
    else:
        main_stdio()