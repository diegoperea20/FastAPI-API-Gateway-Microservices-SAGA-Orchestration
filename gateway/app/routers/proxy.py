from fastapi import APIRouter, Path, Request

from gateway.app.services.service_client import get_service_client

router = APIRouter(prefix="/api/v1")


@router.get("/{service_name}/{path:path}")
@router.post("/{service_name}/{path:path}")
@router.put("/{service_name}/{path:path}")
@router.patch("/{service_name}/{path:path}")
@router.delete("/{service_name}/{path:path}")
async def proxy(
    service_name: str = Path(..., description="Service name: users, products, orders"),
    path: str = Path(..., description="Path within the service"),
    request: Request = None,
):
    client = get_service_client(service_name)
    return await client.forward(request.method, f"/{path}", request)
