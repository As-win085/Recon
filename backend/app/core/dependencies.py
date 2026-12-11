"""Phase 6.4: Tenant Context and Authorization Dependencies.

Provides dependencies for resolving authenticated user identity,
organisation membership context, and cross-tenant access control.

These dependencies are designed to work with the membership-based
access control model (not role-based authorization).
"""

from typing import Optional, Dict, Any
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database import get_db
from app.models import User, Organization, OrganizationMember
from app.models.user import User as UserModel
from app.schemas.auth import UserRead
from app.core.security import decode_jwt_token


bearer_scheme = HTTPBearer(auto_error=False)


async def get_db_session() -> AsyncSession:
    """Dependency to get database session."""
    async for session in get_db():
        yield session


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    session: AsyncSession = Depends(get_db_session),
) -> User:
    """Dependency to get the current authenticated user from JWT token.

    Raises 401 if not authenticated, user not found, or account disabled.
    """
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )

    token = credentials.credentials

    try:
        payload = decode_jwt_token(token)
    except (ValueError, Exception) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token",
        ) from exc

    # Check token type
    token_type = payload.get("type")
    if token_type != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type",
        )

    subject = payload.get("sub")
    if subject is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload",
        )

    # Get user by ID from JWT subject (coerce to UUID for asyncpg).
    import uuid as _uuid

    try:
        subject_uuid = _uuid.UUID(str(subject))
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token subject",
        ) from None

    result = await session.execute(select(User).where(User.id == subject_uuid))
    user = result.scalar_one_or_none()

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is disabled",
        )

    return user


async def get_optional_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    session: AsyncSession = Depends(get_db_session),
) -> Optional[User]:
    """Dependency to get current user, or None if not authenticated."""
    if credentials is None:
        return None

    try:
        return await get_current_user(credentials, session)
    except HTTPException:
        return None


async def get_organization_context(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> Dict[str, Any]:
    """Dependency to get the authenticated user's organisation context.

    Returns dict with:
    - user_id: str - the user's UUID as string
    - organization_id: str | None - the user's active organisation UUID as string, or None
    - in_membership: bool - whether user is an active member of any organisation
    - organization_role: str | None - role for audit tracking only (not used for authz)

    Access control is based on membership status, not role permissions.
    """
    from sqlalchemy import select

    # Find the user's active organisation membership
    result = await session.execute(
        select(OrganizationMember)
        .where(OrganizationMember.user_id == current_user.id)
        .where(OrganizationMember.status == "active")
    )
    membership = result.scalar_one_or_none()

    if membership:
        # User is an active member - get the organisation details
        org_result = await session.get(Organization, membership.organization_id)
        organization_id = str(membership.organization_id) if org_result else None
        organization_role = membership.role  # Audit tracking only
    else:
        organization_id = None
        organization_role = None

    return {
        "user_id": str(current_user.id),
        "organization_id": organization_id,
        "in_membership": membership is not None,
        "organization_role": organization_role,  # Audit tracking only
    }


async def check_organization_membership(
    organization_id: str,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> OrganizationMember:
    """Verify user is an active member of the specified organisation.

    Raises 403 if not a member.
    Returns the OrganizationMember record if valid.

    This is the core authorization check - membership gates all access.
    """
    from sqlalchemy import select

    result = await session.execute(
        select(OrganizationMember).where(
            OrganizationMember.organization_id == organization_id,
            OrganizationMember.user_id == current_user.id,
            OrganizationMember.status == "active",
        )
    )
    membership = result.scalar_one_or_none()

    if not membership:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not a member of this organisation",
        )

    return membership


async def check_cross_tenant_access(
    target_organization_id: str,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> bool:
    """Check if user has access to resources in the target organisation.

    Returns True if user is a member of the target organisation.
    Returns False otherwise (403 raised by caller).

    This is the core tenant isolation check - ensures user cannot
    access another organisation's resources.
    """
    from sqlalchemy import select

    result = await session.execute(
        select(OrganizationMember).where(
            OrganizationMember.organization_id == target_organization_id,
            OrganizationMember.user_id == current_user.id,
            OrganizationMember.status == "active",
        )
    )
    membership = result.scalar_one_or_none()

    return membership is not None


async def get_user_organizations(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> list[dict]:
    """Get all organisations the user is a member of.

    Returns list of dicts with organization info and member role.
    """
    from sqlalchemy import select

    result = await session.execute(
        select(OrganizationMember, Organization)
        .join(Organization, OrganizationMember.organization_id == Organization.id)
        .where(OrganizationMember.user_id == current_user.id)
        .where(OrganizationMember.status == "active")
    )
    rows = result.all()

    organizations = []
    for membership, org in rows:
        organizations.append({
            "organization_id": str(org.id),
            "organization_name": org.name,
            "role": membership.role,  # Audit tracking only
            "member_since": membership.joined_at,
        })

    return organizations