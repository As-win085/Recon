import asyncio
import asyncpg

async def check():
    conn = await asyncpg.connect('postgresql://postgres.bbiyeqdasvhadagufuqv:Qpst8592889@aws-1-ap-south-1.pooler.supabase.com:5432/postgres')
    
    # Check for key tables from migrations
    tables = await conn.fetch("SELECT table_name FROM information_schema.tables WHERE table_schema='public' ORDER BY table_name")
    table_names = [r['table_name'] for r in tables]
    print('Tables:', table_names)
    
    # Check for specific tables that migrations would create
    expected_tables = ['agents', 'policies', 'guardrail_audit_logs']
    for t in expected_tables:
        exists = t in table_names
        print(f'Table {t}: {"EXISTS" if exists else "MISSING"}')
    
    # Check alembic version
    try:
        result = await conn.fetch("SELECT * FROM alembic_version")
        print('alembic_version:', result)
    except Exception as e:
        print('alembic_version error:', e)
    
    await conn.close()

asyncio.run(check())
