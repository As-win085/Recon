"""Policy resolution engine for Recon.

Resolves applicable policies in the hierarchy:
1. Platform mandatory policies
2. Organisation policies
3. Workspace policies
4. Repository policies

Only published policy versions govern decisions. Platform mandatory policies
are authoritative: an organisation/workspace/repository policy that reuses a
platform ``policy_key`` cannot weaken the platform constraint.
Never trust arbitrary tenant identifiers supplied in the request body.
"""

import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Policy, PolicyVersion, PolicyException
from app.models.user import User
from app.core.dependencies import get_organization_context

_SEVERITY_RANK = {
    "info": 0,
    "low": 1,
    "medium": 2,
    "high": 3,
    "critical": 4,
}


def _as_uuid(value: str | None) -> uuid.UUID | None:
    if value is None:
        return None
    try:
        return uuid.UUID(str(value))
    except (ValueError, TypeError):
        return None


def _version_dict(policy: Policy, version: PolicyVersion) -> dict:
    return {
        "policy_id": str(policy.id),
        "policy_key": policy.policy_key,
        "scope": policy.scope,
        "version_id": str(version.id),
        "version_number": version.version_number,
        "checksum": version.checksum,
        "severity": version.severity,
        "enforcement_mode": version.enforcement_mode,
        "content": version.content,
        "structured_rules": version.structured_rules or {},
    }


async def resolve_policies(
    session: AsyncSession,
    organization_id: str | None = None,
    workspace_id: str | None = None,
    repository_id: str | None = None,
    user: User | None = None,
) -> dict:
    """Resolve applicable published policy versions for a request context."""
    if organization_id is None and user is not None:
        org_context = await get_organization_context(
            current_user=user,
            session=session,
        )
        organization_id = org_context.get("organization_id")

    organization_uuid = _as_uuid(organization_id)
    workspace_uuid = _as_uuid(workspace_id)
    repository_uuid = _as_uuid(repository_id)

    resolved = {
        "organization_id": organization_id,
        "workspace_id": workspace_id,
        "repository_id": repository_id,
        "policies": [],
        "policy_versions": [],
        "mandatory_constraints": [],
        "exceptions_applied": [],
        "conflicts": [],
        "resolution_status": "resolved",
    }

    # 1. Platform mandatory policies (authoritative)
    platform_stmt = select(Policy, PolicyVersion).join(
        PolicyVersion, PolicyVersion.policy_id == Policy.id
    ).where(
        Policy.scope == "platform",
        PolicyVersion.status == "published",
        PolicyVersion.checksum.isnot(None),
    )
    platform_pairs = (await session.execute(platform_stmt)).all()

    platform_by_key: dict[str, tuple[Policy, PolicyVersion]] = {}
    for policy, version in platform_pairs:
        platform_by_key[policy.policy_key] = (policy, version)
        resolved["mandatory_constraints"].append(_version_dict(policy, version))

    # Platform mandatory versions are resolved policy versions too; keep them
    # in the authoritative set so consumers inspecting policy_versions see them.
    resolved["policy_versions"] = list(resolved["mandatory_constraints"])
    effective: list[dict] = list(resolved["mandatory_constraints"])

    def _add_scope_pair(policy: Policy, version: PolicyVersion) -> None:
        platform_pair = platform_by_key.get(policy.policy_key)
        if platform_pair is not None:
            platform_severity = _SEVERITY_RANK.get(
                (platform_pair[1].severity or "").lower(), 0
            )
            candidate_severity = _SEVERITY_RANK.get(
                (version.severity or "").lower(), 0
            )
            resolved["conflicts"].append(
                {
                    "policy_key": policy.policy_key,
                    "platform_version_id": str(platform_pair[1].id),
                    "candidate_version_id": str(version.id),
                    "reason": "platform policy key is authoritative",
                }
            )
            # Platform remains authoritative regardless; never let a more
            # permissive candidate weaken a stricter platform constraint.
            if candidate_severity < platform_severity:
                return
        resolved["policies"].append(str(policy.id))
        entry = _version_dict(policy, version)
        resolved["policy_versions"].append(entry)
        effective.append(entry)

    # 2. Organisation policies
    if organization_uuid:
        org_stmt = select(Policy, PolicyVersion).join(
            PolicyVersion, PolicyVersion.policy_id == Policy.id
        ).where(
            Policy.scope == "organisation",
            Policy.organization_id == organization_uuid,
            PolicyVersion.status == "published",
            PolicyVersion.checksum.isnot(None),
        )
        for policy, version in (await session.execute(org_stmt)).all():
            _add_scope_pair(policy, version)

    # 3. Workspace policies
    if workspace_uuid:
        ws_stmt = select(Policy, PolicyVersion).join(
            PolicyVersion, PolicyVersion.policy_id == Policy.id
        ).where(
            Policy.scope == "workspace",
            Policy.workspace_id == workspace_uuid,
            PolicyVersion.status == "published",
            PolicyVersion.checksum.isnot(None),
        )
        for policy, version in (await session.execute(ws_stmt)).all():
            _add_scope_pair(policy, version)

    # 4. Repository policies
    if repository_uuid:
        repo_stmt = select(Policy, PolicyVersion).join(
            PolicyVersion, PolicyVersion.policy_id == Policy.id
        ).where(
            Policy.scope == "repository",
            Policy.repository_id == repository_uuid,
            PolicyVersion.status == "published",
            PolicyVersion.checksum.isnot(None),
        )
        for policy, version in (await session.execute(repo_stmt)).all():
            _add_scope_pair(policy, version)

    # 5. Approved, non-expired exceptions.
    if organization_uuid:
        now = datetime.now(timezone.utc)
        exc_stmt = select(PolicyException, Policy).join(
            Policy, PolicyException.policy_id == Policy.id
        ).where(
            PolicyException.organization_id == organization_uuid,
            PolicyException.status == "approved",
        )
        for exc, exc_policy in (await session.execute(exc_stmt)).all():
            if exc.expires_at is not None and exc.expires_at <= now:
                continue
            if exc_policy.scope == "platform":
                # Platform exceptions are only honoured when created through the
                # platform workflow; they never override mandatory constraints
                # in organisation resolution.
                continue
            resolved["exceptions_applied"].append(
                {
                    "exception_id": str(exc.id),
                    "policy_id": str(exc.policy_id),
                    "policy_version_id": str(exc.policy_version_id)
                    if exc.policy_version_id
                    else None,
                    "reason": exc.reason,
                    "applied_scope": (
                        "organisation"
                        if exc.organization_id
                        else "workspace"
                        if exc.workspace_id
                        else "repository"
                    ),
                }
            )

    resolved["effective_policy_versions"] = effective
    return resolved
