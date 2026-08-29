from pydantic import BaseModel
from decimal import Decimal
import datetime
from typing import Optional
from app.payments.models import PaymentStatusEnum


class PaymentHistorySchema(BaseModel):
    id: int
    order_id: int
    created_at: datetime.datetime
    amount: Decimal
    status: PaymentStatusEnum
    external_payment_id: Optional[str]

    class Config:
        from_attributes = True


class AdminPaymentFilterSchema(BaseModel):
    user_id: Optional[int] = None
    status: Optional[Optional[PaymentStatusEnum]] = None
    start_date: Optional[datetime.datetime] = None
    end_date: Optional[datetime.datetime] = None
