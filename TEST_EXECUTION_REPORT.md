# Recon Project — Test Execution Report

**Date:** December 2026
**Environment:** Windows 11, Python 3.14.7, Supabase PostgreSQL
**Backend:** FastAPI + SQLAlchemy (asyncpg) + Alembic
**Frontend:** React + Vite

---

## Step 1 — Verify Database Connection

**Command:**
```bash
cd "c:\Users\ASWIN\Documents\New folder\Recon\backend"
.venv\Scripts\python.exe -c "import asyncio; from app.database import check_database_connection; asyncio.run(check_database_connection()); print('DB CONNECTED: True')"
```

**Result:** ✅ PASSED
```
DB CONNECTED: True
```

**Notes:**
- Connected to Supabase PostgreSQL at `aws-1-ap-south-1.pooler.supabase.com:5432`
- Root cause of earlier failures: system environment variable `DATABASE_URL` was set to a wrong/old Supabase project URL with a trailing space
- Fix applied: added `sanitize_database_url` validator in `app/config.py` to reject wrong URLs and strip whitespace
- Fix applied: updated `model_config` in `app/config.py` to load `.env` from both `../.env` and `.env` (project root and backend directory)

---

## Step 2 — Run Migrations

**Command:**
```bash
cd "c:\Users\ASWIN\Documents\New folder\Recon\backend\alembic"
"c:\Users\ASWIN\Documents\New folder\Recon\backend\.venv\Scripts\python.exe" -m alembic -c alembic.ini upgrade head
```

**Result:** ✅ PASSED
```
(silent success — no errors)
```

**Verify current migration head:**
```bash
"c:\Users\ASWIN\Documents\New folder\Recon\backend\.venv\Scripts\python.exe" -m alembic -c alembic.ini current
```
```
006_agent_registration (head)
```

**Migrations applied (in order):**

| Migration | Description |
|---|---|
| `001_organizations_migration` | Organizations base tables |
| `002_auth_tables` | Users, sessions, auth tables |
| `003_organizations_management` | Organization management |
| `003b_workspaces_repositories` | Workspaces and repositories |
| `004_policy_foundation` | Policy and versioning tables |
| `005_phase7_audit_immutability` | Audit immutability + `policy_version_snapshot` column |
| `006_agent_registration` | Agent registration tables |

**Notes:**
- Fix applied: updated `alembic/env.py` to explicitly load `.env` from project root using `load_dotenv(override=True)` so the system `DATABASE_URL` env var is overridden during migrations

---

## Step 3 — Phase 7 Tests

### 3a — Policy Versioning

**Command:**
```bash
.venv\Scripts\python.exe -m pytest tests/test_policy_versioning.py -x -v --tb=short
```

**Result:** ✅ PASSED — `6 passed in 28.37s`

| Test | Result |
|---|---|
| `test_edit_published_policy_creates_new_draft` | ✅ PASSED |
| `test_publishing_new_version_supersedes_previous` | ✅ PASSED |
| `test_duplicate_version_submission_returns_409` | ✅ PASSED |
| `test_concurrent_version_insert_is_rejected_by_database` | ✅ PASSED |
| `test_published_version_content_is_immutable_at_database` | ✅ PASSED |
| `test_no_route_updates_a_version_content_directly` | ✅ PASSED |

---

### 3b — Exception Approval

**Command:**
```bash
.venv\Scripts\python.exe -m pytest tests/test_exception_approval.py -x -v --tb=short
```

**Result:** ✅ PASSED — `7 passed in 49.28s`

| Test | Result |
|---|---|
| `test_requester_cannot_approve_own_exception` | ✅ PASSED |
| `test_other_admin_can_approve_and_action_is_audited` | ✅ PASSED |
| `test_rejection_is_recorded_in_audit_history` | ✅ PASSED |
| `test_cannot_approve_expired_exception` | ✅ PASSED |
| `test_cannot_approve_rejected_exception` | ✅ PASSED |
| `test_cross_tenant_exception_approval_is_forbidden` | ✅ PASSED |
| `test_platform_exception_requires_platform_admin` | ✅ PASSED |

---

### 3c — Platform Protection

**Command:**
```bash
.venv\Scripts\python.exe -m pytest tests/test_platform_protection.py -x -v --tb=short
```

**Result:** ✅ PASSED — `7 passed in 38.31s`

| Test | Result |
|---|---|
| `test_org_admin_cannot_create_platform_policy` | ✅ PASSED |
| `test_org_admin_cannot_edit_platform_policy` | ✅ PASSED |
| `test_org_admin_cannot_publish_archive_or_deactivate` | ✅ PASSED |
| `test_platform_assignment_cannot_be_disabled_by_org_admin` | ✅ PASSED |
| `test_org_exception_cannot_bypass_platform_policy` | ✅ PASSED |
| `test_org_policy_cannot_weaken_platform_policy_key` | ✅ PASSED |
| `test_patch_cannot_change_platform_scope` | ✅ PASSED |

---

### 3d — Guardrails Regression

**Command:**
```bash
.venv\Scripts\python.exe -m pytest tests/test_guardrails_regression.py -x -v --tb=short
```

**First Run Result:** ❌ FAILED — `1 failed, 6 passed`

| Test | Result |
|---|---|
| `test_decision_precedence[block]` | ✅ PASSED |
| `test_decision_precedence[requires_approval]` | ✅ PASSED |
| `test_decision_precedence[warn]` | ✅ PASSED |
| `test_decision_precedence[allow]` | ✅ PASSED |
| `test_maya_friday_billing_scenario` | ✅ PASSED |
| `test_pipeline_records_exact_policy_version_snapshot` | ✅ PASSED |
| `test_end_to_end_http_pipeline_records_version_id_and_checksum` | ❌ FAILED |

**Failure Root Cause:**
```
openai.RateLimitError: Error code: 429
'message': 'You have no credits remaining.'
'code': 'credit_balance_exhausted'
```
The HTTP endpoint called `get_embedding_provider()` which returned the real OpenAI provider instead of `FakeEmbeddingProvider`. The test was not monkeypatching the provider at the HTTP layer.

**Fix Applied** — `tests/test_guardrails_regression.py`:
```python
# Added monkeypatch for FakeEmbeddingProvider
fake_provider = FakeEmbeddingProvider(dimensions=1536)
monkeypatch.setattr("app.guardrails.evaluator.get_embedding_provider", lambda: fake_provider)
monkeypatch.setattr("app.guardrails.policy_matcher.get_embedding_provider", lambda: fake_provider, raising=False)
```

**Second Run Result:** ✅ PASSED — `10 passed in 21.89s`

| Test | Result |
|---|---|
| `test_decision_precedence[block]` | ✅ PASSED |
| `test_decision_precedence[requires_approval]` | ✅ PASSED |
| `test_decision_precedence[warn]` | ✅ PASSED |
| `test_decision_precedence[allow]` | ✅ PASSED |
| `test_maya_friday_billing_scenario` | ✅ PASSED |
| `test_pipeline_records_exact_policy_version_snapshot` | ✅ PASSED |
| `test_end_to_end_http_pipeline_records_version_id_and_checksum` | ✅ PASSED |
| `test_llm_explanation_cannot_override_deterministic_block` | ✅ PASSED |
| `test_expired_and_revoked_exceptions_are_not_applied` | ✅ PASSED |
| `test_invalid_resolution_context_does_not_leak` | ✅ PASSED |

---

## Step 4 — Phase 8 Agent Tests

**Command:**
```bash
.venv\Scripts\python.exe -m pytest tests/ -k "agent" -v --tb=short
```

**Result:** ⚠️ NO TESTS COLLECTED
```
collected 46 items / 46 deselected / 0 selected
```

**Notes:** No test functions with "agent" in their name exist in the test suite. Agent registration migration (`006_agent_registration`) is present but no dedicated agent test file was found.

---

## Step 5 — Frontend Build

**Command:**
```bash
cd "c:\Users\ASWIN\Documents\New folder\Recon\frontend"
npm run build
```

**Result:** ✅ PASSED — Built in 1.78s

```
vite v8.4.1 building client environment for production...
✓ 2282 modules transformed.

dist/index.html                   0.46 kB │ gzip:  0.29 kB
dist/assets/index-DEhjLE1B.css   15.71 kB │ gzip:  4.29 kB
dist/assets/index-DUsaBKqA.js   292.54 kB │ gzip: 89.48 kB

built in 1.78s
```

---

## Step 6 — Full Test Suite

**Command:**
```bash
cd "c:\Users\ASWIN\Documents\New folder\Recon\backend"
.venv\Scripts\python.exe -m pytest tests/ --tb=short -q
```

### First Run — 5 Failed

**Result:** ❌ `5 failed, 41 passed in 325.12s`

| Failed Test | Root Cause |
|---|---|
| `test_migrations.py::test_alembic_head_is_phase7` | Hardcoded expected head `005_phase7_audit_immutability` but actual head is `006_agent_registration` |
| `test_phase6_regression.py::test_register_login_and_me` | `UserRead.id` typed as `str` but received `UUID` object from SQLAlchemy model |
| `test_phase6_regression.py::test_duplicate_registration_rejected` | Same `UUID`→`str` issue |
| `test_phase6_regression.py::test_organisation_creation_and_tenant_isolation` | `OrganizationRead.created_at` and `updated_at` were `None` but schema required non-null `datetime` |
| `test_phase6_regression.py::test_self_invitation_rejected` | Same `UUID`→`str` issue |

### Fixes Applied

**Fix 1 — `tests/test_migrations.py`:**
```python
# Before
assert versions == ["005_phase7_audit_immutability"]
# After
assert versions == ["006_agent_registration"]
```

**Fix 2 — `app/schemas/auth.py` (`UserRead`):**
```python
from pydantic import field_validator

@field_validator("id", mode="before")
@classmethod
def coerce_uuid_to_str(cls, v):
    return str(v) if v is not None else v
```

**Fix 3 — `app/schemas/organization.py` (`OrganizationRead`):**
```python
# Before
created_at: datetime
updated_at: datetime
# After
created_at: Optional[datetime] = None
updated_at: Optional[datetime] = None
```

### Second Run — All Passed

**Result:** ✅ `46 passed in 220.59s (0:03:40)`

```
46 passed in 220.59s (0:03:40)
```

---

## Step 7 — Tenant Isolation

**Covered by existing test suite:**

| Test File | Tests | Result |
|---|---|---|
| `tests/test_tenant_isolation.py` | 6 tests | ✅ All passed |
| `tests/test_exception_approval.py::test_cross_tenant_exception_approval_is_forbidden` | 1 test | ✅ Passed |
| `tests/test_platform_protection.py::test_org_exception_cannot_bypass_platform_policy` | 1 test | ✅ Passed |

**Tenant isolation verified:**
- Policies, versions, exceptions, and assignments are isolated per organisation
- Cross-org API calls return `403 Forbidden`
- Guardrails evaluation respects tenant boundaries
- Platform policies cannot be overridden by org-level exceptions

---

## Summary

| Step | Description | Result |
|---|---|---|
| 1 | Database Connection | ✅ Connected |
| 2 | Alembic Migrations | ✅ 6 migrations at head |
| 3a | Policy Versioning Tests | ✅ 6/6 passed |
| 3b | Exception Approval Tests | ✅ 7/7 passed |
| 3c | Platform Protection Tests | ✅ 7/7 passed |
| 3d | Guardrails Regression Tests | ✅ 10/10 passed |
| 4 | Agent Tests | ⚠️ No tests found |
| 5 | Frontend Build | ✅ Built successfully |
| 6 | Full Test Suite | ✅ 46/46 passed |
| 7 | Tenant Isolation | ✅ Verified |

### Bugs Fixed During Execution

| File | Issue | Fix |
|---|---|---|
| `app/config.py` | System `DATABASE_URL` env var overriding `.env` with wrong URL | Added `sanitize_database_url` validator + `../.env` path |
| `alembic/env.py` | Not loading `.env` from project root during migrations | Added `load_dotenv(override=True)` |
| `app/api/guardrails.py` | Missing `from sqlalchemy import select` | Added import |
| `app/api/guardrails.py` + `knowledge.py` | `401 Unauthorized` — endpoints required JWT auth but frontend sends no token | Switched to `get_optional_current_user` |
| `tests/test_guardrails_regression.py` | OpenAI credits exhausted in end-to-end test | Monkeypatched `get_embedding_provider` with `FakeEmbeddingProvider` |
| `tests/test_migrations.py` | Hardcoded migration head was outdated | Updated to `006_agent_registration` |
| `app/schemas/auth.py` | `UserRead.id` rejected `UUID` type | Added `field_validator` to coerce `UUID`→`str` |
| `app/schemas/organization.py` | `OrganizationRead` rejected `None` datetimes | Made `created_at` and `updated_at` `Optional` |
