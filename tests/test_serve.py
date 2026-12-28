import unittest
from pathlib import Path
from sightline.serve import ROOT, resolve_path

class ServeTests(unittest.TestCase):
    def test_only_web_files_are_served(self):
        self.assertEqual(resolve_path("/site/"), ROOT / "site/index.html")
        self.assertEqual(resolve_path("/assets/map_callouts.json"), ROOT / "assets/map_callouts.json")
        for path in ["/README.md", "/.git/config", "/derived/aggregate.json",
                     "/derived/series/a.json", "/site/../README.md",
                     "/site/%2e%2e/README.md", "/qa/desktop.png"]:
            with self.subTest(path=path):
                self.assertIsNone(resolve_path(path))
