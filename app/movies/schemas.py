from pydantic import BaseModel, Field, condecimal
from typing import Optional, List, Any
from enum import Enum
from decimal import Decimal
import uuid


class SortAttributeEnum(str, Enum):
    PRICE_ASC = "price_asc"
    PRICE_DESC = "price_desc"
    RELEASE_DATE = "release_date"
    POPULARITY = "popularity"
    IMDB_RATING = "imdb_rating"


class GenreCountSchema(BaseModel):
    genre_id: int
    name: str
    movie_count: int


class MovieResponseSchema(BaseModel):
    id: int
    uuid: uuid.UUID
    name: str
    year: int
    time: int
    imdb: float
    votes: int
    meta_score: Optional[float]
    gross: Optional[float]
    description: str
    price: Decimal
    certification: Any
    genres: List[Any]
    directors: List[Any]
    stars: List[Any]

    class Config:
        from_attributes = True


class MovieCreateUpdateSchema(BaseModel):
    name: str = Field(..., min_length=1)
    year: int = Field(..., ge=1888)
    time: int = Field(..., gt=0)
    imdb: float = Field(..., ge=0.0, le=10.0)
    votes: int = Field(0, ge=0)
    meta_score: Optional[float] = Field(None, ge=0.0, le=100.0)
    gross: Optional[float] = Field(None, ge=0.0)
    description: str
    price: condecimal(max_digits=10, decimal_places=2) = Field(..., gt=0)
    certification_id: int
    genre_ids: List[int] = []
    director_ids: List[int] = []
    star_ids: List[int] = []


class CommentCreateSchema(BaseModel):
    text: str = Field(..., min_length=1)
    parent_id: Optional[int] = None


class CommentResponseSchema(BaseModel):
    id: int
    user_id: int
    movie_id: int
    parent_id: Optional[int]
    text: str
    created_at: Any

    class Config:
        from_attributes = True


class RateMovieSchema(BaseModel):
    rating: int = Field(..., ge=1, le=10)
