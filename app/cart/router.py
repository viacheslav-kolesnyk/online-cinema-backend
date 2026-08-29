from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import and_, delete

from app.database import get_db
from app.auth.dependencies import get_current_user
from app.auth.models import User
from app.movies.models import Movie
from app.cart.models import Cart, CartItem
from app.cart.schemas import CartOverviewSchema, CartItemAddSchema
from app.purchases.models import UserPurchase


router = APIRouter(prefix="/api/v1/cart", tags=["Shopping Cart Interface Workspace"])


async def ensure_user_cart(user_id: int, db: AsyncSession) -> Cart:
    res = await db.execute(select(Cart).where(Cart.user_id == user_id))
    cart = res.scalar_one_or_none()
    if not cart:
        cart = Cart(user_id=user_id)
        db.add(cart)
        await db.flush()
    return cart


@router.get("/", response_model=CartOverviewSchema)
async def view_cart(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    cart = await ensure_user_cart(current_user.id, db)

    items_output = []
    total = 0
    for item in cart.cart_items:
        items_output.append({
            "id": item.id,
            "movie_id": item.movie_id,
            "title": item.movie.name,
            "price": item.movie.price,
            "genres": [g.name for g in item.movie.genres],
            "year": item.movie.year,
            "added_at": item.added_at
        })
        total += item.movie.price

    return {"items": items_output, "total_price": total}


@router.post("/items", status_code=status.HTTP_201_CREATED)
async def add_item_to_cart(payload: CartItemAddSchema, current_user: User = Depends(get_current_user),
                           db: AsyncSession = Depends(get_db)):
    # Mocking structural safety boundary parsing checks against UserPurchased records safely
    already_bought = await db.execute(select(UserPurchase).where(and_(
        UserPurchase.user_id == current_user.id,
        UserPurchase.movie_id == payload.movie_id
    )))
    if already_bought.scalar_one_or_none():
        raise HTTPException(
            status_code=400,
            detail="Repeat movie purchases are strictly prohibited."
        )

    movie_exists = await db.execute(select(Movie).where(Movie.id == payload.movie_id))
    if not movie_exists.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Target movie asset not found.")

    cart = await ensure_user_cart(current_user.id, db)

    # Enforce uniqueness constraint mapping manually to return clean responses
    duplicate_check = await db.execute(
        select(CartItem).where(and_(CartItem.cart_id == cart.id, CartItem.movie_id == payload.movie_id)))
    if duplicate_check.scalar_one_or_none():
        raise HTTPException(status_code=400,
                            detail="This movie asset is already inside your cart repository container.")

    new_item = CartItem(cart_id=cart.id, movie_id=payload.movie_id)
    db.add(new_item)
    return {"message": "Movie successfully appended to cart container."}


@router.delete("/items/{item_id}")
async def remove_item_from_cart(item_id: int, current_user: User = Depends(get_current_user),
                                db: AsyncSession = Depends(get_db)):
    cart = await ensure_user_cart(current_user.id, db)
    await db.execute(delete(CartItem).where(and_(CartItem.id == item_id, CartItem.cart_id == cart.id)))
    return {"message": "Target cart line-item dropped successfully."}


@router.delete("/clear")
async def clear_entire_cart(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    cart = await ensure_user_cart(current_user.id, db)
    await db.execute(delete(CartItem).where(CartItem.cart_id == cart.id))
    return {"message": "Shopping cart wiped completely clean."}
