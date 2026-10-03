"""
init_db.py — Local development helper (NOT used in production)

In production, database setup is driven entirely by:
  1. db/roles/001_create_roles.sql  (run once by a superuser via psql)
  2. alembic upgrade head            (run by CI/CD on every deploy)

This script is a convenience shortcut for local dev:
  - Drops and recreates all tables
  - Stamps the Alembic version table to match

Usage:
    python init_db.py

WARNING: This drops ALL DATA. Never run against a production database.
"""
import asyncio
import subprocess
import sys
from database import engine
from models import Base


async def drop_and_create_tables() -> None:
    print("⚠️  Dropping all tables...")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

    print("✅  Creating fresh tables...")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


def stamp_alembic() -> None:
    """Mark the database as being at the head revision without running migrations."""
    print("🔖  Stamping Alembic version table to head...")
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "stamp", "head"],
        capture_output=True, text=True
    )
    if result.returncode != 0:
        print(f"❌  Alembic stamp failed:\n{result.stderr}")
        sys.exit(1)
    print(result.stdout)


if __name__ == "__main__":
    print(
        "\n⚠️  WARNING: This will DROP ALL DATA in the database.\n"
        "   Press Ctrl+C within 3 seconds to cancel...\n"
    )
    import time
    time.sleep(3)

    asyncio.run(drop_and_create_tables())
    stamp_alembic()
    print("\n✅  Local database reset complete.")
    print("   Run 'alembic upgrade head' to apply all schema changes properly.\n")
