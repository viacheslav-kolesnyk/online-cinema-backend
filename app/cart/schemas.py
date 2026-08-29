from pydantic import BaseModel
from decimal import Decimal
from typing import List
import datetime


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


class CartOverviewSchema(BaseModel):
    items: List[CartItemDetailSchema]
    total_price: Decimal
