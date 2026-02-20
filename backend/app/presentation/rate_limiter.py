import time
from collections import defaultdict

from starlette.types import ASGIApp, Receive, Scope, Send


class RateLimiter:
    tokens: defaultdict[str, float]
    last_update: defaultdict[str, float]

    def __init__(
        self,
        requests_per_minute: int = 60,
        burst_size: int = 10,
    ) -> None:
        self.requests_per_minute = requests_per_minute
        self.burst_size = burst_size
        self.tokens = defaultdict(lambda: burst_size)
        self.last_update = defaultdict(float)

    def is_allowed(self, key: str) -> bool:
        now = time.time()
        time_passed = now - self.last_update[key]
        self.last_update[key] = now

        self.tokens[key] = min(
            self.burst_size,
            self.tokens[key] + time_passed * (self.requests_per_minute / 60.0),
        )

        if self.tokens[key] >= 1:
            self.tokens[key] -= 1
            return True
        return False


class RateLimitMiddleware:
    app: ASGIApp
    limiter: RateLimiter

    def __init__(
        self,
        app: ASGIApp,
        requests_per_minute: int = 60,
        burst_size: int = 10,
    ) -> None:
        self.app = app
        self.limiter = RateLimiter(requests_per_minute, burst_size)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        client_key = self._get_client_key(scope)
        if not self.limiter.is_allowed(client_key):
            await self._send_rate_limit_response(send)
            return

        await self.app(scope, receive, send)

    def _get_client_key(self, scope: Scope) -> str:
        headers: dict[bytes, bytes] = dict(scope.get("headers", []))
        api_key = headers.get(b"x-api-key")
        if api_key:
            return api_key.decode()
        forwarded = headers.get(b"X-Forwarded-For")
        if forwarded:
            return forwarded.decode().split(",")[0].strip()
        real_ip = headers.get(b"X-Real-Ip")
        if real_ip:
            return real_ip.decode()
        client: tuple[str, int] | None = scope.get("client")
        return client[0] if client else "unknown"

    async def _send_rate_limit_response(self, send: Send) -> None:
        await send({
            "type": "http.response.start",
            "status": 429,
            "headers": [[b"content-type", b"application/json"]],
        })
        await send({
            "type": "http.response.body",
            "body": b'{"detail": "Rate limit exceeded. Try again later."}',
        })
