# Phase 9: Governed Agent Execution — API Endpoints

## **Authorization Endpoints**

### POST /api/executions/authorize
**Description:** Request execution authorization for a governed action.

**Request Body:**
```json
{
  "agent_id": "uuid-string",
  "operation": "file.write",  // file.read, file.write, command.execute, etc.
  "resource_identifier": "src/auth.py",
  "action_fingerprint": "sha256-hash-of-proposed-content",
  "organisation_id": "uuid-string",
  "workspace_id": "uuid-string",  // optional
  "repository_id": "uuid-string",  // optional
  "payload_hash": "sha256",  // optional
  "repository_commit": "abc123",  // optional
  "policy_version_ids": ["uuid-string"],  // optional
  "guardrails_decision_id": "uuid-string"  // optional
}
```

**Response (200):**
```json
{
  "authorization_id": "uuid-string",
  "authorization_token": "jwt-or-random-token",
  "expires_at": "2026-12-11T22:00:00Z",
  "status": "authorized",
  "requires_approval": false,
  "guardrails_decision": "allow",
  "message": "Authorization granted"
}
```

**Response (403):**
- Agent not authenticated or invalid
- Organisation mismatch
- Operation not permitted
- Guardrails returns BLOCK

**Response (400):**
- Invalid fingerprint (payload changed after approval)
- Missing required fields
- Expired request

### GET /api/executions/authorizations/{authorization_id}
**Description:** Check authorization state.

**Response (200):**
```json
{
  "id": "uuid-string",
  "agent_id": "uuid-string",
  "organisation_id": "uuid-string",
  "operation": "file.write",
  "resource_identifier": "src/auth.py",
  "action_fingerprint": "abc123",
  "issued_at": "2026-12-11T21:00:00Z",
  "expires_at": "2026-12-11T22:00:00Z",
  "consumed_at": null,
  "revoked_at": null,
  "usage_count": 0,
  "max_usages": 1,
  "status": "active"
}
```

### POST /api/executions/authorizations/{authorization_id}/revoke
**Description:** Revoke an authorization.

**Response (200):** `{"detail": "Authorization revoked"}`

---

## **Approval Endpoints**

### POST /api/executions/{execution_id}/approve
**Description:** Approve a pending execution.

**Request Body:**
```json
{
  "approver_id": "uuid-string",  // human owner or platform admin
  "comment": "Optional approval reason"
}
```

**Response (200):**
```json
{
  "execution_id": "uuid-string",
  "status": "authorized",
  "authorized_at": "2026-12-11T21:30:00Z",
  "authorization_id": "uuid-string"
}
```

### POST /api/executions/{execution_id}/reject
**Description:** Reject a pending execution.

**Response (200):** `{"detail": "Execution rejected"}`

### GET /api/executions/pending-approvals
**Description:** List pending approvals for the authenticated user.

**Response (200):** List of execution objects needing approval.

---

## **Execution Endpoints**

### POST /api/executions/execute
**Description:** Execute an authorized action.

**Request Body:**
```json
{
  "authorization_id": "uuid-string",
  "execution_context": {
    "sandbox_id": "sandbox-001",
    "working_directory": "/workspace/repo",
    "timeout_ms": 30000
  }
}
```

**Response (200):** Execution result
```json
{
  "execution_id": "uuid-string",
  "status": "succeeded",
  "output": "File created successfully",
  "execution_time_ms": 150,
  "sandbox_id": "sandbox-001",
  "completed_at": "2026-12-11T21:45:00Z",
  "audit_snapshot": {
    "request_id": "uuid-string",
    "agent_id": "uuid-string",
    "operation": "file.write",
    "resource_identifier": "src/auth.py",
    "fingerprint": "abc123",
    "decision": "allow",
    "authorization_id": "uuid-string"
  }
}
```

**Response (400):** Authorization expired, consumed, or invalid.

**Response (403):** Authorization doesn't match action, resource, or agent.

### GET /api/executions/{execution_id}
**Description:** Get execution status and result.

### POST /api/executions/{execution_id}/cancel
**Description:** Cancel an in-progress execution.

---

## **Monitoring Endpoints**

### GET /api/executions/{execution_id}/audit
**Description:** Get audit history for an execution.

### GET /api/executions/metrics
**Description:** Execution metrics by status, operation, organisation.

---

## **Agent & MCP Integration Endpoints**

### POST /api/executions/request-authorization
**Description:** MCP-compatible authorization request.

### POST /api/executions/request-approval
**Description:** MCP-compatible approval request.

### POST /api/executions/execute-authorized
**Description:** MCP-compatible execute authorized action.

### GET /api/executions/get-status
**Description:** MCP-compatible get execution status.

### GET /api/executions/get-result
**Description:** MCP-compatible get execution result.

---

## **Security Headers (All Endpoints)**

- `X-Execution-Id`: Request ID
- `X-Authorization-Status`: authorized|blocked|expired|revoked
- `X- Guardrails-Decision`: allow|warn|requires_approval|block
- `X-Authorization-Expires`: ISO timestamp
- `X-Usage-Count`: current/max usages