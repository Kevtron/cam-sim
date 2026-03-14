"""Animation logic for cam rotation with follower position."""

from __future__ import annotations

from typing import TYPE_CHECKING, Callable

import numpy as np

if TYPE_CHECKING:
    from src.paths import Path


def get_follower_position(
    path: "Path",
    base_radius: float,
    theta: float,
) -> tuple[float, float]:
    """Get follower (x, y) position at cam angle theta."""
    theta_arr = np.array([theta])
    s = path.displacement(theta_arr)[0]
    r = base_radius + s
    return (r * np.cos(theta), r * np.sin(theta))


def create_animation_frame_data(
    path: "Path",
    base_radius: float,
    x_profile: np.ndarray,
    y_profile: np.ndarray,
    theta: float,
) -> tuple[np.ndarray, np.ndarray, float, float]:
    """
    Compute rotated cam profile and follower position for a given frame.

    Returns (x_rotated, y_rotated, fx, fy) where cam is rotated by -theta
    and (fx, fy) is follower position.
    """
    cos_t = np.cos(-theta)
    sin_t = np.sin(-theta)
    x_rot = x_profile * cos_t - y_profile * sin_t
    y_rot = x_profile * sin_t + y_profile * cos_t
    fx, fy = get_follower_position(path, base_radius, theta)
    return x_rot, y_rot, fx, fy
