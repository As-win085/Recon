"""Agent registration and identity API.

Handles agent registration, authentication, and lifecycle management.
All agent activity is attributed to a registered agent for audit and
permission enforcement.

Security model:
- Agent registration requires platform administrator permission.
- Agent authentication uses credential hash verification.
- Every agent action is attributed to the registered agent ID.
"""
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update

from app.database import get_db
from app.schemas.agent import (
    AgentCreate,
    AgentCreds,
    AgentRead,
    AgentList,
    AgentAuthenticate,
    AgentAuthenticateResponse,
)
from app.models import User, Agent
from app.core.security import hash_password, hash_refresh_token, generate_jwt_token
from app.core.dependencies import get_current_user, get_organization_context


router = APIRouter(prefix="/api/agents", tags=["Agents"])


def _require_platform_admin(user: User) -> None:
    if not bool(getattr(user, "is_superuser", False)):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Platform administrator permission required",
        )


async def _actor_org_id(
    session: AsyncSession, user: User
) -> str | None:
    ctx = await get_organization_context(current_user=user, session=session)
    value = ctx.get("organization_id")
    if not value:
        return None
    return str(value)


@router.post(
    "/register",
    response_model=AgentAuthenticateResponse,
    summary="Register a new agent (platform admin only)",
)
async def register_agent(
    request: AgentCreate,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AgentAuthenticateResponse:
    """Register a new agent under the authenticated platform admin.

    Requires platform administrator permission. The agent is assigned to
    the registering admin as its owner.
    """
    _require_platform_admin(current_user)

    # Check if an agent with this name+kind already exists for this owner
    result = await session.execute(
        select(Agent).where(
            Agent.owner_id == current_user.id,
            Agent.name == request.name,
            Agent.kind == request.kind,
        )
    )
    existing = result.scalar_one_or_none()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"An agent with name '{request.name}' and kind '{request.kind}' already exists for your account",
        )

    credential_hash = hash_refresh_token(request.credential)  # reuse hash func

    agent = Agent(
        owner_id=current_user.id,
        name=request.name,
        kind=request.kind,
        capabilities=request.capabilities or {},
        credential_hash=credential_hash,
        is_active=True,
        created_at=datetime.now(timezone.utc),
    )
    session.add(agent)
    await session.flush()
    await session.commit()

    # Create access token for the agent
    access_token = generate_jwt_token(str(agent.id))

    agent_read = AgentRead.model_validate(agent)
    expires_in = 1800  # 30 minutes

    return AgentAuthenticateResponse(
        agent=agent_read,
        access_token=access_token,
        token_type="bearer",
        expires_in=expires_in,
    )


@router.post(
    "/authenticate",
    response_model=AgentAuthenticateResponse,
    summary="Authenticate an agent with credentials",
)
async def authenticate_agent(
    request: AgentAuthenticate,
    session: AsyncSession = Depends(get_db),
) -> AgentAuthenticateResponse:
    """Authenticate an agent using its API key/credential.

    Looks up the agent by credential hash and returns an access token.
    The credential is hashed and compared against the stored hash.
    """
    # Search across all agents to find one with matching credential hash
    result = await session.execute(
        select(Agent).where(Agent.credential_hash == hash_refresh_token(request.credential))
    )
    agent = result.scalar_one_or_none()

    if not agent or not agent.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or inactive agent credentials",
        )

    # Update last activity
    agent.last_activity_at = datetime.now(timezone.utc)
    await session.flush()

    access_token = generate_jwt_token(str(agent.id))

    agent_read = AgentRead.model_validate(agent)
    expires_in = 1800  # 30 minutes

    return AgentAuthenticateResponse(
        agent=agent_read,
        access_token=access_token,
        token_type="bearer",
        expires_in=expires_in,
    )


@router.get(
    "/",
    response_model=AgentList,
    summary="List agents owned by the current user",
)
async def list_agents(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AgentList:
    """List all agents registered to the current user."""
    result = await session.execute(
        select(Agent).where(Agent.owner_id == current_user.id)
    )
    agents = result.scalars().all()
    return AgentList(agents=[AgentRead.model_validate(a) for a in agents])


@router.delete(
    "/{agent_id}",
    summary="Deactivate an agent",
)
async def deactivate_agent(
    agent_id: str,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Deactivate an agent (soft delete). Only the owner or platform admin can deactivate."""
    from sqlalchemy import update as sa_update

    agent_uuid = None
    try:
        agent_uuid = uuid.UUID(str(agent_id))
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid agent ID format",
        )

    # Check ownership or platform admin
    if not current_user.is_superuser:
        # Only owner can deactivate
        result = await session.execute(
            select(Agent).where(Agent.id == agent_uuid, Agent.owner_id == current_user.id)
        )
    else:
        # Platform admin can deactivate any agent
        result = await session.execute(
            select(Agent).where(Agent.id == agent_uuid)
        )

    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agent not found",
        )

    # Soft deactivate
    await session.execute(
        sa_update(Agent.__table__)
        .where(Agent.id == agent_uuid)
        .values(is_active=False, last_activity_at=datetime.now(timezone.utc))
    )
    await session.commit()

    return {"detail": "Agent deactivated successfully"}


@router.post(
    "/{agent_id}/rotate-credentials",
    response_model=AgentAuthenticateResponse,
    summary="Rotate agent credentials",
)
async def rotate_agent_credentials(
    agent_id: str,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AgentAuthenticateResponse:
    """Rotate credentials for an agent.

    Only the agent owner or platform admin can rotate credentials.
    The new credential is displayed once in the response and must be
    securely stored by the caller. The old credential is immediately
    invalidated.

    Returns an authentication token valid for the new credential.
    """
    # Look up the agent
    agent_uuid = None
    try:
        agent_uuid = uuid.UUID(str(agent_id))
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid agent ID format",
        )

    # Check ownership or platform admin
    if not current_user.is_superuser:
        # Only owner can rotate
        result = await session.execute(
            select(Agent).where(Agent.id == agent_uuid, Agent.owner_id == current_user.id)
        )
    else:
        # Platform admin can rotate any agent
        result = await session.execute(
            select(Agent).where(Agent.id == agent_uuid)
        )

    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agent not found",
        )

    # Generate new credential using cryptographically secure random generator
    import secrets
    new_credential = secrets.token_urlsafe(32)  # 256 bits = 32 bytes base64url

    # Hash the new credential for storage (never store plaintext)
    new_credential_hash = hash_refresh_token(new_credential)

    # Atomic rotation: replace the credential hash immediately
    await session.execute(
        sa_update(Agent.__table__)
        .where(Agent.id == agent_uuid)
        .values(credential_hash=new_credential_hash, last_activity_at=datetime.now(timezone.utc))
    )
    await session.commit()

    # Authenticate with the new credential
    # The new credential is displayed once below; re-authenticate to get token
    access_token = generate_jwt_token(str(agent.id))

    agent_read = AgentRead.model_validate(agent)
    expires_in = 1800  # 30 minutes

    return AgentAuthenticateResponse(
        agent=agent_read,
        access_token=access_token,
        token_type="bearer",
        expires_in=expires_in,
    )