"""The inspection stamp follows the map and every imported asset it looked at. No Unreal launch."""
import contextlib
import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ENGINE = Path(__file__).resolve().parent
# unittest discovery puts this folder on the path, where tests.py hides the repository's `tests` namespace package.
with patch.object(sys, "path", [str(ENGINE.parents[2]), *(p for p in sys.path if Path(p).resolve() != ENGINE)]):
    from tests.playtest.hardened import provenance
sys.modules.pop("tests", None)  # discovery of the whole folder imports tests.py under this name
from tools.shuangjin.engine import capture, run  # noqa: E402

MESH = "Content/Shuangjin/Meshes/Houses/SM_House_D1_01.uasset"
SHELTER = "Content/Shuangjin/Textures/T_SJ_Shelter.uasset"


class InspectionStamp(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for name in (MESH, SHELTER, "Content/Maps/L_ShuangjinCrossings.umap", "Content/Shuangjin/Materials/MI_Stone.uasset"):
            self.write(name, b"first")
        changes = patch.multiple(run, ROOT=self.root, CITY_MAP=self.root / "Content/Maps/L_ShuangjinCrossings.umap",
                                 DETAIL_MAP=self.root / "Content/Maps/L_ShuangjinCrossings_Detail.umap",
                                 INSPECTED=self.root / "Saved/Crossings/inspected.txt")
        changes.start()
        self.addCleanup(changes.stop)
        run.INSPECTED.parent.mkdir(parents=True)

    def write(self, name, content):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return path

    def inspect(self, code=0, during=lambda: None):
        def launch(*args, **kwargs):
            during()
            return code

        with patch.object(run, "launch", side_effect=launch), patch.object(sys, "argv", ["run.py", "inspect"]), \
                contextlib.redirect_stdout(io.StringIO()):
            return run.main()

    def test_a_changed_mesh_or_material_needs_a_new_inspection(self):
        self.assertFalse(run.map_is_inspected())
        self.assertEqual(self.inspect(), 0)
        self.assertTrue(run.map_is_inspected())
        for name in (MESH, "Content/Shuangjin/Materials/MI_Stone.uasset", "Content/Maps/L_ShuangjinCrossings.umap"):
            with self.subTest(name):
                self.write(name, b"second")
                self.assertFalse(run.map_is_inspected())
                self.write(name, b"first")
                self.assertTrue(run.map_is_inspected())
        added = self.write("Content/Shuangjin/Meshes/Houses/SM_New.uasset", b"x")
        self.assertFalse(run.map_is_inspected())
        added.unlink()

    def test_the_shelter_bake_that_follows_keeps_the_stamp(self):
        self.inspect()
        self.write(SHELTER, b"baked again")
        self.assertTrue(run.map_is_inspected())

    def test_the_detail_sublevel_is_tracked_by_the_inspection_stamp(self):
        detail = self.write("Content/Maps/L_ShuangjinCrossings_Detail.umap", b"v1")
        self.assertEqual(self.inspect(), 0)
        self.assertTrue(run.map_is_inspected())
        detail.write_bytes(b"v2")
        self.assertFalse(run.map_is_inspected())
        detail.write_bytes(b"v1")
        self.assertTrue(run.map_is_inspected())

    def test_the_runtime_runoff_packages_are_part_of_the_inspection(self):
        paths = [self.write("Content/VFX/Crossings/" + name + ".uasset", b"first")
                 for name in ("NS_CrossingsBankRunoff", "M_CityBankRunoff")]
        self.assertEqual(self.inspect(), 0)
        for path in paths:
            path.write_bytes(b"new")
            self.assertFalse(run.map_is_inspected())
            path.write_bytes(b"first")
            self.assertTrue(run.map_is_inspected())

    def test_a_failed_inspection_or_the_old_map_only_stamp_is_not_enough(self):
        run.INSPECTED.write_text(run.map_digest() + "\n")
        self.assertFalse(run.map_is_inspected())
        self.assertNotEqual(self.inspect(code=1), 0)
        self.assertFalse(run.map_is_inspected())
        for text in ("", "{", "[]", json.dumps({"mapSha256": run.map_digest()})):
            run.INSPECTED.write_text(text)
            self.assertFalse(run.map_is_inspected())

    def test_the_game_never_starts_on_modules_that_do_not_match_the_source(self):
        """Every capture and measurement goes through this one door. Import and inspection may still run."""
        from tools.shuangjin.engine import air_pass, capture, motion_pass, presets, weather_pass
        for module in (air_pass.capture, capture, motion_pass.capture, presets, weather_pass.capture):
            self.assertEqual(module.launch.__code__.co_filename, run.launch.__code__.co_filename)
        with patch.object(run, "run_editor", return_value=0) as editor, patch.object(run, "strip_editor_litter"), \
                patch.object(run, "LOGS", self.root / "logs"), contextlib.redirect_stdout(io.StringIO()) as out:
            with patch.object(run, "stale", return_value="Source changed") as check:
                self.assertNotEqual(run.launch(["/Game/Maps/M", "-game"], "x.log", {}), 0)
                editor.assert_not_called()
                self.assertIn("refusing to start the game: Source changed", out.getvalue())
                check.assert_called_once_with(self.root)
                self.assertEqual(run.launch([run.TEMPLATE, "-ExecutePythonScript=x"], "x.log", {}), 0)
            with patch.object(run, "stale", return_value=""):
                self.assertEqual(run.launch(["/Game/Maps/M", "-game"], "x.log", {}), 0)
        self.assertEqual(editor.call_count, 2)

    def test_assets_that_change_while_the_editor_looks_are_not_stamped(self):
        code = self.inspect(during=lambda: self.write(MESH, b"swapped"))
        self.assertNotEqual(code, 0)
        self.assertFalse(run.map_is_inspected())


class AssetHashCacheTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def write(self, rel: str, content: bytes) -> Path:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return path

    def test_stat_cache_hits_and_matches_uncached_digests_bit_for_bit(self):
        city = self.write("Content/Maps/L_ShuangjinCrossings.umap", b"M" * 4096)
        detail = self.write("Content/Maps/L_ShuangjinCrossings_Detail.umap", b"D" * 2048)
        mesh = self.write(MESH, b"A" * 3072)
        vfx = self.write("Content/VFX/Crossings/NS_Rain.uasset", b"V" * 2048)
        atmo = self.write("Content/Data/Crossings/Atmosphere.json", b'{"sun":1}\n')
        self.write("TheWindsOfMurim.uproject", b'{"FileVersion":3}\n')
        self.write("Config/DefaultEngine.ini", b"[Engine]\nKey=1\n")

        expected_assets_map = {
            MESH: hashlib.sha256(mesh.read_bytes()).hexdigest(),
            "Content/VFX/Crossings/NS_Rain.uasset": hashlib.sha256(vfx.read_bytes()).hexdigest(),
            "Content/Maps/L_ShuangjinCrossings_Detail.umap": hashlib.sha256(detail.read_bytes()).hexdigest(),
        }
        expected_assets = hashlib.sha256(json.dumps(expected_assets_map, sort_keys=True).encode()).hexdigest()
        expected_map = hashlib.sha256(city.read_bytes()).hexdigest()

        with patch.multiple(run, ROOT=self.root, CITY_MAP=city, DETAIL_MAP=detail), \
                patch.object(capture, "ROOT", self.root):
            first_assets = run.assets_digest()
            first_map = run.map_digest()
            first_city = capture.city_inputs()
            self.assertEqual(first_assets, expected_assets)
            self.assertEqual(first_map, expected_map)
            self.assertEqual(first_city["mapSha256"], expected_map)
            self.assertEqual(first_city["atmosphereSha256"], hashlib.sha256(atmo.read_bytes()).hexdigest())

            cache_file = self.root / run.ASSET_HASH_CACHE
            cache_data = json.loads(cache_file.read_text(encoding="utf-8"))
            self.assertEqual(cache_data["schemaVersion"], run.ASSET_HASH_CACHE_SCHEMA)
            self.assertIn(MESH, cache_data["entries"])
            self.assertEqual(len(cache_data["entries"][MESH]), 4)
            self.assertNotIn("Content/Data/Crossings/Atmosphere.json", cache_data["entries"])

            with patch.object(run.hashlib, "file_digest", side_effect=AssertionError("expected cache hit")):
                self.assertEqual(run.assets_digest(), expected_assets)
                self.assertEqual(run.map_digest(), expected_map)
            # Small files (< 1024 B) still read directly, while large files hit the cache.
            orig_digest = hashlib.file_digest
            read_files: list[str] = []

            def spy_digest(stream, algo):
                read_files.append(Path(stream.name).relative_to(self.root).as_posix())
                return orig_digest(stream, algo)

            with patch.object(run.hashlib, "file_digest", side_effect=spy_digest):
                second_city = capture.city_inputs()
            self.assertEqual(second_city, first_city)
            self.assertEqual(read_files, ["Content/Data/Crossings/Atmosphere.json"])

    def test_stat_cache_invalidates_on_size_or_mtime_change_and_handles_errors(self):
        asset = self.write(MESH, b"1" * 2048)
        cache_file = self.root / run.ASSET_HASH_CACHE
        h1 = run.cached_file_sha256(self.root, [asset], cache_file)[MESH]
        self.assertEqual(h1, hashlib.sha256(b"1" * 2048).hexdigest())
        st1 = asset.stat()

        # Different size even with forced identical mtime_ns must miss the cache.
        asset.write_bytes(b"1" * 2050)
        os.utime(asset, ns=(st1.st_atime_ns, st1.st_mtime_ns))
        h2 = run.cached_file_sha256(self.root, [asset], cache_file)[MESH]
        self.assertEqual(h2, hashlib.sha256(b"1" * 2050).hexdigest())

        # Same size with changed mtime_ns must miss the cache.
        asset.write_bytes(b"2" * 2050)
        os.utime(asset, ns=(st1.st_atime_ns, st1.st_mtime_ns + 5_000_000))
        h3 = run.cached_file_sha256(self.root, [asset], cache_file)[MESH]
        self.assertEqual(h3, hashlib.sha256(b"2" * 2050).hexdigest())

        # Same size and identical mtime_ns with a different ctime_ns (metadata replacement) must miss.
        cache_data = json.loads(cache_file.read_text(encoding="utf-8"))
        cache_data["entries"][MESH][2] -= 1
        cache_file.write_text(json.dumps(cache_data), encoding="utf-8")
        asset.write_bytes(b"3" * 2050)
        os.utime(asset, ns=(st1.st_atime_ns, st1.st_mtime_ns + 5_000_000))
        h4 = run.cached_file_sha256(self.root, [asset], cache_file)[MESH]
        self.assertEqual(h4, hashlib.sha256(b"3" * 2050).hexdigest())

        # Corrupt cache recovers cleanly.
        cache_file.write_text("{broken", encoding="utf-8")
        self.assertEqual(run.cached_file_sha256(self.root, [asset], cache_file)[MESH], h4)

        # Unwritable cache path (a directory) is ignored cleanly without failing hashing.
        blocked = self.root / "unwritable_cache"
        blocked.mkdir()
        self.assertEqual(run.cached_file_sha256(self.root, [asset], blocked)[MESH], h4)

    def test_small_files_and_lfs_pointers_never_skip_direct_reads(self):
        asset = self.write(MESH, b"X" * 2048)
        city = self.write("Content/Maps/L_ShuangjinCrossings.umap", b"M" * 2048)
        self.write("TheWindsOfMurim.uproject", b"{}\n")
        cache_file = self.root / run.ASSET_HASH_CACHE
        run.cached_file_sha256(self.root, [asset], cache_file)

        # Replace cached asset with a small Git LFS pointer.
        asset.write_bytes(b"version https://git-lfs.github.com/spec/v1\noid sha256:00\nsize 2048\n")
        with patch.multiple(run, ROOT=self.root, CITY_MAP=city, DETAIL_MAP=self.root / "none.umap"), \
                patch.object(capture, "ROOT", self.root):
            # assets_digest succeeds without caching the LFS pointer, and city_inputs still rejects it.
            self.assertTrue(run.assets_digest())
            with self.assertRaisesRegex(ValueError, "unresolved Git LFS pointer"):
                capture.city_inputs()

        # Small non-LFS file edited with same size & forced identical mtime_ns still reads bytes directly.
        small = self.write("Content/Data/Crossings/Small.json", b'{"a":1}')
        h_a = run.cached_file_sha256(self.root, [small], cache_file)["Content/Data/Crossings/Small.json"]
        st = small.stat()
        small.write_bytes(b'{"a":2}')
        os.utime(small, ns=(st.st_atime_ns, st.st_mtime_ns))
        h_b = run.cached_file_sha256(self.root, [small], cache_file)["Content/Data/Crossings/Small.json"]
        self.assertNotEqual(h_a, h_b)

    def test_the_detail_sublevel_is_part_of_the_city_inputs_and_of_their_provenance_mirror(self):
        self.write("Content/Maps/L_ShuangjinCrossings.umap", b"M" * 2048)
        self.write("TheWindsOfMurim.uproject", b"{}\n")
        self.write("Config/DefaultEngine.ini", b"[Engine]\nKey=1\n")
        detail = self.root / "Content/Maps/L_ShuangjinCrossings_Detail.umap"
        with patch.object(capture, "ROOT", self.root):
            seen = []
            for content in (None, b"D" * 2048, b"E" * 2049):
                if content:
                    detail.write_bytes(content)
                facts = capture.city_inputs()
                self.assertEqual(facts, provenance.compute_content_digests(self.root))
                seen.append(facts)
            self.assertEqual(len({facts["cityInputsSha256"] for facts in seen}), 3)
            self.assertEqual(len({facts["mapSha256"] for facts in seen}), 1)
            detail.write_bytes(b"version https://git-lfs.github.com/spec/v1\noid sha256:00\nsize 2048\n")
            with self.assertRaisesRegex(ValueError, "unresolved Git LFS pointer: .*_Detail.umap"):
                capture.city_inputs()
            self.assertIsNone(provenance.compute_content_digests(self.root))


class CapturePrependScriptTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.view = "SJ-01-landing"
        self.hook_out = self.root / "hook"
        self.hook_out.mkdir()

    def _run_capture(self, prepend_scripts=()):
        launched: list[list[str]] = []

        def fake_launch(args, log_name, env, success=""):
            launched.append(args)
            log_path = self.root / "Saved/Crossings/logs" / log_name
            log_path.parent.mkdir(parents=True, exist_ok=True)
            log_path.write_text(f"Load map complete {capture.MAP}\n{success}\n", encoding="utf-8")
            shot = self.hook_out / capture.shot_name(self.view, "dawn", "epic")
            shot.write_bytes(b"png")
            shot.with_suffix(".meta.json").write_text(json.dumps({"overrides": {}, "cameraPose": {}}), encoding="utf-8")
            if prepend_scripts:
                (self.hook_out / "XC-walk-01-title.png").write_bytes(b"walk-png")
            return 0

        with patch.multiple(capture, ROOT=self.root, HOOK_OUT=self.hook_out, SHOTS=self.root / "shots",
                            launch=fake_launch, build_facts=lambda: {"commit": "a" * 40},
                            check_diagnostics=lambda *a, **k: None, sheet=lambda *a, **k: None), \
                patch("recover.check_still", return_value=None), \
                contextlib.redirect_stdout(io.StringIO()):
            code = capture.capture([self.view], ["dawn"], "epic", [], prepend_scripts=prepend_scripts)
        return code, launched

    def test_prepend_script_uses_playtest_batch_and_leaves_prepended_outputs_untouched(self):
        walk_script = "Saved/Crossings/scripts/verification_walk.json"
        code, launched = self._run_capture(prepend_scripts=[walk_script])
        self.assertEqual(code, 0)
        self.assertEqual(len(launched), 1)
        self.assertIn("-PlaytestBatch=Saved/Crossings/scripts/batch.json", launched[0])
        batch = json.loads((self.root / "Saved/Crossings/scripts/batch.json").read_text(encoding="utf-8"))
        self.assertEqual(batch, {"schemaVersion": 1, "scripts": [walk_script, "Saved/Crossings/scripts/run_0.json"]})
        self.assertTrue((self.root / "shots/epic" / f"{self.view}__dawn.png").is_file())
        self.assertTrue((self.hook_out / "XC-walk-01-title.png").is_file())

    def test_omitted_prepend_script_keeps_single_playtest_script_mode(self):
        code, launched = self._run_capture()
        self.assertEqual(code, 0)
        self.assertIn("-PlaytestScript=Saved/Crossings/scripts/run_0.json", launched[0])
        self.assertIn("-RenderOffscreen", launched[0])
        self.assertIn("-MurimNoCursorWarp", launched[0])
        self.assertIn("-nosplash", launched[0])
        self.assertFalse((self.root / "Saved/Crossings/scripts/batch.json").exists())

    def test_cli_prepend_script_forwarding_and_resume_guard(self):
        with patch.object(capture, "map_is_inspected", return_value=True), \
                patch.object(capture, "capture", return_value=0) as mock_cap:
            with patch.object(sys, "argv", ["capture.py", "--views", self.view, "--conditions", "dawn",
                                            "--preset", "epic", "--prepend-script", "Saved/Crossings/scripts/walk.json"]):
                self.assertEqual(capture.main(), 0)
            self.assertEqual(mock_cap.call_args.kwargs, {"prepend_scripts": ["Saved/Crossings/scripts/walk.json"]})

            mock_cap.reset_mock()
            with patch.object(sys, "argv", ["capture.py", "--views", self.view, "--conditions", "dawn", "--preset", "epic"]):
                self.assertEqual(capture.main(), 0)
            self.assertEqual(mock_cap.call_args.kwargs, {})

        with patch.object(sys, "argv", ["capture.py", "--resume", "--prepend-script", "Saved/Crossings/scripts/walk.json"]), \
                contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            capture.arguments()


if __name__ == "__main__":
    unittest.main()
