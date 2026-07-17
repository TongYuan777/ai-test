"""MSS-based screen capture with producer thread.

Inspired by SunOner/yolov8_aimbot/logic/capture.py.
Simplified to a single MSS backend and adapted for cross-platform use.
"""

from __future__ import annotations

import queue
import threading
import time
from typing import Any

import mss
import numpy as np

from ai_vision_controller.config import cfg


class MSSCapture(threading.Thread):
    """Continuously capture screen frames using MSS in a background thread."""

    def __init__(self) -> None:
        super().__init__(daemon=True)
        self.name = "MSSCapture"

        self._running = False
        self._frame_queue: queue.Queue[np.ndarray | None] = queue.Queue(maxsize=1)
        self._backend_lock = threading.RLock()

        self.region = self._build_region()
        self._frame_interval = self._calculate_frame_interval()
        self.screen_x_center = self.region["width"] // 2
        self.screen_y_center = self.region["height"] // 2

        self._sct: mss.mss | None = None

    def _build_region(self) -> dict[str, int]:
        region = cfg.capture.get("region", [0, 0, 640, 480])
        return {
            "left": int(region[0]),
            "top": int(region[1]),
            "width": int(region[2]),
            "height": int(region[3]),
        }

    def _calculate_frame_interval(self) -> float:
        fps = cfg.capture.get("fps", 60)
        return 1.0 / max(fps, 1)

    def run(self) -> None:
        with mss.mss() as sct:
            self._sct = sct
            self._running = True
            while self._running:
                start = time.perf_counter()
                try:
                    screenshot = sct.grab(self.region)
                    frame = np.array(screenshot)[..., :3]
                    if cfg.capture.get("circle_mask", False):
                        frame = self._apply_circle_mask(frame)
                    self._put_latest(frame)
                except Exception as exc:  # pragma: no cover - runtime safety
                    print(f"[Capture] error: {exc}")

                elapsed = time.perf_counter() - start
                sleep_time = self._frame_interval - elapsed
                if sleep_time > 0:
                    time.sleep(sleep_time)

    def _put_latest(self, frame: np.ndarray | None) -> None:
        try:
            self._frame_queue.put_nowait(frame)
        except queue.Full:
            try:
                self._frame_queue.get_nowait()
            except queue.Empty:
                pass
            self._frame_queue.put_nowait(frame)

    def get_latest_frame(self) -> np.ndarray | None:
        """Return the most recent captured frame, or None if not available."""
        try:
            return self._frame_queue.get_nowait()
        except queue.Empty:
            return None

    def _apply_circle_mask(self, frame: np.ndarray) -> np.ndarray:
        """Mask the frame to a circle centered in the detection region."""
        h, w = frame.shape[:2]
        if h == 0 or w == 0:
            return frame
        center = (w // 2, h // 2)
        radius = min(center)
        mask = np.zeros((h, w), dtype=np.uint8)
        import cv2

        cv2.circle(mask, center, radius, 255, -1)
        masked = cv2.bitwise_and(frame, frame, mask=mask)
        # Make masked-out pixels black
        background = np.zeros_like(frame)
        background[mask == 255] = masked[mask == 255]
        return background

    def stop(self) -> None:
        """Stop the capture thread."""
        self._running = False
        self._put_latest(None)
        if self.is_alive():
            self.join(timeout=2.0)

    def restart(self) -> None:
        """Restart capture with current configuration."""
        was_running = self._running
        self.stop()
        self.region = self._build_region()
        self._frame_interval = self._calculate_frame_interval()
        self.screen_x_center = self.region["width"] // 2
        self.screen_y_center = self.region["height"] // 2
        if was_running:
            self.start()

    @property
    def is_running(self) -> bool:
        return self._running


# Global singleton instance
capture: MSSCapture | None = None


def init_capture() -> MSSCapture:
    """Initialize and return the global capture instance."""
    global capture
    if capture is None:
        capture = MSSCapture()
    return capture
