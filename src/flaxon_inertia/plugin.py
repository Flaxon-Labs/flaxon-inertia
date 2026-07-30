"""Inertia.js plugin for Flaxon."""

import os
from typing import Optional, Dict, Any, Callable, Union
from dataclasses import dataclass, field

from flaxon import Flaxon
from flaxon.plugin import Plugin
from flaxon.http import Request, Response

from .response import InertiaResponse, InertiaRedirect
from .renderer import InertiaRenderer
from .shared import SharedData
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
        """Load configuration from environment variables."""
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
    
    @classmethod
    def from_dict(cls, config: Dict[str, Any]) -> "InertiaConfig":
        """Load configuration from dictionary."""
        return cls(
            root_template=config.get("INERTIA_ROOT_TEMPLATE", "templates/app.html"),
            asset_version=config.get("INERTIA_ASSET_VERSION"),
            ssr_enabled=config.get("INERTIA_SSR_ENABLED", False),
            ssr_host=config.get("INERTIA_SSR_HOST", "localhost"),
            ssr_port=config.get("INERTIA_SSR_PORT", 13714),
            ssr_timeout=config.get("INERTIA_SSR_TIMEOUT", 5.0),
            flash_key=config.get("INERTIA_FLASH_KEY", "inertia_flash"),
            version_key=config.get("INERTIA_VERSION_KEY", "inertia_version"),
        )


class InertiaPlugin(Plugin):
    """
    Inertia.js integration plugin for Flaxon.
    
    Usage:
    
        from flaxon import Flaxon
        from flaxon_inertia import InertiaPlugin, inertia
        
        app = Flaxon("my-app")
        
        # Basic usage
        app.plugins.load_plugin(InertiaPlugin(
            root_template="templates/app.html",
            asset_version="v1.0.0",
        ))
        
        # With SSR
        app.plugins.load_plugin(InertiaPlugin(
            root_template="templates/app.html",
            ssr_enabled=True,
            ssr_host="localhost",
            ssr_port=13714,
        ))
        
        # With shared data
        def get_user(request):
            return request.session.get("user")
        
        app.plugins.load_plugin(InertiaPlugin(
            root_template="templates/app.html",
            shared_data={
                "app_name": "My App",
                "user": get_user,
            }
        ))
    """
    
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
        """
        Initialize Inertia plugin.
        
        Args:
            root_template: Path to root HTML template
            asset_version: Version string for cache busting
            ssr_enabled: Enable server-side rendering
            ssr_host: SSR server host
            ssr_port: SSR server port
            ssr_timeout: SSR request timeout in seconds
            shared_data: Data shared across all pages
            flash_key: Session key for flash messages
            version_key: Session key for asset version
            config: InertiaConfig instance
        """
        # Load config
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
        
        # Initialize components
        self.asset_manager = AssetManager(self.config.asset_version)
        self.shared_data = SharedData(self.config.shared_data or {})
        self.renderer = InertiaRenderer(
            root_template=self.config.root_template,
            ssr_enabled=self.config.ssr_enabled,
            ssr_host=self.config.ssr_host,
            ssr_port=self.config.ssr_port,
            ssr_timeout=self.config.ssr_timeout,
        )
        
        # Store app reference
        self._app = None
    
    @classmethod
    def from_config(cls, config: Dict[str, Any]) -> "InertiaPlugin":
        """
        Create InertiaPlugin from Flaxon config.
        
        Args:
            config: Flaxon configuration dictionary
            
        Returns:
            InertiaPlugin instance
        """
        inertia_config = InertiaConfig.from_dict(config)
        return cls(config=inertia_config)
    
    async def on_startup(self, app: Flaxon) -> None:
        """
        Startup: store app reference and initialize components.
        
        Args:
            app: Flaxon application
        """
        self._app = app
        app.state.inertia = self
        
        # Initialize renderer
        await self.renderer.startup()
        
        # Register shared data from app config
        if hasattr(app, "config"):
            shared = app.config.get("INERTIA_SHARED_DATA", {})
            if shared:
                self.shared_data.register_many(shared)
    
    async def on_shutdown(self, app: Flaxon) -> None:
        """
        Shutdown: cleanup resources.
        
        Args:
            app: Flaxon application
        """
        await self.renderer.shutdown()
    
    def add_middleware(self, app) -> Callable:
        """
        Add Inertia middleware to the app.
        
        Args:
            app: ASGI application
            
        Returns:
            Wrapped application
        """
        return InertiaMiddleware(app, self)
    
    def render(
        self,
        component: Component,
        props: Optional[Props] = None,
        request: Optional[Request] = None,
    ) -> InertiaResponse:
        """
        Render an Inertia page.
        
        Args:
            component: Frontend component name
            props: Page properties
            request: Current request (for shared data)
            
        Returns:
            InertiaResponse instance
        """
        props = props or {}
        
        # Merge shared data
        if request:
            shared_props = self.shared_data.get_all(request)
            props = {**shared_props, **props}
        
        # Get asset version
        version = self.asset_manager.get_version()
        
        # Create response
        response = InertiaResponse(
            component=component,
            props=props,
            version=version,
            url=request.url.path if request else "/",
            shared_data=self.shared_data.get_all(request) if request else {},
        )
        
        return response
    
    def redirect(
        self,
        url: str,
        flash: Optional[Dict[str, Any]] = None,
        preserve_state: bool = False,
    ) -> InertiaRedirect:
        """
        Create an Inertia redirect response.
        
        Args:
            url: Redirect URL
            flash: Flash message to store
            preserve_state: Preserve state on redirect
            
        Returns:
            InertiaRedirect instance
        """
        return InertiaRedirect(
            url=url,
            flash=flash,
            preserve_state=preserve_state,
        )
    
    def share(self, key: str, value: Any) -> None:
        """
        Register shared data.
        
        Args:
            key: Data key
            value: Data value or callable
        """
        self.shared_data.register(key, value)
    
    def lazy(self, callback: Callable) -> Callable:
        """
        Create a lazy-loaded property.
        
        Args:
            callback: Function to call when data is needed
            
        Returns:
            Lazy property wrapper
        """
        from .types import LazyProp
        return LazyProp(callback)
    
    def get_flash(self, request: Request) -> Dict[str, Any]:
        """
        Get and clear flash messages from session.
        
        Args:
            request: Current request
            
        Returns:
            Flash messages dictionary
        """
        flash = request.session.pop(self.config.flash_key, {}) if hasattr(request, "session") else {}
        return flash
    
    def set_flash(self, request: Request, flash: Dict[str, Any]) -> None:
        """
        Set flash messages in session.
        
        Args:
            request: Current request
            flash: Flash messages dictionary
        """
        if hasattr(request, "session"):
            request.session[self.config.flash_key] = flash
    
    @property
    def is_inertia_request(self, request: Request) -> bool:
        """
        Check if request is an Inertia request.
        
        Args:
            request: Current request
            
        Returns:
            True if request has Inertia headers
        """
        return request.headers.get("x-inertia") is not None
    
    @property
    def is_inertia_partial(self, request: Request) -> bool:
        """
        Check if request is a partial reload.
        
        Args:
            request: Current request
            
        Returns:
            True if request has partial headers
        """
        return request.headers.get("x-inertia-partial-data") is not None
    
    @property
    def partial_component(self, request: Request) -> Optional[str]:
        """
        Get the partial component name.
        
        Args:
            request: Current request
            
        Returns:
            Component name or None
        """
        return request.headers.get("x-inertia-partial-component")
    
    @property
    def partial_data(self, request: Request) -> list:
        """
        Get the partial data keys.
        
        Args:
            request: Current request
            
        Returns:
            List of data keys
        """
        header = request.headers.get("x-inertia-partial-data")
        if header:
            return header.split(",")
        return []
    
    @property
    def is_inertia_version_mismatch(self, request: Request) -> bool:
        """
        Check if asset version mismatches.
        
        Args:
            request: Current request
            
        Returns:
            True if version mismatch
        """
        current_version = self.asset_manager.get_version()
        request_version = request.headers.get("x-inertia-version")
        return request_version is not None and current_version != request_version