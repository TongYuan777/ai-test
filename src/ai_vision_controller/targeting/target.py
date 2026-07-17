"""Target dataclass."""

from __future__ import annotations


class Target:
    """Represents a detected target with screen coordinates."""

    def __init__(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        class_id: int,
        class_name: str,
        confidence: float,
    ) -> None:
        self.x = x
        self.y = y
        self.w = w
        self.h = h
        self.class_id = int(class_id)
        self.class_name = class_name
        self.confidence = confidence

    def __repr__(self) -> str:
        return (
            f"Target(class={self.class_name}, conf={self.confidence:.2f}, "
            f"center=({self.x:.1f}, {self.y:.1f}))"
        )
