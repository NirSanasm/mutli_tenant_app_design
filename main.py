import re
from fastapi import BackgroundTasks, FastAPI, Depends, HTTPException, status, Request, Header, Form
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text
from datetime import timedelta, datetime, timezone
from uuid import UUID, uuid4
from pydantic import BaseModel, EmailStr
from contextlib import asynccontextmanager
from models import ProjectMember, ProjectRoleEnum, UserRoleEnum, InvitationStatusEnum
from database import async_session, engine
from models import Base, User, Task, Project, Invitation, Tenant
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
import datetime as dt_module  # used only for datetime.datetime.utcnow() in invitations
from utils import generate_invite_token, hash_token, send_invite_email
from sqlalchemy.dialects.postgresql import insert as pg_insert


def slugify_subdomain(text: str) -> str:
    """Generate a clean URL-friendly subdomain slug (lowercase alphanumeric and hyphens)."""
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:63] if slug else "workspace"


def extract_subdomain(request: Request, x_tenant_slug: str | None = None) -> str | None:
    """Extract tenant subdomain from headers or Host.
    
    Priority:
    1. Explicit X-Tenant-Slug header (useful for dev proxies, test suites, API clients)
    2. X-Forwarded-Host header (when behind reverse proxy like Nginx or Vite)
    3. Host header (direct subdomain access, e.g. acme.localhost:5173 -> acme)
    """
    if x_tenant_slug and x_tenant_slug.strip():
        return x_tenant_slug.strip().lower()

    host = request.headers.get("x-forwarded-host") or request.headers.get("host") or ""
    host = host.split(":")[0].strip().lower()
    parts = host.split(".")

    # e.g., acme.localhost -> acme
    if len(parts) >= 2 and parts[-1] == "localhost" and parts[0] != "localhost":
        return parts[0]
    # e.g., acme.myplatform.com -> acme
    if len(parts) >= 3 and parts[0] not in ("www", "api", "app"):
        return parts[0]

    return None


from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Multi-Tenant Task Platform")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class TenantResponse(BaseModel):
    id: UUID
    name: str
    subdomain: str

    class Config:
        from_attributes = True


class UserCreate(BaseModel):
    email: EmailStr
    password: str
    tenant_name: str
    subdomain: str | None = None
    tenant_id: UUID | None = None


class UserResponse(BaseModel):
    id: UUID
    email: EmailStr
    tenant_id: UUID
    tenant_role: UserRoleEnum | None = None
    tenant_name: str | None = None
    tenant_subdomain: str | None = None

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

@app.get("/tenants/by-subdomain/{subdomain}", response_model=TenantResponse)
async def get_tenant_by_subdomain(subdomain: str, db: AsyncSession = Depends(get_db_public)):
    """Public lookup endpoint: resolve organization details from a subdomain."""
    clean_subdomain = subdomain.strip().lower()
    result = await db.execute(
        select(Tenant).where(Tenant.subdomain == clean_subdomain)
    )
    tenant = result.scalar_one_or_none()
    if not tenant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Organization with workspace '{clean_subdomain}' was not found.",
        )
    return tenant


@app.get("/tenants/check-subdomain/{subdomain}")
async def check_subdomain_availability(subdomain: str, db: AsyncSession = Depends(get_db_public)):
    """Check whether a requested subdomain is available and valid for registration."""
    clean_subdomain = subdomain.strip().lower()
    valid = bool(re.match(r"^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$", clean_subdomain))
    result = await db.execute(
        select(Tenant).where(Tenant.subdomain == clean_subdomain)
    )
    is_taken = result.scalar_one_or_none() is not None
    return {
        "subdomain": clean_subdomain,
        "available": not is_taken and valid,
        "valid": valid,
    }


@app.post("/register", response_model=UserResponse)
async def register(user_in: UserCreate):
    """Register a new organization (tenant) and its initial administrator user.
    
    Generates or validates the dynamic subdomain slug, creates the Tenant record,
    and initializes the first tenant admin user.
    """
    async with async_session() as session:
        subdomain = user_in.subdomain.strip().lower() if user_in.subdomain else slugify_subdomain(user_in.tenant_name)
        if not re.match(r"^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$", subdomain):
            raise HTTPException(
                status_code=400,
                detail="Subdomain must be 1-63 characters (lowercase letters, numbers, and hyphens), and cannot start or end with a hyphen."
            )

        # Check if subdomain is already taken
        result_tenant = await session.execute(
            select(Tenant).where(Tenant.subdomain == subdomain)
        )
        if result_tenant.scalar_one_or_none():
            raise HTTPException(
                status_code=400,
                detail=f"Organization workspace '{subdomain}' is already taken. Please choose another subdomain."
            )

        # Create Tenant
        tenant_id = user_in.tenant_id or uuid4()
        tenant = Tenant(
            id=tenant_id,
            name=user_in.tenant_name.strip(),
            subdomain=subdomain,
        )
        session.add(tenant)
        await session.flush()

        # Set tenant context for RLS
        await session.execute(
            text("SELECT set_config('app.current_tenant_id', :tenant_id, false)"),
            {"tenant_id": str(tenant_id)},
        )

        # Check if user already exists in this tenant
        result_user = await session.execute(
            select(User).where(User.email == user_in.email, User.tenant_id == tenant_id)
        )
        if result_user.scalar_one_or_none():
            raise HTTPException(status_code=400, detail="Email already registered in this organization")

        new_user = User(
            email=user_in.email,
            hashed_password=get_password_hash(user_in.password),
            tenant_id=tenant_id,
            tenant_role=UserRoleEnum.admin,
            tenant_name=user_in.tenant_name.strip(),
        )
        session.add(new_user)
        await session.commit()
        await session.refresh(new_user)

        return UserResponse(
            id=new_user.id,
            email=new_user.email,
            tenant_id=new_user.tenant_id,
            tenant_role=new_user.tenant_role,
            tenant_name=tenant.name,
            tenant_subdomain=tenant.subdomain,
        )


@app.post("/token", response_model=Token)
async def login_for_access_token(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    tenant_id: str | None = Form(None),
    subdomain: str | None = Form(None),
    x_tenant_slug: str | None = Header(None, alias="X-Tenant-Slug"),
):
    """Authenticate a user using their email and password within their organization.
    
    The organization is resolved dynamically from:
    1. Subdomain form parameter or X-Tenant-Slug header
    2. Subdomain extracted from Host / X-Forwarded-Host (e.g. acme.localhost:5173)
    3. Optional tenant_id (kept for backward compatibility)
    """
    async with async_session() as session:
        target_subdomain = subdomain or x_tenant_slug or extract_subdomain(request, x_tenant_slug)
        resolved_tenant = None

        if target_subdomain:
            res = await session.execute(
                select(Tenant).where(Tenant.subdomain == target_subdomain.lower().strip())
            )
            resolved_tenant = res.scalar_one_or_none()
            if not resolved_tenant:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Organization workspace '{target_subdomain}' was not found. Please verify your workspace subdomain.",
                )
            resolved_tenant_id = resolved_tenant.id
        elif tenant_id:
            try:
                t_uuid = UUID(tenant_id)
            except ValueError:
                raise HTTPException(status_code=400, detail="Invalid tenant ID format")
            res = await session.execute(select(Tenant).where(Tenant.id == t_uuid))
            resolved_tenant = res.scalar_one_or_none()
            resolved_tenant_id = t_uuid
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Organization workspace is required. Please sign in via your organization subdomain (e.g. acme.localhost:5173) or provide your workspace slug.",
            )

        # Set tenant context BEFORE querying — this satisfies RLS
        await session.execute(
            text("SELECT set_config('app.current_tenant_id', :tenant_id, false)"),
            {"tenant_id": str(resolved_tenant_id)},
        )

        result = await session.execute(
            select(User).where(User.email == form_data.username, User.tenant_id == resolved_tenant_id)
        )
        user = result.scalar_one_or_none()

        if not user or not verify_password(form_data.password, user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect email or password for this organization",
                headers={"WWW-Authenticate": "Bearer"},
            )

        access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        access_token = create_access_token(
            data={
                "sub": str(user.id),
                "tenant_id": str(user.tenant_id),
                "tenant_subdomain": resolved_tenant.subdomain if resolved_tenant else None,
            },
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
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    tenant_res = await db.execute(select(Tenant).where(Tenant.id == user.tenant_id))
    tenant = tenant_res.scalar_one_or_none()

    return UserResponse(
        id=user.id,
        email=user.email,
        tenant_id=user.tenant_id,
        tenant_role=user.tenant_role,
        tenant_name=tenant.name if tenant else user.tenant_name,
        tenant_subdomain=tenant.subdomain if tenant else current_user_context.tenant_subdomain,
    )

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
        user_id=UUID(current_user_context.user_id),
        tenant_id=UUID(current_user_context.tenant_id),
        role=ProjectRoleEnum.admin,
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
            ProjectMember.user_id == UUID(current_user_context.user_id)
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
            ProjectMember.user_id == UUID(current_user_context.user_id)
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
                ProjectMember.user_id == UUID(current_user_context.user_id),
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

    # Only update fields that were explicitly provided (not None)
    if task_in.title is not None:
        task.title = task_in.title
    if task_in.assignee_id is not None:
        task.assignee_id = task_in.assignee_id
    if task_in.status is not None:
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
    # Only tenant admins can send invitations — check tenant_role on the User row
    user_result = await db.execute(
        select(User).where(User.id == UUID(current_user.user_id))
    )
    current_user_obj = user_result.scalar_one_or_none()
    if not current_user_obj or current_user_obj.tenant_role != UserRoleEnum.admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only tenant admins can create invitations"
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
    expires_at = dt_module.datetime.utcnow() + timedelta(days=7)

    stmt = (pg_insert(Invitation).values(
        tenant_id = current_user.tenant_id,
        email = payload.email,
        tenant_role = payload.tenant_role,
        invited_by = current_user.user_id,
        token_hash = token_hash,
        status = InvitationStatusEnum.pending,
        expires_at = expires_at,
        created_at = dt_module.datetime.utcnow(),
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