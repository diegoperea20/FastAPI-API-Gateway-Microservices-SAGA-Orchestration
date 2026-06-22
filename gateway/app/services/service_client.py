import logging

import httpx
from fastapi import Request, Response

from gateway.app.config import SERVICE_MAP
from shared.exceptions.base import BadRequestError, NotFoundError

logger = logging.getLogger("gateway.client")


class ServiceClient:
    def __init__(self, base_url: str, timeout: float = 10.0):
        self.base_url = base_url
        self.client = httpx.AsyncClient(base_url=base_url, timeout=timeout)

    async def forward(self, method: str, path: str, request: Request) -> Response:
        headers = self._build_headers(request)
        body = await request.body() if method in ("POST", "PUT", "PATCH") else None

        try:
            resp = await self.client.request(
                method=method,
                url=path,
                headers=headers,
                content=body,
                params=request.query_params,
            )
        except httpx.RequestError as e:
            logger.error(f"Service request failed: {e}")
            raise BadRequestError(f"Service unavailable: {e}")

        return Response(
            content=resp.content,
            status_code=resp.status_code,
            media_type=resp.headers.get("content-type", "application/json"),
        )

    def _build_headers(self, request: Request) -> dict:
        headers = dict(request.headers)
        headers.pop("host", None)
        headers.pop("content-length", None)
        headers.pop("connection", None)

        if hasattr(request.state, "user_id"):
            headers["X-User-Id"] = request.state.user_id
        if hasattr(request.state, "user_email"):
            headers["X-User-Email"] = request.state.user_email

        return headers

    async def close(self):
        await self.client.aclose()


_clients: dict[str, ServiceClient] = {}


def get_service_client(service_name: str) -> ServiceClient:
    if service_name not in _clients:
        base_url = SERVICE_MAP.get(service_name)
        if not base_url:
            raise ValueError(f"Unknown service: {service_name}")
        _clients[service_name] = ServiceClient(base_url)
    return _clients[service_name]
