import asyncio
import asyncpg

async def check():
    try:
        conn = await asyncpg.connect('postgresql://postgres.bbiyeqdasvhadagufuqv:Qpst8592889@aws-1-ap-south-1.pooler.supabase.com:5432/postgres')
        print('Connection successful!')
        version = await conn.fetchval('SELECT version')
        print('PostgreSQL version:', version)
        await conn.close()
    except Exception as e:
        print('Connection failed:', e)

asyncio.run(check())
