# RECON — Enterprise AI Agent Governance & Orchestration Platform

![Python](https://img.shields.io/badge/python-3.14-blue.svg)
![FastAPI](https://img.shields.io/badge/FastAPI-0.104.1-green.svg)
![PostgreSQL](https://img.shields.io/badge/postgreSQL-15-orange.svg)
![License](https://img.shields.io/badge/license-MIT-lightgrey.svg)

**A centralized governance platform for managing, monitoring, and controlling AI agent activities across software development environments.**

---

## 🤔 Problem Statement

As AI coding agents and autonomous AI systems become increasingly capable, organizations face a growing challenge: how can they allow AI agents to work independently while maintaining control over what those agents can access, execute, and modify?

Traditional application authorization is not always sufficient for autonomous AI workflows because decisions often depend on context, organizational policies, risk levels, and human approval requirements.

**Recon** introduces a governance layer between AI agents and the operations they request, ensuring policy evaluation, approval workflows, and auditability.

---

## 🎯 Project Objectives

1. Provide centralized registration and management of AI agents
2. Implement multi-tenant organizational and workspace isolation
3. Establish hierarchical policy management and evaluation
4. Control agent operations through a governed execution workflow
5. Support human-in-the-loop approval for sensitive operations
6. Integrate with MCP-compatible AI clients
7. Maintain traceable audit records of governance decisions and execution activities
8. Provide administrators with visibility into agent activity and governance performance

---

## ✨ Core Features

### 1. **Multi-Tenant Architecture**
- Organization and workspace management
- User membership and role-based access
- Repository-level resource organization
- Tenant-aware authorization
- Isolation of organizational policies and resources

### 2. **AI Agent Registry**
- Agent registration and identification
- Organization and workspace association
- Agent-specific permissions
- Credential and access lifecycle management
- Governance-aware agent interactions

### 3. **Hierarchical Policy Engine**
Policy hierarchy: **Platform → Organization → Workspace → Repository**

| Decision | Meaning |
|---|---|
| **BLOCK** | The requested operation is denied |
| **REQUIRES_APPROVAL** | Human authorization is required |
| **WARN** | The operation is permitted with a governance warning |
| **ALLOW** | The operation is permitted |

**Precedence:** `BLOCK > REQUIRES_APPROVAL > WARN > ALLOW`

### 4. **Guardrails and Policy Evaluation**
- Request validation
- Policy matching and evaluation
- Permission enforcement
- Risk-aware decision handling
- Approval requirement identification
- Governance decision recording

### 5. **Governed Execution Gateway**
- Authorization checks
- Policy evaluation before execution
- Human approval workflows
- Execution state management
- Idempotency and reliability controls
- Execution result tracking
- Audit integration

### 6. **MCP Integration**
Model Context Protocol integration for AI client compatibility.

**Supported tools:**
- `evaluate_request` — evaluates an operation against applicable policies
- `search_policies` — retrieves relevant governance policies
- `get_audit_record` — retrieves governance audit information

### 7. **Human-in-the-Loop Governance**
Approval-based governance for operations requiring human authorization.

### 8. **Audit and Observability**
- Agent requests
- Policy evaluation decisions
- Approval-related activities
- Execution state transitions
- Operation outcomes
- Governance events with redaction considerations

### 9. **Governance Dashboard**
React-based administrative interface for platform interaction.

---

## 🏗️ System Architecture

```text
AI CODING AGENTS (MCP-Compatible)
       |
       v
    MCP INTERFACE
       |
       v
   RECON BACKEND (FastAPI)
      /|\
     / | \
    /  |  \
   /   |   \
  /    |    \
Identity  Policy  Agent
Authorization  Guardrails  Registry
     |         Engine      |
     |             |       |
     v             v       v
  EXECUTION GATEWAY  AUDIT & OBSERVABILITY
       |                     |
       v                     v
   Human Approval   <---+    React Dashboard
      Workflow         |
                      v
               PostgreSQL
```

### Technology Stack

| Layer | Technologies |
|---|---|
| **Backend** | Python, FastAPI |
| **Database** | PostgreSQL with pgvector |
| **ORM** | SQLAlchemy 2.0 |
| **Migrations** | Alembic |
| **Agent Integration** | Model Context Protocol (MCP) |
| **Frontend** | React, Vite |
| **State Management** | Zustand, TanStack Query |
| **Infrastructure** | Docker, Docker Compose |

---

## 🔌 How Recon Connects to a Codebase

### Integration Workflow

1. **Repository selection** — A local Git repository serves as the development workspace
2. **MCP client connection** — MCP-compatible coding agent connects to Recon's MCP server
3. **Governance tool discovery** — Agent discovers and invokes supported governance operations
4. **Policy evaluation** — Requests evaluated against agent permissions and policy hierarchy
5. **Authorization and execution** — Authorized operations proceed; approvals enter human workflow
6. **Audit recording** — Governance decision and execution information recorded

---

## 🔒 Security and Reliability Principles

- **Least privilege:** Agents receive only required permissions
- **Tenant isolation:** Organizational resources scoped to authorized tenants
- **Fail-closed authorization:** Unverified operations are not treated as permitted
- **Policy revalidation:** Authorization checked at appropriate execution boundaries
- **Human oversight:** Sensitive operations can require explicit approval
- **Auditability:** Governance decisions and execution activities are traceable
- **Idempotency:** Duplicate execution requests handled through reliability controls
- **Credential protection:** Secure lifecycle and sensitive-data handling
- **Execution isolation:** Restricted execution environments as security boundary

---

## ⚙️ Engineering Approach & Key Decisions

1. **Centralized governance** instead of agent-specific rules — consistent mechanism across agents
2. **Hierarchical policy evaluation** — global restrictions coexist with organization-specific policies
3. **Separation of evaluation and execution** — evaluate request, determine approval need, authorize through controlled gateway
4. **MCP-based interoperability** — standardized integration interface, reduces dependence on single AI agent
5. **Reliability at execution boundary** — idempotency, execution state management, audit recording
6. **Multi-tenant security from architectural level** — boundaries maintained across database queries, resource ownership, policy resolution

---

## ⚠️ Challenges and Learnings

- **AI agent governance differs from traditional API authorization** — must consider context and intent of dynamic operations
- **MCP integration ≠ execution enforcement** — uncontrolled native tools can create bypass paths
- **Multi-tenancy requires consistent server-side enforcement** — across database queries, resource ownership, policy resolution, authorization
- **Approval workflows require reliable state management** — approval and execution are separate events
- **Security is an architectural responsibility** — credential handling, audit integrity, filesystem isolation, authorization addressed throughout
- **Interoperability requires real client validation** — protocol implementation differs from actual MCP client integration

---

## 📦 Quick Start

```bash
# Start the platform with Docker Compose
docker-compose up -d

# Access the API
# API docs: http://localhost:8000/docs
# Frontend: http://localhost:3000
```

---

## 📜 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

---

