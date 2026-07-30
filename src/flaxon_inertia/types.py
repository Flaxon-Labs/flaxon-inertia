"""Type definitions for Inertia plugin."""

from typing import Dict, Any, Optional, Callable, Union, List
from typing import Protocol, runtime_checkable


# Basic types
Props = Dict[str, Any]
Component = str
PageData = Dict[str, Any]


class LazyProp:
    """
    Lazy-loaded property wrapper.
    
    Used to defer loading of data until specifically requested
    in a partial reload.
    """
    
    def __init__(self, callback: Callable):
        """
        Initialize lazy property.
        
        Args:
            callback: Function to call when data is needed
        """
        self.callback = callback
        self._value = None
        self._loaded = False
    
    async def resolve(self, *args, **kwargs) -> Any:
        """
        Resolve the lazy property value.
        
        Returns:
            Resolved value
        """
        if not self._loaded:
            self._value = await self.callback(*args, **kwargs) if self._is_async else self.callback(*args, **kwargs)
            self._loaded = True
        return self._value
    
    def is_resolved(self) -> bool:
        """Check if the property has been resolved."""
        return self._loaded
    
    @property
    def _is_async(self) -> bool:
        """Check if callback is async."""
        import inspect
        return inspect.iscoroutinefunction(self.callback)


# Page structure
class Page:
    """
    Inertia page structure.
    
    Attributes:
        component: Frontend component name
        props: Page properties
        url: Current URL
        version: Asset version
    """
    
    def __init__(
        self,
        component: Component,
        props: Optional[Props] = None,
        url: str = "/",
        version: Optional[str] = None,
    ):
        self.component = component
        self.props = props or {}
        self.url = url
        self.version = version
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert page to dictionary."""
        return {
            "component": self.component,
            "props": self.props,
            "url": self.url,
            "version": self.version,
        }
    
    def to_json(self) -> str:
        """Convert page to JSON string."""
        import json
        return json.dumps(self.to_dict())


# Shared data types
SharedDataValue = Union[Any, Callable]
SharedDataDict = Dict[str, SharedDataValue]


# Middleware types
class InertiaHeaders:
    """Inertia-specific headers."""
    
    HEADER_INERTIA = "x-inertia"
    HEADER_VERSION = "x-inertia-version"
    HEADER_PARTIAL_DATA = "x-inertia-partial-data"
    HEADER_PARTIAL_COMPONENT = "x-inertia-partial-component"
    HEADER_PRESERVE_STATE = "x-inertia-preserve-state"


# SSR types
SSRResponse = Dict[str, str]  # {"head": "...", "body": "..."}


# Flash types
FlashMessages = Dict[str, Union[str, List[str]]]


# Response types
InertiaResponseData = Dict[str, Any]


# Error types
class InertiaError(Exception):
    """Base Inertia exception."""
    pass


class VersionMismatchError(InertiaError):
    """Asset version mismatch."""
    pass


class SSRUnavailableError(InertiaError):
    """SSR server unavailable."""
    pass


class ValidationError(InertiaError):
    """Validation error in page data."""
    pass


# Protocol for type checking
@runtime_checkable
class InertiaProvider(Protocol):
    """Protocol for Inertia providers."""
    
    def render(self, component: Component, props: Optional[Props] = None) -> Dict[str, Any]:
        """Render a page."""
        ...
    
    def redirect(self, url: str, flash: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Create a redirect."""
        ...
    
    def get_version(self) -> str:
        """Get asset version."""
        ...