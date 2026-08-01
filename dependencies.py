from uuid import uuid4
from fastapi import Depends, HTTPException, status, Header
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Annotated, AsyncGenerator
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from datetime import datetime, timedelta, timezone

from database import async_session
from config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

def verify_password(plain_password, hashed_password):
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password):
    return pwd_context.hash(password)

def create_access_token(data: dict, expires_delta: timedelta | None = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    return encoded_jwt

class SecurityContext:
    def __init__(self, tenant_id: str, user_id: str):
        self.tenant_id = tenant_id
        self.user_id = user_id

async def get_current_user_context(token: Annotated[str, Depends(oauth2_scheme)]) -> SecurityContext:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        user_id: str = payload.get("sub")
        tenant_id: str = payload.get("tenant_id")
        if user_id is None or tenant_id is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception
    
    return SecurityContext(tenant_id=tenant_id, user_id=user_id)

# async def get_db(context: Annotated[SecurityContext, Depends(get_current_user_context)]) -> AsyncGenerator[AsyncSession, None]:
#     async with async_session() as session:
#         # Set tenant and user context for the session
#         # Use is_local=True (third param) to ensure it stays within the current transaction
#         # But we want it for the whole session here if possible, though in async we often use one transaction per request
#         await session.execute(text("SELECT set_config('app.current_tenant_id', :tenant_id, false)"), {"tenant_id": str(context.tenant_id)})
#         await session.execute(text("SELECT set_config('app.current_user_id', :user_id, false)"), {"user_id": str(context.user_id)})
#         yield session


async def get_db(context: Annotated[SecurityContext, Depends(get_current_user_context)]) -> AsyncGenerator[AsyncSession, None]:
    async with async_session() as session:
        # Set the variables
        await session.execute(text("SELECT set_config('app.current_tenant_id', :tenant_id, false)"), {"tenant_id": str(context.tenant_id)})
        await session.execute(text("SELECT set_config('app.current_user_id', :user_id, false)"), {"user_id": str(context.user_id)})
        
        # TEMPORARY DEBUG: Ask Postgres what it thinks the variables are in THIS session
        tenant_check = await session.execute(text("SELECT current_setting('app.current_tenant_id', true)"))
        print(f"🔍 DEBUG RLS -> Postgres sees tenant: {tenant_check.scalar()}")
        
        yield session

async def get_db_public() -> AsyncGenerator[AsyncSession, None]:
    """
    For endpoints with no authenticated identity yet — e.g. signup,
    login, accept-invitation. No tenant/user session vars are set,
    so RLS-protected tables are inaccessible except through
    SECURITY DEFINER functions built for this purpose.
    """
    async with async_session() as session:
        yield session