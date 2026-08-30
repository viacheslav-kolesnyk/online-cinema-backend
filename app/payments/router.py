import json
from fastapi import APIRouter, Depends, HTTPException, Request, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import delete
from typing import List

from app.database import get_db
from app.auth.dependencies import get_current_user, get_admin_guard
from app.auth.models import User
from app.orders.models import Order, OrderStatusEnum
from app.cart.models import Cart, CartItem
from app.payments.models import Payment, PaymentItem, PaymentStatusEnum
from app.payments.schemas import PaymentHistorySchema, AdminPaymentFilterSchema

router = APIRouter(prefix="/api/v1/payments", tags=["Stripe Payment Interface Ecosystem"])


@router.get("/history", response_model=List[PaymentHistorySchema])
async def get_payment_history(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    stmt = select(Payment).where(Payment.user_id == current_user.id).order_by(Payment.created_at.desc())
    res = await db.execute(stmt)
    return res.scalars().all()


@router.post("/webhook")
async def stripe_asynchronous_webhook_sink(request: Request, db: AsyncSession = Depends(get_db)):
    """
    Simulates production Stripe event loops, executing state updates
    and cleaning shopping cart entries cleanly upon completion.
    """
    try:
        payload_bytes = await request.body()
        event = json.loads(payload_bytes.decode("utf-8"))
    except Exception:
        raise HTTPException(status_code=400, detail="Payload could not be processed.")

    event_type = event.get("type")
    data_obj = event.get("data", {}).get("object", {})

    # Extract metadata context fields appended during session creation
    metadata = data_obj.get("metadata", {})
    order_id = metadata.get("order_id")
    user_id = metadata.get("user_id")

    if event_type == "checkout.session.completed":
        if not order_id or not user_id:
            return {"status": "ignored", "reason": "Missing metadata tracking contexts."}

        # 1. Fetch target order profile block
        order_res = await db.execute(select(Order).where(Order.id == int(order_id)))
        order = order_res.scalar_one_or_none()

        if order and order.status == OrderStatusEnum.PENDING:
            # Revalidate values (Stripe unit minor converter matching checking parameters)
            stripe_total = data_obj.get("amount_total", 0) / 100
            if order.total_amount != stripe_total:
                print(f"[RECONCILIATION FAULT] Mismatched pricing configurations tracking order {order_id}")

            # Update state updates inside a safe transaction boundary
            order.status = OrderStatusEnum.PAID

            new_payment = Payment(
                user_id=int(user_id),
                order_id=order.id,
                status=PaymentStatusEnum.SUCCESSFUL,
                amount=order.total_amount,
                external_payment_id=data_obj.get("id")  # Store Charge/Session Context Id string
            )
            db.add(new_payment)
            await db.flush()

            for item in order.order_items:
                db.add(
                    PaymentItem(payment_id=new_payment.id, order_item_id=item.id, price_at_payment=item.price_at_order))

            # 🛠️ Replace line 78 in app/payments/router.py with this clean, subquery delete statement
            cart_id_subquery = select(Cart.id).where(Cart.user_id == int(user_id))
            await db.execute(
                delete(CartItem).where(CartItem.cart_id.in_(cart_id_subquery.scalar_subquery()))
            )

            print(
                f"[EMAIL DISPATCH] Dispatched commercial purchase receipts securely to User profile context {user_id}")

    elif event_type == "charge.refunded":
        ext_id = data_obj.get("id")
        pay_res = await db.execute(select(Payment).where(Payment.external_payment_id == ext_id))
        payment = pay_res.scalar_one_or_none()

        if payment:
            payment.status = PaymentStatusEnum.REFUNDED
            order_res = await db.execute(select(Order).where(Order.id == payment.order_id))
            order = order_res.scalar_one_or_none()
            if order:
                order.status = OrderStatusEnum.CANCELED

    return {"status": "success"}


# --- ADMINISTRATIVE METRICS ROUTING LOOPS ---

@router.post("/admin/query-ledger", response_model=List[PaymentHistorySchema], dependencies=[Depends(get_admin_guard)])
async def admin_filter_payments(
        filters: AdminPaymentFilterSchema,
        page: int = Query(1, ge=1),
        limit: int = Query(20, ge=1, le=100),
        db: AsyncSession = Depends(get_db)
):
    stmt = select(Payment)
    if filters.user_id:
        stmt = stmt.where(Payment.user_id == filters.user_id)
    if filters.status:
        stmt = stmt.where(Payment.status == filters.status)
    if filters.start_date:
        stmt = stmt.where(Payment.created_at >= filters.start_date)
    if filters.end_date:
        stmt = stmt.where(Payment.created_at <= filters.end_date)

    stmt = stmt.order_by(Payment.created_at.desc()).offset((page - 1) * limit).limit(limit)
    res = await db.execute(stmt)
    return res.scalars().all()
