import pytest
import json
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from app.orders.models import Order, OrderStatusEnum
from app.cart.models import Cart, CartItem


@pytest.mark.asyncio
async def test_stripe_webhook_updates_order_state_and_wipes_cart(client: AsyncClient, db_session: AsyncSession,
                                                                 authenticated_context):
    """Validates that a successful Stripe checkout session webhook updates the order and clears the cart."""
    user, movie = authenticated_context

    # 1. Setup existing Cart with an item
    cart = Cart(user_id=user.id)
    db_session.add(cart)
    await db_session.flush()
    db_session.add(CartItem(cart_id=cart.id, movie_id=movie.id))

    # 2. Setup an active Pending Order
    order = Order(user_id=user.id, total_amount=movie.price, status=OrderStatusEnum.PENDING)
    db_session.add(order)
    await db_session.flush()

    # 3. Build a mock Stripe webhook event payload
    stripe_webhook_payload = {
        "id": "evt_test_12345",
        "type": "checkout.session.completed",
        "data": {
            "object": {
                "id": "cs_test_payment_intent_id_abc",
                "amount_total": int(movie.price * 100),  # Stripe minor units format conversion
                "payment_status": "paid",
                "metadata": {
                    "order_id": str(order.id),
                    "user_id": str(user.id)
                }
            }
        }
    }

    # Dispatch mock event to the webhooks endpoint
    response = await client.post("/api/v1/payments/webhook", json=stripe_webhook_payload)
    assert response.status_code == 200
    assert response.json()["status"] == "success"

    # Refresh the session database tracking rows
    await db_session.flush()

    # 4. Assert order state has changed from PENDING to PAID
    order_check = await db_session.execute(select(Order).where(Order.id == order.id))
    updated_order = order_check.scalar_one()
    assert updated_order.status == OrderStatusEnum.PAID

    # 5. Assert user shopping cart contents have been completely wiped clean
    cart_check = await db_session.execute(select(CartItem).where(CartItem.cart_id == cart.id))
    assert cart_check.first() is None
