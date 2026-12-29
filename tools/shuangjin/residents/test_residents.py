"""T-ART-21 and the tools around it. Needs the staged city meshes, but no game and no person's mesh."""
import copy
import json
import math
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from tools.shuangjin.residents import build_data, capture, city, survey

PEOPLE = survey.bodies()
PLACES = {p["key"]: p for p in survey.load()}


def moved(key, **change):
    return {**copy.deepcopy(PLACES[key]), **change}


def wrong(place):
    return " | ".join(survey.faults(survey.survey(place, PEOPLE[place["key"]]), place))


class Places(unittest.TestCase):
    def test_all_24_keep_every_rule(self):
        results = survey.check(survey.load())
        self.assertEqual({row["key"]: faults for row, faults in results if faults}, {})
        self.assertEqual([row["id"] for row, _ in results], list(range(1, 25)))


class BadPlaces(unittest.TestCase):
    """Every rule has to catch a place that breaks it."""

    def test_floating_and_sunk(self):
        x, y, z = PLACES["Watchman"]["feetCm"]
        for off in (-4, 4):
            self.assertIn("soles are", wrong(moved("Watchman", feetCm=[x, y, z + off])))

    def test_inside_a_wall(self):
        self.assertIn("wall SM_House_D5_02", wrong(moved("WaterCarrier", feetCm=[8330, -12330, 1679.5])))

    def test_on_the_cart_lane_and_its_middle(self):
        text = wrong(moved("Porter", feetCm=[-13600, -4833, 200.0]))
        self.assertIn("cart ST-00a", text)
        self.assertIn("route ST-00a", text)

    def test_in_a_doorway_the_hero_cannot_pass(self):
        x, y, z = next(at for name, at, _ in city.doors() if name == "D6-01_Door_01")
        self.assertIn("door D6-01_Door_01", wrong(moved("Attendant", feetCm=[x, y, 2060.])))

    def test_beside_a_stair(self):
        name, foot, head, _ = next(s for s in city.stairs() if s[0] == "tower-timber-upper")
        self.assertIn(f"stair {name}", wrong(moved("SignalKeeper", feetCm=[*head[:2], 3280.])))

    def test_in_the_dark(self):
        self.assertIn("lux of lamp light", wrong(moved("Pilot", feetCm=[-18200, -4150, 200.])))

    def test_a_lamp_that_only_the_table_knows_gives_no_light(self):
        """The city's own Fill rows never reach the map. The first Porter stood in the dark below one."""
        self.assertIn("only 0.0 lux", wrong(moved("Porter", feetCm=[-13408, -4520, 199.9], yawDeg=-90)))

    def test_right_under_a_lamp(self):
        """Here the first Broker's face burned out."""
        self.assertIn("burns out", wrong(moved("Broker", feetCm=[5649, -23812, 1820.7])))

    def test_only_the_named_two_may_break_a_light_rule(self):
        self.assertEqual([k for k, p in PLACES.items() if "dimAtNight" in p or "brightAtNight" in p],
                         ["Shipwright", "Attendant"])

    def test_a_shut_door_hides_a_person(self):
        name, (x, y, z), _ = next(d for d in city.doors() if d[0] == "D6-01_Door_01")
        self.assertIn(name, city.blocked((x, y - 150, z + 150), (x, y + 150, z + 150)))

    def test_in_another_district(self):
        self.assertIn("stands in D6 and not in D1", wrong(moved("Porter", feetCm=PLACES["Watchman"]["feetCm"])))

    def test_too_close_to_each_other(self):
        x, y, z = PLACES["Runner"]["feetCm"]
        out = survey.together([PLACES["Runner"], moved("Pilot", feetCm=[x + 90, y, z])], PEOPLE)
        self.assertIn("Pilot is", out[4][0])
        self.assertIn("Runner is", out[2][0])

    def test_five_in_one_view(self):
        x, y, z = 6688., -1320., 1000.3  # the open floor of the practice yard
        crowd = [moved("Instructor", feetCm=[x, y, z], yawDeg=180)] + [moved(k, feetCm=[x + 200, y + side, z])
                                          for k, side in zip(("Porter", "Pilot", "Cook", "Broker"), (-300, -150, 150, 300))]
        self.assertIn("5 people share the view", " ".join(survey.together(crowd, PEOPLE)[15]))

    def test_cutting_off_a_corner(self):
        """A room with one gap, and a person in the gap."""
        spot = city.Spot.__new__(city.Spot)
        size, step = 450, 5.
        grid = np.stack(np.meshgrid(np.arange(-size, size, step), np.arange(-size, size, step)), -1).reshape(-1, 2)
        wall = np.array([(x, y, 100.) for x in np.arange(-size, size, step) for y in (0.,) if abs(x) > 60])
        spot.__dict__["points"] = (np.r_[np.c_[grid, np.zeros(len(grid))], wall],
                                   np.r_[np.ones(len(grid)), np.zeros(len(wall))], np.zeros(len(grid) + len(wall), int))
        spot.rows = [{"mesh": "room", "isSolid": True, "table": "houses"}]
        body = PEOPLE["Scribe"]
        shut = survey.passage({"feetCm": [0, 0, 0], "yawDeg": 90}, body, spot)
        self.assertGreater(shut["cutOffM2"], 5)
        self.assertLess(survey.passage({"feetCm": [0, 250, 0], "yawDeg": 90}, body, spot)["cutOffM2"], .3)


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
        cam = {"pose": [1., 2., 3., 4., 5.], "sideDeg": 0, "farCm": 200.}
        cls.found = {r["id"]: {name: {**cam, "lens": rule[0]} for name, rule in capture.VIEWS.items()} for r in cls.rows}
        cls.shots, _ = capture.shot_list(cls.rows, cls.found, ("epic", "low"), ("noon", "night"), capture.GROUPS, rain=True)

    def test_every_person_has_every_view(self):
        noon, night, low, rain = 1 + 7 + 1 + 1 + 1 + 5, 3, 2 * 2 + 2, 2
        per_person = noon + night + low + rain
        self.assertEqual(len(self.shots), 24 * per_person)
        self.assertEqual(len({capture.raw_name(s) for s in self.shots}), len(self.shots))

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
                self.assertEqual([s["output"] for s in data["steps"] if s["op"] == "capture_screenshot"], data["evidence"])
                seen += len(part)
        self.assertEqual(seen, len(self.shots))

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

    def test_ready_only_with_the_same_inputs_and_bytes(self):
        shot = self.shots[0]
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(capture, "OUT", Path(tmp)):
            place = capture.folder(shot)
            place.mkdir(parents=True)
            picture = place / f"{shot['view']}__{shot['condition']}.png"
            picture.write_bytes(b"picture")
            wanted = capture.frame_seal(shot, {"commit": "a", "maps": "m"}, "person")
            picture.with_suffix(".json").write_text(json.dumps(
                {"frameSeal": wanted, "sha256": capture.city_capture.digest(picture)}), encoding="utf-8")
            self.assertTrue(capture.is_ready(shot, wanted))
            self.assertEqual(wanted, capture.frame_seal(shot, {"commit": "b", "maps": "m"}, "person"))
            self.assertFalse(capture.is_ready(shot, capture.frame_seal(shot, {"commit": "a", "maps": "n"}, "person")))
            self.assertFalse(capture.is_ready(shot, capture.frame_seal(shot, {"commit": "a", "maps": "m"}, "other")))
            picture.write_bytes(b"changed")
            self.assertFalse(capture.is_ready(shot, wanted))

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
        self.assertEqual(capture.textures_built(log), 1)

    def test_faces_are_large_enough(self):
        for shot in self.shots:
            if shot["view"] == "portrait":
                self.assertGreaterEqual(capture.head_px(shot), 500)


if __name__ == "__main__":
    unittest.main()
