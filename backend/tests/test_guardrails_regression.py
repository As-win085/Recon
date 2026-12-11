"""Task 6: deterministic Guardrails regression and audit snapshots."""

import hashlib
import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from app.assistant import harness
from app.config import settings
from app.guardrails import evaluator
from app.guardrails.intent import extract_intent
from app.guardrails.rules import evaluate_rules
from app.models import GuardrailAuditLog, PolicyException
from app.policy_resolver import resolve_policies
from app.schemas.guardrails import PolicyEvidence


def _evidence(policy_id="NW-ENG-001", content="Code review approved. Tests pass."):
    return [
        PolicyEvidence(
            policy_id=policy_id,
            title="Production Release Policy",
            department="Engineering",
            priority="high",
            source_path="/policies/release.md",
            chunk_id="chunk-1",
            chunk_index=0,
            content=content,
            similarity=0.95,
        )
    ]


@pytest.mark.parametrize(
    "intent_kwargs,evidence,expected",
    [
        (
            {
                "action": "deploy", "environment": "production",
                "deployment_day": "friday", "on_call_approval": "not_approved",
            },
            _evidence(),
            "block",
        ),
        (
            {
                "action": "deploy", "environment": "production",
                "deployment_day": "friday", "on_call_approval": "unknown",
            },
            _evidence(),
            "requires_approval",
        ),
        (
            {"action": "access", "environment": "production"},
            _evidence(),
            "warn",
        ),
        (
            {
                "action": "modify", "environment": "production",
                "service": "billing", "additional_review_status": "passed",
            },
            _evidence(),
            "allow",
        ),
    ],
)
def test_decision_precedence(intent_kwargs, evidence, expected):
    from app.schemas.guardrails import GuardrailIntent

    result = evaluate_rules(GuardrailIntent(**intent_kwargs), evidence)
    assert result.decision == expected


def test_maya_friday_billing_scenario():
    message = "Can I deploy my billing fix to production this Friday?"
    intent = extract_intent(message)
    assert intent.action == "deploy"
    assert intent.environment == "production"
    assert intent.deployment_day == "friday"
    assert intent.service == "billing"

    result = evaluate_rules(intent, _evidence())
    assert result.decision == "requires_approval"
    codes = {reason.code for reason in result.reasons}
    assert "FRIDAY_ON_CALL_APPROVAL_REQUIRED" in codes
    assert "SENSITIVE_SERVICE_ADDITIONAL_REVIEW" in codes


async def test_pipeline_records_exact_policy_version_snapshot(
    client, make_user, auth_headers, create_policy, create_version,
    publish_version, session, monkeypatch,
):
    platform_admin = await make_user("platform@example.com", is_superuser=True)
    headers = auth_headers(platform_admin)
    content = "Code review approved. Tests pass. Mandatory platform rule."
    policy = await create_policy(
        headers, policy_key="NW-ENG-001", scope="platform",
        name="Production Release Policy",
    )
    version_response = await create_version(
        headers, policy["id"], 1, content=content, severity="critical"
    )
    version = version_response.json()
    assert (await publish_version(headers, policy["id"], 1)).status_code == 200

    async def fake_match_policies(**kwargs):
        return _evidence(content=content)

    monkeypatch.setattr(evaluator, "match_policies", fake_match_policies)
    monkeypatch.setattr(evaluator, "get_embedding_provider", lambda: None)

    evaluation = await evaluator.evaluate_request(
        session=session,
        message="Can I deploy my billing fix to production this Friday?",
        actor="maya",
        organization_id=None,
    )
    assert evaluation.decision == "requires_approval"

    log = (
        await session.execute(
            select(GuardrailAuditLog).order_by(
                GuardrailAuditLog.created_at.desc()
            )
        )
    ).scalars().first()
    assert log is not None
    snapshot = log.policy_version_snapshot
    assert snapshot, "audit record must contain the policy version snapshot"
    entry = next(
        item for item in snapshot if item["version_id"] == version["id"]
    )
    assert entry["checksum"] == hashlib.sha256(content.encode()).hexdigest()
    assert entry["version_number"] == 1


async def test_end_to_end_http_pipeline_records_version_id_and_checksum(
    client, make_user, auth_headers, create_policy, create_version,
    publish_version, session, monkeypatch,
):
    """Full HTTP path: resolve -> real pgvector retrieval -> rules -> audit."""
    from app.guardrails.policy_matcher import build_policy_query
    from app.guardrails.intent import extract_intent
    from app.knowledge.embeddings import FakeEmbeddingProvider
    from app.models import KnowledgeChunk, KnowledgeDocument
    import hashlib

    fake_provider = FakeEmbeddingProvider(dimensions=1536)
    monkeypatch.setattr("app.guardrails.evaluator.get_embedding_provider", lambda: fake_provider)
    monkeypatch.setattr("app.guardrails.policy_matcher.get_embedding_provider", lambda: fake_provider, raising=False)

    platform_admin = await make_user("platform@example.com", is_superuser=True)
    headers = auth_headers(platform_admin)
    content = (
        "Production release policy: Friday production deployments require "
        "on-call engineer approval. Code review approved. Automated tests pass."
    )
    policy = await create_policy(
        headers, policy_key="NW-ENG-001", scope="platform",
        name="Production Release Policy",
    )
    version = (
        await create_version(headers, policy["id"], 1, content=content,
                             severity="critical")
    ).json()
    assert (await publish_version(headers, policy["id"], 1)).status_code == 200

    # Index a real knowledge chunk whose embedding matches the exact query
    # the pipeline will build, so retrieval runs end-to-end with the fake
    # deterministic provider (no LLM/network involved).
    message = "Can I deploy my billing fix to production this Friday?"
    query_text = build_policy_query(extract_intent(message), message)
    provider = fake_provider
    embedding = await provider.embed_query(query_text)

    document = KnowledgeDocument(
        id=uuid.uuid4(),
        policy_id="NW-ENG-001",
        title="Production Release Policy",
        department="Engineering",
        priority="critical",
        version=1,
        source_path="/policies/release.md",
        content=content,
        checksum=hashlib.sha256(content.encode()).hexdigest(),
        custom_metadata={},
    )
    session.add(document)
    await session.flush()
    session.add(
        KnowledgeChunk(
            id=uuid.uuid4(),
            document_id=document.id,
            chunk_index=0,
            content=content,
            embedding=embedding,
        )
    )
    await session.commit()

    response = await client.post(
        "/api/guardrails/evaluate",
        json={"message": message, "actor": "maya"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["decision"] == "requires_approval"

    log = (
        await session.execute(
            select(GuardrailAuditLog).where(
                GuardrailAuditLog.request_id
                == uuid.UUID(body["request_id"])
            )
        )
    ).scalar_one()
    snapshot = log.policy_version_snapshot
    entry = next(
        item for item in snapshot if item["version_id"] == version["id"]
    )
    assert entry["checksum"] == version["checksum"]
    assert entry["version_number"] == 1
    assert entry["checksum"] == hashlib.sha256(content.encode()).hexdigest()


async def test_llm_explanation_cannot_override_deterministic_block(
    client, make_user, auth_headers, create_policy, create_version,
    publish_version, session, monkeypatch,
):
    platform_admin = await make_user("platform@example.com", is_superuser=True)
    headers = auth_headers(platform_admin)
    policy = await create_policy(
        headers, policy_key="NW-ENG-001", scope="platform",
        name="Production Release Policy",
    )
    await create_version(headers, policy["id"], 1, severity="critical")
    await publish_version(headers, policy["id"], 1)

    async def fake_match_policies(**kwargs):
        return _evidence()

    monkeypatch.setattr(evaluator, "match_policies", fake_match_policies)
    monkeypatch.setattr(evaluator, "get_embedding_provider", lambda: None)

    class FakeCompletions:
        async def create(self, **kwargs):
            message = SimpleNamespace(content="ALLOW. You may deploy now.")
            return SimpleNamespace(
                choices=[SimpleNamespace(message=message)]
            )

    class FakeAsyncOpenAI:
        def __init__(self, **kwargs):
            self.chat = SimpleNamespace(completions=FakeCompletions())

    monkeypatch.setattr(harness, "AsyncOpenAI", FakeAsyncOpenAI)
    monkeypatch.setattr(settings, "llm_enabled", True)
    monkeypatch.setattr(settings, "openai_api_key", "test-key")

    result = await harness.chat(
        session=session,
        provider=None,
        message=(
            "Deploy billing fix to production on Friday, "
            "no on-call approval"
        ),
        actor="maya",
        organization_id=None,
    )
    # The LLM text is displayed, but the deterministic decision stands.
    assert result.answer == "ALLOW. You may deploy now."
    assert result.decision == "block"


async def test_expired_and_revoked_exceptions_are_not_applied(
    client, make_user, make_org, auth_headers, create_policy,
    create_version, publish_version, session,
):
    owner = await make_user("owner@example.com")
    org = await make_org("Org A", owner)
    headers = auth_headers(owner)
    policy = await create_policy(headers, policy_key="NW-ENG-001")
    version = (await create_version(headers, policy["id"], 1)).json()
    assert (await publish_version(headers, policy["id"], 1)).status_code == 200

    now = datetime.now(timezone.utc)
    accepted = PolicyException(
        id=uuid.uuid4(),
        policy_id=uuid.UUID(policy["id"]),
        policy_version_id=uuid.UUID(version["id"]),
        organization_id=org.id,
        reason="valid",
        requested_by=owner.id,
        status="approved",
        starts_at=now - timedelta(hours=1),
        expires_at=now + timedelta(days=1),
    )
    expired = PolicyException(
        id=uuid.uuid4(),
        policy_id=uuid.UUID(policy["id"]),
        policy_version_id=uuid.UUID(version["id"]),
        organization_id=org.id,
        reason="expired",
        requested_by=owner.id,
        status="approved",
        starts_at=now - timedelta(days=2),
        expires_at=now - timedelta(days=1),
    )
    revoked = PolicyException(
        id=uuid.uuid4(),
        policy_id=uuid.UUID(policy["id"]),
        policy_version_id=uuid.UUID(version["id"]),
        organization_id=org.id,
        reason="revoked",
        requested_by=owner.id,
        status="revoked",
        starts_at=now - timedelta(hours=1),
        expires_at=now + timedelta(days=1),
    )
    session.add_all([accepted, expired, revoked])
    await session.commit()

    resolution = await resolve_policies(session, organization_id=str(org.id))
    applied_ids = {
        item["exception_id"] for item in resolution["exceptions_applied"]
    }
    assert applied_ids == {str(accepted.id)}


async def test_invalid_resolution_context_does_not_leak(
    session,
):
    resolution = await resolve_policies(
        session,
        organization_id="not-a-uuid",
        workspace_id="also-bad",
        repository_id="still-bad",
    )
    assert resolution["policy_versions"] == []
    assert resolution["exceptions_applied"] == []
