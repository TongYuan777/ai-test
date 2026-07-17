"""Configuration management with hot-reload support.

Heavily inspired by SunOner/yolov8_aimbot's config_watcher.py,
adapted to use YAML and integrate with a PySide6 UI.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml


class Config:
    """Application configuration singleton with hot-reload."""

    _instance: Config | None = None

    # Default configuration values
    DEFAULTS: dict[str, dict[str, Any]] = {
        "window": {
            "width": 800,
            "height": 600,
        },
        "capture": {
            "enabled": True,
            "fps": 60,
            "region": [0, 0, 640, 480],
            "circle_mask": False,
        },
        "model": {
            "path": "models/yolov8n.pt",
            "image_size": 640,
            "confidence": 0.25,
            "iou": 0.50,
            "device": "cpu",
            "half": False,
            "max_detections": 20,
        },
        "targeting": {
            "target_classes": [],
            "priority_classes": [],
            "body_y_offset": 0.0,
            "disable_headshot": False,
            "nearest_only": True,
        },
        "mouse": {
            "enabled": False,
            "dpi": 800,
            "sensitivity": 1.0,
            "fov_width": 90,
            "fov_height": 90,
            "min_speed_multiplier": 0.1,
            "max_speed_multiplier": 1.0,
            "smoothing": 0.3,
            "backend": "win32",
        },
        "gamepad": {
            "enabled": False,
            "backend": "vgamepad",
        },
        "hotkeys": {
            "toggle": "F1",
            "exit": "F2",
            "reload_config": "F3",
        },
        "debug": {
            "show_window": True,
            "show_fps": True,
            "show_boxes": True,
            "show_labels": True,
            "show_conf": True,
            "log_level": "INFO",
        },
    }

    def __new__(cls, path: str | Path | None = None) -> Config:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self, path: str | Path | None = None) -> None:
        if self._initialized:
            return
        self._initialized = True

        self.path = Path(path) if path else Path("configs/config.yaml")
        self._data: dict[str, Any] = {}
        self._last_mtime: float = 0.0
        self.load()

    def load(self) -> None:
        """Load configuration from disk or create defaults."""
        if self.path.exists():
            with self.path.open("r", encoding="utf-8") as f:
                loaded = yaml.safe_load(f) or {}
            self._data = self._merge_defaults(self.DEFAULTS, loaded)
            self._last_mtime = self.path.stat().st_mtime
        else:
            self._data = self._deep_copy(self.DEFAULTS)
            self.save()

    def save(self) -> None:
        """Persist current configuration to disk."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("w", encoding="utf-8") as f:
            yaml.safe_dump(self._data, f, sort_keys=False, allow_unicode=True)
        self._last_mtime = self.path.stat().st_mtime

    def reload_if_changed(self) -> bool:
        """Reload config if the file has been modified."""
        if not self.path.exists():
            return False
        mtime = self.path.stat().st_mtime
        if mtime != self._last_mtime:
            self.load()
            return True
        return False

    def get(self, key: str, default: Any = None) -> Any:
        """Get a top-level config value."""
        return self._data.get(key, default)

    def section(self, name: str) -> dict[str, Any]:
        """Get a configuration section as a dictionary."""
        return self._data.get(name, {})

    def __getattr__(self, name: str) -> Any:
        """Allow attribute-style access to top-level keys."""
        try:
            return self._data[name]
        except KeyError as exc:
            raise AttributeError(f"Config has no section '{name}'") from exc

    @staticmethod
    def _merge_defaults(defaults: dict[str, Any], loaded: dict[str, Any]) -> dict[str, Any]:
        """Recursively merge loaded values over defaults."""
        result = Config._deep_copy(defaults)
        for key, value in loaded.items():
            if isinstance(value, dict) and key in result and isinstance(result[key], dict):
                result[key] = Config._merge_defaults(result[key], value)
            else:
                result[key] = value
        return result

    @staticmethod
    def _deep_copy(data: Any) -> Any:
        """Deep-copy a nested dictionary."""
        if isinstance(data, dict):
            return {k: Config._deep_copy(v) for k, v in data.items()}
        if isinstance(data, list):
            return [Config._deep_copy(v) for v in data]
        return data


# Global singleton instance
cfg = Config()
