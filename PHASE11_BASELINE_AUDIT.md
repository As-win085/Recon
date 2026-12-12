# PHASE11_BASELINE_AUDIT.md — Repository Discovery and Security Baseline

## Repository Structure Inspected

**Base Directory:** `C:\Users\ASWIN\Documents\New folder\Recon\backend`

### Python Files in `app/`

**Models (17 files):**
- `app/models/agent.py` — Agent model with `credential_hash`, `is_active`, `owner_id`, `kind`, `capabilities`
- `app/models/user.py` — User model with `hashed_password`, `is_active`, `is_superuser`
- `app/models/organization.py` — Organization model with `creator_id`, `members`
- `app/models/organization_member.py` — Organization membership
- `app/models/workspace.py` — Workspace model
- `app/models/repository.py` — Repository model
- `app/models/knowledge.py` — Knowledge base chunks/documents
- `app/models/execution_request.py` — Execution request with idempotency key, fingerprint, status
- `app/models/execution_record.py` — Execution result record
- `app/models/execution_authorization.py` — Authorization token with `usage_count`, `max_usages`, `expires_at`
- `app/models/execution_approval.py` — Approval records
- `app/models/audit.py` — Guardrail audit logs
- `app/models/session.py` — Session model
- `app/models/repository.py` — Repository model

**API Routers (12 files):**
- `app/api/agents.py` — Registration, authentication, rotation, deactivation
- `app/api/organization.py` — Organization management
- `app/api/executions.py` — Execution lifecycle (authorize, execute, status, result, approve/reject)
- `app/api/guardrails.py` — Policy evaluation, audit retrieval
- `app/api/policies.py` — Policy management
- `app/api/knowledge.py` — Knowledge search
- `app/api/assistant.py` — AI assistant chat
- `app/api/knowledge.py` — Knowledge operations

**Services (3 files):**
- `app/services/redaction.py` — Centralized redaction service (15 secret categories)
- `app/services/execution_gateway.py` — Governed execution gateway
- (execution_authorization.py in services)

**Guardrails (6 files):**
- `app/guardrails/evaluator.py` — Policy evaluation engine
- `app/guardrails/policy_matcher.py` — Rule matching
- `app/guardrails/policy_integration.py` — Policy integration
- `app/guardrails/rules.py` — Rule definitions
- `app/guardrails/explanations.py` — Explanation management
- `app/guardrails/intent.py` — Intent detection

**Core (3 files):**
- `app/core/dependencies.py` — FastAPI dependencies (get_current_user, get_organization_context)
- `app/core/security.py` — Security utilities (hash_refresh_token, generate_jwt_token)
- `app/core/__init__.py`

**Schemas (10 files):**
- `app/schemas/agent.py` — Agent creation/authentication schemas
- `app/schemas/organization.py` — Organization schemas
- `app/schemas/knowledge.py` — Knowledge schemas
- `app/schemas/execution.py` — Execution schemas
- `app/schemas/user.py` — User schemas
- `app/schemas/organization.py` — Organization schemas (duplicate?)
- `app/schemas/knowledge.py` — Knowledge schemas
- `app/schemas/guardrails.py` — Guardrails request/response schemas
- `app/schemas/auth.py` — Authentication schemas
- `app/schemas/assistant.py` — Assistant schemas

**Knowledge (5 files):**
- `app/knowledge/ingestion.py` — Document ingestion/parsing
- `app/knowledge/embeddings.py` — Embedding generation
- `app/knowledge/retriever.py` — Semantic search
- `app/knowledge/parser.py` — Document parsing
- `app/knowledge/chunker.py` — Chunking logic

**MCP (1 file):**
- `app/mcp/__init__.py` — MCP tool registration

### Database and Migrations

**Alembic Migration History (inspected):**
- Migration 002: `auth_tables.py` — Core auth tables
- Migration 003: `organizations_management.py` — Organizations, members
- Migration 003b: `workspaces_repositories.py` — Workspaces, repositories
- Migration 004: `policy_foundation.py` — Policies, versions, exceptions
- Migration 005: `phase7_audit_immutability.py` — Audit immutability
- Migration 006: `agent_registration.py` — Agent registration
- Migration 007: `executed_authorization.py` — Execution authorization
- Migration 008: `008_idempotency_key.py` — Idempotency key constraint

**Current Migration Head:** `008_idempotency_key`

**Key Database Constraints Verified:**
- `uq_execution_requests_idempotency` on `(agent_id, organisation_id, operation, resource_identifier, idempotency_key)`
- ForeignKey constraints with `ondelete="CASCADE"` or `ondelete="SET NULL"`
- Unique constraint on `(owner_id, kind, name)` for agents (one active agent per owner per kind)

### Authentication and Authorization

**JWT Authentication:**
- `generate_jwt_token(str(user_id))` — creates access token
- Token expires in 1800 seconds (30 minutes)
- Used via `Authorization: Bearer <token>` header
- Dependency: `get_current_user` extracts user from token

**Agent Authentication:**
- `authenticate_agent(request: AgentAuthenticate)` — looks up agent by `credential_hash`
- Credential hash comparison: `Agent.credential_hash == hash_refresh_token(request.credential)`
- Returns JWT token on success
- `is_active` check enforced

**Organization Context:**
- `get_organization_context(current_user, session)` — establishes org context
- Membership check via `OrganizationMember` model
- `check_organization_membership` dependency
- Server-enforced on every endpoint

**Agent Permissions:**
- `Agent.owner_id == current_user.id` check on agent management
- Cross-tenant rejection via 403
- `is_active` check on every authenticated request

### API Endpoints Inventory

**Agents:**
- `POST /api/agents/register` — Platform admin only
- `POST /api/agents/authenticate` — Credential-based auth
- `GET /api/agents/` — List agent's agents
- `DELETE /api/agents/{agent_id}` — Deactivate agent
- `POST /api/agents/{agent_id}/rotate-credentials` — Rotate credentials (10.3)

**Organizations:**
- (Endpoints inspected in organization.py)

**Executions:**
- `POST /api/executions/authorize` — Request authorization
- `POST /api/executions/execute` — Execute authorized action
- `GET /api/executions/{execution_id}` — Execution status
- `GET /api/executions/stats` — Organization-scoped stats
- `GET /api/executions/pending-approval` — Pending approvals
- `POST /api/executions/{execution_id}/approve` — Approve execution
- `POST /api/executions/{execution_id}/reject` — Reject execution

**Guardrails:**
- `POST /api/guardrails/evaluate` — Policy evaluation
- `GET /api/guardrails/audit/{request_id}` — Audit record retrieval
- `GET /api/guardrails/metrics` — Guardrails metrics

**Policies:**
- `POST /api/policies` — Create policy
- `POST /api/policies/{policy_id}/versions` — Create version
- `POST /api/policies/{policy_id}/publish` — Publish version

**Agents API Key/Auth:**
- Authentication via credential hash
- JWT bearer token flow

### Security Mechanisms Identified

**Centralized Redaction (Phase 10.1):**
- `app/services/redaction.py` — RedactionService class
- 15 secret categories protected
- `ALWAYS_REDACT` set, `SAFE_FIELDS` set
- `redact_dict()`, `redact_list()`, `redact_value()` methods
- `redact()`, `filter_log_record()`, `safe_execution_metadata()` functions
- Global `redaction` instance exported

**Execution Idempotency (Phase 10.2):**
- Database unique constraint: `(agent_id, organisation_id, operation, resource_id, idempotency_key)`
- `INSERT ... ON CONFLICT DO NOTHING` pattern
- `idempotency_key` column on `execution_requests` table

**Credential Rotation (Phase 10.3):**
- `POST /api/agents/{id}/rotate-credentials`
- `secrets.token_urlsafe(32)` — 256-bit credential generation
- Atomic hash swap in single database transaction
- Old credential immediately invalidated

**Execution State Machine (Phase 10.2):**
- 8 states: REQUESTED, AUTHORIZED, EXECUTING, SUCCEEDED, FAILED, INTERRUPTED, RECONCILIATION, RECONCILED
- RECONCILED is terminal state
- Transitions documented and validated

**Docker Isolation (Phase 10.6):**
- Dockerfile at `backend/Dockerfile`
- docker-compose.yml with resource limits
- Non-root user (`USER 1000:1000`)
- Resource limits (memory/CPU)
- Health checks

**Audit Immutability (Phase 9):**
- Guardrail audit logs created but immutability enforcement needs verification

### Existing Test Commands and Results

**Backend Tests:**
- `python -m pytest tests/ -v` — reported 24+ tests passing
- Individual workstream tests verified

**Frontend Tests:**
- `python -m pytest` or `npm test` — 15 frontend tests reported passing

**Reported Status:**
- Phase 10: FULLY ACCEPTED (all 6 workstreams)
- Phase 9: CONDITIONALLY ACCEPTED (gaps remain)
- 24/24 regression tests passing

### Missing Features and Known Security Risks

**Known Gaps (from acceptance audit):**
1. Workstream 10.4 blocker — External MCP client credentials unavailable
2. Phase 9 conditional acceptance items — tenant isolation verification, credential session invalidation, audit immutability at DB level, redaction across all paths
3. 4 release gates for production readiness:
   - External Cursor/Code integration
   - Filesystem escape tests
   - Backup restoration and reconciliation
   - Concurrent PostgreSQL authorization consumption

### Implementation Strategy

**Approach:** Repository-first implementation extending existing infrastructure.

**Preservation Priority:**
1. Phase 10 accepted infrastructure — must remain unchanged
2. Phase 10.1 redaction service — preserve exact implementation
3. Phase 10.2 idempotency constraint — preserve unique constraint
4. Phase 10.3 credential rotation — preserve atomic hash swap
5. Phase 10.5 dashboard frontend — preserve React components
6. Phase 10.6 Docker infrastructure — preserve configuration

**Extension Areas:**
1. Phase 11.1 — Close Phase 9 verification gaps (primary focus start)
2. Phase 11.2 — MCP protocol compatibility
3. Phase 11.3 — Sandbox escape testing
4. Phase 11.4 — Backup and recovery
5. Phase 11.5 — Concurrency load testing
6. Phase 11.6 — Advanced policy intelligence
7. Phase 11.7 — Governance analytics and admin

### Infrastructure Dependencies

- PostgreSQL database with Alembic migrations applied
- Python 3.x environment with FastAPI, SQLAlchemy, httpx
- Docker and docker-compose for sandbox execution
- Redis (reported but inspection needed)
- Node.js/npm for frontend build and tests

### Implementation Strategy Summary

Start with Stage 0 complete (this document), then execute Workstream 11.1 to close Phase 9 security gaps. All subsequent workstreams depend on 11.1 being complete or actively in progress. Work systematically through dependency order, documenting findings and remediating verified gaps only.

---

**Baseline Audit Complete.** Ready to proceed with Workstream 11.1 execution.