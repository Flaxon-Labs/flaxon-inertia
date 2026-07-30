"""Integration tests for Inertia plugin with Flaxon app."""

import pytest
import json
from unittest.mock import Mock, AsyncMock, patch
from urllib.parse import parse_qs, urlparse

from flaxon import Flaxon
from flaxon.http import Request
from flaxon.testing import TestClient

from flaxon_inertia import InertiaPlugin, inertia, share
from flaxon_inertia.response import InertiaResponse, InertiaRedirect
from flaxon_inertia.shared import LazyProp


class TestInertiaIntegration:
    """Integration tests for Inertia plugin."""

    def setup_method(self):
        """Setup test app."""
        self.app = Flaxon("test-app")
        self.plugin = InertiaPlugin(
            root_template="templates/app.html",
            asset_version="v1.0.0",
            shared_data={
                "app_name": "Test App",
                "user": lambda request: {"id": 1, "name": "Test User"},
            },
        )
        self.app.plugins.load_plugin(self.plugin)
        self.client = TestClient(self.app)

    def test_inertia_response_full(self):
        """Test full Inertia response."""

        @self.app.get("/")
        async def home(request):
            return inertia.render("Home", {"title": "Welcome"})

        response = self.client.get("/")

        assert response.status_code == 200
        assert response.headers.get("X-Inertia") == "true"
        assert response.headers.get("X-Inertia-Version") == "v1.0.0"

        data = response.json()
        assert data["component"] == "Home"
        assert data["props"]["title"] == "Welcome"
        assert data["props"]["app_name"] == "Test App"
        assert data["version"] == "v1.0.0"
        assert data["url"] == "/"

    def test_inertia_response_with_shared_data(self):
        """Test Inertia response with shared data."""

        @self.app.get("/dashboard")
        async def dashboard(request):
            return inertia.render("Dashboard", {"stats": {"visitors": 100}})

        response = self.client.get("/dashboard")

        data = response.json()
        assert data["component"] == "Dashboard"
        assert data["props"]["app_name"] == "Test App"
        assert data["props"]["user"]["name"] == "Test User"
        assert data["props"]["stats"]["visitors"] == 100

    def test_inertia_redirect(self):
        """Test Inertia redirect."""

        @self.app.post("/login")
        async def login(request):
            return inertia.redirect(
                "/dashboard",
                flash={"success": "Welcome!"},
            )

        response = self.client.post("/login")

        assert response.status_code == 302
        assert response.headers.get("Location") == "/dashboard"

    def test_inertia_redirect_with_preserve_state(self):
        """Test Inertia redirect with state preservation."""

        @self.app.post("/submit")
        async def submit(request):
            return inertia.redirect(
                "/success",
                preserve_state=True,
            )

        response = self.client.post("/submit")

        assert response.status_code == 302
        assert response.headers.get("X-Inertia-Preserve-State") == "true"

    def test_inertia_back_redirect(self):
        """Test Inertia back redirect."""

        @self.app.post("/back")
        async def back(request):
            return inertia.back("/")

        response = self.client.post("/back")

        assert response.status_code == 302
        assert response.headers.get("Location") == "/"

    def test_inertia_with_lazy_props(self):
        """Test Inertia with lazy props."""

        @self.app.get("/lazy")
        async def lazy_route(request):
            def get_stats():
                return {"visitors": 100}

            return inertia.render(
                "Lazy",
                {
                    "title": "Lazy Page",
                    "stats": LazyProp(get_stats),
                }
            )

        response = self.client.get("/lazy")

        data = response.json()
        assert data["component"] == "Lazy"
        assert data["props"]["title"] == "Lazy Page"
        # Lazy prop should be included (resolved)
        assert "stats" in data["props"]

    def test_inertia_with_shared_decorator(self):
        """Test Inertia with @share decorator."""

        @share("custom_data")
        def get_custom_data(request):
            return {"key": "value"}

        # Register the decorated function
        self.plugin.shared_data.register("custom_data", get_custom_data)

        @self.app.get("/share")
        async def share_route(request):
            return inertia.render("Share", {"title": "Share Test"})

        response = self.client.get("/share")

        data = response.json()
        assert data["props"]["custom_data"]["key"] == "value"

    @patch("flaxon_inertia.renderer.InertiaRenderer._render_ssr")
    def test_inertia_ssr_enabled(self, mock_render_ssr):
        """Test Inertia with SSR enabled."""
        mock_render_ssr.return_value = {
            "head": "<title>SSR Test</title>",
            "body": "<div>SSR Content</div>",
        }

        app = Flaxon("test-app")
        plugin = InertiaPlugin(
            root_template="templates/app.html",
            ssr_enabled=True,
            asset_version="v1.0.0",
        )
        app.plugins.load_plugin(plugin)
        client = TestClient(app)

        @app.get("/ssr")
        async def ssr_route(request):
            return inertia.render("SSRPage", {"title": "SSR Test"})

        response = client.get("/ssr")

        assert response.status_code == 200
        # Should still return Inertia response (SSR is server-side only)
        assert response.headers.get("X-Inertia") == "true"

    def test_inertia_version_mismatch(self):
        """Test Inertia version mismatch handling."""

        @self.app.get("/version")
        async def version_route(request):
            return inertia.render("Version", {"title": "Version Test"})

        # Request with different version
        response = self.client.get(
            "/version",
            headers={"X-Inertia-Version": "v2.0.0", "X-Inertia": "true"},
        )

        # Should return 409 Conflict (force reload)
        assert response.status_code == 409
        data = response.json()
        assert data["component"] == "Error"
        assert "Asset version mismatch" in data["props"]["message"]

    def test_inertia_partial_reload(self):
        """Test Inertia partial reload."""

        @self.app.get("/partial")
        async def partial_route(request):
            return inertia.render(
                "Partial",
                {
                    "user": {"id": 1, "name": "Test"},
                    "stats": {"visitors": 100},
                    "notifications": ["msg1", "msg2"],
                }
            )

        # Request with partial headers
        response = self.client.get(
            "/partial",
            headers={
                "X-Inertia": "true",
                "X-Inertia-Partial-Data": "user,stats",
                "X-Inertia-Partial-Component": "Partial",
            },
        )

        data = response.json()
        # Should only include requested props
        assert "user" in data["props"]
        assert "stats" in data["props"]
        # Should not include notifications
        assert "notifications" not in data["props"]

    def test_inertia_error_handling(self):
        """Test Inertia error handling."""

        @self.app.get("/error")
        async def error_route(request):
            raise ValueError("Something went wrong")

        # Regular request
        response = self.client.get("/error")
        # Should return 500 with Inertia error page
        assert response.status_code == 500

    def test_inertia_error_with_inertia_header(self):
        """Test Inertia error handling with Inertia header."""

        @self.app.get("/error-inertia")
        async def error_route(request):
            raise ValueError("Something went wrong")

        # Inertia request
        response = self.client.get(
            "/error-inertia",
            headers={"X-Inertia": "true"},
        )

        assert response.status_code == 500
        data = response.json()
        assert data["component"] == "Error"
        assert "Something went wrong" in data["props"]["message"]

    def test_inertia_404_handling(self):
        """Test 404 handling with Inertia."""
        # Request non-existent route
        response = self.client.get("/non-existent")

        assert response.status_code == 404

    def test_inertia_custom_shared_data(self):
        """Test custom shared data in plugin configuration."""

        def get_notifications(request):
            return ["notification1", "notification2"]

        app = Flaxon("test-app")
        plugin = InertiaPlugin(
            root_template="templates/app.html",
            shared_data={
                "app_name": "Custom App",
                "notifications": get_notifications,
            },
        )
        app.plugins.load_plugin(plugin)
        client = TestClient(app)

        @app.get("/custom")
        async def custom_route(request):
            return inertia.render("Custom", {"title": "Custom"})

        response = client.get("/custom")

        data = response.json()
        assert data["props"]["app_name"] == "Custom App"
        assert data["props"]["notifications"] == ["notification1", "notification2"]

    def test_inertia_flash_messages(self):
        """Test flash messages in Inertia."""

        @self.app.get("/flash")
        async def flash_route(request):
            # Set flash in session
            self.plugin.set_flash(request, {"success": "Done!"})
            return inertia.render("Flash", {"title": "Flash Test"})

        response = self.client.get("/flash")

        data = response.json()
        # Flash messages should be in props
        assert "flash" in data["props"]

    def test_inertia_redirect_with_flash(self):
        """Test redirect with flash messages."""

        @self.app.post("/submit")
        async def submit(request):
            return inertia.redirect(
                "/success",
                flash={"success": "Form submitted!"},
            )

        response = self.client.post("/submit")

        assert response.status_code == 302
        assert response.headers.get("Location") == "/success"

    def test_inertia_multiple_routes(self):
        """Test multiple Inertia routes."""

        @self.app.get("/page1")
        async def page1(request):
            return inertia.render("Page1", {"title": "Page 1"})

        @self.app.get("/page2")
        async def page2(request):
            return inertia.render("Page2", {"title": "Page 2"})

        @self.app.get("/page3")
        async def page3(request):
            return inertia.render("Page3", {"title": "Page 3"})

        for path in ["/page1", "/page2", "/page3"]:
            response = self.client.get(path)
            assert response.status_code == 200
            data = response.json()
            assert data["component"] in ["Page1", "Page2", "Page3"]

    def test_inertia_plugin_loads_correctly(self):
        """Test plugin loads correctly with app."""
        app = Flaxon("test-app")
        plugin = InertiaPlugin()

        assert plugin._app is None

        # Load plugin
        app.plugins.load_plugin(plugin)
        assert plugin._app is app

    def test_inertia_asset_version_from_config(self):
        """Test asset version from configuration."""
        app = Flaxon("test-app", config={
            "INERTIA_ASSET_VERSION": "config-v1",
        })

        plugin = InertiaPlugin.from_config(app.config)
        assert plugin.config.asset_version == "config-v1"
        assert plugin.asset_manager.get_version() == "config-v1"

    def test_inertia_asset_version_from_environment(self, monkeypatch):
        """Test asset version from environment."""
        monkeypatch.setenv("INERTIA_ASSET_VERSION", "env-v1")

        plugin = InertiaPlugin()
        assert plugin.config.asset_version == "env-v1"
        assert plugin.asset_manager.get_version() == "env-v1"

    def test_inertia_shared_data_with_async(self):
        """Test shared data with async functions."""

        async def get_async_data(request):
            return {"async": "data"}

        app = Flaxon("test-app")
        plugin = InertiaPlugin(
            root_template="templates/app.html",
            shared_data={
                "async_data": get_async_data,
            },
        )
        app.plugins.load_plugin(plugin)
        client = TestClient(app)

        @app.get("/async-share")
        async def async_share(request):
            return inertia.render("Async", {"title": "Async Test"})

        response = client.get("/async-share")

        data = response.json()
        assert data["props"]["async_data"]["async"] == "data"

    def test_inertia_route_name_generation(self):
        """Test Inertia route name generation."""

        @self.app.get("/named", name="named_route")
        async def named_route(request):
            return inertia.render("Named", {"title": "Named"})

        # Test that route is registered with name
        assert "named_route" in self.app.router._routes_by_name
        route = self.app.router._routes_by_name["named_route"]
        assert route.path == "/named"

    def test_inertia_json_response(self):
        """Test Inertia returns proper JSON response."""
        @self.app.get("/json")
        async def json_route(request):
            return inertia.render("Json", {"data": {"key": "value"}})

        response = self.client.get("/json")

        assert response.headers.get("Content-Type") == "application/json"
        data = response.json()
        assert data["props"]["data"]["key"] == "value"

    def test_inertia_response_status_preserved(self):
        """Test Inertia preserves status codes."""

        @self.app.get("/created", status=201)
        async def created_route(request):
            return inertia.render("Created", {"title": "Created"})

        response = self.client.get("/created")
        assert response.status_code == 201