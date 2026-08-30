from __future__ import annotations

import datetime
from decimal import Decimal
from typing import List
from pydantic import BaseModel, ConfigDict


class CartItemAddSchema(BaseModel):
    movie_id: int


class CartItemDetailSchema(BaseModel):
    id: int
    movie_id: int
    title: str
    price: Decimal
    genres: List[str]
    year: int
    added_at: datetime.datetime

    # 🛠️ Applied Fix: Uses model_config for Pydantic V2 compatibility
    model_config = ConfigDict(from_attributes=True)


class CartOverviewSchema(BaseModel):
    items: List[CartItemDetailSchema]
    total_price: Decimal

    # 🛠️ Applied Fix: Allows serialization from dict/ORM totals
    model_config = ConfigDict(from_attributes=True)
