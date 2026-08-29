from __future__ import annotations

import os
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

from app.main import app
from app.database import Base, get_db
from app.tasks.celery_app import celery_app

os.environ.setdefault("CELERY_BROKER_URL", "memory://")
os.environ.setdefault("CELERY_RESULT_BACKEND", "cache+memory://")

DATABASE_TEST_URL = "postgresql+asyncpg://test_user:test_password@localhost:5432/test_db"

engine_test = create_async_engine(DATABASE_TEST_URL, echo=False)
TestingSessionLocal = async_sessionmaker(bind=engine_test, class_=AsyncSession, expire_on_commit=False)


@pytest.fixture(scope="session", autouse=True)
def configure_synchronous_celery_execution():
    """Forces Celery to execute tasks synchronously within the active thread."""
    celery_app.conf.update(
        task_always_eager=True,
        task_eager_propagates=True
    )
    yield


# 🛠️ FIX CHANGE: Align loop scope to 'function' to perfectly match the default test scope
@pytest_asyncio.fixture(scope="function", autouse=True)
async def initialize_test_database():
    """Drops and regenerates clean database relational structures before starting test runs."""
    async with engine_test.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with engine_test.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    # Note: Do not call engine_test.dispose() here as it tears down the connection pool for subsequent tests


@pytest_asyncio.fixture(scope="function")
async def db_session() -> AsyncSession:
    """Provides an isolated transaction rollback session for individual test functions."""
    async with engine_test.connect() as connection:
        transaction = await connection.begin()
        async with TestingSessionLocal(bind=connection) as session:
            yield session
            await session.close()
        await transaction.rollback()


@pytest_asyncio.fixture(scope="function")
async def client(db_session: AsyncSession) -> AsyncClient:
    """Overrides active application runtime dependencies with the active test transaction state maps."""
    async def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as async_http_client:
        yield async_http_client
    app.dependency_overrides.clear()
