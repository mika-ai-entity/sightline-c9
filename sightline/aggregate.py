"""Aggregate per-series extracts into team x map x side scouting summaries."""
from __future__ import annotations

from collections import Counter, defaultdict


def _r(v, n=1):
    return None if v is None else round(v, n)


class Aggregator:
    def __init__(self, team_names: dict[str, str]):
        self.team_names = team_names
        # key: (team_id, map, side)
        self.groups: dict[tuple, dict] = {}
        self.team_games: dict[str, set] = defaultdict(set)
        self.corpus = Counter()

    def _g(self, team_id, map_name, side):
        key = (team_id, map_name, side)
        if key not in self.groups:
            self.groups[key] = {
                "rounds": set(),
                "abilities": defaultdict(lambda: {"casts": 0, "buckets": Counter(), "players": Counter(), "points": []}),
                "weapon_kills": defaultdict(lambda: {"kills": 0, "opening": 0, "buckets": Counter(), "players": Counter(), "lines": []}),
                "operator_buys": {"rounds": set(), "players": Counter()},
            }
        return self.groups[key]

    def add(self, s: dict):
        games = s["games"]
        self.corpus["sessions"] += 1
        self.corpus["games"] += len(games)
        for k, v in s["stats"].items():
            if k != "kept_games":
                self.corpus[k] += v
        # rounds per team/map/side from casts+kills round ids is unreliable; count from round sides via events
        for gid, g in games.items():
            for tid in g.get("teams", {}):
                self.team_games[tid].add((s["series_id"], gid))
        for rr in s.get("rounds", []):
            for tid, side in (rr.get("sides") or {}).items():
                if side:
                    self._g(tid, rr["map"], side)["rounds"].add((rr["game_id"], rr["round"]))
        for c in s["casts"]:
            if not c.get("team_id") or not c.get("side"):
                continue
            g = self._g(c["team_id"], c["map"], c["side"])
            a = g["abilities"][c["ability"]]
            a["casts"] += 1
            a["buckets"][c["bucket"]] += 1
            a["players"][c.get("player") or c["player_id"]] += 1
            if c.get("x") is not None and c.get("y") is not None:
                a["points"].append([_r(c["x"]), _r(c["y"]), _r(c.get("view_x"), 3), _r(c.get("view_y"), 3),
                                    c["bucket"], c.get("agent")])
        for k in s["kills"]:
            if k.get("weapon") not in ("operator", "odin"):
                continue
            if not k.get("team_id") or not k.get("side"):
                continue
            g = self._g(k["team_id"], k["map"], k["side"])
            w = g["weapon_kills"][k["weapon"]]
            w["kills"] += 1
            w["opening"] += 1 if k.get("opening") else 0
            w["buckets"][k["bucket"]] += 1
            w["players"][k.get("player") or k["player_id"]] += 1
            if k.get("x") is not None and k.get("vx") is not None:
                w["lines"].append([_r(k["x"]), _r(k["y"]), _r(k["vx"]), _r(k["vy"]), k["bucket"],
                                   1 if k.get("opening") else 0, k.get("player")])
        for b in s["operator_buys"]:
            if not b.get("team_id") or not b.get("side"):
                continue
            g = self._g(b["team_id"], b["map"], b["side"])
            g["operator_buys"]["rounds"].add((b["game_id"], b["round"]))
            g["operator_buys"]["players"][b.get("player") or b["player_id"]] += 1

    def to_json(self) -> dict:
        teams: dict[str, dict] = {}
        for (tid, map_name, side), g in sorted(self.groups.items()):
            t = teams.setdefault(tid, {"team_id": tid, "name": self.team_names.get(tid, tid),
                                       "games": len(self.team_games.get(tid, ())), "maps": {}})
            m = t["maps"].setdefault(map_name, {})
            rounds = len(g["rounds"])
            m[side] = {
                "rounds_observed": rounds,
                "abilities": {
                    name: {
                        "casts": a["casts"],
                        "per_round": _r(a["casts"] / rounds, 2) if rounds else None,
                        "buckets": dict(a["buckets"]),
                        "players": dict(a["players"].most_common()),
                        "points": a["points"],
                    }
                    for name, a in sorted(g["abilities"].items(), key=lambda kv: -kv[1]["casts"])
                },
                "weapon_kills": {
                    name: {
                        "kills": w["kills"], "opening_kills": w["opening"],
                        "buckets": dict(w["buckets"]),
                        "players": dict(w["players"].most_common()),
                        "lines": w["lines"],
                    }
                    for name, w in g["weapon_kills"].items()
                },
                "operator_buys": {
                    "rounds": len(g["operator_buys"]["rounds"]),
                    "share_of_rounds": _r(len(g["operator_buys"]["rounds"]) / rounds, 3) if rounds else None,
                    "players": dict(g["operator_buys"]["players"].most_common()),
                },
            }
        return {"schema": "sightline-c9-aggregate-v1", "corpus": dict(self.corpus), "teams": teams}
