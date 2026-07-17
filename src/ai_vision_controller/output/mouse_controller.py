"""Mouse output controller with FOV-aware movement.

Inspired by SunOner/yolov8_aimbot/logic/mouse.py.
Maps screen-pixel error to in-game mouse movement using DPI/sensitivity/FOV.
"""

from __future__ import annotations

import math

from ai_vision_controller.config import cfg
from ai_vision_controller.platform import input_backend
from ai_vision_controller.targeting.target import Target


class MouseController:
    """Translate target screen coordinates to relative mouse movement."""

    def __init__(self) -> None:
        self.update_settings()
        self._prev_dx = 0.0
        self._prev_dy = 0.0

    def update_settings(self) -> None:
        section = cfg.section("mouse")
        self.dpi = float(section.get("dpi", 800))
        self.sensitivity = float(section.get("sensitivity", 1.0))
        self.fov_x = float(section.get("fov_width", 90))
        self.fov_y = float(section.get("fov_height", 90))
        self.min_speed = float(section.get("min_speed_multiplier", 0.1))
        self.max_speed = float(section.get("max_speed_multiplier", 1.0))
        self.smoothing = float(section.get("smoothing", 0.3))
        self.enabled = bool(section.get("enabled", False))

    def process_target(self, target: Target | None, screen_center: tuple[float, float]) -> None:
        """Calculate and send mouse movement for a target."""
        if not self.enabled or target is None:
            return

        cx, cy = screen_center
        error_x = target.x - cx
        error_y = target.y - cy

        # Optional body offset (aim lower if head is disabled, etc.)
        body_offset = cfg.targeting.get("body_y_offset", 0.0)
        if body_offset:
            error_y += body_offset * target.h

        dx, dy = self._calculate_move(error_x, error_y)

        # Simple exponential smoothing
        dx = self.smoothing * dx + (1 - self.smoothing) * self._prev_dx
        dy = self.smoothing * dy + (1 - self.smoothing) * self._prev_dy
        self._prev_dx = dx
        self._prev_dy = dy

        input_backend.move_mouse(dx, dy)

    def _calculate_move(self, error_x: float, error_y: float) -> tuple[float, float]:
        """Convert pixel error to mouse counts using DPI/FOV relationship."""
        # counts per 360 = (mouse_dpi * sensitivity) somewhat arbitrary,
        # here we use a simple proportional model.
        counts_per_360 = max(self.dpi * self.sensitivity, 1.0)
        pixels_per_360_x = counts_per_360 * (self.fov_x / 360.0)
        pixels_per_360_y = counts_per_360 * (self.fov_y / 360.0)

        move_x = error_x / pixels_per_360_x * 360.0
        move_y = error_y / pixels_per_360_y * 360.0

        distance = math.hypot(error_x, error_y)
        max_dist = math.hypot(cfg.capture["region"][2], cfg.capture["region"][3]) / 2
        speed_factor = self._speed_factor(distance, max_dist)

        return move_x * speed_factor, move_y * speed_factor

    def _speed_factor(self, distance: float, max_distance: float) -> float:
        """Scale speed based on distance (closer = slower for precision)."""
        if max_distance <= 0:
            return self.max_speed
        ratio = min(distance / max_distance, 1.0)
        return self.min_speed + ratio * (self.max_speed - self.min_speed)

    def click(self, pressed: bool) -> None:
        """Send left mouse button press or release."""
        if pressed:
            input_backend.left_down()
        else:
            input_backend.left_up()
