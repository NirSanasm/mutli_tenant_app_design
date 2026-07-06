from database import engine
from models import Base
from sqlalchemy import text
import asyncio
# ==========================================
# 3. SCHEMA INITIALIZATION & POLICY SETUP
# ==========================================
async def setup_database_schema():
    """Drops and recreates schema tables, then manually injects RLS rules."""
    async with engine.begin() as conn:
        print("Cleaning old tables...")
        await conn.run_sync(Base.metadata.drop_all)
        print("Creating fresh schema tables...")
        await conn.run_sync(Base.metadata.create_all)

        print("Enabling Row Level Security policies on tables...")
        
        # 1. Enable RLS and force it for the owner/superuser (crucial for local verification tests)
        await conn.execute(text("ALTER TABLE tasks ENABLE ROW LEVEL SECURITY;"))
        await conn.execute(text("ALTER TABLE tasks FORCE ROW LEVEL SECURITY;"))

        # 2. Create the immutable restrictive Tenant Isolation policy
        await conn.execute(text("""
            CREATE POLICY tenant_isolation_tasks_policy
                ON tasks
                AS RESTRICTIVE
                USING (tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid);
        """))

        # 3. Create permissive RBAC rules (Users can only view tasks of projects they are members of)
        await conn.execute(text("""
            CREATE POLICY rbac_select_tasks_policy
                ON tasks
                FOR SELECT
                USING (
                    EXISTS (
                        SELECT 1 FROM project_members pm
                        WHERE pm.user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
                          AND pm.project_id = tasks.project_id
                    )
                );
        """))

        # 4. Create update policy (Users can only update tasks explicitly assigned to them)
        await conn.execute(text("""
            CREATE POLICY rbac_update_tasks_policy
                ON tasks
                FOR UPDATE
                USING (
                    assignee_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
                );
        """))
        
    print("✔ Database schema & policies initialized successfully.")

if __name__ == "__main__":
    # Ensure database is up and connection credentials are correct in DATABASE_URL
    asyncio.run(setup_database_schema())