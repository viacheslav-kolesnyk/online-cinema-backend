from fastapi import FastAPI
from app.config import settings
from app.auth.router import router as auth_router

app = FastAPI(
    title=settings.PROJECT_NAME,
    version="1.0.0",
    docs_url=None,       # Standard endpoints turned off for custom protected routes
    redoc_url=None,
    openapi_url=None
)

# Attach authentication routing layers
app.include_router(auth_router)


@app.get("/healthz", tags=["Infrastructure Monitoring"])
async def infrastructure_health_ping():
    return {"status": "healthy", "service": settings.PROJECT_NAME}
