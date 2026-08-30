from __future__ import annotations

import datetime
from decimal import Decimal
from typing import List, Optional
from pydantic import BaseModel, ConfigDict
from app.orders.models import OrderStatusEnum


class OrderItemDetailSchema(BaseModel):
    movie_id: int
    price_at_order: Decimal

    # Required for nested relationship serialization support in Pydantic V2
    model_config = ConfigDict(from_attributes=True)


class OrderResponseSchema(BaseModel):
    id: int
    created_at: datetime.datetime
    status: OrderStatusEnum
    total_amount: Decimal

    # 🛠️ Verification Check: Keep this a simple, standard List type hint.
    # Do NOT pass default_factory, Computed fields, or validators that inspect the ORM.
    items: List[OrderItemDetailSchema]

    model_config = ConfigDict(from_attributes=True)


class AdminOrderFilterSchema(BaseModel):
    user_id: Optional[int] = None
    status: Optional[OrderStatusEnum] = None
    start_date: Optional[datetime.datetime] = None
    end_date: Optional[datetime.datetime] = None
