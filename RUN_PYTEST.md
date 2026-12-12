# pytest Run Guide - Recon Project

## Root Cause Analysis

The tests fail because:
1. **Import paths are relative to `backend/`**, but pytest runs from root `C:\Users\ASWIN\Documents\New folder\Recon`
2. **`app/` exists only inside `backend/`**, not at root level
3. **Two syntax errors** in test files
4. **`test_migration.py` conflict** - file at root level conflicts with `backend/test_migration.py`
5. **`test_guardrails.py`** tries to connect to localhost:8000 without server running

---

## Solution 1: Run from Backend Directory (Recommended)

```powershell
cd backend
python -m pytest
```

This works because all test imports (`app/`, `mcp_server/`) are relative to `backend/`.

---

## Solution 2: Run from Root with Python Path Fix

If you must run from root, set the Python path to include `backend`:

```powershell
set PYTHONPATH=backend;%PYTHONPATH%
python -m pytest
```

Or in PowerShell:
```powershell
$env:PYTHONPATH="backend;$env:PYTHONPATH"
python -m pytest
```

---

## Solution 3: Fix Test Import Paths

Update all test files that use `app/...` imports to use `backend/app/...` or add a conftest.py with path setup.

### Files to fix (import paths):

| Test File | Current Path | Fixed Path |
|---|---|---|
| `test_deps.py` | `app/core/dependencies.py` | `backend/app/core/dependencies.py` |
| `test_evaluator.py` | `app/guardrails/evaluator.py` | `backend/app/guardrails/evaluator.py` |
| `test_guardrails_api.py` | `app/api/guardrails.py` | `backend/app/api/guardrails.py` |
| `test_harness.py` | `app/assistant/harness.py` | `backend/app/assistant/harness.py` |
| `test_knowledge.py` | `app/api/knowledge.py` | `backend/app/api/knowledge.py` |
| `test_policy_matcher.py` | `app/guardrails/policy_matcher.py` | `backend/app/guardrails/policy_matcher.py` |
| `test_retriever.py` | `app/knowledge/retriever.py` | `backend/app/knowledge/retriever.py` |
| `test_mcp.py` | `mcp_server/server.py` | `backend/mcp_server/server.py` |

### Syntax Error Fixes:

1. **`backend/test_phase6.py` line 365**: 
   - `heads = command heads(config)` → `heads = command.heads(config)`
   - (Alembic's `command.heads()` is the correct API)

2. **`backend/tests/test_mcp_compatibility.py` line 183**:
   - `class TestMCP TenantBoundaries:` → `class TestMCP(TenantBoundaries):`
   - (Missing parentheses in class inheritance)

---

## Solution 4: Fix test_migration.py Conflict

The root-level `test_migration.py` conflicts with `backend/test_migration.py`.

**Option A**: Delete/rename the root-level file:
```powershell
remove-item .\test_migration.py
```

**Option B**: Run only the backend version:
```powershell
cd backend
python -m pytest test_migration.py
```

---

## Solution 5: Skip Guardrails Integration Test

`test_guardrails.py` requires the backend server running on localhost:8000.

**Skip it** and run other tests:
```powershell
cd backend
python -m pytest --deselect=backend/test_guardrails.py
```

Or run only specific test files:
```powershell
cd backend
python -m pytest test_deps.py test_evaluator.py test_knowledge.py
```

---

## Quick Start Commands

### From root directory (after path fix):
```powershell
$env:PYTHONPATH="backend;$env:PYTHONPATH"
python -m pytest
```

### From backend directory:
```powershell
cd backend
python -m pytest
```

### Run specific test files:
```powershell
cd backend
python -m pytest test_deps.py test_evaluator.py test_knowledge.py test_phase6.py
```

---

## Expected Output (after fixes)

```
platform win32 -- Python 3.14.7, pytest-9.2.0, pluggy-1.7.0
collected 61 items / 0 errors
```

Depending on which tests you run, you'll see various test results. The key is **0 collection errors**.

---