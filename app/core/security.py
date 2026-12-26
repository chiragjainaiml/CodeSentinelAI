from __future__ import annotations
import hmac
import os
import re
import uuid
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{1,80}$")


def api_key_configured() -> bool:
    return bool(os.getenv("CODE_SENTINEL_API_KEY", "").strip())


def api_key_required() -> bool:
    # Production always fails closed. Development/test remains opt-in.
    if os.getenv("APP_ENV", "development").strip().lower() == "production":
        return True
    return os.getenv("CODE_SENTINEL_REQUIRE_API_KEY", "0").strip().lower() in {"1", "true", "yes"}


def is_authorized(provided: str | None, expected: str | None = None) -> bool:
    expected = (expected if expected is not None else os.getenv("CODE_SENTINEL_API_KEY", "")).strip()
    if not expected or not provided:
        return False
    return hmac.compare_digest(provided.strip(), expected)


class PlatformSecurityMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        path = request.url.path
        if path.startswith("/api/v1/") and api_key_required():
            expected = os.getenv("CODE_SENTINEL_API_KEY", "").strip()
            if not expected:
                return JSONResponse({"detail": "API key enforcement is enabled but CODE_SENTINEL_API_KEY is not configured."}, status_code=503)
            auth = request.headers.get("authorization", "")
            supplied = auth[7:].strip() if auth.lower().startswith("bearer ") else request.headers.get("x-api-key")
            if not is_authorized(supplied, expected):
                return JSONResponse({"detail": "Valid API key required."}, status_code=401, headers={"WWW-Authenticate": "Bearer"})
        request_id = request.headers.get("x-request-id", "")
        if not _REQUEST_ID.fullmatch(request_id):
            request_id = uuid.uuid4().hex
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"
        return response
