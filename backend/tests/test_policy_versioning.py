"""Task 1: published-policy editing, version uniqueness and immutability."""

import asyncio
import hashlib
import uuid

import pytest
from sqlalchemy import text, select
from sqlalchemy.exc import IntegrityError, DBAPIError

from app.database import AsyncSessionLocal
from app.models import PolicyVersion
from app.policy_resolver import resolve_policies


async def _published_policy(client, headers, create_policy, create_version,
                            publish_version, key="NW-ENG-001"):
    policy = await create_policy(headers, policy_key=key)
    created = await create_version(headers, policy["id"], 1, content="version one")
    assert created.status_code == 200, created.text
    published = await publish_version(headers, policy["id"], 1)
    assert published.status_code == 200, published.text
    return policy, created.json()


async def test_edit_published_policy_creates_new_draft(
    client, make_user, make_org, auth_headers, create_policy,
    create_version, publish_version, session,
):
    user = await make_user("owner@example.com")
    org = await make_org("Org A", user)
    headers = auth_headers(user)

    policy, version_one = await _published_policy(
        client, headers, create_policy, create_version, publish_version
    )

    response = await client.patch(
        f"/api/policies/{policy['id']}",
        headers=headers,
        json={"content": "version two draft content"},
    )
    assert response.status_code == 200, response.text

    versions = (
        await client.get(
            f"/api/policies/{policy['id']}/versions", headers=headers
        )
    ).json()
    by_number = {v["version_number"]: v for v in versions}

    assert by_number[1]["status"] == "published"
    assert by_number[1]["content"] == "version one"
    assert by_number[1]["checksum"] == hashlib.sha256(
        b"version one"
    ).hexdigest()
    assert by_number[2]["status"] == "draft"
    assert by_number[2]["content"] == "version two draft content"

    # The published version still governs decisions until v2 is published.
    resolution = await resolve_policies(
        session, organization_id=str(org.id)
    )
    resolved_ids = {v["version_id"] for v in resolution["policy_versions"]}
    assert version_one["id"] in resolved_ids
    assert by_number[2]["id"] not in resolved_ids


async def test_publishing_new_version_supersedes_previous(
    client, make_user, make_org, auth_headers, create_policy,
    create_version, publish_version,
):
    user = await make_user("owner@example.com")
    await make_org("Org A", user)
    headers = auth_headers(user)

    policy, version_one = await _published_policy(
        client, headers, create_policy, create_version, publish_version
    )

    await client.patch(
        f"/api/policies/{policy['id']}",
        headers=headers,
        json={"content": "version two draft content"},
    )
    publish_two = await publish_version(headers, policy["id"], 2)
    assert publish_two.status_code == 200, publish_two.text

    versions = (
        await client.get(
            f"/api/policies/{policy['id']}/versions", headers=headers
        )
    ).json()
    by_number = {v["version_number"]: v for v in versions}
    assert by_number[1]["status"] == "superseded"
    assert by_number[2]["status"] == "published"
    # History and checksums are retained.
    assert by_number[1]["content"] == "version one"
    assert by_number[1]["checksum"] == version_one["checksum"]


async def test_duplicate_version_submission_returns_409(
    client, make_user, make_org, auth_headers, create_policy, create_version,
):
    user = await make_user("owner@example.com")
    await make_org("Org A", user)
    headers = auth_headers(user)
    policy = await create_policy(headers, policy_key="NW-ENG-001")

    first = await create_version(headers, policy["id"], 1)
    assert first.status_code == 200
    duplicate = await create_version(headers, policy["id"], 1)
    assert duplicate.status_code == 409


async def test_concurrent_version_insert_is_rejected_by_database(
    session, make_user, make_org, create_policy, auth_headers,
):
    user = await make_user("owner@example.com")
    await make_org("Org A", user)
    headers = auth_headers(user)
    policy = await create_policy(headers, policy_key="NW-ENG-001")

    async def insert_version(number):
        async with AsyncSessionLocal() as db:
            try:
                await db.execute(
                    text(
                        "INSERT INTO policy_versions "
                        "(id, policy_id, version_number, content, "
                        "structured_rules, status) "
                        "VALUES (gen_random_uuid(), :policy_id, :number, "
                        "'race', '{}'::json, 'draft')"
                    ),
                    {"policy_id": policy["id"], "number": number},
                )
                await db.commit()
                return "committed"
            except IntegrityError:
                await db.rollback()
                return "rejected"

    results = await asyncio.gather(
        insert_version(9), insert_version(9)
    )
    assert sorted(results) == ["committed", "rejected"]


async def test_published_version_content_is_immutable_at_database(
    client, make_user, make_org, auth_headers, create_policy,
    create_version, publish_version, session,
):
    user = await make_user("owner@example.com")
    await make_org("Org A", user)
    headers = auth_headers(user)
    policy, version_one = await _published_policy(
        client, headers, create_policy, create_version, publish_version
    )

    with pytest.raises(DBAPIError):
        await session.execute(
            text(
                "UPDATE policy_versions SET content = 'tampered' "
                "WHERE id = :id"
            ),
            {"id": version_one["id"]},
        )
        await session.commit()
    await session.rollback()

    with pytest.raises(DBAPIError):
        await session.execute(
            text(
                "UPDATE policy_versions SET checksum = 'tampered' "
                "WHERE id = :id"
            ),
            {"id": version_one["id"]},
        )
        await session.commit()
    await session.rollback()

    stored = await session.get(
        PolicyVersion, uuid.UUID(version_one["id"])
    )
    assert stored.content == "version one"
    assert stored.checksum == version_one["checksum"]


async def test_no_route_updates_a_version_content_directly(
    client, make_user, make_org, auth_headers, create_policy, create_version,
):
    user = await make_user("owner@example.com")
    await make_org("Org A", user)
    headers = auth_headers(user)
    policy = await create_policy(headers, policy_key="NW-ENG-001")
    version = (await create_version(headers, policy["id"], 1)).json()

    response = await client.patch(
        f"/api/policies/{policy['id']}/versions/{version['id']}",
        headers=headers,
        json={"content": "tampered"},
    )
    assert response.status_code in (404, 405)
