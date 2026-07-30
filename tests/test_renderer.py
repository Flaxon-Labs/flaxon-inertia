"""Tests for InertiaRenderer."""

import pytest
import json
from unittest.mock import Mock, AsyncMock, patch
from pathlib import Path

from flaxon_inertia.renderer import InertiaRenderer


class TestInertiaRenderer:
    """Test InertiaRenderer class."""

    def test_renderer_initialization(self):
        """Test basic renderer initialization."""
        renderer = InertiaRenderer(
            root_template="templates/app.html",
            ssr_enabled=True,
            ssr_host="test-host",
            ssr_port=13714,
            ssr_timeout=10.0,
        )

        assert renderer.root_template == "templates/app.html"
        assert renderer.ssr_enabled is True
        assert renderer.ssr_host == "test-host"
        assert renderer.ssr_port == 13714
        assert renderer.ssr_timeout == 10.0
        assert renderer._ssr_url == "http://test-host:13714/render"

    def test_renderer_defaults(self):
        """Test renderer default values."""
        renderer = InertiaRenderer()

        assert renderer.root_template == "templates/app.html"
        assert renderer.ssr_enabled is False
        assert renderer.ssr_host == "localhost"
        assert renderer.ssr_port == 13714
        assert renderer.ssr_timeout == 5.0

    @pytest.mark.asyncio
    async def test_renderer_startup(self):
        """Test renderer startup."""
        renderer = InertiaRenderer(ssr_enabled=True)
        await renderer.startup()

        assert renderer._client is not None
        assert renderer._jinja_env is not None

    @pytest.mark.asyncio
    async def test_renderer_shutdown(self):
        """Test renderer shutdown."""
        renderer = InertiaRenderer(ssr_enabled=True)
        await renderer.startup()
        await renderer.shutdown()

        assert renderer._client is None

    @pytest.mark.asyncio
    async def test_render_client_side(self):
        """Test client-side rendering."""
        renderer = InertiaRenderer(ssr_enabled=False)
        await renderer.startup()

        page = {
            "component": "Home",
            "props": {"title": "Welcome"},
            "url": "/",
            "version": "v1.0.0",
        }

        result = await renderer.render(page)

        assert "html" in result
        assert "head" in result
        assert "body" in result

    @pytest.mark.asyncio
    @patch("httpx.AsyncClient.post")
    async def test_render_ssr_success(self, mock_post):
        """Test successful SSR rendering."""
        # Mock SSR response
        mock_response = AsyncMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "head": "<title>Test</title>",
            "body": "<div id='app'>Test</div>",
        }
        mock_post.return_value = mock_response

        renderer = InertiaRenderer(ssr_enabled=True)
        await renderer.startup()

        page = {
            "component": "Home",
            "props": {"title": "Welcome"},
            "url": "/",
            "version": "v1.0.0",
        }

        result = await renderer.render(page)

        assert "html" in result
        assert "head" in result
        assert "body" in result

        # Verify SSR request
        mock_post.assert_called_once()
        args, kwargs = mock_post.call_args
        assert args[0] == "http://localhost:13714/render"
        assert kwargs["json"]["component"] == "Home"
        assert kwargs["json"]["props"]["title"] == "Welcome"

    @pytest.mark.asyncio
    @patch("httpx.AsyncClient.post")
    async def test_render_ssr_failure(self, mock_post):
        """Test SSR failure falls back to client rendering."""
        # Mock SSR failure
        mock_post.side_effect = Exception("SSR server unavailable")

        renderer = InertiaRenderer(ssr_enabled=True)
        await renderer.startup()

        page = {
            "component": "Home",
            "props": {"title": "Welcome"},
            "url": "/",
            "version": "v1.0.0",
        }

        # Should fall back to client rendering
        result = await renderer.render(page)

        assert "html" in result
        assert "head" in result
        assert "body" in result

    @pytest.mark.asyncio
    async def test_health_check(self):
        """Test health_check method."""
        renderer = InertiaRenderer(ssr_enabled=False)
        health = await renderer.health_check()
        assert health is False

    @pytest.mark.asyncio
    @patch("httpx.AsyncClient.get")
    async def test_health_check_ssr_success(self, mock_get):
        """Test health check with SSR enabled and healthy."""
        mock_response = AsyncMock()
        mock_response.status_code = 200
        mock_get.return_value = mock_response

        renderer = InertiaRenderer(ssr_enabled=True)
        await renderer.startup()

        health = await renderer.health_check()
        assert health is True

    @pytest.mark.asyncio
    @patch("httpx.AsyncClient.get")
    async def test_health_check_ssr_failure(self, mock_get):
        """Test health check with SSR enabled but unhealthy."""
        mock_get.side_effect = Exception("Connection refused")

        renderer = InertiaRenderer(ssr_enabled=True)
        await renderer.startup()

        health = await renderer.health_check()
        assert health is False

    def test_is_ssr_enabled(self):
        """Test is_ssr_enabled method."""
        renderer = InertiaRenderer(ssr_enabled=True)
        assert renderer.is_ssr_enabled() is True

        renderer = InertiaRenderer(ssr_enabled=False)
        assert renderer.is_ssr_enabled() is False

    @pytest.mark.asyncio
    async def test_render_root_template(self):
        """Test root template rendering."""
        renderer = InertiaRenderer()
        await renderer.startup()

        ssr_result = {
            "head": "<title>Test</title>",
            "body": "<div>Content</div>",
        }
        page = {
            "component": "Home",
            "props": {"title": "Welcome"},
            "url": "/",
            "version": "v1.0.0",
        }

        result = renderer._render_root_template(ssr_result, page)

        assert "html" in result
        assert "head" in result
        assert "body" in result
        assert "<title>Test</title>" in result["html"] or "Test" in result["html"]