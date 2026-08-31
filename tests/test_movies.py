import uuid
import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from decimal import Decimal

from app.movies.models import Movie, Certification
from app.auth.dependencies import get_current_user
from app.main import app

# Enforce strict function-level asynchronous test loop scoping
pytestmark = pytest.mark.asyncio


@pytest_asyncio.fixture(scope="function")
async def seed_movies(db_session: AsyncSession):
    """Seeds target movies with distinct pricing, years, ratings, and votes for evaluation."""
    cert = Certification(name="PG-13")
    db_session.add(cert)
    await db_session.flush()

    movie_a = Movie(
        name="Inception Christopher Nolan", year=2010, time=148, imdb=8.8, votes=2000000,
        uuid=str(uuid.uuid4()),
        description="A thief who steals corporate secrets through dream-sharing.",
        price=Decimal("14.99"), certification_id=cert.id
    )
    movie_b = Movie(
        name="The Matrix", year=1999, time=136, imdb=8.7, votes=1800000,
        uuid=str(uuid.uuid4()),
        description="A computer hacker learns about the true nature of reality.",
        price=Decimal("9.99"), certification_id=cert.id
    )
    db_session.add_all([movie_a, movie_b])
    await db_session.flush()
    return [movie_a, movie_b]


@pytest.mark.asyncio
async def test_catalog_pagination_and_text_search(client: AsyncClient, seed_movies):
    """Validates that full-text queries filter entries and limits respect page sizes with mock authentication."""
    # 1. Override authentication dependency to allow anonymous catalog lookups cleanly
    async def mock_anonymous_user():
        return None

    app.dependency_overrides[get_current_user] = mock_anonymous_user

    # 2. Test Text Search Engine parameter filtration
    response = await client.get("/api/v1/movies/catalog?search=Christopher")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["name"] == "Inception Christopher Nolan"

    # 3. Test Pagination limits mapping boundaries
    paginated_response = await client.get("/api/v1/movies/catalog?page=1&limit=1")
    assert paginated_response.status_code == 200
    assert len(paginated_response.json()) == 1

    # 4. Clean up application dependency overrides mapping context
    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_catalog_filtering_and_sorting(client: AsyncClient, seed_movies):
    """Validates threshold parameters filter items alongside sorted catalog lists."""
    # 1. Override authentication dependency to allow anonymous catalog lookups cleanly
    async def mock_anonymous_user():
        return None

    app.dependency_overrides[get_current_user] = mock_anonymous_user

    # 2. Test filtration limits (imdb >= 8.8)
    filter_response = await client.get("/api/v1/movies/catalog?min_imdb=8.8")
    assert filter_response.status_code == 200
    assert len(filter_response.json()) == 1

    # 3. Test sorting vectors (Price Descending)
    sort_response = await client.get("/api/v1/movies/catalog?sort_by=price_desc")
    assert sort_response.status_code == 200
    data = sort_response.json()
    assert float(data[0]["price"]) == 14.99
    assert float(data[1]["price"]) == 9.99

    # 4. Clean up application dependency overrides mapping context
    app.dependency_overrides.clear()
