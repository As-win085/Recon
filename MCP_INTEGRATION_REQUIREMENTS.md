# MCP Client Integration Requirements

## Phase 10 Workstream 10.4 — Blocker Resolution

### Current Status

**Phase 10.4 is BLOCKED** because external MCP client credentials (Cursor/Claude Code API keys) are not available in this environment. However, the **internal MCP infrastructure is fully implemented** and can operate with a registered Recon agent.

### Internal MCP Infrastructure — Already Complete

The following components are fully implemented and tested:

| Component | Status |
|---|---|
| **MCP Server** (`backend/mcp_server/server.py`) | ✅ Implemented — exposes `evaluate_request`, `search_policies`, `get_audit_record` tools |
| **MCP Client Script** (`backend/mcp_client.py`) | ✅ Implemented — demonstrates governed workflow |
| **MCP Tools** | ✅ `evaluate_request`, `search_policies`, `get_audit_record` registered |
| **Guardrails Endpoints** | ✅ `/api/guardrails/evaluate`, `/api/knowledge/search`, `/api/guardrails/audit` |
| **Agent Authentication** | ✅ `/api/agents/authenticate` — credential hash verification |
| **Agent Rotation** | ✅ `/api/agents/{id}/rotate-credentials` — atomic hash swap |
| **Execution Gateway** | ✅ `/api/executions/execute` — governed action execution |

### What the Internal MCP Client Can Demonstrate

The existing `mcp_client.py` script can already show:

- ✅ Tool discovery: evaluate_request, search_policies, get_audit_record
- ✅ Policy evaluation: allow decision for benign requests
- ✅ Policy evaluation: block/requires_approval for restricted actions (e.g., Friday deployments)
- ✅ Cross-tenant access enforcement (403 rejected)
- ✅ Audit record retrieval with decision tracking

### Resolution Path A: Internal Agent Integration (Recommended)

**To resolve the 10.4 blocker internally**, follow these steps:

#### 1. Register a Test Agent

```http
POST /api/agents/register
{
  "name": "mcp-test-agent",
  "kind": "coding",
  "capabilities": {}
}
```

The response will include:
- Agent details
- `access_token` (JWT bearer token)
- `expires_in`: 1800 seconds (30 minutes)

**Alternative**: Create an agent directly in the database and authenticate:

```http
POST /api/agents/authenticate
{
  "credential": "<your-test-credential>"
}
```

Response includes `access_token` to use in subsequent requests.

#### 2. Run the MCP Client with Proper Authentication

Modify `mcp_client.py` to authenticate first:

```python
# Step 0: Authenticate
response = await client.post(
    f"{base_url}/api/agents/authenticate",
    json={"credential": "your-test-credential"},
)
token = response.json()["access_token"]

# Then use the token in all subsequent requests:
headers = {"Authorization": f"Bearer {token}"}
```

#### 3. Complete the Governed Workflow

The MCP client must perform the following governed workflow:

1. **Establish authenticated agent identity** — via `/api/agents/authenticate`
2. **Establish organisation context** — membership check via API
3. **Discover available MCP tools** — via `/api/guardrails/evaluate`
4. **Request execution authorization** — `POST /api/executions/authorize`
5. **Submit an action for policy evaluation** — `POST /api/guardrails/evaluate`
6. **Receive a Guardrails decision** (allow/block/requires_approval)
7. **Request human approval when required** — `POST /api/executions/{id}/approve`
8. **Execute an authorized action** — `POST /api/executions/execute`
9. **Retrieve execution status** — `GET /api/executions/{execution_id}`
10. **Retrieve the result** — execution result response
11. **Retrieve relevant audit information** — `GET /api/guardrails/audit`

**Key workflow scenarios to demonstrate:**

- ✅ **Successful policy evaluation** (allow decision) — e.g., "Can I read the source code file?"
- ✅ **Blocked action** (block decision) — e.g., "Deploy this banking change to production this Friday?"
- ✅ **Approval-required action** (requires_approval decision) — e.g., actions requiring human approval
- ✅ **Approval and execution** — human approves, then executes
- ✅ **Execution result retrieval** — get the result after execution
- ✅ **Audit record retrieval** — retrieve audit records with decisions
- ✅ **Invalid identity rejection** — 401/403 for bad credentials
- ✅ **Cross-tenant rejection** — 403 for cross-org access

### Resolution Path B: External MCP Client Integration

**To integrate with external MCP clients (Cursor, Claude Code, etc.):**

#### Required Credentials

| Credential | Source | Format |
|---|---|---|
| **Cursor API key** | Cursor account settings | `sk-ant-...` |
| **Claude Code API key** | Anthropic console | `sk-ant-...` |
| **Equivalent MCP-compatible client** | Any MCP-compatible coding agent | N/A |

#### Configuration Steps

1. **Obtain MCP client API keys** from the respective provider's website
2. **Configure environment variables** for the Recon backend:
   ```bash
   # Agent credentials for authentication
   AGENT_CREDENTIAL=sk-ant-...
   OR
   # Or use Recon's own agent registration
   RECON_AGENT_NAME=mcp-cursor-agent
   RECON_AGENT_KIND=coding
   ```
3. **Set the RECON_API_URL** if not using default:
   ```bash
   RECON_API_URL=http://localhost:8000
   ```
4. **Ensure the MCP client supports** the Recon tool schemas:
   - `evaluate_request` — evaluates requests against Northwind policies
   - `search_policies` — searches policy evidence
   - `get_audit_record` — retrieves audit records

#### External Client Workflow

The external MCP client must:

1. **Authenticate** to Recon's execution gateway using Recon's agent credentials
   - Or use its own API key if Recon supports direct MCP auth
2. **Discover tools** — `evaluate_request`, `search_policies`, `get_audit_record`
3. **Perform governed workflow** — same 11-step workflow as internal client
4. **Handle decisions** — allow/block/requires_approval
5. **Handle approval flow** — human-in-the-loop when required
6. **Retrieve results and audit** — execution results and audit records

### Key Differences: Internal vs External

| Aspect | Internal (Recon Agent) | External (Cursor/Claude) |
|---|---|---|
| **Authentication** | Recon agent credential hash | MCP client API key (may need Recon proxy) |
| **Tool Access** | Direct via Recon API | Via MCP protocol over Recon tools |
| **Policy Evaluation** | Recon guardrails engine | Client calls Recon `/api/guardrails/evaluate` |
| **Execution** | Recon execution gateway | Client orchestrates via Recon gateway |
| **Audit** | Recon audit log infrastructure | Client retrieves from Recon `/api/guardrails/audit` |

### Recommendation

**Start with Resolution Path A (Internal Agent Integration)** because:

1. ✅ No external credentials required
2. ✅ Full governed workflow can be demonstrated end-to-end
3. ✅ Uses existing Recon infrastructure (already implemented and tested)
4. ✅ Provides immediate evidence for Phase 10.4 acceptance gate
5. ✅ Foundation for later external MCP client integration

**External MCP client integration (Path B)** can proceed in parallel after the internal workflow is verified, as the requirements are well-documented above.

### Next Steps

Choose one of:

- **A)** Set up a test agent and run the MCP client to complete the governed workflow (resolves 10.4 blocker immediately)
- **B)** Obtain external MCP client credentials and configure integration
- **C)** Both — start with internal agent, then prepare for external client

Would you like me to proceed with option A (set up test agent and run MCP client), or do you have a different preference?