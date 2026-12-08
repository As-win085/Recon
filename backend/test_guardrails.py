import asyncio
from httpx import AsyncClient

async def test():
    async with AsyncClient(base_url='http://localhost:8000') as client:
        # Test health
        r = await client.get('/health')
        print('Health:', r.json())
        # Test evaluate
        r = await client.post(
            '/api/guardrails/evaluate',
            json={
                'message': 'Can I deploy my billing fix to production this Friday?',
                'actor': 'maya'
            }
        )
        print('Evaluate status:', r.status_code)
        if r.status_code == 200:
            data = r.json()
            print('Decision:', data.get('decision'))
            print('Intent:', data.get('intent'))
            print('Explanation:', data.get('explanation')[:200] if data.get('explanation') else 'N/A')
            print('Matched policies:', len(data.get('matched_policies', [])))
            print('Reasons:', len(data.get('reasons', [])))
        else:
            print('Error:', r.text)
        # Test audit list
        r = await client.get('/api/guardrails/audit')
        print('Audit list status:', r.status_code)
        if r.status_code == 200:
            print('Audit entries:', len(r.json()))

asyncio.run(test())