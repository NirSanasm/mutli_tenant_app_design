from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from datetime import timedelta
from uuid import UUID, uuid4
from pydantic import BaseModel, EmailStr
from contextlib import asynccontextmanager

from database import async_session, engine
from models import Base, User
from dependencies import (
    get_password_hash, 
    verify_password, 
    create_access_token, 
    settings,
    get_db,
    SecurityContext,
    get_current_user_context
)

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create tables if they don't exist
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield

app = FastAPI(lifespan=lifespan)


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
