from config import settings
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker


engine = create_async_engine(settings.DATABASE_URL, echo=True, pool_pre_ping=True, pool_size=20, max_overflow=10)

async_session = async_sessionmaker(bind=engine, expire_on_commit=False, class_=AsyncSession,autocommit=False, autoflush=False)


