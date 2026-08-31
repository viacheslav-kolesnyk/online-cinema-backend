from __future__ import annotations

import datetime
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel, ConfigDict
from app.payments.models import PaymentStatusEnum


class PaymentHistorySchema(BaseModel):
    id: int
    order_id: int
    created_at: datetime.datetime
    amount: Decimal
    status: PaymentStatusEnum
    external_payment_id: Optional[str]

    # 🛠️ Replaced legacy class Config with modern Pydantic V2 syntax
    model_config = ConfigDict(from_attributes=True)


class AdminPaymentFilterSchema(BaseModel):
    user_id: Optional[int] = None
    status: Optional[PaymentStatusEnum] = None  # Cleaned nested Optional tracking types
    start_date: Optional[datetime.datetime] = None
    end_date: Optional[datetime.datetime] = None
