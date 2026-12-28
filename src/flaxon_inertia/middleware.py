"""Protocol-level behaviour applied to every response."""

from __future__ import annotations

from typing import Any
from urllib.parse import quote


class InertiaMiddleware:
    def __init__(self, app: Any, plugin: Any) -> None:
        self.app = app
        self.plugin = plugin

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        headers = {k.lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}
        is_inertia = b"x-inertia" in headers
        method = scope.get("method", "GET")

        # Stale assets: tell the client to do a full page load.
        if (
            is_inertia
            and method == "GET"
            and headers.get(b"x-inertia-version", "") != self.plugin.version_string
        ):
            location = quote(scope.get("root_path", "") + scope.get("path", "/"), safe="/%:@")
            query = scope.get("query_string", b"").decode("latin-1")
            if query:
                location += "?" + query
            await send(
                {
                    "type": "http.response.start",
                    "status": 409,
                    "headers": [
                        (b"x-inertia-location", location.encode("latin-1")),
                        (b"content-length", b"0"),
                    ],
                }
            )
            await send({"type": "http.response.body", "body": b""})
            return

        async def send_wrapper(message: dict[str, Any]) -> None:
            if message["type"] == "http.response.start":
                # PUT/PATCH/DELETE must be followed up with a GET.
                if is_inertia and message["status"] == 302 and method in {"PUT", "PATCH", "DELETE"}:
                    message = {**message, "status": 303}
                message = {
                    **message,
                    "headers": [*message.get("headers", []), (b"vary", b"X-Inertia")],
                }
            await send(message)

        await self.app(scope, receive, send_wrapper)
