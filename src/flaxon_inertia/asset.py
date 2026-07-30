"""Asset versioning for Inertia."""

import json
import os
from typing import Optional, Dict, Any
from pathlib import Path
import hashlib


class AssetManager:
    """
    Manages asset versions for cache busting.
    
    Supports version from:
        - Configuration
        - Manifest file
        - Environment variable
        - Hash of asset directory
    """
    
    def __init__(self, version: Optional[str] = None):
        """
        Initialize asset manager.
        
        Args:
            version: Initial version string
        """
        self._version = version
        self._manifest_path = None
        self._asset_dir = None
    
    def get_version(self) -> str:
        """
        Get current asset version.
        
        Returns:
            Version string
        """
        if self._version:
            return self._version
        
        # Try manifest file
        if self._manifest_path:
            manifest_version = self._from_manifest(self._manifest_path)
            if manifest_version:
                self._version = manifest_version
                return manifest_version
        
        # Try environment
        env_version = os.environ.get("ASSET_VERSION")
        if env_version:
            self._version = env_version
            return env_version
        
        # Try hash of asset directory
        if self._asset_dir:
            dir_hash = self._from_directory(self._asset_dir)
            if dir_hash:
                self._version = dir_hash
                return dir_hash
        
        # Default
        self._version = "1.0.0"
        return self._version
    
    def set_version(self, version: str) -> None:
        """
        Set asset version.
        
        Args:
            version: Version string
        """
        self._version = version
    
    def from_manifest(self, path: str) -> "AssetManager":
        """
        Load version from manifest file.
        
        Args:
            path: Path to manifest file
            
        Returns:
            Self for chaining
        """
        self._manifest_path = path
        return self
    
    def from_directory(self, path: str) -> "AssetManager":
        """
        Load version from asset directory hash.
        
        Args:
            path: Path to asset directory
            
        Returns:
            Self for chaining
        """
        self._asset_dir = path
        return self
    
    def _from_manifest(self, path: str) -> Optional[str]:
        """
        Read version from manifest file.
        
        Args:
            path: Path to manifest file
            
        Returns:
            Version string or None
        """
        try:
            manifest_path = Path(path)
            if not manifest_path.exists():
                return None
            
            with open(manifest_path, "r") as f:
                if path.endswith(".json"):
                    data = json.load(f)
                    return data.get("version")
                else:
                    # Read as text
                    return f.read().strip()
        except Exception:
            return None
    
    def _from_directory(self, path: str) -> Optional[str]:
        """
        Generate version hash from directory contents.
        
        Args:
            path: Path to directory
            
        Returns:
            Hash string or None
        """
        try:
            dir_path = Path(path)
            if not dir_path.exists() or not dir_path.is_dir():
                return None
            
            # Collect all file modification times
            hasher = hashlib.md5()
            for file_path in sorted(dir_path.rglob("*")):
                if file_path.is_file():
                    stat = file_path.stat()
                    hasher.update(str(stat.st_mtime).encode())
                    hasher.update(str(stat.st_size).encode())
            
            return hasher.hexdigest()[:16]
        except Exception:
            return None
    
    def clear_cache(self) -> None:
        """Clear cached version."""
        self._version = None