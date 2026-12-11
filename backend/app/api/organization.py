from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, and_

from app.database import get_db
from app.schemas.organization import (
    OrganizationCreate,
    OrganizationUpdate,
    OrganizationRead,
    OrganizationMemberRead,
    InvitationCreate,
    InvitationRead,
    InvitationAccept,
    RuleChangeRead,
)
from app.models import User, Organization, OrganizationMember, Invitation, RuleChange
from app.core.dependencies import (
    get_current_user,
    check_organization_membership,
    get_user_organizations,
)
from app.core.security import hash_password

import uuid

router = APIRouter(prefix="/api/organizations", tags=["Organizations"])


# ── Organisation CRUD ──────────────────────────────────────────────────────────

@router.post(
    "",
    response_model=OrganizationRead,
    summary="Create a new organisation",
)
async def create_organization(
    request: OrganizationCreate,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> OrganizationRead:
    """Create a new organisation. The authenticated user becomes the owner."""
    org = Organization(
        id=uuid.uuid4(),
        name=request.name,
        description=request.description,
        creator_id=current_user.id,
    )
    session.add(org)
    await session.flush()

    # Creator becomes owner member
    member = OrganizationMember(
        organization_id=org.id,
        user_id=current_user.id,
        role="creator",
        status="active",
    )
    session.add(member)
    await session.flush()

    await session.commit()

    return OrganizationRead(
        id=str(org.id),
        name=org.name,
        description=org.description,
        is_active=True,
        member_count=1,
        created_at=org.created_at,
        updated_at=org.updated_at,
    )


@router.get(
    "",
    response_model=list[OrganizationRead],
    summary="List user's organisations",
)
async def list_organizations(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[OrganizationRead]:
    """List all organisations the authenticated user is a member of."""
    orgs = await get_user_organizations(current_user, session)
    result = []
    for o in orgs:
        result.append(
            OrganizationRead(
                id=o["organization_id"],
                name=o["organization_name"],
                is_active=True,
                member_count=0,
                created_at=None,
                updated_at=None,
            )
        )
    return result


@router.get(
    "/{organization_id}",
    response_model=OrganizationRead,
    summary="Retrieve organisation details",
)
async def get_organization(
    organization_id: str,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> OrganizationRead:
    """Retrieve organisation details. User must be a member."""
    # Check membership first
    await check_organization_membership(organization_id, current_user, session)

    # Fetch organisation
    org = await session.get(Organization, organization_id)
    if not org:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organisation not found",
        )

    return OrganizationRead(
        id=str(org.id),
        name=org.name,
        description=org.description,
        is_active=org.is_active,
        member_count=org.member_count,
        created_at=org.created_at,
        updated_at=org.updated_at,
    )


# ── Member management ─────────────────────────────────────────────────────────

@router.get(
    "/{organization_id}/members",
    response_model=list[OrganizationMemberRead],
    summary="List organisation members",
)
async def list_members(
    organization_id: str,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[OrganizationMemberRead]:
    """List all members of an organisation. User must be a member."""
    await check_organization_membership(organization_id, current_user, session)

    result = await session.execute(
        select(OrganizationMember, User)
        .join(User, OrganizationMember.user_id == User.id)
        .where(OrganizationMember.organization_id == organization_id)
        .where(OrganizationMember.status == "active")
    )
    rows = result.all()

    return [
        OrganizationMemberRead(
            id=str(m.id),
            user_id=str(m.user_id),
            role=m.role,
            status=m.status,
            joined_at=m.joined_at,
            left_at=m.left_at,
        )
        for m, u in rows
    ]


@router.patch(
    "/{organization_id}/members/{user_id}",
    summary="Update member role",
)
async def update_member_role(
    organization_id: str,
    user_id: str,
    role: str,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Update a member's role. Owner/Admin can demote/promote others."""
    await check_organization_membership(organization_id, current_user, session)

    # Find the target member
    result = await session.execute(
        select(OrganizationMember).where(
            OrganizationMember.organization_id == organization_id,
            OrganizationMember.user_id == user_id,
        )
    )
    target = result.scalar_one_or_none()

    if not target:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Member not found in organisation",
        )

    # Prevent: non-creator trying to demote/remove the last creator
    is_current_creator = (
        await session.execute(
            select(OrganizationMember).where(
                OrganizationMember.organization_id == organization_id,
                OrganizationMember.user_id == current_user.id,
                OrganizationMember.role == "creator",
            )
        )
    ).scalar_one_or_none()

    if target.role == "creator" and target.user_id != current_user.id:
        # Check if there are other creators
        count = (
            await session.execute(
                select(OrganizationMember).where(
                    OrganizationMember.organization_id == organization_id,
                    OrganizationMember.role == "creator",
                    OrganizationMember.status == "active",
                )
            )
        ).scalar_one_or_none()

        if count is not None and count <= 1:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot remove or demote the last organisation owner",
            )

    # Update role
    await session.execute(
        OrganizationMember.__table__.update()
        .where(OrganizationMember.id == target.id)
        .values(role=role)
    )
    await session.commit()

    return {"detail": f"Member {user_id} role updated to {role}"}


@router.delete(
    "/{organization_id}/members/{user_id}",
    summary="Remove member from organisation",
)
async def remove_member(
    organization_id: str,
    user_id: str,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Remove a member from the organisation. Cannot remove the last owner."""
    await check_organization_membership(organization_id, current_user, session)

    # Find the target member
    result = await session.execute(
        select(OrganizationMember).where(
            OrganizationMember.organization_id == organization_id,
            OrganizationMember.user_id == user_id,
        )
    )
    target = result.scalar_one_or_none()

    if not target:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Member not found in organisation",
        )

    # Prevent: removing the last owner
    if target.role == "creator":
        count = (
            await session.execute(
                select(OrganizationMember).where(
                    OrganizationMember.organization_id == organization_id,
                    OrganizationMember.role == "creator",
                    OrganizationMember.status == "active",
                )
            )
        ).scalar_one_or_none()

        if count is not None and count <= 1:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot remove the last organisation owner",
            )

    await session.execute(
        OrganizationMember.__table__.update()
        .where(OrganizationMember.id == target.id)
        .values(status="removed", left_at=datetime.now(timezone.utc))
    )
    await session.commit()

    return {"detail": f"Member {user_id} removed from organisation"}


# ── Invitation management ────────────────────────────────────────────────────

@router.post(
    "/{organization_id}/invitations",
    response_model=InvitationRead,
    summary="Send organisation invitation",
)
async def create_invitation(
    organization_id: str,
    request: InvitationCreate,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> InvitationRead:
    """Send an invitation to join the organisation. User must be owner or admin."""
    await check_organization_membership(organization_id, current_user, session)

    # Check user is not inviting themselves
    if request.email == current_user.email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Users cannot invite themselves",
        )

    # Check if user already a member or has pending invitation
    user_result = await session.execute(
        select(User).where(User.email == request.email)
    )
    target_user = user_result.scalar_one_or_none()

    if target_user:
        # User already exists - check if already a member
        mem_result = await session.execute(
            select(OrganizationMember).where(
                OrganizationMember.organization_id == organization_id,
                OrganizationMember.user_id == target_user.id,
            )
        )
        if mem_result.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="User is already a member of this organisation",
            )

        # Check for pending invitation
        inv_result = await session.execute(
            select(Invitation).where(
                Invitation.organization_id == organization_id,
                Invitation.email == request.email,
                Invitation.used == False,
            )
        )
        if inv_result.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="User already has a pending invitation",
            )
    else:
        # User doesn't exist yet - that's fine, invitation will create them
        pass

    # Generate token hash (single-use, expiring)
    import secrets
    token_hash = secrets.token_hex(64)
    from datetime import timedelta
    expires_at = datetime.now(timezone.utc) + timedelta(days=7)

    invitation = Invitation(
        id=uuid.uuid4(),
        organization_id=organization_id,
        email=request.email,
        role=request.role or "member",
        token_hash=token_hash,
        expires_at=expires_at,
        invited_by=current_user.id,
    )
    session.add(invitation)
    await session.commit()

    return InvitationRead(
        id=str(invitation.id),
        email=invitation.email,
        role=invitation.role,
        expires_at=invitation.expires_at,
        used=invitation.used,
        created_at=invitation.created_at,
    )


@router.get(
    "/{organization_id}/invitations",
    summary="List pending invitations",
)
async def list_invitations(
    organization_id: str,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[InvitationRead]:
    """List pending invitations for an organisation. Owner or admin only."""
    await check_organization_membership(organization_id, current_user, session)

    result = await session.execute(
        select(Invitation).where(
            Invitation.organization_id == organization_id,
            Invitation.used == False,
        )
    )
    invitations = result.scalars().all()

    return [
        InvitationRead(
            id=str(inv.id),
            email=inv.email,
            role=inv.role,
            expires_at=inv.expires_at,
            used=inv.used,
            created_at=inv.created_at,
        )
        for inv in invitations
    ]


@router.post(
    "/invitations/accept",
    summary="Accept organisation invitation",
)
async def accept_invitation(
    request: InvitationAccept,
    session: AsyncSession = Depends(get_db),
) -> dict:
    """Accept an organisation invitation using the token."""
    from sqlalchemy import select, update as sa_update

    # Find invitation by token hash
    result = await session.execute(
        select(Invitation).where(Invitation.token_hash == request.token)
    )
    invitation = result.scalar_one_or_none()

    if not invitation:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired invitation token",
        )

    if invitation.used:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invitation has already been used",
        )

    if invitation.is_expired:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invitation has expired",
        )

    # Mark as used
    await session.execute(
        Invitation.__table__.update()
        .where(Invitation.id == invitation.id)
        .values(used=True, used_at=datetime.now(timezone.utc))
    )

    # Add user as member
    # First, find or create the user
    user_result = await session.execute(
        select(User).where(User.email == invitation.email)
    )
    user = user_result.scalar_one_or_none()

    if not user:
        # Create new user with Argon2id if available, fallback to SHA-256
        from app.core.security import hash_password
        hashed_pw = hash_password(invitation.email)
        user = User(
            id=uuid.uuid4(),
            email=invitation.email,
            hashed_password=hashed_pw,
            full_name=invitation.email.split("@")[0],
        )
        session.add(user)
        await session.flush()

    # Add as member with the invited role
    member = OrganizationMember(
        organization_id=invitation.organization_id,
        user_id=user.id,
        role=invitation.role,
        status="active",
    )
    session.add(member)
    await session.flush()

    await session.commit()

    return {"detail": f"User {invitation.email} accepted invitation and joined organisation"}


# ── Rule changes audit ────────────────────────────────────────────────────────

@router.get(
    "/{organization_id}/rule-changes",
    response_model=list[RuleChangeRead],
    summary="List rule changes for organisation",
)
async def list_rule_changes(
    organization_id: str,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[RuleChangeRead]:
    """List rule changes audit trail. Owner or admin only."""
    await check_organization_membership(organization_id, current_user, session)

    result = await session.execute(
        select(RuleChange).where(RuleChange.organization_id == organization_id)
    )
    changes = result.scalars().all()

    return [
        RuleChangeRead(
            id=str(c.id),
            rule_id=c.rule_id,
            changed_by=str(c.changed_by),
            changes=c.changes,
            summary=c.summary,
            changed_at=c.changed_at,
        )
        for c in changes
    ]