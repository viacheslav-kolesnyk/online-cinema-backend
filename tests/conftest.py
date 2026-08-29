import asyncio
import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

from app.main import app
from app.database import Base, get_db
from app.tasks.celery_app import celery_app

# SQLite or an isolated test database can be targeted here
DATABASE_TEST_URL = "postgresql+asyncpg://test_user:test_password@localhost:5432/test_db"
engine_test = create_async_engine(DATABASE_TEST_URL, echo=False)
TestingSessionLocal = async_sessionmaker(bind=engine_test, class_=AsyncSession, expire_on_commit=False)


@pytest.fixture(scope="session", autouse=True)
def configure_synchronous_celery_execution():
    """
    Forces Celery to bypass Redis message brokers entirely.
    Tasks are executed immediately and synchronously within the local thread.
    """
    celery_app.conf.update(
        task_always_eager=True,
        task_eager_propagates=True  # Throws internal errors up into the pytest execution loop
    )
    yield


@pytest.fixture(scope="session")
def event_loop():
    """Overrides the default pytest event loop to match session-scoped asynchronous structures."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(scope="session", autouse=True)
async def initialize_test_database():
    """Drops and regenerates clean database relational structures before starting test runs."""
    async with engine_test.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with engine_test.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture
async def db_session() -> AsyncSession:
    """Wraps each test function context execution inside an isolated rollback transaction."""
    async with engine_test.connect() as connection:
        transaction = await connection.begin()
        async with TestingSessionLocal(bind=connection) as session:
            yield session
            await session.close()
        await transaction.rollback()


@pytest_asyncio.fixture
async def client(db_session: AsyncSession) -> AsyncClient:
    """Overrides active application runtime dependencies with the active test transaction state maps."""

    async def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    async with AsyncClient(app=app, base_url="http://testserver") as async_http_client:
        yield async_http_client
    app.dependency_overrides.clear()
