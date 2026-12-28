"""SightlineC9 streaming ETL for the Cloud9 x JetBrains GRID VALORANT feeds.

Reads the licensed GRID starter data from STL_DATA_DIR (kept outside this repo)
and writes compact per-series extracts plus team/map/side aggregates into an
ignored output directory. Nothing derived from the data belongs in git.

Handles the documented data caveats:
  1. games whose session_valid is not True in meta/games.csv are skipped;
  2. games rolled back by series-!started-game are dropped;
  3. files with two feed sessions are split on grid-started-feed and each
     session is matched to meta rows by its session number;
  4. supplement records with quality gap_exceeded never use the interpolated
     frame; the frame with the smaller abs(offset_ms) is used instead;
  5. teams are keyed by team_id, never by broadcast name;
  6. map names come from the feed / meta as-is, including corrode and summit.
"""
from __future__ import annotations

import csv
import json
import os
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Iterator

try:  # Python 3.14+
    from compression import zstd as _zstd  # type: ignore

    def _open_zst(path: Path):
        return _zstd.open(path, "rt", encoding="utf-8")
except ImportError:  # pragma: no cover - depends on interpreter
    import zstandard

    def _open_zst(path: Path):
        return zstandard.open(path, "rt", encoding="utf-8")


ROUND_SECONDS = 100.0
BUCKETS = ("buy", "0-20", "20-40", "40-60", "60+", "post-plant")


def parse_ts(s: str) -> float:
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def data_dir() -> Path:
    return Path(os.environ.get("STL_DATA_DIR", "../stl-hackathon-2026-grid-starter")).resolve()


def clock_bucket(elapsed: float | None, planted: bool) -> str:
    if elapsed is None:
        return "buy"
    if elapsed < 0:
        return "buy"
    if planted:
        return "post-plant"
    if elapsed < 20:
        return "0-20"
    if elapsed < 40:
        return "20-40"
    if elapsed < 60:
        return "40-60"
    return "60+"


def pick_supplement_frame(rec: dict) -> tuple[dict | None, str]:
    """Return (frame, source) honouring caveat 4."""
    q = rec.get("quality")
    if q == "gap_exceeded":
        cands = [f for f in (rec.get("frame_before"), rec.get("frame_after")) if f]
        if not cands:
            return None, "none"
        best = min(cands, key=lambda f: abs(f.get("offset_ms") or 0))
        return best, "nearest_frame"
    if rec.get("interpolated"):
        return rec["interpolated"], "interpolated"
    cands = [f for f in (rec.get("frame_before"), rec.get("frame_after")) if f]
    if cands:
        return min(cands, key=lambda f: abs(f.get("offset_ms") or 0)), "nearest_frame"
    return None, "none"


@dataclass
class Meta:
    games: dict = field(default_factory=dict)  # (series, session, game_id) -> row
    rosters: dict = field(default_factory=lambda: defaultdict(dict))  # (series, session, game) -> player -> (team, character)
    teams: dict = field(default_factory=dict)  # team_id -> name


def load_meta(root: Path) -> Meta:
    m = Meta()
    with open(root / "meta" / "games.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["title"] == "val":
                m.games[(r["series_id"], r["session"], r["game_id"])] = r
    with open(root / "meta" / "rosters.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["title"] == "val":
                m.rosters[(r["series_id"], r["session"], r["game_id"])][r["player_id"]] = (
                    r["team_id"], r["character_name"].lower())
    with open(root / "meta" / "teams.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["title"] == "val":
                m.teams[r["team_id"]] = r["name"]
    return m


def iter_sessions(path: Path) -> Iterator[tuple[int, list[dict]]]:
    """Yield (session_number, envelopes) splitting on grid-started-feed."""
    session = 0
    buf: list[dict] = []
    with _open_zst(path) as f:
        for line in f:
            if not line.strip():
                continue
            env = json.loads(line)
            if any(e.get("type") == "grid-started-feed" for e in env.get("events", [])):
                if buf:
                    yield session, buf
                session += 1
                buf = []
            buf.append(env)
    if buf:
        yield max(session, 1), buf


def load_supplements(path: Path) -> dict[str, dict]:
    out: dict[str, dict] = {}
    if not path.exists():
        return out
    with _open_zst(path) as f:
        for line in f:
            if line.strip():
                rec = json.loads(line)
                out[rec["grid_event_id"]] = rec
    return out


def _game_of_round_event(e: dict) -> str | None:
    # round-scoped events: actor is the round; the game id is found via seriesState games
    for g in (e.get("seriesState") or {}).get("games", []) or []:
        if g.get("id"):
            return g["id"]
    return None


def extract_session(series_id: str, session: int, envs: list[dict], meta: Meta,
                    supplements: dict[str, dict]) -> dict:
    rolled_back: set[str] = set()
    for env in envs:
        for e in env.get("events", []):
            if e.get("type") == "series-!started-game":
                gid = (e.get("target") or {}).get("id")
                if gid:
                    rolled_back.add(gid)

    games: dict[str, dict] = {}
    cur_game: str | None = None
    rounds: dict[str, dict] = {}  # game_id -> round state
    casts: list[dict] = []
    kills: list[dict] = []
    buys: list[dict] = []
    round_log: list[dict] = []  # one entry per started round
    stats = Counter()

    def game_state(gid):
        return games.setdefault(gid, {"map": None, "sides": {}, "bounds": None})

    for env in envs:
        t_env = parse_ts(env["occurredAt"])
        for e in env.get("events", []):
            t = e.get("type")
            if t == "series-started-game":
                cur_game = (e.get("target") or {}).get("id")
                if cur_game:
                    game_state(cur_game)
                continue
            if t == "series-ended-game":
                continue
            if t == "game-started-round":
                gid = e["actor"].get("id")
                cur_game = gid
                st = e["actor"].get("state") or {}
                gs = game_state(gid)
                if (st.get("map") or {}).get("name"):
                    gs["map"] = st["map"]["name"]
                    gs["bounds"] = st["map"].get("bounds")
                segs = (e["actor"].get("stateDelta") or {}).get("segments") or []
                rnum = segs[0].get("sequenceNumber") if segs else None
                sides = {tm["id"]: tm.get("side") for tm in st.get("teams", []) if tm.get("side")}
                if gid in rounds and rounds[gid].get("round") is not None:
                    round_log.append({"game_id": gid, **rounds[gid]})
                rounds[gid] = {"round": rnum, "sides": sides, "barrier": None, "planted": False,
                               "plant_at": None, "kills": 0, "winner": None}
                continue

            gid = cur_game
            if gid is None:
                continue
            rs = rounds.get(gid)

            if t == "round-ended-freezetime":
                if rs is not None:
                    rs["barrier"] = t_env
                    # operator possession at barrier drop
                    for g in (e.get("seriesState") or {}).get("games", []) or []:
                        if g.get("id") != gid:
                            continue
                        for tm in g.get("teams", []) or []:
                            for p in tm.get("players", []) or []:
                                items = [it.get("id") for it in ((p.get("inventory") or {}).get("items") or [])]
                                if "operator" in items:
                                    buys.append({
                                        "game_id": gid, "round": rs["round"], "team_id": tm.get("id"),
                                        "side": rs["sides"].get(tm.get("id")), "player_id": p.get("id"),
                                        "player": p.get("name"),
                                        "agent": (p.get("character") or {}).get("name"),
                                    })
                continue
            if t == "player-completed-plantBomb":
                if rs is not None:
                    rs["planted"] = True
                    rs["plant_at"] = t_env
                continue
            if t == "team-won-round":
                if rs is not None:
                    rs["winner"] = e["actor"].get("id")
                continue
            if t == "game-ended-round":
                continue

            if t == "player-used-ability":
                a = e["actor"]
                st = a.get("state") or {}
                pos = (st.get("game") or {}).get("position")
                elapsed = None if rs is None or rs["barrier"] is None else round(t_env - rs["barrier"], 2)
                planted = bool(rs and rs["planted"])
                rec = {
                    "game_id": gid, "round": rs["round"] if rs else None,
                    "t": env["occurredAt"], "elapsed": elapsed,
                    "bucket": clock_bucket(elapsed, planted),
                    "player_id": a.get("id"), "player": st.get("name"),
                    "team_id": st.get("teamId"), "side": st.get("side"),
                    "ability": (e.get("target") or {}).get("id"),
                    "x": pos.get("x") if pos else None, "y": pos.get("y") if pos else None,
                    "view_x": None, "view_y": None, "pos_source": "grid",
                    "event_id": e.get("id"),
                }
                sup = supplements.get(e.get("id"))
                if sup:
                    frame, src = pick_supplement_frame(sup)
                    rec["quality"] = sup.get("quality")
                    rec["slot"] = sup.get("slot")
                    if frame and frame.get("position"):
                        rec["x"] = frame["position"].get("x")
                        rec["y"] = frame["position"].get("y")
                        rec["pos_source"] = src
                    if frame and frame.get("view"):
                        rec["view_x"] = frame["view"].get("x")
                        rec["view_y"] = frame["view"].get("y")
                else:
                    rec["quality"] = "no_supplement"
                casts.append(rec)
                continue

            if t == "player-killed-player":
                a = e["actor"]
                st = a.get("state") or {}
                tg = e.get("target") or {}
                tst = tg.get("state") or {}
                apos = (st.get("game") or {}).get("position") or {}
                vpos = (tst.get("game") or {}).get("position") or {}
                weapons = list(((a.get("stateDelta") or {}).get("game") or {}).get("weaponKills", {}).keys())
                elapsed = None if rs is None or rs["barrier"] is None else round(t_env - rs["barrier"], 2)
                planted = bool(rs and rs["planted"])
                opening = False
                if rs is not None:
                    opening = rs["kills"] == 0
                    rs["kills"] += 1
                kills.append({
                    "game_id": gid, "round": rs["round"] if rs else None,
                    "elapsed": elapsed, "bucket": clock_bucket(elapsed, planted),
                    "player_id": a.get("id"), "player": st.get("name"),
                    "team_id": st.get("teamId"), "side": st.get("side"),
                    "victim_id": tg.get("id"), "victim_team_id": tst.get("teamId"),
                    "weapon": weapons[0] if weapons else None,
                    "opening": opening,
                    "x": apos.get("x"), "y": apos.get("y"),
                    "vx": vpos.get("x"), "vy": vpos.get("y"),
                })
                continue

    for gid, rs in rounds.items():
        if rs.get("round") is not None:
            round_log.append({"game_id": gid, **rs})

    # apply caveats 1-3
    kept_games = {}
    for gid, gs in games.items():
        if gid in rolled_back:
            stats["dropped_rolled_back_games"] += 1
            continue
        row = meta.games.get((series_id, str(session), gid))
        if row is None:
            stats["dropped_games_not_in_meta"] += 1
            continue
        if row["session_valid"] != "True":
            stats["dropped_invalid_session_games"] += 1
            continue
        gs["map"] = gs["map"] or row["map"]
        gs["game_number"] = int(row["game_number"])
        gs["teams"] = {row["team1_id"]: row["team1_name"], row["team2_id"]: row["team2_name"]}
        kept_games[gid] = gs
        stats["kept_games"] += 1

    roster = meta.rosters
    def enrich(rec):
        r = roster.get((series_id, str(session), rec["game_id"]), {}).get(rec["player_id"])
        if r:
            if not rec.get("team_id"):
                rec["team_id"] = r[0]
            rec["agent"] = r[1]
        else:
            rec.setdefault("agent", None)

    out_casts = []
    for c in casts:
        if c["game_id"] in kept_games:
            enrich(c)
            c["map"] = kept_games[c["game_id"]]["map"]
            out_casts.append(c)
    out_kills = []
    for k in kills:
        if k["game_id"] in kept_games:
            enrich(k)
            k["map"] = kept_games[k["game_id"]]["map"]
            out_kills.append(k)
    out_buys = []
    for b in buys:
        if b["game_id"] in kept_games:
            b["map"] = kept_games[b["game_id"]]["map"]
            out_buys.append(b)
    out_rounds = []
    seen_rounds = set()
    for rr in round_log:
        if rr["game_id"] not in kept_games or rr.get("winner") is None:
            continue  # unfinished rounds (e.g. abandoned mid-round) are not counted
        key = (rr["game_id"], rr["round"])
        if key in seen_rounds:
            continue
        seen_rounds.add(key)
        out_rounds.append({"game_id": rr["game_id"], "round": rr["round"], "sides": rr["sides"],
                           "winner": rr.get("winner"), "planted": rr["planted"],
                           "map": kept_games[rr["game_id"]]["map"]})
    return {
        "series_id": series_id, "session": session,
        "games": kept_games, "casts": out_casts, "kills": out_kills, "operator_buys": out_buys, "rounds": out_rounds,
        "stats": dict(stats),
    }


def extract_series(root: Path, series_row: dict, meta: Meta) -> list[dict]:
    sid = series_row["series_id"]
    feed = root / "val" / f"events_{sid}_grid.jsonl.zst"
    if not feed.exists():
        return []
    sup = load_supplements(root / "val-ability-supplements" / f"{sid}.jsonl.zst")
    return [extract_session(sid, n, envs, meta, sup) for n, envs in iter_sessions(feed)]
