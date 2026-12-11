"""Shared fixtures for the Phase 7 acceptance suite.

These tests run against a real PostgreSQL database with the full Alembic
migration chain applied. They do not mock the database.
"""

import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from app.core.security import generate_jwt_token
from app.database import AsyncSessionLocal, engine
from app.main import app
from app.models import (
    Organization,
    OrganizationMember,
    Repository,
    User,
    Workspace,
)


TRUNCATABLE_TABLES = [
    "policy_action_audit",
    "policy_exceptions",
    "policy_assignments",
    "policy_versions",
    "policies",
    "guardrail_audit_logs",
    "knowledge_chunks",
    "knowledge_documents",
    "repository_commits",
    "repositories",
    "workspace_members",
    "workspaces",
    "organization_members",
    "invitations",
    "rule_changes",
    "user_sessions",
    "users",
    "organizations",
]


@pytest.fixture(autouse=True)
async def clean_database():
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "TRUNCATE TABLE "
                + ", ".join(TRUNCATABLE_TABLES)
                + " RESTART IDENTITY CASCADE"
            )
        )
    yield
    # pytest-asyncio uses a fresh event loop per test; pooled asyncpg
    # connections are bound to a loop and must not leak into the next test.
    await engine.dispose()


@pytest.fixture
async def session():
    async with AsyncSessionLocal() as db:
        yield db


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


async def _make_user(session, email, is_superuser=False):
    user = User(
        id=uuid.uuid4(),
        email=email,
        hashed_password="not-used-in-tests",
        is_active=True,
        is_superuser=is_superuser,
    )
    session.add(user)
    await session.flush()
    return user


async def _make_org(session, name, creator, role="creator"):
    org = Organization(id=uuid.uuid4(), name=name, creator_id=creator.id)
    session.add(org)
    await session.flush()
    member = OrganizationMember(
        organization_id=org.id,
        user_id=creator.id,
        role=role,
        status="active",
    )
    session.add(member)
    await session.flush()
    return org


async def _add_member(session, org, user, role="admin"):
    member = OrganizationMember(
        organization_id=org.id,
        user_id=user.id,
        role=role,
        status="active",
    )
    session.add(member)
    await session.flush()
    return member


@pytest.fixture
def make_user(session):
    async def factory(email, is_superuser=False):
        user = await _make_user(session, email, is_superuser=is_superuser)
        await session.commit()
        return user

    return factory


@pytest.fixture
def make_org(session):
    async def factory(name, creator, role="creator"):
        org = await _make_org(session, name, creator, role=role)
        await session.commit()
        return org

    return factory


@pytest.fixture
def add_member(session):
    async def factory(org, user, role="admin"):
        member = await _add_member(session, org, user, role=role)
        await session.commit()
        return member

    return factory


@pytest.fixture
def make_workspace(session):
    async def factory(org, name="Engineering"):
        workspace = Workspace(
            id=uuid.uuid4(), name=name, organization_id=org.id
        )
        session.add(workspace)
        await session.commit()
        return workspace

    return factory


@pytest.fixture
def make_repository(session):
    async def factory(workspace, name="api"):
        repository = Repository(
            id=uuid.uuid4(), name=name, workspace_id=workspace.id
        )
        session.add(repository)
        await session.commit()
        return repository

    return factory


@pytest.fixture
def auth_headers():
    def factory(user):
        token = generate_jwt_token(str(user.id))
        return {"Authorization": f"Bearer {token}"}

    return factory


@pytest.fixture
def create_policy(client):
    async def factory(headers, *, policy_key=None, scope="organisation",
                      name=None, organization_id=None, workspace_id=None,
                      repository_id=None):
        payload = {
            "name": name or f"Policy {policy_key or uuid.uuid4().hex[:8]}",
            "policy_key": policy_key or f"KEY-{uuid.uuid4().hex[:10]}",
            "scope": scope,
            "organization_id": organization_id,
            "workspace_id": workspace_id,
            "repository_id": repository_id,
        }
        response = await client.post(
            "/api/policies", headers=headers, json=payload
        )
        assert response.status_code == 200, response.text
        return response.json()

    return factory


@pytest.fixture
def create_version(client):
    async def factory(headers, policy_id, version_number, content=None,
                      severity="critical", enforcement_mode="enforce"):
        body = {
            "version_number": version_number,
            "content": content or f"Policy content v{version_number}",
            "severity": severity,
            "enforcement_mode": enforcement_mode,
            "structured_rules": {"mode": enforcement_mode},
        }
        response = await client.post(
            f"/api/policies/{policy_id}/versions", headers=headers, json=body
        )
        return response

    return factory


@pytest.fixture
def publish_version(client):
    async def factory(headers, policy_id, version_number):
        return await client.post(
            f"/api/policies/{policy_id}/publish",
            headers=headers,
            json={"version_number": version_number},
        )

    return factory
