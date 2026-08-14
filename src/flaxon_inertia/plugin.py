"""Inertia.js plugin for Flaxon."""

import os
import asyncio

from typing import Optional, Dict, Any, Callable, List, Union
from dataclasses import dataclass

from flaxon import Flaxon
from flaxon.plugins import Plugin
from flaxon.http import Request, Response

from .response import InertiaResponse, InertiaRedirect
from .renderer import InertiaRenderer
from .shared import SharedData, LazyProp
from .asset import AssetManager
from .middleware import InertiaMiddleware
from .types import Props, Component


@dataclass
class InertiaConfig:
    """Configuration for Inertia plugin."""
    root_template: str = "templates/app.html"
    asset_version: Optional[str] = None
    ssr_enabled: bool = False
    ssr_host: str = "localhost"
    ssr_port: int = 13714
    ssr_timeout: float = 5.0
    shared_data: Optional[Dict[str, Any]] = None
    flash_key: str = "inertia_flash"
    version_key: str = "inertia_version"
    
    @classmethod
    def from_env(cls) -> "InertiaConfig":
        return cls(
            root_template=os.environ.get("INERTIA_ROOT_TEMPLATE", "templates/app.html"),
            asset_version=os.environ.get("INERTIA_ASSET_VERSION"),
            ssr_enabled=os.environ.get("INERTIA_SSR_ENABLED", "").lower() == "true",
            ssr_host=os.environ.get("INERTIA_SSR_HOST", "localhost"),
            ssr_port=int(os.environ.get("INERTIA_SSR_PORT", "13714")),
            ssr_timeout=float(os.environ.get("INERTIA_SSR_TIMEOUT", "5.0")),
            flash_key=os.environ.get("INERTIA_FLASH_KEY", "inertia_flash"),
            version_key=os.environ.get("INERTIA_VERSION_KEY", "inertia_version"),
        )


class InertiaPlugin(Plugin):
    """Inertia.js integration plugin for Flaxon."""
    
    name = "inertia"
    version = "0.1.0"
    
    def __init__(
        self,
        root_template: Optional[str] = None,
        asset_version: Optional[str] = None,
        ssr_enabled: bool = False,
        ssr_host: str = "localhost",
        ssr_port: int = 13714,
        ssr_timeout: float = 5.0,
        shared_data: Optional[Dict[str, Any]] = None,
        flash_key: str = "inertia_flash",
        version_key: str = "inertia_version",
        config: Optional[InertiaConfig] = None,
    ):
        if config:
            self.config = config
        else:
            env_config = InertiaConfig.from_env()
            self.config = InertiaConfig(
                root_template=root_template or env_config.root_template,
                asset_version=asset_version or env_config.asset_version,
                ssr_enabled=ssr_enabled or env_config.ssr_enabled,
                ssr_host=ssr_host or env_config.ssr_host,
                ssr_port=ssr_port or env_config.ssr_port,
                ssr_timeout=ssr_timeout or env_config.ssr_timeout,
                shared_data=shared_data or env_config.shared_data or {},
                flash_key=flash_key or env_config.flash_key,
                version_key=version_key or env_config.version_key,
            )
        
        self.asset_manager = AssetManager(self.config.asset_version)
        self.shared_data = SharedData(self.config.shared_data or {})
        self.renderer = InertiaRenderer(
            root_template=self.config.root_template,
            ssr_enabled=self.config.ssr_enabled,
            ssr_host=self.config.ssr_host,
            ssr_port=self.config.ssr_port,
            ssr_timeout=self.config.ssr_timeout,
        )
        self._app = None
    
    def setup(self, app: Flaxon) -> None:
        """Setup: store app reference, register middleware, load shared config."""
        self._app = app
        app.state.inertia = self
        app.add_middleware(InertiaMiddleware, plugin_instance=self)

        if hasattr(app, "config"):
            shared = app.config.get("INERTIA_SHARED_DATA", {})
            if shared:
                self.shared_data.register_many(shared)

    def on_startup(self) -> None:
        """Startup: initialize the SSR renderer."""
        asyncio.get_event_loop().create_task(self.renderer.startup())

    def on_shutdown(self) -> None:
        """Shutdown: cleanup renderer resources."""
        asyncio.get_event_loop().create_task(self.renderer.shutdown())
    
    def add_middleware(self, app) -> Callable:
        return InertiaMiddleware(app, self)
    
    async def render(
        self,
        component: Component,
        props: Optional[Props] = None,
        request: Optional[Request] = None,
    ) -> Response:
        """Render an Inertia page for either client routing or initial HTML load."""
        props = props or {}
        shared_props = await self.shared_data.get_all(request) if request else {}
        
        merged_props = {**shared_props, **props}
        
        # Handle Partial Reloads & Lazy Loading
        if request and self.is_inertia_partial(request):
            partial_component = self.get_partial_component(request)
            if partial_component == component:
                requested_keys = self.get_partial_data(request)
                filtered_props = {}
                for key, val in merged_props.items():
                    if key in requested_keys:
                        if isinstance(val, LazyProp):
                            filtered_props[key] = await val.resolve(request)
                        elif callable(val):
                            filtered_props[key] = val(request)
                        else:
                            filtered_props[key] = val
                merged_props = filtered_props
        
        # Filter out unresolved LazyProps for full reloads
        final_props = {}
        for key, val in merged_props.items():
            if isinstance(val, LazyProp):
                continue
            final_props[key] = val

        version = self.asset_manager.get_version()
        page_data = {
            "component": component,
            "props": final_props,
            "url": request.url.path if request else "/",
            "version": version,
        }
        
        # Initial Direct Browser Request -> Render HTML Document
        if not request or not self.is_inertia_request(request):
            render_result = await self.renderer.render(page_data)
            return Response(
                content=render_result["html"],
                status_code=200,
                headers={"Content-Type": "text/html; charset=utf-8"},
                media_type="text/html",
            )
        
        # Inertia AJAX Router Request -> Render JSON
        return InertiaResponse(
            component=component,
            props=final_props,
            version=version,
            url=request.url.path if request else "/",
        )
    
    def is_inertia_request(self, request: Request) -> bool:
        return request.headers.get("x-inertia") is not None
    
    def is_inertia_partial(self, request: Request) -> bool:
        return request.headers.get("x-inertia-partial-data") is not None
    
    def get_partial_component(self, request: Request) -> Optional[str]:
        return request.headers.get("x-inertia-partial-component")
    
    def get_partial_data(self, request: Request) -> List[str]:
        header = request.headers.get("x-inertia-partial-data")
        if header:
            return [k.strip() for k in header.split(",")]
        return []
    
    def is_inertia_version_mismatch(self, request: Request) -> bool:
        if request.method != "GET":
            return False
        current_version = self.asset_manager.get_version()
        request_version = request.headers.get("x-inertia-version")
        return request_version is not None and current_version != request_version
