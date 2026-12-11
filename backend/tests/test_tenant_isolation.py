"""Task 5: multi-tenant isolation across policies, scopes and audit."""

import uuid
from datetime import datetime, timezone

import pytest

from app.models import GuardrailAuditLog, KnowledgeDocument


async def _two_orgs(make_user, make_org, auth_headers):
    owner_a = await make_user("owner-a@example.com")
    org_a = await make_org("Org A", owner_a)
    owner_b = await make_user("owner-b@example.com")
    org_b = await make_org("Org B", owner_b)
    return owner_a, org_a, owner_b, org_b


async def _policy_in_a(client, create_policy, create_version, publish_version,
                       headers, key="NW-ENG-001"):
    policy = await create_policy(headers, policy_key=key)
    assert (await create_version(headers, policy["id"], 1)).status_code == 200
    assert (
        await publish_version(headers, policy["id"], 1)
    ).status_code == 200
    return policy


async def test_cross_tenant_policy_access_is_forbidden(
    client, make_user, make_org, auth_headers, create_policy,
    create_version, publish_version,
):
    owner_a, org_a, owner_b, org_b = await _two_orgs(
        make_user, make_org, auth_headers
    )
    headers_a = auth_headers(owner_a)
    headers_b = auth_headers(owner_b)
    policy = await _policy_in_a(
        client, create_policy, create_version, publish_version, headers_a
    )

    pid = policy["id"]
    checks = [
        await client.get(f"/api/policies/{pid}", headers=headers_b),
        await client.get(f"/api/policies/{pid}/versions", headers=headers_b),
        await client.get(f"/api/policies/{pid}/assignments", headers=headers_b),
        await client.get(f"/api/policies/{pid}/exceptions", headers=headers_b),
        await client.get(f"/api/policies/{pid}/audit", headers=headers_b),
        await client.patch(
            f"/api/policies/{pid}", headers=headers_b, json={"name": "hijack"}
        ),
        await client.post(
            f"/api/policies/{pid}/archive", headers=headers_b
        ),
        await client.post(
            f"/api/policies/{pid}/publish",
            headers=headers_b,
            json={"version_number": 1},
        ),
        await client.post(
            f"/api/policies/{pid}/assignments",
            headers=headers_b,
            json={"scope": "organisation", "organization_id": str(org_b.id)},
        ),
    ]
    assert all(response.status_code == 403 for response in checks), [
        response.status_code for response in checks
    ]


async def test_listing_policies_only_shows_own_tenant(
    client, make_user, make_org, auth_headers, create_policy,
    create_version, publish_version,
):
    owner_a, org_a, owner_b, org_b = await _two_orgs(
        make_user, make_org, auth_headers
    )
    policy_a = await _policy_in_a(
        client, create_policy, create_version, publish_version,
        auth_headers(owner_a), key="KEY-A",
    )
    policy_b = await _policy_in_a(
        client, create_policy, create_version, publish_version,
        auth_headers(owner_b), key="KEY-B",
    )

    listing_a = (
        await client.get("/api/policies", headers=auth_headers(owner_a))
    ).json()
    ids_a = {p["id"] for p in listing_a}
    assert policy_a["id"] in ids_a
    assert policy_b["id"] not in ids_a


async def test_manipulated_org_payload_is_rejected(
    client, make_user, make_org, auth_headers,
):
    owner_a, org_a, owner_b, org_b = await _two_orgs(
        make_user, make_org, auth_headers
    )
    response = await client.post(
        "/api/policies",
        headers=auth_headers(owner_b),
        json={
            "name": "Injected into A",
            "policy_key": "INJECT-1",
            "scope": "organisation",
            "organization_id": str(org_a.id),
        },
    )
    assert response.status_code == 403


async def test_workspace_and_repository_scope_is_tenant_isolated(
    client, make_user, make_org, auth_headers, make_workspace,
    make_repository, create_policy,
):
    owner_a, org_a, owner_b, org_b = await _two_orgs(
        make_user, make_org, auth_headers
    )
    workspace_a = await make_workspace(org_a, "A Workspace")
    repo_a = await make_repository(workspace_a, "a-repo")

    headers_a = auth_headers(owner_a)
    headers_b = auth_headers(owner_b)

    workspace_policy = await create_policy(
        headers_a,
        policy_key="WS-KEY",
        scope="workspace",
        workspace_id=str(workspace_a.id),
    )
    repository_policy = await create_policy(
        headers_a,
        policy_key="REPO-KEY",
        scope="repository",
        repository_id=str(repo_a.id),
    )

    for policy in (workspace_policy, repository_policy):
        assert (
            await client.get(
                f"/api/policies/{policy['id']}", headers=headers_b
            )
        ).status_code == 403
        assert (
            await client.patch(
                f"/api/policies/{policy['id']}",
                headers=headers_b,
                json={"name": "hijack"},
            )
        ).status_code == 403

    # B cannot create a workspace policy inside A's workspace.
    response = await client.post(
        "/api/policies",
        headers=headers_b,
        json={
            "name": "Cross-tenant workspace policy",
            "policy_key": "WS-KEY-B",
            "scope": "workspace",
            "workspace_id": str(workspace_a.id),
        },
    )
    assert response.status_code == 403


async def test_knowledge_documents_are_tenant_isolated(
    client, make_user, make_org, auth_headers, session,
):
    owner_a, org_a, owner_b, org_b = await _two_orgs(
        make_user, make_org, auth_headers
    )

    for org, label in ((org_a, "A"), (org_b, "B")):
        session.add(
            KnowledgeDocument(
                id=uuid.uuid4(),
                policy_id=f"KD-{label}",
                title=f"Document {label}",
                department="Engineering",
                priority="high",
                version=1,
                source_path=f"/policies/{label}.md",
                content=f"content {label}",
                checksum=f"checksum-{label}",
                custom_metadata={},
                organization_id=org.id,
            )
        )
    await session.commit()

    docs_a = (
        await client.get(
            "/api/knowledge/documents", headers=auth_headers(owner_a)
        )
    ).json()["documents"]
    docs_b = (
        await client.get(
            "/api/knowledge/documents", headers=auth_headers(owner_b)
        )
    ).json()["documents"]

    assert {d["policy_id"] for d in docs_a} == {"KD-A"}
    assert {d["policy_id"] for d in docs_b} == {"KD-B"}


async def test_guardrail_audit_records_are_tenant_isolated(
    client, make_user, make_org, auth_headers, session,
):
    owner_a, org_a, owner_b, org_b = await _two_orgs(
        make_user, make_org, auth_headers
    )

    audit_ids = {}
    for org, label in ((org_a, "A"), (org_b, "B")):
        log = GuardrailAuditLog(
            id=uuid.uuid4(),
            request_id=uuid.uuid4(),
            actor=f"actor-{label}",
            input_message=f"message {label}",
            intent={},
            decision="warn",
            reasons=[],
            matched_policies=[],
            explanation=f"explanation {label}",
            organization_id=org.id,
            policy_version_snapshot=[],
        )
        session.add(log)
        audit_ids[label] = log.id
    await session.commit()

    logs_a = (
        await client.get(
            "/api/guardrails/audit", headers=auth_headers(owner_a)
        )
    ).json()
    logs_b = (
        await client.get(
            "/api/guardrails/audit", headers=auth_headers(owner_b)
        )
    ).json()

    assert {log["actor"] for log in logs_a} == {"actor-A"}
    assert {log["actor"] for log in logs_b} == {"actor-B"}

    cross = await client.get(
        f"/api/guardrails/audit/{audit_ids['A']}",
        headers=auth_headers(owner_b),
    )
    assert cross.status_code == 404
