"""T-ART-21 and the tools around it. Needs the staged city meshes, but no game and no person's mesh."""
import copy
import json
import math
import tempfile
import unittest
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from unittest import mock

import numpy as np

from tools.shuangjin.residents import build_data, capture, city, packets, survey

PEOPLE = survey.bodies()
PLACES = {p["key"]: p for p in survey.load()}


def moved(key, **change):
    return {**copy.deepcopy(PLACES[key]), **change}


def bad_places():
    """Each breaks one rule in the real city. They are surveyed side by side, the tests below only read the verdicts."""
    x, y, z = PLACES["Watchman"]["feetCm"]
    door = next(at for name, at, _ in city.doors() if name == "D6-01_Door_01")
    stair = next(s for s in city.stairs() if s[0] == "tower-timber-upper")
    return {"sunk": moved("Watchman", feetCm=[x, y, z - 4]), "floating": moved("Watchman", feetCm=[x, y, z + 4]),
            "in a wall": moved("WaterCarrier", feetCm=[8330, -12330, 1679.5]),
            "on the cart lane": moved("Porter", feetCm=[-13600, -4833, 200.0]),
            "in a doorway": moved("Attendant", feetCm=[*door[:2], 2060.]),
            "beside a stair": moved("SignalKeeper", feetCm=[*stair[2][:2], 3280.]),
            "in the dark": moved("Pilot", feetCm=[-18200, -4150, 200.]),
            "under a lamp of the table": moved("Porter", feetCm=[-13408, -4520, 199.9], yawDeg=-90),
            "right under a lamp": moved("Broker", feetCm=[5649, -23812, 1820.7]),
            "in another district": moved("Porter", feetCm=PLACES["Watchman"]["feetCm"])}


class City:
    """One set of workers for the whole module, so that the city is read once per worker."""
    pool, bad = None, {}

    @classmethod
    def workers(cls):
        cls.pool = cls.pool or ProcessPoolExecutor(8)
        return cls.pool


def tearDownModule():
    if City.pool:
        City.pool.shutdown()
        City.pool = None


def wrong(name):
    """The verdict on one bad place."""
    if not City.bad:
        City.bad = {n: (p, City.workers().submit(survey.survey, p, PEOPLE[p["key"]])) for n, p in bad_places().items()}
    place, row = City.bad[name]
    return " | ".join(survey.faults(row.result(), place))


class Places(unittest.TestCase):
    def test_all_24_keep_every_rule(self):
        results = survey.check(survey.load(), pool=City.workers())
        self.assertEqual({row["key"]: faults for row, faults in results if faults}, {})
        self.assertEqual([row["id"] for row, _ in results], list(range(1, 25)))
        # Broken light rules that only the owner may accept. They stay visible and never count as a pass.
        self.assertEqual([row["key"] for row, _ in results if row["pending"]], [])


class BadPlaces(unittest.TestCase):
    """Every rule has to catch a place that breaks it."""

    def test_floating_and_sunk(self):
        for name in ("sunk", "floating"):
            self.assertIn("soles are", wrong(name))

    def test_inside_a_wall(self):
        self.assertIn("wall SM_House_D5_02", wrong("in a wall"))

    def test_on_the_cart_lane_and_its_middle(self):
        text = wrong("on the cart lane")
        self.assertIn("cart ST-00a", text)
        self.assertIn("route ST-00a", text)

    def test_in_a_doorway_the_hero_cannot_pass(self):
        self.assertIn("door D6-01_Door_01", wrong("in a doorway"))

    def test_beside_a_stair(self):
        self.assertIn("stair tower-timber-upper", wrong("beside a stair"))

    def test_in_the_dark(self):
        self.assertIn("lux of lamp light", wrong("in the dark"))

    def test_a_lamp_that_only_the_table_knows_gives_no_light(self):
        """The city's own Fill rows never reach the map. The first Porter stood in the dark below one."""
        self.assertIn("only 0.0 lux", wrong("under a lamp of the table"))

    def test_right_under_a_lamp(self):
        """Here the first Broker's face burned out."""
        self.assertIn("burns out", wrong("right under a lamp"))

    def test_a_note_never_makes_a_pass(self):
        place = {**PLACES["Porter"], "dimAtNight": "Waits for the owner."}
        row = {"lampLux": 1.47, "lampMaxLux": 43.}
        self.assertIn("1.47 lux at night", survey.pending(row, place)[0])
        self.assertEqual(survey.pending(row, PLACES["Porter"]), [])
        self.assertIn("43", survey.pending(row, {**PLACES["Porter"], "brightAtNight": "x"})[0])

    def test_exit_code_tells_a_pending_place_from_a_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            # The old sling shed is still too dim. Keep that case after moving the shipwright onto the quay.
            old = moved("Shipwright", feetCm=[-15180, 1100, 225], yawDeg=180, dimAtNight="Pending review.")
            cast = [old if row["id"] == 3 else row for row in PLACES.values()]
            places = Path(tmp, "shed.json")
            places.write_text(json.dumps({"places": cast}), encoding="utf-8")
            for ids, code in (("3", 3), ("2", 0)):
                with mock.patch("sys.argv", ["survey", "--places", str(places), "--ids", ids, "--report", str(Path(tmp, "r.json"))]):
                    self.assertEqual(survey.main(), code)

    def test_one_unsupported_foot(self):
        """2.9 cm under one foot is a fault, however well the middle stands."""
        row = {"ground": {"middleCm": 0., "worstCm": 2.9}, **{k: (999., "") for k in
               ("route", "door", "stair", "wall", "thing", "cart")}, "district": "D1", "lampLux": 5., "lampMaxLux": 5.,
               "passage": {"cutOffM2": 0., "front": True}, "looks": {}}
        self.assertEqual(survey.faults(row, PLACES["Porter"]), ["the floor under a foot is off by 2.90 cm"])
        row["ground"]["worstCm"] = 1.99
        self.assertEqual(survey.faults(row, PLACES["Porter"]), [])

    def test_a_shut_door_hides_a_person(self):
        name, (x, y, z), _ = next(d for d in city.doors() if d[0] == "D6-01_Door_01")
        self.assertIn(name, city.blocked((x, y - 150, z + 150), (x, y + 150, z + 150)))

    def test_in_another_district(self):
        self.assertIn("stands in D6 and not in D1", wrong("in another district"))

    def test_too_close_to_each_other(self):
        x, y, z = PLACES["Runner"]["feetCm"]
        out = survey.together([PLACES["Runner"], moved("Pilot", feetCm=[x + 90, y, z])], PEOPLE)
        self.assertIn("Pilot is", out[4][0])
        self.assertIn("Runner is", out[2][0])

    def test_a_neighbour_counts_when_only_one_is_asked_for(self):
        """`--ids 2` once missed the Runner 42 cm beside the Pilot."""
        # The distance is between the rotated outlines. Keep both original poses for this regression.
        runner = moved("Runner", feetCm=[-16834, -2705, 199.9], yawDeg=90)
        x, y, z = runner["feetCm"]
        pilot = moved("Pilot", feetCm=[x + 90, y, z], yawDeg=-120)
        pair = {"Pilot": pilot, "Runner": runner}
        cast = [pair.get(p["key"], p) for p in PLACES.values()]
        with mock.patch.object(survey, "survey", side_effect=lambda p, *_: {"id": p["id"]}), \
                mock.patch.object(survey, "faults", return_value=[]), mock.patch.object(survey, "pending", return_value=[]):
            alone = survey.check([pilot], workers=1, cast=cast)[0][1]
            among = next(f for row, f in survey.check(cast, workers=1) if row["id"] == 2)
        self.assertIn("Runner is 42 cm away, needs 60", alone)
        self.assertEqual(alone, among)

    def test_five_in_one_view(self):
        x, y, z = 6688., -1320., 1000.3  # the open floor of the practice yard
        crowd = [moved("Instructor", feetCm=[x, y, z], yawDeg=180)] + [moved(k, feetCm=[x + 200, y + side, z])
                                          for k, side in zip(("Porter", "Pilot", "Cook", "Broker"), (-300, -150, 150, 300))]
        self.assertIn("5 people share the view", " ".join(survey.together(crowd, PEOPLE)[15]))

    @staticmethod
    def room(wall, high=100., table="houses"):
        """An empty flat floor with rows of something `high` cm at the given y."""
        spot = city.Spot.__new__(city.Spot)
        size, step = 450, 5.
        grid = np.stack(np.meshgrid(np.arange(-size, size, step), np.arange(-size, size, step)), -1).reshape(-1, 2)
        wall = np.array([(x, y, high) for x in np.arange(-size, size, step) for y in wall if y or abs(x) > 60])
        spot.__dict__["points"] = (np.r_[np.c_[grid, np.zeros(len(grid))], wall],
                                   np.r_[np.ones(len(grid) + len(wall))], np.r_[np.zeros(len(grid), int), np.ones(len(wall), int)])
        spot.rows = [{"mesh": "floor", "isSolid": True, "table": "houses"}, {"mesh": "row", "isSolid": True, "table": table}]
        return spot

    def test_cutting_off_a_corner(self):
        """A room with one gap, and a person in the gap."""
        spot, body = self.room((0.,)), PEOPLE["Scribe"]
        shut = survey.passage({"feetCm": [0, 0, 0], "yawDeg": 90}, body, spot)
        self.assertGreater(shut["cutOffM2"], 5)
        self.assertLess(survey.passage({"feetCm": [0, 250, 0], "yawDeg": 90}, body, spot)["cutOffM2"], .3)

    def test_a_corridor_too_narrow_for_two_capsules(self):
        """Walls at 94 cm leave her middle 60 cm, and passing the Instructor needs 34 + 30 = 64 cm."""
        for yaw in (0, 90):  # along the corridor, and with the face to a wall
            place, body = {"feetCm": [0, 0, 0], "yawDeg": yaw}, PEOPLE["Instructor"]
            self.assertGreater(survey.passage(place, body, self.room((-94., 94.)))["cutOffM2"], .3, yaw)
            self.assertEqual(survey.passage(place, body, self.room((-130., 130.)))["cutOffM2"], 0, yaw)

    def test_she_climbs_a_kerb_but_never_a_bench(self):
        """The same corridor with edges of 40 cm: a kerb of the street is floor to her, a row of benches is a wall."""
        place, body = {"feetCm": [0, 0, 0], "yawDeg": 0}, PEOPLE["Instructor"]
        self.assertEqual(survey.passage(place, body, self.room((-94., 94.), 40.))["cutOffM2"], 0)
        self.assertGreater(survey.passage(place, body, self.room((-94., 94.), 40., "dressing_D4"))["cutOffM2"], .3)
        self.assertEqual(survey.passage(place, body, self.room((-94., 94.), 10., "dressing_D4"))["cutOffM2"], 0)

    def test_two_people_who_close_a_way_only_together(self):
        place, body, spot = {"feetCm": [0, -60, 0], "yawDeg": 0}, PEOPLE["Scribe"], self.room((-150., 150.))
        self.assertLess(survey.passage(place, body, spot)["cutOffM2"], .3)
        self.assertGreater(survey.passage(place, body, spot, [{"feetCm": [0, 60, 0]}])["cutOffM2"], .3)


class Geometry(unittest.TestCase):
    def test_actor_axes(self):
        place = {"feetCm": [100, 200, 10], "yawDeg": 90}
        np.testing.assert_allclose(survey.turned([[50, 10, 160]], place), [[90, 250, 170]], atol=1e-9)

    def test_gap_to_an_outline(self):
        ring = [[-10, -10], [10, -10], [10, 10], [-10, 10]]
        np.testing.assert_allclose(survey.to_ring(np.array([[30., 0], [0, 0], [13, 14]]), ring), [20, -10, 5])

    def test_every_body_stands_on_the_floor_and_looks_forward(self):
        for key, body in PEOPLE.items():
            self.assertAlmostEqual(body["minCm"][2], 0, delta=.2, msg=key)
            self.assertGreater(body["eyeCm"][0], 0, key)
            self.assertGreater(body["bindEyesCm"][0][0], body["bindEyesCm"][1][0], key)


class Data(unittest.TestCase):
    def setUp(self):
        self.places = survey.load()
        self.eyes = {key: {"eyes": {"leftCm": b["bindEyesCm"][0], "rightCm": b["bindEyesCm"][1],
                                    "lookDeg": build_data.STAND_IN}, "contactShadow": b["id"] != 19}
                     for key, b in PEOPLE.items()}

    def test_file_on_disk_is_current(self):
        with mock.patch("sys.argv", ["build_data", "--check"]):
            self.assertEqual(build_data.main(), 0)

    def test_shape(self):
        data = json.loads(build_data.text(build_data.build(self.places, PEOPLE, self.eyes)))
        self.assertEqual(list(data), ["schemaVersion", "attention", "residents"])
        self.assertEqual([r["id"] for r in data["residents"]], list(range(1, 25)))
        self.assertEqual([r["id"] for r in data["residents"] if not r["contactShadow"]], [19])
        for row in data["residents"]:
            self.assertEqual(list(row), ["id", "key", "district", "place", "feetCm", "yawDeg", "eyes", "contactShadow"])
            self.assertEqual(list(row["eyes"]["lookDeg"]), ["in", "out", "up", "down"])

    def test_refuses_bad_input(self):
        def broken(change):
            places, eyes = copy.deepcopy(self.places), copy.deepcopy(self.eyes)
            change(places, eyes)
            return places, PEOPLE, eyes

        for change in (lambda p, e: p.pop(), lambda p, e: p[0].update(id=2), lambda p, e: p[0].update(district="D2"),
                       lambda p, e: p[0].update(yawDeg=math.nan), lambda p, e: p[0]["feetCm"].pop(),
                       lambda p, e: e["Porter"]["eyes"].update(leftCm=[-9, 0, 160]),
                       lambda p, e: e["Mender"].update(contactShadow=True),
                       lambda p, e: e["Porter"]["eyes"].update(lookDeg={"in": 0, "out": 1, "up": 1, "down": 1})):
            with self.assertRaises((ValueError, KeyError)):
                build_data.build(*broken(change))


class Captures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = json.loads(capture.DATA.read_text(encoding="utf-8"))["residents"]
        cam = {"pose": [1., 2., 3., 4., 5.], "sideDeg": 0}
        cls.found = {r["id"]: {name: {**cam, "lens": rule[0], "farCm": float(rule[1])} for name, rule in capture.VIEWS.items()}
                     for r in cls.rows}
        cls.shots, _ = capture.shot_list(cls.rows, cls.found, ("epic", "low"), ("noon", "night"), capture.GROUPS, rain=True)

    def test_every_person_has_every_view(self):
        noon, night, low, rain = 1 + 7 + 1 + 1 + 1 + 2 + 1 + 4 + 3, 3 + 2, 2 * 2 + 2, 2
        per_person = noon + night + low + rain
        self.assertEqual(len(self.shots), 24 * per_person)
        self.assertEqual(len({capture.raw_name(s) for s in self.shots}), len(self.shots))

    def test_blind_sheets_cover_each_required_view_once(self):
        for number in range(1, 25):
            frames = {(s["preset"], s["view"], s["condition"]): capture.raw_name(s) for s in self.shots
                      if s["id"] == number and s["condition"] != "rainnoon"}
            for with_distance in (True, False):
                if not with_distance:
                    frames = {k: v for k, v in frames.items() if not k[1].startswith("lod")}
                sheets = list(packets.layout(number, frames))
                self.assertEqual(len({name for name, _, _ in sheets}), len(sheets))
                self.assertCountEqual([p for _, _, paths in sheets for p in paths], frames.values())
                for name, (width, height), paths in sheets:  # a viewer would shrink anything larger
                    columns = {4: 2, 9: 3}.get(len(paths), len(paths))
                    self.assertLessEqual(max(width * columns, height * len(paths) // columns), 2000, name)

    def test_a_person_against_a_wall_has_one_side(self):
        frames = {(s["preset"], s["view"], s["condition"]): s["view"] for s in self.shots
                  if s["id"] == 4 and s["condition"] != "rainnoon" and s["view"] != "right"}
        names = [name for name, _, _ in packets.layout(4, frames)]
        self.assertIn("02-one-side", names)
        self.assertNotIn("03-other-side", names)

    def test_blind_crops_keep_native_pixels_and_reject_reused_folders(self):
        from PIL import Image

        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(capture, "OUT", Path(tmp)):
            photo = Path(tmp, "source.png")
            source = Image.new("RGB", (8, 6))
            source.putdata([(x, y, 129) for y in range(6) for x in range(8)])
            source.save(photo)
            digest = capture.city_capture.digest(photo)
            photo.with_suffix(".json").write_text(json.dumps({"sha256": digest, "frameSeal": "a"}))
            root = Path(tmp, "round")
            with mock.patch.object(packets, "layout", return_value=[("eyes", (4, 2), [photo, photo])]):
                self.assertEqual(packets.make_packet(root, {7: {}}, []), 1)
                with self.assertRaises(FileExistsError):
                    packets.make_packet(root, {7: {}}, [])
            first, other = (root / role / (role + "01") / "eyes.png" for role in ("D", "R"))
            self.assertEqual(first.read_bytes(), other.read_bytes())
            with Image.open(first) as image:
                self.assertEqual(image.size, (8, 2))
                self.assertEqual(image.getpixel((0, 0)), (2, 2, 129))
                self.assertEqual(image.getpixel((7, 1)), (5, 3, 129))
            self.assertEqual(json.loads((root / "key.json").read_text())["residents"][0]["id"], 7)
            eyes = []
            for i in range(4):
                frame = Path(tmp, f"look-{i}.png")
                Image.new("RGB", (8, 6), (i, 2, 145)).save(frame)
                frame.with_suffix(".json").write_text(json.dumps({"sha256": capture.city_capture.digest(frame), "frameSeal": "b"}))
                eyes.append(frame)
            self.assertEqual(packets.join(eyes, (4, 2), Path(tmp, "looks.png"))["columns"], 2)
            with Image.open(Path(tmp, "looks.png")) as looks:
                self.assertEqual(looks.size, (8, 4))
                self.assertEqual([looks.getpixel((x, y))[0] for y in (0, 2) for x in (0, 4)], list(range(4)))
            photo.write_bytes(b"stale")
            with self.assertRaisesRegex(ValueError, "changed during assembly"):
                packets.join([photo], (4, 2), first)

    def test_a_blocked_camera_is_reported(self):
        found = copy.deepcopy(self.found)
        found[8]["back"] = {"missing": "wall", "lens": "play"}
        _, missing = capture.shot_list(self.rows, found, ("epic",), ("noon",), capture.GROUPS)
        self.assertEqual(missing, [(8, "back", "wall")])

    def test_scripts_fit_the_loader_and_only_use_the_typed_switches(self):
        seen = 0
        for preset, lens, some in capture.launches(self.shots):
            self.assertLessEqual(len({s["id"] for s in some}), capture.PEOPLE_PER_LAUNCH)
            self.assertEqual({s["lens"] for s in some}, {lens})
            for data, part in capture.split(some, preset, "test"):
                self.assertLessEqual(len(capture.city_capture.script_text(data)), capture.city_capture.MAX_SCRIPT_BYTES)
                ops = {s["op"] for s in data["steps"]}
                self.assertNotIn("exec_console", ops)
                self.assertIn("resident_face", ops)
                pictures = [s for s in data["steps"] if s["op"] == "capture_screenshot"]
                self.assertEqual([s["output"] for s in pictures], data["evidence"])
                self.assertEqual([s["residentId"] for s in pictures], [shot["id"] for shot in part])
                seen += len(part)
        self.assertEqual(seen, len(self.shots))

    def test_distance_pair_starts_a_new_session_together(self):
        for number, pairs in capture.LOD_PAIRS.items():
            for first, second in pairs:
                a, b = (next(s for s in self.shots if s["id"] == (number or 1) and s["view"] == f"lod{cm}")
                        for cm in (first, second))
                self.assertTrue(capture.approach(a, b))
                self.assertFalse(capture.approach(a, dict(b, id=200)))
                budget = capture.city_capture.SESSION_TICKS - capture.city_capture.VIEW_TICKS
                steps = capture.steps_for([a, b], [budget])
                self.assertEqual([s["op"] for s in steps if s["op"] in ("start_session", "capture_screenshot")],
                                 ["start_session", "capture_screenshot", "capture_screenshot"])

    def test_distance_pair_stays_together_at_the_loader_limit(self):
        row = [s for s in self.shots if s["id"] == 1 and s["preset"] == "epic" and s["condition"] == "noon"]
        views = [next(s for s in row if s["view"] == v) for v in ("figure", "lod780", "lod820", "back")]
        for order in (views, views[1:]):
            size = len(capture.city_capture.script_text(capture.script("check-0", order, "epic")))
            with mock.patch.object(capture.city_capture, "MAX_SCRIPT_BYTES", size - 1):
                parts = capture.split(order, "epic", "check")
                self.assertEqual([s for _, part in parts for s in part], order)
                self.assertTrue(any(views[1] in part and views[2] in part for _, part in parts))

    def test_distance_cache_needs_both_images_from_the_same_session(self):
        pair = [s for s in self.shots if s["id"] == 1 and s["view"] in ("lod780", "lod820")]
        start = dict(runId="test", checkId="script", weatherHistory=[{"frameId": 10}],
                     weatherHistoryTruncated=False, frameId=780)
        after = dict(start, frameId=858)
        self.assertTrue(capture.same_session(start, after))
        for diff in (dict(runId="other"), dict(checkId="another"), dict(frameId=770), dict(weatherHistory=[]),
                     dict(weatherHistoryTruncated=True), dict(weatherHistory=[{"frameId": 790}])):
            self.assertFalse(capture.same_session(start, dict(after, **diff)))
        seals = {r["id"]: "mesh" for r in self.rows}
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(capture, "OUT", Path(tmp)):
            folder = capture.folder(pair[0])
            folder.mkdir(parents=True)
            for n, s in enumerate(pair):
                file = folder / f"{s['view']}__noon.png"
                file.write_bytes(b"pixels")
                state = dict(self.PORTER["resident"], lod=n, garmentLod=n)
                rec = dict(game=dict(self.PORTER, **(after if n else start), resident=state),
                           sha256=capture.city_capture.digest(file), frameSeal=capture.frame_seal(s, self.BUILD, seals, self.rows))
                file.with_suffix(".json").write_text(json.dumps(rec), encoding="utf-8")
                self.assertEqual(capture.reusable(pair, self.BUILD, seals, self.rows), [bool(n)] * 2)
            rec["game"]["weatherHistory"] = [{"frameId": 790}]
            file.with_suffix(".json").write_text(json.dumps(rec), encoding="utf-8")
            self.assertEqual(capture.reusable(pair, self.BUILD, seals, self.rows), [False, False])

    def test_each_picture_holds_its_own_face(self):
        some = [s for s in self.shots if s["id"] == 1 and s["preset"] == "epic" and s["condition"] == "noon"
                and s["lens"] == "face"]
        face, held = None, {}
        for step in capture.steps_for(some, [0]):
            if step["op"] == "resident_face":
                face = (step["x"], step["yaw"], step["pitch"])
            if step["op"] == "capture_screenshot":
                held[step["output"].split("-", 3)[3].split("__")[0]] = face
        self.assertEqual(held, {"portrait": (0, 0, 0), **{f"eyes-{k}": v for k, v in capture.EYES.items()}})

    BUILD = {"commit": "a", "gameModuleSha256": "g", "citySha256": "c", "sharedSha256": "s"}
    PORTER = {"captureMethod": "offscreenViewport",
              "resident": {"id": 1, "held": True, "blink": 0, "lookYawDeg": 0, "lookPitchDeg": 0,
                           "forcedLod": -1, "lod": 0, "garmentLod": 0, "shapesMatch": True}}

    def test_a_shot_needs_the_settled_face_and_level_of_its_subject(self):
        self.assertEqual(self.launched(self.GOOD, game={"resident": None}), 0)
        self.assertEqual(self.launched(self.GOOD, game={"captureMethod": "sceneCapture"}), 0)
        for key, wrong in (("id", 2), ("id", True), ("held", False), ("blink", .5), ("lookYawDeg", -25),
                           ("lookPitchDeg", math.nan), ("forcedLod", 0), ("lod", 1), ("garmentLod", 1), ("shapesMatch", False)):
            state = {**self.PORTER["resident"], key: wrong}
            with self.subTest(key=key, wrong=wrong):
                self.assertEqual(self.launched(self.GOOD, game={"resident": state}), 0)
        with mock.patch.object(capture, "TRIAL", True):
            self.assertEqual(self.launched(self.GOOD, game={"resident": dict(self.PORTER["resident"], shapesMatch=False)}), 1)

    def test_forced_levels_and_the_low_eye_view(self):
        for view, preset, forced, level, blink in (("level0", "epic", 0, 0, 0), ("level1", "epic", 1, 1, 0),
                                                   ("level2", "epic", 2, 2, 0), ("eyes-closed", "low", -1, 1, 1)):
            shot = next(s for s in self.shots if s["view"] == view and s["preset"] == preset)
            state = dict(self.PORTER["resident"], forcedLod=forced, lod=level, garmentLod=level, blink=blink, shapesMatch=level < 2)
            capture.check_resident(shot, dict(self.PORTER, resident=state))
            with self.assertRaisesRegex(ValueError, "resident lod"):
                capture.check_resident(shot, dict(self.PORTER, resident=dict(state, lod=(level + 1) % 3)))
        portrait = dict(self.shots[0], farCm=1000)
        self.assertEqual(capture.expected_level(portrait), 0)
        self.assertEqual(capture.expected_level(dict(portrait, lens="play")), 1)

    def test_distance_pairs_really_cross_the_imported_switches(self):
        for row in self.rows:
            number = row["id"]
            pairs = capture.LOD_PAIRS.get(number, capture.LOD_PAIRS[0])
            switches = capture.importer.FARTHER.get(number, capture.importer.SWITCH)
            for index, ((near, far), at) in enumerate(zip(pairs, switches, strict=True)):
                self.assertLess(near, at)
                self.assertGreater(far, at)
                for cm, level in ((near, index), (far, index + 1)):
                    shot = next(s for s in self.shots if s["id"] == number and s["view"] == f"lod{cm}")
                    state = dict(self.PORTER["resident"], id=number, lod=level, garmentLod=level, shapesMatch=level < 2)
                    capture.check_resident(shot, dict(self.PORTER, resident=state))
                    with self.assertRaisesRegex(ValueError, "resident lod"):
                        capture.check_resident(shot, dict(self.PORTER, resident=dict(state, lod=(level + 1) % 3)))

    def test_level_views_share_one_camera_and_force_each_level(self):
        some = [s for s in self.shots if s["id"] == 1 and s["view"] in capture.LEVELS]
        level, held, poses = None, {}, set()
        for step in capture.steps_for(some, [0]):
            level = step["speed"] if step["op"] == "resident_lod" else level
            if step["op"] == "set_camera_pose":
                poses.add((step["x"], step["y"], step["z"], step["yaw"], step["pitch"]))
            if step["op"] == "capture_screenshot":
                held[step["output"].split("-", 3)[3].split("__")[0]] = level
        self.assertEqual(held, {"level0": 0, "level1": 1, "level2": 2})
        self.assertEqual(len(poses), 1)

    def test_the_seal_covers_all_that_shows(self):
        shot = dict(self.shots[0], pose=[0., 0., 150., 0., 0.], lens="play")
        cast = [dict(r, feetCm=[200. if r["id"] == shot["id"] else -5000., 0., 0.]) for r in self.rows]
        seals = {r["id"]: "mesh" for r in cast}
        base = capture.frame_seal(shot, self.BUILD, seals, cast)
        self.assertEqual(base, capture.frame_seal(shot, {**self.BUILD, "commit": "b"}, seals, cast))
        for key in ("gameModuleSha256", "citySha256", "sharedSha256"):
            self.assertNotEqual(base, capture.frame_seal(shot, {**self.BUILD, key: "new"}, seals, cast), key)
        other = next(i for i, r in enumerate(cast) if r["id"] != shot["id"])
        behind = [dict(r, feetCm=[-900., 0., 0.]) if i == other else r for i, r in enumerate(cast)]
        ahead = [dict(r, feetCm=[900., 50., 0.]) if i == other else r for i, r in enumerate(cast)]
        self.assertEqual(base, capture.frame_seal(shot, self.BUILD, seals, behind))
        self.assertNotEqual(base, capture.frame_seal(shot, self.BUILD, seals, ahead))
        self.assertNotEqual(base, capture.frame_seal(shot, self.BUILD, {**seals, shot["id"]: "new"}, cast))

    def test_the_seal_holds_the_hour_and_the_waits_and_not_their_names(self):
        shot, seals, noon = self.shots[0], {r["id"]: "mesh" for r in self.rows}, capture.city_capture.CONDITIONS["noon"]
        seal = lambda: capture.frame_seal(shot, self.BUILD, seals, self.rows)
        base = seal()
        self.assertEqual(shot["condition"], "noon")
        for other in ((16.0, *noon[1:]), (noon[0], 2, *noon[2:]), (*noon[:2], 5, noon[3]), (*noon[:3], 2)):
            with mock.patch.dict(capture.city_capture.CONDITIONS, noon=other):
                self.assertNotEqual(base, seal(), other)
        for owner, name in ((capture.city_capture, "SETTLE_FRAMES"), (capture, "NEXT_FRAMES"), (capture, "FACE_FRAMES")):
            with mock.patch.object(owner, name, 1):
                self.assertNotEqual(base, seal(), name)
        with mock.patch.dict(capture.UPSCALE, sharpness=0.):
            self.assertNotEqual(base, seal())
        self.assertEqual(base, seal())

    def test_shared_inputs_hold_the_files_the_reviewers_named(self):
        city_paths = {p.relative_to(capture.ROOT).as_posix() for p in capture.city_files()}
        self.assertLessEqual({"Config/DefaultEngine.ini", "Content/Data/Crossings/Atmosphere.json",
                              "Content/Maps/L_ShuangjinCrossings.umap"}, city_paths)
        self.assertNotIn("Content/Data/Residents.json", city_paths)
        seen = []
        with mock.patch.object(capture, "hashed", side_effect=lambda paths: seen.extend(paths) or {}), \
                mock.patch.object(capture.city_capture, "game_modules", return_value="g"):
            capture.build_inputs()
        self.assertIn(capture.ASSETS / "Textures/T_SJ2_Eye_D.uasset", seen)

    def test_ready_and_verified_only_with_the_same_seal_and_bytes(self):
        shot, seals = self.shots[0], {r["id"]: "mesh" for r in self.rows}
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(capture, "OUT", Path(tmp)), \
                mock.patch.object(capture, "people_seals", return_value=seals), \
                mock.patch.object(capture, "cameras", return_value=self.found):
            place = capture.folder(shot)
            place.mkdir(parents=True)
            picture = place / f"{shot['view']}__{shot['condition']}.png"
            picture.write_bytes(b"picture")
            wanted = capture.frame_seal(shot, self.BUILD, seals, self.rows)
            record = {"frameSeal": wanted, "sha256": capture.city_capture.digest(picture), "build": self.BUILD}
            picture.with_suffix(".json").write_text(json.dumps(record), encoding="utf-8")
            self.assertFalse(capture.is_ready(shot, wanted))
            picture.with_suffix(".json").write_text(json.dumps(dict(record, game=self.PORTER)), encoding="utf-8")
            self.assertTrue(capture.is_ready(shot, wanted))
            self.assertFalse(capture.is_ready(shot, "other"))
            for change, kept in (({}, True), ({"commit": "b"}, True), ({"gameModuleSha256": "new"}, False),
                                 ({"sharedSha256": "new"}, False), ({"citySha256": "new"}, False)):
                with mock.patch.object(capture, "build_inputs", return_value={**self.BUILD, **change}):
                    self.assertEqual(picture in capture.verified(self.rows), kept, change)
            picture.write_bytes(b"changed")
            with mock.patch.object(capture, "build_inputs", return_value=self.BUILD):
                self.assertEqual(capture.verified(self.rows), set())

    def test_the_manifest_leaves_out_a_picture_of_another_game_build(self):
        shot, seals = dict(self.shots[0]), {r["id"]: "mesh" for r in self.rows}
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(capture, "ROOT", Path(tmp)), mock.patch.object(capture, "people_seals", return_value=seals), \
                mock.patch.object(capture, "cameras", return_value=self.found), mock.patch.object(capture, "board"), \
                mock.patch("builtins.print"), mock.patch.object(capture, "OUT", Path(tmp, "out")):
            capture.folder(shot).mkdir(parents=True)
            picture = capture.folder(shot) / f"{shot['view']}__{shot['condition']}.png"
            picture.write_bytes(b"picture")
            picture.with_suffix(".json").write_text(json.dumps({
                "frameSeal": capture.frame_seal(shot, self.BUILD, seals, self.rows), "build": self.BUILD,
                "sha256": capture.city_capture.digest(picture), "game": self.PORTER}), encoding="utf-8")
            person = capture.OUT / "sheets/01_Porter_epic.jpg"
            district = capture.OUT / "sheets/D1_noon_epic.jpg"
            person.parent.mkdir(parents=True)
            for modules, count in (("g", 1), ("new", 0)):
                person.touch()
                district.touch()
                with mock.patch.object(capture, "build_inputs", return_value={**self.BUILD, "gameModuleSha256": modules}), \
                        mock.patch.object(capture, "tile"):
                    capture.sheets(self.rows)
                self.assertEqual(person.exists(), bool(count))
                self.assertEqual(district.exists(), bool(count))
                listed = json.loads(Path(tmp, "out/manifest.json").read_text(encoding="utf-8"))["pictures"]
                self.assertEqual(len(listed), count)

    GOOD = "Load map complete /Game/Maps/L_ShuangjinCrossings\nLogMurimGame: 24 residents stand in the city\n" \
           "LogMurimGame: Playtest script finished: PASS\n"

    def launched(self, log, code=0, game=None, later=None):
        """Pictures kept after a launch of one portrait that ends with this log and record."""
        shot, seals = next(s for s in self.shots if s["view"] == "portrait"), {r["id"]: "mesh" for r in self.rows}
        x, y, z, yaw, pitch = shot["pose"]
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)

            def launch(args, name, env, success=""):
                from PIL import Image
                run_id = next(a for a in args if a.startswith("-PlaytestRunId=")).partition("=")[2]
                Image.new("RGB", (2560, 1440), (90, 90, 90)).save(tmp / capture.raw_name(shot))
                (tmp / capture.raw_name(shot)).with_suffix(".meta.json").write_text(json.dumps({
                    "filename": capture.raw_name(shot), "checkId": "XR-epic-face-0", "runId": run_id,
                    "effectivePreset": "Epic", "observedBackbufferWidth": 2560, "observedBackbufferHeight": 1440,
                    "screenPercentageActual": 100, "lensBlocked": False, "weather": {"state": "Clear", "blendAlpha": 1},
                    "clock": {"year": 1, "season": 0, "day": 3, "tickInDay": 21604},
                    "cameraPose": {"eyeXCm": x, "eyeYCm": y, "eyeZCm": z, "yawDeg": yaw, "pitchDeg": pitch, "fovDeg": 24.},
                    **self.PORTER, **(game or {})}), encoding="utf-8")
                (tmp / name).write_text(log, encoding="utf-8")
                return code

            with mock.patch.object(capture, "OUT", tmp / "out"), mock.patch.object(capture, "LOGS", tmp), \
                    mock.patch.object(capture.city_capture, "HOOK_OUT", tmp), \
                    mock.patch.object(capture.city_capture, "launch", side_effect=launch), \
                    mock.patch.object(capture.city_capture, "write"), mock.patch("builtins.print"), \
                    mock.patch.object(capture, "build_inputs", return_value=later or self.BUILD), \
                    mock.patch.object(capture, "people_seals", return_value=seals):
                kept = capture.run("epic", "face", [shot], self.BUILD, seals, self.rows)
                self.assertEqual(len(list((tmp / "out").rglob("*.png"))), kept)
                return kept

    def test_a_good_launch_is_kept(self):
        self.assertEqual(self.launched(self.GOOD), 1)
        self.assertEqual(self.launched(self.GOOD, later={**self.BUILD, "commit": "b"}), 1)

    def test_nothing_is_kept_from_a_launch_that_failed(self):
        done = "LogMurimGame: Playtest script finished: PASS\n"
        for name, log, code in (("failed script", self.GOOD.replace("PASS", "FAIL"), 0),
                                ("one failed of two", self.GOOD + "Playtest script finished: FAIL\n", 0),
                                ("missing script", self.GOOD.replace(done, ""), 0),
                                ("rejected atmosphere", self.GOOD + "City atmosphere rejected (range)\n", 0),
                                ("exit code", self.GOOD, 1),
                                ("one person without assets", self.GOOD.replace("24 residents", "23 residents"), 0),
                                ("wrong map", self.GOOD.replace("Crossings", ""), 0)):
            self.assertEqual(self.launched(log, code), 0, name)
        self.assertEqual(self.launched(self.GOOD, later={**self.BUILD, "sharedSha256": "new"}), 0)

    def test_nothing_is_kept_or_written_when_somebody_moved_meanwhile(self):
        other = [dict(r, yawDeg=r["yawDeg"] + 5) if r["id"] == 22 else r for r in self.rows]
        with mock.patch.object(capture, "on_disk", return_value=other):
            self.assertEqual(self.launched(self.GOOD), 0)
            with mock.patch.object(capture, "verified") as verified, mock.patch("builtins.print"):
                self.assertFalse(capture.sheets(self.rows))
                verified.assert_not_called()

    def test_the_wrong_day_is_refused(self):
        self.assertEqual(self.launched(self.GOOD, game={"clock": {"year": 1, "season": 0, "day": 4, "tickInDay": 21604}}), 0)

    def test_a_missing_portrait_fails_the_run_and_a_missing_distance_does_not(self):
        for view, code in (("portrait", 1), ("figure", 1), ("lod1550", 0)):
            found = copy.deepcopy(self.found)
            found[8][view] = {"missing": "wall", "lens": "play"}
            with mock.patch.object(capture, "cameras", return_value=found), mock.patch("builtins.print"), \
                    mock.patch.object(capture, "people_seals", return_value={r["id"]: "mesh" for r in self.rows}), \
                    mock.patch("sys.argv", ["capture", "--dry-run"]):
                self.assertEqual(capture.main(), code, view)

    def test_refuses_the_wrong_lens(self):
        shot = next(s for s in self.shots if s["view"] == "portrait")
        x, y, z, yaw, pitch = shot["pose"]
        game = {"filename": "a.png", "checkId": "c", "runId": "r", "effectivePreset": "Epic",
                "observedBackbufferWidth": 2560, "observedBackbufferHeight": 1440, "screenPercentageActual": 100,
                "lensBlocked": False,
                "cameraPose": {"eyeXCm": x, "eyeYCm": y, "eyeZCm": z, "yawDeg": yaw, "pitchDeg": pitch, "fovDeg": 75}}
        with self.assertRaisesRegex(ValueError, "lens is 75"):
            capture.check(shot, Path("a.png"), game, "c", "r")
        with self.assertRaisesRegex(ValueError, "lensBlocked"):
            capture.check(shot, Path("a.png"), {**game, "lensBlocked": True}, "c", "r")

    def test_sees_textures_that_were_still_being_built(self):
        line = "LogTexture: Display: Building texture TwoD: {} (TFO_BC7, 4096x4096 x1x1x1)"
        log = "\n".join((line.format("/Game/Characters/Residents/Textures/T_SJ2_Cook_D.T_SJ2_Cook_D"),
                         line.format("/Game/Shuangjin/Textures/T_Wall.T_Wall"), "Playtest script finished: PASS"))
        ready = "LogMurimGame: Crossings ready: shaders 0, texbuild 0\n"
        self.assertEqual(capture.textures_built(log), 1)
        self.assertEqual(capture.textures_built(ready + log), 1)
        self.assertEqual(capture.textures_built(log + "\n" + ready), 0)  # the hook has waited for this one

    def test_a_level_change_is_seen_from_one_side(self):
        """Both pictures of a pair come from the same angle, or neither exists."""
        row = next(r for r in self.rows if r["key"] == "Watchman")
        near, far = (capture.camera(name, row, PEOPLE["Watchman"]) for name in ("lod780", "lod820"))
        self.assertEqual(near["sideDeg"], far["sideDeg"])
        self.assertAlmostEqual(far["farCm"] - near["farCm"], 40, delta=1)
        only_near = lambda name, dist, *rest: {"missing": "wall"} if dist == 820 else {"pose": [0.] * 5, "sideDeg": 0}
        with mock.patch.object(capture, "pose_at", side_effect=only_near):
            for name in ("lod780", "lod820"):
                self.assertIn("missing", capture.camera(name, row, PEOPLE["Watchman"]))

    def test_two_people_change_version_at_their_own_distances(self):
        seen = {n: sorted(int(s["view"][3:]) for s in self.shots if s["id"] == n and s["view"].startswith("lod"))
                for n in (1, 3, 24)}
        self.assertEqual(seen, {1: [780, 820, 1550, 1650], 3: [1550, 1650, 2350, 2450], 24: [780, 820, 3100, 3300]})
        for one, two in capture.PARTNER.items():
            self.assertEqual(capture.PARTNER[two], one)

    def test_closed_eyes_through_the_lens_of_the_game(self):
        some = [s for s in self.shots if s["id"] == 1 and s["view"].startswith("shoulder") and s["condition"] == "noon"]
        self.assertEqual({s["view"]: (s["lens"], capture.face(s)[0]) for s in some},
                         {"shoulder": ("play", 0), "shoulder-closed": ("play", 1)})
        self.assertEqual(len({tuple(s["pose"]) for s in some}), 1)

    def test_transition_distances_use_the_extended_mesh_bounds(self):
        # The instructor's staff puts the centre 36 cm behind the feet. Measuring to her
        # stance instead leaves both 7.8 m and 8.2 m on LOD1 when arriving from afar.
        for row in (r for r in self.rows if r["id"] in (11, 15, 24)):
            key = row["key"]
            mesh = next(m for m in json.loads(capture.importer.GAME.read_text(encoding="utf-8"))["residents"]
                        if m["key"] == key)
            ext = mesh["widenedCm"]
            c = np.array(mesh["centreCm"]) + (np.array(ext["positive"]) - ext["negative"]) / 2
            origin = capture.turned([c], dict(row, yawDeg=row["yawDeg"] - 90))[0]
            for cm in (780, 820):
                shot = capture.camera(f"lod{cm}", row, PEOPLE[key])
                self.assertAlmostEqual(np.linalg.norm(np.array(shot["pose"][:3]) - origin), cm, delta=.01)
                self.assertEqual(shot["farCm"], cm)

    def test_a_real_camera(self):
        """The Constable's portrait and figure from the city itself: the distance of VIEWS, aimed at him, and really in
        front of him."""
        row = next(r for r in self.rows if r["key"] == "Constable")
        for view in ("portrait", "figure"):
            cam = capture.camera(view, row, PEOPLE["Constable"])
            far, (x, y, z, yaw, pitch) = capture.VIEWS[view][1], cam["pose"]
            self.assertAlmostEqual(cam["farCm"], far, delta=8, msg=view)
            gap = np.array(row["feetCm"][:2]) - (x, y)
            self.assertLess(abs(math.remainder(math.degrees(math.atan2(gap[1], gap[0])) - yaw, 360)), 4)
            self.assertLess(abs(math.remainder(yaw + 180 - row["yawDeg"] - cam["sideDeg"], 360)), 6)
            if view == "portrait":
                self.assertGreaterEqual(capture.head_px({**cam, "preset": "low"}), 500)
        scribe = next(r for r in self.rows if r["key"] == "Scribe")
        self.assertIn("missing", capture.camera("lod1550", scribe, PEOPLE["Scribe"]))  # her room ends before 15 m

    def test_faces_are_large_enough(self):
        for shot in self.shots:
            if shot["view"] == "portrait":
                self.assertGreaterEqual(capture.head_px(shot), 500)


if __name__ == "__main__":
    unittest.main()
