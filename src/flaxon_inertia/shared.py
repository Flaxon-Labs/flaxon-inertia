"""Shared data management for Inertia."""

from typing import Dict, Any, Callable, Optional, Union
from dataclasses import dataclass, field
import inspect

from flaxon.http import Request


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
        self._cached = None
        self._loaded = False
    
    async def resolve(self, request: Optional[Request] = None) -> Any:
        """
        Resolve the lazy property value.
        
        Args:
            request: Current request (passed to callback)
            
        Returns:
            Resolved value
        """
        if not self._loaded:
            if inspect.iscoroutinefunction(self.callback):
                if request:
                    self._cached = await self.callback(request)
                else:
                    self._cached = await self.callback()
            else:
                if request:
                    self._cached = self.callback(request)
                else:
                    self._cached = self.callback()
            self._loaded = True
        return self._cached
    
    def is_resolved(self) -> bool:
        """Check if the property has been resolved."""
        return self._loaded


class SharedData:
    """
    Manages data shared across all Inertia pages.
    
    Supports both static data and dynamic data resolved per request.
    """
    
    def __init__(self, data: Optional[Dict[str, Any]] = None):
        """
        Initialize shared data.
        
        Args:
            data: Initial shared data
        """
        self._data: Dict[str, Any] = data or {}
        self._callables: Dict[str, Callable] = {}
        
        # Process initial data
        if data:
            for key, value in data.items():
                if callable(value):
                    self._callables[key] = value
    
    def register(self, key: str, value: Any) -> None:
        """
        Register shared data.
        
        Args:
            key: Data key
            value: Data value or callable
        """
        if callable(value):
            self._callables[key] = value
        else:
            self._data[key] = value
    
    def register_many(self, data: Dict[str, Any]) -> None:
        """
        Register multiple shared data items.
        
        Args:
            data: Dictionary of key-value pairs
        """
        for key, value in data.items():
            self.register(key, value)
    
    async def get_all(self, request: Optional[Request] = None) -> Dict[str, Any]:
        """
        Get all shared data for a request.
        
        Args:
            request: Current request
            
        Returns:
            Shared data dictionary
        """
        result = dict(self._data)
        
        # Resolve callables
        for key, callback in self._callables.items():
            try:
                if inspect.iscoroutinefunction(callback):
                    result[key] = await callback(request) if request else await callback()
                else:
                    result[key] = callback(request) if request else callback()
            except Exception:
                # Don't let shared data failures break the page
                result[key] = None
        
        return result
    
    def get(self, key: str, default: Any = None) -> Any:
        """
        Get a specific shared data item.
        
        Args:
            key: Data key
            default: Default value if key not found
            
        Returns:
            Data value
        """
        return self._data.get(key, default)
    
    def remove(self, key: str) -> None:
        """
        Remove a shared data item.
        
        Args:
            key: Data key
        """
        if key in self._data:
            del self._data[key]
        if key in self._callables:
            del self._callables[key]
    
    def clear(self) -> None:
        """Clear all shared data."""
        self._data.clear()
        self._callables.clear()


def share(key: Optional[str] = None):
    """
    Decorator to register shared data.
    
    Usage:
    
        @share("user")
        def get_user(request):
            return request.session.get("user")
        
        @share
        async def notifications(request):
            return await get_notifications(request.user)
    
    Args:
        key: Data key (if None, uses function name)
    
    Returns:
        Decorator function
    """
    def decorator(func: Callable) -> Callable:
        # Register the function as shared data
        data_key = key or func.__name__
        # This is a marker; actual registration happens in plugin
        func._inertia_shared = data_key
        return func
    
    # Allow @share without arguments
    if callable(key):
        func = key
        key = func.__name__
        func._inertia_shared = key
        return func
    
    return decorator