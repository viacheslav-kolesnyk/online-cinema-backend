from pydantic import BaseModel
from decimal import Decimal
from typing import List, Optional
import datetime
from app.orders.models import OrderStatusEnum


class OrderItemDetailSchema(BaseModel):
    movie_id: int
    title: str
    price_at_order: Decimal


class OrderResponseSchema(BaseModel):
    id: int
    created_at: datetime.datetime
    status: OrderStatusEnum
    total_amount: Decimal
    items: List[OrderItemDetailSchema]

    class Config:
        from_attributes = True


class AdminOrderFilterSchema(BaseModel):
    user_id: Optional[int] = None
    status: Optional[OrderStatusEnum] = None
    start_date: Optional[datetime.datetime] = None
    end_date: Optional[datetime.datetime] = None
