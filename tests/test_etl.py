"""Unit tests for caveat handling and round-clock buckets (synthetic records, no GRID data)."""
import unittest

from sightline.aggregate import Aggregator
from sightline.etl import clock_bucket, pick_supplement_frame


class BucketTests(unittest.TestCase):
    def test_buckets(self):
        self.assertEqual(clock_bucket(None, False), "buy")
        self.assertEqual(clock_bucket(-3, False), "buy")
        self.assertEqual(clock_bucket(0, False), "0-20")
        self.assertEqual(clock_bucket(19.9, False), "0-20")
        self.assertEqual(clock_bucket(20, False), "20-40")
        self.assertEqual(clock_bucket(45, False), "40-60")
        self.assertEqual(clock_bucket(75, False), "60+")
        self.assertEqual(clock_bucket(75, True), "post-plant")
        self.assertEqual(clock_bucket(-1, True), "buy")


class SupplementTests(unittest.TestCase):
    def test_gap_exceeded_uses_nearest_frame_not_interpolated(self):
        rec = {
            "quality": "gap_exceeded",
            "frame_before": {"offset_ms": -120, "position": {"x": 1, "y": 1}},
            "frame_after": {"offset_ms": 4000, "position": {"x": 9, "y": 9}},
            "interpolated": {"position": {"x": 5, "y": 5}},
        }
        frame, src = pick_supplement_frame(rec)
        self.assertEqual(src, "nearest_frame")
        self.assertEqual(frame["position"], {"x": 1, "y": 1})

    def test_ok_uses_interpolated(self):
        rec = {"quality": "ok", "interpolated": {"position": {"x": 5, "y": 5}},
               "frame_before": {"offset_ms": -10, "position": {"x": 1, "y": 1}}}
        frame, src = pick_supplement_frame(rec)
        self.assertEqual(src, "interpolated")
        self.assertEqual(frame["position"]["x"], 5)

    def test_missing_both(self):
        frame, src = pick_supplement_frame({"quality": "missing_both", "interpolated": None})
        self.assertIsNone(frame)
        self.assertEqual(src, "none")


class AggregateTests(unittest.TestCase):
    def test_rounds_counted_per_team_and_side_by_team_id(self):
        agg = Aggregator({"1": "Alpha", "2": "Beta"})
        s = {
            "series_id": "s", "session": 1, "stats": {"kept_games": 1},
            "games": {"g": {"map": "haven", "teams": {"1": "Same Name", "2": "Same Name"}}},
            "rounds": [
                {"game_id": "g", "round": 1, "sides": {"1": "attacker", "2": "defender"}, "winner": "1", "planted": False, "map": "haven"},
                {"game_id": "g", "round": 2, "sides": {"1": "attacker", "2": "defender"}, "winner": "2", "planted": True, "map": "haven"},
            ],
            "casts": [{"game_id": "g", "round": 1, "team_id": "1", "side": "attacker", "map": "haven",
                       "ability": "trapwire", "bucket": "buy", "player": "p", "player_id": "p",
                       "x": 10.0, "y": 20.0, "view_x": 1.0, "view_y": 0.0, "agent": "cypher"}],
            "kills": [{"game_id": "g", "round": 2, "team_id": "2", "side": "defender", "map": "haven",
                       "weapon": "operator", "bucket": "0-20", "opening": True, "player": "q", "player_id": "q",
                       "x": 1, "y": 2, "vx": 3, "vy": 4}],
            "operator_buys": [{"game_id": "g", "round": 2, "team_id": "2", "side": "defender", "map": "haven",
                               "player": "q", "player_id": "q"}],
        }
        agg.add(s)
        out = agg.to_json()
        self.assertEqual(set(out["teams"]), {"1", "2"})
        a = out["teams"]["1"]["maps"]["haven"]["attacker"]
        self.assertEqual(a["rounds_observed"], 2)
        self.assertEqual(a["abilities"]["trapwire"]["casts"], 1)
        self.assertEqual(a["abilities"]["trapwire"]["per_round"], 0.5)
        b = out["teams"]["2"]["maps"]["haven"]["defender"]
        self.assertEqual(b["weapon_kills"]["operator"]["opening_kills"], 1)
        self.assertEqual(b["operator_buys"]["rounds"], 1)
        self.assertEqual(b["operator_buys"]["share_of_rounds"], 0.5)


if __name__ == "__main__":
    unittest.main()


class RealDataTests(unittest.TestCase):
    """Integration checks against the local GRID starter data, skipped when it is absent."""

    @classmethod
    def setUpClass(cls):
        import os
        from pathlib import Path
        root = Path(os.environ.get("STL_DATA_DIR", "../stl-hackathon-2026-grid-starter"))
        if not (root / "val" / "series.csv").exists():
            raise unittest.SkipTest("STL_DATA_DIR not available")
        cls.root = root

    def test_rolled_back_game_is_dropped_and_rounds_match_scores(self):
        import csv
        from sightline.etl import extract_series, load_meta
        meta = load_meta(self.root)
        sessions = extract_series(self.root, {"series_id": "2748744"}, meta)
        self.assertEqual(len(sessions), 1)
        s = sessions[0]
        self.assertEqual(s["stats"].get("dropped_rolled_back_games"), 1)
        scores = {}
        with open(self.root / "meta" / "games.csv", newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r["title"] == "val" and r["series_id"] == "2748744":
                    scores[r["game_id"]] = int(r["team1_score"]) + int(r["team2_score"])
        counted = {}
        for rr in s["rounds"]:
            counted[rr["game_id"]] = counted.get(rr["game_id"], 0) + 1
        self.assertEqual(set(s["games"]), set(scores))
        for gid, n in scores.items():
            self.assertEqual(counted.get(gid), n)
        self.assertTrue(all(c["game_id"] in s["games"] for c in s["casts"]))

    def test_two_session_file_is_split(self):
        from sightline.etl import extract_series, iter_sessions, load_meta
        feed = self.root / "val" / "events_2855006_grid.jsonl.zst"
        if not feed.exists():
            self.skipTest("series missing")
        self.assertEqual([n for n, _ in iter_sessions(feed)], [1, 2])
        meta = load_meta(self.root)
        sessions = extract_series(self.root, {"series_id": "2855006"}, meta)
        self.assertEqual([s["session"] for s in sessions], [1, 2])
