from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload
from sqlalchemy import and_
from fastapi import HTTPException, status
from decimal import Decimal

from app.cart.models import Cart, CartItem
from app.orders.models import Order, OrderItem, OrderStatusEnum


async def check_already_purchased(user_id: int, movie_ids: list[int], db: AsyncSession) -> set[int]:
    stmt = (
        select(OrderItem.movie_id)
        .join(Order, Order.id == OrderItem.order_id)
        .where(and_(Order.user_id == user_id, Order.status == OrderStatusEnum.PAID, OrderItem.movie_id.in_(movie_ids)))
    )
    res = await db.execute(stmt)
    return set(res.scalars().all())


async def check_pending_collisions(user_id: int, movie_ids: list[int], db: AsyncSession) -> bool:
    stmt = (
        select(OrderItem.id)
        .join(Order, Order.id == OrderItem.order_id)
        .where(
            and_(Order.user_id == user_id, Order.status == OrderStatusEnum.PENDING, OrderItem.movie_id.in_(movie_ids)))
    )
    res = await db.execute(stmt)
    row = res.scalars().first()
    return row is not None


async def process_checkout_pipeline(user_id: int, db: AsyncSession) -> Order:
    """Core transaction sequence validating conditions before structuring an immutable order block."""
    cart_stmt = (
        select(Cart)
        .where(Cart.user_id == user_id)
        .options(selectinload(Cart.cart_items).selectinload(CartItem.movie))
    )
    cart_res = await db.execute(cart_stmt)
    cart = cart_res.scalar_one_or_none()

    if not cart or not cart.cart_items:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail="Cannot place order. Shopping cart is empty.")

    cart_movie_ids = [item.movie_id for item in cart.cart_items]

    purchased_set = await check_already_purchased(user_id, cart_movie_ids, db)
    if purchased_set:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Transactions rejected. The following items have already been bought: {list(purchased_set)}"
        )

    if await check_pending_collisions(user_id, cart_movie_ids, db):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Order creation blocked. "
                   "You have an unresolved pending transaction containing these identical options."
        )

    total_amount = Decimal("0.00")
    order_items_to_create = []

    for item in cart.cart_items:
        current_price = item.movie.price
        total_amount += current_price
        order_items_to_create.append(
            OrderItem(movie_id=item.movie_id, price_at_order=current_price)
        )

    new_order = Order(user_id=user_id, status=OrderStatusEnum.PENDING, total_amount=total_amount)
    db.add(new_order)
    await db.flush()  # Generates the new_order.id parameter securely

    for o_item in order_items_to_create:
        o_item.order_id = new_order.id

        # 🛠️ FIXED: Removed the redundant new_order.order_items.append(o_item) line
        # to prevent the unexpected lazy-load select query triggering inside the uninitialized array proxy.
        db.add(o_item)

    await db.flush()

    # Re-fetch the completed object graph securely inside the async context
    fresh_order_stmt = (
        select(Order)
        .where(Order.id == new_order.id)
        .options(selectinload(Order.order_items))
    )
    fresh_res = await db.execute(fresh_order_stmt)
    return fresh_res.scalar_one()
