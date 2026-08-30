import pytest
from httpx import AsyncClient
from app.auth.dependencies import get_current_user
from app.main import app

# Enforce strict function-level asynchronous test tracking
pytestmark = pytest.mark.asyncio


@pytest.mark.asyncio
async def test_cart_operations_and_duplicate_collision_guards(client: AsyncClient, authenticated_context):
    """Enforces shopping cart validation rules, blocking multi-item duplications of the same asset."""
    user, movie = authenticated_context

    # 1. Dynamically override current user dependencies to simulate an active login session context
    async def mock_active_user():
        return user

    app.dependency_overrides[get_current_user] = mock_active_user

    payload = {"movie_id": movie.id}

    # 2. Initial addition request context processing execution loop step
    response_one = await client.post("/api/v1/cart/items", json=payload)
    assert response_one.status_code == 201

    # 3. Repeat addition request must trigger unique collision constraint protections
    response_two = await client.post("/api/v1/cart/items", json=payload)
    assert response_two.status_code == 400
    assert "already inside your cart" in response_two.json()["detail"].lower()

    # 4. Clean up application dependence registry overrides context cleanly
    app.dependency_overrides.clear()
