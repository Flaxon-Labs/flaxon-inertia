"""Tests for InertiaPlugin."""

import pytest
import os
from unittest.mock import Mock, AsyncMock, patch

from flaxon import Flaxon
from flaxon_inertia import InertiaPlugin, inertia
from flaxon_inertia.plugin import InertiaConfig


class TestInertiaPlugin:
    """Test InertiaPlugin class."""

    def test_plugin_initialization(self):
        """Test basic plugin initialization."""
        plugin = InertiaPlugin(
            root_template="templates/app.html",
            asset_version="v1.0.0",
        )

        assert plugin.config.root_template == "templates/app.html"
        assert plugin.config.asset_version == "v1.0.0"
        assert plugin.config.ssr_enabled is False
        assert plugin.config.ssr_host == "localhost"
        assert plugin.config.ssr_port == 13714
        assert plugin.name == "inertia"
        assert plugin.version == "0.1.0"

    def test_plugin_from_env(self, monkeypatch):
        """Test plugin loads from environment variables."""
        monkeypatch.setenv("INERTIA_ROOT_TEMPLATE", "env/template.html")
        monkeypatch.setenv("INERTIA_ASSET_VERSION", "v2.0.0")
        monkeypatch.setenv("INERTIA_SSR_ENABLED", "true")
        monkeypatch.setenv("INERTIA_SSR_HOST", "192.168.1.100")
        monkeypatch.setenv("INERTIA_SSR_PORT", "13715")

        plugin = InertiaPlugin()

        assert plugin.config.root_template == "env/template.html"
        assert plugin.config.asset_version == "v2.0.0"
        assert plugin.config.ssr_enabled is True
        assert plugin.config.ssr_host == "192.168.1.100"
        assert plugin.config.ssr_port == 13715

    def test_plugin_from_config(self):
        """Test plugin from Flaxon config."""
        config = {
            "INERTIA_ROOT_TEMPLATE": "config/template.html",
            "INERTIA_ASSET_VERSION": "v3.0.0",
            "INERTIA_SSR_ENABLED": True,
            "INERTIA_SSR_HOST": "config-host",
            "INERTIA_SSR_PORT": 13716,
            "INERTIA_SSR_TIMEOUT": 10.0,
            "INERTIA_FLASH_KEY": "custom_flash",
            "INERTIA_VERSION_KEY": "custom_version",
        }

        plugin = InertiaPlugin.from_config(config)

        assert plugin.config.root_template == "config/template.html"
        assert plugin.config.asset_version == "v3.0.0"
        assert plugin.config.ssr_enabled is True
        assert plugin.config.ssr_host == "config-host"
        assert plugin.config.ssr_port == 13716
        assert plugin.config.ssr_timeout == 10.0
        assert plugin.config.flash_key == "custom_flash"
        assert plugin.config.version_key == "custom_version"

    def test_plugin_defaults(self):
        """Test plugin default values."""
        plugin = InertiaPlugin()

        assert plugin.config.root_template == "templates/app.html"
        assert plugin.config.asset_version is None
        assert plugin.config.ssr_enabled is False
        assert plugin.config.ssr_host == "localhost"
        assert plugin.config.ssr_port == 13714
        assert plugin.config.ssr_timeout == 5.0
        assert plugin.config.flash_key == "inertia_flash"
        assert plugin.config.version_key == "inertia_version"

    def test_plugin_has_name_and_version(self):
        """Test plugin has name and version attributes."""
        plugin = InertiaPlugin()

        assert plugin.name == "inertia"
        assert plugin.version == "0.1.0"

    @pytest.mark.asyncio
    async def test_plugin_on_startup(self):
        """Test plugin startup hooks."""
        app = Flaxon("test-app")
        plugin = InertiaPlugin()

        await plugin.on_startup(app)

        assert hasattr(app.state, "inertia")
        assert app.state.inertia is plugin
        assert plugin._app is app

    @pytest.mark.asyncio
    async def test_plugin_on_shutdown(self):
        """Test plugin shutdown hooks."""
        app = Flaxon("test-app")
        plugin = InertiaPlugin()

        # Should not raise
        await plugin.on_shutdown(app)

    def test_plugin_add_middleware(self):
        """Test plugin adds middleware."""
        app = Flaxon("test-app")
        plugin = InertiaPlugin()

        middleware = plugin.add_middleware(app)
        assert middleware is not None
        assert hasattr(middleware, "__call__")

    def test_plugin_render(self):
        """Test render method."""
        plugin = InertiaPlugin(asset_version="v1.0.0")
        response = plugin.render("Home", {"title": "Welcome"})

        assert response.component == "Home"
        assert response.props["title"] == "Welcome"
        assert response.version == "v1.0.0"
        assert response.status_code == 200

    def test_plugin_render_with_shared_data(self, monkeypatch):
        """Test render with shared data."""
        plugin = InertiaPlugin(
            asset_version="v1.0.0",
            shared_data={"app_name": "My App"},
        )

        response = plugin.render("Home", {"title": "Welcome"})

        assert response.component == "Home"
        assert response.props["app_name"] == "My App"
        assert response.props["title"] == "Welcome"

    def test_plugin_redirect(self):
        """Test redirect method."""
        plugin = InertiaPlugin()
        redirect = plugin.redirect("/dashboard", flash={"success": "Welcome!"})

        assert redirect.url == "/dashboard"
        assert redirect.flash == {"success": "Welcome!"}
        assert redirect.preserve_state is False
        assert redirect.status_code == 302

    def test_plugin_redirect_with_preserve_state(self):
        """Test redirect with state preservation."""
        plugin = InertiaPlugin()
        redirect = plugin.redirect("/dashboard", preserve_state=True)

        assert redirect.preserve_state is True
        assert "X-Inertia-Preserve-State" in redirect.headers

    def test_plugin_share(self):
        """Test share method."""
        plugin = InertiaPlugin()

        def get_user(request):
            return {"id": 1, "name": "Test"}

        plugin.share("user", get_user)

        assert "user" in plugin.shared_data._callables
        assert plugin.shared_data._callables["user"] is get_user

    def test_plugin_lazy(self):
        """Test lazy method."""
        plugin = InertiaPlugin()

        def get_stats():
            return {"visitors": 100}

        lazy_prop = plugin.lazy(get_stats)

        assert hasattr(lazy_prop, "callback")
        assert lazy_prop.callback is get_stats

    def test_plugin_get_flash(self):
        """Test get_flash method."""
        plugin = InertiaPlugin()

        # Mock request with session
        request = Mock()
        request.session = {"inertia_flash": {"success": "Done!"}}

        flash = plugin.get_flash(request)

        assert flash == {"success": "Done!"}
        # Should clear flash
        assert "inertia_flash" not in request.session

    def test_plugin_get_flash_empty(self):
        """Test get_flash with no flash."""
        plugin = InertiaPlugin()

        request = Mock()
        request.session = {}

        flash = plugin.get_flash(request)

        assert flash == {}

    def test_plugin_set_flash(self):
        """Test set_flash method."""
        plugin = InertiaPlugin()

        request = Mock()
        request.session = {}

        plugin.set_flash(request, {"success": "Done!"})

        assert request.session["inertia_flash"] == {"success": "Done!"}

    def test_plugin_is_inertia_request(self):
        """Test is_inertia_request method."""
        plugin = InertiaPlugin()

        # With Inertia header
        request = Mock()
        request.headers = {"x-inertia": "true"}
        assert plugin.is_inertia_request(request) is True

        # Without Inertia header
        request = Mock()
        request.headers = {}
        assert plugin.is_inertia_request(request) is False

    def test_plugin_is_inertia_partial(self):
        """Test is_inertia_partial method."""
        plugin = InertiaPlugin()

        # With partial header
        request = Mock()
        request.headers = {"x-inertia-partial-data": "user,stats"}
        assert plugin.is_inertia_partial(request) is True

        # Without partial header
        request = Mock()
        request.headers = {}
        assert plugin.is_inertia_partial(request) is False

    def test_plugin_partial_component(self):
        """Test partial_component property."""
        plugin = InertiaPlugin()

        request = Mock()
        request.headers = {"x-inertia-partial-component": "Dashboard"}

        assert plugin.partial_component(request) == "Dashboard"

    def test_plugin_partial_data(self):
        """Test partial_data property."""
        plugin = InertiaPlugin()

        request = Mock()
        request.headers = {"x-inertia-partial-data": "user,stats,notifications"}

        assert plugin.partial_data(request) == ["user", "stats", "notifications"]

    def test_plugin_partial_data_empty(self):
        """Test partial_data with no header."""
        plugin = InertiaPlugin()

        request = Mock()
        request.headers = {}

        assert plugin.partial_data(request) == []

    def test_plugin_is_inertia_version_mismatch(self):
        """Test is_inertia_version_mismatch method."""
        plugin = InertiaPlugin(asset_version="v1.0.0")

        # Matching version
        request = Mock()
        request.headers = {"x-inertia-version": "v1.0.0"}
        assert plugin.is_inertia_version_mismatch(request) is False

        # Mismatching version
        request = Mock()
        request.headers = {"x-inertia-version": "v2.0.0"}
        assert plugin.is_inertia_version_mismatch(request) is True

        # No version header
        request = Mock()
        request.headers = {}
        assert plugin.is_inertia_version_mismatch(request) is False


class TestInertiaConfig:
    """Test InertiaConfig class."""

    def test_config_from_env(self, monkeypatch):
        """Test config from environment variables."""
        monkeypatch.setenv("INERTIA_ROOT_TEMPLATE", "env/app.html")
        monkeypatch.setenv("INERTIA_ASSET_VERSION", "env-v1")
        monkeypatch.setenv("INERTIA_SSR_ENABLED", "true")
        monkeypatch.setenv("INERTIA_SSR_HOST", "env-host")
        monkeypatch.setenv("INERTIA_SSR_PORT", "13720")
        monkeypatch.setenv("INERTIA_SSR_TIMEOUT", "8.0")

        config = InertiaConfig.from_env()

        assert config.root_template == "env/app.html"
        assert config.asset_version == "env-v1"
        assert config.ssr_enabled is True
        assert config.ssr_host == "env-host"
        assert config.ssr_port == 13720
        assert config.ssr_timeout == 8.0

    def test_config_from_dict(self):
        """Test config from dictionary."""
        data = {
            "INERTIA_ROOT_TEMPLATE": "dict/app.html",
            "INERTIA_ASSET_VERSION": "dict-v1",
            "INERTIA_SSR_ENABLED": True,
            "INERTIA_SSR_HOST": "dict-host",
            "INERTIA_SSR_PORT": 13721,
        }

        config = InertiaConfig.from_dict(data)

        assert config.root_template == "dict/app.html"
        assert config.asset_version == "dict-v1"
        assert config.ssr_enabled is True
        assert config.ssr_host == "dict-host"
        assert config.ssr_port == 13721

    def test_config_defaults(self):
        """Test config default values."""
        config = InertiaConfig()

        assert config.root_template == "templates/app.html"
        assert config.asset_version is None
        assert config.ssr_enabled is False
        assert config.ssr_host == "localhost"
        assert config.ssr_port == 13714
        assert config.ssr_timeout == 5.0
        assert config.flash_key == "inertia_flash"
        assert config.version_key == "inertia_version"