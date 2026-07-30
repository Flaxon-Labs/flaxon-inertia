"""Inertia middleware for Flaxon."""

from typing import Callable, Optional, Dict, Any
import json

from flaxon.http import Request, Response
from flaxon.exceptions import HTTPException

from .response import InertiaResponse, InertiaRedirect


class InertiaMiddleware:
    """
    ASGI middleware for Inertia request handling.
    
    Features:
        - Detects Inertia requests via headers
        - Handles partial reloads
        - Validates asset versions
        - Extracts flash messages
        - Handles Inertia redirects
    """
    
    def __init__(self, app: Callable, plugin_instance):
        """
        Initialize Inertia middleware.
        
        Args:
            app: ASGI application
            plugin_instance: InertiaPlugin instance
        """
        self.app = app
        self.plugin = plugin_instance
        self.config = plugin_instance.config
    
    async def __call__(self, scope, receive, send):
        """ASGI callable with Inertia handling."""
        
        # Only handle HTTP requests
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return
        
        # Create request object
        request = Request(scope, receive, self.plugin._app)
        
        # Check if it's an Inertia request
        is_inertia = self.plugin.is_inertia_request(request)
        
        # Check for version mismatch
        if is_inertia and self.plugin.is_inertia_version_mismatch(request):
            # Forced reload
            response = self._handle_version_mismatch(request)
            await response(scope, receive, send)
            return
        
        # Process request
        try:
            await self.app(scope, receive, send)
        except InertiaRedirect as e:
            # Handle Inertia redirect
            response = self._handle_redirect(e, request)
            await response(scope, receive, send)
        except Exception as e:
            # Handle exceptions
            if is_inertia:
                response = self._handle_inertia_error(e, request)
                await response(scope, receive, send)
            else:
                raise
    
    def _handle_version_mismatch(self, request: Request) -> Response:
        """
        Handle asset version mismatch.
        
        Args:
            request: Current request
            
        Returns:
            Force reload response
        """
        # Return response that forces a full page reload
        return Response(
            content=json.dumps({
                "component": "Error",
                "props": {
                    "message": "Asset version mismatch, reloading...",
                },
                "url": request.url.path,
                "version": self.plugin.asset_manager.get_version(),
            }),
            status_code=409,  # Conflict
            headers={
                "X-Inertia": "true",
                "Content-Type": "application/json",
                "X-Inertia-Version": self.plugin.asset_manager.get_version(),
            },
            media_type="application/json",
        )
    
    def _handle_redirect(self, redirect: InertiaRedirect, request: Request) -> Response:
        """
        Handle Inertia redirect.
        
        Args:
            redirect: Redirect response
            request: Current request
            
        Returns:
            Redirect response with flash handling
        """
        # Store flash messages if present
        if redirect.flash:
            self.plugin.set_flash(request, redirect.flash)
        
        return Response(
            status_code=redirect.status_code,
            headers=redirect.headers,
            content="",
        )
    
    def _handle_inertia_error(self, error: Exception, request: Request) -> Response:
        """
        Handle errors in Inertia requests.
        
        Args:
            error: Exception
            request: Current request
            
        Returns:
            Error response
        """
        # Log error
        if hasattr(self.plugin._app, "logger"):
            self.plugin._app.logger.error(f"Inertia error: {error}")
        
        # Return error page
        return Response(
            content=json.dumps({
                "component": "Error",
                "props": {
                    "message": str(error),
                },
                "url": request.url.path,
                "version": self.plugin.asset_manager.get_version(),
            }),
            status_code=500,
            headers={
                "X-Inertia": "true",
                "Content-Type": "application/json",
            },
            media_type="application/json",
        )