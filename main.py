from fastapi import BackgroundTasks, FastAPI, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text
from datetime import timedelta, datetime
from uuid import UUID, uuid4
from pydantic import BaseModel, EmailStr
from contextlib import asynccontextmanager
from models import ProjectMember, ProjectRoleEnum, UserRoleEnum, InvitationStatusEnum
from database import async_session, engine
from models import Base, User, Task, Project, Invitation
from dependencies import (
    get_password_hash, 
    verify_password, 
    create_access_token, 
    settings,
    get_db,
    get_db_public,
    SecurityContext,
    get_current_user_context
)
import datetime
from utils import generate_invite_token, hash_token, send_invite_email
from sqlalchemy.dialects.postgresql import insert as pg_insert
# @asynccontextmanager
# async def lifespan(app: FastAPI):
#     pass
    # Create tables if they don't exist
    # async with engine.begin() as conn:
    #     await conn.run_sync(Base.metadata.create_all)
    # yield

from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Multi-Tenant Task Platform")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class UserCreate(BaseModel):
    email: EmailStr
    password: str
    tenant_id: UUID
    tenant_name: str

class UserResponse(BaseModel):
    id: UUID
    email: EmailStr
    tenant_id: UUID
    tenant_role: UserRoleEnum | None = None

    class Config:
        from_attributes = True

class TaskCreate(BaseModel):
    title: str
    project_id: UUID
    assignee_id: UUID | None = None

class TaskUpdate(BaseModel):
    title: str | None = None
    status: str | None = None
    assignee_id: UUID | None = None


class InviteCreate(BaseModel):
    email:EmailStr
    tenant_role: UserRoleEnum = UserRoleEnum.not_admin

class InviteAccept(BaseModel):
    token:str
    password: str

class ProjectResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    name: str

    class Config:
        from_attributes = True


class TaskResponse(BaseModel):
    id: UUID
    title: str
    project_id: UUID
    assignee_id: UUID | None
    status: str

    class Config:
        from_attributes = True


class ProjectMemberCreate(BaseModel):
    project_id: UUID
    user_id: UUID
    role: ProjectRoleEnum = ProjectRoleEnum.member

class ProjectMemberUpdate(BaseModel):
    role: ProjectRoleEnum

class ProjectMemberResponse(BaseModel):
    id: UUID
    project_id: UUID
    user_id: UUID
    tenant_id: UUID | None
    role: ProjectRoleEnum

    class Config:
        from_attributes = True


class Token(BaseModel):
    access_token: str
    token_type: str

@app.post("/register", response_model=UserResponse)
async def register(user_in: UserCreate):
    async with async_session() as session:
        # Check if user already exists
        await session.execute(text("SELECT set_config('app.current_tenant_id', :tenant_id, false)"), {"tenant_id": str(user_in.tenant_id)})

        result = await session.execute(select(User).where(User.email == user_in.email))
        user = result.scalar_one_or_none()
        if user:
            raise HTTPException(status_code=400, detail="Email already registered")
        
        new_user = User(
            email=user_in.email,
            hashed_password=get_password_hash(user_in.password),
            tenant_id=user_in.tenant_id,
            tenant_name=user_in.tenant_name
        )
        session.add(new_user)
        await session.commit()
        await session.refresh(new_user)
        return new_user

from fastapi import Form

@app.post("/token", response_model=Token)
async def login_for_access_token(
    form_data: OAuth2PasswordRequestForm = Depends(),
    tenant_id: str = Form(...),
):
    async with async_session() as session:
        # Set tenant context BEFORE querying — this is what makes RLS let the SELECT through
        await session.execute(
            text("SELECT set_config('app.current_tenant_id', :tenant_id, false)"),
            {"tenant_id": tenant_id},
        )

        result = await session.execute(select(User).where(User.email == form_data.username))
        user = result.scalar_one_or_none()

        if not user or not verify_password(form_data.password, user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect email or password",
                headers={"WWW-Authenticate": "Bearer"},
            )

        access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        access_token = create_access_token(
            data={"sub": str(user.id), "tenant_id": str(user.tenant_id)},
            expires_delta=access_token_expires
        )
        return {"access_token": access_token, "token_type": "bearer"}

@app.get("/users/me", response_model=UserResponse)
async def read_users_me(
    current_user_context: SecurityContext = Depends(get_current_user_context),
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(select(User).where(User.id == UUID(current_user_context.user_id)))
    user = result.scalar_one_or_none()
    return user

@app.get("/users", response_model=list[UserResponse])
async def get_tenant_users(
    db: AsyncSession = Depends(get_db),
    current_user_context: SecurityContext = Depends(get_current_user_context)
):
    result = await db.execute(select(User))
    return result.scalars().all()

@app.get("/projects", response_model=list[ProjectResponse])
async def get_projects(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Project))
    return result.scalars().all()


@app.get("/projects/{project_id}", response_model=ProjectResponse)
async def get_project(
    project_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Fetch a single project by ID.

    RLS enforces tenant isolation — a project belonging to another tenant
    returns 404 (not 403) to avoid leaking existence information.
    """
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found or you do not have access",
        )
    return project


@app.post("/create_project")
async def create_project(name:str, db: AsyncSession = Depends(get_db), current_user_context: SecurityContext = Depends(get_current_user_context)):
    from models import Project
    new_project = Project(
        name=name,
        tenant_id=UUID(current_user_context.tenant_id)
    )
    # Ensure the new project gets an ID before committing
    db.add(new_project)
    await db.flush()  # Flush to get the new project ID 
    new_project_member = ProjectMember(
        project_id=new_project.id,
        user_id=UUID(current_user_context.user_id)
    )
    db.add(new_project_member)
    await db.commit()
    await db.refresh(new_project)
    return new_project


# PROJECT MEMBER SECTION

@app.get("/projects/{project_id}/members", response_model=list[ProjectMemberResponse])
async def get_project_members(
    project_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    # First check if project exists and is accessible
    project_result = await db.execute(select(Project).where(Project.id == project_id))
    project = project_result.scalar_one_or_none()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found or you do not have access"
        )
    
    # Query project members
    result = await db.execute(
        select(ProjectMember).where(ProjectMember.project_id == project_id)
    )
    members = result.scalars().all()
    return members


@app.get("/project_members/{member_id}", response_model=ProjectMemberResponse)
async def get_project_member(
    member_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(ProjectMember).where(ProjectMember.id == member_id)
    )
    member = result.scalar_one_or_none()
    if not member:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project member not found or you do not have access"
        )
    return member


@app.post("/project_members", response_model=ProjectMemberResponse, status_code=status.HTTP_201_CREATED)
async def add_project_member(
    member_in: ProjectMemberCreate,
    db: AsyncSession = Depends(get_db),
    current_user_context: SecurityContext = Depends(get_current_user_context)
):
    # Check if the project exists (and user can see it under RLS)
    project_result = await db.execute(
        select(Project).where(Project.id == member_in.project_id)
    )
    project = project_result.scalar_one_or_none()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found or you do not have access"
        )

    # Check if current user is admin/manager in the project
    current_user_member_result = await db.execute(
        select(ProjectMember).where(
            ProjectMember.project_id == member_in.project_id,
            ProjectMember.user_id == UUID(current_user_context.user_id)
        )
    )
    current_user_member = current_user_member_result.scalar_one_or_none()
    if not current_user_member or current_user_member.role not in [ProjectRoleEnum.admin, ProjectRoleEnum.manager]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to add members to this project"
        )

    # Managers can only insert 'member' or 'manager', never 'admin'
    if current_user_member.role == ProjectRoleEnum.manager and member_in.role == ProjectRoleEnum.admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Managers are not authorized to add admins to the project"
        )

    # Check if target user exists in the tenant
    user_result = await db.execute(
        select(User).where(User.id == member_in.user_id)
    )
    target_user = user_result.scalar_one_or_none()
    if not target_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The user to add was not found in your tenant"
        )

    # Check if already a member
    existing_member_result = await db.execute(
        select(ProjectMember).where(
            ProjectMember.project_id == member_in.project_id,
            ProjectMember.user_id == member_in.user_id
        )
    )
    if existing_member_result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User is already a member of this project"
        )

    new_member = ProjectMember(
        project_id=member_in.project_id,
        user_id=member_in.user_id,
        role=member_in.role,
        tenant_id=UUID(current_user_context.tenant_id)
    )
    db.add(new_member)
    try:
        await db.commit()
        await db.refresh(new_member)
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database error while adding member: {str(e)}"
        )
    return new_member


@app.put("/project_members/{member_id}", response_model=ProjectMemberResponse)
async def update_project_member(
    member_id: UUID,
    member_in: ProjectMemberUpdate,
    db: AsyncSession = Depends(get_db),
    current_user_context: SecurityContext = Depends(get_current_user_context)
):
    # Retrieve the project member
    result = await db.execute(
        select(ProjectMember).where(ProjectMember.id == member_id)
    )
    member = result.scalar_one_or_none()
    if not member:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project member not found or you do not have access"
        )

    # Check if current user is admin in the project
    current_user_member_result = await db.execute(
        select(ProjectMember).where(
            ProjectMember.project_id == member.project_id,
            ProjectMember.user_id == UUID(current_user_context.user_id)
        )
    )
    current_user_member = current_user_member_result.scalar_one_or_none()
    if not current_user_member or current_user_member.role != ProjectRoleEnum.admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admins can update project member roles"
        )

    # Perform update
    member.role = member_in.role
    try:
        await db.commit()
        await db.refresh(member)
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database error while updating member: {str(e)}"
        )
    return member


@app.delete("/project_members/{member_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project_member(
    member_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user_context: SecurityContext = Depends(get_current_user_context)
):
    # Retrieve the project member
    result = await db.execute(
        select(ProjectMember).where(ProjectMember.id == member_id)
    )
    member = result.scalar_one_or_none()
    if not member:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project member not found or you do not have access"
        )

    # Check if current user is admin/manager in the project
    current_user_member_result = await db.execute(
        select(ProjectMember).where(
            ProjectMember.project_id == member.project_id,
            ProjectMember.user_id == UUID(current_user_context.user_id)
        )
    )
    current_user_member = current_user_member_result.scalar_one_or_none()
    if not current_user_member or current_user_member.role not in [ProjectRoleEnum.admin, ProjectRoleEnum.manager]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admins and managers can remove project members"
        )

    # Check if target member being deleted has the role admin
    if member.role == ProjectRoleEnum.admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Members with the admin role cannot be removed from the project"
        )

    # Perform deletion
    try:
        await db.delete(member)
        await db.commit()
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database error while deleting member: {str(e)}"
        )


# TASK SECTION

@app.get("/tasks", response_model=list[TaskResponse])
async def get_tasks(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Task))
    return result.scalars().all()


@app.get("/tasks/{task_id}", response_model=TaskResponse)
async def get_task(
    task_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Fetch a single task by ID.

    RLS enforces both tenant isolation and project membership — a task from
    another tenant or a project the caller is not a member of returns 404.
    """
    result = await db.execute(select(Task).where(Task.id == task_id))
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found or you do not have access",
        )
    return task


@app.post("/tasks", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
async def add_task_to_project(
    task_in: TaskCreate,
    db: AsyncSession = Depends(get_db),
    current_user_context: SecurityContext = Depends(get_current_user_context)
):
    
    project_result = await db.execute(
        select(Project).where(Project.id == task_in.project_id)
    )
    project = project_result.scalar_one_or_none()
    
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    if str(project.tenant_id) != current_user_context.tenant_id:
        raise HTTPException(status_code=403, detail="Project does not belong to your tenant")
        
    user_member_result = await db.execute(
        select(ProjectMember).where(
            ProjectMember.project_id == task_in.project_id,
            ProjectMember.user_id == current_user_context.user_id
        )
    )
    if not user_member_result.scalar_one_or_none():
        raise HTTPException(status_code=403, detail="You are not a member of this project")

    if task_in.assignee_id:
        assignee_result = await db.execute(select(ProjectMember).where(
            ProjectMember.project_id == task_in.project_id,
            ProjectMember.user_id == task_in.assignee_id
        ))
        if not assignee_result.scalar_one_or_none():
            raise HTTPException(status_code=400, detail="Assignee is not a member of the project")

    new_task = Task(
        title=task_in.title,
        project_id=task_in.project_id,
        tenant_id=UUID(current_user_context.tenant_id),
        assignee_id=task_in.assignee_id,
       
    )

    db.add(new_task)
    
    try:
        await db.commit()
        await db.refresh(new_task)
    except Exception as e:
        await db.rollback()
        import logging
        logging.error(f"Database error while creating task: {e}", exc_info=True)
        
        raise HTTPException(status_code=500, detail=f"Failed to create task: {str(e)}")

    return new_task 


@app.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_task(
    task_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user_context: SecurityContext = Depends(get_current_user_context)
):
    result = await db.execute(select(Task).where(Task.id == task_id))
    task = result.scalar_one_or_none()

    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    if str(task.tenant_id) != current_user_context.tenant_id:
        raise HTTPException(status_code=403, detail="Task does not belong to your tenant")

    member_result = await db.execute(
        select(ProjectMember).where(
            ProjectMember.project_id == task.project_id,
            ProjectMember.user_id == current_user_context.user_id
        )
    )

    member = member_result.scalar_one_or_none()

    if member is None:
        raise HTTPException(
            status_code=403,
            detail="You are not a member of this project"
        )

    if member.role not in [ProjectRoleEnum.manager, ProjectRoleEnum.admin]:
        raise HTTPException(
            status_code=403,
            detail="You are not authorized to delete this task"
        )

    await db.delete(task)
    await db.commit()


@app.put("/tasks/{task_id}", response_model=TaskResponse)
async def update_task(
    task_id: UUID,
    task_in: TaskUpdate,
    db: AsyncSession = Depends(get_db),
    current_user_context: SecurityContext = Depends(get_current_user_context)
):
    result = await db.execute(
        select(Task).where(Task.id == task_id)
    )
    task = result.scalar_one_or_none()

    if task is None:
        raise HTTPException(404, "Task not found")

    member = (
        await db.execute(
            select(ProjectMember).where(
                ProjectMember.project_id == task.project_id,
                ProjectMember.user_id == current_user_context.user_id,
            )
        )
    ).scalar_one_or_none()

    if member is None:
        raise HTTPException(
            403,
            "You are not a member of this project"
        )

    if task_in.assignee_id is not None:
        assignee = (
            await db.execute(
                select(ProjectMember).where(
                    ProjectMember.project_id == task.project_id,
                    ProjectMember.user_id == task_in.assignee_id,
                )
            )
        ).scalar_one_or_none()

        if assignee is None:
            raise HTTPException(
                400,
                "Assignee is not a member of the project"
            )

        if (
            task_in.assignee_id != task.assignee_id
            and member.role not in (
                ProjectRoleEnum.manager,
                ProjectRoleEnum.admin,
            )
        ):
            raise HTTPException(
                403,
                "Only managers and admins can change the assignee"
            )

    task.title = task_in.title
    task.assignee_id = task_in.assignee_id
    task.status = task_in.status

    await db.commit()
    await db.refresh(task)

    return task



@app.post('/invitations')
async def create_invitation(
    payload: InviteCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: SecurityContext = Depends(get_current_user_context)
):
    # query if user is admin in the tenant
    result = await db.execute(
        select(ProjectMember).where(
            ProjectMember.user_id == UUID(current_user.user_id),
            ProjectMember.role == ProjectRoleEnum.admin
        )
    )

    admin_member = result.scalar_one_or_none()
    if not admin_member:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admins can create invitations"
        )

    existing = await db.execute(
        select(User).where(
            User.email == payload.email
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User with this email already exists"
        )
    raw_token, token_hash = generate_invite_token()
    expires_at = datetime.datetime.utcnow() + timedelta(days=7)

    stmt = (pg_insert(Invitation).values(
        tenant_id = current_user.tenant_id,
        email = payload.email,
        tenant_role = payload.tenant_role,
        invited_by = current_user.user_id,
        token_hash = token_hash,
        status = InvitationStatusEnum.pending,
        expires_at = expires_at,
        created_at = datetime.datetime.utcnow(),
    )
    .on_conflict_do_update(
        index_elements=["tenant_id", "email"],
        index_where=text("status = 'pending'"),
        set_ = {"token_hash":token_hash, "expires_at":expires_at},
    )


    )

    await db.execute(stmt)
    await db.commit()

    background_tasks.add_task(send_invite_email, payload.email, raw_token)
    return {"message":"Invitation sent"}


@app.post('/invitation/accept')
async def accept_invitation(payload: InviteAccept, db: AsyncSession = Depends(get_db_public)):
    token_hash = hash_token(payload.token)
    hashed_pw = get_password_hash(payload.password)

    try:
        result = await db.execute(
            text("SELECT * FROM app.accept_invitation(:token_hash, :hashed_password)"),
            {"token_hash": token_hash, "hashed_password": hashed_pw},
        )
        row = result.one()
        await db.commit()
    except DBAPIError as e:
        await db.rollback()
        code = getattr(e.orig, "sqlstate", None)
        if code == "P0001":
            raise HTTPException(400, "Invalid or already used invitation")
        if code == "P0002":
            raise HTTPException(400, "Invitation has expired")
        if code == "P0003":
            raise HTTPException(409, "A user with this email already exists")
        raise

    return {"message": "account created", "user_id": row.user_id}