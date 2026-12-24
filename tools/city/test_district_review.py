"""Regression tests for evidence, scope, dual-mode briefs, Section 6/8 hardening and release gating."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import district_capture
import district_review as d
import district_viewer
from PIL import Image


def _full_brief():
    return {
        "age": "45 years",
        "means": "working merchant",
        "occupant": "river courier",
        "occupation": "parcel dispatch",
        "maintenance": "swept threshold, patched fascia",
        "repair": "replaced three lower eaves tiles",
        "originalUse": "former rice shop",
        "interruptedTask": "tying a waxed-paper parcel beside an open tally book",
        "materialExposure": "rubbed counter edge, rain-darkened sill, sheltered tally desk",
        "cleanVsDirt": "clean work desk and swept aisle; silt along drain kerb",
        "asymmetry": "one crooked iron lantern bracket patched with hardwood shim",
        "recognition": "street: patched sign & sacks; doorway: counter; surface: twine & wax",
        "constraints": "clear 200 cm aisle, dry counter under eave, 1 warm lantern",
        "rejectionCriteria": "bare floorboards or identical rigid box stacks",
    }


def _make_lot(lid, x, y):
    return dict(
        id=lid,
        kind="Modular",
        centerCm=[x, y, 0],
        yawDeg=0,
        footprintCm=[[-200, -200], [200, -200], [200, 200], [-200, 200]],
        worldPolyCm=[[x - 200, y - 200], [x + 200, y - 200], [x + 200, y + 200], [x - 200, y + 200]],
    )


def proof_contract(plan):
    if not plan["environmentalWitnesses"]:
        plan["environmentalWitnesses"] = [dict(id="W", eyeCm=[1, 2, 3], yawDeg=30, sheltered=False,
                                                conditions=["clear", "night", "rain", "snow"])]
    for cam in [*plan["referenceViews"], *plan["environmentalWitnesses"], *plan["studies"].values()]:
        cam.setdefault("expectedSubjectId", "kiln")
        cam.setdefault("mustShow", [cam["expectedSubjectId"]])
        cam.setdefault("requiredFeatures", ["clay"])
        cam.setdefault("maxOcclusion", 0.3)


def example():
    survey = dict(
        areaId="D1",
        entities=dict(lots=[], hubs=[]),
        coverage=dict(
            streets=[dict(id=k, samples=[]) for k in ("road", "alley")],
            buildings=[],
            cells=[dict(id="parcel", candidate="empty")],
            gaps=[dict(id="road_gap")],
        ),
    )
    plan = d.template(survey)
    plan["integrationLead"] = "integration-lead"
    plan["brief"] = dict.fromkeys(plan["brief"], "Canal warehouses")
    for k in plan["routes"]:
        plan["zones"][k] = dict(
            owner=k, intendedUse="market", tradeStory="pottery", density="busy", anchors=["kiln"]
        )
        plan["routes"][k] = k
        plan["studies"][k] = dict(
            targetCm=[0, 0, 20],
            yawDeg=30,
            pitchDeg=-25,
            activity="kiln unloaded",
            contactWear="chipped rim",
            accumulation="ash",
            asymmetry="loose shards",
            districtExposure="spray",
        )
    plan["land"]["parcel"] = "open"
    plan["referenceViews"] = [dict(id="ref", eyeCm=[1, 2, 3], yawDeg=30)]
    plan["tickets"] = {w: [f"ARCH-{n:03d}"] for n, w in enumerate(d.WAVES, 1)}
    proof_contract(plan)
    return survey, plan


def rich_survey():
    lot_a = _make_lot("BLD_D3_001", 0, 400)
    lot_b = _make_lot("BLD_D3_002", 800, 400)
    lot_far = _make_lot("BLD_D3_099", 9000, 9000)
    return dict(
        areaId="D3",
        entities=dict(lots=[lot_a, lot_b, lot_far], hubs=[]),
        coverage=dict(
            streets=[
                dict(
                    id="LNK_D3_West",
                    samples=[dict(id="LNK_D3_West_00", xyz=[0, 0, 0], yaw=0, propBands=[2, 1, 0], left={"flag": ""}, right={"flag": ""})],
                ),
                dict(
                    id="LNK_D3_East",
                    samples=[dict(id="LNK_D3_East_00", xyz=[9000, 8600, 0], yaw=0, propBands=[2, 1, 0], left={"flag": ""}, right={"flag": ""})],
                ),
            ],
            buildings=[
                dict(id="BLD_D3_001", centerCm=[0, 400, 0], nearbySameKit=False),
                dict(id="BLD_D3_002", centerCm=[800, 400, 0], nearbySameKit=False),
                dict(id="BLD_D3_099", centerCm=[9000, 9000, 0], nearbySameKit=False),
            ],
            cells=[
                dict(id="CELL_01", xyCm=[200, 200], candidate="developed"),
                dict(id="CELL_99", xyCm=[9000, 9000], candidate="developed"),
            ],
            gaps=[],
        ),
    )


def _write_png_and_meta(caps, name, check_id, pose, preset="Epic", tick=19800, size=(8, 8), extra_meta=None):
    Image.new("RGB", size, (40, 60, 80)).save(caps / name)
    meta = dict(
        checkId=check_id,
        filename=name,
        lensBlocked=False,
        graphicsQualityPreset=preset,
        effectivePreset=preset,
        weather=dict(state="Clear", rain=0, snow=0),
        clock=dict(tickInDay=tick),
        cameraPose=dict(
            eyeXCm=pose["x"], eyeYCm=pose["y"], eyeZCm=pose["z"], yawDeg=pose["yaw"], pitchDeg=pose["pitch"], fovDeg=75
        ),
    )
    if extra_meta:
        meta.update(extra_meta)
    d.save((caps / name).with_suffix(".meta.json"), meta)


class Contract(unittest.TestCase):
    def test_rolling_deliverables_preserve_wave_dependencies(self):
        _, plan = example()
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "v1.0.0-district.json"
            graph = path.with_name("v1.0.0-dag.json")
            d.check_wave_dependencies(plan, path)
            with self.assertRaisesRegex(ValueError, "Missing scheduling graph"):
                d.check_wave_dependencies(plan, path, require_graph=True)
            ids = [plan["tickets"][wave][0] for wave in d.WAVES]
            nodes = [dict(id=key, dependsOn=ids[max(0, i - 1):i]) for i, key in enumerate(ids)]
            dag = dict(schemaVersion=2, version="v1.0.0", tickets=nodes)
            d.save(graph, dag)
            d.check_wave_dependencies(plan, path)
            nodes[3]["dependsOn"] = [ids[1]]
            d.save(graph, dag)
            with self.assertRaisesRegex(ValueError, "bypasses"):
                d.check_wave_dependencies(plan, path)
            nodes.pop()
            d.save(graph, dag)
            with self.assertRaisesRegex(ValueError, "every deliverable"):
                d.check_wave_dependencies(plan, path)

    def test_pt04_d3_walks_follow_paving_around_buildings(self):
        survey = d.audit("D3")
        plan = d.load(d.ROOT / "docs/specs/v0.2.16-district.json")
        # Keep the released D3 routes as a regression fixture without accepting schema 2 in production.
        with self.assertRaisesRegex(ValueError, "schema 3"):
            list(d.generate(plan, survey))
        checks = list(d._capture_scripts(plan, d.active_survey(plan, survey)))
        self.assertTrue(d.reconcile_changed_set(plan, survey, d.inventory(checks)))
        catalog = d.sj.load_catalog()
        lots = {lot["id"]: lot for lot in survey["entities"]["lots"]}
        paths = {step["routeId"]: step["waypointsCm"] for check in checks
                 for step in check["steps"] if step["op"] == "follow_route"}
        for street, building in (("GuildEastCross", "013"), ("EastGuildQuarterLane", "019")):
            key = "LNK_D3_" + street
            lot = lots["BLD_D3_" + building]
            box = catalog[lot["design"]]["boundsCm"]
            points = paths[key + "_out"]
            self.assertEqual(points[::-1], paths[key + "_return"])
            local = [d.sj.local_cm(p, lot["centerCm"], lot["yawDeg"]) for p in points]
            for a, b in zip(local, local[1:]):
                # Each whole segment must pass on one side of the kit with
                # room for the 32 cm sweep radius used by clear_path().
                self.assertTrue(any(max(a[i], b[i]) < box[i] - 32 or min(a[i], b[i]) > box[i+3] + 32
                                    for i in (0, 1)), (key, a, b))

    def test_pt09_packaged_weather_and_precipitation(self):
        # UE5 probes-pass1, District-D3-day-Epic-LNK_D3_GuildEastCross_0_reverse.meta.json.
        name = "District-D3-day-Epic-LNK_D3_GuildEastCross_0_reverse.png"
        check = "Probe-D3-streets-day"
        pose = dict(x=5400, y=-25100, z=815, yaw=-90, pitch=-5)
        expected = dict(check=check, phase="day", preset="Epic", weather="clear",
                        step=dict(op="capture_screenshot"), pose=pose, size=[8, 8])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / name
            _write_png_and_meta(path.parent, name, check, pose, extra_meta=dict(
                clock=dict(year=1, season=0, day=2, tickInDay=19800, paused=True),
                weather=dict(state="Clear", blendAlpha=1, rain=0, snow=0, mist=0.05),
            ))
            d.validate_file(path, expected)
            for condition, code, season in (("rain", 2, 0), ("snow", 3, 3)):
                script = d.routes.script(example()[0], "day", views=[], walks=[], weather=condition)
                clock, force = script["steps"][2:4]
                self.assertEqual((clock["op"], clock["season"]), ("force_clock", season))
                self.assertEqual((force["op"], force["speed"]), ("force_weather", code))
                expected["weather"] = condition
                with self.assertRaisesRegex(ValueError, "Incorrect weather"):
                    d.validate_file(path, expected)
                for value in (None, False, 0, -1, "1", 2, 0.5):
                    observed = {"state": condition.title(), condition: value}
                    _write_png_and_meta(path.parent, name, check, pose, extra_meta=dict(weather=observed))
                    if value == 0.5:
                        d.validate_file(path, expected)
                    else:
                        with self.assertRaisesRegex(ValueError, "intensity"):
                            d.validate_file(path, expected)

    def test_effect_witnesses_follow_weather_and_closing(self):
        survey, _ = example()
        smoke = dict(kind="smoke", morning="first fire", working="steady smoke",
                     closing="embers", closed="no smoke", weatherResponse="wind-blown smoke")
        witness = dict(id="oven", eyeCm=[10, 20, 170], yawDeg=25, life=[smoke],
                       requiredFeatures=["vent", "smoke"], expectedSubjectId="kitchen",
                       conditions=["clear", "rain", "snow", "night"])
        scripts = list(d.routes.environmental_scripts(survey, [witness]))
        captures = d.inventory(scripts)
        self.assertEqual(len(captures), 6)
        expected = {("morning", "clear"): "first fire", ("day", "clear"): "steady smoke",
                    ("dusk", "clear"): "embers", ("night", "clear"): "no smoke",
                    ("day", "rain"): "wind-blown smoke", ("day", "snow"): "wind-blown smoke"}
        for capture in captures.values():
            step = capture["step"]
            when = capture["phase"], capture["weather"]
            self.assertEqual(step["expectedLife"], {"smoke": expected.pop(when)})
            self.assertEqual(step["requiredFeatures"], ["vent"])
            observed = dict(observedSubjectId="kitchen", visibleFeatures=["vent"])
            self.assertEqual(d.inspect_subject(observed, step, when[1], when[0], defer=True),
                             {"lifeObserved": {}})
            with self.assertRaisesRegex(ValueError, "Missing observations"):
                d.inspect_subject(observed, step, when[1], when[0])
            observed.update(lifeObserved={"smoke": "The vent is cold and clear."}, lifeMatches=False)
            with self.assertRaisesRegex(ValueError, "time/weather"):
                d.inspect_subject(observed, step, when[1], when[0], defer=True)
        self.assertFalse(expected)

    def test_pt30_door_setup_survives_pagination(self):
        key = "C03_BLD040_MundaneDoorway"
        views = [(str(i), [0, 0, 170], 0) for i in range(12)] + [(key, [-1180, -21415, 725], 0)]
        check = d.routes.script(example()[0], "day", views=views, walks=[])
        pages = d.routes.paginate_script(check, max_bytes=2400)
        self.assertGreater(len(pages), 1)
        self.assertEqual(len(d.inventory(pages)), len(views))
        for page in pages:
            self.assertEqual(page["evidence"], list(d.inventory([page])))
        for script in [pages[-1], *(d.load(d.ROOT / f"tests/playtest/scripts/PT-{n}.json") for n in (17, 21, 30))]:
            steps = script["steps"]
            i = next(i for i, step in enumerate(steps) if step["op"] == "set_camera_pose"
                     and (step.get("subjectId") == key or "open_sliding_lattice_door" in step.get("requiredFeatures", [])))
            j = i - 1 if script["id"] == "PT-21" else i - 2
            self.assertEqual(steps[j-2]["op"], "interact_door")
            self.assertEqual(steps[j], dict(op="assert_state", target="door_fully_open",
                                            output="BLD_D3_040_Door_01", flag=True))
            clock = next(s for s in reversed(steps[:j]) if s["op"] == "force_clock")
            self.assertFalse(clock["flag"])
            if script["id"] != "PT-21":
                self.assertEqual(steps[i-1], dict(clock, flag=True))

    def test_t_tool_09_findings_follow_run_time_and_keep_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = dict(id="D3-GW-001", location="road", summary="blank", severity="high",
                         owner="craft", source="original")
            update = dict(first, location="cross", summary="repaired", source="retry",
                          status="corrected_awaiting_verification")
            d.save(root / "findings/ARCH-017-20261221-120000.json", [first])
            d.save(root / "findings/ARCH-003-20261222-120000.json", [update])
            latest = d.finding_index(root)[first["id"]]
            self.assertEqual(latest["summary"], "repaired")
            self.assertEqual(latest["history"], [dict(first, status="open"), update])
            retry = root / "findings/ARCH-018-20261222-130000.json"
            d.save(retry, [dict(update, status="independently_verified", verifiedBy="craft", view="x.png")])
            with self.assertRaisesRegex(ValueError, "Unauthorized closure"):
                d.finding_index(root)
            d.save(retry, [dict(first, summary=" ")])
            with self.assertRaisesRegex(ValueError, "Incomplete finding"):
                d.finding_index(root)

    def test_reopen_archives_downstream_only(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            for w in d.WAVES:
                d.save(base / (w + ".json"), dict(wave=w))
            d.reopen(base, "architecture", "blank wall")
            self.assertTrue((base / "foundation.json").exists())
            self.assertFalse((base / "acceptance.json").exists())
            self.assertEqual(len(list((base / "reopened").glob("*/acceptance.json"))), 1)

    def test_packet_hides_source_ids(self):
        survey, plan = example()
        survey["coverage"]["streets"][0]["samples"] = [dict(xyz=[1, 2, 3])]
        check = d.routes.script(survey, "day", views=[("secret", [1, 2, 3], 0)], walks=[])
        with tempfile.TemporaryDirectory() as temp:
            run = Path(temp)
            (run / "captures").mkdir()
            (run / "captures" / check["evidence"][0]).write_bytes(b"image")
            d.anonymous_packet(run, plan, survey, [check])
            files = list((run / "anonymous").rglob("*.png"))
            self.assertEqual(len(files), 1)
            self.assertNotIn("secret", files[0].name)
            self.assertEqual(files[0].read_bytes(), b"image")

    def test_detail_cameras_and_scores(self):
        import math

        survey, plan = example()
        views = list(d.routes.detail_views(plan["studies"]))
        self.assertEqual(len(views), 8)
        for (_, eye, _, _), expected in zip(views, d.routes.DETAIL_DISTANCES * 2):
            self.assertAlmostEqual(math.dist(eye, [0, 0, 20]), expected)
        for k in ("microdetail", "weathering"):
            scores = dict.fromkeys(d.WEIGHTS, 5)
            scores[k] = 3
            with self.assertRaises(ValueError):
                d.score(scores)
        del plan["studies"]["road"]
        with self.assertRaises(ValueError):
            d.check_plan(plan, survey)

    def test_one_district(self):
        with self.assertRaises(ValueError):
            d.audit("all")

    def test_complete_scope(self):
        for k in ("land", "routes", "brief", "referenceViews", "tickets"):
            survey, plan = example()
            d.check_plan(plan, survey, True)
            plan[k].clear()
            with self.assertRaises((ValueError, KeyError)):
                d.check_plan(plan, survey, True)

    def test_locked_lot_removal(self):
        survey, plan = example()
        plan["original"]["old"] = "old"
        plan["protection"]["old"] = "hard"
        with self.assertRaises(ValueError):
            d.check_plan(plan, survey)
        plan["protection"]["old"] = "conditional"
        with self.assertRaises(ValueError):
            d.check_plan(plan, survey)
        plan["exceptions"]["old"] = "approved relocation"
        d.check_plan(plan, survey)

    def test_gap_boundary_and_turns(self):
        c = d.coverage
        link = dict(id="lane", kind="alley", pointsCm=[[0, 0, 0], [500, 0, 0], [500, 1000, 20]])
        self.assertEqual(c.corridor_gaps([], [link])[1][0]["gapCm"], 1500)
        self.assertEqual(list(c.street_points(link))[2], [500, 500, 10])
        link["pointsCm"][-1][1] = 999
        self.assertFalse(c.corridor_gaps([], [link])[1])

    def test_floor_and_weighted_total(self):
        scores = dict.fromkeys(d.WEIGHTS, 5)
        self.assertEqual(d.score(scores), 100)
        scores["physical"] = 3
        with self.assertRaises(ValueError):
            d.score(scores)
        with self.assertRaises(ValueError):
            d.score(dict.fromkeys(d.WEIGHTS, 4))

    def test_missing_and_incomplete_walk(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            step = dict(
                op="follow_route", output="walk.json", waypointsCm=[[0, 0, 0], [400, 0, 0]], routeId="walk"
            )
            checks = [dict(id="test", steps=[step], resolution=[2, 2])]
            for done, x in [(False, 400), (True, 100), (True, 400)]:
                trace = dict(
                    completed=done,
                    routeId="walk",
                    sampleCount=2,
                    samples=[dict(posCm=[i, 0, 0]) for i in (0, x)],
                )
                d.save(folder / "walk.json", trace)
                self.assertEqual(bool(d.record(folder, checks, "rev")["errors"]), not done or x < 300)

    def test_full_release_and_fail_closed(self):
        survey, plan = example()
        rev = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=d.ROOT, text=True).strip()
        plan["design"] = "test-design.json"
        views = [dict(id="ref", eye=[1, 2, 3], yaw=30, expectedSubjectId="kiln",
                      requiredFeatures=["clay"], maxOcclusion=0.3)] + [(str(i), [1, 2, 3], 30) for i in range(4)]
        views += [(name, [1, 2, 3], 30) for name, *_ in d.routes.detail_views(plan["studies"])]
        check = d.routes.script(survey, "day", views=views, walks=[])
        check["resolution"] = [8, 8]
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(d, "audit", return_value=survey),
            patch.object(d, "generate", return_value=[check]),
        ):
            folder = Path(tmp)
            args = SimpleNamespace(evidence=folder, plan=folder / "plan.json", no_exceptions=True)

            def invoke(action):
                args.action = action
                d.execute(args)

            d.save(args.plan, plan)
            design = d.district_design.template(plan, survey)
            design["previews"]["designSha256"] = d.district_design.proof_digest(design, plan)
            d.save(folder / plan["design"], design)
            invoke("prepare")
            run = folder / rev
            caps = run / "captures"
            caps.mkdir()
            packet = run / "scripts" / (check["id"] + ".json")
            d.save(
                run / "packaged.json",
                dict(commit=rev, files={"binary": "hash"}, scripts={check["id"]: d.sha(packet)},
                     buildManifestVerified=True, buildManifestSha256="a" * 64),
            )
            with self.assertRaises(ValueError):
                invoke("collect")
            names = check["evidence"]
            for i, name in enumerate(names):
                Image.new("RGB", (8, 8), (i, 0, 0)).save(caps / name)
                d.save(
                    (caps / name).with_suffix(".meta.json"),
                    dict(
                        checkId=check["id"],
                        filename=name,
                        lensBlocked=False,
                        graphicsQualityPreset="Epic",
                        weather=dict(state="Clear", rain=0, snow=0),
                        clock=dict(tickInDay=19800),
                        cameraPose=dict(eyeXCm=1, eyeYCm=2, eyeZCm=3, yawDeg=30, pitchDeg=-5, fovDeg=75),
                    ),
                )
            invoke("collect")
            invoke("viewer")
            viewer_html = (run / "comparison-review.html").read_text(encoding="utf8")
            self.assertIn("Weakest Views First", viewer_html)
            self.assertNotIn("https://", viewer_html)
            self.assertNotIn("http://", viewer_html)
            d.save(run / "reading.json", dict(reviewer="cold", zones=dict.fromkeys(plan["zones"], "potter")))
            invoke("blind")
            with self.assertRaises(FileExistsError):
                invoke("blind")
            for w in d.WAVES:
                view = dict(camera="ref", observation="gap", change="add kiln")
                for i, k in enumerate(("before", "after")):
                    view[k] = str((caps / names[i]).relative_to(folder))
                    view[k + "Sha256"] = d.sha(caps / names[i])
                d.save(
                    folder / (w + ".json"),
                    dict(
                        wave=w, reviewer="lead", author="builder", revision=rev, verdict="PASS", views=[view]
                    ),
                )
            receipt = d.load(run / "review-template.json")
            receipt.update(
                designer="designer",
                reviewer="cold",
                designerVerdict="PASS",
                coldVerdict="PASS",
                physical="PASS",
                regression="PASS",
                code="PASS",
                inspected=names,
                manifestSha256=d.sha(run / "manifest.json"),
            )
            receipt["cameraConfirmations"]["ref"] = dict(confirmed=True, view=names[0], note="kiln and clay")
            for k in receipt["zones"]:
                receipt["zones"][k].update(
                    scores=dict.fromkeys(d.WEIGHTS, 5),
                    livedInVerdict="PASS",
                    detailReview={
                        str(n): dict(
                            view=f"District-D1-day-Epic-detail_{k}_{n}cm.png",
                            wear="abrasion",
                            activity="kiln",
                        )
                        for n in d.routes.DETAIL_DISTANCES
                    },
                    blindReading="potter",
                    beforeReveal=True,
                    matchesBrief=True,
                    scales=dict.fromkeys(receipt["zones"][k]["scales"], "ok"),
                )
            receipt["weakest"] = {k: dict.fromkeys(names[:n], "open edge") for k, n in d.WORST.items()}
            for k in receipt["dispositions"]:
                receipt["dispositions"][k] = dict(view=names[0], status="intentional", why="fire break")
            d.save(run / "review.json", receipt)
            with self.assertRaisesRegex(ValueError, "Missing independent visual evidence"):
                invoke("verify")
            receipt["observations"] = d.load(run / "observations-template.json")
            observation = receipt["observations"][names[0]]
            observation.update(observedSubjectId="kiln", visibleFeatures=["clay"], occlusionRatio=0.1,
                               note="Unfired clay sits beside the kiln mouth")
            with patch.dict(observation, imageSha256="wrong"), self.assertRaisesRegex(ValueError, "Missing independent"):
                d.review(plan, survey, receipt, {}, d.load(run / "manifest.json"), rev)
            with patch.dict(receipt["cameraConfirmations"]["ref"], view=names[1]), self.assertRaisesRegex(ValueError, "semantic"):
                d.review(plan, survey, receipt, {}, d.load(run / "manifest.json"), rev)
            d.save(run / "review.json", receipt)
            d.save(
                folder / "findings" / "issue.json",
                [
                    dict(
                        id="A", location="road", severity="high", summary="empty", owner="lead", source="test"
                    )
                ],
            )
            with self.assertRaisesRegex(ValueError, "Open finding"):
                invoke("benchmark")
            self.assertFalse((run / "benchmark.json").exists())
            receipt["resolutions"]["A"] = dict(
                status="corrected", view=names[1], reason="kiln", verifiedBy="cold"
            )
            d.save(run / "review.json", receipt)
            invoke("benchmark")
            self.assertTrue((run / "benchmark.json").exists())
            receipt["zones"]["road"]["livedInVerdict"] = "FAIL"
            with self.assertRaisesRegex(ValueError, "Sterile"):
                d.review(plan, survey, receipt, {}, d.load(run / "manifest.json"), rev)
            receipt["zones"]["road"]["livedInVerdict"] = "PASS"
            obs = receipt["zones"]["road"]["detailReview"]["50"]
            with patch.dict(obs, view=names[0]), self.assertRaisesRegex(ValueError, "lived-in"):
                d.review(plan, survey, receipt, {}, d.load(run / "manifest.json"), rev)
            receipt["reviewer"] = "road"
            with self.assertRaises(ValueError):
                d.review(plan, survey, receipt, {}, d.load(run / "manifest.json"), rev)
            (caps / names[0]).write_bytes(b"broken")
            with self.assertRaises(ValueError):
                invoke("verify")


class DualModeAndTieredBriefs(unittest.TestCase):
    def test_street_slice_mode_freezes_out_of_scope_and_requires_full_briefs(self):
        survey = rich_survey()
        plan = d.template(survey, scope_mode="street", street_ids=["LNK_D3_West"])
        self.assertEqual(plan["protection"]["BLD_D3_099"], "out_of_scope")
        self.assertEqual(plan["routes"]["LNK_D3_East"], "out_of_scope")
        self.assertEqual(plan["land"]["CELL_99"], "out_of_scope")

        plan["brief"] = dict.fromkeys(plan["brief"], "Guild West courier street")
        plan["streetSlice"]["singleOwner"] = "lead-artist"
        plan["streetSlice"]["mundaneInteriorLotId"] = "BLD_D3_002"
        plan["streetSlice"]["transitionNote"] = "West gate stair into market arcade"
        plan["zones"]["Z_West"] = dict(
            owner="lead-artist",
            intendedUse="courier dispatch",
            tradeStory="former rice shop converted to parcel post",
            density="medium",
            anchors=["BLD_D3_001"],
        )
        plan["routes"]["LNK_D3_West"] = "Z_West"
        plan["land"]["CELL_01"] = "developed"
        plan["protection"]["BLD_D3_001"] = "open"
        plan["protection"]["BLD_D3_002"] = "open"
        plan["histories"]["BLD_D3_001"] = _full_brief()
        plan["histories"]["BLD_D3_002"] = _full_brief()
        plan["studies"]["Z_West"] = dict(
            targetCm=[0, 400, 86],
            yawDeg=165,
            pitchDeg=-28,
            activity="tying parcel",
            contactWear="worn counter edge",
            accumulation="wax drops and twine ends",
            asymmetry="crooked lantern bracket",
            districtExposure="sheltered threshold, rain-darkened curb",
        )
        plan["referenceViews"] = [
            dict(
                id="C1_WestApproach",
                eyeCm=[0, -400, 170],
                yawDeg=90,
                expectedSubjectId="BLD_D3_001",
                requiredFeatures=["patched_sign", "eave_brackets"],
                maxOcclusion=0.15,
            )
        ]
        proof_contract(plan)
        d.check_plan(plan, survey)

        plan["tickets"] = {w: [f"ARCH-{n:03d}"] for n, w in enumerate(d.WAVES, 1)}
        d.check_plan(plan, survey, technical=True)
        plan["tickets"]["craft"].append("ARCH-008")
        with self.assertRaisesRegex(ValueError, "single craft"):
            d.check_plan(plan, survey, technical=True)
        plan["tickets"]["craft"].pop()

        # Missing one full-brief field on active street building must fail.
        plan["histories"]["BLD_D3_002"]["rejectionCriteria"] = ""
        with self.assertRaisesRegex(ValueError, "Incomplete building brief"):
            d.check_plan(plan, survey)
        plan["histories"]["BLD_D3_002"]["rejectionCriteria"] = "bare floor"

        # Mutating an out_of_scope lot must fail zero-drift check.
        plan["original"]["BLD_D3_099"] = "mutated"
        with self.assertRaisesRegex(ValueError, "Protected lot changed"):
            d.check_plan(plan, survey)

    def test_district_mode_tiered_brief_and_exception_carry_forward(self):
        survey = rich_survey()
        plan = d.template(survey, scope_mode="district")
        plan["integrationLead"] = "city-integration-lead"
        plan["brief"] = dict.fromkeys(plan["brief"], "Guild district")
        plan["zones"] = {
            "Z_W": dict(owner="a", intendedUse="courier", tradeStory="parcels", density="med", anchors=["1"]),
            "Z_E": dict(owner="b", intendedUse="tea", tradeStory="brokers", density="med", anchors=["2"]),
        }
        plan["routes"] = {"LNK_D3_West": "Z_W", "LNK_D3_East": "Z_E"}
        plan["land"] = {"CELL_01": "developed", "CELL_99": "developed"}
        plan["protection"] = {"BLD_D3_001": "open", "BLD_D3_002": "hard", "BLD_D3_099": "hard"}
        # Open building gets full 10-field brief; untouched hard buildings only need 6-field summary.
        plan["histories"]["BLD_D3_001"] = _full_brief()
        base_only = {k: "solid historic masonry" for k in d.BASE_HISTORY_FIELDS}
        plan["histories"]["BLD_D3_002"] = dict(base_only)
        plan["histories"]["BLD_D3_099"] = dict(base_only)
        for z in plan["zones"]:
            plan["studies"][z] = dict(
                targetCm=[0, 0, 80],
                yawDeg=0,
                pitchDeg=-20,
                activity="sorting",
                contactWear="rubbed",
                accumulation="dust",
                asymmetry="patch",
                districtExposure="rain",
            )
        plan["referenceViews"] = [dict(id="R1", eyeCm=[0, 0, 170], yawDeg=0)]
        proof_contract(plan)
        d.check_plan(plan, survey)

        # Open cross-release exceptions from canonical registry block check_plan until disposed.
        reg = d.load_exceptions(d.ROOT, area="D3")
        self.assertTrue(d.open_exception_ids(reg, "D3"))
        with self.assertRaisesRegex(ValueError, "Missing disposition for carried-forward"):
            d.check_plan(plan, survey, exceptions_registry=reg)
        for item_id in d.open_exception_ids(reg, "D3"):
            plan["exceptionDispositions"][item_id] = dict(
                action="resolve_in_release", owner="integration", rationale="Fixed in Guild West pass"
            )
        d.check_plan(plan, survey, exceptions_registry=reg)


class Section8SyntheticRegressions(unittest.TestCase):
    """Exact synthetic regression tests from Section 8 of Shuangjin-workflow-recommendations.md."""

    def test_1_warehouse_door_rejected_as_exterior_proof(self):
        survey, _ = example()
        cam = dict(
            id="WH_Ext",
            eye=[100, 200, 170],
            yaw=90,
            pitch=-5,
            expectedSubjectId="BLD_D2_WAREHOUSE_EXT",
            requiredFeatures=["roof", "projecting_hoist"],
            maxOcclusion=0.2,
        )
        check = d.routes.script(survey, "day", views=[cam], walks=[])
        check["resolution"] = [8, 8]
        with tempfile.TemporaryDirectory() as tmp:
            caps = Path(tmp)
            name = check["evidence"][0]
            pose = dict(x=100, y=200, z=170, yaw=90, pitch=-5)
            # Wrong subject (door instead of warehouse exterior)
            _write_png_and_meta(
                caps,
                name,
                check["id"],
                pose,
                extra_meta=dict(observedSubjectId="BLD_D2_WAREHOUSE_DOOR", visibleFeatures=["door"]),
            )
            res = d.record(caps, [check], "rev")
            self.assertIn("Wrong subject captured", res["errors"][name])

            # Right subject ID, but missing roof and projecting_hoist
            _write_png_and_meta(
                caps,
                name,
                check["id"],
                pose,
                extra_meta=dict(observedSubjectId="BLD_D2_WAREHOUSE_EXT", visibleFeatures=["door"]),
            )
            res = d.record(caps, [check], "rev")
            self.assertIn("Missing required visible features", res["errors"][name])

            # Valid exterior showing roof and hoist passes capture validation
            _write_png_and_meta(
                caps,
                name,
                check["id"],
                pose,
                extra_meta=dict(
                    observedSubjectId="BLD_D2_WAREHOUSE_EXT",
                    visibleFeatures=["roof", "projecting_hoist", "facade"],
                    occlusionRatio=0.05,
                    subjectBoundsCoverage=0.42,
                ),
            )
            res = d.record(caps, [check], "rev")
            self.assertEqual(res["errors"], {})

    def test_2_changed_set_reconciliation_catches_missing_shop_interiors(self):
        survey = rich_survey()
        plan = d.template(survey, scope_mode="street", street_ids=["LNK_D3_West"])
        plan["protection"]["BLD_D3_001"] = "open"
        plan["protection"]["BLD_D3_002"] = "open"
        # Only warehouse BLD_D3_001 has inside capture; shop BLD_D3_002 is missing inside view.
        captured = [
            "District-D3-day-Epic-BLD_D3_001_approach.png",
            "District-D3-day-Epic-BLD_D3_001_inside.png",
            "District-D3-day-Epic-BLD_D3_002_approach.png",
            "District-D3-day-Epic-LNK_D3_West_00_forward.png",
            "District-D3-day-Epic-LNK_D3_West_00_reverse.png",
        ]
        with self.assertRaisesRegex(ValueError, "BLD_D3_002_inside.png"):
            d.reconcile_changed_set(plan, survey, captured)

        captured.append("District-D3-day-Epic-BLD_D3_002_inside.png")
        self.assertTrue(d.reconcile_changed_set(plan, survey, captured))

    def test_3_detailed_workbench_with_barren_reverse_approach_fails(self):
        # Even if microdetail and story score 5, a barren reverse approach fails composition (<4) or missing reverse walk.
        scores = dict.fromkeys(d.WEIGHTS, 5)
        scores["composition"] = 3
        with self.assertRaisesRegex(ValueError, "Every category must score 4 or 5"):
            d.score(scores)

        survey = rich_survey()
        plan = d.template(survey, scope_mode="street", street_ids=["LNK_D3_West"])
        plan["protection"]["BLD_D3_001"] = "open"
        plan["protection"]["BLD_D3_002"] = "open"
        captured = [
            "District-D3-day-Epic-BLD_D3_001_approach.png",
            "District-D3-day-Epic-BLD_D3_001_inside.png",
            "District-D3-day-Epic-BLD_D3_002_approach.png",
            "District-D3-day-Epic-BLD_D3_002_inside.png",
            "District-D3-day-Epic-LNK_D3_West_00_forward.png",
            # Missing reverse approach!
        ]
        with self.assertRaisesRegex(ValueError, "LNK_D3_West_reverse.png"):
            d.reconcile_changed_set(plan, survey, captured)

    def test_4_pt29_rejects_repeated_epic_preset_evidence(self):
        fake_records = [
            {"requestedPreset": p, "effectivePreset": "Epic"} for p in d.PT29_PRESETS for _ in range(3)
        ]
        with self.assertRaisesRegex(ValueError, "False preset evidence"):
            d.validate_pt29_presets(fake_records)

        valid_records = [
            {"requestedPreset": p, "effectivePreset": p} for p in d.PT29_PRESETS for _ in range(3)
        ]
        self.assertEqual(len(d.validate_pt29_presets(valid_records)), 5)
        with self.assertRaisesRegex(ValueError, "Missing requested or effective"):
            d.validate_pt29_presets([dict(requestedPreset=p, graphicsQualityPreset=p) for p in d.PT29_PRESETS])

    def test_5_environmental_defects_rejected_separately(self):
        survey, _ = example()
        witnesses = [
            dict(id="SlopeSnow", eyeCm=[10, 20, 170], yawDeg=0, pitchDeg=-10, conditions=["snow"], sheltered=False),
            dict(id="ArcadeRain", eyeCm=[30, 40, 170], yawDeg=90, pitchDeg=-5, conditions=["rain"], sheltered=True),
            dict(id="HoistNight", eyeCm=[50, 60, 170], yawDeg=180, pitchDeg=5, conditions=["night"], sheltered=False),
        ]
        scripts = list(d.routes.environmental_scripts(survey, witnesses))
        self.assertEqual(len(scripts), 3)
        for s in scripts:
            s["resolution"] = [8, 8]
        with tempfile.TemporaryDirectory() as tmp:
            caps = Path(tmp)
            by_weather = {(s["phase"], s["weather"]): s for s in scripts}
            # Snow slope stretched
            snow_s = by_weather[("day", "snow")]
            _write_png_and_meta(
                caps,
                snow_s["evidence"][0],
                snow_s["id"],
                dict(x=10, y=20, z=170, yaw=0, pitch=-10),
                extra_meta=dict(weather=dict(state="Snow", snow=1), stretchedSlopeDetected=True),
            )
            self.assertIn("Stretched terrain slope", d.record(caps, [snow_s], "rev")["errors"][snow_s["evidence"][0]])

            # Covered surface wet in rain
            rain_s = by_weather[("day", "rain")]
            _write_png_and_meta(
                caps,
                rain_s["evidence"][0],
                rain_s["id"],
                dict(x=30, y=40, z=170, yaw=90, pitch=-5),
                extra_meta=dict(weather=dict(state="Rain", rain=1), wetSurfaceDetected=True),
            )
            self.assertIn("Covered surface showed wet reflection", d.record(caps, [rain_s], "rev")["errors"][rain_s["evidence"][0]])

            # Blown-out night hoist
            night_s = by_weather[("night", "clear")]
            _write_png_and_meta(
                caps,
                night_s["evidence"][0],
                night_s["id"],
                dict(x=50, y=60, z=170, yaw=180, pitch=5),
                tick=d.routes.PHASES["night"],
                extra_meta=dict(weather=dict(state="Clear"), clippedHighlightRatio=0.45),
            )
            self.assertIn("Blown-out lighting highlights", d.record(caps, [night_s], "rev")["errors"][night_s["evidence"][0]])

    def test_7_waived_release_cannot_become_benchmark_and_quarantine_preserves_failures(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            reg_path = base / "exceptions.json"
            rec = d.record_release_exception(
                reg_path,
                dict(
                    id="EXC-TEST-01",
                    release="v0.2.99",
                    region="Shuangjin",
                    area="D2",
                    owner="release-manager",
                    reason="Waived for schedule",
                    affectedLocations=["D2 shop row"],
                    nextReviewMilestone="v0.2.100",
                ),
            )
            self.assertFalse(rec["benchmarkEligible"])
            self.assertEqual(rec["decisionType"], "released_by_exception")

            # Verify build manifest catches tampered package and quarantine preserves incomplete captures.
            stage = base / "stage"
            stage.mkdir()
            pak = stage / "TheWindsOfMurim/Content/Paks/game.pak"
            pak.parent.mkdir(parents=True)
            pak.write_bytes(b"original-pak")
            with self.assertRaisesRegex(ValueError, "Missing build-manifest"):
                district_capture.verify_build_manifest(stage, "abc123", d.sha, d.load)
            d.save(
                stage / "build-manifest.json",
                dict(commit="abc123", files={"TheWindsOfMurim/Content/Paks/game.pak": d.sha(pak)}),
            )
            self.assertIsNotNone(district_capture.verify_build_manifest(stage, "abc123", d.sha, d.load))
            with self.assertRaisesRegex(ValueError, "omits"):
                district_capture.verify_build_manifest(stage, "abc123", d.sha, d.load, [pak, stage / "game.exe"])
            pak.write_bytes(b"tampered-pak")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                district_capture.verify_build_manifest(stage, "abc123", d.sha, d.load)

            src = base / "playtest_caps"
            src.mkdir()
            (src / "CHK-1-partial.png").write_bytes(b"partial")
            crash = base / "crash.log"
            crash.write_text("Fatal error", encoding="utf8")
            qdir = district_capture.quarantine_attempt(
                base / "run", src, "CHK-1", "exit 3", crash_logs=[crash], save=d.save
            )
            self.assertTrue((qdir / "CHK-1-partial.png").is_file())
            self.assertTrue((qdir / "crash.log").is_file())
            self.assertTrue((qdir / "failure.json").is_file())
            self.assertFalse((src / "CHK-1-partial.png").exists())


class RealShuangjinEndToEnd(unittest.TestCase):
    """End-to-end verification against live on-disk Shuangjin D2 layout + monitor district_checks."""

    def test_real_d2_bazaar_street_slice_full_lifecycle(self):
        survey = d.audit("D2")
        plan = d.template(survey, scope_mode="street", street_ids=["LNK_D2_BazaarCenterLane"])
        sl = plan["streetSlice"]
        self.assertEqual(len(sl["lotIds"]), 4)
        self.assertLess(len(sl["cellIds"]), 30)
        self.assertGreater(len(sl["cellIds"]), 0)

        # Populate street-slice plan fully
        plan["brief"] = {
            "identity": "Bazaar Center Lane spice, basketry, and dry-goods trade corridor",
            "materials": "Coursed Jiangnan blue-grey stone, weathered cedar, oiled bamboo, plain hemp awning",
            "density": "Framed west threshold and active mid-lane stalls tapering cleanly into east court",
            "circulation": "200 cm minimum pedestrian and handcart lane kept clear end-to-end",
            "workflows": "Morning crate delivery from canal quay -> weighing/repacking -> counter sale",
            "lighting": "Time-of-day bound warm paper lanterns along eaves and active work counters",
            "references": "Boards 1B, 4B, 5B, LD1, LD2",
            "reject": "Bare ground-floor shop boards, uniform 3.1m stall grid, isolated crates on bare paving",
            "positiveReferences": "Boards 4B (market depth), 5B (shop interior), D2 silk shop pocket",
            "unacceptableExamples": "v0.2.12 empty shops, v0.2.14 Guild West bare mid-distance paving",
            "cleanAndEmptyRules": "Keep 220 cm cart aisle and east turning bay swept and clear",
            "visibilityCriteria": "Street: roofed awning returns and signs; Doorway: occupied counter; 0.5m: ties & wear",
        }
        sl["singleOwner"] = "lead-street-artist"
        sl["mundaneInteriorLotId"] = "BLD_D2_012"
        sl["transitionNote"] = "East open-edge transition from bazaar lane into HUB_D2_03 approach court"
        plan["zones"]["Z_Bazaar"] = dict(
            owner="lead-street-artist",
            intendedUse="Covered spice and dry-goods market street",
            tradeStory="Canal porters unload sacks at west threshold for repacking and retail",
            density="medium-high along frontage with clear central cart aisle",
            anchors=["BLD_D2_012", "CONN_D2_028"],
        )
        plan["routes"]["LNK_D2_BazaarCenterLane"] = "Z_Bazaar"
        for cid in sl["cellIds"]:
            plan["land"][cid] = "developed"
        for lid in sl["lotIds"]:
            plan["protection"][lid] = "open"
            plan["histories"][lid] = _full_brief()
        plan["studies"]["Z_Bazaar"] = dict(
            targetCm=[-4700, 140, 360],
            yawDeg=90,
            pitchDeg=-22,
            activity="Spice merchant left brass scale balance open mid-measure",
            contactWear="Polished wooden scoop lip and rubbed counter fascia",
            accumulation="Dry husk dust swept into stone kerb corner",
            asymmetry="One awning pole lashed with replacement hemp cord",
            districtExposure="Canal humidity darkens plinth bases; covered stalls stay dry",
        )
        plan["referenceViews"] = [
            dict(
                id="C1_WestApproach",
                eyeCm=[-5400, 140, 446],
                yawDeg=0,
                expectedSubjectId="LNK_D2_BazaarCenterLane",
                requiredFeatures=["eave_enclosure", "overhead_span", "clear_aisle"],
                maxOcclusion=0.15,
            )
        ]
        plan["environmentalWitnesses"] = [
            dict(
                id="ENV_ArcadeDry",
                eyeCm=[-4250, 140, 459],
                yawDeg=0,
                pitchDeg=-8,
                conditions=["clear", "rain", "snow", "night"],
                sheltered=True,
                expectedSubjectId="CONN_D2_028",
                requiredFeatures=["dry_paving"],
                maxOcclusion=0.2,
            )
        ]
        plan["tickets"] = {w: [f"ARCH-{n:03d}"] for n, w in enumerate(d.WAVES, 1)}

        proof_contract(plan)
        # Real canonical registry must block D2 until EXC-v0.2.12-D2, D2-SHOP-001, D2-ENV-001 are disposed.
        reg = d.load_exceptions(d.ROOT, area="D2")
        self.assertGreaterEqual(len(d.open_exception_ids(reg, "D2")), 3)
        with self.assertRaisesRegex(ValueError, "Missing disposition"):
            d.check_plan(plan, survey, technical=True, exceptions_registry=reg)
        for item_id in d.open_exception_ids(reg, "D2"):
            plan["exceptionDispositions"][item_id] = dict(
                action="resolve_in_release",
                owner="lead-street-artist",
                rationale="Addressed across Bazaar Center Lane street slice and verified in packaged sweep",
            )
        d.check_plan(plan, survey, technical=True, exceptions_registry=reg)

        # Generate scripts from real D2 slice and verify unique script IDs + changed-set + weather scripts.
        checks = list(d.generate(plan, survey))
        ids = [c["id"] for c in checks]
        self.assertEqual(len(set(ids)), len(ids), f"Duplicate script IDs generated: {ids}")
        self.assertIn("District-D2-day-Epic", ids)
        self.assertIn("District-D2-dusk-Epic", ids)
        self.assertIn("District-D2-night-Epic", ids)
        self.assertIn("District-D2-day-Low", ids)
        self.assertIn("District-D2-env-day-rain-Epic", ids)
        self.assertIn("District-D2-env-day-snow-Epic", ids)
        self.assertIn("District-D2-env-night-clear-Epic", ids)
        inv = d.inventory(checks)
        d.reconcile_changed_set(plan, survey, inv.keys())

        # Cross-repo monitor integration check (when sibling agent-workflow-monitor exists).
        monitor_orch = d.ROOT.parent / "agent-workflow-monitor/orchestrator"
        if monitor_orch.is_dir():
            sys.path.insert(0, str(monitor_orch))
            try:
                import district_checks as dc

                with tempfile.TemporaryDirectory() as tmp:
                    troot = Path(tmp)
                    (troot / "project-profile.json").write_text('{"district_review":true}', encoding="utf8")
                    specs = troot / "docs/specs"
                    specs.mkdir(parents=True)
                    d.save(specs / "v0.2.15-district.json", plan)
                    (specs / "v0.2.15-shuangjin-d2-bazaar-center-lane-dossier.md").write_text(
                        "# Dossier\n", encoding="utf8"
                    )
                    order = [plan["tickets"][w][0] for w in d.WAVES]
                    ancestors = {t: set(order[:i]) for i, t in enumerate(order)}
                    self.assertEqual(dc.check_wave_order(troot, "v0.2.15", ancestors), "")
                    instr = dc.instructions(troot, "v0.2.15", "PLANNER", troot / "ev")
                    self.assertIn("scopeMode=street", instr)
                    self.assertIn("lead-street-artist", instr)
            finally:
                sys.path.remove(str(monitor_orch))


if __name__ == "__main__":
    unittest.main()
