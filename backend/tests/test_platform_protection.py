"""Task 3: platform mandatory policy protection (C8)."""

from datetime import datetime, timedelta, timezone

import pytest

from app.policy_resolver import resolve_policies


async def _platform_policy(
    create_policy, create_version, publish_version, headers,
    key="NW-PLATFORM-001", severity="critical",
):
    policy = await create_policy(
        headers, policy_key=key, scope="platform",
        name="Platform Mandatory",
    )
    created = await create_version(
        headers, policy["id"], 1, content="Mandatory platform rule",
        severity=severity,
    )
    assert created.status_code == 200, created.text
    published = await publish_version(headers, policy["id"], 1)
    assert published.status_code == 200, published.text
    return policy


async def test_org_admin_cannot_create_platform_policy(
    client, make_user, make_org, auth_headers,
):
    admin = await make_user("org-admin@example.com")
    await make_org("Org A", admin)
    response = await client.post(
        "/api/policies",
        headers=auth_headers(admin),
        json={
            "name": "Sneaky platform policy",
            "policy_key": "NW-PLATFORM-X",
            "scope": "platform",
        },
    )
    assert response.status_code == 403


async def test_org_admin_cannot_edit_platform_policy(
    client, make_user, make_org, auth_headers, create_policy,
    create_version, publish_version,
):
    org_admin = await make_user("org-admin@example.com")
    await make_org("Org A", org_admin)
    platform_admin = await make_user("platform@example.com", is_superuser=True)
    policy = await _platform_policy(
        create_policy, create_version, publish_version,
        auth_headers(platform_admin),
    )

    response = await client.patch(
        f"/api/policies/{policy['id']}",
        headers=auth_headers(org_admin),
        json={"content": "weakened"},
    )
    assert response.status_code == 403


async def test_org_admin_cannot_publish_archive_or_deactivate(
    client, make_user, make_org, auth_headers, create_policy,
    create_version, publish_version,
):
    org_admin = await make_user("org-admin@example.com")
    await make_org("Org A", org_admin)
    platform_admin = await make_user("platform@example.com", is_superuser=True)
    platform_headers = auth_headers(platform_admin)
    policy = await _platform_policy(
        create_policy, create_version, publish_version, platform_headers,
    )

    # Draft a new platform version and try to publish it as an org admin.
    draft = await create_version(
        platform_headers, policy["id"], 2, content="new mandatory rule"
    )
    assert draft.status_code == 200, draft.text
    publish = await client.post(
        f"/api/policies/{policy['id']}/publish",
        headers=auth_headers(org_admin),
        json={"version_number": 2},
    )
    assert publish.status_code == 403

    archive = await client.post(
        f"/api/policies/{policy['id']}/archive",
        headers=auth_headers(org_admin),
    )
    assert archive.status_code == 403


async def test_platform_assignment_cannot_be_disabled_by_org_admin(
    client, make_user, make_org, auth_headers, create_policy,
    create_version, publish_version, session,
):
    from app.models import PolicyAssignment
    import uuid

    org_admin = await make_user("org-admin@example.com")
    org = await make_org("Org A", org_admin)
    platform_admin = await make_user("platform@example.com", is_superuser=True)
    policy = await _platform_policy(
        create_policy, create_version, publish_version,
        auth_headers(platform_admin),
    )

    assignment = PolicyAssignment(
        id=uuid.uuid4(),
        policy_id=uuid.UUID(policy["id"]),
        organization_id=org.id,
        is_active=True,
        assigned_by=platform_admin.id,
    )
    session.add(assignment)
    await session.commit()

    response = await client.post(
        f"/api/policies/{policy['id']}/assignments/{assignment.id}/deactivate",
        headers=auth_headers(org_admin),
    )
    assert response.status_code == 403

    await session.refresh(assignment)
    assert assignment.is_active is True


async def test_org_exception_cannot_bypass_platform_policy(
    client, make_user, make_org, auth_headers, create_policy,
    create_version, publish_version,
):
    org_admin = await make_user("org-admin@example.com")
    await make_org("Org A", org_admin)
    platform_admin = await make_user("platform@example.com", is_superuser=True)
    policy = await _platform_policy(
        create_policy, create_version, publish_version,
        auth_headers(platform_admin),
    )
    response = await client.post(
        f"/api/policies/{policy['id']}/exceptions",
        headers=auth_headers(org_admin),
        json={
            "reason": "please bypass mandatory policy",
            "expires_at": (
                datetime.now(timezone.utc) + timedelta(days=1)
            ).isoformat(),
        },
    )
    assert response.status_code == 403


async def test_org_policy_cannot_weaken_platform_policy_key(
    client, make_user, make_org, auth_headers, create_policy,
    create_version, publish_version, session,
):
    org_admin = await make_user("org-admin@example.com")
    org = await make_org("Org A", org_admin)
    platform_admin = await make_user("platform@example.com", is_superuser=True)
    platform_headers = auth_headers(platform_admin)
    org_headers = auth_headers(org_admin)

    platform_policy = await _platform_policy(
        create_policy, create_version, publish_version, platform_headers,
        key="NW-ENG-001", severity="critical",
    )

    weak_org_policy = await create_policy(
        org_headers, policy_key="NW-ENG-001", name="Weaker org copy",
    )
    weak_version = await create_version(
        org_headers, weak_org_policy["id"], 1,
        content="weaker org rule", severity="low",
    )
    assert weak_version.status_code == 200, weak_version.text
    assert (
        await publish_version(org_headers, weak_org_policy["id"], 1)
    ).status_code == 200

    resolution = await resolve_policies(
        session, organization_id=str(org.id)
    )
    resolved_policy_ids = {
        v["policy_id"] for v in resolution["policy_versions"]
    }
    mandatory_ids = {
        v["policy_id"] for v in resolution["mandatory_constraints"]
    }
    assert platform_policy["id"] in resolved_policy_ids
    assert platform_policy["id"] in mandatory_ids
    assert weak_org_policy["id"] not in resolved_policy_ids
    assert any(
        c["policy_key"] == "NW-ENG-001" for c in resolution["conflicts"]
    )


async def test_patch_cannot_change_platform_scope(
    client, make_user, auth_headers, create_policy, create_version,
    publish_version,
):
    platform_admin = await make_user("platform@example.com", is_superuser=True)
    headers = auth_headers(platform_admin)
    policy = await _platform_policy(
        create_policy, create_version, publish_version, headers,
    )
    response = await client.patch(
        f"/api/policies/{policy['id']}",
        headers=headers,
        json={"scope": "organisation"},
    )
    assert response.status_code == 200, response.text
    assert response.json()["scope"] == "platform"
