from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from gateway.app.config import settings
from gateway.app.middleware.auth import AuthMiddleware
from gateway.app.middleware.logging import LoggingMiddleware
from gateway.app.middleware.rate_limit import RateLimitMiddleware
from gateway.app.routers import health, proxy
from gateway.app.services.service_client import _clients


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    for client in _clients.values():
        await client.close()


app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_hosts,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(LoggingMiddleware)
app.add_middleware(AuthMiddleware)
app.add_middleware(RateLimitMiddleware)

app.include_router(health.router)
app.include_router(proxy.router)


@app.get("/")
def root():
    return {
        "service": settings.app_name,
        "version": "0.1.0",
        "endpoints": {
            "health": "/health",
            "users": "/api/v1/users/...",
            "products": "/api/v1/products/...",
            "orders": "/api/v1/orders/...",
        },
    }
