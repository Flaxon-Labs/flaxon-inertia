"""Inertia response classes."""

from __future__ import annotations

import json
from typing import Any

from flaxon.http import Response


class InertiaResponse(Response):
    def __init__(self, page: dict[str, Any], status: int = 200) -> None:
        super().__init__(
            json.dumps(page),
            status_code=status,
            headers={"x-inertia": "true", "content-type": "application/json"},
        )


class InertiaRedirect(Response):
    def __init__(self, url: str, status: int = 303) -> None:
        if "\r" in url or "\n" in url:
            raise ValueError("Invalid redirect URL")
        super().__init__(status_code=status, headers={"location": url})
