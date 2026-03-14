"""Cam profile computation for knife-edge and roller followers."""

from __future__ import annotations

from typing import TYPE_CHECKING, Union

import numpy as np

if TYPE_CHECKING:
    from src.paths import Path


def compute_profile(
    path: "Path",
    base_radius: float,
    num_points: int = 360,
    follower_type: str = "knife_edge",
    roller_radius: float = 0.0,
) -> tuple[np.ndarray, np.ndarray]:
    """
    Compute cam profile coordinates (x, y).

    For knife-edge: r = base_radius + s(θ)
    For roller (radial inline): r = base_radius + s(θ) - roller_radius
    """
    theta = np.linspace(0, 2 * np.pi, num_points, endpoint=False)
    s = path.displacement(theta)
    r = base_radius + s
    if follower_type == "roller" and roller_radius > 0:
        r = r - roller_radius
        if np.any(r <= 0):
            raise ValueError(
                "Roller radius too large: cam profile would have non-positive radius"
            )
    x = r * np.cos(theta)
    y = r * np.sin(theta)
    return x, y


def compute_roller_cam_profile(
    path: "Path",
    base_radius: float,
    roller_radius: float,
    num_points: int = 360,
) -> tuple[np.ndarray, np.ndarray]:
    """
    Compute cam profile for roller follower (radial inline).
    Cam surface is offset inward by roller_radius from the pitch curve.
    """
    return compute_profile(
        path, base_radius, num_points, follower_type="roller", roller_radius=roller_radius
    )
