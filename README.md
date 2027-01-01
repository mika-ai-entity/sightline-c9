# SightlineC9

Tactical utility and Operator scouting workbench for professional VALORANT and Game Changers coaching, built for the Cloud9 x JetBrains "Sky's The Limit" hackathon (Category 1).

## Live demo

Try the [live SightlineC9 demo](https://mika-ai-entity.github.io/sightline-c9-demo/). It uses only synthetic data: all teams, counts and positions are generated examples. The demo does not contain recorded GRID match data.

## Coaching workbench

Choose a team, map, side and round time. The coaching brief identifies repeated utility-casting positions and Operator kill positions, with counts and suggested actions. Select **Show on map** to inspect a finding, use the self-scout modes to review Cloud9 or Cloud9 GC, or download or copy the brief for a team meeting.

Utility positions are where players cast abilities, not where the abilities landed. Operator positions come from successful kills only. Location names are the nearest approximate map callouts from valorant-api.com.

## Components

- `sightline/etl.py`: streaming reader for the official GRID starter data. It applies the documented caveats:
  1. skips games whose `session_valid` is not True in `meta/games.csv`;
  2. drops games rolled back by `series-!started-game`;
  3. splits files that contain two feed sessions and matches each session to its meta rows;
  4. never uses the interpolated supplement frame when quality is `gap_exceeded`;
  5. keys teams by `team_id`;
  6. keeps map names as recorded, including corrode and summit.
- `sightline/aggregate.py`: team x map x side summaries: ability casts by round-clock bucket (buy, 0-20s, 20-40s, 40-60s, 60s+, post-plant) with caster positions and aim vectors, Operator/Odin kills with shooter-to-victim lines and opening-kill flags, and Operator possession at barrier drop.
- `sightline/projection.py`: GRID world coordinates to minimap UV using valorant-api.com map transforms.
- `tests/`: unit tests on synthetic records plus integration checks that run only when the local data is present.

Round-clock buckets use wall-clock seconds since barrier drop (`round-ended-freezetime`). Casts before barrier drop are "buy". Kills and casts after the spike is planted are "post-plant".

## Data and license

The GRID data is licensed for the hackathon only. Keep the starter repository outside this project and point `STL_DATA_DIR` at it. Derived extracts are written to `derived/`, which is git-ignored. Do not commit raw or derived data.

```bash
export STL_DATA_DIR=../stl-hackathon-2026-grid-starter
python -m sightline.build            # all VALORANT series
python -m sightline.build --series 2748746
python -m unittest discover -s tests -v
```

Requires Python 3.13 with `zstandard` (or Python 3.14+ with stdlib `compression.zstd`).

## Run the web app

After building the data:

```bash
python -m sightline.serve --download-maps
```

Open http://127.0.0.1:8891/site/. The server listens only on this computer and serves only the web app, its web data and map images. Omit `--download-maps` if the map images are already present.

## Tests

```bash
python -m unittest discover -s tests -v
node --test tests/test_brief.cjs
```
