"""Phase 7 acceptance evidence: real end-to-end guardrails pipeline.

Run inside the backend image against a migrated database:

    DATABASE_URL=... EMBEDDING_PROVIDER=fake python scripts/phase7_verify.py

It prints the exact published policy version ID, version number and checksum
that the guardrails pipeline resolved and recorded in the immutable-ish audit
snapshot for the Maya Friday billing scenario.
"""

import asyncio
import hashlib
import json
import uuid

from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from app.core.security import generate_jwt_token
from app.database import AsyncSessionLocal
from app.guardrails.intent import extract_intent
from app.guardrails.policy_matcher import build_policy_query
from app.knowledge.embeddings import FakeEmbeddingProvider
from app.main import app
from app.models import (
    GuardrailAuditLog,
    KnowledgeChunk,
    KnowledgeDocument,
    Organization,
    OrganizationMember,
    User,
)
from app.policy_resolver import resolve_policies


MESSAGE = "Can I deploy my billing fix to production this Friday?"
CONTENT = (
    "Production release policy: Friday production deployments require "
    "on-call engineer approval. Code review approved. Automated tests pass."
)


async def main() -> int:
    async with AsyncSessionLocal() as session:
        platform_admin = User(
            id=uuid.uuid4(),
            email="platform@verify.example",
            hashed_password="not-used",
            is_active=True,
            is_superuser=True,
        )
        owner = User(
            id=uuid.uuid4(),
            email="maya@verify.example",
            hashed_password="not-used",
            is_active=True,
            is_superuser=False,
        )
        session.add_all([platform_admin, owner])
        await session.flush()

        org = Organization(
            id=uuid.uuid4(), name="Northwind Verify", creator_id=owner.id
        )
        session.add(org)
        await session.flush()
        session.add(
            OrganizationMember(
                organization_id=org.id,
                user_id=owner.id,
                role="creator",
                status="active",
            )
        )
        await session.commit()

        platform_headers = {
            "Authorization": f"Bearer {generate_jwt_token(str(platform_admin.id))}"
        }
        owner_headers = {
            "Authorization": f"Bearer {generate_jwt_token(str(owner.id))}"
        }
        org_id = str(org.id)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://verify") as client:
        policy_response = await client.post(
            "/api/policies",
            headers=platform_headers,
            json={
                "name": "Production Release Policy",
                "policy_key": "NW-ENG-001",
                "scope": "platform",
            },
        )
        assert policy_response.status_code == 200, policy_response.text
        policy = policy_response.json()

        version_response = await client.post(
            f"/api/policies/{policy['id']}/versions",
            headers=platform_headers,
            json={
                "version_number": 1,
                "content": CONTENT,
                "severity": "critical",
                "enforcement_mode": "enforce",
                "structured_rules": {"mode": "enforce"},
            },
        )
        assert version_response.status_code == 200, version_response.text
        version = version_response.json()

        publish_response = await client.post(
            f"/api/policies/{policy['id']}/publish",
            headers=platform_headers,
            json={"version_number": 1},
        )
        assert publish_response.status_code == 200, publish_response.text

        # Index a real knowledge chunk for the exact retrieval query.
        query_text = build_policy_query(extract_intent(MESSAGE), MESSAGE)
        provider = FakeEmbeddingProvider(dimensions=1536)
        embedding = await provider.embed_query(query_text)

        async with AsyncSessionLocal() as session:
            document = KnowledgeDocument(
                id=uuid.uuid4(),
                policy_id="NW-ENG-001",
                title="Production Release Policy",
                department="Engineering",
                priority="critical",
                version=1,
                source_path="/policies/release.md",
                content=CONTENT,
                checksum=hashlib.sha256(CONTENT.encode()).hexdigest(),
                custom_metadata={},
                organization_id=uuid.UUID(org_id),
            )
            session.add(document)
            await session.flush()
            session.add(
                KnowledgeChunk(
                    id=uuid.uuid4(),
                    document_id=document.id,
                    chunk_index=0,
                    content=CONTENT,
                    embedding=embedding,
                    organization_id=uuid.UUID(org_id),
                )
            )
            await session.commit()

        evaluation = await client.post(
            "/api/guardrails/evaluate",
            headers=owner_headers,
            json={"message": MESSAGE, "actor": "maya"},
        )
        assert evaluation.status_code == 200, evaluation.text
        body = evaluation.json()

        async with AsyncSessionLocal() as session:
            log = (
                await session.execute(
                    select(GuardrailAuditLog).where(
                        GuardrailAuditLog.request_id
                        == uuid.UUID(body["request_id"])
                    )
                )
            ).scalar_one()
            resolution = await resolve_policies(
                session, organization_id=org_id
            )

    snapshot = log.policy_version_snapshot or []
    entry = next(
        (item for item in snapshot if item["version_id"] == version["id"]), None
    )

    evidence = {
        "message": MESSAGE,
        "decision": body["decision"],
        "reason_codes": [reason["code"] for reason in body["reasons"]],
        "request_id": body["request_id"],
        "tenant_organization_id": org_id,
        "policy_id": policy["id"],
        "policy_key": policy["policy_key"],
        "published_version_id": version["id"],
        "published_version_number": version["version_number"],
        "published_checksum": version["checksum"],
        "audit_snapshot_version_id": entry["version_id"] if entry else None,
        "audit_snapshot_checksum": entry["checksum"] if entry else None,
        "audit_snapshot_matches_published": bool(
            entry
            and entry["checksum"] == version["checksum"]
            and entry["version_id"] == version["id"]
        ),
        "resolved_policy_version_ids": [
            item["version_id"] for item in resolution["policy_versions"]
        ],
        "resolved_checksums": [
            item["checksum"] for item in resolution["policy_versions"]
        ],
    }
    print(json.dumps(evidence, indent=2))

    ok = (
        body["decision"] == "requires_approval"
        and evidence["audit_snapshot_matches_published"]
        and "FRIDAY_ON_CALL_APPROVAL_REQUIRED" in evidence["reason_codes"]
        and "SENSITIVE_SERVICE_ADDITIONAL_REVIEW" in evidence["reason_codes"]
    )
    print("PHASE7_PIPELINE:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
