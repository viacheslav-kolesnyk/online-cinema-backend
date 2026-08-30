from __future__ import annotations

import asyncio
import os
import uuid as uuid_pkg
from decimal import Decimal
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.pool import NullPool
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

# Unified application and single source of truth database configurations
from app.main import app as fastapi_app
from app.database import Base, get_db
from app.tasks.celery_app import celery_app
from app.movies.models import Movie, Certification
from app.auth.models import User, UserGroup, UserGroupEnum
import app.models  # Enforces mapping registry discovery completely at initialization

# Contain test brokers to isolated memory arrays
os.environ.setdefault("CELERY_BROKER_URL", "memory://")
os.environ.setdefault("CELERY_RESULT_BACKEND", "cache+memory://")

DATABASE_TEST_URL = "postgresql+asyncpg://test_user:test_password@localhost:5432/test_db"


@pytest.fixture(scope="session")
def event_loop():
    """Creates a persistent, session-wide event loop shared by all async test fixtures."""
    policy = asyncio.get_event_loop_policy()
    loop = policy.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="session", autouse=True)
def configure_synchronous_celery_execution():
    """Forces Celery to bypass brokers and execute tasks synchronously within the local thread."""
    celery_app.conf.update(
        task_always_eager=True,
        task_eager_propagates=True
    )
    yield


# 🛠️ Applied Fix: Scope to 'function' level to clean and rebuild tables before EVERY single test.
# This prevents data cross-talk and constraint violations without requiring merge() lookups.
@pytest_asyncio.fixture(scope="function", autouse=True)
async def initialize_test_database():
    """Drops and regenerates clean database schemas before starting each test run."""
    setup_engine = create_async_engine(DATABASE_TEST_URL, echo=False, poolclass=NullPool)
    async with setup_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with setup_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await setup_engine.dispose()


@pytest_asyncio.fixture(scope="function")
async def db_session() -> AsyncSession:
    """Provides an isolated transaction rollback session bound dynamically to the current running loop."""
    function_engine = create_async_engine(DATABASE_TEST_URL, echo=False, poolclass=NullPool)

    session_factory = async_sessionmaker(
        bind=function_engine,
        class_=AsyncSession,
        expire_on_commit=False  # Keeps model properties cached safely in memory
    )

    async with session_factory() as session:
        yield session
        # Clean out lingering tracking targets
        await session.close()

    await function_engine.dispose()


@pytest_asyncio.fixture(scope="function")
async def client(db_session: AsyncSession) -> AsyncClient:
    """Overrides active application dependencies with the isolated test session."""

    async def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    fastapi_app.dependency_overrides[get_db] = _override_get_db
    async with AsyncClient(transport=ASGITransport(app=fastapi_app), base_url="http://test") as async_http_client:
        yield async_http_client
    fastapi_app.dependency_overrides.clear()


@pytest_asyncio.fixture(scope="function")
async def authenticated_context(db_session: AsyncSession):
    """Seeds a verified user profile to bypass the route security layers across modules."""
    # 🛠️ Restored: Clean, explicit object additions since the tables are completely fresh per test function
    group = UserGroup(id=1, name=UserGroupEnum.USER)
    db_session.add(group)
    await db_session.flush()

    user = User(id=1, email="buyer@cinema.test", hashed_password="hashed_mock_password", group_id=group.id,
                is_active=True)
    db_session.add(user)
    await db_session.flush()

    cert = Certification(id=1, name="R")
    db_session.add(cert)
    await db_session.flush()

    movie = Movie(
        id=1,
        uuid=str(uuid_pkg.uuid4()),
        name="Gladiator",
        year=2000,
        time=155,
        imdb=8.5,
        votes=1000000,
        description="A former Roman General sets out to exact vengeance.",
        price=Decimal("12.50"),
        certification_id=cert.id
    )
    db_session.add(movie)
    await db_session.flush()

    return user, movie
