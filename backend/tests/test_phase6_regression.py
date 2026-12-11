"""Phase 1-6 regression coverage: auth, organisations and tenant boundaries.

The legacy ``test_phase6.py`` file in the backend root is not runnable
(pre-existing syntax error and missing fixtures), so these tests exercise the
same Phase 6 behaviour through the real HTTP API and PostgreSQL database.
"""

import pytest


async def _register(client, email, password="strongpass123", full_name=None):
    response = await client.post(
        "/api/auth/register",
        json={"email": email, "password": password, "full_name": full_name},
    )
    return response


def _headers(token):
    return {"Authorization": f"Bearer {token}"}


async def test_register_login_and_me(client):
    register = await _register(
        client, "phase6-owner@example.com", full_name="Phase Six"
    )
    assert register.status_code == 200, register.text
    body = register.json()
    assert body["access_token"]
    assert body["user"]["email"] == "phase6-owner@example.com"

    me = await client.get("/api/auth/me", headers=_headers(body["access_token"]))
    assert me.status_code == 200, me.text
    assert me.json()["email"] == "phase6-owner@example.com"

    login = await client.post(
        "/api/auth/login",
        json={"email": "phase6-owner@example.com", "password": "strongpass123"},
    )
    assert login.status_code == 200, login.text
    assert login.json()["access_token"]

    wrong = await client.post(
        "/api/auth/login",
        json={"email": "phase6-owner@example.com", "password": "wrongpass123"},
    )
    assert wrong.status_code == 401


async def test_duplicate_registration_rejected(client):
    assert (await _register(client, "dup@example.com")).status_code == 200
    duplicate = await _register(client, "dup@example.com")
    assert duplicate.status_code == 400


async def test_organisation_creation_and_tenant_isolation(client):
    owner = (await _register(client, "org-owner@example.com")).json()
    other = (await _register(client, "org-other@example.com")).json()
    owner_headers = _headers(owner["access_token"])
    other_headers = _headers(other["access_token"])

    created = await client.post(
        "/api/organizations",
        headers=owner_headers,
        json={"name": "Phase6 Org", "description": "regression"},
    )
    assert created.status_code == 200, created.text
    org = created.json()
    assert org["member_count"] == 1

    owner_list = (
        await client.get("/api/organizations", headers=owner_headers)
    ).json()
    other_list = (
        await client.get("/api/organizations", headers=other_headers)
    ).json()
    assert [o["id"] for o in owner_list] == [org["id"]]
    assert other_list == []

    # Cross-tenant reads and invitations are rejected.
    assert (
        await client.get(
            f"/api/organizations/{org['id']}", headers=other_headers
        )
    ).status_code == 403
    assert (
        await client.get(
            f"/api/organizations/{org['id']}/members", headers=other_headers
        )
    ).status_code == 403
    assert (
        await client.post(
            f"/api/organizations/{org['id']}/invitations",
            headers=other_headers,
            json={"email": "someone@example.com", "role": "member"},
        )
    ).status_code == 403

    # The owner may list their own members.
    members = await client.get(
        f"/api/organizations/{org['id']}/members", headers=owner_headers
    )
    assert members.status_code == 200, members.text
    assert len(members.json()) == 1


async def test_self_invitation_rejected(client):
    owner = (await _register(client, "self-invite@example.com")).json()
    headers = _headers(owner["access_token"])
    org = (
        await client.post(
            "/api/organizations",
            headers=headers,
            json={"name": "Self Invite Org"},
        )
    ).json()

    response = await client.post(
        f"/api/organizations/{org['id']}/invitations",
        headers=headers,
        json={"email": "self-invite@example.com", "role": "member"},
    )
    assert response.status_code == 400
    assert "themselves" in response.text.lower()
