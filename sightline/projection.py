"""Project GRID world coordinates onto VALORANT minimap UV space.

Transform constants come from the public valorant-api.com map metadata
(xMultiplier, yMultiplier, xScalarToAdd, yScalarToAdd). The game swaps axes:
    u = y * xMultiplier + xScalarToAdd
    v = x * yMultiplier + yScalarToAdd
"""
from __future__ import annotations

import json
import urllib.request
from pathlib import Path

MAPS_URL = "https://valorant-api.com/v1/maps"


def load_map_transforms(cache: Path) -> dict[str, dict]:
    if not cache.exists():
        cache.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(MAPS_URL, timeout=40) as r:
            payload = json.load(r)
        maps = {}
        for m in payload["data"]:
            if m.get("xMultiplier"):
                maps[m["displayName"].lower()] = {
                    "xMultiplier": m["xMultiplier"], "yMultiplier": m["yMultiplier"],
                    "xScalarToAdd": m["xScalarToAdd"], "yScalarToAdd": m["yScalarToAdd"],
                    "displayIcon": m.get("displayIcon"),
                }
        cache.write_text(json.dumps(maps, indent=1), encoding="utf-8")
    return json.loads(cache.read_text(encoding="utf-8"))


def world_to_uv(x: float, y: float, t: dict) -> tuple[float, float]:
    u = y * t["xMultiplier"] + t["xScalarToAdd"]
    v = x * t["yMultiplier"] + t["yScalarToAdd"]
    return u, v
