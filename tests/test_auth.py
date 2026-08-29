import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.auth.models import User, ActivationToken


@pytest.mark.asyncio
async def test_endpoint_registration_triggers_synchronous_celery_flow(client: AsyncClient, db_session: AsyncSession):
    """
    Validates that hitting /register succeeds, generates database rows,
    and runs the task immediately without freezing or requiring a broker.
    """
    registration_payload = {
        "email": "eager_worker@cinema.test",
        "password": "StrongPassword!2026"
    }

    # 1. Trigger the route handler
    response = await client.post("/api/v1/auth/register", json=registration_payload)
    assert response.status_code == 201
    assert "Registration successful" in response.json()["message"]

    # 2. Assert that data changes persist inside the current database transaction
    user_query = await db_session.execute(select(User).where(User.email == "eager_worker@cinema.test"))
    user_record = user_query.scalar_one_or_none()

    assert user_record is not None
    assert user_record.is_active is False  # Awaiting verification activation code step

    # 3. Verify that the background token generator execution step also completed successfully
    token_query = await db_session.execute(select(ActivationToken).where(ActivationToken.user_id == user_record.id))
    token_record = token_query.scalar_one_or_none()

    assert token_record is not None
    assert len(token_record.token) > 10  # Token has been compiled and saved successfully
