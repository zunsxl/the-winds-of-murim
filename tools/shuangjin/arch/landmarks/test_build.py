"""Test partial landmark builds with synthetic caches and placement tables in a temporary directory."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.shuangjin.arch.landmarks import build


class LandmarkCacheTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.built = []
        self.stage = root / "staging"
        changes = patch.multiple(build, CACHE=root / "cache", one=self.make_cache)
        changes.start()
        self.addCleanup(changes.stop)
        stage = patch.object(build.frame, "STAGE", self.stage)
        stage.start()
        self.addCleanup(stage.stop)
        pool = patch.object(build, "ProcessPoolExecutor")
        self.pool = pool.start()
        self.addCleanup(pool.stop)
        self.pool.return_value.__enter__.return_value.map.side_effect = map

    def make_cache(self, name):
        self.built.append(name)
        build.CACHE.mkdir(parents=True, exist_ok=True)
        tables = {key: [name] for key in ("landmarks", "doors_landmarks", "lights_landmarks", "effects_landmarks")}
        (build.CACHE / f"{name}.sjc").write_bytes(build.cache_data.dumps({"tables": tables, "rooms": name}))
        return name

    def test_partial_build_fills_missing_peers_then_reuses_complete_cache(self):
        build.main(["hall"])
        self.assertCountEqual(self.built, build.NAMES)
        tables = list((self.stage / "Placements").glob("*.json"))
        self.assertEqual(len(tables), 5)
        for path in tables:
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(data["lots" if path.stem == "rooms_landmarks" else "rows"], list(build.NAMES))
        self.built.clear()
        self.pool.reset_mock()
        build.main(["den"])
        self.assertEqual(self.built, ["den"])
        self.pool.assert_not_called()
        self.built.clear()
        (build.CACHE / "customs.sjc").unlink()
        build.main(["tower"])
        self.assertCountEqual(self.built, ["tower", "customs"])
        self.built.clear()
        build.main([])
        self.assertEqual(self.built, list(build.NAMES))

    def test_missing_result_cannot_publish_incomplete_tables(self):
        with patch.object(build, "one", return_value="no cache"), self.assertRaisesRegex(RuntimeError, "missing"):
            build.main(["hall"])
        self.assertFalse(self.stage.exists())


if __name__ == "__main__":
    unittest.main()
