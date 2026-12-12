import asyncio
import asyncpg

async def check():
    conn = await asyncpg.connect('postgresql://postgres.bbiyeqdasvhadagufuqv:Qpst8592889@aws-1-ap-south-1.pooler.supabase.com:5432/postgres')
    result = await conn.fetch('SELECT version()')
    print('PostgreSQL version:', result[0]['version'])
    # Check if our tables exist
    result2 = await conn.fetch("SELECT table_name FROM information_schema.tables WHERE table_schema='public' LIMIT 5")
    print('Tables:', [r['table_name'] for r in result2])
    await conn.close()

asyncio.run(check())
