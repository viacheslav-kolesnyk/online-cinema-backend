from fastapi import FastAPI
from app.config import settings
from app.auth.router import router as auth_router
from app.movies.router import router as movies_router
from app.cart.router import router as cart_router
from app.orders.models import Order  # Force runtime discovery
from app.orders.router import router as orders_router
from app.payments.router import router as payments_router

app = FastAPI(
    title=settings.PROJECT_NAME,
    version="1.0.0",
    docs_url=None,
    redoc_url=None,
    openapi_url=None
)

# Attach all domain routers to the application context
app.include_router(auth_router)
app.include_router(movies_router)
app.include_router(cart_router)
app.include_router(orders_router)
app.include_router(payments_router)


@app.get("/healthz", tags=["Infrastructure Monitoring"])
async def infrastructure_health_ping():
    return {"status": "healthy", "service": settings.PROJECT_NAME}
