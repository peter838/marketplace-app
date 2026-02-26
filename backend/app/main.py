"""
Marketplace Apps Platform - FastAPI on AWS Lambda
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from mangum import Mangum

from app.core.config import settings
from app.api import apps, capabilities, auth, products

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Serverless platform for third-party app integrations",
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
app.include_router(auth.router, prefix="/v1/auth", tags=["Authentication"])
app.include_router(apps.router, prefix="/v1/apps", tags=["Apps"])
app.include_router(capabilities.router, prefix="/v1/capabilities", tags=["Capabilities"])
app.include_router(products.router, prefix="/v1/products", tags=["Products"])


@app.get("/health")
async def health_check():
    return {"status": "healthy", "version": settings.VERSION}


@app.get("/")
async def root():
    return {
        "name": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "docs": "/docs",
    }


# Lambda handler
handler = Mangum(app, lifespan="off")
