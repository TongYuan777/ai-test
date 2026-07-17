"""YOLO inference engine wrapper.

Uses Ultralytics with configuration-driven parameters.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import torch
from ultralytics import YOLO

from ai_vision_controller.config import cfg


class YOLOEngine:
    """Wrapper around an Ultralytics YOLO model."""

    def __init__(self, model_path: str | Path | None = None) -> None:
        self.model_path = Path(model_path) if model_path else Path(cfg.model["path"])
        self.device = cfg.model.get("device", "cpu")
        self._model: YOLO | None = None

    def load(self) -> None:
        """Load the model into memory."""
        if not self.model_path.exists():
            raise FileNotFoundError(f"Model not found: {self.model_path}")
        self._model = YOLO(str(self.model_path), task="detect")
        self._model.to(self.device)

    @torch.inference_mode()
    def predict(self, frame: np.ndarray) -> Any:
        """Run inference on a frame and return raw Ultralytics result."""
        if self._model is None:
            raise RuntimeError("Model not loaded. Call load() first.")

        half = cfg.model.get("half", False) and "cpu" not in str(self.device).lower()
        results = self._model.predict(
            source=frame,
            imgsz=cfg.model.get("image_size", 640),
            conf=cfg.model.get("confidence", 0.25),
            iou=cfg.model.get("iou", 0.50),
            device=self.device,
            half=half,
            max_det=cfg.model.get("max_detections", 20),
            verbose=False,
            stream=True,
        )
        return next(results, None)

    @property
    def is_loaded(self) -> bool:
        """Return whether the model has been loaded."""
        return self._model is not None
