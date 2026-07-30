"""Server-side rendering support for Inertia."""

import json
from typing import Optional, Dict, Any
from pathlib import Path

import httpx
from jinja2 import Environment, FileSystemLoader, select_autoescape


class InertiaRenderer:
    """
    Handles server-side rendering (SSR) for Inertia.
    
    Communicates with Node.js SSR server to render pages on the server.
    Falls back to client-side rendering if SSR is unavailable.
    """
    
    def __init__(
        self,
        root_template: str = "templates/app.html",
        ssr_enabled: bool = False,
        ssr_host: str = "localhost",
        ssr_port: int = 13714,
        ssr_timeout: float = 5.0,
    ):
        """
        Initialize Inertia renderer.
        
        Args:
            root_template: Path to root HTML template
            ssr_enabled: Enable server-side rendering
            ssr_host: SSR server host
            ssr_port: SSR server port
            ssr_timeout: SSR request timeout in seconds
        """
        self.root_template = root_template
        self.ssr_enabled = ssr_enabled
        self.ssr_host = ssr_host
        self.ssr_port = ssr_port
        self.ssr_timeout = ssr_timeout
        
        self._client = None
        self._jinja_env = None
        
        # Build SSR URL
        self._ssr_url = f"http://{ssr_host}:{ssr_port}/render"
    
    async def startup(self) -> None:
        """Initialize renderer resources."""
        # Initialize HTTP client for SSR
        if self.ssr_enabled:
            self._client = httpx.AsyncClient(
                timeout=self.ssr_timeout,
                headers={"Content-Type": "application/json"},
            )
        
        # Initialize Jinja2 for root template
        template_dir = Path(self.root_template).parent
        template_file = Path(self.root_template).name
        
        self._jinja_env = Environment(
            loader=FileSystemLoader(str(template_dir) if template_dir else "."),
            autoescape=select_autoescape(["html", "xml"]),
            auto_reload=False,
        )
    
    async def shutdown(self) -> None:
        """Cleanup renderer resources."""
        if self._client:
            await self._client.aclose()
            self._client = None
    
    async def render(self, page: Dict[str, Any]) -> Dict[str, Any]:
        """
        Render a page using SSR.
        
        Args:
            page: Page data (component, props, url, version)
            
        Returns:
            Rendered HTML with head and body
        """
        if not self.ssr_enabled:
            return self._render_client(page)
        
        try:
            return await self._render_ssr(page)
        except Exception:
            # Fallback to client-side rendering
            return self._render_client(page)
    
    async def _render_ssr(self, page: Dict[str, Any]) -> Dict[str, Any]:
        """
        Render page using SSR server.
        
        Args:
            page: Page data
            
        Returns:
            Rendered HTML
            
        Raises:
            Exception: If SSR request fails
        """
        if not self._client:
            raise RuntimeError("SSR client not initialized")
        
        # Prepare request
        data = {
            "component": page["component"],
            "props": page.get("props", {}),
            "url": page.get("url", "/"),
            "version": page.get("version"),
        }
        
        # Send request to SSR server
        response = await self._client.post(
            self._ssr_url,
            json=data,
        )
        
        if response.status_code != 200:
            raise Exception(f"SSR server returned {response.status_code}")
        
        result = response.json()
        
        # Render root template with SSR result
        return self._render_root_template(result, page)
    
    def _render_client(self, page: Dict[str, Any]) -> Dict[str, Any]:
        """
        Render page for client-side rendering.
        
        Args:
            page: Page data
            
        Returns:
            Rendered HTML with page data in data attribute
        """
        # Render root template with page data
        return self._render_root_template(
            {"body": "", "head": ""},
            page,
        )
    
    def _render_root_template(
        self,
        ssr_result: Dict[str, str],
        page: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Render the root HTML template.
        
        Args:
            ssr_result: SSR result with head and body
            page: Page data
            
        Returns:
            Rendered HTML
        """
        if not self._jinja_env:
            raise RuntimeError("Jinja environment not initialized")
        
        # Merge page data
        context = {
            "page": page,
            "head": ssr_result.get("head", ""),
            "body": ssr_result.get("body", ""),
            "ssr": bool(ssr_result.get("body")),
        }
        
        # Render template
        template = self._jinja_env.get_template(self.root_template)
        html = template.render(**context)
        
        return {
            "html": html,
            "head": ssr_result.get("head", ""),
            "body": ssr_result.get("body", ""),
        }
    
    async def health_check(self) -> bool:
        """
        Check if SSR server is healthy.
        
        Returns:
            True if SSR server is responding
        """
        if not self.ssr_enabled:
            return False
        
        try:
            response = await self._client.get(
                f"http://{self.ssr_host}:{self.ssr_port}/health"
            )
            return response.status_code == 200
        except Exception:
            return False
    
    def is_ssr_enabled(self) -> bool:
        """Check if SSR is enabled."""
        return self.ssr_enabled