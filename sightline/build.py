"""CLI: python -m sightline.build [--series ID ...] [--workers N]

STL_DATA_DIR must point at the GRID starter repo (outside this project).
Output goes to SIGHTLINE_OUT (default ./derived), which is git-ignored.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from .aggregate import Aggregator
from .etl import data_dir, extract_series, load_meta

_META = None
_ROOT = None


def _init(root: str):
    global _META, _ROOT
    _ROOT = Path(root)
    _META = load_meta(_ROOT)


def _work(row: dict) -> list[dict]:
    return extract_series(_ROOT, row, _META)


def write_web_data(result: dict, web: Path):
    """Split the aggregate into a small index plus one file per team for the browser."""
    (web / "teams").mkdir(parents=True, exist_ok=True)
    index = {"schema": result["schema"], "corpus": result["corpus"], "teams": []}
    for tid, t in result["teams"].items():
        index["teams"].append({
            "team_id": tid, "name": t["name"], "games": t["games"],
            "maps": sorted(t["maps"]),
        })
        with open(web / "teams" / f"{tid}.json", "w", encoding="utf-8") as f:
            json.dump(t, f, separators=(",", ":"))
    index["teams"].sort(key=lambda x: (-x["games"], x["name"]))
    with open(web / "index.json", "w", encoding="utf-8") as f:
        json.dump(index, f, separators=(",", ":"))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--series", nargs="*", help="series ids (default: all VALORANT series)")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    args = ap.parse_args(argv)

    root = data_dir()
    if not (root / "val" / "series.csv").exists():
        sys.exit(f"STL_DATA_DIR not found: {root}")
    out = Path(os.environ.get("SIGHTLINE_OUT", "derived"))
    (out / "series").mkdir(parents=True, exist_ok=True)

    with open(root / "val" / "series.csv", newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if args.series:
        rows = [r for r in rows if r["series_id"] in set(args.series)]

    meta = load_meta(root)
    agg = Aggregator(meta.teams)
    t0 = time.time()
    done = 0
    with ProcessPoolExecutor(max_workers=args.workers, initializer=_init, initargs=(str(root),)) as ex:
        for row, sessions in zip(rows, ex.map(_work, rows, chunksize=4)):
            for s in sessions:
                agg.add(s)
                with open(out / "series" / f"{s['series_id']}_s{s['session']}.json", "w", encoding="utf-8") as f:
                    json.dump(s, f, separators=(",", ":"))
            done += 1
    result = agg.to_json()
    result["series_processed"] = done
    result["elapsed_seconds"] = round(time.time() - t0, 1)
    with open(out / "aggregate.json", "w", encoding="utf-8") as f:
        json.dump(result, f, separators=(",", ":"))
    write_web_data(result, out / "web")
    print(json.dumps({"series_processed": done, "teams": len(result["teams"]),
                      "corpus": result["corpus"], "elapsed_seconds": result["elapsed_seconds"]}))


if __name__ == "__main__":
    main()
