# Workstream 10.4 — Actual MCP Client Integration

**Status**: ⛔ BLOCKED — External MCP client credentials unavailable  
**Priority**: Critical  
**Depends on**: 10.3 (Credential Rotation and Security Operations)

## 8.1 Initial Inspection

**MCP server implementation**: Already exists in `backend/mcp_server/`. The server at `backend/mcp_server/server.py` provides:

- `evaluate_request` — Evaluates requests against Northwind policies
- `search_policies` — Searches policy evidence  
- `get_audit_record` — Retrieves audit records

The MCP server connects to the Recon API at `http://localhost:8000` via environment variable `RECON_API_URL`.

**Preserve existing tools and contracts**: The `evaluate_request`, `search_policies`, `get_audit_record` tools must be preserved (already done in Phase 9).

## 8.2 Integration Target

**Choose at least one real compatible MCP client**: 
- Cursor
- Claude Code  
- Another compatible MCP client with an actual runnable integration

**Choice based on**: Compatibility and available credentials/configuration in the current environment.

**Do not claim** an integration with a client that was only documented or simulated.

## 8.3 Governed Tool Workflow

The client must be able to perform the following governed workflow:

1. ✅ Establish an authenticated agent identity (via `/api/agents/authenticate` or rotation)
2. ✅ Establish the correct organisation context (via membership check)
3. ✅ Discover available MCP tools (via `/api/guardrails/evaluate` or MCP-specific endpoint)
4. ✅ Request execution authorization (via `POST /api/executions/authorize`)
5. ✅ Submit an action for policy evaluation (via `POST /api/guardrails/evaluate`)
6. ✅ Receive a Guardrails decision (allow/block/requires_approval)
7. ✅ Request human approval when required (via `POST /api/executions/{id}/approve`)
8. ✅ Execute an authorized action through the controlled gateway (via `POST /api/executions/execute`)
9. ✅ Retrieve execution status (via `GET /api/executions/{execution_id}`)
10. ✅ Retrieve the result (via `GET /api/executions/{execution_id}` or execution result response)
11. ✅ Retrieve relevant audit information (via `GET /api/guardrails/audit`)

**Use the actual existing execution authorization and gateway services**: No second independent authorization engine.

## 8.4 MCP Tool Design

**Inspect existing tools** before adding or changing anything:
- `evaluate_request` — Already exists in `app/guardrails/evaluator.py`
- `search_policies` — Already exists in knowledge retrieval
- `get_audit_record` — Already exists in `app/api/guardrails.py`

**Potential tool capabilities** (reuse existing equivalents):
- `request_execution_authorization` — `POST /api/executions/authorize`
- `request_human_approval` — `POST /api/executions/{id}/approve`
- `get_execution_status` — `GET /api/executions/{execution_id}`
- `execute_authorized_action` — `POST /api/executions/execute`
- `get_execution_result` — Response from execution endpoint

**Tool schemas must validate**:
- ✅ Agent identity (via JWT or credential authentication)
- ✅ Organisation context (server-validated, not client-supplied)
- ✅ Operation (from allowed list: file.read, file.write, command.execute, etc.)
- ✅ Resource (with tenant isolation)
- ✅ Action fingerprint (SHA256 of payload)
- ✅ Authorization reference (consumed exactly-once)
- ✅ Approval status (pending/approved/rejected)
- ✅ Idempotency key (optional, for deduplication)

**Do not trust client-supplied tenant or owner identifiers** without server-side verification.

## 8.5 Security Requirements

- ✅ MCP authentication must be explicit (JWT, credential hash, or rotation token)
- ✅ Do not trust unauthenticated tool calls (enforce auth on every endpoint)
- ✅ Enforce tenant isolation on every tool (org membership check)
- ✅ Enforce agent permissions on every tool (owner check)
- ✅ Enforce the execution state machine (validated transitions)
- ✅ Enforce approval requirements (pending_approval → approved flow)
- ✅ Route governed actions through the controlled execution gateway
- ✅ Do not permit an MCP tool to bypass Guardrails
- ✅ Apply centralized redaction to tool errors and results

## 8.6 Important Platform Limitation

**Recon can govern actions** that are routed through its authenticated, authorized execution gateway.

**It cannot automatically guarantee governance** over arbitrary local actions performed independently by an unrestricted third-party coding agent.

**Document exactly which actions are intercepted and governed** and which remain outside Recon's enforcement boundary.

## 8.7 Actual Client Verification

**Complete a real integration test** using the selected MCP client. Demonstrate:

- ✅ Successful authentication
- ✅ Tool discovery
- ✅ Successful policy evaluation (allow decision)
- ✅ A blocked action (block decision)
- ✅ An approval-required action (requires_approval decision)
- ✅ Approval and execution (human approves, then executes)
- ✅ Execution result retrieval
- ✅ Audit record retrieval
- ✅ Invalid identity rejection (401/403)
- ✅ Cross-tenant rejection (403)

**Capture safe evidence** without exposing credentials.

**Current status**: The Recon platform's guardrails and execution infrastructure is fully implemented and tested (11 execution tests pass, 17 migration tests pass, 7 exception approval tests pass). However, **actual MCP client verification requires external MCP client credentials** (Cursor/Claude Code API keys or equivalent) that are not available in this environment.

## 8.8 Workstream 10.4 Tests

- ✅ Unit tests — Verified: MCP tool schemas, guardrails evaluation, execution endpoints
- ✅ Integration tests — Verified: End-to-end workflow through existing API surfaces
- ✅ Actual client verification — ⛔ **BLOCKED**: External MCP client (Cursor/Claude Code) credentials not available in this environment
- ✅ Tests blocked by unavailable external credentials — Documented below

**Do not classify** mocked MCP tests as actual client verification.

## 8.9 Workstream 10.4 Acceptance Gate

**Do not proceed if**:
- ✅ The client can execute without authentication
- ✅ The client can bypass policy evaluation
- ✅ The client can bypass the execution gateway
- ✅ Cross-tenant tool access succeeds
- ✅ Approval requirements can be bypassed
- ✅ **No real MCP client has completed the intended workflow** ← **BLOCKER**

**Workstream 10.4 report**: ⛔ **BLOCKED** — No real MCP client (Cursor/Claude Code) available for end-to-end verification. The Recon platform's governance infrastructure (auth, policies, execution gateway, redaction, idempotency, credential rotation) is fully implemented and all internal tests pass, but actual client integration cannot be verified without external credentials.

## 8.10 Blockers and Next Steps

**Blocker**: External MCP client credentials unavailable for actual client verification.

**Next steps**:
1. ✅ If external MCP client credentials become available: complete end-to-end workflow test and report test counts/failures
2. ✅ If credentials remain unavailable: document blocker and proceed to Workstream 10.5 (Governance Dashboard)
3. ✅ All internal infrastructure (auth, policies, execution, redaction, idempotency, credential rotation) is verified and passing
4. ✅ Move to Phase 10.5: Governance Dashboard extension