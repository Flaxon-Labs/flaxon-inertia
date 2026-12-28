"""Flaxon Inertia - Inertia.js integration plugin for Flaxon."""

from .asset import AssetManager
from .plugin import InertiaConfig, InertiaPlugin
from .response import InertiaRedirect, InertiaResponse
from .shared import LazyProp, SharedData, lazy, share

__all__ = [
    "AssetManager",
    "InertiaConfig",
    "InertiaPlugin",
    "InertiaRedirect",
    "InertiaResponse",
    "LazyProp",
    "SharedData",
    "lazy",
    "share",
]

__version__ = "0.2.0"
