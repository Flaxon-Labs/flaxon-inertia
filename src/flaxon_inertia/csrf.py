"""CSRF protection that recovers gracefully on Inertia requests."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlsplit

from flaxon.security.csrf import CSRFMiddleware

EXPIRED_COOKIE = "inertia_csrf_expired"


def referer_path(referer: str) -> str:
    """Path and query of the referring page. Never returns another origin."""
    parts = urlsplit(referer)
    path = "/" + parts.path.lstrip("/\\")
    return f"{path}?{parts.query}" if parts.query else path


class InertiaCSRFMiddleware(CSRFMiddleware):
    """Turn a rejected Inertia request into a redirect back with a fresh token."""

    def __init__(self, app: Any, secret_key: str, secure_cookies: bool = True) -> None:
        async def tracked(scope: dict[str, Any], receive: Any, send: Any) -> None:
            scope["inertia.csrf_passed"] = True
            await app(scope, receive, send)

        super().__init__(tracked, secret_key=secret_key, header_name="x-xsrf-token")
        self.secure = "; Secure" if secure_cookies else ""

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        headers = {k.lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}
        if scope.get("type") != "http" or b"x-inertia" not in headers:
            await super().__call__(scope, receive, send)
            return

        rejected = False

        async def recover(message: dict[str, Any]) -> None:
            nonlocal rejected
            if message["type"] == "http.response.start":
                rejected = message["status"] == 403 and not scope.get("inertia.csrf_passed")
                if rejected:
                    token = self.csrf.generate_token()
                    cookies = [
                        f"XSRF-TOKEN={token}; Path=/; SameSite=Lax{self.secure}",
                        f"{EXPIRED_COOKIE}=1; Path=/; Max-Age=60; HttpOnly; "
                        f"SameSite=Lax{self.secure}",
                    ]
                    location = referer_path(headers.get(b"referer", ""))
                    await send({
                        "type": "http.response.start",
                        "status": 303,
                        "headers": [
                            (b"location", location.encode("latin-1", "ignore")),
                            (b"content-length", b"0"),
                            *[(b"set-cookie", c.encode("latin-1")) for c in cookies],
                        ],
                    })
                    await send({"type": "http.response.body", "body": b""})
                    return
            if not rejected:
                await send(message)

        await super().__call__(scope, receive, recover)
