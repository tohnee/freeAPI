import pytest
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from app.database import Base
from app.services.auth import hash_password
from app.models.user import User
from app.models.api_key import ApiKey


@pytest.fixture
async def db_session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        yield session
    await engine.dispose()


@pytest.fixture
async def test_user(db_session: AsyncSession) -> User:
    user = User(email="test@example.com", password_hash=hash_password("password123"))
    db_session.add(user)
    await db_session.flush()
    api_key = ApiKey(user_id=user.id, key="fk-test-key-123", name="test")
    db_session.add(api_key)
    await db_session.commit()
    return user
