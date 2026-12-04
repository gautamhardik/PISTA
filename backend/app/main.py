from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.logging import setup_logging, logger
from app.core.database import init_db
from app.core.security import require_api_key
from app.api.routes import health, prediction, model, analytics, payments

setup_logging()

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    logger.info("Initializing PISTA Backend Service...")
    init_db()
    if not settings.PISTA_API_KEY:
        logger.warning("PISTA_API_KEY is not set: the API accepts unauthenticated requests.")
    if not settings.razorpay_configured:
        logger.warning("Razorpay credentials are not set: payment endpoints will answer 503.")
    # Model artifacts loaded at module level in model_service
    yield
    # Shutdown
    logger.info("Shutting down PISTA Backend Service.")

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Real-time fraud risk scoring and case routing API backed by a LightGBM model.",
    lifespan=lifespan
)

# CORS: explicit origins only, and no credentials (the API uses a header key, not cookies)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=["Content-Type", "X-API-Key", "X-Actor"],
)

# Include Routers
app.include_router(health.router, tags=["Health"])
api_key = [Depends(require_api_key)]
app.include_router(prediction.router, prefix=settings.API_V1_PREFIX, tags=["Predictions"], dependencies=api_key)
app.include_router(model.router, prefix=settings.API_V1_PREFIX, tags=["Model Governance"], dependencies=api_key)
app.include_router(analytics.router, prefix=settings.API_V1_PREFIX, tags=["Analytics & Queues"], dependencies=api_key)
# The payments router applies the key per route: the webhook is authenticated by its HMAC signature instead.
app.include_router(payments.router, prefix=settings.API_V1_PREFIX, tags=["Razorpay Test Integration"])

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)

# Vercel / AWS Lambda ASGI handler (mangum adapts FastAPI for serverless)
try:
    from mangum import Mangum
    # Ensure DB tables exist on serverless cold start (lifespan won't fire)
    init_db()
    handler = Mangum(app, lifespan="off")
except ImportError:
    pass
