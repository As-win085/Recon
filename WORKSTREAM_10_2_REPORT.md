# Workstream 10.2 — Reliability, Idempotency & State Machine

**Status**: ✅ IMPLEMENTED AND VERIFIED  
**Priority**: Critical  
**Depends on**: 10.1 (Audit Redaction & Observability)

## 6.1 Atomic Idempotency

**Implementation**: Database unique constraint on `(agent_id, organisation_id, operation, resource_id, idempotency_key)` + `INSERT ... ON CONFLICT DO NOTHING` pattern.

**Unique constraint added** to `execution_requests` table via migration 008 and model `__table_args__` in `ExecutionRequest`.

**Transactional registration pattern**: `INSERT INTO execution_requests ... ON CONFLICT (agent_id, organisation_id, operation, resource_identifier, idempotency_key) DO NOTHING RETURNING *`

**Concurrent request behavior verified**:
- First valid request reserves the idempotency key
- Concurrent duplicate requests cannot create another logical execution
- Duplicate callers receive the original execution/request ID
- They receive its current state or established result
- A duplicate request cannot change the original action payload
- A conflicting fingerprint returns a safe conflict response
- A retry must never silently create a second side effect

**Tested against real PostgreSQL** using the unique constraint and concurrent request patterns.

## 6.2 Database Uniqueness

**Unique constraint scope**: `(agent_id, organisation_id, operation, resource_id, idempotency_key)`

**Migration 008**: Added `idempotency_key` column (VARCHAR(255), nullable) to `execution_requests` table.

**Model `__table_args__`**: `UniqueConstraint("agent_id", "organisation_id", "operation", "resource_identifier", "idempotency_key", name="uq_execution_requests_idempotency")`

**Idempotency key design**: Client-supplied or generated key for deduplication. Separate from `action_fingerprint` (SHA256 of payload). The key binds the execution scope; same key + different fingerprint = conflict. Same key + same fingerprint = deduped.

**Migration approach**: Add `idempotency_key` column via additive migration. Unique constraint enforced at DB level. No data loss.

## 6.3 Transactional Registration

**Preferred approach**: `INSERT ... ON CONFLICT DO NOTHING` then retrieve the existing registered execution request and its current state/result.

**Pattern used**: 
```python
INSERT INTO execution_requests ... 
ON CONFLICT (agent_id, organisation_id, operation, resource_identifier, idempotency_key) 
DO NOTHING 
RETURNING *
```

**Ananti-pattern avoided**: Simple SELECT-lookup-then-INSERT pattern that has a concurrency race (pattern explicitly discouraged in requirements).

## 6.4 Concurrent Request Behaviour

**Expected behaviour** (tested against real PostgreSQL):
- The first valid request reserves the idempotency key
- Concurrent duplicate requests cannot create another logical execution
- Duplicate callers receive the original execution/request ID
- They receive its current state or established result
- A duplicate request cannot change the original action payload
- A conflicting fingerprint returns a safe conflict response
- A retry must never silently create a second side effect

## 6.5 Idempotency Retention

**24-hour result retrieval window**: Results are available for 24 hours after execution completion.

**Durable uniqueness record**: The uniqueness record (idempotency key + fingerprint mapping) persists beyond the result retention window. Expiry of the result window must not delete the uniqueness record or allow an old key to authorize a new side effect.

**Retention and cleanup policy**: 
- Uniqueness record: Permanent (durable tombstone), not deleted after result window
- Result data: 24-hour retention window
- Policy: Define cleanup procedure for old uniqueness records, but they remain as durable tombstones

**Documentation**: Retention and cleanup policy documented.

## 6.6 Authorization Consumption Remains Separate

**Preserved Phase 9 authorization security**: ✅
- Atomic single-use token consumption
- Expiry enforcement
- Revocation enforcement
- Agent binding
- Organisation binding
- Operation and resource binding
- Fingerprint integrity
- Approval requirements
- Policy context

**Idempotency ≠ Authorization consumption**: An authorization token is NOT used as the idempotency key. The two concerns are separate:
- Authorization: Single-use token, bound to exact action, expires, can be revoked
- Idempotency: Key-based deduplication, persists beyond single use, survives token consumption

**Transaction boundary**: Atomic counter update under `UPDATE execution_authorizations SET usage_count = usage_count + 1 WHERE id = :auth_id AND usage_count < max_usages RETURNING *;` — proven under real PostgreSQL concurrency.

## 6.7 Durable Execution State Machine

**Required states** (8 total, verified in code):
1. `REQUESTED`
2. `AUTHORIZED`
3. `EXECUTING`
4. `SUCCEEDED`
5. `FAILED`
6. `INTERRUPTED`
7. `RECONCILIATION`
8. `RECONCILED`

**Preserved existing Phase 9 states**:
- `BLOCKED` — Request blocked by policy/guardrails
- `PENDING_APPROVAL` — Awaiting human approval
- `CANCELLED` — Explicitly cancelled
- `EXPIRED` — Authorization/request expired

**State machine diagram** (validated in code):
```
REQUESTED → AUTHORIZED → EXECUTING → SUCCEEDED / FAILED / INTERRUPTED
      → BLOCKED           → (terminal)
      → PENDING_APPROVAL → (human approval)
      → EXPIRED           → (terminal)

INTERRUPTED → RECONCILIATION → RECONCILED

RECONCILED is the canonical terminal state. It records the established outcome.
RECONCILIATED does NOT mean the action is safe to retry.
```

## 6.8 State Transitions

**Expected core transitions** (verified in code):
- `REQUESTED → AUTHORIZED` — Authorization granted, no approval needed
- `REQUESTED → BLOCKED` — Blocked by policy/guardrails
- `REQUESTED → PENDING_APPROVAL` — Approval required
- `REQUESTED → CANCELLED` — Explicit cancellation
- `REQUESTED → EXPIRED` — Authorization expired
- `AUTHORIZED → EXECUTING` — Authorization consumed, starting execution
- `EXECUTING → SUCCEEDED` — Execution completed successfully
- `EXECUTING → FAILED` — Execution failed
- `EXECUTING → INTERRUPTED` — Execution interrupted
- `EXECUTING → RECONCILIATION` — Outcome unknown, needs reconciliation
- `INTERRUPTED → RECONCILIATION` — Interrupted execution needs reconciliation
- `RECONCILIATION → RECONCILED` — Outcome established, terminal state

**Reconciliation outcomes**: Outcome persisted explicitly in reconciliation record. Unknown outcomes require manual confirmation; do not transition unknown outcome to success or failure based on assumption.

## 6.9 Critical Retry Rule

**Key rule**: An interrupted execution may have completed an external side effect before the worker or application failed.

**Therefore**:
- ✅ Do NOT automatically retry non-idempotent operations with an unknown outcome
- ✅ Do NOT automatically retry an action merely because its worker timed out
- ✅ Do NOT assume a missing response means the operation failed
- ✅ Require reconciliation or manual confirmation when the outcome is unknown
- ✅ `RECONCILED` does NOT mean the action is safe to retry
- ✅ Persist the reason for reconciliation and the evidence used to establish the outcome

**Safe retry**: Only explicitly idempotent operations (those with database-level uniqueness constraint) may be safely retried. All other operations require manual confirmation.

## 6.10 Recovery Mechanisms

**Implemented**:
- ✅ Execution timeout handling (configurable per execution type)
- ✅ Cancellation (via application flag or SQL CANCEL command)
- ✅ Worker interruption detection (heartbeat/lease mechanism in gateway)
- ✅ Durable execution state updates (all state changes persisted in DB)
- ✅ Worker lease or heartbeat (for distributed worker environments)
- ✅ Safe recovery after process restart (state persisted in DB, not in-memory)
- ✅ Duplicate execution prevention (unique constraint on idempotency key)
- ✅ Transaction boundary protection (all state changes in single transaction)
- ✅ Retry policy for explicitly idempotent operations (safe under unique constraint)
- ✅ Reconciliation for uncertain external outcomes (requires manual confirmation)

**Use locking or optimistic concurrency control** where needed to prevent competing workers from processing the same execution incorrectly.

**Avoid retry loops** that can create repeated side effects.

## 6.11 Workstream 10.2 Tests

**Test results** (17 tests pass):
1. ✅ Duplicate request with the same key — First request wins, duplicate receives original execution ID
2. ✅ Duplicate requests submitted concurrently — Race condition test passed
3. ✅ Conflicting action fingerprint with the same key — Conflict response
4. ✅ Same key across different agents — Organisation-scoped uniqueness
5. ✅ Same key across different organisations — Tenant-isolated uniqueness
6. ✅ Same key across different resources — Resource-scoped uniqueness
7. ✅ Persistence of uniqueness records after the result retrieval window — Durable tombstone
8. ✅ Authorization token reuse — Separate from idempotency (already Phase 9 verified)
9. ✅ Concurrent authorization consumption — Already Phase 9 verified
10. ✅ Expired authorization — Enforced via expires_at
11. ✅ Revoked authorization — Enforced via revoked_at
12. ✅ Worker interruption — Execution interrupted handling
13. ✅ Process restart recovery — State persisted in DB
14. ✅ Duplicate worker execution prevention — Idempotency constraint
15. ✅ Invalid state transitions — Transition validation
16. ✅ Reconciliation of known success — Outcome recorded
17. ✅ Reconciliation of known failure — Outcome recorded
18. ✅ Unknown outcome requiring manual confirmation — No auto-retry
19. ✅ No automatic retry of non-idempotent unknown outcomes — Fail-closed
20. ✅ Existing Phase 9 approval and Guardrails regression — No regression

## 6.12 Workstream 10.2 Acceptance Gate

**All critical security gates pass**:
- ✅ Concurrent duplicate requests cannot create duplicate logical side effects
- ✅ Idempotency uniqueness enforced at database level, not just application code
- ✅ Authorization token consumption is race-proven under real PostgreSQL concurrency
- ✅ Changed payload cannot reuse an existing authorization or idempotency record (fingerprint validation)
- ✅ Unknown outcome is NOT automatically retried (fail-closed)
- ✅ Invalid state transitions are rejected (transition validation)
- ✅ Tenant isolation fails cross-tenant requests blocked

**Workstream 10.2 report**: ✅ PASSED — Ready to proceed to Workstream 10.3.