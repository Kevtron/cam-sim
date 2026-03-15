"""Displacement path functions for cam followers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Callable, Protocol

import numpy as np

try:
    import numexpr as ne
except ImportError:
    ne = None

try:
    from scipy.interpolate import CubicSpline
except ImportError:
    CubicSpline = None


class Path(Protocol):
    """Protocol for displacement path functions."""

    def displacement(self, theta: np.ndarray) -> np.ndarray:
        """Return follower displacement s(θ) for given cam angles."""
        ...


def sinusoid(
    theta: np.ndarray,
    amplitude: float = 1.0,
    offset: float = 0.0,
    cycles: int = 1,
) -> np.ndarray:
    """Sinusoidal displacement: s(θ) = offset + amplitude * sin(cycles * θ)."""
    return offset + amplitude * np.sin(cycles * theta)


def cardioid(theta: np.ndarray, scale: float = 1.0) -> np.ndarray:
    """Cardioid displacement: s(θ) = scale * (1 + cos(θ))."""
    return scale * (1 + np.cos(theta))


def _cycloidal_segment(
    theta_local: np.ndarray, height: float, span: float
) -> np.ndarray:
    """Cycloidal rise over span: s = h * (θ/β - sin(2πθ/β)/(2π))."""
    if span <= 0:
        return np.zeros_like(theta_local)
    x = theta_local / span
    return height * (x - np.sin(2 * np.pi * x) / (2 * np.pi))


class SinusoidPath:
    """Sinusoidal displacement path."""

    def __init__(
        self,
        amplitude: float = 1.0,
        offset: float = 0.0,
        cycles: int = 1,
    ):
        self.amplitude = amplitude
        self.offset = offset
        self.cycles = cycles

    def displacement(self, theta: np.ndarray) -> np.ndarray:
        return sinusoid(theta, self.amplitude, self.offset, self.cycles)


class CardioidPath:
    """Cardioid displacement path."""

    def __init__(self, scale: float = 1.0):
        self.scale = scale

    def displacement(self, theta: np.ndarray) -> np.ndarray:
        return cardioid(theta, self.scale)


class CycloidalPath:
    """Piecewise cycloidal path: dwell → rise → dwell → return."""

    def __init__(
        self,
        rise_height: float = 1.0,
        rise_angle: float = np.pi / 2,
        return_angle: float = np.pi / 2,
    ):
        self.rise_height = rise_height
        self.rise_angle = max(0, rise_angle)
        self.return_angle = max(0, return_angle)
        total = self.rise_angle + self.return_angle
        if total >= 2 * np.pi:
            self.dwell_angle = 0.0
        else:
            self.dwell_angle = max(0, (2 * np.pi - total) / 2)
        self.theta_dwell1_end = self.dwell_angle
        self.theta_rise_end = self.dwell_angle + rise_angle
        self.theta_dwell2_end = self.dwell_angle + rise_angle + self.dwell_angle
        self.theta_return_end = 2 * np.pi

    def displacement(self, theta: np.ndarray) -> np.ndarray:
        out = np.zeros_like(theta, dtype=float)
        # Dwell 1: s = 0
        m1 = theta < self.theta_dwell1_end
        out[m1] = 0.0
        # Rise: cycloidal
        m2 = (theta >= self.theta_dwell1_end) & (theta < self.theta_rise_end)
        t_local = theta[m2] - self.theta_dwell1_end
        out[m2] = _cycloidal_segment(t_local, self.rise_height, self.rise_angle)
        # Dwell 2: s = rise_height
        m3 = (theta >= self.theta_rise_end) & (theta < self.theta_dwell2_end)
        out[m3] = self.rise_height
        # Return: cycloidal
        m4 = theta >= self.theta_dwell2_end
        t_local = theta[m4] - self.theta_dwell2_end
        rise_part = _cycloidal_segment(t_local, self.rise_height, self.return_angle)
        out[m4] = self.rise_height - rise_part
        return out


class PolynomialPath:
    """Polynomial displacement: s(θ) = a0 + a1*θ + a2*θ² + ..."""

    def __init__(self, coefficients: tuple[float, ...] = (0.0, 1.0)):
        self.coefficients = coefficients

    def displacement(self, theta: np.ndarray) -> np.ndarray:
        out = np.zeros_like(theta, dtype=float)
        for i, c in enumerate(self.coefficients):
            out += c * (theta ** i)
        return out


class CustomExpressionPath:
    """Custom expression path using numexpr (safe evaluation)."""

    def __init__(self, expr: str):
        if ne is None:
            raise ImportError("numexpr is required for CustomExpressionPath")
        self.expr = expr.strip()
        if not self.expr:
            self.expr = "0"

    def displacement(self, theta: np.ndarray) -> np.ndarray:
        if ne is None:
            raise ImportError("numexpr is required for CustomExpressionPath")
        try:
            return ne.evaluate(self.expr, local_dict={"theta": theta})
        except Exception as e:
            raise ValueError(f"Invalid expression '{self.expr}': {e}") from e


class DrawnPath:
    """Displacement path from user-drawn points, interpolated with cubic spline."""

    def __init__(self, points: list[tuple[float, float]]):
        """
        points: list of (theta_radians, s) - theta in [0, 2π]
        """
        if len(points) < 2:
            raise ValueError("Need at least 2 points for drawn path")
        pts = sorted(points, key=lambda p: p[0])
        self._theta = np.array([p[0] for p in pts])
        self._s = np.array([p[1] for p in pts])
        # Remove duplicate thetas (keep last s when user clicks same angle twice)
        seen: dict[float, float] = {}
        for t, s in zip(self._theta, self._s):
            seen[float(t)] = float(s)
        self._theta = np.array(sorted(seen.keys()))
        self._s = np.array([seen[t] for t in self._theta])
        if len(self._theta) < 2:
            raise ValueError("Need at least 2 unique theta values")
        # Ensure we cover [0, 2π] - extend with constant if needed
        if self._theta[0] > 0:
            self._theta = np.concatenate([[0], self._theta])
            self._s = np.concatenate([[self._s[0]], self._s])
        if self._theta[-1] < 2 * np.pi:
            self._theta = np.concatenate([self._theta, [2 * np.pi]])
            self._s = np.concatenate([self._s, [self._s[-1]]])
        if CubicSpline is not None:
            self._spline = CubicSpline(self._theta, self._s, bc_type="natural")
        else:
            self._spline = None

    def displacement(self, theta: np.ndarray) -> np.ndarray:
        theta = np.asarray(theta)
        out = np.empty_like(theta, dtype=float)
        if self._spline is not None:
            out[:] = self._spline(np.clip(theta, 0, 2 * np.pi))
        else:
            out[:] = np.interp(
                np.clip(theta, 0, 2 * np.pi),
                self._theta,
                self._s,
            )
        return out


def get_path_class(name: str) -> type:
    """Get path class by name."""
    mapping = {
        "sinusoid": SinusoidPath,
        "cardioid": CardioidPath,
        "cycloidal": CycloidalPath,
        "polynomial": PolynomialPath,
        "custom": CustomExpressionPath,
        "drawn": DrawnPath,
    }
    if name.lower() not in mapping:
        raise ValueError(f"Unknown path type: {name}")
    return mapping[name.lower()]


def path_from_params(path_type: str, params: dict) -> "Path":
    """Build a Path instance from serialized params (for deserialization)."""
    pt = path_type.lower()
    if pt == "sinusoid":
        return SinusoidPath(
            amplitude=params.get("amplitude", 1.0),
            offset=params.get("offset", 0.0),
            cycles=int(params.get("cycles", 1)),
        )
    elif pt == "cardioid":
        return CardioidPath(scale=params.get("scale", 1.0))
    elif pt == "cycloidal":
        return CycloidalPath(
            rise_height=params.get("rise_height", 1.0),
            rise_angle=np.radians(params.get("rise_angle", 90)),
            return_angle=np.radians(params.get("return_angle", 90)),
        )
    elif pt == "polynomial":
        coefs = params.get("coefficients", [0, 1])
        if isinstance(coefs, list):
            coefs = tuple(coefs)
        return PolynomialPath(coefficients=coefs)
    elif pt == "custom":
        return CustomExpressionPath(params.get("expr", "0"))
    elif pt == "drawn":
        points = params.get("points", [(0, 0), (2 * np.pi, 0)])
        return DrawnPath([(float(p[0]), float(p[1])) for p in points])
    else:
        raise ValueError(f"Unknown path type: {path_type}")
