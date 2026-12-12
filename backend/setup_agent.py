import uuid
import asyncio
from sqlalchemy import text
from app.database import AsyncSessionLocal, engine
from app.models import User, Organization, OrganizationMember
from app.core.security import hash_refresh_token, generate_jwt_token
from app.models.agent import Agent


async def setup_agent():
    async with AsyncSessionLocal() as session:
        # Create user
        user = User(
            id=uuid.uuid4(),
            email="test@example.com",
            hashed_password="not-used-in-tests",
            is_active=True,
            is_superuser=False,
        )
        session.add(user)
        await session.flush()

        # Create organization
        org = Organization(id=uuid.uuid4(), name="Test Org", creator_id=user.id)
        session.add(org)
        await session.flush()

        # Create organization member
        member = OrganizationMember(
            organization_id=org.id,
            user_id=user.id,
            role="admin",
            status="active",
        )
        session.add(member)
        await session.flush()

        # Create agent with credential
        credential = "test-credential-12345"
        credential_hash = hash_refresh_token(credential)

        agent_obj = Agent(
            id=uuid.uuid4(),
            owner_id=user.id,
            name="mcp-test-agent",
            kind="coding",
            capabilities={},
            credential_hash=credential_hash,
            is_active=True,
        )
        session.add(agent_obj)
        await session.flush()

        # Generate JWT token
        access_token = generate_jwt_token(str(agent_obj.id))

        print(f"User ID: {user.id}")
        print(f"Organization ID: {org.id}")
        print(f"Agent ID: {agent_obj.id}")
        print(f"Credential: {credential}")
        print(f"Auth Token: Bearer {access_token}")

        await session.commit()
        print("\nAgent setup complete!")


asyncio.run(setup_agent())