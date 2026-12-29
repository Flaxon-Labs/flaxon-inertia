"""End-to-end tests against a real Flaxon app."""

import html
import json
import re

import pytest
from flaxon import Flaxon, Request
from flaxon.testing import TestClient

from flaxon_inertia import AssetManager, InertiaPlugin, InertiaRedirect, lazy

INERTIA = {"X-Inertia": "true", "X-Inertia-Version": "1"}


def build(tmp_path, **options):
    template = tmp_path / "app.html"
    template.write_text("<head>{{ inertia_head }}</head>{{ inertia_body }}")
    app = Flaxon("t")
    plugin = InertiaPlugin(root_template=str(template), asset_version="1", **options).init_app(app)
    calls = []

    def stats(request):
        calls.append(1)
        return len(calls)

    @app.get("/")
    async def home(request: Request):
        return await plugin.render("Home", {"name": "<'\">", "stats": lazy(stats)}, request)

    @app.post("/save")
    async def save(request: Request):
        return plugin.redirect(request, "/", flash={"ok": "Saved"}, errors={"name": "Required"})

    @app.delete("/item")
    async def remove():
        return InertiaRedirect("/", status=302)

    @app.post("/bye")
    async def bye(request: Request):
        return plugin.redirect(request, "/", clear_history=True)

    @app.get("/out")
    async def out(request: Request):
        return plugin.location(request, "https://example.com/")

    return TestClient(app)


def test_first_visit_is_escaped_html(tmp_path):
    body = build(tmp_path).get("/").text
    data = re.search(r'data-page="([^"]*)"', body).group(1)
    assert json.loads(html.unescape(data))["props"]["name"] == "<'\">"


def test_inertia_visit_is_json_and_keeps_query(tmp_path):
    response = build(tmp_path).get("/", headers=INERTIA, query={"page": 2})
    page = response.json()
    assert page["component"] == "Home" and page["url"] == "/?page=2"
    assert "stats" not in page["props"]
    assert response.headers["vary"] == "X-Inertia"


def test_partial_reload_resolves_lazy_prop_every_time(tmp_path):
    client = build(tmp_path)
    headers = {**INERTIA, "X-Inertia-Partial-Component": "Home", "X-Inertia-Partial-Data": "stats"}
    values = [client.get("/", headers=headers).json()["props"]["stats"] for _ in range(2)]
    assert values == [1, 2]


def test_stale_version_forces_reload(tmp_path):
    response = build(tmp_path).get("/", headers={"X-Inertia": "true", "X-Inertia-Version": "old"})
    assert response.status_code == 409
    assert response.headers["x-inertia-location"] == "/"


def test_flash_and_errors_appear_once(tmp_path):
    client = build(tmp_path)
    saved = client.post("/save")
    assert saved.status_code == 303
    cookie = saved.headers["set-cookie"].split(";")[0]
    headers = {**INERTIA, "Cookie": cookie}
    first = client.get("/", headers=headers).json()["props"]
    assert first["flash"] == {"ok": "Saved"} and first["errors"] == {"name": "Required"}
    assert client.get("/", headers=headers).json()["props"]["flash"] == {}


def test_delete_redirect_becomes_303(tmp_path):
    assert build(tmp_path).delete("/item", headers=INERTIA).status_code == 303


def test_csrf(tmp_path):
    client = build(tmp_path, csrf_secret="s" * 32)
    assert client.post("/save").status_code == 403
    cookie = client.get("/").headers["set-cookie"]
    token = re.search(r"XSRF-TOKEN=([^;]+)", cookie).group(1)
    assert client.post("/save", headers={"X-XSRF-TOKEN": token}).status_code == 303


def test_unknown_option_is_rejected(tmp_path):
    with pytest.raises(TypeError):
        InertiaPlugin(nope=True)


@pytest.mark.parametrize(("status", "expected"), [(200, "<main>ssr</main>"), (500, 'id="app"')])
def test_ssr_and_fallback(tmp_path, httpx_mock, status, expected):
    client = build(tmp_path, ssr_enabled=True)
    httpx_mock.add_response(
        status_code=status, json={"head": ["<title>x</title>"], "body": "<main>ssr</main>"}
    )
    assert expected in client.get("/").text


def test_asset_version_sources(tmp_path, monkeypatch):
    monkeypatch.delenv("ASSET_VERSION", raising=False)
    manifest = tmp_path / "manifest.json"
    manifest.write_text('{"version": "m1"}')
    assert AssetManager().from_manifest(str(manifest)).get_version() == "m1"
    assert len(AssetManager().from_directory(str(tmp_path)).get_version()) == 16
    assert AssetManager().get_version() == "1.0.0"


def test_history_flags(tmp_path):
    client = build(tmp_path, encrypt_history=True)
    assert client.get("/", headers=INERTIA).json()["encryptHistory"] is True
    cookie = client.post("/bye").headers["set-cookie"].split(";")[0]
    headers = {**INERTIA, "Cookie": cookie}
    assert client.get("/", headers=headers).json()["clearHistory"] is True
    assert "clearHistory" not in client.get("/", headers=headers).json()


def test_expired_csrf_redirects_back(tmp_path):
    client = build(tmp_path, csrf_secret="s" * 32)
    headers = {**INERTIA, "Referer": "http://evil.test//other.test/x?a=1"}
    response = client.post("/save", headers=headers)
    assert response.status_code == 303
    assert response.headers["location"] == "/other.test/x?a=1"
    page = client.get("/", headers={**INERTIA, "Cookie": "inertia_csrf_expired=1"}).json()
    assert page["props"]["errors"]["csrf"]


def test_location(tmp_path):
    response = build(tmp_path).get("/out", headers=INERTIA)
    assert response.status_code == 409
    assert response.headers["x-inertia-location"] == "https://example.com/"
