"""Cross-platform input backend abstraction.

Inspired by SunOner/yolov8_aimbot/logic/platform.py.
Uses win32api on Windows and pynput as a fallback on Linux/macOS.
"""

from __future__ import annotations

import platform
import threading
from typing import Any

IS_WINDOWS = platform.system() == "Windows"


class InputBackend:
    """Unified interface for reading key states and sending mouse input."""

    def __init__(self) -> None:
        self.mode = "none"
        self.available = False
        self.error: str | None = None
        self._pressed: set[str] = set()
        self._lock = threading.Lock()
        self._mouse_controller: Any = None
        self._mouse_button: Any = None

        if IS_WINDOWS:
            self._init_win32()
        else:
            self._init_pynput()

    def _init_win32(self) -> None:
        try:
            import win32api
            import win32con

            self.win32api = win32api
            self.win32con = win32con
            self.mode = "win32"
            self.available = True
        except Exception as exc:  # pragma: no cover - platform specific
            self.error = str(exc)
            self._init_pynput()

    def _init_pynput(self) -> None:
        try:
            from pynput import keyboard, mouse

            self.keyboard = keyboard
            self.mouse = mouse
            self._mouse_controller = mouse.Controller()
            self._mouse_button = mouse.Button
            self._keyboard_listener = keyboard.Listener(
                on_press=self._on_key_press, on_release=self._on_key_release
            )
            self._mouse_listener = mouse.Listener(on_click=self._on_click)
            self._keyboard_listener.daemon = True
            self._mouse_listener.daemon = True
            self._keyboard_listener.start()
            self._mouse_listener.start()
            self.mode = "pynput"
            self.available = True
        except Exception as exc:  # pragma: no cover - optional dependency
            self.error = str(exc)

    def _on_key_press(self, key: Any) -> None:
        name = self._normalize_key(key)
        if name:
            with self._lock:
                self._pressed.add(name)

    def _on_key_release(self, key: Any) -> None:
        name = self._normalize_key(key)
        if name:
            with self._lock:
                self._pressed.discard(name)

    def _on_click(self, x: int, y: int, button: Any, pressed: bool) -> None:
        name = self._normalize_mouse_button(button)
        if not name:
            return
        with self._lock:
            if pressed:
                self._pressed.add(name)
            else:
                self._pressed.discard(name)

    def is_pressed(self, key_name: str | None) -> bool:
        """Return True if the given key or mouse button is currently pressed."""
        if not key_name or key_name == "None":
            return False
        if self.mode == "win32":
            code = self._win32_key_code(key_name)
            if code is not None:
                return bool(self.win32api.GetAsyncKeyState(code) < 0)
            return False
        with self._lock:
            return key_name in self._pressed

    def move_mouse(self, dx: float, dy: float) -> bool:
        """Send a relative mouse movement."""
        if self.mode == "win32":
            self.win32api.mouse_event(self.win32con.MOUSEEVENTF_MOVE, int(dx), int(dy), 0, 0)
            return True
        if self._mouse_controller is not None:
            self._mouse_controller.move(int(dx), int(dy))
            return True
        return False

    def left_down(self) -> bool:
        """Press the left mouse button."""
        if self.mode == "win32":
            self.win32api.mouse_event(self.win32con.MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
            return True
        if self._mouse_controller is not None and self._mouse_button is not None:
            self._mouse_controller.press(self._mouse_button.left)
            return True
        return False

    def left_up(self) -> bool:
        """Release the left mouse button."""
        if self.mode == "win32":
            self.win32api.mouse_event(self.win32con.MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
            return True
        if self._mouse_controller is not None and self._mouse_button is not None:
            self._mouse_controller.release(self._mouse_button.left)
            return True
        return False

    def _win32_key_code(self, key_name: str) -> int | None:
        try:
            import win32con
        except Exception:  # pragma: no cover
            return None
        key_map = {
            "LeftMouseButton": win32con.VK_LBUTTON,
            "RightMouseButton": win32con.VK_RBUTTON,
            "MiddleMouseButton": win32con.VK_MBUTTON,
            "X1MouseButton": win32con.VK_XBUTTON1,
            "X2MouseButton": win32con.VK_XBUTTON2,
            "F1": win32con.VK_F1,
            "F2": win32con.VK_F2,
            "F3": win32con.VK_F3,
            "F4": win32con.VK_F4,
            "F5": win32con.VK_F5,
            "F6": win32con.VK_F6,
            "F7": win32con.VK_F7,
            "F8": win32con.VK_F8,
            "F9": win32con.VK_F9,
            "F10": win32con.VK_F10,
            "F11": win32con.VK_F11,
            "F12": win32con.VK_F12,
        }
        if key_name in key_map:
            return key_map[key_name]
        if len(key_name) == 1:
            return ord(key_name.upper())
        return None

    def _normalize_mouse_button(self, button: Any) -> str | None:
        if not hasattr(button, "name"):
            return None
        return {
            "left": "LeftMouseButton",
            "right": "RightMouseButton",
            "middle": "MiddleMouseButton",
        }.get(button.name)

    def _normalize_key(self, key: Any) -> str | None:
        char = getattr(key, "char", None)
        if char:
            if char.isalpha():
                return char.upper()
            if char.isdigit():
                return f"Key{char}"
            if char == " ":
                return "Space"
        name = getattr(key, "name", None)
        if not name:
            return None
        if name.startswith("f") and name[1:].isdigit():
            return name.upper()
        return {
            "esc": "Escape",
            "space": "Space",
            "enter": "Enter",
            "tab": "Tab",
            "backspace": "Backspace",
            "delete": "Delete",
            "insert": "Ins",
            "home": "Home",
            "end": "End",
            "page_up": "PageUp",
            "page_down": "PageDown",
            "up": "UpArrow",
            "down": "DownArrow",
            "left": "LeftArrow",
            "right": "RightArrow",
            "shift": "LeftShift",
            "shift_l": "LeftShift",
            "shift_r": "RightShift",
            "ctrl": "LeftControl",
            "ctrl_l": "LeftControl",
            "ctrl_r": "RightControl",
            "alt": "LeftAlt",
            "alt_l": "LeftAlt",
            "alt_r": "RightAlt",
            "caps_lock": "CapsLock",
            "num_lock": "NumLock",
            "scroll_lock": "ScrollLock",
        }.get(name)


input_backend = InputBackend()
