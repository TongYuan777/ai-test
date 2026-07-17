"""Core processing pipeline: capture → detect → parse → act.

Inspired by SunOner/yolov8_aimbot/run.py's main loop,
adapted into a QObject that emits Qt signals for UI integration.
"""

from __future__ import annotations

import time
from typing import Any

import numpy as np
from PySide6.QtCore import QObject, QThread, Signal

from ai_vision_controller.capture.mss_capture import MSSCapture, init_capture
from ai_vision_controller.config import cfg
from ai_vision_controller.input.gamepad_input import GamepadInput, gamepad_input
from ai_vision_controller.inference.yolo_engine import YOLOEngine
from ai_vision_controller.output.gamepad_controller import GamepadController
from ai_vision_controller.output.mouse_controller import MouseController
from ai_vision_controller.platform import input_backend
from ai_vision_controller.targeting.frame_parser import FrameParser
from ai_vision_controller.targeting.target import Target


class PipelineWorker(QObject):
    """Runs the inference pipeline in a background thread."""

    frame_processed = Signal(dict)
    status_changed = Signal(str)
    error_occurred = Signal(str)
    stopped = Signal()

    def __init__(self) -> None:
        super().__init__()
        self._running = False
        self._paused = False
        self._capture: MSSCapture | None = None
        self._engine: YOLOEngine | None = None
        self._parser = FrameParser()
        self._mouse = MouseController()
        self._gamepad = GamepadController()

    def initialize(self) -> None:
        """Set up capture, model, and output backends."""
        self.status_changed.emit("Initializing...")

        self._capture = init_capture()
        if not self._capture.is_running:
            self._capture.start()

        self._engine = YOLOEngine()
        self._engine.load()

        self._mouse.update_settings()
        self._gamepad.update_settings()
        self._gamepad.connect()

        # Start physical gamepad listener if aim-assist button is configured
        if cfg.gamepad.get("enabled") and not gamepad_input.is_running:
            gamepad_input.update_settings()
            gamepad_input.start()

        self._parser.update_settings()
        self.status_changed.emit("Running")

    def run(self) -> None:
        """Main processing loop."""
        self._running = True
        try:
            self.initialize()
        except Exception as exc:
            self.error_occurred.emit(str(exc))
            self._running = False
            self.stopped.emit()
            return

        while self._running:
            self._poll_hotkeys()
            if not self._running:
                break

            if self._paused:
                time.sleep(0.05)
                continue

            frame = self._capture.get_latest_frame() if self._capture else None
            if frame is None:
                time.sleep(0.001)
                continue

            start = time.perf_counter()
            result = None
            target: Target | None = None
            if self._engine is not None and self._engine.is_loaded:
                result = self._engine.predict(frame)
                target = self._parser.parse(result)

            self._act(target)
            elapsed_ms = (time.perf_counter() - start) * 1000

            self.frame_processed.emit(
                {
                    "frame": frame,
                    "target": target,
                    "inference_ms": elapsed_ms,
                    "fps": 1000.0 / max(elapsed_ms, 1.0),
                }
            )

        self._shutdown()
        self.stopped.emit()

    def _poll_hotkeys(self) -> None:
        if input_backend.is_pressed(cfg.hotkeys.get("toggle")):
            self._paused = not self._paused
            self.status_changed.emit("Paused" if self._paused else "Running")
            time.sleep(0.2)  # debounce

        if input_backend.is_pressed(cfg.hotkeys.get("reload_config")):
            if cfg.reload_if_changed():
                self._parser.update_settings()
                self._mouse.update_settings()
                self._gamepad.update_settings()
                gamepad_input.update_settings()
                if self._capture:
                    self._capture.restart()
                self.status_changed.emit("Config reloaded")
            time.sleep(0.2)

        if input_backend.is_pressed(cfg.hotkeys.get("exit")):
            self._running = False

    def _act(self, target: Target | None) -> None:
        if self._capture is None:
            return
        center = (self._capture.screen_x_center, self._capture.screen_y_center)

        # Mouse aim-assist
        if cfg.mouse.get("enabled"):
            self._mouse.process_target(target, center)

        # Gamepad aim-assist: only move virtual stick while physical aim button is held
        gamepad_enabled = cfg.gamepad.get("enabled")
        if gamepad_enabled and gamepad_input.is_aim_active() and target is not None:
            cx, cy = center
            error_x = (target.x - cx) / max(cx, 1)
            error_y = (target.y - cy) / max(cy, 1)
            self._gamepad.send_stick(
                lx=0.0,
                ly=0.0,
                rx=np.clip(error_x, -1.0, 1.0),
                ry=np.clip(error_y, -1.0, 1.0),
            )
        elif gamepad_enabled and self._gamepad.is_connected:
            # Reset virtual stick to neutral when not aiming
            self._gamepad.reset()

    def _shutdown(self) -> None:
        if self._capture is not None:
            self._capture.stop()
        self._gamepad.disconnect()
        gamepad_input.stop()

    def stop(self) -> None:
        """Request the pipeline to stop."""
        self._running = False


class Pipeline(QObject):
    """Public controller for the background pipeline thread."""

    frame_processed = Signal(dict)
    status_changed = Signal(str)
    error_occurred = Signal(str)
    stopped = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._thread = QThread(self)
        self._worker = PipelineWorker()
        self._worker.moveToThread(self._thread)

        # Relay signals
        self._worker.frame_processed.connect(self.frame_processed)
        self._worker.status_changed.connect(self.status_changed)
        self._worker.error_occurred.connect(self.error_occurred)
        self._worker.stopped.connect(self.stopped)
        self._thread.started.connect(self._worker.run)

    def start(self) -> None:
        """Start the pipeline in a background thread."""
        if not self._thread.isRunning():
            self._thread.start()

    def stop(self) -> None:
        """Request stop and wait for the thread to finish."""
        self._worker.stop()
        self._thread.quit()
        self._thread.wait(3000)
