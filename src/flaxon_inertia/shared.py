"""Shared and lazy props."""

from __future__ import annotations

import inspect
from collections.abc import Callable
from typing import Any


async def resolve(value: Any, request: Any) -> Any:
    """Call ``value`` if it is callable (with the request if it takes one) and await it."""
    if isinstance(value, LazyProp):
        value = value.callback
    if not callable(value):
        return value
    try:
        inspect.signature(value).bind(request)
    except TypeError:
        result = value()
    else:
        result = value(request)
    return await result if inspect.isawaitable(result) else result


class LazyProp:
    """A prop computed only when a partial reload asks for it. Never cached."""

    def __init__(self, callback: Callable[..., Any]) -> None:
        self.callback = callback


def lazy(callback: Callable[..., Any]) -> LazyProp:
    return LazyProp(callback)


_registry: dict[str, Callable[..., Any]] = {}


def share(key: str | Callable[..., Any] | None = None) -> Any:
    """Register a function as a prop for every page: ``@share`` or ``@share("name")``."""

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        _registry[key if isinstance(key, str) else func.__name__] = func
        return func

    return decorator(key) if callable(key) else decorator


class SharedData:
    def __init__(self, data: dict[str, Any] | None = None) -> None:
        self._data = dict(data or {})

    def register(self, key: str, value: Any) -> None:
        self._data[key] = value

    def all(self) -> dict[str, Any]:
        return {**_registry, **self._data}
