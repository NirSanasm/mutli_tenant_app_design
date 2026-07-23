import uuid
from database import async_session
from models import Project, ProjectMember, Task
from sqlalchemy import text
import asyncio

AsyncSessionFactory = async_session
# ==========================================
# 4. INTEGRATION TEST EXECUTION
# ==========================================
async def test_row_level_security():
    # Generate unique contexts
    tenant_a = uuid.uuid4()
    tenant_b = uuid.uuid4()
    
    user_a = uuid.uuid4()  # Member of project in Tenant A
    user_b = uuid.uuid4()  # Standard User in Tenant B
    
    project_a_id = uuid.uuid4()
    project_b_id = uuid.uuid4()

    print(f"\n--- Local Test Identifiers ---")
    print(f"Tenant A ID: {tenant_a} | User A (Tenant A member): {user_a}")
    print(f"Tenant B ID: {tenant_b} | User B (Tenant B member): {user_b}")
    print(f"Project A (Tenant A): {project_a_id} | Project B (Tenant B): {project_b_id}")
    print("------------------------------\n")

    # Step 1: Populate Seed Data (No RLS active during table population because we run without context variables)
    async with AsyncSessionFactory() as session:
        async with session.begin():
            # Create Projects
            session.add(Project(id=project_a_id, tenant_id=tenant_a, name="Acme Project"))
            session.add(Project(id=project_b_id, tenant_id=tenant_b, name="Stark Project"))
            
            # Setup Project Memberships
            session.add(ProjectMember(project_id=project_a_id, user_id=user_a))
            session.add(ProjectMember(project_id=project_b_id, user_id=user_b))
            
            # Setup Tasks
            # Task 1: Tenant A, Assigned to User A
            session.add(Task(
                id=uuid.uuid4(), tenant_id=tenant_a, project_id=project_a_id, 
                title="Acme Task 1 (Assigned to User A)", assignee_id=user_a
            ))
            # Task 2: Tenant A, Unassigned but belongs to Project A
            session.add(Task(
                id=uuid.uuid4(), tenant_id=tenant_a, project_id=project_a_id, 
                title="Acme Task 2 (Unassigned)", assignee_id=None
            ))
            # Task 3: Tenant B, Assigned to User B
            session.add(Task(
                id=uuid.uuid4(), tenant_id=tenant_b, project_id=project_b_id, 
                title="Stark Top Secret Blueprint", assignee_id=user_b
            ))
            
    print("Seed data committed successfully.")

    # =========================================================================
    # SCENARIO 1: Read Database simulating Tenant A & User A's session context
    # =========================================================================
    async with AsyncSessionFactory() as session:
        async with session.begin():
            # Inject session security variables (just like the FastAPI dependencies do)
            await session.execute(text("SELECT set_config('app.current_tenant_id', :tid, true)"), {"tid": str(tenant_a)})
            await session.execute(text("SELECT set_config('app.current_user_id', :uid, true)"), {"uid": str(user_a)})

            # Query the table using standard SELECT query.
            # RLS intercepts this query and appends: 
            # WHERE tenant_id = current_tenant_id AND (user_id is a project member)
            result = await session.execute(text("SELECT title FROM tasks"))
            tasks = result.scalars().all()

            print(f"\n[Scenario 1] User A query returned: {tasks}")
            
            # Confirm RLS limits the result set correctly
            assert len(tasks) == 2, f"Expected 2 tasks, got {len(tasks)}"
            assert "Acme Task 1 (Assigned to User A)" in tasks
            assert "Acme Task 2 (Unassigned)" in tasks
            assert "Stark Top Secret Blueprint" not in tasks, "❌ SECURITY CRITICAL FAILURE: Tenant B's data leaked to Tenant A!"
            print("✔ Scenario 1 Passed: Tenant isolation verified. Tenant B's data is completely hidden.")

    # # =========================================================================
    # # SCENARIO 2: Attempting an Unauthorized Update
    # # =========================================================================
    # async with AsyncSessionFactory() as session:
    #     async with session.begin():
    #         # Configure Session as User A
    #         await session.execute(text("SELECT set_config('app.current_tenant_id', :tid, true)"), {"tid": str(tenant_a)})
    #         await session.execute(text("SELECT set_config('app.current_user_id', :uid, true)"), {"uid": str(user_a)})

    #         # User A attempts to update Task 2 ("Acme Task 2 (Unassigned)") 
    #         # Our update policy states: only tasks where assignee_id == user_id can be updated by that user
    #         # Thus, updating an unassigned task should modify 0 rows under RLS.
    #         update_stmt = text("""
    #             UPDATE tasks 
    #             SET title = 'Hacked Title' 
    #             WHERE title = 'Acme Task 2 (Unassigned)'
    #         """)
    #         result = await session.execute(update_stmt)
            
    #         print(f"\n[Scenario 2] Unauthorized Update rowcount returned: {result.rowcount}")
    #         assert result.rowcount == 0, "❌ POLICY FAILURE: User was able to update a task they do not own!"
    #         print("✔ Scenario 2 Passed: Row-level write policy enforced successfully.")


    # # =========================================================================
    # # SCENARIO 3: Attempting to Update a Tenant B Task
    # # =========================================================================
    # async with AsyncSessionFactory() as session:
    #     async with session.begin():
    #         # Set context as User A
    #         await session.execute(text("SELECT set_config('app.current_tenant_id', :tid, true)"), {"tid": str(tenant_a)})
    #         await session.execute(text("SELECT set_config('app.current_user_id', :uid, true)"), {"uid": str(user_a)})

    #         # Try to force an update on Tenant B's task directly by trying to rename it.
    #         hacked_update = text("""
    #             UPDATE tasks 
    #             SET title = 'Leaked' 
    #             WHERE title = 'Stark Top Secret Blueprint'
    #         """)
    #         result = await session.execute(hacked_update)
            
    #         print(f"\n[Scenario 3] Cross-Tenant Update rowcount: {result.rowcount}")
    #         assert result.rowcount == 0, "❌ CRITICAL SECURITY FAILURE: User A modified Tenant B's row!"
    #         print("✔ Scenario 3 Passed: RLS completely blocked unauthorized tenant modifications.")


if __name__ == "__main__":
    # Ensure database is up and connection credentials are correct in DATABASE_URL
    asyncio.run(test_row_level_security())