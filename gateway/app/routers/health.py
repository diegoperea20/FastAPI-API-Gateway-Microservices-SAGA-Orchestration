from fastapi import APIRouter

from gateway.app.config import SERVICE_MAP

router = APIRouter(tags=["Health"])


@router.get("/health")
def health():
    return {"service": "API Gateway", "status": "healthy", "services": list(SERVICE_MAP.keys())}
