"""T-ART-22, T-ART-26 and T-ENG-62. Exercise the catalogue, typed scripts and records without the editor."""
import hashlib
import json
import math
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools.shuangjin.residents import capture, capture_looks as looks


class LookCaptures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.digest = looks.catalogue()
        cls.cast = capture.on_disk()
        cls.seals = {r["id"]: "mesh" for r in cls.cast}
        cls.build = {"commit": "revision", "catalogueSha256": cls.digest, "captureSha256": "script",
                     "residentAssetsSha256": "materials", "sourceSha256": "code", "gameModuleSha256": "game"}
        cls.found = {r["id"]: {view: {"pose": [rule[1], 2., 3., 4., 5.], "sideDeg": 0,
                                     "lens": rule[0], "farCm": rule[1]} for view, rule in capture.VIEWS.items()}
                     for r in cls.cast}

    def setUp(self):
        self.enterContext(mock.patch.object(capture, "cameras", return_value=self.found))
        self.launch = self.enterContext(mock.patch.object(capture.city_capture, "launch"))

    def test_catalogue_rejects_wrong_order_types_range_and_changes_to_originals(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(looks, "CATALOGUE", Path(tmp) / "Looks.json"):
            for i, change in ((0, {"height": 97}), (1, {"model": 3}), (24, {"id": 24}), (25, {"main": "00ff0!"}),
                              (26, {"model": 25}), (27, {"weather": True}), (28, {"height": 104})):
                rows = list(self.rows)
                rows[i] = dict(rows[i], **change)
                looks.CATALOGUE.write_text(json.dumps({"schemaVersion": 1, "rows": rows}))
                with self.subTest(i=i), self.assertRaises(ValueError):
                    looks.catalogue()

    def test_build_includes_resolved_tools_and_assets_and_refuses_changed_catalogue(self):
        paths = []

        def hashed(files):
            paths.extend(p.relative_to(capture.ROOT).as_posix() for p in files)
            return {}

        new_mask = capture.ASSETS / "Masks/Dye.uasset"
        with mock.patch.object(capture, "ASSETS", **{"rglob.return_value": [new_mask]}), \
                mock.patch.object(capture, "hashed", side_effect=hashed), \
                mock.patch.object(capture, "build_inputs", return_value={}), \
                mock.patch.object(capture.city_capture.compiled, "source_digest", return_value="source"):
            build = looks.build_inputs()
        self.assertEqual(build["catalogueSha256"], self.digest)
        self.assertEqual(build["sourceSha256"], "source")
        self.assertIn("tools/shuangjin/residents/capture.py", paths)
        self.assertIn("tools/shuangjin/residents/capture_looks.py", paths)
        self.assertIn("Content/Data/Residents.json", paths)
        self.assertIn("Content/Characters/Residents/Masks/Dye.uasset", paths)
        with mock.patch.object(capture.city_capture.compiled, "stale", return_value=""), \
                mock.patch.object(capture, "people_seals", return_value=self.seals), \
                mock.patch.object(looks, "build_inputs", return_value=build):
            with self.assertRaisesRegex(ValueError, "catalogue or cast changed"):
                looks.snapshot(self.cast, "previous")

    def test_310_figures_per_start_with_bounded_scripts_and_session_resets(self):
        shots = looks.shot_list(self.cast, self.rows, ("epic", "low"), looks.CONDITIONS, ["figure"])
        self.assertEqual(len({capture.raw_name(s) for s in shots}), 310 * 6)
        self.assertEqual(len({looks.picture(s) for s in shots}), 310 * 6)
        batches = list(looks.launches(shots))
        self.assertEqual(len(batches), 6)
        for preset, _, lens, batch in batches:
            self.assertEqual(lens, "play")
            self.assertCountEqual([s["look"]["id"] for s in batch], range(1, 311))
            parts = capture.split(batch, preset, capture.look_label(batch[0], "a" * 32))
            sessions = 0
            for script, part in parts:
                self.assertLessEqual(len(capture.city_capture.script_text(script)), capture.city_capture.MAX_SCRIPT_BYTES)
                self.assertLessEqual(len(script["steps"]), capture.LOOK_STEPS_PER_SCRIPT)
                self.assertEqual(script["kind"], "Capture" if preset == "epic" else "Measure")
                self.assertEqual(script["evidence"], [capture.raw_name(s) for s in part])
                waiting, count = 0, 0
                for step in script["steps"]:
                    op = step["op"]
                    self.assertNotEqual(op, "exec_console")
                    if op == "start_session":
                        sessions += 1
                        active = {i: i for i in range(1, 25)}
                        applied = None
                    if op == "resident_look":
                        applied = self.rows[step["lookId"] - 1]
                        active[applied["model"]] = step["lookId"]
                        waiting = 0
                    if op == "wait_frames":
                        waiting += step["frames"]
                    if op == "capture_screenshot":
                        shot = part[count]
                        count += 1
                        self.assertEqual(step["output"], capture.raw_name(shot))
                        self.assertEqual(step["residentId"], shot["id"])
                        self.assertEqual(applied, shot["look"])
                        self.assertGreaterEqual(waiting, capture.FACE_FRAMES)
                        self.assertTrue(all(k == v or k == shot["id"] for k, v in active.items()))
                        applied = None
                self.assertEqual(count, len(part))
                self.assertTrue(all(k == v for k, v in active.items()))
            self.assertLessEqual(sessions, 8)

    def test_every_requested_view_on_both_presets_and_rain(self):
        shots = looks.shot_list(self.cast, self.rows[-1:], ("epic", "low"), ["rainnoon"], looks.VIEWS)
        self.assertEqual(len(shots), 14)
        for preset, _, lens, batch in looks.launches(shots):
            self.assertEqual({s["lens"] for s in batch}, {lens})
            steps = capture.script("test", batch, preset)["steps"]
            levels = [s["speed"] for s in steps if s["op"] == "resident_lod"]
            self.assertEqual(levels, [-1, -1] if lens == "face" else [-1, 0, 1, 2, -1])
        bad = {1: {"figure": {"missing": "wall"}}}
        with mock.patch.object(capture, "cameras", return_value=bad), self.assertRaisesRegex(ValueError, "wall"):
            looks.shot_list(self.cast, self.rows[:1], ["epic"], ["noon"], ["figure"])

    def test_details_repeat_the_disputed_faces_and_loads_including_the_grey_host(self):
        groups = {m: ([r["id"] for r in heads], full["id"], light["id"])
                  for m, heads, light, full in looks.samples(self.rows)}
        self.assertEqual(groups[1], ([88, 35, 173], 88, 173))
        self.assertEqual(groups[3], ([257, 165, 246], 165, 257))
        self.assertEqual(groups[9], ([100, 71, 129], 100, 71))
        self.assertEqual(groups[13], ([29, 41, 36], 41, 29))
        self.assertEqual(groups[18], ([201, 197, 160], 160, 197))
        changed = [dict(row, hair=1) if row["id"] == 36 else row for row in self.rows]
        with self.assertRaisesRegex(ValueError, "hair comparisons on model 13"):
            list(looks.samples(changed))

    def test_porter_night_comparison_requires_matching_height_and_weathering(self):
        for field in ("height", "weather"):
            rows = [dict(row) for row in self.rows]
            rows[43][field] -= 1
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "night portrait controls"):
                looks.detail_shots(self.cast, rows)

    def test_wear_comparisons_still_cover_the_disputed_finish(self):
        for i in (45, 66, 77, 95, 114, 132, 148, 213, 222, 231, 261, 296, 297):
            changed = [dict(row, wear=0) if row["id"] == i else row for row in self.rows]
            with self.subTest(look=i), self.assertRaisesRegex(ValueError, f"wear comparison for look {i}"):
                looks.detail_shots(self.cast, changed)

    def test_lower_wear_keeps_the_shoulder_eye_and_checks_the_new_sight_lines(self):
        with mock.patch.object(capture, "lens_in", return_value=None), \
                mock.patch.object(capture.city, "blocked", return_value=None):
            for row in self.cast:
                if row["id"] in (2, 4, 13, 16, 24):
                    shoulder = capture.camera("shoulder", row, capture.bodies()[row["key"]])
                    self.enterContext(mock.patch.dict(self.found[row["id"]], shoulder=shoulder))
            details = looks.detail_shots(self.cast, self.rows)
        lower = [s for s in details if s["view"] == "wear"]
        self.assertEqual([s["look"]["id"] for s in lower], [45, 231, 77, 261, 95, 297, 213])
        self.assertEqual(lower[0]["pose"], lower[1]["pose"])
        self.assertEqual(lower[2]["pose"], lower[3]["pose"])
        for shot in lower:
            shoulder = self.found[shot["id"]]["shoulder"]["pose"]
            self.assertEqual(shot["pose"][:3], shoulder[:3])
            self.assertLess(shot["pose"][4], shoulder[4])
            self.assertEqual((shot["preset"], shot["condition"], shot["lens"]), ("epic", "noon", "play"))
            self.assertEqual(capture.expected_level(shot), 0)
            self.assertEqual(looks.picture(shot).name, "wear__noon.png")
            height = 44 if shot["look"]["id"] == 95 else 100
            target = capture.turned([(0, 0, height)], shot["row"])[0]
            self.assertAlmostEqual(shot["pose"][4], capture.aim(shoulder[:3], target)[1], delta=.01)
        row = lower[2]["row"]
        shoulder = self.found[row["id"]]["shoulder"]["pose"]
        with mock.patch.object(capture, "lens_in", return_value="wall"), self.assertRaisesRegex(ValueError, "lens"):
            looks.wear_pose(row, [], shoulder)
        with mock.patch.object(capture, "lens_in", return_value=None), \
                mock.patch.object(capture.city, "blocked", side_effect=[None] * 8 + ["rail"]), \
                self.assertRaisesRegex(ValueError, "rail"):
            looks.wear_pose(row, [], shoulder)
        with mock.patch.object(capture, "lens_in", return_value=None), \
                mock.patch.object(capture, "others_in_front", return_value="Cook"), \
                self.assertRaisesRegex(ValueError, "Cook"):
            looks.wear_pose(row, self.cast, shoulder)

    def test_details_pair_each_original_with_the_sampled_variant_in_rain(self):
        with mock.patch.object(looks, "load_camera", return_value={"lens": "play"}), \
                mock.patch.object(looks, "wear_pose", return_value=[0] * 5):
            details = looks.request(["--details", "--check"])[3]
        self.assertEqual(len(details), 449)
        porters = [s["look"]["id"] for s in details
                   if s["id"] == 1 and s["view"] == "portrait" and s["condition"] == "night"]
        self.assertCountEqual(porters, (1, 44, 173))
        elbows = {s["look"]["id"] for s in details if s["view"] == "shoulder"
                  and s["preset"] == "epic" and s["condition"] == "noon"}
        self.assertTrue({66, 114, 132, 148, 222, 296} <= elbows)
        self.assertEqual(len({looks.picture(s) for s in details}), len(details))
        rain = [s for s in details if s["condition"] == "rainnoon"]
        self.assertEqual(len(rain), 96)
        for model, _, light, _ in looks.samples(self.rows):
            for preset in ("epic", "low"):
                pair = [s for s in rain if s["id"] == model and s["preset"] == preset]
                self.assertEqual([s["look"] for s in pair], [self.rows[model - 1], light])
                self.assertEqual({(s["view"], s["lens"]) for s in pair}, {("figure", "play")})
                self.assertEqual(pair[0]["pose"], pair[1]["pose"])
                steps = capture.steps_for(pair, [0])
                self.assertEqual(sum(s["op"] == "set_camera_pose" for s in steps), 1)
                self.assertEqual([s["output"] for s in steps if s["op"] == "capture_screenshot"],
                                 [capture.raw_name(s) for s in pair])

    def test_details_adds_only_the_sampled_load_pairs_on_the_player_lens(self):
        with mock.patch.object(capture.city, "blocked", return_value=None), \
                mock.patch.object(looks, "wear_pose", return_value=[0] * 5), \
                mock.patch.object(capture, "lens_in", return_value=None):
            args, _, digest, details = looks.request(["--details", "--check"])
        self.assertTrue(args.check)
        self.assertEqual(digest, self.digest)
        items = [s for s in details if s["view"] == "load"]
        self.assertEqual(len(items), 26)
        self.assertFalse(any(s["id"] in (6, 17, 21) for s in items))
        self.assertEqual({s["id"] for s in items}, looks.outfits.OPTIONAL_LOAD_MODELS)
        for model, _, light, full in looks.samples(self.rows):
            if model not in looks.LOAD_CAMERAS:
                continue
            pair = [s for s in items if s["id"] == model]
            self.assertEqual([s["look"] for s in pair], [full, light])
            self.assertEqual([s["look"]["carry"] for s in pair], [0, 1])
            self.assertEqual(pair[0]["pose"], pair[1]["pose"])
            for shot in pair:
                self.assertEqual((shot["preset"], shot["condition"], shot["lens"]), ("epic", "noon", "play"))
                self.assertEqual(capture.expected_level(shot), 0)
                self.assertEqual(looks.picture(shot).name, "load__noon.png")
                self.assertTrue(160 <= shot["farCm"] <= 270)
                offset, side, elevation, distance = looks.LOAD_CAMERAS[model]
                target = capture.turned([offset], shot["row"])[0]
                eye = shot["pose"][:3]
                self.assertAlmostEqual(math.dist(eye, target), distance, delta=.01)
                azimuth, slope = capture.aim(target, eye)
                self.assertAlmostEqual(math.remainder(azimuth - shot["row"]["yawDeg"] - side, 360), 0, delta=.01)
                self.assertAlmostEqual(slope, elevation, delta=.01)
                for actual, expected in zip(shot["pose"][3:], capture.aim(eye, target)):
                    self.assertAlmostEqual(math.remainder(actual - expected, 360), 0, delta=.01)
            steps = capture.steps_for(pair, [0])
            self.assertEqual(sum(s["op"] == "set_camera_pose" for s in steps), 1)
            self.assertEqual([s["output"] for s in steps if s["op"] == "capture_screenshot"],
                             [capture.raw_name(s) for s in pair])
            seals = [capture.frame_seal(s, self.build, self.seals, self.cast) for s in pair]
            self.assertNotEqual(*seals)
        with mock.patch.object(looks, "request", return_value=(args, self.cast, digest, details)), \
                mock.patch.object(looks, "snapshot", return_value=(self.build, self.seals)), \
                mock.patch.object(capture, "reusable", return_value=[s["view"] != "load" for s in details]), \
                mock.patch("builtins.print") as output:
            self.assertEqual(looks.main(["--details", "--check"]), 1)
            for shot in items:
                output.assert_any_call(f"missing or stale: {looks.picture(shot)}")
            self.launch.assert_not_called()

    def test_load_camera_rejects_a_blocked_lens_item_edge_or_another_actor(self):
        row = next(r for r in self.cast if r["id"] == 12)
        with mock.patch.object(capture, "lens_in", return_value="wall"), self.assertRaisesRegex(ValueError, "lens"):
            looks.load_camera(row, [])
        with mock.patch.object(capture, "lens_in", return_value=None), \
                mock.patch.object(capture.city, "blocked", side_effect=[None] * 8 + ["shelf"]), \
                self.assertRaisesRegex(ValueError, "shelf"):
            looks.load_camera(row, [])
        with mock.patch.object(capture, "lens_in", return_value=None), \
                mock.patch.object(capture, "others_in_front", return_value="Pilot"), \
                self.assertRaisesRegex(ValueError, "Pilot"):
            looks.load_camera(row, self.cast)

    def smoke(self):
        variant = self.rows[24]
        return looks.shot_list(self.cast, [self.rows[variant["model"] - 1], variant], ["epic"], ["noon"], ["figure"])

    def test_fixed_camera_short_wait_and_reapply_after_renewal(self):
        shots = self.smoke()
        steps = capture.steps_for(shots, [0])
        self.assertEqual(sum(s["op"] == "set_camera_pose" for s in steps), 1)
        self.assertEqual([s["frames"] for s in steps if s["op"] == "wait_frames"][-1], capture.FACE_FRAMES)
        with mock.patch.object(capture.city_capture, "SESSION_TICKS", 350):
            steps = capture.steps_for(shots, [0])
        start = next(i for i, s in enumerate(steps) if s["op"] == "start_session")
        self.assertEqual([s["lookId"] for s in steps[start:] if s["op"] == "resident_look"], [25, shots[0]["id"]])
        self.assertIn("set_camera_pose", [s["op"] for s in steps[start:]])

    def test_readback_includes_originals_linear_dyes_scale_and_all_four_controls(self):
        base, variant = self.smoke()
        self.assertEqual(capture.look_slots(base["look"]), [0] * 14)
        look = dict(variant["look"], main="000aff", layer="808080", trim="ffffff", hair=3, weather=-1,
                    wear=2, carry=1, height=103)
        state = {"lookId": 25, "id": look["model"], "heightScale": 1.03,
                 "lookSlots": [0, .00303527, 1, *([.2158605] * 3), 1, 1, 1, 3, -1, 2, 1, look["model"]]}
        capture.check_look(look, state)
        for changes in ({"lookId": 1}, {"id": 0}, {"heightScale": 1}, {"lookSlots": []}, {"lookSlots": [0] * 14}):
            with self.assertRaises(ValueError):
                capture.check_look(look, dict(state, **changes))
        for i in range(14):
            slots = list(state["lookSlots"])
            slots[i] += .001
            with self.assertRaisesRegex(ValueError, f"slot {i + 12}"):
                capture.check_look(look, dict(state, lookSlots=slots))

    def test_recheck_keeps_split_and_blocked_pairs_and_all_neighbours(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp) / "pairs.tsv"
            header = "model\ttop\tbottom\tdesigner\tartReviewer\n"
            report.write_text(header + "2\t2\t231\tFAIL\tPASS\n8\t211\t99\tPASS\tFAIL\n"
                              "9\t9\t129\tBLOCKED\tPASS\n24\t213\t219\tPASS\tPASS\n")
            _, _, _, shots = looks.request(["--recheck", str(report), "--dry-run"])
            ids = [r["id"] for r in self.rows if r["model"] in (2, 8, 9)]
            self.assertCountEqual([s["look"]["id"] for s in shots], ids * 4)
            for line in ("", "2\t2\t231\tPASS\tPASS", "2\t2\t9\tFAIL\tFAIL", "2\t2\t2\tFAIL\tFAIL"):
                report.write_text(header + line)
                with self.subTest(line=line), self.assertRaises(ValueError):
                    looks.recheck_looks(report, self.rows)
        self.launch.assert_not_called()

    def test_cli_selects_look_ids_and_check_never_launches(self):
        with mock.patch("builtins.print"), mock.patch.object(looks, "snapshot", return_value=(self.build, self.seals)), \
                mock.patch.object(capture, "reusable", return_value=[True, False]) as reuse:
            self.assertEqual(looks.main(["--ids", "1,26", "--conditions", "noon", "--presets", "epic", "--check"]), 1)
            self.assertCountEqual([s["look"]["id"] for s in reuse.call_args.args[0]], [1, 26])
            self.assertEqual(looks.main(["--smoke", "--dry-run"]), 0)
            reuse.assert_called_once()
            self.launch.assert_not_called()

    def test_zen_outage_crossing_scripts_drops_both_until_recovery(self):
        passed = "Playtest script finished: PASS\n"
        lost = "LogZenServiceInstance: Display: Local ZenServer is unreachable, initiating recovery...\n"
        back = "LogZenServiceInstance: Display: Local ZenServer at localhost post recovery finished, status: Healthy\n"
        self.assertEqual(capture.interrupted_scripts(passed + lost + passed + back + passed * 2), {1, 2})
        self.assertEqual(capture.interrupted_scripts(lost + passed * 2), {0, 1})
        self.assertEqual(capture.interrupted_scripts(passed + lost), set())

    def test_zen_retry_uses_a_fresh_run_for_only_the_interrupted_script(self):
        shots = looks.shot_list(self.cast, self.rows[:7], ["epic"], ["noon"], ["portrait"])
        passed = "Playtest script finished: PASS\n"
        lost = "LogZenServiceInstance: Display: Local ZenServer is unreachable, initiating recovery...\n"
        header = "Load map complete /Game/Maps/L_ShuangjinCrossings\nLogMurimGame: 24 residents stand in the city\n"
        for second, count in (("", 7), (lost, 6)):
            logs = iter((header + passed + lost + passed, header + second + passed))

            def editor(args, name, env, success):
                (tmp / name).write_text(next(logs))
                self.assertEqual([arg for arg in args if arg.startswith("-ExecCmds=")], ["-ExecCmds=fov 24"])
                return 0

            self.launch.side_effect = editor
            self.launch.reset_mock()
            with tempfile.TemporaryDirectory() as folder, mock.patch("builtins.print"), \
                    mock.patch.multiple(capture, ROOT=(tmp := Path(folder)), SCRIPTS=tmp / "scripts", LOGS=tmp), \
                    mock.patch.object(capture.city_capture, "HOOK_OUT", tmp), \
                    mock.patch.object(capture, "people_seals", return_value=self.seals), \
                    mock.patch.object(capture, "collect", side_effect=[6, 1]) as collect:
                result = capture.run("epic", "face", shots, self.build, self.seals, self.cast,
                                     read_build=lambda: self.build)
            self.assertEqual(result, count)
            self.assertEqual(self.launch.call_count, 2)
            self.assertEqual([s for call in collect.call_args_list for _, group in call.args[0] for s in group],
                             shots[:count])
            if count == 7:
                self.assertNotEqual(collect.call_args_list[0].args[-1], collect.call_args_list[1].args[-1])

    def run_smoke(self, tmp, corrupt=None):
        """Stage two viewport frames from one model using the generated script and the launcher's actual run ID."""
        from PIL import Image

        shots = self.smoke()

        def editor(args, name, env, success):
            run_id = next(a.split("=")[1] for a in args if a.startswith("-PlaytestRunId="))
            script = json.loads((tmp / next(a.split("=")[1] for a in args if a.startswith("-PlaytestScript="))).read_text())
            for i, (filename, shot) in enumerate(zip(script["evidence"], shots, strict=True)):
                png, look = tmp / filename, shot["look"]
                Image.new("RGB", (2560, 1440), (80 + i, 75, 90)).save(png)
                game = {"filename": filename, "checkId": script["id"], "runId": run_id, "frameId": 250 + 20 * i,
                        "pngSha1": hashlib.sha1(png.read_bytes()).hexdigest(), "packaged": False,
                        "seed": "20260101", "overrides": {"forcedWeather": True},
                        "captureMethod": "offscreenViewport", "effectivePreset": "Epic", "observedBackbufferWidth": 2560,
                        "observedBackbufferHeight": 1440, "screenPercentageActual": 100, "lensBlocked": False,
                        "cameraPose": dict(zip(("eyeXCm", "eyeYCm", "eyeZCm", "yawDeg", "pitchDeg", "fovDeg"),
                                               [*shot["pose"], 75.])),
                        "weather": {"state": "Clear", "blendAlpha": 1},
                        "clock": {"year": 1, "season": 0, "day": 3, "tickInDay": 21608},
                        "resident": {"id": shot["id"], "lookId": look["id"], "heightScale": look["height"] / 100,
                                     "lookSlots": capture.look_slots(look), "lod": 0, "garmentLod": 0, "forcedLod": -1,
                                     "held": True, "blink": 0, "shapesMatch": True, "lookYawDeg": 0, "lookPitchDeg": 0}}
                if i and corrupt:
                    corrupt(game)
                png.with_suffix(".meta.json").write_text(json.dumps(game))
            (tmp / name).write_text("Load map complete /Game/Maps/L_ShuangjinCrossings\n"
                                    "LogMurimGame: 24 residents stand in the city\nPlaytest script finished: PASS\n")
            return 0

        self.launch.side_effect = editor
        with mock.patch.multiple(capture, ROOT=tmp, SCRIPTS=tmp / "scripts", LOGS=tmp), \
                mock.patch.object(capture.city_capture, "HOOK_OUT", tmp), \
                mock.patch.object(capture, "people_seals", return_value=self.seals), mock.patch("builtins.print"):
            return capture.run("epic", "play", shots, self.build, self.seals, self.cast, read_build=lambda: self.build)

    def test_wrong_look_swapped_png_and_repeated_frame_are_refused(self):
        for corrupt in (lambda game: game["resident"].update(lookId=1), lambda game: game.update(pngSha1="wrong"),
                        lambda game: game.update(frameId=250), lambda game: game.update(seed="wrong"),
                        lambda game: game.update(checkId="wrong"), lambda game: game.update(packaged=True)):
            with tempfile.TemporaryDirectory() as tmp, mock.patch.object(capture, "LOOK_OUT", Path(tmp) / "out"):
                self.assertEqual(self.run_smoke(Path(tmp), corrupt), 1)
                self.assertFalse(looks.picture(self.smoke()[1]).exists())

    def test_only_current_frames_with_matching_sidecars_can_be_reused(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(capture, "LOOK_OUT", Path(tmp) / "out"), \
                mock.patch.object(looks, "snapshot", return_value=(self.build, self.seals)):
            self.assertEqual(self.run_smoke(Path(tmp)), 2)
            shots = self.smoke()
            first, second = map(looks.picture, shots)
            self.assertEqual(looks.verified(shots, self.cast), {first, second})
            self.assertEqual(second, Path(tmp) / "out/epic/025/figure__noon.png")
            for k in ("catalogueSha256", "sourceSha256", "gameModuleSha256", "residentAssetsSha256", "captureSha256"):
                self.assertFalse(any(capture.reusable(shots, {**self.build, k: "changed"}, self.seals, self.cast)))
            record = json.loads(second.with_suffix(".json").read_text())
            self.assertEqual((record["id"], record["lookId"]), (self.rows[24]["model"], 25))
            record["game"]["resident"]["lookSlots"] = [0] * 14
            record.pop("recordSeal")
            record["recordSeal"] = capture.seal(record)
            second.with_suffix(".json").write_text(json.dumps(record))
            self.assertEqual(looks.verified(shots, self.cast), {first})
            first.write_bytes(second.read_bytes())
            self.assertFalse(looks.verified(shots, self.cast))


if __name__ == "__main__":
    unittest.main()
