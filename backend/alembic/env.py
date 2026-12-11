import asyncio
import os
import sys

# env.py lives at backend/alembic/env.py; add backend/ to the import path.
BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT_DIR = os.path.dirname(BACKEND_DIR)
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

# Explicitly load .env from project root so system env vars don't override
from dotenv import load_dotenv
for env_path in [os.path.join(ROOT_DIR, ".env"), os.path.join(BACKEND_DIR, ".env")]:
    if os.path.exists(env_path):
        load_dotenv(env_path, override=True)
        break

from alembic import context
from sqlalchemy import create_engine, pool
from sqlalchemy.engine import Connection

# target_metadata is intentionally None: this project uses hand-written
# migrations rather than autogenerate.
target_metadata = None

config = context.config


def _database_url() -> str:
    url = config.get_main_option("sqlalchemy.url") or ""
    if not url:
        from app.config import settings

        url = settings.database_url
    return url


def _sync_url(url: str) -> str:
    """Alembic's generic engine needs a synchronous driver."""
    if url.startswith("postgresql+asyncpg://"):
        return url.replace("postgresql+asyncpg://", "postgresql+psycopg://", 1)
    return url


def run_migrations_offline() -> None:
    url = _sync_url(_database_url())
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    # Tests may inject an existing connection.
    connectable = config.attributes.get("connection", None)
    if connectable is not None:
        do_run_migrations(connectable)
        return

    url = _database_url()

    if url.startswith("postgresql+asyncpg://"):
        from sqlalchemy.ext.asyncio import create_async_engine

        async def run_async() -> None:
            engine = create_async_engine(url, poolclass=pool.NullPool)
            try:
                async with engine.connect() as connection:
                    await connection.run_sync(do_run_migrations)
            finally:
                await engine.dispose()

        asyncio.run(run_async())
        return

    engine = create_engine(_sync_url(url), poolclass=pool.NullPool)
    with engine.connect() as connection:
        do_run_migrations(connection)
    engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
