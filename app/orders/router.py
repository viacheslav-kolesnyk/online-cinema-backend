from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List

from app.database import get_db
from app.auth.models import User
from app.auth.dependencies import get_current_user, get_admin_guard

from app.orders.schemas import OrderResponseSchema, AdminOrderFilterSchema
from app.orders.models import Order
from app.orders.services import process_checkout_pipeline
from sqlalchemy import and_
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload
from app.orders.models import OrderStatusEnum


router = APIRouter(prefix="/api/v1/orders", tags=["Order Workspace Interface"])


@router.post("/checkout", response_model=OrderResponseSchema, status_code=status.HTTP_201_CREATED)
async def checkout_cart(
        current_user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db)
):
    """Validates parameters across the pipeline and builds a new order profile."""
    # 1. Process business checkout steps and receive the eagerly loaded ORM instance
    order = await process_checkout_pipeline(current_user.id, db)

    # 2. 🛠️ Applied Fix: Explicitly wrapping order.order_items with list() pushes
    # all raw ORM rows straight into standard Python memory before Pydantic loops it.
    order_data_map = {
        "id": int(order.id),
        "created_at": order.created_at,
        "status": order.status,
        "total_amount": order.total_amount,
        "items": [
            {
                "movie_id": int(item.movie_id),
                "price_at_order": item.price_at_order,
            }
            for item in list(order.order_items)
        ]
    }

    # 3. Validate and serialize the plain dictionary safely in-memory
    response_payload = OrderResponseSchema.model_validate(order_data_map).model_dump()

    # 4. Commit changes safely now that the payload is entirely isolated from the driver
    await db.commit()

    return response_payload


@router.get("/history", response_model=List[OrderResponseSchema])
async def get_user_order_history(
        current_user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db)
):
    """Fetches full historical list items with child rows loaded up front."""
    stmt = (
        select(Order)
        .where(Order.user_id == current_user.id)
        .options(selectinload(Order.order_items))
        .order_by(Order.created_at.desc())
    )
    res = await db.execute(stmt)
    return res.scalars().all()


@router.post("/{order_id}/cancel")
async def cancel_pending_order(
        order_id: int,
        current_user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db)
):
    """Allows user termination of checkout attempts before payment clears."""
    stmt = select(Order).where(and_(Order.id == order_id, Order.user_id == current_user.id))
    res = await db.execute(stmt)
    order = res.scalar_one_or_none()

    if not order:
        raise HTTPException(status_code=404, detail="Order entry profile context not found.")
    if order.status == OrderStatusEnum.PAID:
        raise HTTPException(
            status_code=400,
            detail="Settled records cannot be manually canceled. Please submit a refund request."
        )

    order.status = OrderStatusEnum.CANCELED
    await db.commit()
    return {"message": "Order successfully marked as canceled."}


# --- ADMINISTRATIVE METRICS ROUTING LOOPS ---

@router.post("/admin/query-ledger", response_model=List[OrderResponseSchema], dependencies=[Depends(get_admin_guard)])
async def admin_filter_orders(
        filters: AdminOrderFilterSchema,
        page: int = Query(1, ge=1),
        limit: int = Query(20, ge=1, le=100),
        db: AsyncSession = Depends(get_db)
):
    """Provides platform maintainers filtering metrics across ledger rows."""
    stmt = select(Order).options(selectinload(Order.order_items))

    if filters.user_id:
        stmt = stmt.where(Order.user_id == filters.user_id)
    if filters.status:
        stmt = stmt.where(Order.status == filters.status)
    if filters.start_date:
        stmt = stmt.where(Order.created_at >= filters.start_date)
    if filters.end_date:
        stmt = stmt.where(Order.created_at <= filters.end_date)

    stmt = stmt.order_by(Order.created_at.desc()).offset((page - 1) * limit).limit(limit)
    res = await db.execute(stmt)
    return res.scalars().all()
