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
_saved_tests_module = sys.modules.pop("tests", None)
with patch.object(sys, "path", [str(ENGINE.parents[2]), *(p for p in sys.path if Path(p).resolve() != ENGINE)]):
    from tests.playtest.hardened import provenance
sys.modules.pop("tests", None)  # discovery of the whole folder imports tests.py under this name
if _saved_tests_module is not None:
    sys.modules["tests"] = _saved_tests_module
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
            self.assertEqual(Path(module.launch.__code__.co_filename).resolve(), Path(run.launch.__code__.co_filename).resolve())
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
            passes = 1 + len(prepend_scripts)
            log_path.write_text(f"Load map complete {capture.MAP}\n" + f"{success}\n" * passes, encoding="utf-8")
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


class CaptureRunIdExtraPlanAndBatchTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.hook_out = self.root / "hook"
        self.hook_out.mkdir()
        self.run_id = "0123456789abcdef0123456789abcdef"

    def _write_raw_still(self, view: str, condition: str, preset: str = "epic", meta: dict | None = None) -> None:
        shot = self.hook_out / capture.shot_name(view, condition, preset)
        shot.write_bytes(b"png")
        payload = {"overrides": {}, "cameraPose": {}} if meta is None else meta
        shot.with_suffix(".meta.json").write_text(json.dumps(payload), encoding="utf-8")

    def test_run_id_validation_and_forwarding_to_launch_and_check_still(self):
        launched: list[list[str]] = []
        checked: list[dict] = []

        def fake_launch(args, log_name, env, success=""):
            launched.append(args)
            log_path = self.root / "Saved/Crossings/logs" / log_name
            log_path.parent.mkdir(parents=True, exist_ok=True)
            log_path.write_text(f"Load map complete {capture.MAP}\n{success}\n", encoding="utf-8")
            self._write_raw_still("SJ-01-arch", "noon")
            return 0

        def fake_check_still(taken, game, check_id, view, condition, label, width, height, *, editor_run=None):
            checked.append({"check_id": check_id, "view": view, "condition": condition, "editor_run": editor_run})

        with patch.multiple(capture, ROOT=self.root, HOOK_OUT=self.hook_out, SHOTS=self.root / "shots",
                            launch=fake_launch, build_facts=lambda: {"commit": "a" * 40},
                            check_diagnostics=lambda *a, **k: None, sheet=lambda *a, **k: None), \
                patch("recover.check_still", side_effect=fake_check_still), \
                contextlib.redirect_stdout(io.StringIO()):
            code = capture.capture(["SJ-01-arch"], ["noon"], "epic", [], run_id=self.run_id)

        self.assertEqual(code, 0)
        self.assertIn(f"-PlaytestRunId={self.run_id}", launched[0])
        self.assertEqual(checked, [{"check_id": "XC-run-0", "view": "SJ-01-arch", "condition": "noon", "editor_run": self.run_id}])

        with self.assertRaisesRegex(ValueError, "32 lowercase hex"):
            capture.capture(["SJ-01-arch"], ["noon"], "epic", [], run_id="BAD")

        for bad_id in ("short", "A" * 32, "g" * 32, "0" * 31, "0" * 33):
            with self.subTest(bad_id=bad_id), \
                    patch.object(sys, "argv", ["capture.py", "--run-id", bad_id]), \
                    contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                capture.arguments()

        with patch.object(capture, "map_is_inspected", return_value=True), \
                patch.object(capture, "capture", return_value=0) as mock_cap, \
                patch.object(sys, "argv", ["capture.py", "--views", "SJ-01-arch", "--conditions", "noon",
                                           "--preset", "epic", "--run-id", self.run_id]):
            self.assertEqual(capture.main(), 0)
        self.assertEqual(mock_cap.call_args.kwargs, {"run_id": self.run_id})

    def test_extra_plan_single_batch_deduplication_and_promotion(self):
        # Stale raw file for an extra-plan pair must be cleaned before launch.
        stale_raw = self.hook_out / capture.shot_name("tower", "night", "epic")
        stale_raw.write_bytes(b"stale")
        stale_raw.with_suffix(".meta.json").write_text("{}", encoding="utf-8")

        launched: list[list[str]] = []
        cleaned_before_launch: list[bool] = []
        checked: list[tuple[str, str, str, str]] = []

        def fake_launch(args, log_name, env, success=""):
            launched.append(args)
            cleaned_before_launch.append(not stale_raw.exists() and not stale_raw.with_suffix(".meta.json").exists())
            batch = json.loads((self.root / "Saved/Crossings/scripts/batch.json").read_text(encoding="utf-8"))
            log_path = self.root / "Saved/Crossings/logs" / log_name
            log_path.parent.mkdir(parents=True, exist_ok=True)
            log_path.write_text(f"Load map complete {capture.MAP}\n" + f"{success}\n" * len(batch["scripts"]), encoding="utf-8")
            for view, cond in (
                ("overview-north", "noon"),
                ("SJ-01-arch", "noon"),
                ("tower", "noon"),
                ("overview-north", "night"),
                ("tower", "night"),
            ):
                self._write_raw_still(view, cond)
            return 0

        def fake_check_still(taken, game, check_id, view, condition, label, width, height, *, editor_run=None):
            checked.append((check_id, view, condition, editor_run))

        extra_plan = [
            # overview-north__noon duplicates primary and must NOT be scheduled twice;
            # tower__noon is new, and both views at night are new.
            {"views": ["overview-north", "tower"], "conditions": ["noon", "night"]},
            # Complete duplicate of already-scheduled pairs produces zero extra scripts.
            {"views": ["SJ-01-arch"], "conditions": ["noon"]},
        ]
        with patch.multiple(capture, ROOT=self.root, HOOK_OUT=self.hook_out, SHOTS=self.root / "shots",
                            launch=fake_launch, build_facts=lambda: {"commit": "a" * 40},
                            check_diagnostics=lambda *a, **k: None, sheet=lambda *a, **k: None), \
                patch("recover.check_still", side_effect=fake_check_still), \
                contextlib.redirect_stdout(io.StringIO()):
            code = capture.capture(
                ["overview-north", "SJ-01-arch"], ["noon"], "epic", [],
                extra_plan=extra_plan, run_id=self.run_id,
            )

        self.assertEqual(code, 0)
        self.assertEqual(cleaned_before_launch, [True])
        self.assertEqual(len(launched), 1)
        self.assertIn("-PlaytestBatch=Saved/Crossings/scripts/batch.json", launched[0])
        batch = json.loads((self.root / "Saved/Crossings/scripts/batch.json").read_text(encoding="utf-8"))
        self.assertEqual(
            batch["scripts"],
            [
                "Saved/Crossings/scripts/run_0.json",
                "Saved/Crossings/scripts/run_1.json",
                "Saved/Crossings/scripts/run_2.json",
            ],
        )
        run0 = json.loads((self.root / "Saved/Crossings/scripts/run_0.json").read_text(encoding="utf-8"))
        run1 = json.loads((self.root / "Saved/Crossings/scripts/run_1.json").read_text(encoding="utf-8"))
        run2 = json.loads((self.root / "Saved/Crossings/scripts/run_2.json").read_text(encoding="utf-8"))
        self.assertEqual(run0["evidence"], ["XC-epic-overview-north__noon.png", "XC-epic-SJ-01-arch__noon.png"])
        self.assertEqual(run1["evidence"], ["XC-epic-tower__noon.png"])
        self.assertEqual(run2["evidence"], ["XC-epic-overview-north__night.png", "XC-epic-tower__night.png"])
        self.assertEqual(
            checked,
            [
                ("XC-run-0", "overview-north", "noon", self.run_id),
                ("XC-run-0", "SJ-01-arch", "noon", self.run_id),
                ("XC-run-1", "tower", "noon", self.run_id),
                ("XC-run-2", "overview-north", "night", self.run_id),
                ("XC-run-2", "tower", "night", self.run_id),
            ],
        )
        for view, cond in (
            ("overview-north", "noon"), ("SJ-01-arch", "noon"),
            ("tower", "noon"), ("overview-north", "night"), ("tower", "night"),
        ):
            self.assertTrue((self.root / "shots/epic" / f"{view}__{cond}.png").is_file())
            self.assertTrue((self.root / "shots/epic" / f"{view}__{cond}.json").is_file())

    def test_cli_extra_plan_forwarding_validation_and_resume_guard(self):
        plan_file = self.root / "extra_plan.json"
        plan_file.write_text(json.dumps([{"views": ["tower"], "conditions": ["dawn", "night"]}]), encoding="utf-8")

        with patch.object(capture, "map_is_inspected", return_value=True), \
                patch.object(capture, "capture", return_value=0) as mock_cap, \
                patch.object(sys, "argv", ["capture.py", "--views", "SJ-01-arch", "--conditions", "noon",
                                           "--preset", "epic", "--extra-plan", str(plan_file), "--run-id", self.run_id]):
            self.assertEqual(capture.main(), 0)
        self.assertEqual(
            mock_cap.call_args.kwargs,
            {"extra_plan": [{"views": ["tower"], "conditions": ["dawn", "night"]}], "run_id": self.run_id},
        )

        with patch.object(sys, "argv", ["capture.py", "--resume", "--extra-plan", str(plan_file)]), \
                contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            capture.arguments()

        for bad_payload in (
            {"views": ["tower"], "conditions": ["dawn"]},
            [{"views": ["unknown-view"], "conditions": ["dawn"]}],
            [{"views": ["tower"], "conditions": ["bogus-cond"]}],
            [{"views": [""], "conditions": ["dawn"]}],
            [{"views": ["tower"], "conditions": []}],
        ):
            bad_file = self.root / "bad_plan.json"
            bad_file.write_text(json.dumps(bad_payload), encoding="utf-8")
            with self.subTest(bad_payload=bad_payload), \
                    patch.object(capture, "map_is_inspected", return_value=True), \
                    patch.object(sys, "argv", ["capture.py", "--views", "SJ-01-arch", "--conditions", "noon",
                                               "--extra-plan", str(bad_file)]), \
                    contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                capture.main()

    def test_incomplete_batch_returns_nonzero_without_promoting_stills(self):
        def fake_launch(args, log_name, env, success=""):
            log_path = self.root / "Saved/Crossings/logs" / log_name
            log_path.parent.mkdir(parents=True, exist_ok=True)
            # Batch has 2 scripts (primary + extra_plan) but only 1 finished!
            log_path.write_text(f"Load map complete {capture.MAP}\nPlaytest script finished: PASS\n", encoding="utf-8")
            self._write_raw_still("SJ-01-arch", "noon")
            return 0

        out = io.StringIO()
        with patch.multiple(capture, ROOT=self.root, HOOK_OUT=self.hook_out, SHOTS=self.root / "shots",
                            launch=fake_launch, build_facts=lambda: {"commit": "a" * 40},
                            check_diagnostics=lambda *a, **k: None, sheet=lambda *a, **k: None), \
                patch("recover.check_still", return_value=None), \
                contextlib.redirect_stdout(out):
            code = capture.capture(
                ["SJ-01-arch"], ["noon"], "epic", [],
                extra_plan=[{"views": ["tower"], "conditions": ["night"]}],
            )

        self.assertEqual(code, 1)
        self.assertIn("1 of 2 scripts completed", out.getvalue())
        self.assertFalse((self.root / "shots/epic/SJ-01-arch__noon.png").exists())
        self.assertTrue((self.hook_out / capture.shot_name("SJ-01-arch", "noon", "epic")).is_file())

    def test_prepend_script_fail_still_validates_and_promotes_valid_stills_but_exits_nonzero(self):
        def fake_launch(args, log_name, env, success=""):
            log_path = self.root / "Saved/Crossings/logs" / log_name
            log_path.parent.mkdir(parents=True, exist_ok=True)
            log_path.write_text(
                f"Load map complete {capture.MAP}\nPlaytest script finished: FAIL\nPlaytest script finished: PASS\n",
                encoding="utf-8",
            )
            self._write_raw_still("SJ-01-arch", "noon")
            self._write_raw_still("tower", "noon")
            return 0

        def fake_check_still(taken, game, check_id, view, condition, label, width, height, *, editor_run=None):
            self.assertEqual(editor_run, self.run_id)
            if view == "tower":
                raise ValueError("wrong exposure")

        out = io.StringIO()
        with patch.multiple(capture, ROOT=self.root, HOOK_OUT=self.hook_out, SHOTS=self.root / "shots",
                            launch=fake_launch, build_facts=lambda: {"commit": "a" * 40},
                            check_diagnostics=lambda *a, **k: None, sheet=lambda *a, **k: None), \
                patch("recover.check_still", side_effect=fake_check_still), \
                contextlib.redirect_stdout(out):
            code = capture.capture(
                ["SJ-01-arch", "tower"], ["noon"], "epic", [],
                prepend_scripts=["Saved/Crossings/scripts/verification_walk.json"],
                run_id=self.run_id,
            )

        self.assertEqual(code, 1)
        self.assertTrue((self.root / "shots/epic/SJ-01-arch__noon.png").is_file())
        self.assertFalse((self.root / "shots/epic/tower__noon.png").exists())
        self.assertIn("XC-epic-tower__noon.png: wrong exposure", out.getvalue())

        # Without prepend_scripts, FAIL still returns 1 immediately without promoting any stills.
        shots_no_prepend = self.root / "shots_no_prepend"
        with patch.multiple(capture, ROOT=self.root, HOOK_OUT=self.hook_out, SHOTS=shots_no_prepend,
                            launch=fake_launch, build_facts=lambda: {"commit": "a" * 40},
                            check_diagnostics=lambda *a, **k: None, sheet=lambda *a, **k: None), \
                patch("recover.check_still", return_value=None), \
                contextlib.redirect_stdout(io.StringIO()):
            code_plain = capture.capture(
                ["SJ-01-arch"], ["noon"], "epic", [],
                extra_plan=[{"views": ["tower"], "conditions": ["night"]}],
                run_id=self.run_id,
            )
        self.assertEqual(code_plain, 1)
        self.assertFalse((shots_no_prepend / "epic/SJ-01-arch__noon.png").exists())

    def test_stale_promoted_stills_are_unlinked_before_launch_and_do_not_survive_failure(self):
        epic_dir = self.root / "shots/epic"
        epic_dir.mkdir(parents=True, exist_ok=True)
        stale_targets = [
            epic_dir / "SJ-01-arch__noon.png",
            epic_dir / "SJ-01-arch__noon.json",
            epic_dir / "tower__noon.png",
            epic_dir / "tower__noon.json",
        ]
        for path in stale_targets:
            path.write_bytes(b"stale")
        unrelated_png = epic_dir / "SJ-03-centre__dawn.png"
        unrelated_json = epic_dir / "SJ-03-centre__dawn.json"
        unrelated_png.write_bytes(b"keep-png")
        unrelated_json.write_text('{"keep":true}\n', encoding="utf-8")

        cleaned_before_launch: list[bool] = []

        def fake_launch_partial(args, log_name, env, success=""):
            cleaned_before_launch.append(all(not path.exists() for path in stale_targets))
            log_path = self.root / "Saved/Crossings/logs" / log_name
            log_path.parent.mkdir(parents=True, exist_ok=True)
            log_path.write_text(f"Load map complete {capture.MAP}\n{success}\n", encoding="utf-8")
            self._write_raw_still("SJ-01-arch", "noon")
            self._write_raw_still("tower", "noon")
            return 0

        def fake_check_still(taken, game, check_id, view, condition, label, width, height, *, editor_run=None):
            if view == "tower":
                raise ValueError("rejected frame")

        with patch.multiple(capture, ROOT=self.root, HOOK_OUT=self.hook_out, SHOTS=self.root / "shots",
                            launch=fake_launch_partial, build_facts=lambda: {"commit": "a" * 40},
                            check_diagnostics=lambda *a, **k: None, sheet=lambda *a, **k: None), \
                patch("recover.check_still", side_effect=fake_check_still), \
                contextlib.redirect_stdout(io.StringIO()):
            code = capture.capture(["SJ-01-arch", "tower"], ["noon"], "epic", [], run_id=self.run_id)

        self.assertEqual(code, 1)
        self.assertEqual(cleaned_before_launch, [True])
        self.assertTrue((epic_dir / "SJ-01-arch__noon.png").is_file())
        self.assertTrue((epic_dir / "SJ-01-arch__noon.json").is_file())
        self.assertFalse((epic_dir / "tower__noon.png").exists())
        self.assertFalse((epic_dir / "tower__noon.json").exists())
        self.assertTrue(unrelated_png.is_file())
        self.assertTrue(unrelated_json.is_file())

        # A failing launch also never leaves prior promoted stills behind.
        with patch.multiple(capture, ROOT=self.root, HOOK_OUT=self.hook_out, SHOTS=self.root / "shots",
                            launch=lambda *a, **k: 1, build_facts=lambda: {"commit": "a" * 40},
                            check_diagnostics=lambda *a, **k: None, sheet=lambda *a, **k: None), \
                contextlib.redirect_stdout(io.StringIO()):
            failed_code = capture.capture(["SJ-01-arch"], ["noon"], "epic", [], run_id=self.run_id)

        self.assertEqual(failed_code, 1)
        self.assertFalse((epic_dir / "SJ-01-arch__noon.png").exists())
        self.assertFalse((epic_dir / "SJ-01-arch__noon.json").exists())

    def test_single_script_capture_unlinks_stale_batch_json(self):
        batch_file = self.root / "Saved/Crossings/scripts/batch.json"
        batch_file.parent.mkdir(parents=True, exist_ok=True)
        batch_file.write_text(json.dumps({"schemaVersion": 1, "scripts": ["stale_0.json", "stale_1.json"]}), encoding="utf-8")

        launched: list[list[str]] = []
        batch_removed_before_launch: list[bool] = []

        def fake_launch(args, log_name, env, success=""):
            launched.append(args)
            batch_removed_before_launch.append(not batch_file.exists())
            log_path = self.root / "Saved/Crossings/logs" / log_name
            log_path.parent.mkdir(parents=True, exist_ok=True)
            log_path.write_text(f"Load map complete {capture.MAP}\n{success}\n", encoding="utf-8")
            self._write_raw_still("SJ-01-arch", "noon")
            return 0

        with patch.multiple(capture, ROOT=self.root, HOOK_OUT=self.hook_out, SHOTS=self.root / "shots",
                            launch=fake_launch, build_facts=lambda: {"commit": "a" * 40},
                            check_diagnostics=lambda *a, **k: None, sheet=lambda *a, **k: None), \
                patch("recover.check_still", return_value=None), \
                contextlib.redirect_stdout(io.StringIO()):
            code = capture.capture(["SJ-01-arch"], ["noon"], "epic", [], run_id=self.run_id)

        self.assertEqual(code, 0)
        self.assertEqual(batch_removed_before_launch, [True])
        self.assertIn("-PlaytestScript=Saved/Crossings/scripts/run_0.json", launched[0])
        self.assertFalse(batch_file.exists())


if __name__ == "__main__":
    unittest.main()
