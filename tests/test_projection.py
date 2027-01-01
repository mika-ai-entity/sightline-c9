"""Offline unit tests for minimap projection (synthetic transforms, mocked HTTP)."""
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from sightline import projection
from sightline.projection import MAPS_URL, load_map_transforms, world_to_uv


def _fake_response(payload):
    resp = mock.MagicMock()
    resp.__enter__.return_value = io.BytesIO(json.dumps(payload).encode("utf-8"))
    resp.__exit__.return_value = False
    return resp


class WorldToUvTests(unittest.TestCase):
    def test_axes_are_swapped(self):
        t = {"xMultiplier": 2.0, "yMultiplier": 3.0, "xScalarToAdd": 0.25, "yScalarToAdd": 0.5}
        u, v = world_to_uv(10.0, 100.0, t)
        # u comes from y, v comes from x
        self.assertAlmostEqual(u, 100.0 * 2.0 + 0.25)
        self.assertAlmostEqual(v, 10.0 * 3.0 + 0.5)
        self.assertNotAlmostEqual(u, 10.0 * 2.0 + 0.25)

    def test_swapping_inputs_changes_output(self):
        t = {"xMultiplier": 2.0, "yMultiplier": 3.0, "xScalarToAdd": 0.25, "yScalarToAdd": 0.5}
        self.assertNotEqual(world_to_uv(10.0, 100.0, t), world_to_uv(100.0, 10.0, t))

    def test_negative_multipliers(self):
        t = {"xMultiplier": -0.0001, "yMultiplier": 0.0002, "xScalarToAdd": 0.3, "yScalarToAdd": 0.7}
        u, v = world_to_uv(1500.0, -2500.0, t)
        self.assertAlmostEqual(u, -2500.0 * -0.0001 + 0.3)  # 0.55
        self.assertAlmostEqual(v, 1500.0 * 0.0002 + 0.7)    # 1.0
        t2 = {"xMultiplier": 0.0004, "yMultiplier": -0.0003, "xScalarToAdd": -0.1, "yScalarToAdd": 0.9}
        u2, v2 = world_to_uv(-1000.0, 2000.0, t2)
        self.assertAlmostEqual(u2, 2000.0 * 0.0004 - 0.1)   # 0.7
        self.assertAlmostEqual(v2, -1000.0 * -0.0003 + 0.9)  # 1.2


class LoadMapTransformsTests(unittest.TestCase):
    PAYLOAD = {"data": [
        {"displayName": "Haven", "xMultiplier": 7.5e-05, "yMultiplier": -7.5e-05,
         "xScalarToAdd": 1.09, "yScalarToAdd": 0.642, "displayIcon": "https://example.invalid/haven.png"},
        {"displayName": "ASCENT", "xMultiplier": 7e-05, "yMultiplier": -7e-05,
         "xScalarToAdd": 0.813, "yScalarToAdd": 0.5},
        {"displayName": "The Range", "xMultiplier": 0, "yMultiplier": 0,
         "xScalarToAdd": 0, "yScalarToAdd": 0},
        {"displayName": "Lobby"},
    ]}

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.cache = Path(self._tmp.name) / "nested" / "maps.json"

    def test_download_lowercases_skips_and_writes_cache(self):
        with mock.patch.object(projection.urllib.request, "urlopen",
                               return_value=_fake_response(self.PAYLOAD)) as urlopen:
            maps = load_map_transforms(self.cache)
        urlopen.assert_called_once()
        self.assertEqual(urlopen.call_args.args[0], MAPS_URL)
        self.assertEqual(set(maps), {"haven", "ascent"})
        self.assertEqual(maps["haven"], {
            "xMultiplier": 7.5e-05, "yMultiplier": -7.5e-05,
            "xScalarToAdd": 1.09, "yScalarToAdd": 0.642,
            "displayIcon": "https://example.invalid/haven.png",
        })
        self.assertIsNone(maps["ascent"]["displayIcon"])
        self.assertTrue(self.cache.exists())
        self.assertEqual(json.loads(self.cache.read_text(encoding="utf-8")), maps)

    def test_existing_cache_is_reused_without_network(self):
        cached = {"split": {"xMultiplier": 7.8e-05, "yMultiplier": -7.8e-05,
                            "xScalarToAdd": 0.842, "yScalarToAdd": 0.697, "displayIcon": None}}
        self.cache.parent.mkdir(parents=True)
        self.cache.write_text(json.dumps(cached), encoding="utf-8")
        with mock.patch.object(projection.urllib.request, "urlopen",
                               side_effect=AssertionError("network must not be used")) as urlopen:
            maps = load_map_transforms(self.cache)
        urlopen.assert_not_called()
        self.assertEqual(maps, cached)

    def test_second_call_uses_cache_written_by_first(self):
        with mock.patch.object(projection.urllib.request, "urlopen",
                               return_value=_fake_response(self.PAYLOAD)) as urlopen:
            first = load_map_transforms(self.cache)
            second = load_map_transforms(self.cache)
        self.assertEqual(urlopen.call_count, 1)
        self.assertEqual(first, second)


if __name__ == "__main__":
    unittest.main()
