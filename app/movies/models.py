import datetime
import uuid as uuid_pkg
from typing import Optional, List
from decimal import Decimal
from sqlalchemy import (
    ForeignKey, Integer, String, Float, Numeric, DateTime, Text, func, UniqueConstraint, Boolean
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class MovieGenre(Base):
    __tablename__ = "movie_genres"
    movie_id: Mapped[int] = mapped_column(Integer, ForeignKey("movies.id", ondelete="CASCADE"), primary_key=True)
    genre_id: Mapped[int] = mapped_column(Integer, ForeignKey("genres.id", ondelete="CASCADE"), primary_key=True)


class MovieDirector(Base):
    __tablename__ = "movie_directors"
    movie_id: Mapped[int] = mapped_column(Integer, ForeignKey("movies.id", ondelete="CASCADE"), primary_key=True)
    director_id: Mapped[int] = mapped_column(Integer, ForeignKey("directors.id", ondelete="CASCADE"), primary_key=True)


class MovieStar(Base):
    __tablename__ = "movie_stars"
    movie_id: Mapped[int] = mapped_column(Integer, ForeignKey("movies.id", ondelete="CASCADE"), primary_key=True)
    star_id: Mapped[int] = mapped_column(Integer, ForeignKey("stars.id", ondelete="CASCADE"), primary_key=True)


class Genre(Base):
    __tablename__ = "genres"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)

    movies: Mapped[List["Movie"]] = relationship("Movie", secondary="movie_genres", back_populates="genres")


class Star(Base):
    __tablename__ = "stars"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)

    movies: Mapped[List["Movie"]] = relationship("Movie", secondary="movie_stars", back_populates="stars")


class Director(Base):
    __tablename__ = "directors"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)

    movies: Mapped[List["Movie"]] = relationship("Movie", secondary="movie_directors", back_populates="directors")


class Certification(Base):
    __tablename__ = "certifications"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)

    movies: Mapped[List["Movie"]] = relationship("Movie", back_populates="certification")


class Movie(Base):
    __tablename__ = "movies"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    uuid: Mapped[uuid_pkg.UUID] = mapped_column(String(36), default=uuid_pkg.uuid4, unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    time: Mapped[int] = mapped_column(Integer, nullable=False)
    imdb: Mapped[float] = mapped_column(Float, nullable=False)
    votes: Mapped[int] = mapped_column(Integer, nullable=False)
    meta_score: Mapped[Optional[float]] = mapped_column(Float)
    gross: Mapped[Optional[float]] = mapped_column(Float)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    certification_id: Mapped[int] = mapped_column(Integer, ForeignKey("certifications.id", ondelete="RESTRICT"),
                                                  nullable=False)

    __table_args__ = (UniqueConstraint("name", "year", "time", name="uq_movie_name_year_time"),)

    certification: Mapped["Certification"] = relationship("Certification", back_populates="movies", lazy="selectin")
    genres: Mapped[List["Genre"]] = relationship("Genre", secondary="movie_genres", back_populates="movies",
                                                 lazy="selectin")
    directors: Mapped[List["Director"]] = relationship("Director", secondary="movie_directors", back_populates="movies",
                                                       lazy="selectin")
    stars: Mapped[List["Star"]] = relationship("Star", secondary="movie_stars", back_populates="movies",
                                               lazy="selectin")

    comments: Mapped[List["Comment"]] = relationship("Comment", back_populates="movie", cascade="all, delete-orphan")
    interactions: Mapped[List["MovieInteraction"]] = relationship("MovieInteraction", back_populates="movie",
                                                                  cascade="all, delete-orphan")


class Favorite(Base):
    __tablename__ = "user_favorites"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    movie_id: Mapped[int] = mapped_column(Integer, ForeignKey("movies.id", ondelete="CASCADE"), nullable=False)

    __table_args__ = (UniqueConstraint("user_id", "movie_id", name="uq_user_movie_favorite"),)
    movie: Mapped["Movie"] = relationship("Movie", lazy="selectin")


class Comment(Base):
    __tablename__ = "movie_comments"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    movie_id: Mapped[int] = mapped_column(Integer, ForeignKey("movies.id", ondelete="CASCADE"), nullable=False)
    parent_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("movie_comments.id", ondelete="CASCADE"),
                                                     nullable=True)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    movie: Mapped["Movie"] = relationship("Movie", back_populates="comments")
    replies: Mapped[List["Comment"]] = relationship("Comment", cascade="all, delete-orphan")


class MovieInteraction(Base):
    """Handles likes, dislikes, and explicit 10-point scale ratings."""
    __tablename__ = "movie_interactions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    movie_id: Mapped[int] = mapped_column(Integer, ForeignKey("movies.id", ondelete="CASCADE"), nullable=False)
    is_like: Mapped[Optional[bool]] = mapped_column(Boolean,
                                                    nullable=True)  # True = Like, False = Dislike, None = Neutral
    rating: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # 1-10 scale

    __table_args__ = (UniqueConstraint("user_id", "movie_id", name="uq_user_movie_interaction"),)
    movie: Mapped["Movie"] = relationship("Movie", back_populates="interactions")
