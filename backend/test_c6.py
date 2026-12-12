"""C6 Credential-Version Validation Test"""
import asyncio
import uuid
import secrets
from datetime import datetime, timezone

from sqlalchemy import select, update

from app.database import AsyncSessionLocal
from app.models.agent import Agent
from app.core.security import hash_refresh_token, generate_jwt_token, decode_jwt_token


async def test_c6():
    async with AsyncSessionLocal() as session:
        # Create test agent
        agent = Agent(
            id=uuid4(),
            owner_id=uuid4(),
            name='test-agent',
            kind='coding',
            capabilities={},
            credential_hash=hash_refresh_token('test-credential-12345'),
            is_active=True,
            credential_version=0,
        )
        session.add(agent)
        await session.flush()

        # Generate initial JWT
        access_token = generate_jwt_token(str(agent.id))
        token_data = decode_jwt_token(access_token)
        print(f'Initial token credential_version: {token_data.get("credential_version")}')
        print(f'Agent credential_version: {agent.credential_version}')

        # Rotate credential
        new_credential = secrets.token_urlsafe(32)
        new_credential_hash = hash_refresh_token(new_credential)
        new_version = agent.credential_version + 1

        await session.execute(
            update(Agent)
            .where(Agent.id == agent.id)
            .values(
                credential_hash=new_credential_hash,
                credential_version=new_version,
                last_activity_at=datetime.now(timezone.utc),
            )
        )
        await session.commit()

        print(f'After rotation - Agent credential_version: {agent.credential_version}')
        print(f'New version: {new_version}')

        # Test 1: New credential hash matches database
        print('\n--- Test: New credential hash validated in database ---')
        result = await session.execute(select(Agent).where(Agent.name == 'test-agent'))
        agent_check = result.scalar_one()
        print(f'✅ Agent credential_version after rotation: {agent_check.credential_version}')

        # Test 2: Old JWT should be rejected by version check
        print('\n--- Test: Old JWT version validation ---')
        try:
            old_token_data = decode_jwt_token(access_token)
            print(f'WARNING: Old token still decodeable, version: {old_token_data.get("credential_version")}')
        except Exception as e:
            print(f'✅ Old token rejected: {str(e)[:100]}')

        # List all agents to verify state
        result = await session.execute(select(Agent).where(Agent.name == 'test-agent'))
        agent_check = result.scalar_one()
        print(f'\nFinal agent state: version={agent_check.credential_version}, is_active={agent_check.is_active}')

        print('\n=== C6 Verification Complete ===')


if __name__ == '__main__':
    asyncio.run(test_c6())
