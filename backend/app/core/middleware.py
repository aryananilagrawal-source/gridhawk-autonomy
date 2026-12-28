from collections import defaultdict, deque
import time
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse


class SecurityAndRateLimitMiddleware(BaseHTTPMiddleware):
    """Adds security headers and per-IP sliding-window rate limiting."""

    def __init__(self, app, requests_per_minute: int = 300) -> None:
        super().__init__(app)
        self.rpm = requests_per_minute
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    async def dispatch(self, request: Request, call_next) -> Response:
        client_ip = request.client.host if request.client else "unknown"
        now = time.time()
        window = self._hits[client_ip]
        while window and now - window[0] > 60.0:
            window.popleft()

        if len(window) >= self.rpm:
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded. Retry in a few seconds."},
            )
        window.append(now)

        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["X-RateLimit-Limit"] = str(self.rpm)
        response.headers["X-RateLimit-Remaining"] = str(max(0, self.rpm - len(window)))
        return response
