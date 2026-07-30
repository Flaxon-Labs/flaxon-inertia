"""Tests for Inertia response classes."""

import pytest
import json
from unittest.mock import Mock

from flaxon_inertia.response import InertiaResponse, InertiaRedirect, inertia


class TestInertiaResponse:
    """Test InertiaResponse class."""

    def test_response_initialization(self):
        """Test basic response initialization."""
        response = InertiaResponse(
            component="Home",
            props={"title": "Welcome", "user": "test"},
            version="v1.0.0",
            url="/",
        )

        assert response.component == "Home"
        assert response.props["title"] == "Welcome"
        assert response.props["user"] == "test"
        assert response.version == "v1.0.0"
        assert response.url == "/"
        assert response.status_code == 200

    def test_response_headers(self):
        """Test response headers."""
        response = InertiaResponse(
            component="Home",
            version="v1.0.0",
        )

        assert response.headers.get("X-Inertia") == "true"
        assert response.headers.get("X-Inertia-Version") == "v1.0.0"
        assert response.headers.get("Content-Type") == "application/json"

    def test_response_content(self):
        """Test response JSON content."""
        response = InertiaResponse(
            component="Home",
            props={"title": "Welcome"},
            version="v1.0.0",
            url="/home",
        )

        content = json.loads(response.content)
        assert content["component"] == "Home"
        assert content["props"]["title"] == "Welcome"
        assert content["version"] == "v1.0.0"
        assert content["url"] == "/home"

    def test_response_with_shared_data(self):
        """Test response with shared data."""
        response = InertiaResponse(
            component="Home",
            props={"title": "Welcome"},
            shared_data={"app_name": "My App", "user": "test"},
        )

        content = json.loads(response.content)
        assert content["props"]["app_name"] == "My App"
        assert content["props"]["user"] == "test"
        assert content["props"]["title"] == "Welcome"

    def test_response_is_partial(self):
        """Test is_partial method."""
        response = InertiaResponse(
            component="Home",
            headers={"X-Inertia-Partial-Data": "user,stats"},
        )

        assert response.is_partial() is True

        response = InertiaResponse(component="Home")
        assert response.is_partial() is False

    def test_response_get_partial_props(self):
        """Test get_partial_props method."""
        response = InertiaResponse(
            component="Home",
            props={
                "user": {"id": 1},
                "stats": {"visitors": 100},
                "notifications": ["msg1"],
            },
        )

        partial = response.get_partial_props(["user", "stats"])
        assert "user" in partial
        assert "stats" in partial
        assert "notifications" not in partial

    def test_response_custom_status(self):
        """Test response with custom status code."""
        response = InertiaResponse(
            component="Home",
            status=201,
        )

        assert response.status_code == 201

    def test_response_custom_headers(self):
        """Test response with custom headers."""
        response = InertiaResponse(
            component="Home",
            headers={"Custom-Header": "test-value"},
        )

        assert response.headers.get("Custom-Header") == "test-value"
        assert response.headers.get("X-Inertia") == "true"  # Still set


class TestInertiaRedirect:
    """Test InertiaRedirect class."""

    def test_redirect_initialization(self):
        """Test basic redirect initialization."""
        redirect = InertiaRedirect(url="/dashboard")

        assert redirect.url == "/dashboard"
        assert redirect.status_code == 302
        assert redirect.headers.get("Location") == "/dashboard"

    def test_redirect_with_flash(self):
        """Test redirect with flash messages."""
        redirect = InertiaRedirect(
            url="/dashboard",
            flash={"success": "Welcome!"},
        )

        assert redirect.flash == {"success": "Welcome!"}

    def test_redirect_with_preserve_state(self):
        """Test redirect with state preservation."""
        redirect = InertiaRedirect(
            url="/dashboard",
            preserve_state=True,
        )

        assert redirect.preserve_state is True
        assert redirect.headers.get("X-Inertia-Preserve-State") == "true"

    def test_redirect_custom_status(self):
        """Test redirect with custom status code."""
        redirect = InertiaRedirect(
            url="/dashboard",
            status=303,
        )

        assert redirect.status_code == 303

    def test_redirect_with_flash_chaining(self):
        """Test with_flash chaining."""
        redirect = InertiaRedirect(url="/dashboard")
        redirect.with_flash({"success": "Done!"})

        assert redirect.flash == {"success": "Done!"}

    def test_redirect_preserving_state_chaining(self):
        """Test preserving_state chaining."""
        redirect = InertiaRedirect(url="/dashboard")
        redirect.preserving_state(True)

        assert redirect.preserve_state is True
        assert "X-Inertia-Preserve-State" in redirect.headers

        redirect.preserving_state(False)
        assert redirect.preserve_state is False
        assert "X-Inertia-Preserve-State" not in redirect.headers


class TestInertiaHelper:
    """Test inertia helper class."""

    def test_render(self):
        """Test render helper."""
        response = inertia.render("Home", {"title": "Welcome"})

        assert isinstance(response, InertiaResponse)
        assert response.component == "Home"
        assert response.props["title"] == "Welcome"

    def test_render_with_kwargs(self):
        """Test render helper with additional kwargs."""
        response = inertia.render(
            "Home",
            {"title": "Welcome"},
            version="v2.0.0",
            status=201,
        )

        assert response.version == "v2.0.0"
        assert response.status_code == 201

    def test_redirect(self):
        """Test redirect helper."""
        redirect = inertia.redirect("/dashboard")

        assert isinstance(redirect, InertiaRedirect)
        assert redirect.url == "/dashboard"

    def test_redirect_with_flash(self):
        """Test redirect helper with flash."""
        redirect = inertia.redirect(
            "/dashboard",
            flash={"success": "Welcome!"},
        )

        assert redirect.flash == {"success": "Welcome!"}

    def test_redirect_with_preserve_state(self):
        """Test redirect helper with state preservation."""
        redirect = inertia.redirect(
            "/dashboard",
            preserve_state=True,
        )

        assert redirect.preserve_state is True

    def test_back(self):
        """Test back helper."""
        redirect = inertia.back("/")

        assert isinstance(redirect, InertiaRedirect)
        assert redirect.url == "/"

    def test_back_with_flash(self):
        """Test back helper with flash."""
        redirect = inertia.back(
            "/",
            flash={"error": "Something went wrong"},
        )

        assert redirect.flash == {"error": "Something went wrong"}