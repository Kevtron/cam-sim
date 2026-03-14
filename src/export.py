"""Export cam profile to CSV and DXF."""

from __future__ import annotations

import csv
from pathlib import Path

import numpy as np

try:
    import ezdxf
except ImportError:
    ezdxf = None


def export_csv(
    x: np.ndarray,
    y: np.ndarray,
    filepath: str | Path,
    *,
    include_header: bool = True,
) -> None:
    """Export profile points to CSV with x,y columns."""
    filepath = Path(filepath)
    with open(filepath, "w", newline="") as f:
        writer = csv.writer(f)
        if include_header:
            writer.writerow(["x", "y"])
        for xi, yi in zip(x, y):
            writer.writerow([xi, yi])


def export_dxf(
    x: np.ndarray,
    y: np.ndarray,
    filepath: str | Path,
    *,
    base_radius: float | None = None,
) -> None:
    """Export cam profile to DXF as closed polyline. Optionally add base circle."""
    if ezdxf is None:
        raise ImportError("ezdxf is required for DXF export")
    filepath = Path(filepath)
    doc = ezdxf.new("R2000")
    msp = doc.modelspace()

    points = list(zip(x.astype(float), y.astype(float)))
    msp.add_lwpolyline(points, close=True, dxfattribs={"layer": "cam_profile"})

    if base_radius is not None and base_radius > 0:
        msp.add_circle(
            center=(0, 0),
            radius=base_radius,
            dxfattribs={"layer": "base_circle"},
        )

    doc.saveas(filepath)
