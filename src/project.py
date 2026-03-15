"""Project - collection of cams with JSON save/load."""

from __future__ import annotations

import json
from pathlib import Path

from src.cam_spec import CamSpec


class Project:
    """Project containing a list of cam specs."""

    def __init__(self) -> None:
        self.cams: list[CamSpec] = []

    def to_dict(self) -> dict:
        """Serialize to dict for JSON."""
        return {"cams": [c.to_dict() for c in self.cams]}

    @classmethod
    def from_dict(cls, d: dict) -> "Project":
        """Deserialize from dict."""
        p = cls()
        p.cams = [CamSpec.from_dict(c) for c in d.get("cams", [])]
        return p

    def save(self, path: str | Path) -> None:
        """Save project to JSON file."""
        path = Path(path)
        with open(path, "w") as f:
            json.dump(self.to_dict(), f, indent=2)

    @classmethod
    def load(cls, path: str | Path) -> "Project":
        """Load project from JSON file."""
        path = Path(path)
        with open(path) as f:
            return cls.from_dict(json.load(f))
