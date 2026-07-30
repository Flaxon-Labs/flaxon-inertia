"""Flaxon Inertia - Inertia.js integration plugin for Flaxon framework."""

from .plugin import InertiaPlugin
from .response import InertiaResponse, InertiaRedirect, inertia
from .shared import share, SharedData
from .types import Props, Page, Component, LazyProp
from .asset import AssetManager

__all__ = [
    "InertiaPlugin",
    "InertiaResponse",
    "InertiaRedirect",
    "inertia",
    "share",
    "SharedData",
    "Props",
    "Page",
    "Component",
    "LazyProp",
    "AssetManager",
]

__version__ = "0.1.0"