"""Task 2: exception separation of duties, state and audit enforcement."""

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app.models import PolicyActionAudit, PolicyException


def _expiry(days=1):
    return (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()


async def _policy_with_published_version(
    create_policy, create_version, publish_version, headers, key="NW-ENG-001",
    scope="organisation",
):
    policy = await create_policy(headers, policy_key=key, scope=scope)
    created = await create_version(headers, policy["id"], 1)
    assert created.status_code == 200, created.text
    published = await publish_version(headers, policy["id"], 1)
    assert published.status_code == 200, published.text
    return policy


async def _request_exception(client, headers, policy_id, days=1):
    response = await client.post(
        f"/api/policies/{policy_id}/exceptions",
        headers=headers,
        json={"reason": "temporary operational need", "expires_at": _expiry(days)},
    )
    return response


async def test_requester_cannot_approve_own_exception(
    client, make_user, make_org, auth_headers, create_policy,
    create_version, publish_version,
):
    owner = await make_user("owner@example.com")
    await make_org("Org A", owner)
    owner_headers = auth_headers(owner)
    policy = await _policy_with_published_version(
        create_policy, create_version, publish_version, owner_headers
    )

    created = await _request_exception(client, owner_headers, policy["id"])
    assert created.status_code == 200, created.text
    exception_id = created.json()["id"]

    approve = await client.post(
        f"/api/policies/exceptions/{exception_id}/approve",
        headers=owner_headers,
    )
    assert approve.status_code == 403
    assert "separation of duties" in approve.text.lower()


async def test_other_admin_can_approve_and_action_is_audited(
    client, make_user, make_org, add_member, auth_headers, create_policy,
    create_version, publish_version, session,
):
    owner = await make_user("owner@example.com")
    org = await make_org("Org A", owner)
    admin = await make_user("admin@example.com")
    await add_member(org, admin, role="admin")

    owner_headers = auth_headers(owner)
    admin_headers = auth_headers(admin)
    policy = await _policy_with_published_version(
        create_policy, create_version, publish_version, owner_headers
    )

    created = await _request_exception(client, owner_headers, policy["id"])
    assert created.status_code == 200, created.text
    exception_id = created.json()["id"]

    approve = await client.post(
        f"/api/policies/exceptions/{exception_id}/approve",
        headers=admin_headers,
    )
    assert approve.status_code == 200, approve.text

    stored = await session.get(PolicyException, __import__("uuid").UUID(exception_id))
    await session.refresh(stored)
    assert stored.status == "approved"
    assert str(stored.approved_by) == str(admin.id)

    audit = (
        await session.execute(
            select(PolicyActionAudit).where(
                PolicyActionAudit.exception_id == stored.id,
                PolicyActionAudit.action == "exception_approved",
            )
        )
    ).scalar_one_or_none()
    assert audit is not None
    assert str(audit.actor_id) == str(admin.id)


async def test_rejection_is_recorded_in_audit_history(
    client, make_user, make_org, add_member, auth_headers, create_policy,
    create_version, publish_version, session,
):
    owner = await make_user("owner@example.com")
    org = await make_org("Org A", owner)
    admin = await make_user("admin@example.com")
    await add_member(org, admin, role="admin")

    owner_headers = auth_headers(owner)
    policy = await _policy_with_published_version(
        create_policy, create_version, publish_version, owner_headers
    )
    created = await _request_exception(client, owner_headers, policy["id"])
    exception_id = created.json()["id"]

    reject = await client.post(
        f"/api/policies/exceptions/{exception_id}/reject",
        headers=auth_headers(admin),
    )
    assert reject.status_code == 200, reject.text

    stored = await session.get(
        PolicyException, __import__("uuid").UUID(exception_id)
    )
    await session.refresh(stored)
    assert stored.status == "revoked"

    audit = (
        await session.execute(
            select(PolicyActionAudit).where(
                PolicyActionAudit.exception_id == stored.id,
                PolicyActionAudit.action == "exception_rejected",
            )
        )
    ).scalar_one_or_none()
    assert audit is not None


async def test_cannot_approve_expired_exception(
    client, make_user, make_org, add_member, auth_headers, create_policy,
    create_version, publish_version,
):
    owner = await make_user("owner@example.com")
    org = await make_org("Org A", owner)
    admin = await make_user("admin@example.com")
    await add_member(org, admin, role="admin")

    owner_headers = auth_headers(owner)
    policy = await _policy_with_published_version(
        create_policy, create_version, publish_version, owner_headers
    )
    created = await _request_exception(
        client, owner_headers, policy["id"], days=-1
    )
    assert created.status_code == 200, created.text
    exception_id = created.json()["id"]

    approve = await client.post(
        f"/api/policies/exceptions/{exception_id}/approve",
        headers=auth_headers(admin),
    )
    assert approve.status_code == 400
    assert "expired" in approve.text.lower()


async def test_cannot_approve_rejected_exception(
    client, make_user, make_org, add_member, auth_headers, create_policy,
    create_version, publish_version,
):
    owner = await make_user("owner@example.com")
    org = await make_org("Org A", owner)
    admin = await make_user("admin@example.com")
    await add_member(org, admin, role="admin")

    owner_headers = auth_headers(owner)
    admin_headers = auth_headers(admin)
    policy = await _policy_with_published_version(
        create_policy, create_version, publish_version, owner_headers
    )
    created = await _request_exception(client, owner_headers, policy["id"])
    exception_id = created.json()["id"]

    assert (
        await client.post(
            f"/api/policies/exceptions/{exception_id}/reject",
            headers=admin_headers,
        )
    ).status_code == 200
    approve = await client.post(
        f"/api/policies/exceptions/{exception_id}/approve",
        headers=admin_headers,
    )
    assert approve.status_code == 400


async def test_cross_tenant_exception_approval_is_forbidden(
    client, make_user, make_org, add_member, auth_headers, create_policy,
    create_version, publish_version,
):
    owner_a = await make_user("owner-a@example.com")
    org_a = await make_org("Org A", owner_a)
    owner_b = await make_user("owner-b@example.com")
    await make_org("Org B", owner_b)

    owner_a_headers = auth_headers(owner_a)
    policy = await _policy_with_published_version(
        create_policy, create_version, publish_version, owner_a_headers
    )
    created = await _request_exception(
        client, owner_a_headers, policy["id"]
    )
    exception_id = created.json()["id"]

    approve = await client.post(
        f"/api/policies/exceptions/{exception_id}/approve",
        headers=auth_headers(owner_b),
    )
    assert approve.status_code == 403


async def test_platform_exception_requires_platform_admin(
    client, make_user, make_org, auth_headers, create_policy,
    create_version, publish_version,
):
    org_admin = await make_user("org-admin@example.com")
    await make_org("Org A", org_admin)
    platform_admin = await make_user("platform@example.com", is_superuser=True)
    platform_admin_2 = await make_user(
        "platform2@example.com", is_superuser=True
    )

    platform_policy = await _policy_with_published_version(
        create_policy, create_version, publish_version,
        auth_headers(platform_admin), key="NW-PLATFORM-001",
        scope="platform",
    )

    forbidden = await _request_exception(
        client, auth_headers(org_admin), platform_policy["id"]
    )
    assert forbidden.status_code == 403

    created = await _request_exception(
        client, auth_headers(platform_admin), platform_policy["id"]
    )
    assert created.status_code == 200, created.text
    exception_id = created.json()["id"]

    self_approve = await client.post(
        f"/api/policies/exceptions/{exception_id}/approve",
        headers=auth_headers(platform_admin),
    )
    assert self_approve.status_code == 403

    approved = await client.post(
        f"/api/policies/exceptions/{exception_id}/approve",
        headers=auth_headers(platform_admin_2),
    )
    assert approved.status_code == 200, approved.text
