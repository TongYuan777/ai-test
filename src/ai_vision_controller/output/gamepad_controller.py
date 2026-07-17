"""Virtual gamepad output controller.

Primary backend: ViGEmBus via `vgamepad` (Windows).
Fallback backend: libevdev uinput (Linux), only enabled if the system has
                 the required kernel module and permissions.
"""

from __future__ import annotations

import platform
import threading
import time
from typing import Any

from ai_vision_controller.config import cfg

IS_WINDOWS = platform.system() == "Windows"


class GamepadController:
    """Virtual gamepad output abstraction."""

    def __init__(self) -> None:
        self._backend: Any = None
        self._connected = False
        self._error: str | None = None
        self._lock = threading.Lock()
        self.update_settings()

    def update_settings(self) -> None:
        section = cfg.section("gamepad")
        self.enabled = bool(section.get("enabled", False))
        self.mode = section.get("mode", "virtual")  # "virtual" uses ViGEmBus
        self.sensitivity = float(section.get("sensitivity", 1.0))
        self.deadzone = float(section.get("deadzone", 0.1))
        self.aim_button = section.get("aim_button", "RB")

    def connect(self) -> None:
        """Initialize the chosen gamepad backend."""
        if not self.enabled or self._connected:
            return

        with self._lock:
            if self.mode == "virtual":
                self._backend = self._init_vigembus()
            elif self.mode == "uinput":
                self._backend = self._init_uinput()
            self._connected = self._backend is not None

    def disconnect(self) -> None:
        """Release the gamepad backend."""
        with self._lock:
            self._connected = False
            if self._backend is not None and hasattr(self._backend, "reset"):
                try:
                    self._backend.reset()
                except Exception:
                    pass
            self._backend = None

    def send_stick(
        self,
        lx: float = 0.0,
        ly: float = 0.0,
        rx: float = 0.0,
        ry: float = 0.0,
    ) -> None:
        """Send normalized stick values in range [-1, 1]."""
        if not self._connected or self._backend is None:
            return

        lx = self._apply_deadzone(lx * self.sensitivity)
        ly = self._apply_deadzone(ly * self.sensitivity)
        rx = self._apply_deadzone(rx * self.sensitivity)
        ry = self._apply_deadzone(ry * self.sensitivity)

        with self._lock:
            self._send_stick_internal(lx, ly, rx, ry)

    def send_button(self, button: str, pressed: bool) -> None:
        """Send a button press/release by name (A, B, X, Y, LB, RB, etc.)."""
        if not self._connected or self._backend is None:
            return
        with self._lock:
            self._send_button_internal(button, pressed)

    def reset(self) -> None:
        """Reset all sticks and buttons to neutral."""
        if not self._connected or self._backend is None:
            return
        with self._lock:
            if hasattr(self._backend, "reset"):
                self._backend.reset()

    def _apply_deadzone(self, value: float) -> float:
        if abs(value) < self.deadzone:
            return 0.0
        # Rescale so values outside deadzone still reach full range
        sign = 1.0 if value >= 0 else -1.0
        return sign * (abs(value) - self.deadzone) / (1.0 - self.deadzone)

    def _init_vigembus(self) -> Any:
        """Initialize vgamepad (ViGEmBus client)."""
        if not IS_WINDOWS:
            self._error = "ViGEmBus/vgamepad backend is Windows-only"
            return None
        try:
            import vgamepad as vg

            gamepad = vg.VX360Gamepad()
            # Send one neutral update to wake the device
            gamepad.update()
            return gamepad
        except Exception as exc:
            self._error = f"vgamepad init failed: {exc}"
            return None

    def _init_uinput(self) -> Any:
        """Initialize libevdev uinput fallback (Linux)."""
        if IS_WINDOWS:
            self._error = "uinput backend is Linux-only"
            return None
        try:
            import libevdev
            from libevdev import InputEvent, evbit

            device = libevdev.Device()
            device.name = "AI Vision Controller Virtual Gamepad"

            # Enable standard gamepad buttons
            for code in (
                libevdev.EV_KEY.BTN_A,
                libevdev.EV_KEY.BTN_B,
                libevdev.EV_KEY.BTN_X,
                libevdev.EV_KEY.BTN_Y,
                libevdev.EV_KEY.BTN_TL,
                libevdev.EV_KEY.BTN_TR,
                libevdev.EV_KEY.BTN_THUMBL,
                libevdev.EV_KEY.BTN_THUMBR,
                libevdev.EV_KEY.BTN_SELECT,
                libevdev.EV_KEY.BTN_START,
                libevdev.EV_KEY.BTN_MODE,
            ):
                device.enable(code)

            # Enable analog axes
            for code in (
                libevdev.EV_ABS.ABS_X,
                libevdev.EV_ABS.ABS_Y,
                libevdev.EV_ABS.ABS_RX,
                libevdev.EV_ABS.ABS_RY,
                libevdev.EV_ABS.ABS_Z,
                libevdev.EV_ABS.ABS_RZ,
                libevdev.EV_ABS.ABS_HAT0X,
                libevdev.EV_ABS.ABS_HAT0Y,
            ):
                device.enable(code)

            uinput = device.create_uinput_device()
            time.sleep(0.05)  # Allow OS to register the device
            return uinput
        except Exception as exc:
            self._error = f"uinput init failed: {exc}"
            return None

    def _send_stick_internal(self, lx: float, ly: float, rx: float, ry: float) -> None:
        if self.mode == "virtual":
            self._backend.left_joystick_float(x_value_float=lx, y_value_float=ly)
            self._backend.right_joystick_float(x_value_float=rx, y_value_float=ry)
            self._backend.update()
        elif self.mode == "uinput":
            self._backend.send_events(
                [
                    InputEvent(libevdev.EV_ABS.ABS_X, int(lx * 32767)),
                    InputEvent(libevdev.EV_ABS.ABS_Y, int(ly * 32767)),
                    InputEvent(libevdev.EV_ABS.ABS_RX, int(rx * 32767)),
                    InputEvent(libevdev.EV_ABS.ABS_RY, int(ry * 32767)),
                ]
            )
            self._backend.send_events([InputEvent(libevdev.EV_SYN.SYN_REPORT, 0)])

    def _send_button_internal(self, button: str, pressed: bool) -> None:
        if self.mode == "virtual":
            btn_map = {
                "A": self._backend.XUSB_GAMEPAD_A,
                "B": self._backend.XUSB_GAMEPAD_B,
                "X": self._backend.XUSB_GAMEPAD_X,
                "Y": self._backend.XUSB_GAMEPAD_Y,
                "LB": self._backend.XUSB_GAMEPAD_LEFT_SHOULDER,
                "RB": self._backend.XUSB_GAMEPAD_RIGHT_SHOULDER,
                "LS": self._backend.XUSB_GAMEPAD_LEFT_THUMB,
                "RS": self._backend.XUSB_GAMEPAD_RIGHT_THUMB,
                "Back": self._backend.XUSB_GAMEPAD_BACK,
                "Start": self._backend.XUSB_GAMEPAD_START,
                "Guide": self._backend.XUSB_GAMEPAD_GUIDE,
            }
            xusb_btn = btn_map.get(button)
            if xusb_btn is not None:
                if pressed:
                    self._backend.press_button(button=xusb_btn)
                else:
                    self._backend.release_button(button=xusb_btn)
                self._backend.update()
        elif self.mode == "uinput":
            btn_map = {
                "A": libevdev.EV_KEY.BTN_A,
                "B": libevdev.EV_KEY.BTN_B,
                "X": libevdev.EV_KEY.BTN_X,
                "Y": libevdev.EV_KEY.BTN_Y,
                "LB": libevdev.EV_KEY.BTN_TL,
                "RB": libevdev.EV_KEY.BTN_TR,
                "LS": libevdev.EV_KEY.BTN_THUMBL,
                "RS": libevdev.EV_KEY.BTN_THUMBR,
                "Back": libevdev.EV_KEY.BTN_SELECT,
                "Start": libevdev.EV_KEY.BTN_START,
                "Guide": libevdev.EV_KEY.BTN_MODE,
            }
            ev = btn_map.get(button)
            if ev is not None:
                self._backend.send_events([InputEvent(ev, 1 if pressed else 0)])
                self._backend.send_events([InputEvent(libevdev.EV_SYN.SYN_REPORT, 0)])

    @property
    def is_connected(self) -> bool:
        return self._connected

    @property
    def error(self) -> str | None:
        return self._error
