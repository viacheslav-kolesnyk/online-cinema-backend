import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from decimal import Decimal
from app.movies.models import Movie, Certification

@pytest.fixture
async def seed_movies(db_session: AsyncSession):
    """Seeds target movies with distinct pricing, years, ratings, and votes for matrix evaluation."""
    cert = Certification(name="PG-13")
    db_session.add(cert)
    await db_session.flush()

    movie_a = Movie(
        name="Inception Christopher Nolan", year=2010, time=148, imdb=8.8, votes=2000000,
        description="A thief who steals corporate secrets through dream-sharing.",
        price=Decimal("14.99"), certification_id=cert.id
    )
    movie_b = Movie(
        name="The Matrix", year=1999, time=136, imdb=8.7, votes=1800000,
        description="A computer hacker learns from mysterious rebels about the true nature of reality.",
        price=Decimal("9.99"), certification_id=cert.id
    )
    movie_c = Movie(
        name="Interstellar", year=2014, time=169, imdb=8.6, votes=1500000,
        description="A team of explorers travel through a wormhole in space in search of survival.",
        price=Decimal("19.99"), certification_id=cert.id
    )
    db_session.add_all([movie_a, movie_b, movie_c])
    await db_session.flush()
    return [movie_a, movie_b, movie_c]

@pytest.mark.asyncio
async def test_catalog_pagination_and_text_search(client: AsyncClient, seed_movies):
    """Validates full-text search capability and page limit boundaries."""
    # Test text search matching director/title terms
    response = await client.get("/api/v1/movies/catalog?search=Christopher")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["name"] == "Inception Christopher Nolan"

    # Test explicit pagination boundaries
    paginated_response = await client.get("/api/v1/movies/catalog?page=1&limit=2")
    assert paginated_response.status_code == 200
    assert len(paginated_response.json()) == 2

@pytest.mark.asyncio
async def test_catalog_filtering_and_sorting(client: AsyncClient, seed_movies):
    """Validates criteria filtration alongside diverse sorting vector orientations."""
    # Filter by minimum IMDb rating
    filter_response = await client.get("/api/v1/movies/catalog?min_imdb=8.7")
    assert filter_response.status_code == 200
    assert len(filter_response.json()) == 2

    # Sort by price descending
    sort_response = await client.get("/api/v1/movies/catalog?sort_by=price_desc")
    assert sort_response.status_code == 200
    data = sort_response.json()
    assert float(data[0]["price"]) == 19.99
    assert float(data[2]["price"]) == 9.99
