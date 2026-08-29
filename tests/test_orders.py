import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from app.cart.models import Cart, CartItem
from app.orders.models import Order, OrderStatusEnum


@pytest.mark.asyncio
async def test_checkout_fails_on_empty_cart(client: AsyncClient):
    """Ensures empty cart checkout scenarios trigger exception handlers."""
    response = await client.post("/api/v1/orders/checkout")
    assert response.status_code == 400
    assert "cart is empty" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_checkout_blocks_overlapping_pending_collisions(client: AsyncClient, db_session: AsyncSession,
                                                              authenticated_context):
    """Verifies that items present in another pending checkout order block a new order creation."""
    user, movie = authenticated_context

    # Setup cart items
    cart = Cart(user_id=user.id)
    db_session.add(cart)
    await db_session.flush()

    cart_item = CartItem(cart_id=cart.id, movie_id=movie.id)
    db_session.add(cart_item)
    await db_session.flush()

    # Step 1: Execute initial successful checkout to create a pending order
    checkout_one = await client.post("/api/v1/orders/checkout")
    assert checkout_one.status_code == 201

    # Re-populate cart with the same item to simulate an overlapping checkout attempt
    cart_item_readd = CartItem(cart_id=cart.id, movie_id=movie.id)
    db_session.add(cart_item_readd)
    await db_session.flush()

    # Step 2: Attempt a duplicate checkout. Must be blocked by the pending collision guard.
    checkout_two = await client.post("/api/v1/orders/checkout")
    assert checkout_two.status_code == 400
    assert "unresolved pending transaction" in checkout_two.json()["detail"].lower()
