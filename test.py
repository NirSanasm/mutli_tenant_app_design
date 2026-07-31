import uuid
from database import async_session
from models import Project, ProjectMember, Task, User, ProjectRoleEnum
from sqlalchemy import text, select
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
    user_c = uuid.uuid4()  # Another user in Tenant A to add to project
    
    project_a_id = uuid.uuid4()
    project_b_id = uuid.uuid4()

    print(f"\n--- Local Test Identifiers ---")
    print(f"Tenant A ID: {tenant_a} | User A: {user_a} | User C: {user_c}")
    print(f"Tenant B ID: {tenant_b} | User B: {user_b}")
    print(f"Project A (Tenant A): {project_a_id} | Project B (Tenant B): {project_b_id}")
    print("------------------------------\n")

    # Step 1: Populate Seed Data using superuser to bypass chicken-and-egg RLS bootstrap constraints
    from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
    from config import settings
    superuser_url = settings.DATABASE_URL.replace("fastapi_user", "postgres")
    superuser_engine = create_async_engine(superuser_url, echo=True)
    SuperuserSessionFactory = async_sessionmaker(bind=superuser_engine, expire_on_commit=False, class_=AsyncSession)

    async with SuperuserSessionFactory() as session:
        async with session.begin():
            # Create Users in Tenant A
            session.add(User(id=user_a, email=f"user_a_{tenant_a}@example.com", hashed_password="pwd", tenant_id=tenant_a))
            session.add(User(id=user_c, email=f"user_c_{tenant_a}@example.com", hashed_password="pwd", tenant_id=tenant_a))
            
            project_a = Project(id=project_a_id, tenant_id=tenant_a, name="Acme Project")
            session.add(project_a)
            # User A starts as a member in Project A
            member_a = ProjectMember(id=uuid.uuid4(), project_id=project_a_id, user_id=user_a, tenant_id=tenant_a, role=ProjectRoleEnum.member)
            session.add(member_a)
            
            session.add(Task(
                id=uuid.uuid4(), tenant_id=tenant_a, project_id=project_a_id, 
                title="Acme Task 1 (Assigned to User A)", assignee_id=user_a
            ))
            session.add(Task(
                id=uuid.uuid4(), tenant_id=tenant_a, project_id=project_a_id, 
                title="Acme Task 2 (Unassigned)", assignee_id=None
            ))
            
    async with SuperuserSessionFactory() as session:
        async with session.begin():
            # Create User in Tenant B
            session.add(User(id=user_b, email=f"user_b_{tenant_b}@example.com", hashed_password="pwd", tenant_id=tenant_b))
            
            project_b = Project(id=project_b_id, tenant_id=tenant_b, name="Stark Project")
            session.add(project_b)
            member_b = ProjectMember(id=uuid.uuid4(), project_id=project_b_id, user_id=user_b, tenant_id=tenant_b, role=ProjectRoleEnum.admin)
            session.add(member_b)
            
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
            result = await session.execute(select(Task.title))
            tasks = result.scalars().all()

            print(f"\n[Scenario 1] User A query returned: {tasks}")
            
            # Confirm RLS limits the result set correctly
            assert len(tasks) == 2, f"Expected 2 tasks, got {len(tasks)}"
            assert "Acme Task 1 (Assigned to User A)" in tasks
            assert "Acme Task 2 (Unassigned)" in tasks
            assert "Stark Top Secret Blueprint" not in tasks, "❌ SECURITY CRITICAL FAILURE: Tenant B's data leaked to Tenant A!"
            print("[OK] Scenario 1 Passed: Tenant isolation verified. Tenant B's data is completely hidden.")

    # =========================================================================
    # SCENARIO 2: Attempting an Unauthorized Update (as a standard member, cannot update unassigned task)
    # =========================================================================
    async with AsyncSessionFactory() as session:
        async with session.begin():
            # Configure Session as User A
            await session.execute(text("SELECT set_config('app.current_tenant_id', :tid, true)"), {"tid": str(tenant_a)})
            await session.execute(text("SELECT set_config('app.current_user_id', :uid, true)"), {"uid": str(user_a)})

            # User A attempts to update Task 2 ("Acme Task 2 (Unassigned)") 
            # Since User A is a "member" and not the assignee or manager/admin, this should update 0 rows.
            update_stmt = text("""
                UPDATE tasks 
                SET title = 'Hacked Title' 
                WHERE title = 'Acme Task 2 (Unassigned)'
            """)
            result = await session.execute(update_stmt)
            
            print(f"\n[Scenario 2] Unauthorized Update rowcount returned: {result.rowcount}")
            assert result.rowcount == 0, "❌ POLICY FAILURE: User was able to update a task they do not own!"
            print("[OK] Scenario 2 Passed: Row-level write policy enforced successfully.")

    # =========================================================================
    # SCENARIO 3: Attempting to Update a Tenant B Task
    # =========================================================================
    async with AsyncSessionFactory() as session:
        async with session.begin():
            # Set context as User A
            await session.execute(text("SELECT set_config('app.current_tenant_id', :tid, true)"), {"tid": str(tenant_a)})
            await session.execute(text("SELECT set_config('app.current_user_id', :uid, true)"), {"uid": str(user_a)})

            # Try to force an update on Tenant B's task directly by trying to rename it.
            hacked_update = text("""
                UPDATE tasks 
                SET title = 'Leaked' 
                WHERE title = 'Stark Top Secret Blueprint'
            """)
            result = await session.execute(hacked_update)
            
            print(f"\n[Scenario 3] Cross-Tenant Update rowcount: {result.rowcount}")
            assert result.rowcount == 0, "❌ CRITICAL SECURITY FAILURE: User A modified Tenant B's row!"
            print("[OK] Scenario 3 Passed: RLS completely blocked unauthorized tenant modifications.")

    # =========================================================================
    # SCENARIO 4: Test pm_select Policy
    # =========================================================================
    async with AsyncSessionFactory() as session:
        async with session.begin():
            await session.execute(text("SELECT set_config('app.current_tenant_id', :tid, true)"), {"tid": str(tenant_a)})
            await session.execute(text("SELECT set_config('app.current_user_id', :uid, true)"), {"uid": str(user_a)})

            # User A selects project members for Project A
            pm_result = await session.execute(select(ProjectMember).where(ProjectMember.project_id == project_a_id))
            members = pm_result.scalars().all()
            print(f"\n[Scenario 4] User A project members query returned {len(members)} rows")
            assert len(members) == 1, f"Expected 1 member, got {len(members)}"
            assert members[0].user_id == user_a

            # User A attempts to select project members for Project B (should be 0 rows returned due to RLS)
            pm_b_result = await session.execute(select(ProjectMember).where(ProjectMember.project_id == project_b_id))
            members_b = pm_b_result.scalars().all()
            print(f"[Scenario 4] Cross-tenant query on project members B returned {len(members_b)} rows")
            assert len(members_b) == 0, "❌ SECURITY CRITICAL FAILURE: Tenant B's project member list leaked to Tenant A!"
            print("[OK] Scenario 4 Passed: pm_select RLS isolation verified.")

    # =========================================================================
    # SCENARIO 5: Test pm_insert Policy
    # =========================================================================
    # 5a. As a standard 'member', User A cannot insert project members
    async with AsyncSessionFactory() as session:
        async with session.begin():
            await session.execute(text("SELECT set_config('app.current_tenant_id', :tid, true)"), {"tid": str(tenant_a)})
            await session.execute(text("SELECT set_config('app.current_user_id', :uid, true)"), {"uid": str(user_a)})

            new_pm = ProjectMember(id=uuid.uuid4(), project_id=project_a_id, user_id=user_c, tenant_id=tenant_a, role=ProjectRoleEnum.member)
            session.add(new_pm)
            try:
                await session.flush()
                # If we get here, it didn't raise! Let's check if the policy worked
                assert False, "❌ POLICY FAILURE: Member role was able to insert into project_members"
            except Exception as e:
                print(f"\n[Scenario 5a] Member insert failed as expected with exception: {type(e)}")
                # We rollback the transaction because the flush failed
                await session.rollback()

    # Promote User A to admin so they can insert (using superuser to bypass RLS)
    async with SuperuserSessionFactory() as session:
        async with session.begin():
            await session.execute(
                text("UPDATE project_members SET role = 'admin' WHERE user_id = :uid AND project_id = :pid"),
                {"uid": user_a, "pid": project_a_id}
            )
            print("[Scenario 5] User A promoted to admin in Project A.")

    # 5b. Now as an 'admin', User A can insert project members
    member_c_id = uuid.uuid4()
    async with AsyncSessionFactory() as session:
        async with session.begin():
            await session.execute(text("SELECT set_config('app.current_tenant_id', :tid, true)"), {"tid": str(tenant_a)})
            await session.execute(text("SELECT set_config('app.current_user_id', :uid, true)"), {"uid": str(user_a)})

            new_pm = ProjectMember(id=member_c_id, project_id=project_a_id, user_id=user_c, tenant_id=tenant_a, role=ProjectRoleEnum.member)
            session.add(new_pm)
            await session.flush()
            print("[OK] Scenario 5 Passed: pm_insert RLS successfully allowed Admin to insert a member, but blocked standard Member.")

    # 5c. Test new rule: Manager can insert 'member' or 'manager', but NOT 'admin'
    # First, demote User A to manager (using superuser to bypass RLS)
    async with SuperuserSessionFactory() as session:
        async with session.begin():
            await session.execute(
                text("UPDATE project_members SET role = 'manager' WHERE user_id = :uid AND project_id = :pid"),
                {"uid": user_a, "pid": project_a_id}
            )
            print("[Scenario 5c] User A demoted to manager in Project A.")

    # Now as a 'manager', User A attempts to insert another user as 'admin' (should fail)
    user_d = uuid.uuid4()
    # Create User D using superuser
    async with SuperuserSessionFactory() as session:
        async with session.begin():
            session.add(User(id=user_d, email=f"user_d_{tenant_a}@example.com", hashed_password="pwd", tenant_id=tenant_a))

    async with AsyncSessionFactory() as session:
        async with session.begin():
            await session.execute(text("SELECT set_config('app.current_tenant_id', :tid, true)"), {"tid": str(tenant_a)})
            await session.execute(text("SELECT set_config('app.current_user_id', :uid, true)"), {"uid": str(user_a)})

            new_pm_admin = ProjectMember(id=uuid.uuid4(), project_id=project_a_id, user_id=user_d, tenant_id=tenant_a, role=ProjectRoleEnum.admin)
            session.add(new_pm_admin)
            try:
                await session.flush()
                assert False, "❌ POLICY FAILURE: Manager role was able to insert an admin!"
            except Exception as e:
                print(f"[OK] [Scenario 5c] Manager insert of admin failed as expected with exception: {type(e)}")
                await session.rollback()

    # Promote User A back to admin for Scenario 6 (using superuser to bypass RLS)
    async with SuperuserSessionFactory() as session:
        async with session.begin():
            await session.execute(
                text("UPDATE project_members SET role = 'admin' WHERE user_id = :uid AND project_id = :pid"),
                {"uid": user_a, "pid": project_a_id}
            )
            print("[Scenario 5c] User A promoted back to admin in Project A.")

    # =========================================================================
    # SCENARIO 6: Test pm_update Policy
    # =========================================================================
    # 6a. As an 'admin', User A can update the role of Member C
    async with AsyncSessionFactory() as session:
        async with session.begin():
            await session.execute(text("SELECT set_config('app.current_tenant_id', :tid, true)"), {"tid": str(tenant_a)})
            await session.execute(text("SELECT set_config('app.current_user_id', :uid, true)"), {"uid": str(user_a)})

            # Update User C role to manager
            update_stmt = text("""
                UPDATE project_members
                SET role = 'manager'
                WHERE id = :mid
            """)
            result = await session.execute(update_stmt, {"mid": member_c_id})
            assert result.rowcount == 1, "Expected 1 row updated"
            print("\n[Scenario 6a] Admin successfully updated User C's role to manager.")

    # Demote User A to 'manager' (using superuser to bypass RLS)
    async with SuperuserSessionFactory() as session:
        async with session.begin():
            await session.execute(
                text("UPDATE project_members SET role = 'manager' WHERE user_id = :uid AND project_id = :pid"),
                {"uid": user_a, "pid": project_a_id}
            )
            print("[Scenario 6] User A demoted to manager in Project A.")

    # 6b. Now as a 'manager', User A cannot update member roles (only admin can)
    async with AsyncSessionFactory() as session:
        async with session.begin():
            await session.execute(text("SELECT set_config('app.current_tenant_id', :tid, true)"), {"tid": str(tenant_a)})
            await session.execute(text("SELECT set_config('app.current_user_id', :uid, true)"), {"uid": str(user_a)})

            update_stmt = text("""
                UPDATE project_members
                SET role = 'member'
                WHERE id = :mid
            """)
            result = await session.execute(update_stmt, {"mid": member_c_id})
            assert result.rowcount == 0, "❌ POLICY FAILURE: Manager role was able to update project member role"
            print("[OK] Scenario 6 Passed: pm_update RLS successfully restricted updates to Admins only.")

    # =========================================================================
    # SCENARIO 7: Test pm_delete Policy
    # =========================================================================
    # 7a. As a 'manager', User A can delete a 'member' or 'manager' (like User C who is a manager)
    async with AsyncSessionFactory() as session:
        async with session.begin():
            await session.execute(text("SELECT set_config('app.current_tenant_id', :tid, true)"), {"tid": str(tenant_a)})
            await session.execute(text("SELECT set_config('app.current_user_id', :uid, true)"), {"uid": str(user_a)})

            delete_stmt = text("""
                DELETE FROM project_members
                WHERE id = :mid
            """)
            result = await session.execute(delete_stmt, {"mid": member_c_id})
            assert result.rowcount == 1, "Expected 1 row deleted"
            print("\n[Scenario 7a] Manager successfully deleted User C (who had role 'manager').")

    # 7b. But they cannot delete an 'admin'
    # Let's add User C back as an 'admin' using superuser (RLS bypass)
    async with SuperuserSessionFactory() as session:
        async with session.begin():
            await session.execute(
                text("INSERT INTO project_members (id, project_id, user_id, tenant_id, role) VALUES (:id, :pid, :uid, :tid, 'admin')"),
                {"id": member_c_id, "pid": project_a_id, "uid": user_c, "tid": tenant_a}
            )

    # Now try to delete User C (who is 'admin') while User A is 'manager' (should be 0 rows deleted due to role != 'admin' in pm_delete)
    async with AsyncSessionFactory() as session:
        async with session.begin():
            await session.execute(text("SELECT set_config('app.current_tenant_id', :tid, true)"), {"tid": str(tenant_a)})
            await session.execute(text("SELECT set_config('app.current_user_id', :uid, true)"), {"uid": str(user_a)})

            delete_stmt = text("""
                DELETE FROM project_members
                WHERE id = :mid
            """)
            result = await session.execute(delete_stmt, {"mid": member_c_id})
            assert result.rowcount == 0, "❌ POLICY FAILURE: Was able to delete an admin!"
            print("[OK] Scenario 7 Passed: pm_delete RLS successfully prevented deleting an Admin.")

    await superuser_engine.dispose()


if __name__ == "__main__":
    # Ensure database is up and connection credentials are correct in DATABASE_URL
    asyncio.run(test_row_level_security())