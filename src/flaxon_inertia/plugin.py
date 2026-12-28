"""Inertia.js plugin for Flaxon."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote

from flaxon.http import Request, Response
from flaxon.plugins import Plugin
from flaxon.security.csrf import CSRF, CSRFMiddleware

from .asset import AssetManager
from .middleware import InertiaMiddleware
from .renderer import InertiaRenderer
from .response import InertiaRedirect, InertiaResponse
from .shared import LazyProp, SharedData, resolve


def _env_bool(name: str) -> bool:
    return os.environ.get(name, "").lower() in {"1", "true", "yes"}


@dataclass
class InertiaConfig:
    root_template: str = "templates/app.html"
    asset_version: str | None = None
    ssr_enabled: bool = False
    ssr_host: str = "localhost"
    ssr_port: int = 13714
    ssr_timeout: float = 5.0
    flash_key: str = "inertia_flash"
    csrf_secret: str | None = None
    secure_cookies: bool = True

    @classmethod
    def from_mapping(cls, values: Any) -> InertiaConfig:
        config = cls()
        for name in cls.__dataclass_fields__:
            value = values.get(f"INERTIA_{name.upper()}")
            if value is not None:
                setattr(config, name, value)
        return config

    @classmethod
    def from_env(cls) -> InertiaConfig:
        config = cls.from_mapping(os.environ)
        config.ssr_port = int(config.ssr_port)
        config.ssr_timeout = float(config.ssr_timeout)
        if "INERTIA_SSR_ENABLED" in os.environ:
            config.ssr_enabled = _env_bool("INERTIA_SSR_ENABLED")
        if "INERTIA_SECURE_COOKIES" in os.environ:
            config.secure_cookies = _env_bool("INERTIA_SECURE_COOKIES")
        return config


class InertiaPlugin(Plugin):
    name = "inertia"
    version = "0.2.0"

    def __init__(
        self,
        config: InertiaConfig | None = None,
        shared_data: dict[str, Any] | None = None,
        **options: Any,
    ) -> None:
        self.config = config or InertiaConfig.from_env()
        for key, value in options.items():
            if key not in InertiaConfig.__dataclass_fields__:
                raise TypeError(f"Unknown option: {key}")
            setattr(self.config, key, value)
        self.asset_manager = AssetManager(self.config.asset_version)
        self.shared_data = SharedData(shared_data)
        ssr_url = (
            f"http://{self.config.ssr_host}:{self.config.ssr_port}/render"
            if self.config.ssr_enabled
            else None
        )
        self.renderer = InertiaRenderer(self.config.root_template, ssr_url, self.config.ssr_timeout)
        self._csrf = CSRF(self.config.csrf_secret) if self.config.csrf_secret else None
        self._app: Any = None

    @classmethod
    def from_config(cls, values: Any) -> InertiaPlugin:
        return cls(config=InertiaConfig.from_mapping(values))

    @property
    def version_string(self) -> str:
        return self.asset_manager.get_version()

    def setup(self, app: Any) -> None:
        if self._app is app:
            return
        if self._app is not None:
            raise RuntimeError("InertiaPlugin is already attached to another app")
        self._app = app
        app.state.inertia = self
        app.add_middleware(InertiaMiddleware, plugin=self)
        if self._csrf:
            # Inertia's HTTP client echoes the XSRF-TOKEN cookie in X-XSRF-TOKEN.
            app.add_middleware(
                CSRFMiddleware, secret_key=self.config.csrf_secret, header_name="x-xsrf-token"
            )
        app.on_shutdown(self.renderer.close)

    def init_app(self, app: Any) -> InertiaPlugin:
        """Synchronous setup. Use this at module level."""
        self.setup(app)
        return self

    def redirect(
        self,
        request: Request,
        url: str,
        *,
        flash: dict[str, Any] | None = None,
        errors: dict[str, str] | None = None,
    ) -> InertiaRedirect:
        """Redirect after a write, carrying flash messages or validation errors to the next page."""
        if flash or errors:
            request.session[self.config.flash_key] = {"flash": flash or {}, "errors": errors or {}}
        return InertiaRedirect(url)

    async def render(
        self, component: str, props: dict[str, Any] | None, request: Request
    ) -> Response:
        is_inertia = request.headers.get("x-inertia") is not None
        props = {**self.shared_data.all(), **(props or {})}

        only: set[str] = set()
        excluded: set[str] = set()
        if is_inertia and request.headers.get("x-inertia-partial-component") == component:
            only = self._keys(request, "x-inertia-partial-data")
            excluded = self._keys(request, "x-inertia-partial-except")

        resolved: dict[str, Any] = {}
        for key, value in props.items():
            if (only and key not in only) or key in excluded:
                continue
            if isinstance(value, LazyProp) and key not in only:
                continue
            resolved[key] = await resolve(value, request)

        # Read the session only if the visitor already has one.
        stored: dict[str, Any] = {}
        if self._app is not None and request.cookies.get(self._app.sessions.cookie_name):
            if request.session.get(self.config.flash_key):
                stored = request.session.pop(self.config.flash_key)
        resolved["flash"] = stored.get("flash", {})
        resolved["errors"] = stored.get("errors", {})

        url = quote(request.scope.get("root_path", "") + request.path, safe="/%:@")
        query = request.scope.get("query_string", b"").decode("latin-1")
        page = {
            "component": component,
            "props": resolved,
            "url": f"{url}?{query}" if query else url,
            "version": self.version_string,
        }

        if is_inertia:
            response: Response = InertiaResponse(page)
        else:
            response = Response(
                await self.renderer.render(page), media_type="text/html; charset=utf-8"
            )
        if self._csrf:
            secure = "; Secure" if self.config.secure_cookies else ""
            response.headers.add(
                "set-cookie",
                f"XSRF-TOKEN={self._csrf.generate_token()}; Path=/; SameSite=Lax{secure}",
            )
        return response

    @staticmethod
    def _keys(request: Request, header: str) -> set[str]:
        return {
            key.strip() for key in (request.headers.get(header) or "").split(",") if key.strip()
        }
