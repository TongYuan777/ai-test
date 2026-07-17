"""Main application window."""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ai_vision_controller.config import cfg
from ai_vision_controller.pipeline import Pipeline
from ai_vision_controller.targeting.target import Target


class MainWindow(QMainWindow):
    """Primary window for the AI Vision Controller."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("AI Vision Controller")
        self.resize(cfg.window.get("width", 800), cfg.window.get("height", 600))

        self._pipeline = Pipeline(self)
        self._pipeline.status_changed.connect(self._on_status_changed)
        self._pipeline.error_occurred.connect(self._on_error)
        self._pipeline.frame_processed.connect(self._on_frame_processed)
        self._pipeline.stopped.connect(self._on_stopped)

        self._init_ui()

    def _init_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)

        layout = QVBoxLayout(central)

        self._preview_label = QLabel("No preview")
        self._preview_label.setAlignment(Qt.AlignCenter)
        self._preview_label.setMinimumSize(320, 240)
        self._preview_label.setStyleSheet("background-color: #1a1a1a; color: #888;")
        layout.addWidget(self._preview_label, stretch=1)

        self._status_label = QLabel("Status: idle")
        layout.addWidget(self._status_label)

        self._info_label = QLabel("Inference: - ms | FPS: -")
        layout.addWidget(self._info_label)

        buttons = QHBoxLayout()
        self._start_btn = QPushButton("Start")
        self._stop_btn = QPushButton("Stop")
        self._stop_btn.setEnabled(False)
        buttons.addWidget(self._start_btn)
        buttons.addWidget(self._stop_btn)
        layout.addLayout(buttons)

        self._start_btn.clicked.connect(self._start)
        self._stop_btn.clicked.connect(self._stop)

    def _start(self) -> None:
        self._start_btn.setEnabled(False)
        self._stop_btn.setEnabled(True)
        self._pipeline.start()

    def _stop(self) -> None:
        self._stop_btn.setEnabled(False)
        self._pipeline.stop()

    def _on_status_changed(self, status: str) -> None:
        self._status_label.setText(f"Status: {status}")

    def _on_error(self, message: str) -> None:
        QMessageBox.critical(self, "Pipeline Error", message)
        self._start_btn.setEnabled(True)
        self._stop_btn.setEnabled(False)

    def _on_stopped(self) -> None:
        self._start_btn.setEnabled(True)
        self._stop_btn.setEnabled(False)
        self._status_label.setText("Status: stopped")

    def _on_frame_processed(self, data: dict) -> None:
        frame: np.ndarray | None = data.get("frame")
        target: Target | None = data.get("target")
        inference_ms: float = data.get("inference_ms", 0.0)
        fps: float = data.get("fps", 0.0)

        self._info_label.setText(
            f"Inference: {inference_ms:.1f} ms | FPS: {fps:.1f} | Target: {target}"
        )

        if frame is not None and cfg.debug.get("show_window", True):
            self._update_preview(frame)

    def _update_preview(self, frame: np.ndarray) -> None:
        # Convert BGR to RGB for Qt
        rgb = frame[..., ::-1].copy()
        h, w, ch = rgb.shape
        bytes_per_line = ch * w
        image = QImage(rgb.data, w, h, bytes_per_line, QImage.Format_RGB888)
        pixmap = QPixmap.fromImage(image)
        scaled = pixmap.scaled(
            self._preview_label.size(),
            Qt.KeepAspectRatio,
            Qt.SmoothTransformation,
        )
        self._preview_label.setPixmap(scaled)

    def closeEvent(self, event) -> None:  # noqa: N802
        self._pipeline.stop()
        event.accept()
