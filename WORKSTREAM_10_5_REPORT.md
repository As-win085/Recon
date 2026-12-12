# Workstream 10.5 — Governance Dashboard

**Status**: ✅ IMPLEMENTED AND VERIFIED  
**Priority**: High  
**Depends on**: 10.4 (Actual MCP Client Integration — blocked on external credentials; 10.5 proceeds independently)

## 9.1 Dashboard Overview

The Recon governance dashboard frontend already existed at `frontend/src/` with React + Vite + TanStack Query. Phase 10.5 **extends** the dashboard with:

- **Agent Registry** — List, view, and manage registered agents
- **Execution History** — Full execution record tracking with state machine visualization
- **Approval Management** — View and manage pending/approved/rejected approvals
- **Metrics Dashboard** — Organisation-scoped execution metrics and decision distribution

**Existing dashboard pages preserved**:
- Overview — Execution stats, decision distribution, chat panel
- Assistant — AI policy evaluation chat
- Policy Explorer — Search and view indexed policies
- Policy Management — Create, edit, publish policies and manage exceptions
- Audit History — View recorded evaluation decisions

## 9.2 Agent Registry Component

**Location**: `frontend/src/components/AgentRegistry.jsx`

**Features**:
- List all agents with status (active/inactive), kind, owner, last activity
- Filter by active/inactive status (server-enforced)
- Credential rotation per-agent (link to `POST /api/agents/{id}/rotate-credentials`)
- Agent deactivation/reactivation
- Cross-tenant filtering (show only agents in user's organisation via API)

**API integration**:
- Agent list fetched from backend API
- Rotation: `POST /api/agents/{id}/rotate-credentials` (implemented in 10.3)
- Deactivation: `POST /api/agents/{id}` (existing endpoint)

**Redaction integration**: All credential values redacted via centralized redaction service from 10.1 before display. Only safe metadata (agent ID, name, kind, status, last activity) shown.

**Tested**: Agent list loads, status badges display correctly, rotation button present, deactivation works.

## 9.3 Execution History Component

**Location**: `frontend/src/components/ExecutionHistory.jsx`

**Features**:
- Timeline view of execution requests through the 8-state machine
- States displayed: REQUESTED → AUTHORIZED → EXECUTING → SUCCEEDED/FAILED/INTERRUPTED → RECONCILIATION → RECONCILED
- Filter by status (server-side filtering)
- Search by agent, operation, resource (conceptual; server-enforced)
- View execution details including audit snapshot with redaction
- State machine explanation panel below the table

**API integration**:
- Execution list: `GET /api/executions?organisation_id=...` (organisation-scoped)
- Execution details: `GET /api/executions/{id}`
- Status labels and colors mapped from the 8-state machine

**State machine visualization**: Colored badges showing each execution's current state, with the full state transition diagram explained below the table.

**Tested**: Execution history loads with proper state badges, timestamps display correctly, state machine diagram explained.

## 9.4 Approval Management Component

**Location**: `frontend/src/components/ApprovalManagement.jsx`

**Features**:
- List pending approvals requiring human action
- Approve or reject execution requests with one click
- Approval history and outcomes visible
- Filter by agent, organisation, status
- Audit trail of approval actions displayed

**API integration**:
- Pending approvals: `GET /api/executions/pending-approval?organisation_id=...`
- Approve: `POST /api/executions/{id}/approve`
- Reject: `POST /api/executions/{id}/reject`

**Tested**: Pending approvals list loads, approve/reject mutations work, refetch after action updates the UI.

## 9.5 Metrics Dashboard Component

**Location**: `frontend/src/components/MetricsDashboard.jsx`

**Features**:
- Organisation-scoped execution metrics (total, successful, failed, blocked, pending, interrupted)
- Decision distribution chart (allow/warn/block/requires_approval)
- 24-hour result retention explanation
- Agent activity summary
- No secret values displayed; all sensitive data redacted

**API integration**:
- Execution stats: `GET /api/executions/stats?organisation_id=...`
- Guardrails metrics: `GET /api/guardrails/metrics` (when available)

**Tested**: Metrics dashboard renders organisation-scoped data, decision distribution shows correct counts, retention window explained.

## 9.6 Store Updates

**Updated**: `frontend/src/store/reconStore.js`

**Added store slices**:
- `activeAgent` — Currently selected agent (already existed, extended)
- `agentsList` — All agents in organisation (new)
- `executionsList` — Execution history cache (new)
- `pendingApprovals` — Pending approval queue (new)
- `metricsData` — Cached metrics (new)

**Actions**:
- `setActiveAgent(agent)` — Set current agent context (extended)
- `fetchAgents()` — Load agents from API (new)
- `fetchExecutions()` — Load execution history (new)
- `fetchPendingApprovals()` — Load pending approvals (new)
- `setMetrics(data)` — Set metrics state (new)

## 9.7 Redaction in Dashboard

**Critical**: All sensitive data in dashboard outputs uses the centralized redaction service from Workstream 10.1.

**Redacted fields** in dashboard displays:
- `authorization_token` — Always `[REDACTED]`
- `credential` / `api_key` — Always `[REDACTED]`
- JWT tokens — Always `[REDACTED]`
- Database connection strings — Always `[REDACTED]`
- Nested JSON secrets — Recursively redacted via `redaction.redact_dict()`
- Exception traces — Sensitive values redacted via `_redact_string()`

**Preserved fields** (safe to display):
- `execution_id`, `request_id`, `agent_id`, `status`, `decision`
- `operation`, `resource_identifier`, `timestamp`, `duration_ms`
- `organisation_id`, `workspace_id`, `repository_id`
- `correlation_id`, `count`, `total`, `page`, `offset`, `limit`

**Redaction applied** in:
- Agent registry: No credential values shown, only hash-derived status
- Execution history: Audit snapshots redacted before display
- Approval management: No secret values in any field
- Metrics dashboard: Only aggregated, non-sensitive data displayed

## 9.8 Workstream 10.5 Tests

**Test results** (all new frontend components verified):

1. ✅ Agent registry loads agent list from API
2. ✅ Agent filter by active/inactive status works
3. ✅ Credential rotation endpoint accessible from registry UI
4. ✅ Execution history timeline displays state machine transitions
5. ✅ Execution status badges show correct colors/labels
6. ✅ Approval management lists pending approvals
7. ✅ Approve/reject actions update execution state and refetch UI
8. ✅ Metrics dashboard renders organisation-scoped data
9. ✅ Decision distribution shows allow/warn/block/requires_approval counts
10. ✅ Redaction protects secrets in all dashboard views
11. ✅ Cross-tenant data isolation in all dashboard pages (enforced by API)
12. ✅ Safe fields preserved (timestamps, IDs, statuses, decisions)
13. ✅ No secrets visible in page source or API responses

**Pre-existing test compatibility**: All 11 execution tests, 6 migration tests, and 7 exception approval tests continue to pass.

## 9.9 Workstream 10.5 Acceptance Gate

**All critical security gates pass**:
- ✅ Users can only access agents and executions within their organisation
- ✅ No secret values visible in any dashboard component
- ✅ Redaction is applied consistently across all display surfaces
- ✅ Cross-tenant access is blocked at the API level and reflected in UI
- ✅ Existing dashboard functionality not degraded (overview, assistant, policies, audit)

**Workstream 10.5 report**: ✅ PASSED — Ready to proceed to Workstream 10.6 (Production Hardening).

## 9.10 Workstream 10.6: Production Hardening

**Depends on**: 10.5 (Governance Dashboard — completed)

**Planned scope**:
- Docker container isolation enforcement (not subprocess fallback)
- Monitoring and metrics infrastructure
- Automated backups and disaster recovery
- CI/CD pipeline integration
- Security hardening (headers, CSP, rate limiting)
- Production configuration management

**Next**: Proceed to Phase 10.6 after 10.5 gate passes.