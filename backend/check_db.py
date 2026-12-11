from sqlalchemy import create_engine
engine = create_engine("postgresql+asyncpg://recon_user:recon_dev_password@db:5432/recon")
conn = engine.connect()
result = conn.execute("SELECT 1").scalar()
print(f"Database connected: {result == 1}")
conn.close()