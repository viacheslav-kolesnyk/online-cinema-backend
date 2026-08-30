from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import and_, delete

from app.database import get_db
from app.auth.dependencies import get_current_user
from app.auth.models import User
from app.movies.models import Movie
from app.cart.models import Cart, CartItem
from app.orders.models import Order, OrderItem, OrderStatusEnum

# 🛠️ FIX CHANGE: Explicitly import your cart schema validation definitions
from app.cart.schemas import CartItemAddSchema, CartOverviewSchema

router = APIRouter(prefix="/api/v1/cart", tags=["Shopping Cart Interface Workspace"])


async def ensure_user_cart(user_id: int, db: AsyncSession) -> Cart:
    res = await db.execute(select(Cart).where(Cart.user_id == user_id))
    cart = res.scalar_one_or_none()
    if not cart:
        cart = Cart(user_id=user_id)
        db.add(cart)
        await db.flush()
    return cart


@router.post("/items", status_code=status.HTTP_201_CREATED)
async def add_item_to_cart(payload: CartItemAddSchema, current_user: User = Depends(get_current_user),
                           db: AsyncSession = Depends(get_db)):
    # 🛠️ FIX CHANGE: Check if user has already purchased the movie by querying paid orders
    already_bought_stmt = (
        select(OrderItem.id)
        .join(Order, Order.id == OrderItem.order_id)
        .where(
            and_(
                Order.user_id == current_user.id,
                Order.status == OrderStatusEnum.PAID,
                OrderItem.movie_id == payload.movie_id
            )
        )
    )
    already_bought_res = await db.execute(already_bought_stmt)
    if already_bought_res.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Repeat movie purchases are strictly prohibited."
        )

    # Core validation checks
    movie_exists = await db.execute(select(Movie).where(Movie.id == payload.movie_id))
    if not movie_exists.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Target movie asset not found.")

    cart = await ensure_user_cart(current_user.id, db)

    # Enforce duplicate cart item boundary checks
    duplicate_check = await db.execute(
        select(CartItem).where(and_(CartItem.cart_id == cart.id, CartItem.movie_id == payload.movie_id)))
    if duplicate_check.scalar_one_or_none():
        raise HTTPException(status_code=400,
                            detail="This movie asset is already inside your cart repository container.")

    new_item = CartItem(cart_id=cart.id, movie_id=payload.movie_id)
    db.add(new_item)
    return {"message": "Movie successfully appended to cart container."}

# ... rest of your shopping cart endpoints (view_cart, remove_item, clear_cart) remain unchanged ...
