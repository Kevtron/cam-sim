"""Cam specification - serializable structure for one cam."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.paths import Path


@dataclass
class CamSpec:
    """Serializable specification for a single cam."""

    name: str = "Cam"
    path_type: str = "sinusoid"
    path_params: dict = field(default_factory=dict)
    base_radius: float = 10.0
    follower_type: str = "knife_edge"
    roller_radius: float = 0.0
    initial_angle: float = 0.0  # radians; phase offset on the axle

    def to_dict(self) -> dict:
        """Serialize to dict for JSON."""
        import math
        return {
            "name": self.name,
            "path_type": self.path_type,
            "path_params": self.path_params,
            "base_radius": self.base_radius,
            "follower_type": self.follower_type,
            "roller_radius": self.roller_radius,
            "initial_angle_deg": math.degrees(self.initial_angle),
        }

    @classmethod
    def from_dict(cls, d: dict) -> "CamSpec":
        """Deserialize from dict."""
        import math
        return cls(
            name=d.get("name", "Cam"),
            path_type=d.get("path_type", "sinusoid"),
            path_params=d.get("path_params", {}),
            base_radius=float(d.get("base_radius", 10)),
            follower_type=d.get("follower_type", "knife_edge"),
            roller_radius=float(d.get("roller_radius", 0)),
            initial_angle=math.radians(float(d.get("initial_angle_deg", 0))),
        )

    def to_path(self) -> "Path":
        """Build Path instance from this spec."""
        from src.paths import path_from_params

        return path_from_params(self.path_type, self.path_params)
