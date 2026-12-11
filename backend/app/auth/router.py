import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.auth import (
    RegisterRequest,
    LoginRequest,
    TokenResponse,
    MeResponse,
    SessionList,
    SessionRevoke,
)
from app.schemas.user import UserRead
from app.core.security import (
    hash_password,
    verify_password,
    generate_jwt_token,
    decode_jwt_token,
    hash_refresh_token,
    verify_refresh_token,
)
from app.models import User, UserSession
from app.models.organization import Organization, OrganizationMember
from app.core.dependencies import get_current_user

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/register", response_model=TokenResponse, summary="Register a new user")
async def register(
    request: RegisterRequest,
    session: AsyncSession = Depends(get_db),
):
    """Register a new user with email and password."""
    from sqlalchemy import select

    # Check if user already exists
    result = await session.execute(select(User).where(User.email == request.email))
    existing_user = result.scalar_one_or_none()

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered",
        )

    # Create new user
    hashed_pw = hash_password(request.password)
    user = User(
        email=request.email,
        hashed_password=hashed_pw,
        full_name=request.full_name,
    )

    session.add(user)
    await session.flush()

    # Create access token
    access_token = generate_jwt_token(str(user.id), expires_minutes=30)

    # Create refresh token
    refresh_token = secrets.token_hex(32)
    refresh_token_hash = hash_refresh_token(refresh_token)

    session_obj = UserSession(
        user_id=user.id,
        token_id=refresh_token_hash,
        refresh_token_hash=refresh_token_hash,
        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
    )
    session.add(session_obj)
    await session.flush()

    await session.commit()

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        expires_in=1800,
        user=UserRead.model_validate(user),
    )


@router.post("/login", response_model=TokenResponse, summary="Authenticate user")
async def login(
    request: LoginRequest,
    session: AsyncSession = Depends(get_db),
):
    """Authenticate user and return tokens."""
    from sqlalchemy import select

    # Find user by email
    result = await session.execute(select(User).where(User.email == request.email))
    user = result.scalar_one_or_none()

    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    # Verify password
    if not verify_password(request.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    # Check if email is verified (optional - can be relaxed)
    if not user.is_verified:
        pass  # Allow login, but could prompt verification

    # Revoke any existing sessions for this user
    await session.execute(
        UserSession.__table__.delete().where(UserSession.user_id == user.id)
    )
    await session.commit()

    # Create access token
    access_token = generate_jwt_token(str(user.id), expires_minutes=30)

    # Create refresh token
    refresh_token = secrets.token_hex(32)
    refresh_token_hash = hash_refresh_token(refresh_token)

    session_obj = UserSession(
        user_id=user.id,
        token_id=refresh_token_hash,
        refresh_token_hash=refresh_token_hash,
        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
    )
    session.add(session_obj)
    await session.flush()
    await session.commit()

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        expires_in=1800,
        user=UserRead.model_validate(user),
    )


@router.post("/refresh", response_model=TokenResponse, summary="Refresh access token")
async def refresh(
    refresh_token: str,
    session: AsyncSession = Depends(get_db),
):
    """Refresh access token using refresh token."""
    from sqlalchemy import select

    # Find session by refresh token hash
    from sqlalchemy import func

    result = await session.execute(
        select(UserSession).where(
            UserSession.refresh_token_hash == hash_refresh_token(refresh_token)
        )
    )
    db_session = result.scalar_one_or_none()

    if not db_session or db_session.is_revoked or db_session.is_expired:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        )

    # Get user
    result = await session.execute(select(User).where(User.id == db_session.user_id))
    user = result.scalar_one_or_none()

    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User no longer active",
        )

    # Revoke old session
    db_session.is_revoked = True
    await session.flush()

    # Create new refresh token
    new_refresh_token = secrets.token_hex(32)
    new_refresh_token_hash = hash_refresh_token(new_refresh_token)

    new_session = UserSession(
        user_id=user.id,
        token_id=new_refresh_token_hash,
        refresh_token_hash=new_refresh_token_hash,
        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
    )
    session.add(new_session)
    await session.flush()
    await session.commit()

    # Create new access token
    access_token = generate_jwt_token(str(user.id), expires_minutes=30)

    return TokenResponse(
        access_token=access_token,
        refresh_token=new_refresh_token,
        token_type="bearer",
        expires_in=1800,
        user=UserRead.model_validate(user),
    )


@router.post("/logout", summary="Revoke current session")
async def logout(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
):
    """Revoke the current user's session."""
    from sqlalchemy import update

    await session.execute(
        UserSession.__table__.update()
        .where(UserSession.user_id == current_user.id)
        .values(is_revoked=True)
    )
    await session.commit()

    return {"detail": "Successfully logged out"}


@router.get("/me", response_model=MeResponse, summary="Get current user")
async def me(current_user: User = Depends(get_current_user)):
    """Return the authenticated user's identity."""
    return MeResponse(
        id=str(current_user.id),
        email=current_user.email,
        full_name=current_user.full_name,
        is_active=current_user.is_active,
        is_superuser=current_user.is_superuser,
        is_verified=current_user.is_verified,
        organization_id=str(current_user.organization_id) if current_user.organization_id else None,
    )


@router.get("/sessions", response_model=SessionList, summary="List active sessions")
async def list_sessions(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
):
    """List all active sessions for the current user."""
    from sqlalchemy import select

    result = await session.execute(
        select(UserSession).where(UserSession.user_id == current_user.id)
    )
    sessions = result.scalars().all()

    active_sessions = [
        {
            "id": str(s.id),
            "created_at": s.created_at,
            "expires_at": s.expires_at,
            "is_revoked": s.is_revoked,
        }
        for s in sessions
        if not s.is_revoked and not s.is_expired
    ]

    return SessionList(sessions=active_sessions)


@router.delete("/sessions/{session_id}", summary="Revoke a specific session")
async def revoke_session(
    session_id: str,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
):
    """Revoke a specific session by ID."""
    from sqlalchemy import update

    await session.execute(
        UserSession.__table__.update()
        .where(UserSession.id == session_id)
        .where(UserSession.user_id == current_user.id)
        .values(is_revoked=True)
    )
    await session.commit()

    return {"detail": "Session revoked successfully"}