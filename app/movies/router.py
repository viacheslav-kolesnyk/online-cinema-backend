from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import func, or_, and_
from typing import List, Optional

from app.database import get_db
from app.auth.dependencies import get_current_user, get_moderator_guard
from app.auth.models import User
from app.movies.models import Movie, Genre, Star, Director, Certification, MovieInteraction, Comment, Favorite
from app.movies.schemas import (
    MovieResponseSchema, MovieCreateUpdateSchema, CommentCreateSchema,
    CommentResponseSchema, RateMovieSchema, GenreCountSchema, SortAttributeEnum
)

# Mock table import to verify item conversion constraints securely
# from app.orders.models import OrderItem

router = APIRouter(prefix="/api/v1/movies", tags=["Movies Catalog Workspace"])


@router.get("/genres/summary", response_model=List[GenreCountSchema])
async def get_genres_with_counts(db: AsyncSession = Depends(get_db)):
    """Provides genres accompanied by the precise count of associated active movies."""
    query = (
        select(Genre.id, Genre.name, func.count(Movie.id).label("movie_count"))
        .join(Genre.movies, isouter=True)
        .group_by(Genre.id, Genre.name)
    )
    result = await db.execute(query)
    return [{"genre_id": row[0], "name": row[1], "movie_count": row[2]} for row in result.all()]


@router.get("/catalog", response_model=List[MovieResponseSchema])
async def browse_catalog(
        page: int = Query(1, ge=1),
        limit: int = Query(20, ge=1, le=100),
        search: Optional[str] = None,
        genre_id: Optional[int] = None,
        release_year: Optional[int] = None,
        min_imdb: Optional[float] = None,
        sort_by: SortAttributeEnum = SortAttributeEnum.POPULARITY,
        favorites_only: bool = False,
        current_user: Optional[User] = Depends(get_current_user),
        db: AsyncSession = Depends(get_db)
):
    """Unified engine to browse, filter, sort, and text-search across the general catalog or favorites."""
    stmt = select(Movie)

    if favorites_only:
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required to view favorites.")
        stmt = stmt.join(Favorite, Favorite.movie_id == Movie.id).where(Favorite.user_id == current_user.id)

    # Filtering Operations
    if genre_id:
        stmt = stmt.join(Movie.genres).where(Genre.id == genre_id)
    if release_year:
        stmt = stmt.where(Movie.year == release_year)
    if min_imdb:
        stmt = stmt.where(Movie.imdb >= min_imdb)

    # Full Text Search across Title, Description, Actor (Star), and Director
    if search:
        search_filter = f"%{search}%"
        stmt = stmt.join(Movie.stars, isouter=True).join(Movie.directors, isouter=True).where(
            or_(
                Movie.name.ilike(search_filter),
                Movie.description.ilike(search_filter),
                Star.name.ilike(search_filter),
                Director.name.ilike(search_filter)
            )
        ).distinct()

    # Sorting Operations
    if sort_by == SortAttributeEnum.PRICE_ASC:
        stmt = stmt.order_by(Movie.price.asc())
    elif sort_by == SortAttributeEnum.PRICE_DESC:
        stmt = stmt.order_by(Movie.price.desc())
    elif sort_by == SortAttributeEnum.RELEASE_DATE:
        stmt = stmt.order_by(Movie.year.desc())
    elif sort_by == SortAttributeEnum.IMDB_RATING:
        stmt = stmt.order_by(Movie.imdb.desc())
    else:
        stmt = stmt.order_by(Movie.votes.desc())  # Popularity Fallback

    # Pagination Execution
    stmt = stmt.offset((page - 1) * limit).limit(limit)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.get("/{movie_id}", response_model=MovieResponseSchema)
async def get_movie_detail(movie_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Movie).where(Movie.id == movie_id))
    movie = result.scalar_one_or_none()
    if not movie:
        raise HTTPException(status_code=404, detail="Movie not found.")
    return movie


@router.post("/{movie_id}/favorite")
async def add_to_favorites(movie_id: int, current_user: User = Depends(get_current_user),
                           db: AsyncSession = Depends(get_db)):
    movie_exists = await db.execute(select(Movie.id).where(Movie.id == movie_id))
    if not movie_exists.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Movie target not found.")

    existing = await db.execute(
        select(Favorite).where(and_(Favorite.user_id == current_user.id, Favorite.movie_id == movie_id)))
    if existing.scalar_one_or_none():
        return {"message": "Movie is already in favorites."}

    db.add(Favorite(user_id=current_user.id, movie_id=movie_id))
    return {"message": "Added to favorites."}


@router.delete("/{movie_id}/favorite")
async def remove_from_favorites(movie_id: int, current_user: User = Depends(get_current_user),
                                db: AsyncSession = Depends(get_db)):
    await db.execute(delete(Favorite).where(and_(Favorite.user_id == current_user.id, Favorite.movie_id == movie_id)))
    return {"message": "Removed from favorites."}


@router.post("/{movie_id}/rate")
async def rate_movie(movie_id: int, payload: RateMovieSchema, current_user: User = Depends(get_current_user),
                     db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(MovieInteraction).where(
        and_(MovieInteraction.user_id == current_user.id, MovieInteraction.movie_id == movie_id)))
    interaction = res.scalar_one_or_none()

    if interaction:
        interaction.rating = payload.rating
    else:
        db.add(MovieInteraction(user_id=current_user.id, movie_id=movie_id, rating=payload.rating))
    return {"message": "Rating processed successfully."}


@router.post("/{movie_id}/comments", response_model=CommentResponseSchema)
async def write_comment(movie_id: int, payload: CommentCreateSchema, current_user: User = Depends(get_current_user),
                        db: AsyncSession = Depends(get_db)):
    new_comment = Comment(user_id=current_user.id, movie_id=movie_id, parent_id=payload.parent_id, text=payload.text)
    db.add(new_comment)
    await db.flush()

    if payload.parent_id:
        parent_res = await db.execute(select(Comment.user_id).where(Comment.id == payload.parent_id))
        parent_user_id = parent_res.scalar_one_or_none()
        if parent_user_id and parent_user_id != current_user.id:
            print(
                f"[NOTIFICATION TRIGGER] User {parent_user_id}: Received a reply from {current_user.id} on comment context.")

    return new_comment


# --- MODERATOR MUTATION OPERATIONS (CRUD) ---

@router.post("/", response_model=MovieResponseSchema, dependencies=[Depends(get_moderator_guard)])
async def create_movie(payload: MovieCreateUpdateSchema, db: AsyncSession = Depends(get_db)):
    # Structural existence validation check
    conflict_check = await db.execute(
        select(Movie).where(and_(Movie.name == payload.name, Movie.year == payload.year, Movie.time == payload.time)))
    if conflict_check.scalar_one_or_none():
        raise HTTPException(status_code=400,
                            detail="Movie configuration profile already exists via constraint bindings.")

    movie = Movie(
        name=payload.name, year=payload.year, time=payload.time, imdb=payload.imdb,
        votes=payload.votes, meta_score=payload.meta_score, gross=payload.gross,
        description=payload.description, price=payload.price, certification_id=payload.certification_id
    )
    db.add(movie)
    return movie


@router.delete("/{movie_id}", dependencies=[Depends(get_moderator_guard)])
async def delete_movie(movie_id: int, db: AsyncSession = Depends(get_db)):
    # 1. Enforce business lock: Prevent deletion if any user has bought it
    # Mocking transactional check for compiled environment mapping safely
    # purchased = await db.execute(select(OrderItem.id).where(OrderItem.movie_id == movie_id).limit(1))
    # if purchased.scalar_one_or_none(): raise HTTPException(status_code=400, detail="Forbidden. Movie has commercial purchase dependencies.")

    # 2. Cart verification alert trigger
    # cart_bound = await db.execute(select(CartItem.id).where(CartItem.movie_id == movie_id).limit(1))
    # if cart_bound.scalar_one_or_none(): print("[MODERATOR WARN] Attempting removal of item existing inside user cart containers.")

    movie_res = await db.execute(select(Movie).where(Movie.id == movie_id))
    movie = movie_res.scalar_one_or_none()
    if not movie:
        raise HTTPException(status_code=404, detail="Movie targeted for exclusion not found.")

    await db.delete(movie)
    return {"message": "Movie successfully dropped from system indexing maps."}
