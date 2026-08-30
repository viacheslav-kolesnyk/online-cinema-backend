import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.cart.models import Cart, CartItem
from app.orders.models import Order, OrderStatusEnum, OrderItem
from app.auth.dependencies import get_current_user
from app.database import get_db
from app.main import app

# Enforce strict function-level asynchronous test loop isolation patterns
pytestmark = pytest.mark.asyncio


@pytest.mark.asyncio
async def test_checkout_fails_on_empty_cart(client: AsyncClient, authenticated_context):
    """Ensures empty cart checkout scenarios trigger exception handlers with authorization headers attached."""
    user, _ = authenticated_context

    async def mock_active_user():
        return user

    app.dependency_overrides[get_current_user] = mock_active_user

    response = await client.post("/api/v1/orders/checkout")
    assert response.status_code == 400
    assert "cart is empty" in response.json()["detail"].lower()

    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_successful_initial_checkout_creation(
    client: AsyncClient,
    db_session: AsyncSession,
    authenticated_context
):
    """Validates that a valid shopping cart transitions into a pending order block cleanly."""
    user, movie = authenticated_context

    # 🛠️ Applied Fix: Inject the user security checkpoint mock override wrapper
    async def mock_active_user():
        return user
    app.dependency_overrides[get_current_user] = mock_active_user

    # 🛠️ Applied Fix: Inject the database session override context block cleanly
    # This prevents the route from accidentally calling the production database engine string.
    async def _override_get_db():
        yield db_session
    app.dependency_overrides[get_db] = _override_get_db

    # Setup shopping cart contents
    cart = Cart(user_id=user.id)
    db_session.add(cart)
    await db_session.flush()

    cart_item = CartItem(cart_id=cart.id, movie_id=movie.id)
    db_session.add(cart_item)
    await db_session.flush()

    # Step 1: Execute checkout to create a pending order block
    checkout_one = await client.post("/api/v1/orders/checkout")
    assert checkout_one.status_code == 201

    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_checkout_blocks_overlapping_pending_collisions(
    client: AsyncClient,
    db_session: AsyncSession,
    authenticated_context
):
    """Verifies that items present in another pending checkout order block a new order creation."""
    user, movie = authenticated_context

    async def mock_active_user():
        return user
    app.dependency_overrides[get_current_user] = mock_active_user

    # Pre-seed an existing pending order to simulate an unresolved collision state directly in the database
    existing_order = Order(user_id=user.id, status=OrderStatusEnum.PENDING, total_amount=movie.price)
    db_session.add(existing_order)
    await db_session.flush()

    order_item = OrderItem(order_id=existing_order.id, movie_id=movie.id, price_at_order=movie.price)
    db_session.add(order_item)
    await db_session.flush()

    # Setup an active cart with that exact same movie asset
    cart = Cart(user_id=user.id)
    db_session.add(cart)
    await db_session.flush()

    cart_item = CartItem(cart_id=cart.id, movie_id=movie.id)
    db_session.add(cart_item)
    await db_session.flush()

    # Apply the mock setup values cleanly
    app.dependency_overrides[get_current_user] = mock_active_user

    async def _override_get_db():
        yield db_session
    app.dependency_overrides[get_db] = _override_get_db

    # Step 2: Attempt a duplicate checkout. This must be blocked by the collision guard rules.
    checkout_two = await client.post("/api/v1/orders/checkout")
    assert checkout_two.status_code == 400
    assert "unresolved pending transaction" in checkout_two.json()["detail"].lower()

    app.dependency_overrides.clear()
