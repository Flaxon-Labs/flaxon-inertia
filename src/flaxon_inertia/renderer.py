"""Root HTML template and optional server-side rendering."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import httpx
from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup, escape

logger = logging.getLogger("flaxon_inertia")


class InertiaRenderer:
    def __init__(
        self, root_template: str, ssr_url: str | None = None, ssr_timeout: float = 5.0
    ) -> None:
        path = Path(root_template).resolve()
        self.template_name = path.name
        self.environment = Environment(
            loader=FileSystemLoader(path.parent), autoescape=select_autoescape(["html", "xml"])
        )
        self.ssr_url = ssr_url
        self.ssr_timeout = ssr_timeout
        self._client: httpx.AsyncClient | None = None

    async def _ssr(self, page: dict[str, Any]) -> dict[str, Any] | None:
        if not self.ssr_url:
            return None
        try:
            if self._client is None:
                self._client = httpx.AsyncClient(timeout=self.ssr_timeout)
            response = await self._client.post(self.ssr_url, json=page)
            response.raise_for_status()
            result = response.json()
            head = result.get("head", [])
            return {
                "head": "\n".join(head) if isinstance(head, list) else head,
                "body": result["body"],
            }
        except (httpx.HTTPError, ValueError, KeyError, AttributeError, TypeError):
            logger.warning("SSR failed; falling back to client rendering", exc_info=True)
            return None

    async def render(self, page: dict[str, Any]) -> str:
        result = await self._ssr(page)
        if result:
            head, body = Markup(result["head"]), Markup(result["body"])
        else:
            head = Markup("")
            body = Markup('<div id="app" data-page="{}"></div>').format(escape(json.dumps(page)))
        return self.environment.get_template(self.template_name).render(
            page=page, inertia_head=head, inertia_body=body
        )

    async def close(self) -> None:
        if self._client:
            await self._client.aclose()
            self._client = None
