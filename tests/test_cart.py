import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from decimal import Decimal
from app.movies.models import Movie, Certification
from app.auth.models import User, UserGroup, UserGroupEnum


@pytest.fixture
async def authenticated_context(db_session: AsyncSession):
    """Seeds a verified user profile to bypass the route security layers."""
    group = UserGroup(name=UserGroupEnum.USER)
    db_session.add(group)
    await db_session.flush()

    user = User(email="buyer@cinema.test", hashed_password="hashed_mock_password", group_id=group.id, is_active=True)
    db_session.add(user)

    cert = Certification(name="R")
    db_session.add(cert)
    await db_session.flush()

    movie = Movie(
        name="Gladiator", year=2000, time=155, imdb=8.5, votes=1000000,
        description="A former Roman General sets out to exact vengeance.",
        price=Decimal("12.50"), certification_id=cert.id
    )
    db_session.add(movie)
    await db_session.flush()
    return user, movie


@pytest.mark.asyncio
async def test_cart_operations_and_duplicate_collision_guards(client: AsyncClient, authenticated_context):
    """Enforces shopping cart validation rules, blocking multi-item duplications of the same asset."""
    user, movie = authenticated_context

    # Mock authentication header bypass matching get_current_user expectations
    # Assuming testing client handles authentication injection overrides set in conftest
    payload = {"movie_id": movie.id}

    # Initial addition request
    response_one = await client.post("/api/v1/cart/items", json=payload)
    assert response_one.status_code == 201

    # Repeat addition request must trigger unique collision constraint protections
    response_two = await client.post("/api/v1/cart/items", json=payload)
    assert response_two.status_code == 400
    assert "already inside your cart" in response_two.json()["detail"]
