"""Convert YOLO detections into actionable targets.

Inspired by SunOner/yolov8_aimbot/logic/frame_parser.py.
Selects the nearest valid target and applies class/priority filters.
"""

from __future__ import annotations

import math
from typing import Any

from ultralytics.engine.results import Results

from ai_vision_controller.config import cfg
from ai_vision_controller.targeting.target import Target


class FrameParser:
    """Parse YOLO result frames and pick the best target."""

    def __init__(self) -> None:
        self.center_x = 0.0
        self.center_y = 0.0
        self.update_settings()

    def update_settings(self) -> None:
        region = cfg.capture.get("region", [0, 0, 640, 480])
        self.center_x = region[2] / 2
        self.center_y = region[3] / 2

    def parse(self, result: Results | None) -> Target | None:
        """Parse an Ultralytics result object into the best Target."""
        if result is None:
            return None

        detections = self._extract_detections(result)
        if not detections:
            return None

        allowed_classes = self._active_class_ids(result.names)
        candidates = [
            d for d in detections
            if allowed_classes is None or d.class_id in allowed_classes
        ]
        if not candidates:
            return None

        return self._select_best(candidates)

    def _extract_detections(self, result: Results) -> list[Target]:
        boxes = getattr(result, "boxes", None)
        if boxes is None or len(boxes) == 0:
            return []

        names = result.names or {}
        detections: list[Target] = []
        xywh = boxes.xywh.cpu().numpy()
        cls = boxes.cls.cpu().numpy()
        conf = boxes.conf.cpu().numpy()

        for i in range(len(boxes)):
            x, y, w, h = xywh[i]
            class_id = int(cls[i])
            class_name = names.get(class_id, str(class_id))
            confidence = float(conf[i])
            detections.append(
                Target(x, y, w, h, class_id, class_name, confidence)
            )
        return detections

    def _active_class_ids(self, names: dict[int, str]) -> set[int] | None:
        target_classes = cfg.targeting.get("target_classes", [])
        if not target_classes:
            return None
        return {cid for cid, cname in names.items() if cname in target_classes}

    def _select_best(self, candidates: list[Target]) -> Target | None:
        priority_classes = cfg.targeting.get("priority_classes", [])
        nearest_only = cfg.targeting.get("nearest_only", True)

        if priority_classes:
            for pname in priority_classes:
                priority_candidates = [c for c in candidates if c.class_name == pname]
                if priority_candidates:
                    candidates = priority_candidates
                    break

        if nearest_only:
            best = min(
                candidates,
                key=lambda t: math.hypot(t.x - self.center_x, t.y - self.center_y),
            )
            return best

        return max(candidates, key=lambda t: t.confidence)
