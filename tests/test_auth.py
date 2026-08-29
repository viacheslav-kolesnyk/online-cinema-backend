import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.auth.models import User, ActivationToken


@pytest.mark.asyncio
async def test_endpoint_registration_triggers_synchronous_celery_flow(client: AsyncClient, db_session: AsyncSession):
    test_email = "eager_worker@example.com"
    registration_payload = {
        "email": test_email,
        "password": "StrongPassword!2026"
    }

    # 1. Trigger the route handler
    response = await client.post("/api/v1/auth/register", json=registration_payload)
    assert response.status_code == 201
    assert "Registration successful" in response.json()["message"]

    # Synchronize transaction logs
    await db_session.flush()

    # 2. Check user creation
    user_query = await db_session.execute(select(User).where(User.email == test_email))
    user_record = user_query.scalar_one_or_none()

    assert user_record is not None
    assert user_record.is_active is False

    # 3. Check activation token creation
    token_query = await db_session.execute(select(ActivationToken).where(ActivationToken.user_id == user_record.id))
    token_record = token_query.scalar_one_or_none()

    assert token_record is not None
    assert len(token_record.token) > 10
