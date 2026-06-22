from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from gateway.app.config import settings
from shared.security.jwt import decode_token

PUBLIC_PATHS = {
    "POST:/api/v1/users/auth/register",
    "POST:/api/v1/users/auth/login",
    "POST:/api/v1/users/auth/refresh",
    "GET:/health",
    "GET:/",
}


class AuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        path = request.url.path
        method = request.method
        key = f"{method}:{path}"

        if key in PUBLIC_PATHS or path.startswith("/health"):
            return await call_next(request)

        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return Response(
                content='{"detail":"Missing or invalid authorization header"}',
                status_code=401,
                media_type="application/json",
            )

        token = auth_header.split(" ")[1]
        try:
            payload = decode_token(token, settings.secret_key)
        except Exception:
            return Response(
                content='{"detail":"Invalid or expired token"}',
                status_code=401,
                media_type="application/json",
            )

        request.state.user_id = payload.get("sub")
        request.state.user_email = payload.get("email")

        return await call_next(request)
