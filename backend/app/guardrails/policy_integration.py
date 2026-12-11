"""Policy integration with the Guardrails Engine.

Thin coordination layer: resolves the tenant policy set, runs the single
existing deterministic evaluator (which records the policy version snapshot
in the audit log), and returns both the evaluation and the resolution.
"""

from sqlalchemy.ext.asyncio import AsyncSession

from app.policy_resolver import resolve_policies
from app.guardrails.evaluator import evaluate_request


async def evaluate_with_policy_resolution(
    session: AsyncSession,
    message: str,
    actor: str,
    organization_id: str | None = None,
    workspace_id: str | None = None,
    repository_id: str | None = None,
) -> dict:
    """Evaluate a request and expose the resolved policy version snapshot."""
    resolution = await resolve_policies(
        session=session,
        organization_id=organization_id,
        workspace_id=workspace_id,
        repository_id=repository_id,
    )

    evaluation = await evaluate_request(
        session=session,
        message=message,
        actor=actor,
        organization_id=organization_id,
        workspace_id=workspace_id,
        repository_id=repository_id,
    )

    return {
        "evaluation": evaluation,
        "policy_resolution": resolution,
        "resolved_policies": resolution.get("effective_policy_versions", []),
    }
