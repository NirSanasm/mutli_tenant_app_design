from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from datetime import timedelta
from uuid import UUID, uuid4
from pydantic import BaseModel, EmailStr
from contextlib import asynccontextmanager
from models import ProjectMember
from database import async_session, engine
from models import Base, User, Task, Project
from dependencies import (
    get_password_hash, 
    verify_password, 
    create_access_token, 
    settings,
    get_db,
    SecurityContext,
    get_current_user_context
)

# @asynccontextmanager
# async def lifespan(app: FastAPI):
#     pass
    # Create tables if they don't exist
    # async with engine.begin() as conn:
    #     await conn.run_sync(Base.metadata.create_all)
    # yield

app = FastAPI()


class UserCreate(BaseModel):
    email: EmailStr
    password: str
    tenant_id: UUID

class UserResponse(BaseModel):
    id: UUID
    email: EmailStr
    tenant_id: UUID

    class Config:
        from_attributes = True

class TaskCreate(BaseModel):
    title: str
    project_id: UUID
    assignee_id: UUID | None = None


class TaskResponse(BaseModel):
    id: UUID
    title: str
    project_id: UUID
    assignee_id: UUID | None
    status: str


    class Config:
        from_attributes = True # Allows converting SQLAlchemy model to Pydantic


class Token(BaseModel):
    access_token: str
    token_type: str

@app.post("/register", response_model=UserResponse)
async def register(user_in: UserCreate):
    async with async_session() as session:
        # Check if user already exists
        result = await session.execute(select(User).where(User.email == user_in.email))
        user = result.scalar_one_or_none()
        if user:
            raise HTTPException(status_code=400, detail="Email already registered")
        
        new_user = User(
            email=user_in.email,
            hashed_password=get_password_hash(user_in.password),
            tenant_id=user_in.tenant_id
        )
        session.add(new_user)
        await session.commit()
        await session.refresh(new_user)
        return new_user

@app.post("/token", response_model=Token)
async def login_for_access_token(form_data: OAuth2PasswordRequestForm = Depends()):
    async with async_session() as session:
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

@app.get("/projects")
async def get_projects(db: AsyncSession = Depends(get_db)):
    # This will automatically be filtered by tenant_id if RLS is enabled in DB
    # or you can manually filter here using context.tenant_id
    from models import Project
    result = await db.execute(select(Project))
    return result.scalars().all()

@app.get("/tasks")
async def get_tasks(db: AsyncSession = Depends(get_db)):
    # This will automatically be filtered by tenant_id and project membership if RLS is enabled in DB
    from models import Task
    result = await db.execute(select(Task))
    return result.scalars().all()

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
        await db.rollback() # <--- Good practice to rollback on unexpected DB errors
        import logging
        logging.error(f"Database error while creating task: {e}", exc_info=True)
        
        # Temporarily return the actual error in the response so we can see it in Postman/curl
        raise HTTPException(status_code=500, detail=f"Failed to create task: {str(e)}")

    return new_task 


