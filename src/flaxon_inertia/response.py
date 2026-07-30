"""Inertia response classes."""

import json
from typing import Dict, Any, Optional, Union
from dataclasses import dataclass, field

from flaxon.http import Response


class InertiaResponse(Response):
    """
    Inertia page response.
    
    Renders an Inertia page with the specified component and props.
    Sets appropriate Inertia headers for client-side routing.
    """
    
    def __init__(
        self,
        component: str,
        props: Optional[Dict[str, Any]] = None,
        version: Optional[str] = None,
        url: Optional[str] = None,
        shared_data: Optional[Dict[str, Any]] = None,
        status: int = 200,
        headers: Optional[Dict[str, str]] = None,
    ):
        """
        Initialize Inertia response.
        
        Args:
            component: Frontend component name
            props: Page properties
            version: Asset version for cache busting
            url: Current URL
            shared_data: Data shared across pages
            status: HTTP status code
            headers: Additional headers
        """
        self.component = component
        self.props = props or {}
        self.version = version
        self.url = url or "/"
        self.shared_data = shared_data or {}
        
        # Merge shared data into props
        merged_props = {**self.shared_data, **self.props}
        
        # Build page data
        page_data = {
            "component": component,
            "props": merged_props,
            "url": self.url,
            "version": version,
        }
        
        # Set Inertia headers
        inertia_headers = {
            "X-Inertia": "true",
            "Content-Type": "application/json",
        }
        
        if version:
            inertia_headers["X-Inertia-Version"] = version
        
        # Merge with custom headers
        final_headers = {**inertia_headers, **(headers or {})}
        
        # Create JSON response
        super().__init__(
            content=json.dumps(page_data),
            status_code=status,
            headers=final_headers,
            media_type="application/json",
        )
    
    def is_partial(self) -> bool:
        """Check if response is for a partial reload."""
        return "x-inertia-partial-data" in self.headers
    
    def get_partial_props(self, requested_keys: list) -> Dict[str, Any]:
        """
        Get only the requested props for partial reload.
        
        Args:
            requested_keys: Keys to include
            
        Returns:
            Filtered props
        """
        return {k: v for k, v in self.props.items() if k in requested_keys}


class InertiaRedirect(Response):
    """
    Inertia-aware redirect response.
    
    Handles redirects with optional flash messages and state preservation.
    """
    
    def __init__(
        self,
        url: str,
        flash: Optional[Dict[str, Any]] = None,
        preserve_state: bool = False,
        status: int = 302,
    ):
        """
        Initialize Inertia redirect.
        
        Args:
            url: Redirect URL
            flash: Flash messages to store
            preserve_state: Preserve state on redirect
            status: HTTP status code (302, 303, etc.)
        """
        self.url = url
        self.flash = flash or {}
        self.preserve_state = preserve_state
        
        # Build headers
        headers = {"Location": url}
        
        if preserve_state:
            headers["X-Inertia-Preserve-State"] = "true"
        
        # Create redirect response
        super().__init__(
            status_code=status,
            headers=headers,
            content="",
        )
    
    def with_flash(self, flash: Dict[str, Any]) -> "InertiaRedirect":
        """
        Add flash messages to redirect.
        
        Args:
            flash: Flash messages
            
        Returns:
            Self for chaining
        """
        self.flash = flash
        return self
    
    def preserving_state(self, preserve: bool = True) -> "InertiaRedirect":
        """
        Set state preservation.
        
        Args:
            preserve: Whether to preserve state
            
        Returns:
            Self for chaining
        """
        self.preserve_state = preserve
        if preserve:
            self.headers["X-Inertia-Preserve-State"] = "true"
        else:
            self.headers.pop("X-Inertia-Preserve-State", None)
        return self


# Helper functions for easy import
class inertia:
    """
    Helper class for Inertia responses.
    
    Provides static methods for rendering and redirecting.
    """
    
    @staticmethod
    def render(
        component: str,
        props: Optional[Dict[str, Any]] = None,
        **kwargs,
    ) -> InertiaResponse:
        """
        Render an Inertia page.
        
        Args:
            component: Frontend component name
            props: Page properties
            **kwargs: Additional response options
            
        Returns:
            InertiaResponse instance
        """
        return InertiaResponse(component, props, **kwargs)
    
    @staticmethod
    def redirect(
        url: str,
        flash: Optional[Dict[str, Any]] = None,
        preserve_state: bool = False,
        status: int = 302,
    ) -> InertiaRedirect:
        """
        Create an Inertia redirect.
        
        Args:
            url: Redirect URL
            flash: Flash messages
            preserve_state: Preserve state
            status: HTTP status code
            
        Returns:
            InertiaRedirect instance
        """
        return InertiaRedirect(url, flash, preserve_state, status)
    
    @staticmethod
    def back(
        fallback: str = "/",
        flash: Optional[Dict[str, Any]] = None,
        preserve_state: bool = False,
    ) -> InertiaRedirect:
        """
        Redirect back to previous page.
        
        Args:
            fallback: Fallback URL if no referrer
            flash: Flash messages
            preserve_state: Preserve state
            
        Returns:
            InertiaRedirect instance
        """
        # This will be resolved in middleware with actual request
        return InertiaRedirect(fallback, flash, preserve_state)