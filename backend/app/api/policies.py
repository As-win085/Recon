"""Phase 7 — Organisation-specific policy management API.

Security model
--------------
* Platform-scoped policies are governed by a distinct platform-level
  permission (``User.is_superuser``). No organisation role grants it.
* Organisation/workspace/repository resources are only accessible to active
  members of the owning organisation.
* Policy lifecycle changes require an organisation administrator role
  (``creator`` / ``owner`` / ``admin``).
* Published versions are immutable; editing a policy creates a new draft.
* Every lifecycle/exception decision is written to the policy audit trail.
"""

import hashlib
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, update, and_, or_, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.schemas.policy import (
    PolicyCreate,
    PolicyUpdate,
    PolicyRead,
    PolicyVersionCreate,
    PolicyVersionRead,
    PolicyPublishRequest,
    PolicyAssignmentCreate,
    PolicyAssignmentRead,
    PolicyExceptionCreate,
    PolicyExceptionRead,
)
from app.models import (
    Policy,
    PolicyVersion,
    PolicyAssignment,
    PolicyException,
    PolicyActionAudit,
    Workspace,
    Repository,
    User,
    OrganizationMember,
)
from app.core.dependencies import get_current_user, get_organization_context


router = APIRouter(prefix="/api/policies", tags=["Policies"])

ADMIN_ROLES = {"creator", "owner", "admin"}
VALID_POLICY_STATUSES = {"draft", "published", "superseded", "archived"}


# ── helpers ───────────────────────────────────────────────────────────────────

def _as_uuid(value: str, label: str) -> uuid.UUID:
    try:
        return uuid.UUID(str(value))
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid {label} format",
        ) from None


def _require_platform_admin(user: User) -> None:
    if not bool(getattr(user, "is_superuser", False)):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Platform administrator permission required",
        )


async def _actor_org_id(
    session: AsyncSession, user: User
) -> Optional[uuid.UUID]:
    ctx = await get_organization_context(current_user=user, session=session)
    value = ctx.get("organization_id")
    if not value:
        return None
    try:
        return uuid.UUID(str(value))
    except (ValueError, TypeError):
        return None


async def _membership(
    session: AsyncSession, user: User, org_id: Optional[uuid.UUID]
) -> Optional[OrganizationMember]:
    if not org_id:
        return None
    result = await session.execute(
        select(OrganizationMember).where(
            OrganizationMember.organization_id == org_id,
            OrganizationMember.user_id == user.id,
            OrganizationMember.status == "active",
        )
    )
    return result.scalar_one_or_none()


async def _require_membership(
    session: AsyncSession, user: User, org_id: Optional[uuid.UUID]
) -> OrganizationMember:
    membership = await _membership(session, user, org_id)
    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not a member of this organisation",
        )
    return membership


async def _require_admin_membership(
    session: AsyncSession, user: User, org_id: Optional[uuid.UUID]
) -> OrganizationMember:
    membership = await _require_membership(session, user, org_id)
    if (membership.role or "").lower() not in ADMIN_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Organisation administrator role required",
        )
    return membership


async def _org_id_for_workspace(
    session: AsyncSession, workspace_id: Optional[uuid.UUID]
) -> Optional[uuid.UUID]:
    if not workspace_id:
        return None
    workspace = await session.get(Workspace, workspace_id)
    return workspace.organization_id if workspace else None


async def _org_id_for_repository(
    session: AsyncSession, repository_id: Optional[uuid.UUID]
) -> Optional[uuid.UUID]:
    if not repository_id:
        return None
    repository = await session.get(Repository, repository_id)
    if repository is None:
        return None
    workspace = await session.get(Workspace, repository.workspace_id)
    return workspace.organization_id if workspace else None


async def _policy_org_id(
    session: AsyncSession, policy: Policy
) -> Optional[uuid.UUID]:
    if policy.organization_id:
        return policy.organization_id
    if policy.workspace_id:
        return await _org_id_for_workspace(session, policy.workspace_id)
    if policy.repository_id:
        return await _org_id_for_repository(session, policy.repository_id)
    return None


async def _require_policy_read(
    session: AsyncSession, user: User, policy: Policy
) -> None:
    """Any authenticated user may read platform metadata; org resources
    require active membership of the owning organisation."""
    if policy.scope == "platform":
        return
    org_id = await _policy_org_id(session, policy)
    await _require_membership(session, user, org_id)


async def _require_policy_manage(
    session: AsyncSession, user: User, policy: Policy
) -> None:
    if policy.scope == "platform":
        _require_platform_admin(user)
        return
    org_id = await _policy_org_id(session, policy)
    await _require_admin_membership(session, user, org_id)


async def _audit(
    session: AsyncSession,
    *,
    policy: Policy,
    action: str,
    actor: User,
    exception_id: Optional[uuid.UUID] = None,
    organization_id: Optional[uuid.UUID] = None,
    details: Optional[dict] = None,
) -> None:
    session.add(
        PolicyActionAudit(
            policy_id=policy.id,
            exception_id=exception_id,
            action=action,
            actor_id=actor.id,
            organization_id=organization_id,
            details=details or {},
        )
    )


def _version_read(version: PolicyVersion) -> PolicyVersionRead:
    return PolicyVersionRead(
        id=str(version.id),
        policy_id=str(version.policy_id),
        version_number=version.version_number,
        content=version.content,
        structured_rules=version.structured_rules or {},
        severity=version.severity,
        enforcement_mode=version.enforcement_mode,
        checksum=version.checksum,
        status=version.status,
        published_by=str(version.published_by) if version.published_by else None,
        published_at=version.published_at,
        created_at=version.created_at,
    )


def _policy_read(policy: Policy) -> PolicyRead:
    return PolicyRead(
        id=str(policy.id),
        name=policy.name,
        description=policy.description,
        policy_key=policy.policy_key,
        scope=policy.scope,
        organization_id=str(policy.organization_id) if policy.organization_id else None,
        workspace_id=str(policy.workspace_id) if policy.workspace_id else None,
        repository_id=str(policy.repository_id) if policy.repository_id else None,
        status=policy.status,
        created_at=policy.created_at,
        updated_at=policy.updated_at,
    )


def _exception_read(exception: PolicyException) -> PolicyExceptionRead:
    return PolicyExceptionRead(
        id=str(exception.id),
        policy_id=str(exception.policy_id),
        policy_version_id=str(exception.policy_version_id) if exception.policy_version_id else None,
        organization_id=str(exception.organization_id) if exception.organization_id else None,
        workspace_id=str(exception.workspace_id) if exception.workspace_id else None,
        repository_id=str(exception.repository_id) if exception.repository_id else None,
        reason=exception.reason,
        requested_by=str(exception.requested_by) if exception.requested_by else None,
        approved_by=str(exception.approved_by) if exception.approved_by else None,
        status=exception.status,
        starts_at=exception.starts_at,
        expires_at=exception.expires_at,
        created_at=exception.created_at,
    )


async def _load_policy(session: AsyncSession, policy_id: str) -> Policy:
    policy = await session.get(Policy, _as_uuid(policy_id, "policy_id"))
    if policy is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Policy not found",
        )
    return policy


async def _next_version_number(session: AsyncSession, policy_id: uuid.UUID) -> int:
    result = await session.execute(
        select(func.max(PolicyVersion.version_number)).where(
            PolicyVersion.policy_id == policy_id
        )
    )
    current_max = result.scalar_one_or_none() or 0
    return int(current_max) + 1


# ── Policy CRUD ───────────────────────────────────────────────────────────────

@router.post("", response_model=PolicyRead, summary="Create a new policy")
async def create_policy(
    request: PolicyCreate,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PolicyRead:
    """Create a new policy.

    Platform policies require the platform administrator permission.
    Organisation/workspace/repository policies require organisation
    administrator membership.
    """
    if request.scope == "platform":
        _require_platform_admin(current_user)
        organization_id = None
    elif request.scope == "organisation":
        organization_id = (
            _as_uuid(request.organization_id, "organization_id")
            if request.organization_id
            else await _actor_org_id(session, current_user)
        )
        await _require_admin_membership(session, current_user, organization_id)
    elif request.scope == "workspace":
        workspace_id = _as_uuid(request.workspace_id, "workspace_id") if request.workspace_id else None
        organization_id = await _org_id_for_workspace(session, workspace_id)
        await _require_admin_membership(session, current_user, organization_id)
    elif request.scope == "repository":
        repository_id = _as_uuid(request.repository_id, "repository_id") if request.repository_id else None
        organization_id = await _org_id_for_repository(session, repository_id)
        await _require_admin_membership(session, current_user, organization_id)
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="scope must be one of: platform, organisation, workspace, repository",
        )

    policy = Policy(
        name=request.name,
        description=request.description,
        policy_key=request.policy_key,
        scope=request.scope,
        organization_id=organization_id if request.scope != "platform" else None,
        workspace_id=_as_uuid(request.workspace_id, "workspace_id") if request.scope == "workspace" else None,
        repository_id=_as_uuid(request.repository_id, "repository_id") if request.scope == "repository" else None,
        status="draft",
        created_by=current_user.id,
    )
    session.add(policy)
    try:
        await session.flush()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A policy with this key already exists",
        ) from None

    await _audit(
        session,
        policy=policy,
        action="policy_created",
        actor=current_user,
        organization_id=policy.organization_id,
        details={"scope": policy.scope, "policy_key": policy.policy_key},
    )
    await session.commit()
    await session.refresh(policy)
    return _policy_read(policy)


@router.get("", response_model=list[PolicyRead], summary="List policies")
async def list_policies(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[PolicyRead]:
    """List policies visible to the caller (platform + own organisation)."""
    if current_user.is_superuser:
        query = select(Policy)
    else:
        memberships = select(OrganizationMember.organization_id).where(
            OrganizationMember.user_id == current_user.id,
            OrganizationMember.status == "active",
        )
        query = select(Policy).where(
            or_(
                Policy.scope == "platform",
                and_(
                    Policy.scope.in_(["organisation", "workspace", "repository"]),
                    Policy.organization_id.in_(memberships),
                ),
            )
        )
    result = await session.execute(query.order_by(Policy.created_at.desc()))
    return [_policy_read(p) for p in result.scalars().all()]


@router.get("/{policy_id}", response_model=PolicyRead, summary="Retrieve a policy")
async def get_policy(
    policy_id: str,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PolicyRead:
    policy = await _load_policy(session, policy_id)
    await _require_policy_read(session, current_user, policy)
    return _policy_read(policy)


@router.patch(
    "/{policy_id}",
    response_model=PolicyRead,
    summary="Edit a policy (published content becomes a new draft)",
)
async def edit_policy(
    policy_id: str,
    request: PolicyUpdate,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PolicyRead:
    """Edit policy metadata and/or content.

    Published versions are immutable. When ``content`` is supplied, a new
    **draft** version is created with the next version number. The currently
    published version stays active until the new draft is explicitly published.
    """
    policy = await _load_policy(session, policy_id)
    await _require_policy_manage(session, current_user, policy)

    if request.status is not None:
        if request.status not in VALID_POLICY_STATUSES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid policy status",
            )

    changed_fields: dict = {}
    if request.name is not None:
        policy.name = request.name
        changed_fields["name"] = request.name
    if request.description is not None:
        policy.description = request.description
        changed_fields["description"] = request.description
    if request.status is not None:
        policy.status = request.status
        changed_fields["status"] = request.status

    new_version: Optional[PolicyVersion] = None
    if request.content is not None:
        next_number = await _next_version_number(session, policy.id)
        checksum = hashlib.sha256(request.content.encode()).hexdigest()[:64]
        new_version = PolicyVersion(
            policy_id=policy.id,
            version_number=next_number,
            content=request.content,
            structured_rules=request.structured_rules or {},
            severity=request.severity,
            enforcement_mode=request.enforcement_mode,
            checksum=checksum,
            status="draft",
        )
        session.add(new_version)
        changed_fields["new_draft_version"] = next_number

        # Ensure a draft exists at the policy level; published stays active.
        if policy.status == "published":
            policy.status = "draft"
            changed_fields["status"] = "draft"

    try:
        await session.flush()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A draft with this version number already exists",
        ) from None

    await _audit(
        session,
        policy=policy,
        action="policy_edited",
        actor=current_user,
        organization_id=policy.organization_id,
        details=changed_fields,
    )
    await session.commit()
    await session.refresh(policy)
    return _policy_read(policy)


# ── Policy Version management ─────────────────────────────────────────────────

@router.post(
    "/{policy_id}/versions",
    response_model=PolicyVersionRead,
    summary="Create a new policy version (draft)",
)
async def create_policy_version(
    policy_id: str,
    request: PolicyVersionCreate,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PolicyVersionRead:
    """Create a draft version. Published versions remain immutable.

    Version numbers must be unique per policy; this is enforced by the
    PostgreSQL unique constraint ``uq_policy_version_number`` as well as this
    early check.
    """
    policy = await _load_policy(session, policy_id)
    await _require_policy_manage(session, current_user, policy)

    existing = await session.execute(
        select(PolicyVersion).where(
            PolicyVersion.policy_id == policy.id,
            PolicyVersion.version_number == request.version_number,
        )
    )
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Version number {request.version_number} already exists for this policy",
        )

    checksum = hashlib.sha256(request.content.encode()).hexdigest()[:64]
    version = PolicyVersion(
        policy_id=policy.id,
        version_number=request.version_number,
        content=request.content,
        structured_rules=request.structured_rules or {},
        severity=request.severity,
        enforcement_mode=request.enforcement_mode,
        checksum=checksum,
        status="draft",
    )
    session.add(version)
    try:
        await session.flush()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Version number {request.version_number} already exists for this policy",
        ) from None

    await _audit(
        session,
        policy=policy,
        action="version_created",
        actor=current_user,
        organization_id=policy.organization_id,
        details={"version_number": version.version_number, "checksum": checksum},
    )
    await session.commit()
    await session.refresh(version)
    return _version_read(version)


@router.get(
    "/{policy_id}/versions",
    response_model=list[PolicyVersionRead],
    summary="List policy versions",
)
async def list_policy_versions(
    policy_id: str,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[PolicyVersionRead]:
    policy = await _load_policy(session, policy_id)
    await _require_policy_read(session, current_user, policy)

    result = await session.execute(
        select(PolicyVersion)
        .where(PolicyVersion.policy_id == policy.id)
        .order_by(PolicyVersion.version_number.desc())
    )
    return [_version_read(v) for v in result.scalars().all()]


@router.post(
    "/{policy_id}/publish",
    response_model=PolicyVersionRead,
    summary="Publish a policy version (immutable)",
)
async def publish_policy(
    policy_id: str,
    request: PolicyPublishRequest,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PolicyVersionRead:
    """Publish a draft version, superseding the previously published version."""
    policy = await _load_policy(session, policy_id)
    await _require_policy_manage(session, current_user, policy)

    result = await session.execute(
        select(PolicyVersion).where(
            PolicyVersion.policy_id == policy.id,
            PolicyVersion.version_number == request.version_number,
        )
    )
    version = result.scalar_one_or_none()
    if version is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Version not found",
        )
    if version.status == "published":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Version is already published",
        )

    # Supersede the currently published version(s); history is retained.
    await session.execute(
        update(PolicyVersion)
        .where(PolicyVersion.policy_id == policy.id)
        .where(PolicyVersion.status == "published")
        .values(status="superseded")
    )

    version.status = "published"
    version.published_by = current_user.id
    version.published_at = datetime.now(timezone.utc)
    policy.status = "published"

    await _audit(
        session,
        policy=policy,
        action="version_published",
        actor=current_user,
        organization_id=policy.organization_id,
        details={
            "version_number": version.version_number,
            "checksum": version.checksum,
        },
    )
    await session.commit()
    await session.refresh(version)
    return _version_read(version)


@router.post(
    "/{policy_id}/archive",
    response_model=PolicyRead,
    summary="Archive a policy",
)
async def archive_policy(
    policy_id: str,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PolicyRead:
    policy = await _load_policy(session, policy_id)
    await _require_policy_manage(session, current_user, policy)

    policy.status = "archived"
    await session.execute(
        update(PolicyVersion)
        .where(PolicyVersion.policy_id == policy.id)
        .where(PolicyVersion.status == "published")
        .values(status="archived")
    )
    await _audit(
        session,
        policy=policy,
        action="policy_archived",
        actor=current_user,
        organization_id=policy.organization_id,
    )
    await session.commit()
    await session.refresh(policy)
    return _policy_read(policy)


# ── Policy assignments ────────────────────────────────────────────────────────

@router.post(
    "/{policy_id}/assignments",
    response_model=PolicyAssignmentRead,
    summary="Assign a policy to a scope",
)
async def assign_policy(
    policy_id: str,
    request: PolicyAssignmentCreate,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PolicyAssignmentRead:
    policy = await _load_policy(session, policy_id)
    await _require_policy_manage(session, current_user, policy)

    organization_uuid = (
        _as_uuid(request.organization_id, "organization_id")
        if request.organization_id
        else None
    )
    workspace_uuid = (
        _as_uuid(request.workspace_id, "workspace_id")
        if request.workspace_id
        else None
    )
    repository_uuid = (
        _as_uuid(request.repository_id, "repository_id")
        if request.repository_id
        else None
    )

    if request.scope == "organisation":
        if organization_uuid is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="organization_id required for organisation scope",
            )
        await _require_admin_membership(session, current_user, organization_uuid)
    elif request.scope == "workspace":
        org_id = await _org_id_for_workspace(session, workspace_uuid)
        await _require_admin_membership(session, current_user, org_id)
    elif request.scope == "repository":
        org_id = await _org_id_for_repository(session, repository_uuid)
        await _require_admin_membership(session, current_user, org_id)
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="scope must be one of: organisation, workspace, repository",
        )

    # Platform mandatory assignments cannot be disabled by org admins.
    if policy.scope == "platform" and not request.is_active:
        _require_platform_admin(current_user)

    existing = await session.execute(
        select(PolicyAssignment).where(
            PolicyAssignment.policy_id == policy.id,
            PolicyAssignment.organization_id == organization_uuid,
            PolicyAssignment.workspace_id == workspace_uuid,
            PolicyAssignment.repository_id == repository_uuid,
        )
    )
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Assignment already exists",
        )

    assignment = PolicyAssignment(
        policy_id=policy.id,
        organization_id=organization_uuid,
        workspace_id=workspace_uuid,
        repository_id=repository_uuid,
        is_active=request.is_active,
        assigned_by=current_user.id,
    )
    session.add(assignment)
    await session.flush()

    await _audit(
        session,
        policy=policy,
        action="policy_assigned",
        actor=current_user,
        organization_id=policy.organization_id,
        details={
            "scope": request.scope,
            "is_active": request.is_active,
            "assignment_id": str(assignment.id),
        },
    )
    await session.commit()
    await session.refresh(assignment)

    return PolicyAssignmentRead(
        id=str(assignment.id),
        policy_id=str(assignment.policy_id),
        organization_id=str(assignment.organization_id) if assignment.organization_id else None,
        workspace_id=str(assignment.workspace_id) if assignment.workspace_id else None,
        repository_id=str(assignment.repository_id) if assignment.repository_id else None,
        is_active=assignment.is_active,
        assigned_by=str(assignment.assigned_by) if assignment.assigned_by else None,
        created_at=assignment.created_at,
    )


@router.get(
    "/{policy_id}/assignments",
    response_model=list[PolicyAssignmentRead],
    summary="List policy assignments",
)
async def list_policy_assignments(
    policy_id: str,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[PolicyAssignmentRead]:
    policy = await _load_policy(session, policy_id)
    await _require_policy_read(session, current_user, policy)

    result = await session.execute(
        select(PolicyAssignment).where(PolicyAssignment.policy_id == policy.id)
    )
    return [
        PolicyAssignmentRead(
            id=str(a.id),
            policy_id=str(a.policy_id),
            organization_id=str(a.organization_id) if a.organization_id else None,
            workspace_id=str(a.workspace_id) if a.workspace_id else None,
            repository_id=str(a.repository_id) if a.repository_id else None,
            is_active=a.is_active,
            assigned_by=str(a.assigned_by) if a.assigned_by else None,
            created_at=a.created_at,
        )
        for a in result.scalars().all()
    ]


@router.post(
    "/{policy_id}/assignments/{assignment_id}/deactivate",
    summary="Deactivate a policy assignment",
)
async def deactivate_assignment(
    policy_id: str,
    assignment_id: str,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    policy = await _load_policy(session, policy_id)
    await _require_policy_manage(session, current_user, policy)

    assignment = await session.get(
        PolicyAssignment, _as_uuid(assignment_id, "assignment_id")
    )
    if assignment is None or assignment.policy_id != policy.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assignment not found",
        )

    # Platform mandatory assignment protection: only platform admins.
    if policy.scope == "platform":
        _require_platform_admin(current_user)

    assignment.is_active = False
    await _audit(
        session,
        policy=policy,
        action="assignment_deactivated",
        actor=current_user,
        organization_id=policy.organization_id,
        details={"assignment_id": str(assignment.id)},
    )
    await session.commit()
    return {"detail": "Assignment deactivated"}


# ── Policy exceptions ─────────────────────────────────────────────────────────

@router.post(
    "/{policy_id}/exceptions",
    response_model=PolicyExceptionRead,
    summary="Create a policy exception request",
)
async def create_policy_exception(
    policy_id: str,
    request: PolicyExceptionCreate,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PolicyExceptionRead:
    policy = await _load_policy(session, policy_id)
    await _require_policy_read(session, current_user, policy)

    # Platform mandatory policies cannot be bypassed by organisation
    # exceptions. Platform exceptions require platform administration.
    if policy.scope == "platform":
        _require_platform_admin(current_user)
        organization_id = None
    else:
        organization_id = await _policy_org_id(session, policy)
        await _require_membership(session, current_user, organization_id)

    version = None
    if request.policy_version_id:
        version = await session.get(
            PolicyVersion, _as_uuid(request.policy_version_id, "policy_version_id")
        )
        if version is None or version.policy_id != policy.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="policy_version_id does not belong to this policy",
            )
    else:
        result = await session.execute(
            select(PolicyVersion)
            .where(PolicyVersion.policy_id == policy.id)
            .where(PolicyVersion.status == "published")
            .order_by(PolicyVersion.version_number.desc())
        )
        version = result.scalars().first()
        if version is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No published versions found for this policy",
            )

    exception = PolicyException(
        policy_id=policy.id,
        policy_version_id=version.id,
        organization_id=organization_id,
        workspace_id=policy.workspace_id,
        repository_id=policy.repository_id,
        reason=request.reason,
        requested_by=current_user.id,
        status="pending",
        starts_at=datetime.now(timezone.utc),
        expires_at=request.expires_at,
    )
    session.add(exception)
    await session.flush()

    await _audit(
        session,
        policy=policy,
        action="exception_requested",
        actor=current_user,
        exception_id=exception.id,
        organization_id=organization_id,
        details={"reason": request.reason},
    )
    await session.commit()
    await session.refresh(exception)
    return _exception_read(exception)


@router.get(
    "/{policy_id}/exceptions",
    response_model=list[PolicyExceptionRead],
    summary="List policy exceptions",
)
async def list_policy_exceptions(
    policy_id: str,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[PolicyExceptionRead]:
    policy = await _load_policy(session, policy_id)
    await _require_policy_read(session, current_user, policy)

    result = await session.execute(
        select(PolicyException)
        .where(PolicyException.policy_id == policy.id)
        .order_by(PolicyException.created_at.desc())
    )
    return [_exception_read(e) for e in result.scalars().all()]


async def _load_exception(
    session: AsyncSession, exception_id: str
) -> PolicyException:
    result = await session.execute(
        select(PolicyException)
        .options(selectinload(PolicyException.policy))
        .where(PolicyException.id == _as_uuid(exception_id, "exception_id"))
    )
    exception = result.scalar_one_or_none()
    if exception is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Exception not found",
        )
    return exception


def _is_expired(exception: PolicyException) -> bool:
    return (
        exception.expires_at is not None
        and exception.expires_at <= datetime.now(timezone.utc)
    )


async def _authorize_exception_decision(
    session: AsyncSession,
    user: User,
    exception: PolicyException,
    policy: Policy,
) -> Optional[uuid.UUID]:
    """Return the owning organisation id, or None for platform scope."""
    if policy.scope == "platform":
        _require_platform_admin(user)
        return None

    org_id = await _policy_org_id(session, policy)
    await _require_admin_membership(session, user, org_id)
    return org_id


@router.post(
    "/exceptions/{exception_id}/approve",
    summary="Approve a policy exception",
)
async def approve_policy_exception(
    exception_id: str,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Approve a pending exception.

    Enforces separation of duties (requester != approver), organisation
    administrator role, platform administration for platform policies,
    non-expiry, and writes an audit record.
    """
    exception = await _load_exception(session, exception_id)
    policy = exception.policy

    if exception.status != "pending":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Exception is not pending",
        )
    if _is_expired(exception):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Exception has expired",
        )
    if exception.requested_by == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Requester cannot approve their own exception. Separation of duties required.",
        )

    org_id = await _authorize_exception_decision(
        session, current_user, exception, policy
    )

    exception.status = "approved"
    exception.approved_by = current_user.id
    exception.updated_at = datetime.now(timezone.utc)

    await _audit(
        session,
        policy=policy,
        action="exception_approved",
        actor=current_user,
        exception_id=exception.id,
        organization_id=org_id,
    )
    await session.commit()
    return {"detail": "Exception approved successfully"}


@router.post(
    "/exceptions/{exception_id}/reject",
    summary="Reject a policy exception",
)
async def reject_policy_exception(
    exception_id: str,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    exception = await _load_exception(session, exception_id)
    policy = exception.policy

    if exception.status != "pending":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Exception is not pending",
        )

    org_id = await _authorize_exception_decision(
        session, current_user, exception, policy
    )

    exception.status = "revoked"
    exception.updated_at = datetime.now(timezone.utc)

    await _audit(
        session,
        policy=policy,
        action="exception_rejected",
        actor=current_user,
        exception_id=exception.id,
        organization_id=org_id,
    )
    await session.commit()
    return {"detail": "Exception rejected successfully"}


@router.post(
    "/exceptions/{exception_id}/revoke",
    summary="Revoke an approved policy exception",
)
async def revoke_policy_exception(
    exception_id: str,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    exception = await _load_exception(session, exception_id)
    policy = exception.policy

    if exception.status != "approved":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Exception is not approved",
        )

    org_id = await _authorize_exception_decision(
        session, current_user, exception, policy
    )

    exception.status = "revoked"
    exception.updated_at = datetime.now(timezone.utc)

    await _audit(
        session,
        policy=policy,
        action="exception_revoked",
        actor=current_user,
        exception_id=exception.id,
        organization_id=org_id,
    )
    await session.commit()
    return {"detail": "Exception revoked successfully"}


@router.get(
    "/{policy_id}/audit",
    summary="List policy audit history",
)
async def list_policy_audit(
    policy_id: str,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    policy = await _load_policy(session, policy_id)
    await _require_policy_read(session, current_user, policy)

    result = await session.execute(
        select(PolicyActionAudit)
        .where(PolicyActionAudit.policy_id == policy.id)
        .order_by(PolicyActionAudit.created_at.desc())
    )
    return [
        {
            "id": str(a.id),
            "action": a.action,
            "exception_id": str(a.exception_id) if a.exception_id else None,
            "actor_id": str(a.actor_id) if a.actor_id else None,
            "organization_id": str(a.organization_id) if a.organization_id else None,
            "details": a.details,
            "created_at": a.created_at.isoformat() if a.created_at else None,
        }
        for a in result.scalars().all()
    ]
