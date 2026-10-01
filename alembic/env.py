from logging.config import fileConfig
import asyncio

from sqlalchemy import pool
from sqlalchemy.ext.asyncio import async_engine_from_config

from alembic import context

# Alembic Config object
config = context.config

# Logging setup
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Models metadata for autogenerate
from models import Base
target_metadata = Base.metadata

from config import settings
import os

# Runtime app URL (fastapi_user) — used only for offline SQL generation.
ASYNC_URL = settings.DATABASE_URL  # e.g. postgresql+asyncpg://fastapi_user:...

# Migrations need DDL privileges (CREATE TABLE, ALTER TABLE, etc.).
# fastapi_user is a restricted runtime user; use the postgres superuser for migrations.
# You can override via env var ALEMBIC_DB_URL if needed.
MIGRATION_URL = os.environ.get(
    "ALEMBIC_DB_URL",
    ASYNC_URL.replace("fastapi_user:cubeten", "postgres:cubeten", 1),  # swap to superuser
)

# Offline mode uses the async dialect directly — no driver connection needed
SYNC_URL = ASYNC_URL  # kept for reference; offline uses MIGRATION_URL


def run_migrations_offline() -> None:
    """
    Offline mode: emit SQL to stdout without a live connection.
    Uses the async URL directly — asyncpg dialect can render SQL without connecting.
    """
    context.configure(
        url=MIGRATION_URL,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection):
    """Called inside run_sync — runs in a synchronous context."""
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        # Include schemas if needed:
        # include_schemas=True,
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    """
    Online mode: use the async engine so asyncpg works without greenlet errors.
    run_sync() bridges async → sync for Alembic's internal logic.
    """
    configuration = config.get_section(config.config_ini_section, {})
    # Use the privileged superuser URL for DDL operations
    configuration["sqlalchemy.url"] = MIGRATION_URL

    connectable = async_engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
