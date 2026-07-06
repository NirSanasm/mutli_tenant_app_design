from uuid import uuid
from fastapi import Depends, HTTPException, status, Header
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Annotated, AsyncGenerator
from fastapi.security import OAuth2PasswordBearer

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

from database import async_session
from config import settings

class SecurityContext:
    def __init__(self, tenant_id:str, user_id:str):
        self.tenant_id = tenant_id
        self.user_id = user_id

async def get_current_user_context(token: str = Annotated[str, Depends(oauth2_scheme)])->SecurityContext:
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return SecurityContext(tenant_id="tenant_id", user_id="user_id")

async def get_db(context: SecurityContext) -> AsyncGenerator[AsyncSession, None]:

    async with async_session() as session:
        async with session.begin():
            await session.execute(text(f"SELECT set_config('app.current_tenant_id', : tenant_id, true )")), {"tenant_id":str(context.tenant_id)}
            await session.execute(text(f"SELECT set_config('app.current_user_id', : user_id, true )")), {"user_id":str(context.user_id)}
            yield session
