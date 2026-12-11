# Phase 6 — Multi-Tenant Identity and Organisation Foundation
# Remaining Implementation Plan (6.3–6.6)

## **Current Status**
- ✅ **Phase 6.1** — Database foundation: organisations, organization_members, organization_id on knowledge tables, backfill of Northwind data. Alembic migration `001_organizations_migration` complete.
- ✅ **Phase 6.2** — Authentication: User model, UserSession, JWT access/refresh tokens, login/register/refresh/logout endpoints, password hashing (Argon2id fallback), authentication dependency. Alembic migration `002_auth_tables` complete. Both migration heads verified.

## **Phase 6.3 — Organisation Management**

### **Goal:** Allow authenticated users to create and manage organisations, invite members, assign roles and control membership.

### **Data Model (existing - reuse)**
- `organizations` table: id, name, description, created_at, updated_at
- `organization_members` table: id, organization_id, user_id, role, status, joined_at, left_at, invited_by
- `users` table: id, email, hashed_password, is_active, is_superuser, is_verified, full_name, organization_id (nullable)
- Add: `invitations` table if not using `organization_members` invitation pattern

### **Tables/Files to Create/Modify:**

| File | Action |
|------|--------|
| `backend/app/models/organization.py` | Organization model (id, name, description, creator_id, status, timestamps) |
| `backend/app/models/invitation.py` | Invitation model (id, organization_id, email, role, token_hash, expires_at, used, created_by, timestamps) |
| `backend/alembic/versions/003_organizations_management.py` | Migration: create invitations table, add any missing columns |
| `backend/app/auth/router.py` | Add organisation endpoints |
| `backend/app/auth/schemas.py` | Add organisation/ invitation schemas |

### **API Endpoints:**

| Method | Endpoint | Purpose |
|--------|----------|---------|
| `POST /api/organizations` | Create organisation | Owner auto-assigned |
| `GET /api/organizations` | List organisations | User's organisations |
| `GET /api/organizations/{id}` | Retrieve organisation | With member count |
| `PATCH /api/organizations/{id}` | Update organisation | Name/description/status |
| `GET /api/organizations/{id}/members` | List members | With roles |
| `PATCH /api/organizations/{id}/members/{user_id}` | Update member role | Admin+ only |
| `DELETE /api/organizations/{id}/members/{user_id}` | Remove member | Admin+ only, protect last owner |
| `POST /api/organizations/{id}/invitations` | Send invitation | Single-use token |
| `GET /api/organizations/{id}/invitations` | List pending invitations |
| `POST /api/invitations/accept` | Accept invitation | Join organisation |
| `DELETE /api/organizations/{id}/invitations/{inv_id}` | Cancel invitation |

### **Roles & Permissions:**

| Role | Permissions |
|------|-------------|
| Owner | Full control, transfer, deactivate organisation |
| Admin | Manage members, invitations, settings |
| Developer | Access governance tools, permitted workspaces |
| Viewer | Read-only access |

### **Completion Test:**
User A creates Organisation A, invites User B with Developer role. User B joins and accesses only resources permitted by Developer membership. Owner cannot be removed or demoted if they're the last owner.

### **Files to Create:**

1. `backend/app/models/organization.py` — Organization model
2. `backend/app/models/invitation.py` — Invitation model (if needed)
3. `backend/alembic/versions/003_organizations_management.py` — Migration
4. Endpoint implementations in `backend/app/auth/router.py`
5. Schemas in `backend/app/schemas/auth.py`

## **Phase 6.4 — Tenant Context and Authorization**

### **Goal:** Every authenticated request resolves organisation context on backend and enforces membership/role permissions.

### **Request Context:**

```
{    "user_id": "...",    "organization_id": "...",    "organization_role": "developer",    "workspace_id": "...",    "permissions": [...]}
```

### **Implementation Requirements:**

1. **Organisation-context dependency** — Reusable FastAPI dependency that:
   - Gets current user from JWT
   - Queries active `organization_members` record
   - Validates membership is active (not removed/ suspended)
   - Returns `organization_id`, `organization_role`, `user_id`

2. **Workspace-to-organisation validation** — Verify requested workspace belongs to selected organisation

3. **Role-based enforcement** — Check role on every organisation operation:
   - Owner: full control
   - Admin: manage members, settings
   - Developer: governance tools
   - Viewer: read-only

4. **Cross-tenant rejection** — Change URL IDs must never expose another tenant's data
   - Return 403 or 404 consistently (never leak another tenant's data in errors)

5. **Backend-scoped queries** — All knowledge retrieval, audit lookups, governance evaluations must be filtered by trusted backend context, NOT frontend filtering

6. **Background jobs & MCP** — Every scheduled task and MCP request must carry verified tenant context

### **Example Access Rules:**

| Scenario | Expected Result |
|----------|----------------|
| Org A member accesses Org A | Allow, subject to role |
| Org A member accesses Org B | Reject (403/404) |
| Removed member accesses Org A | Reject |
| Developer attempts Owner operation | Reject |
| Viewer attempts policy modification | Reject |
| User accesses another org's workspace | Reject |

### **Completion Test:**
Changing organisation ID, workspace ID, document ID, or audit ID in a request must never expose another organisation's data.

### **Files to Create/Modify:**

1. `backend/app/core/dependencies.py` — Add `get_organization_context` dependency
2. Middleware or dependency per-route for tenant context
3. Update all API routes to use the dependency
4. Tenant-filtering in knowledge service, guardrails service, audit service

## **Phase 6.5 — Existing-System Compatibility**

### **Goal:** Integrate multi-tenancy into existing Recon functionality without breaking Knowledge Engine, Guardrails Engine, LLM Harness, or MCP server.

### **Existing Resources to Scope:**

| Component | Required Change |
|-----------|-----------------|
| Workspaces | Associate each workspace with an organisation |
| Workspace memberships | Validate organisation membership |
| Knowledge documents | Scope listing, ingestion, retrieval by organisation |
| Knowledge chunks | Scope vector similarity search by organisation |
| Guardrail audit logs | Preserve organisation ownership |
| Guardrails evaluation | Resolve organisation and workspace context |
| LLM Harness | Pass verified tenant context |
| MCP server | Authenticate and scope every request |
| Frontend | Support organisation selection and authenticated requests |

### **Northwind Migration:**

- Map existing workspaces to Northwind organisation
- Confirm every existing knowledge document and chunk has correct organisation
- Preserve existing audit records and organisation associations
- Ensure documents cannot be retrieved by another organisation
- Avoid creating duplicate Northwind organisations on repeated migrations

### **Important Model Design:**

- `organization_members` is authoritative source of membership (user can belong to multiple organisations)
- Do NOT use single `users.organization_id` as only representation before verifying all records
- Before making `organization_id` non-nullable: verify all existing records migrated, ownership model supports system-level records

### **Completion Test:**
Existing Northwind functionality works as before, but newly created organisation cannot retrieve Northwind documents, chunks, or audit records.

### **Files to Create/Modify:**

1. `backend/app/knowledge/` — Add organisation scoping to ingestion, retriever
2. `backend/app/guardrails/` — Resolve organisation/workspace context in evaluator
3. `backend/app/mcp/server.py` — Add tenant context to MCP tools
4. `backend/app/auth/dependencies.py` — Enhance get_current_user with org role
5. Frontend updates for organisation selection
6. Migration to map existing data to Northwind organisation

## **Phase 6.6 — Security, Migration and Integration Verification**

### **Goal:** Verify complete Phase 6 implementation against real database, not just Python imports.

### **Required Test Scenarios:**

| Test Category | Required Verification |
|---------------|----------------------|
| Registration | Duplicate emails rejected |
| Login | Invalid credentials rejected |
| Sessions | Expiration, rotation, logout, replay protection |
| Organisations | Creation and ownership |
| Membership | Invitation, acceptance, revocation, role changes |
| Authorization | Owner, Admin, Developer, Viewer restrictions |
| Tenant isolation | Cross-organisation access rejected |
| Workspaces | Organisation ownership enforced |
| Knowledge Engine | Cross-tenant ingestion and retrieval rejected |
| Guardrails | Evaluation uses correct tenant context |
| Audit | Records remain associated with correct organisation |
| MCP | Unauthenticated and incorrectly scoped requests rejected |
| Migrations | Fresh install and existing-data upgrade succeed |

### **Mandatory Security Tests (2+ organisations):**

**Organisation A**: User A · Admin · Workspace A · Documents A
**Organisation B**: User B · Admin · Workspace B · Documents B

| Access | Expected |
|--------|----------|
| User A → Organisation A | Allowed |
| User A → Organisation B | Rejected |
| User B → Organisation A | Rejected |
| Unauthenticated → Protected API | Rejected |

### **Additional Security Corrections:**

1. **Password fallback**: Do NOT silently fall back to plain SHA-256. Use Argon2id or fail safely.
2. **Optional authentication**: Keep public endpoints explicitly public; sensitive endpoints must require authentication and tenant authorization.
3. **Session security**: Verify refresh-token reuse detection, token-family revocation, session ownership, concurrent refresh behavior. Revoked refresh token must not create another valid session.

### **Migration Verification:**
- Migration `002_auth_tables.py` must not duplicate columns/constraints from `001_organizations_migration.py`
- Fresh install and existing-data upgrade must succeed on disposable database copies
- Downgrade then upgrade test against database copy (not production)

### **Completion Test — Full Phase 6:**

All four sub-phases must pass their actual tests, not just conceptual imports.

### **Required Delivery Report:**

At completion, provide:

1. **Files created and modified** — List all new files and changes
2. **Database models and relationships** — Added or changed
3. **Alembic migration details** — Revision chain, what each migration does
4. **API endpoints implemented** — Full list with methods and purposes
5. **Role and permission matrix** — Owner, Admin, Developer, Viewer
6. **Tenant-context and authorization design** — How context is resolved and enforced
7. **Existing-system compatibility changes** — How Northwind and other existing functionality was integrated
8. **Actual tests executed and their results** — Test output, pass/fail per scenario
9. **Remaining security gaps or incomplete items** — Honest assessment
10. **Confirmation that existing Recon functionality remains operational** — What still works, what changed

## **Final Phase 6 Completion Criteria**

Phase 6 is complete only when **all four remaining phases (6.3–6.6) have passed their actual tests**.

**Milestone:** Working multi-tenant Recon foundation with:
- Multiple organisations
- Multiple users per organisation
- Role-based access control
- Secure invitations
- Isolated workspaces
- Tenant-scoped knowledge and audit records
- Authenticated MCP access

Once the coding agent finishes, share the implementation report and test output for audit against this checklist before declaring Phase 6 complete.

---

**Next: Begin Phase 6.3 — Organisation Management**