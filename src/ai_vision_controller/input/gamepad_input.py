"""Real gamepad input listener.

Uses the `inputs` library to read connected gamepads in a background thread.
When the configured aim-assist button is held, `is_aim_active()` returns True.
"""

from __future__ import annotations

import threading
import time
from typing import Any

from ai_vision_controller.config import cfg


class GamepadInput(threading.Thread):
    """Listen to a physical gamepad and expose button/axis state."""

    # Friendly names for common XInput-style buttons
    BUTTONS = {
        "A": "BTN_SOUTH",
        "B": "BTN_EAST",
        "X": "BTN_WEST",
        "Y": "BTN_NORTH",
        "LB": "BTN_TL",
        "RB": "BTN_TR",
        "LS": "BTN_THUMBL",
        "RS": "BTN_THUMBR",
        "Back": "BTN_SELECT",
        "Start": "BTN_START",
        "DUp": "ABS_HAT0Y",
        "DDown": "ABS_HAT0Y",
        "DLeft": "ABS_HAT0X",
        "DRight": "ABS_HAT0X",
    }

    TRIGGERS = {
        "LT": "ABS_Z",
        "RT": "ABS_RZ",
    }

    AXES = {
        "LX": "ABS_X",
        "LY": "ABS_Y",
        "RX": "ABS_RX",
        "RY": "ABS_RY",
    }

    def __init__(self) -> None:
        super().__init__(daemon=True)
        self.name = "GamepadInput"

        self._running = False
        self._lock = threading.Lock()
        self._pressed: set[str] = set()
        self._axes: dict[str, float] = {}
        self._available = False
        self._error: str | None = None
        self._inputs_module: Any = None

        self._aim_button = cfg.gamepad.get("aim_button", "RB")
        self._aim_trigger_threshold = cfg.gamepad.get("aim_trigger_threshold", 0.5)

    def _try_import(self) -> bool:
        try:
            import inputs

            self._inputs_module = inputs
            return True
        except Exception as exc:  # pragma: no cover - optional dependency
            self._error = str(exc)
            return False

    def update_settings(self) -> None:
        section = cfg.section("gamepad")
        self._aim_button = section.get("aim_button", "RB")
        self._aim_trigger_threshold = section.get("aim_trigger_threshold", 0.5)

    def run(self) -> None:
        if not self._try_import():
            return

        self._running = True
        while self._running:
            try:
                events = self._inputs_module.get_gamepad()
                for event in events:
                    self._process_event(event)
            except self._inputs_module.UnpluggedError:
                # No gamepad connected, poll slowly
                time.sleep(0.5)
            except Exception as exc:  # pragma: no cover - runtime safety
                self._error = str(exc)
                time.sleep(0.5)

    def _process_event(self, event: Any) -> None:
        code = event.code
        state = event.state

        # Buttons
        if code.startswith("BTN_"):
            with self._lock:
                if state == 1:
                    self._pressed.add(code)
                else:
                    self._pressed.discard(code)
            return

        # Triggers (treat as buttons when pressed past threshold)
        if code in ("ABS_Z", "ABS_RZ"):
            normalized = state / 255.0 if state else 0.0
            with self._lock:
                if normalized >= self._aim_trigger_threshold:
                    self._pressed.add(code)
                else:
                    self._pressed.discard(code)
            return

        # D-pad
        if code == "ABS_HAT0X":
            with self._lock:
                self._pressed.discard("DLeft")
                self._pressed.discard("DRight")
                if state == -1:
                    self._pressed.add("DLeft")
                elif state == 1:
                    self._pressed.add("DRight")
            return

        if code == "ABS_HAT0Y":
            with self._lock:
                self._pressed.discard("DUp")
                self._pressed.discard("DDown")
                if state == -1:
                    self._pressed.add("DUp")
                elif state == 1:
                    self._pressed.add("DDown")
            return

        # Analog axes (normalize to [-1, 1])
        if code in ("ABS_X", "ABS_Y", "ABS_RX", "ABS_RY"):
            normalized = max(-1.0, min(1.0, state / 32767.0)) if state else 0.0
            with self._lock:
                self._axes[code] = normalized

    def is_pressed(self, button: str | None) -> bool:
        """Return True if a named button is currently held."""
        if not button or button == "None":
            return False

        code = self._resolve_code(button)
        if code is None:
            return False

        with self._lock:
            return code in self._pressed

    def is_aim_active(self) -> bool:
        """Return True when the configured aim-assist button is held."""
        return self.is_pressed(self._aim_button)

    def get_axis(self, axis: str) -> float:
        """Return normalized axis value in range [-1, 1]."""
        code = self.AXES.get(axis)
        if code is None:
            return 0.0
        with self._lock:
            return self._axes.get(code, 0.0)

    def _resolve_code(self, button: str) -> str | None:
        if button in self.BUTTONS:
            return self.BUTTONS[button]
        if button in self.TRIGGERS:
            return self.TRIGGERS[button]
        return button if button.startswith("BTN_") or button.startswith("ABS_") else None

    def list_devices(self) -> list[str]:
        """Return a list of connected gamepad device names."""
        if self._inputs_module is None:
            return []
        return [d.name for d in self._inputs_module.devices.gamepads]

    def stop(self) -> None:
        self._running = False
        if self.is_alive():
            self.join(timeout=2.0)

    @property
    def is_running(self) -> bool:
        return self._running

    @property
    def available(self) -> bool:
        return self._inputs_module is not None and len(self.list_devices()) > 0


# Global singleton instance
gamepad_input = GamepadInput()
