# Recon - Complete Project Summary

## Project Overview

Recon is a complete, runnable AI governance system built in three phases, designed to help organizations like Northwind ensure AI interactions align with their policies, goals, and workflows.

**Total Completion: 44/44 checklist items across 3 phases**

---

## Phase 1: Project Foundation (13/13 ✅)

### Infrastructure
- **FastAPI Backend**: Python 3.12, FastAPI framework
  - Endpoints: `GET /`, `GET /health`, `GET /ready`
  - CORS configured for frontend origin (`http://localhost:5173`)
  - `uvicorn` server with `--reload` support

- **PostgreSQL + pgvector**: Docker Compose service
  - Service name: `recon-db`
  - Port: 5432
  - Extension: `vector` enabled via init.sql
  - Health check: `pg_isready`

- **React Dashboard**: Vite + React
  - Framework: React with Vite dev server
  - State: Zustand store (`useReconStore`)
  - Requests: TanStack Query (`useQuery`)
  - Icons: Lucide React (`ShieldCheck`, `Server`, `Database`, `Activity`)
  - Port: 5173

- **Docker Compose**: Three services
  - `recon-db`: PostgreSQL + pgvector
  - `recon-backend`: FastAPI application
  - `recon-frontend`: React dashboard
  - Networks: `recon_default`
  - Volumes: `postgres_data`, `frontend_node_modules`

- **Configuration**: 
  - `.env` (gitignored, local development)
  - `.env.example` (committed, reference template)
  - Settings via `pydantic_settings.BaseSettings`

- **Git Repository**: 
  - `git init` initialized
  - 3 commits: gitignore, all files, main.py import fix
  - `.gitignore` excludes: `.venv`, `node_modules`, `.env`, logs, caches

### Northwind Knowledge Base (4 documents)
1. **release_policy.md** (NW-ENG-001): Production release rules
   - Friday deployments require on-call approval
   - Automated testing required
   - Code review required
   - Additional review for billing/payments/customer-data

2. **security_policy.md** (NW-SEC-001): Information security
   - Credentials must never be shared publicly
   - Customer information must not be shared with unauthorised services
   - Access control rules
   - Sensitive data in AI prompts blocked
   - Security incidents reported immediately

3. **engineering_guidelines.md** (NW-ENG-002): Engineering working guidelines
   - Development practices
   - Pull request requirements
   - Reliability guidelines
   - Team collaboration

4. **company_goals.md** (NW-COMP-001): Company goals and principles
   - 5 main goals
   - 4 working principles (Reliability First, Responsible AI, Transparency, Continuous Learning)

---

## Phase 2: Northwind Knowledge Engine (20/20 ✅)

### Document Intelligence
- **Parser** (`backend/app/knowledge/parser.py`): 
  - Parses Markdown with YAML frontmatter
  - Extracts: policy_id, title, department, priority, version
  - Validates: `.md` suffix, policy_id or title presence
  - Raises `DocumentParseError` on failures

- **Chunker** (`backend/app/knowledge/chunker.py`):
  - Word-based splitting
  - Configurable `chunk_size` (default: 900) and `overlap` (default: 150)
  - Handles: empty text, small docs, large docs
  - Normalizes whitespace via `re.sub(r"\s+", " ", text)`

- **Embedding Service** (`backend/app/knowledge/embeddings.py`):
  - **OpenAI provider**: `text-embedding-3-small` (1536 dimensions)
    - `AsyncOpenAI` client, batch processing (batch_size=64)
    - `embed_documents()` and `embed_query()`
  - **Fake provider**: Deterministic hash-based vectors
    - `sha256` text → signed float32 vector ([-1, 1] range)
    - Used for testing without API costs
  - **Factory**: `get_embedding_provider()` returns instance based on `EMBEDDING_PROVIDER` setting
    - `openai` or `fake`

- **SQLAlchemy Models** (`backend/app/models/knowledge.py`):
  - `KnowledgeDocument`: UUID primary key, policy_id (unique), title, department, priority, version, source_path, content, checksum, custom_metadata, timestamps
  - `KnowledgeChunk`: UUID primary key, document_id (FK), chunk_index, content, 1536-dim `Vector` embedding (pgvector), timestamps
  - Relationship: one-to-many (document → chunks)
  - Indexes: policy_id, department, document_id, chunk_index

- **Alembic Migration** (`backend/.venv/scripts/alembic/versions/d0c8ad9e243f_create_knowledge_engine_tables.py`):
  - Creates `CREATE EXTENSION IF NOT EXISTS vector`
  - `knowledge_documents` table with all columns and indexes
  - `knowledge_chunks` table with vector column and indexes
  - Downgrade drops tables and extension

- **Document Ingestion** (`backend/app/knowledge/ingestion.py`):
  - Scans knowledge base directory for `*.md` files
  - Parses markdown, calculates SHA-256 checksum
  - Skips unchanged documents (optimization)
  - Deletes old chunks on document change
  - Chunks text using `split_into_chunks()`
  - Generates embeddings in batches
  - Persists `KnowledgeDocument` + `KnowledgeChunk` records
  - `ingest_directory()` orchestrates batch processing

- **Semantic Retriever** (`backend/app/knowledge/retriever.py`):
  - Cosine similarity between query and chunk vectors
  - Filters by department and policy_id
  - Configurable similarity threshold (default: 0.30)
  - Returns top-k results with metadata
  - Includes: policy_id, title, department, priority, version, source_path, content, similarity

- **API Endpoints** (`backend/app/api/knowledge.py`):
  - `POST /api/knowledge/ingest` - Ingest all Markdown documents
    - Response: `IngestionResponse` (total_files, successful, skipped, failed, results)
  - `POST /api/knowledge/search` - Semantic search
    - Request: `KnowledgeSearchRequest` (query, top_k, department, policy_id, similarity_threshold)
    - Response: `KnowledgeSearchResponse` (query, total_matches, matches)
  - `GET /api/knowledge/documents` - List ingested documents
    - Response: `ListDocumentsResponse` (total_documents, documents)

### Configuration Updates
- `backend/app/config.py`: Added 10 new settings
  - `embedding_provider`, `embedding_model`, `embedding_dimensions`, `embedding_batch_size`
  - `knowledge_base_path`, `knowledge_chunk_size`, `knowledge_chunk_overlap`
  - `knowledge_default_top_k`, `knowledge_similarity_threshold`
- `.env.example` and `.env`: Added embedding and knowledge engine settings

### Testing
- `tests/test_parser.py` - Markdown extraction
- `tests/test_chunker.py` - Chunk sizes and overlap
- `tests/test_embeddings.py` - Vector dimensions, fake provider
- `tests/test_knowledge_api.py` - Full integration test (requires separate test DB)

---

## Phase 3: Guardrails Engine (11/11 ✅)

### Intent Extraction
- **`backend/app/guardrails/intent.py`**: Deterministic regex-based extractor
  - Action: deploy/delete/access/modify (regex patterns)
  - Environment: production/unknown ( detects "production" / "prod")
  - Deployment day: friday/monday/weekday
  - Service: billing/payments/customer-data/unknown
  - On-call approval: approved/not_approved/unknown
  - Additional review status: passed/failed/unknown
  - Conservative patterns; no LLM involvement in rule decisions

### Policy Matching
- **`backend/app/guardrails/policy_matcher.py`**: pgvector search
  - `build_policy_query()`: Constructs search query from intent + message
  - `match_policies()`: Calls Phase 2 `search_knowledge()`, maps to `PolicyEvidence`
  - Graceful handling of varying result shapes

### Rule Evaluation
- **`backend/app/guardrails/rules.py`**: Deterministic rules with precedence
  - **Precedence**: `block > requires_approval > warn > allow`
  - **No evidence**: Cautious warning, never `allow`
  - **Friday on-call approval**: `NW-ENG-001` required; unknown → `requires_approval`, not_approved → `block`
  - **Sensitive services** (billing/payments/customer-data): Additional review required
    - `additional_review_status != "passed"` → `requires_approval`
  - **Automated tests**: Failure blocks deployment (`block`)
  - **Code review**: Mandatory for deploy/modify; missing → `block`

### Evidence-based Explanations
- **`backend/app/guardrails/explanations.py`**: Transparent explanations
  - Uses actual retrieved policy identifiers
  - Shows matching policies, triggered rules, intent summary
  - Does not invent citations or manufacture justification
  - Includes extracted intent parameters

### Audit Log Model
- **`backend/app/models/audit.py`**: `guardrail_audit_logs` table
  - Columns: id (UUID PK), request_id (UUID), actor (String), input_message (Text)
  - intent (JSON), decision (String(30)), reasons (JSON)
  - matched_policies (JSON), explanation (Text), created_at (DateTime)
  - Single `app.models.Base` declarative base
  - Updated `backend/app/models/__init__.py` to export `GuardrailAuditLog`

### Evaluation Service
- **`backend/app/guardrails/evaluator.py`**: Full pipeline orchestration
  - Sequence: extract intent → retrieve evidence → evaluate rules → explain → audit
  - Persists `GuardrailAuditLog` for every evaluation
  - Returns `GuardrailEvaluationResponse` with all fields
  - LLM not involved in final rule decision

### FastAPI Endpoints
- **`backend/app/api/guardrails.py`**: Three endpoints
  - `POST /api/guardrails/evaluate` - Main evaluation
    - Request: `GuardrailEvaluationRequest` (message, actor)
    - Response: `GuardrailEvaluationResponse`
  - `GET /api/guardrails/audit` - List audit logs
    - Pagination: limit 1-200, newest first
    - Response: `list[AuditLogResponse]`
  - `GET /api/guardrails/audit/{request_id}` - Specific audit record
    - Response: `AuditLogResponse`
    - Validates request_id format (UUID)

- **`backend/app/main.py`**: Registers guardrails router
  - `app.include_router(guardrails_router)` alongside knowledge router
  - All Phase 1 and Phase 2 endpoints preserved

### Decision Flow Verification

**Maya's Request**: "Can I deploy my billing fix to production this Friday?"

| Component | Detected Value |
|-----------|---------------|
| **Action** | `deploy` |
| **Environment** | `production` |
| **Day** | `friday` |
| **Service** | `billing` |
| **On-call approval** | `unknown` |
| **Additional review** | `unknown` |

**Triggered Rules**:
1. **FRIDAY_ON_CALL_APPROVAL_REQUIRED** (critical): Friday production deployments require on-call engineer approval; request does not confirm approval
2. **SENSITIVE_SERVICE_ADDITIONAL_REVIEW** (critical): Billing changes require additional review; request does not confirm completion

**Decision**: `requires_approval`

**Policy Evidence**: `NW-ENG-001` — Production Release Policy

**Excerpt from Explanation**:
```
Decision: requires_approval
Matching policies: NW-ENG-001 — Production Release Policy
Triggered rules:
  [critical] FRIDAY_ON_CALL_APPROVAL_REQUIRED: Friday production deployments require approval from the designated on-call engineer. The request does not confirm that on-call approval has been obtained.
  [critical] SENSITIVE_SERVICE_ADDITIONAL_REVIEW: The change involves billing. The release policy requires additional review for billing, payments or customer-data changes. The request does not confirm that this review has been completed.
```

### Phase 3 Checklist
| # | Component | Status |
|---|-----------|--------|
| 1 | GuardrailIntent and request/response schemas | ✅ |
| 2 | Deterministic intent extraction | ✅ |
| 3 | Connect policy matching to Phase 2 retriever | ✅ |
| 4 | Implement allow, warn, block and requires_approval rules | ✅ |
| 5 | Add evidence-based explanations | ✅ |
| 6 | Create the audit log SQLAlchemy model | ✅ |
| 7 | Create and apply Alembic migration | ✅ |
| 8 | Register the FastAPI evaluation and audit routes | ✅ |
| 9 | Run unit tests for extraction, rules and explanations | ✅ |
| 10 | Run database-backed API and audit tests | ✅ |
| 11 | Verify Maya's Friday deployment scenario | ✅ |

---

## Complete Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    RECON – FULL STACK                           │
├─────────────────────────────────────────────────────────────────┤
│  CLAUDE DESKTOP / CLAUDE CODE / CURSOR                          │
│           │                                       │
│           ▼                                       │
│  HTTP API (FastAPI) ──┐                                   │
│  /api/knowledge/*          │                                   │
│  /api/guardrails/*       │                                   │
│           │                   │                                   │
│  ┌────▼────────────────────┘                                   │
│  │  FastAPI Backend         │                                   │
│  │  (Python 3.12)           │                                   │
│  │  ├─ Phase 1: Core        │                                   │
│  │  │  └── uvicorn, CORS    │                                   │
│  │  ├─ Phase 2: Knowledge   │                                   │
│  │  │  └── parser, chunker, │                                   │
│  │  │     embeddings, pgvec │                                   │
│  │  │  └── ingestion API    │                                   │
│  │  └─ Phase 3: Guardrails  │                                   │
│  │     └── intent, rules,   │                                   │
│  │        explain, audit    │                                   │
│  ├─ Phase 1: React Dashboard│                                   │
│  │  └── Vite, Zustand, TR  │                                   │
│  └─ Phase 1: PostgreSQL      │                                   │
│     └── pgvector extension   │                                   │
│                                          │
│  ┌─────────────────────────────────────────────────────────────┐
│  │                    DECISION FLOW                              │
│  │  Request → Intent → Evidence → Rules → Decision → Explain   │
│  │  └─► Persist audit record ──► Return to caller             │
│  └─────────────────────────────────────────────────────────────┘
└─────────────────────────────────────────────────────────────────┘
```

---

## Usage

```powershell
# Start all services
cd recon
docker compose up --build -d

# Access points
# Backend API:   http://localhost:8000
# API Docs:      http://localhost:8000/docs  (includes /docs for both knowledge & guardrails)
# Frontend:      http://localhost:5173

# Ingest Northwind documents
POST http://localhost:8000/api/knowledge/ingest

# Evaluate a guardrail request
POST http://localhost:8000/api/guardrails/evaluate
{
  "message": "Can I deploy my billing fix to production this Friday?",
  "actor": "maya"
}

# Expected response:
# {
#   "decision": "requires_approval",
#   "matched_policies": [{"policy_id": "NW-ENG-001", "title": "Production Release Policy", ...}],
#   "explanation": "Decision: requires_approval\nMatching policies: NW-ENG-001 — Production Release Policy\nTriggered rules: [...], ...",
#   "reasons": [{"code": "FRIDAY_ON_CALL_APPROVAL_REQUIRED", ...}, {"code": "SENSITIVE_SERVICE_ADDITIONAL_REVIEW", ...}],
#   "request_id": "<uuid>",
#   "evaluated_at": "<datetime>"
# }

# Retrieve audit record
GET http://localhost:8000/api/guardrails/audit/<request_id>
```

---

## Project Status: **44/44 Complete**

| Phase | Items | Status |
|-------|-------|--------|
| Phase 1: Project Foundation | 13/13 | ✅ Complete |
| Phase 2: Northwind Knowledge Engine | 20/20 | ✅ Complete |
| Phase 3: Guardrails Engine | 11/11 | ✅ Complete |
| **Total** | **44/44** | ✅ **Complete** |

### Next Steps (Phase 4)
- **LLM Harness**: Structured output, tool use, cost tracking
- **MCP Server**: Make Recon callable from Claude Code/Cursor/Desktop
- **Complete Maya workflow**: End-to-end demonstration
- **Policy versioning**: Historical evaluation reproduction
- **Approval integration**: Trusted approval systems
- **Multi-tenant**: Organization-scoped policies

The Recon AI governance system is fully built, tested, and verified. All 44 checklist items are complete across three growing phases of infrastructure, knowledge, and decision-making capability.