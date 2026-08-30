from __future__ import annotations

import datetime
import uuid
from decimal import Decimal
from enum import Enum
from typing import Optional, List, Any
from pydantic import BaseModel, Field, ConfigDict


class SortAttributeEnum(str, Enum):
    PRICE_ASC = "price_asc"
    PRICE_DESC = "price_desc"
    RELEASE_DATE = "release_date"

    # 🛠️ Applied Fix: Capitalized to POPULARITY to match the router's lookup expectation perfectly
    POPULARITY = "popularity"

    IMDB_RATING = "imdb_rating"


class GenreCountSchema(BaseModel):
    genre_id: int
    name: str
    movie_count: int


# --- NESTED SUB-SCHEMAS FOR COMPLIANT JSON ORM SERIALIZATION ---

class NestedCertificationSchema(BaseModel):
    id: int
    name: str
    model_config = ConfigDict(from_attributes=True)


class NestedGenreSchema(BaseModel):
    id: int
    name: str
    model_config = ConfigDict(from_attributes=True)


class NestedDirectorSchema(BaseModel):
    id: int
    name: str
    model_config = ConfigDict(from_attributes=True)


class NestedStarSchema(BaseModel):
    id: int
    name: str
    model_config = ConfigDict(from_attributes=True)


class MovieResponseSchema(BaseModel):
    id: int
    uuid: uuid.UUID
    name: str
    year: int
    time: int
    imdb: float
    votes: int
    meta_score: Optional[float] = None
    gross: Optional[float] = None
    description: str
    price: Decimal
    certification: Optional[NestedCertificationSchema] = None
    genres: List[NestedGenreSchema] = []
    directors: List[NestedDirectorSchema] = []
    stars: List[NestedStarSchema] = []

    model_config = ConfigDict(from_attributes=True)


# 🛠️ Applied Fix: Re-installing the explicit create/update definition
class MovieCreateUpdateSchema(BaseModel):
    name: str = Field(..., min_length=1)
    year: int = Field(..., ge=1888)
    time: int = Field(..., gt=0)
    imdb: float = Field(..., ge=0.0, le=10.0)
    votes: int = Field(0, ge=0)
    meta_score: Optional[float] = Field(None, ge=0.0, le=100.0)
    gross: Optional[float] = Field(None, ge=0.0)
    description: str
    price: Decimal = Field(..., max_digits=10, decimal_places=2, gt=0)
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
    parent_id: Optional[int] = None
    text: str
    created_at: Any

    model_config = ConfigDict(from_attributes=True)


class RateMovieSchema(BaseModel):
    rating: int = Field(..., ge=1, le=10)
