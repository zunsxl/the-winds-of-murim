"""Check the residents' importer, its sources and its records without starting Unreal or Blender."""

import json
import math
import re
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_fits  # noqa: E402
import import_residents as res  # noqa: E402

try:
    import numpy as np
except ImportError:
    np = None

LAB = ROOT / "tools/dcc/shuangjin_r2/engine"
DELIVERED = (res.STAGE / "FBX").is_dir()


def fetched(path):
    """False for a Git LFS pointer, which stands in for a file that was not downloaded."""
    return path.is_file() and path.stat().st_size > 1024


class Plan(unittest.TestCase):
    def test_people_are_taken_in_small_groups(self):
        self.assertEqual(res.batches(range(1, 10)), [[1, 2, 3, 4], [5, 6, 7, 8], [9]])

    def test_only_the_24_residents_and_known_steps(self):
        for wrong in (["--ids", "25"], ["paint"]):
            with mock.patch.object(sys, "stderr"), self.assertRaises(SystemExit):
                res.main(wrong)

    def test_a_failed_session_stops_the_rest(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(res, "check_sources", return_value={}), \
                mock.patch.object(res, "roster", return_value={i: "Key" for i in res.IDS}), \
                mock.patch.object(res, "joint_file", return_value=Path(__file__)), \
                mock.patch.object(res, "SCRATCH", Path(tmp)), mock.patch.object(res, "launch", return_value=False) as launch:
            self.assertEqual(res.main(["import"]), 1)
        launch.assert_called_once()


class Log(unittest.TestCase):
    def test_only_a_clean_finished_session_passes(self):
        done, none = ["LogPython: [RES] COMPLETE"], lambda lines: {}
        self.assertEqual(res.session_faults(done, none), [])
        self.assertEqual(len(res.session_faults([], none)), 1)
        self.assertEqual(len(res.session_faults(["LogPython: Error: x", *done], none)), 1)
        self.assertIn("M_SJ2_Eye", res.session_faults(done, lambda lines: {"M_SJ2_Eye": ["unknown input"]})[0])


class Repairs(unittest.TestCase):
    """resident_fits: one place on one person each, compiled into the shared surfaces."""

    def folder(self, tmp, **files):
        for name, text in files.items():
            (Path(tmp) / f"{name}.py").write_text(text, encoding="utf8")
        return Path(tmp)

    def test_values_and_code_are_read_per_person(self):
        with tempfile.TemporaryDirectory() as tmp:
            fits, own = res.read_fits(self.folder(tmp, r07="OWN = {'Hemp': dict(Gloss=2.)}\nFIT = {'Hemp': dict(move=' o.z = 1; ')}",
                                                  notes="raise SystemExit"))
            self.assertEqual((fits, own), ({(7, "Hemp"): {"move": "o.z = 1;"}}, {7: {"Hemp": {"Gloss": 2.}}}))
            with self.assertRaisesRegex(ValueError, "unknown stages"):
                res.read_fits(self.folder(tmp, r08="FIT = {'Hemp': dict(moves='')}"))

    def test_every_instance_picks_its_own_case(self):
        fits, values = res.read_fits()[0], res.person_values()
        numbers = {key: values[key[0]][key[1]]["Fit"] for key in fits}
        self.assertEqual(len(set(numbers.values())), len(numbers))
        self.assertEqual({(i, slot) for i, slots in values.items() for slot, v in slots.items() if "Fit" in v}, set(fits))
        materials, _ = lab_recipe()
        materials.FITS = fits
        for (person, slot), stages in fits.items():
            self.assertEqual(materials.fit_number(person, slot), numbers[person, slot])
            family = materials.fit_family(slot)
            for stage in stages:
                self.assertIn((numbers[person, slot], person, slot), [row[:3] for row in materials.fitted(family, stage)])
                self.assertIn(stage, ("cut",) if family == "Lock" else ("move", "mask", "paint", "bend") if family == "Body" else ("move", "paint", "bend"))
        with self.assertRaises(ValueError):
            materials.fit_family("Eye")

    def test_a_changed_repair_changes_the_stamp_of_its_surface_alone(self):
        materials, _ = lab_recipe()
        materials.FITS = {(7, "Hemp"): {"paint": "c = 0;"}}
        tile, body = materials.fit_stamp("Tile"), materials.fit_stamp("Body")
        materials.FITS = {(7, "Hemp"): {"paint": "c = 1;"}}
        self.assertNotEqual(materials.fit_stamp("Tile"), tile)
        self.assertEqual(materials.fit_stamp("Body"), body)
        self.assertEqual(body, materials.fit_stamp(""))

    @unittest.skipUnless(check_fits.compiler(), "dxc.exe is not here")
    def test_every_repair_compiles(self):
        tool = check_fits.compiler()
        self.assertTrue(check_fits.fault(tool, "paint", "c = nothing;"))
        for (person, slot), stages in res.read_fits()[0].items():
            for stage, text in stages.items():
                self.assertEqual(check_fits.fault(tool, stage, text), "", (person, slot, stage))


class Vertices(unittest.TestCase):
    """resident_fits/aside.py: load and tools fold away while a clip shows them as meshes of their own, and cloth rests on a seat."""

    LAST = res.fit_file(res.FITS / "aside.py")

    def test_the_slots_are_free_and_the_lab_has_none(self):
        materials, _ = lab_recipe()
        slots = [res.EXPOSED, res.SHUT, res.GARMENT_LOD, res.ASIDE, *(res.SEAT + k for k in range(len(materials.SEAT_PARTS))), res.SLIM, res.SLIM + 1]
        self.assertEqual([*slots, *res.wardrobe().CHANNELS], list(range(26)))
        self.assertEqual((materials.ASIDE, materials.SEAT, materials.SLIM, materials.STEPS), (None, None, None, None))

    def test_the_game_writes_the_same_slots(self):
        header = (ROOT / "Source/MurimGame/Internal/Residents/MurimResidentMaterial.h").read_text(encoding="utf8")
        found = {name: int(at) for name, at in re.findall(r"int32 (\w+)Slot = (\d+);", header)}
        want = dict(Exposure=res.EXPOSED, Shut=res.SHUT, Garment=res.GARMENT_LOD, Aside=res.ASIDE, Seat=res.SEAT,
                    Slim=res.SLIM, Person=res.SLIM + 1)
        self.assertEqual({k: v for k, v in found.items() if k in want}, want)

    @unittest.skipUnless(check_fits.compiler(), "dxc.exe is not here")
    def test_they_compile(self):
        head = "#define SHADOW_DEPTH_SHADER 1\n" \
               "static int Parameters = 0; float3 TransformLocalVectorToWorld(int p, float3 v) { return v; }\n"
        programs = (
            f"float4 f(float3 Rest, float2 Main, float2 Detail, float3 Away, float3 Shift, float Aside) {{{self.LAST.code()}\n}}\n"
            "float4 main(float3 a : A, float2 b : B, float2 c : C, float3 d : D, float3 e : E, float g : G) : SV_Position { return f(a, b, c, d, e, g); }\n",
            "float3 f(float3 Rest, float3 Out, float2 Main, float2 Detail, float3 Normal, float3 Shift, float Strength, float Person) "
            f"{{{self.LAST.legs_code()}\n}}\n"
            "float4 main(float3 a : A, float3 b : B, float2 c : C, float2 d : D, float3 e : E, float3 g : G, float2 h : H) : SV_Position "
            "{ return float4(f(a, b, c, d, e, g, h.x, h.y), 1); }\n",
            "Texture2D Steps : register(t0); float3 f(float3 Rest, float3 Sight, float3 World, float3 Shift, float Gone, float Strength, float Person, "
            f"float SeatTop, float SeatX, float SeatY, float SeatHalfX, float SeatHalfY, float SeatYaw) {{{self.LAST.STEPS}\n}}\n"
            "float4 main(float3 a : A, float3 b : B, float3 c : C, float3 d : D, float3 e : E, float3 g : G, float3 h : H) : SV_Position "
            "{ return float4(f(a, b, c, d, e.x, e.y, e.z, g.x, g.y, g.z, h.x, h.y, h.z), 1); }\n",
            "float3 f(float3 World, float3 Shift, float Gone, float SeatTop, float SeatX, float SeatY, float SeatHalfX, float SeatHalfY, float SeatYaw) "
            f"{{{self.LAST.SEAT}\n}}\n"
            "float4 main(float3 a : A, float3 b : B, float c : C, float3 d : D, float3 e : E) : SV_Position { return float4(f(a, b, c, d.x, d.y, d.z, e.x, e.y, e.z), 1); }\n")
        for text in programs:
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "last.hlsl"
                path.write_text(head + text, encoding="utf8")
                run = subprocess.run([str(check_fits.compiler()), "-T", "vs_6_0", "-E", "main", "-Fo", str(path.with_suffix(".o")), str(path)],
                                     capture_output=True, text=True)
            self.assertEqual((run.returncode, run.stderr), (0, ""))

    def test_depth_keeps_its_order_within_a_millimetre(self):
        rise = lambda deep: self.LAST.GAP - (self.LAST.GAP - self.LAST.LEAST) * (1. - math.exp(-deep / self.LAST.SOFT))
        heights = [rise(deep) for deep in (0., .5, 1., 3., 10., 40.)]
        self.assertAlmostEqual(heights[0], self.LAST.GAP)
        self.assertEqual(heights, sorted(heights, reverse=True))
        self.assertGreater(heights[-1], self.LAST.LEAST)
        self.assertGreater(heights[0] - heights[1], .005)                   # cm between layers 5 mm apart

    def test_the_last_node_counts_and_loose_ones_do_not(self):
        class Node:
            def __init__(self, **fields):
                self.fields = fields

            def get_path_name(self):
                return str(id(self))

            def get_editor_property(self, prop):
                return self.fields[prop]

        class Scalar(Node):
            pass

        class Custom(Node):
            pass

        ue = mock.Mock(MaterialExpressionScalarParameter=Scalar, MaterialExpressionCustom=Custom)
        edit = ue.MaterialEditingLibrary
        slot = Scalar(parameter_name="Aside", use_custom_primitive_data=True, primitive_data_index=3)
        plain = Scalar(parameter_name="Fit", use_custom_primitive_data=False)
        last, first = Custom(code="seat"), Custom(code="aside")
        edit.get_material_property_input_node.return_value = last
        edit.get_inputs_for_material_expression.side_effect = lambda m, n: {last: [first, None], first: [slot, plain]}.get(n, [])
        with mock.patch.object(res, "ue", ue, create=True):
            self.assertEqual(res.vertex_inputs("Tile"), ({"Aside": 3}, "seat", ["aside"]))
            edit.get_material_property_input_node.return_value = None
            self.assertEqual(res.vertex_inputs("Eye"), ({}, None, []))


class Levels(unittest.TestCase):
    def test_screen_size_follows_the_shoulder_lens(self):
        self.assertAlmostEqual(res.screen_size(1., 1.), 2.317, places=3)
        near, far = (res.screen_size(100., d) for d in res.SWITCH)
        self.assertAlmostEqual(near / far, 2.)
        self.assertAlmostEqual(res.wide_radius((3., 4., 0.), (0., 0., 0.), (0., 0., 0.)), 5.)
        self.assertAlmostEqual(res.wide_radius((3., 4., 0.), (2., 0., 0.), (4., 8., 0.)), 10.)
        near, far = ([res.screen_size(100., d), res.SLACK * res.screen_size(100., d)] for d in res.SWITCH)
        good, whole = [[1., 0.], near, far], [[1., 1., 0]] * 3
        self.assertEqual(res.level_faults(100., good, whole), [])
        for saved, kept in ((good, [[1., 1., 0], [.25, 1., 0], [1., 1., 0]]), (good, [[1., .5, 0], *whole[1:]]), ([[1., 0.], [near[0], .02], far], whole),
                            ([[1., 0.], [near[0] * 1.1, near[1] * 1.1], far], whole), ([[1., 0.], near], whole)):
            self.assertEqual(len(res.level_faults(100., saved, kept)), 1)
        self.assertLess(res.SLACK, .05)  # a level may change within 5% of its distance


class Sources(unittest.TestCase):
    @unittest.skipUnless(DELIVERED, "The delivery is not here")
    def test_every_source_is_pinned(self):
        known, people = res.pins(), res.roster()
        self.assertEqual(list(people), list(range(1, 25)))
        for i, key in people.items():
            files = res.sources(i, key)
            self.assertEqual(len(files), 16, key)  # 3 levels, 2 clips, 9 maps, the rig and the GLB
            for path in files:
                self.assertIn(path.relative_to(ROOT).as_posix(), known)

    @unittest.skipUnless(DELIVERED, "The delivery is not here")
    def test_a_changed_file_stops_everything(self):
        with mock.patch.object(res, "digest", return_value="0" * 64), self.assertRaises(SystemExit) as stop:
            res.check_sources({24: "Watchman"})
        self.assertIn("not the delivered ones", str(stop.exception))


    def test_a_file_that_is_gone_stops_everything(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stage = root / "Staging"
            names = [f"Staging/Textures/{n}" for n in ("T_SJ2_Eye_D.png", "Porter/T_SJ2_Porter_D.png", "Porter/T_SJ2_Porter_N.png")]
            for name in names:
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_bytes(name.encode())
            (root / "files.sha256").write_text("".join(f"{res.digest(root / n)}  {n}\n" for n in names), encoding="utf8")
            pins = res.pins(root / "files.sha256")
            with mock.patch.multiple(res, ROOT=root, STAGE=stage, pins=lambda: pins), \
                    mock.patch.object(res, "sources", lambda i, key: res.delivered(stage / "Textures" / key, "*.png")):
                self.assertEqual(sorted(res.check_sources({1: "Porter"})), sorted(names))
                for name in names:
                    kept = (root / name).read_bytes()
                    (root / name).unlink()
                    with self.assertRaises(SystemExit) as stop:
                        res.check_sources({1: "Porter"})
                    self.assertIn(name, str(stop.exception))
                    (root / name).write_bytes(kept)
                (stage / "Textures/Porter/T_SJ2_Porter_CLS.png").write_bytes(b"a stranger")
                with self.assertRaises(SystemExit):
                    res.check_sources({1: "Porter"})


def lab_recipe():
    """The lab's materials module without Unreal. Leaves no module and no path behind."""
    path, before = list(sys.path), dict(sys.modules)
    try:
        sys.modules["unreal"] = mock.MagicMock()
        materials = res.lab_module("materials")
        core = sys.modules["core"]
        core.MAPS = res.STAGE / "Textures"
        plain, materials.TUNE = core.settings, res.TUNE  # the game's values, as lab() lays them over the recipe
        materials.WARDROBE = res.wardrobe()
        values = res.person_values()
        core.settings = lambda i, domain, default=None: \
            res.with_own(plain(i, domain, default), values.get(i, {})) if domain == "engine" else plain(i, domain, default)
        return materials, core.person
    finally:
        sys.path[:] = path
        for name in set(sys.modules) - set(before):
            del sys.modules[name]


@unittest.skipUnless(DELIVERED and res.GAME.is_file(), "The delivery or its record is not here")
class Slots(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.materials, cls.person = lab_recipe()
        cls.rows = {r["id"]: r for r in json.loads(res.GAME.read_text(encoding="utf8"))["residents"]}
        cls.lab = json.loads(res.LAB.read_text(encoding="utf8"))["textures"]

    def faults(self, i, slot, change=None, parent=None):
        """What the read-back says about one recorded slot, after a change to {parameter: texture}."""
        row, name = self.rows[i]["materials"][slot], res.stem(i, self.rows[i]["key"])
        maps = {**row["textures"], **(change or {})}
        wanted = res.expected_maps(self.materials, slot, type(self).person(i))
        return res.slot_faults((parent or row["parent"], maps), wanted, self.lab.get(f"{slot} {name}", self.lab.get(slot)))

    def test_everybody_shows_the_recipe(self):
        for i, row in self.rows.items():
            for slot in row["materials"]:
                self.assertEqual(self.faults(i, slot), [], (i, slot))

    def test_each_body_has_its_mask_and_the_face_keeps_an_empty_one(self):
        wardrobe = res.wardrobe()
        for i, row in self.rows.items():
            key, slots = row["key"], row["materials"]
            body = f"M_SJ2_{key}"
            self.assertEqual(slots[body]["textures"]["Garment"], wardrobe.mask(key).stem)
            self.assertEqual(slots[body + "_Face"]["textures"]["Garment"], "T_SJ2Lab_None_MSK")
            self.assertTrue(self.faults(i, body, {"Garment": "T_SJ2Lab_None_MSK"}))
            self.assertTrue(self.faults(i, body + "_Face", {"Garment": wardrobe.mask(key).stem}))
            for name, slot in slots.items():
                if slot["parent"] == "M_SJ2_Tile":
                    self.assertEqual(slot["values"]["ClothSlot"], wardrobe.SLOTS.index(name.removeprefix("M_SJ2_")))

    def test_reopened_wardrobe_matches_source_inputs(self):
        record = json.loads(res.GAME.read_text(encoding="utf8"))["wardrobe"]
        wardrobe = res.wardrobe()
        self.assertEqual(record["slots"], {str(k): v for k, v in wardrobe.CHANNELS.items()})
        self.assertEqual(record["charts"], res.digest(wardrobe.CHARTS))
        self.assertEqual(record["parents"], {p: wardrobe.stamp(p) for p in wardrobe.PARENTS})
        if all(fetched(wardrobe.mask(k)) for k in res.roster().values()):
            self.assertEqual(record["masks"], {k: res.digest(wardrobe.mask(k)) for k in res.roster().values()})

    def test_every_recorded_value_is_the_one_of_today(self):
        for i, row in self.rows.items():
            for slot, found in row["materials"].items():
                wanted = self.materials.tuned(slot, type(self).person(i))[2]
                self.assertEqual(found.get("values"), {k: round(float(v), 4) for k, v in sorted(wanted.items())}, (i, slot))

    def test_only_the_matched_charts_get_the_adjustments(self):
        values = res.person_values()
        for i, row in self.rows.items():
            key = row["key"]
            for slot, config in values.get(i, {}).items():
                self.assertEqual(config.get("SkinCollar"), res.COLLAR.get(i) if slot == key else None)
                if "PlateRelief" in config or "PlateLace" in config:
                    self.assertEqual((i, slot), (24, "Iron"))
        self.assertEqual({(i, k) for i, v in values.items() for k, s in v.items() if s.get("SkinCollar")},
                         {(i, self.rows[i]["key"]) for i in res.COLLAR})
        necks = {(i, k) for i, v in values.items() for k, s in v.items() if s.get("NeckSkin")}
        self.assertEqual(necks, {(6, "FishSeller")})
        self.assertGreater(values[6]["FishSeller"]["EyeHalf"], 0.)
        self.assertNotIn("SkinCollar", values[6]["FishSeller"])
        folds = {(i, k) for i, v in values.items() for k, s in v.items() if s.get("SmileFoldLift")}
        self.assertEqual(folds, {(17, "Orchard_Face")})
        self.assertGreater(values[24]["Iron"]["PlateRelief"], 0.)
        self.assertGreater(values[24]["Iron"]["PlateLace"], 0.)
        self.assertEqual(res.options(["surfaces", "--masters", "Contact"]).masters, ["Contact"])
        self.assertEqual(res.options(["surfaces", "--masters"]).masters, res.SURFACES)

    def test_the_lapels_cuff_and_strands_are_local_to_the_measured_parts(self):
        values = res.person_values()

        def using(name):
            return {(i, slot): cfg[name] for i, slots in values.items() for slot, cfg in slots.items() if name in cfg}

        self.assertEqual(using("LapelCm"), {(7, "Hemp"): -.1, (7, "Linen"): .6})
        self.assertEqual(using("CuffInsetCm"), {(24, "Leather"): .58})
        self.assertEqual(using("LapelDamping"), {(21, "Florist"): 2.5})
        self.assertEqual(using("TempleShell"), {(1, "Porter"): .7})
        self.assertEqual(using("MatchRows"), {(11, "Quilt"): 1.})
        self.assertEqual(using("CollarPadding"), {(12, "Broker"): 7.})
        self.assertEqual(using("ShoulderInsetCm"), {(12, "Broker"): .35})
        self.assertEqual(using("TrimLip"), {(14, "Hair"): 1.})
        self.assertEqual(using("MoustacheBed"), {(22, "Attendant_Face"): .6})

    def test_the_hands_keep_their_finish_outside_the_face(self):
        # Gloss, minimum roughness and shine at the hands. Everybody listed has hands beyond the mask at 46 cm.
        expected = {1: (1.2, .64, .42), 2: (1.18, .62, .48), 7: (1., .66, .45), 8: (1.16, .60, .50), 10: (1.18, .72, .36),
                    11: (1.18, .62, .47), 12: (1.16, .62, .45), 13: (1.18, .62, .45), 14: (1.16, .62, .45), 16: (1.16, .62, .75),
                    20: (1., .76, .26), 21: (1.16, .62, .47), 24: (1., .58, .50)}
        finish = ("Gloss", "Least", "Shine")
        seen = {}
        for i, row in self.rows.items():
            slots = row["materials"]
            body = "M_SJ2_" + row["key"]
            skin = slots[body]["values"]
            face = slots[body + "_Face"]["values"]
            for key in finish:
                self.assertEqual(skin.get("Skin" + key), face.get("Skin" + key), (i, key))
            for name, slot in slots.items():
                if any("Hand" + k in slot["values"] for k in finish):
                    self.assertEqual(name, body)
                    seen[i] = tuple(skin.get("Hand" + k, skin.get("Skin" + k, default))
                                    for k, default in zip(finish, (1., 0., 1.)))
        self.assertEqual(expected, seen)

    def test_the_lab_keeps_the_original_skin_finish(self):
        graph = mock.MagicMock()
        graph.scalar.side_effect = lambda name, value: (name, value)
        self.assertEqual(self.materials.skin_finish(graph, None),
                         (("SkinGloss", 1.), ("SkinLeast", 0.), ("SkinShine", 1.)))
        self.assertEqual(graph.scalar.call_count, 3)
        graph.code.assert_not_called()

    def test_hand_overrides_are_opt_in_and_share_the_same_mask(self):
        graph = mock.MagicMock()
        graph.scalar.side_effect = lambda name, value: (name, value)
        graph.code.side_effect = lambda note, width, code, **inputs: inputs
        rest = object()
        gloss, least, shine = self.materials.skin_finish(graph, rest)
        self.assertIs(gloss["Hand"]["Rest"], rest)
        for channel, entry in zip(("Gloss", "Least", "Shine"), (gloss, least, shine)):
            self.assertIs(entry["Hand"], gloss["Hand"])
            self.assertEqual(entry["Skin"][0], "Skin" + channel)
            self.assertEqual(entry["Value"], ("Hand" + channel, -1.))

    def test_the_forehead_and_lids_follow_the_same_head(self):
        eyes = {r["id"]: r["eyes"] for r in json.loads(res.EYES.read_text(encoding="utf8"))["residents"]}
        for i in res.LID_LIFT.keys() | res.COMPLEXION.keys():
            key = self.rows[i]["key"]
            slots = self.rows[i]["materials"]
            face = slots[f"M_SJ2_{key}_Face"]["values"]
            left, right = (eyes[i][side] for side in ("leftCm", "rightCm"))
            for axis, a, b in zip("XYZ", left, right):
                self.assertAlmostEqual(face["Eye" + axis], (a + b) / 2, delta=.0001)
            self.assertAlmostEqual(face["EyeHalf"], (left[0] - right[0]) / 2, delta=.0001)
            if i in res.LID_LIFT:
                self.assertGreater(face["LidLift"], 0.)
            if i in res.COMPLEXION:
                body = slots[f"M_SJ2_{key}"]["values"]
                for name in ("EyeX", "EyeY", "EyeZ", "EyeHalf", *res.COMPLEXION[i]):
                    self.assertEqual(face[name], body[name], (i, name))

    def test_swapped_maps_are_found(self):
        maps = self.rows[1]["materials"]["M_SJ2_Porter"]["textures"]
        found = self.faults(1, "M_SJ2_Porter", dict(D=maps["Hemp_D"], Hemp_D=maps["D"]))
        self.assertEqual([f.split(" instead")[0] for f in found], ["shows T_SJ2_Hemp_D as D", "shows T_SJ2_Porter_D as Hemp_D"])

    def test_a_wrong_parent_and_a_wrong_map_are_found(self):
        self.assertEqual(len(self.faults(1, "M_SJ2_Porter", parent="M_SJ2_Tile")), 2)  # the parent, and the lab's quilt
        self.assertTrue(self.faults(1, "M_SJ2_Porter_Face", dict(N="T_SJ2_Porter_N")))


class OldReadings(unittest.TestCase):
    ROW = {"id": 1, "materials": {"M": {"textures": {"D": "T_New_D"}}}}

    def test_a_texture_nobody_shows_leaves_the_record(self):
        self.assertEqual(res.still_used([self.ROW], {"T_Old_D": 1, "T_New_D": 2}), {"T_New_D": 2})
        with self.assertRaises(KeyError):  # shown, but never read back
            res.still_used([self.ROW], {"T_Old_D": 1})

    def test_verify_starts_without_the_last_reading(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = Path(tmp) / "read/surfaces.json"
            old.parent.mkdir()
            old.write_text("{}", encoding="utf8")
            with mock.patch.multiple(res, SCRATCH=Path(tmp), joint_file=lambda i, key: Path(__file__), record=mock.DEFAULT,
                                     check_sources=lambda people: {}, roster=lambda: {i: "Key" for i in res.IDS}), \
                    mock.patch.object(res, "launch", side_effect=lambda *a: not old.exists()) as launch:
                self.assertEqual(res.main(["verify"]), 0)
            self.assertEqual(launch.call_count, 2)


class SurfaceInputs(unittest.TestCase):
    def test_only_the_wired_lid_control_counts(self):
        class Scalar:
            def __init__(self, name, slot):
                self.parameter_name = name
                self.use_custom_primitive_data = slot is not None
                self.primitive_data_index = slot

            def get_path_name(self):
                return str(id(self))

            def get_editor_property(self, prop):
                return getattr(self, prop)

        ue = mock.Mock(MaterialExpressionScalarParameter=Scalar, MaterialExpressionCollectionParameter=type("Rain", (), {}))
        edit = ue.MaterialEditingLibrary
        output = mock.Mock()
        saved, live = Scalar("Shut", 1), Scalar("Shut", 1)
        edit.get_material_expressions.return_value = [output, saved, live]
        edit.get_material_property_input_node.return_value = output
        wires = {output: [live, live, None]}
        edit.get_inputs_for_material_expression.side_effect = lambda m, n: wires.get(n, [])
        with mock.patch.object(res, "ue", ue, create=True):
            self.assertEqual(res.surface_inputs("Body")[-1], [1])
            wires[output] = []
            self.assertEqual(res.surface_inputs("Body")[-1], [])
            wires[output] = [Scalar("Shut", None)]
            self.assertEqual(res.surface_inputs("Body")[-1], [None])
            wires[output] = [Scalar("Shut", 0)]
            self.assertEqual(res.surface_inputs("Body")[-1], [0])
            garment = Scalar("GarmentLod", 2)
            wires[output] = [garment, garment]
            self.assertEqual(res.surface_inputs("Tile")[-2:], ([2], []))
            wires[output] = [Scalar("GarmentLod", None)]
            self.assertEqual(res.surface_inputs("Tile")[-2:], ([None], []))


class Trial(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        (self.root / "trial.json").write_text('{"21": {"Hair": {"F0": 0.5}}}', encoding="utf8")
        (self.root / "game.json").write_text('{"validation": "reopened", "residents": []}', encoding="utf8")
        (self.root / "read").mkdir()
        (self.root / "read/surfaces.json").write_text('{"textures": {}}', encoding="utf8")
        for patch in (mock.patch.multiple(res, SCRATCH=self.root, GAME=self.root / "game.json", check_sources=lambda people: {},
                                          joint_file=lambda i, key: Path(__file__), roster=lambda: {i: "Key" for i in res.IDS}),
                      mock.patch.object(res, "bring_in", return_value=True), mock.patch.dict("os.environ", RES_TRIAL=str(self.root / "trial.json"))):
            patch.start()
            self.addCleanup(patch.stop)

    def validation(self):
        return json.loads(res.GAME.read_text(encoding="utf8"))["validation"]

    def test_a_trial_cannot_verify_itself(self):
        with mock.patch.object(res, "launch") as launch:
            for steps in (["verify"], ["import", "verify"], []):
                with self.assertRaises(SystemExit) as stop:
                    res.main(steps)
                self.assertIn("RES_TRIAL", str(stop.exception))
        launch.assert_not_called()
        self.assertEqual(self.validation(), "reopened")  # refused before anything was imported

    def test_an_unlisted_trial_value_cannot_pass_the_read_back(self):
        edit, look = mock.Mock(), mock.Mock()
        edit.get_scalar_parameter_names.return_value = ["SkinShine", "SkinDepth"]
        edit.get_material_default_scalar_parameter_value.return_value = 1.
        read = {"SkinShine": .25, "SkinDepth": .5}
        edit.get_material_instance_scalar_parameter_value.side_effect = lambda _, key: read[key]
        values = {"SkinDepth": .5}
        self.assertEqual(list(res.unexpected_scalars(edit, look, values)), ["has unlisted SkinShine 0.25 instead of 1.0"])
        read["SkinShine"] = 1.
        self.assertEqual(list(res.unexpected_scalars(edit, look, values)), [])

    def test_a_trial_requires_reimport_then_verification_of_everybody(self):
        with mock.patch("builtins.print") as said:
            self.assertEqual(res.main(["import", "--ids", "21"]), 0)
        self.assertTrue(any("*** TRIAL ***" in str(call) for call in said.call_args_list))
        self.assertEqual(self.validation(), res.TRIED)
        with mock.patch.multiple(res, shared_maps=lambda: [], sources=lambda i, key: []):
            for i in res.IDS:
                (self.root / f"read/{i:02d}.json").write_text(json.dumps(dict(id=i, materials={})), encoding="utf8")
            everybody = {i: "Key" for i in res.IDS}
            res.record(everybody, {})
            self.assertEqual(self.validation(), res.TRIED)  # a read alone cannot retire a trial
            with mock.patch.dict("os.environ", RES_TRIAL=""):
                self.assertEqual(res.main(["import", "--ids", "20"]), 0)
                res.record(everybody, {})
                self.assertEqual(self.validation(), res.TRIED)
                with mock.patch.object(res, "bring_in", return_value=False):
                    self.assertEqual(res.main(["import", "--ids", "21"]), 1)
                res.record(everybody, {})
                self.assertEqual(self.validation(), res.TRIED)
                self.assertEqual(res.main(["import", "--ids", "21"]), 0)
            res.record({21: "Key"}, {})
            self.assertEqual(self.validation(), res.TRIED)
            res.record(everybody, {})
        self.assertEqual(self.validation(), "reopened")

    def test_without_a_trial_nothing_is_said(self):
        with mock.patch.dict("os.environ", RES_TRIAL=""):
            self.assertEqual(res.trial_values(["verify"]), {})
            self.assertEqual(res.main(["import"]), 0)
        self.assertEqual(self.validation(), "reopened")

    def test_only_the_import_asks_for_a_trial(self):
        script = Path(res.__file__).read_text(encoding="utf8")
        self.assertEqual(script.count("environ.get('RES_TRIAL')"), 1)
        self.assertEqual(re.findall(r"= lab\((.*)\)\n", script), ["trial_values(['import'])", ""])


DRESS = res.dress


def setUpModule():
    patch = mock.patch.object(res, "dress")            # it would patch 72 files, and needs scratch files that a fresh checkout lacks
    patch.start()
    unittest.addModuleCleanup(patch.stop)


class Cloth(unittest.TestCase):
    """People with a design get the delivered meshes with cloth joints."""

    def test_only_those_with_a_design_are_dressed(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(res, "CLOTH", Path(tmp)), mock.patch.object(res.subprocess, "run") as run:
            DRESS({5: "TeaFactor"})
            run.assert_not_called()
            self.assertIsNone(res.cloth(5, "TeaFactor"))
            res.design(5).touch()
            DRESS({5: "TeaFactor", 6: "FishSeller"})
        self.assertEqual(run.call_args.args[0][-2:], ["--ids", "5"])

    def test_only_the_mesh_and_its_skeleton_are_replaced(self):
        gone = []
        lib = types.SimpleNamespace(does_asset_exist=lambda path: path not in gone, delete_asset=lambda path: gone.append(path) or True)
        with mock.patch.object(res, "ue", types.SimpleNamespace(EditorAssetLibrary=lib)):
            res.clear(types.SimpleNamespace(path="/Game/A/SK_SJ2_05_T", folder="/Game/A", stem="SK_SJ2_05_T"))
        self.assertEqual(gone, ["/Game/A/SK_SJ2_05_T", "/Game/A/SKEL_SJ2_05_T"])


class LabIsUnchanged(unittest.TestCase):
    """The lab and the game share one recipe. Without the game's settings the lab keeps its own folders and rain."""

    def test_defaults(self):
        materials, people = ((LAB / f).read_text(encoding="utf8") for f in ("materials.py", "people.py"))
        for line in ("BASE = '/Game/SJ2/Surfaces'", "TEX = '/Game/SJ2/Textures'", "POOL, WET = '/Game/SJ2/MPC_SJ2', 'Wet'",
                     "return f'{BASE}/People'"):
            self.assertIn(line, materials)
        for line in (r"EXPOSED = None", r"PEAK = 14\.", r"ROOFED = 1\.", r"SKY_SOFT = \.8", r"OVERHEAD = 0\."):
            self.assertRegex(materials, rf"(?m)^{line}\s")
        self.assertIn("return f'/Game/{source.title()}/{key}'", people)
        self.assertIn("return stem + '_Skeleton'", people)

    def test_every_value_of_the_game_exists_in_the_material(self):
        text = (LAB / "materials.py").read_text(encoding="utf8")
        self.assertRegex(text, r"(?m)^TUNE = {}\s")
        self.assertRegex(text, r"(?m)^PLAIN_SHADOW = False\s")
        for name in ("Dark", "FineShine", "FineRough", "SkinShine", "Tone", "Thread"):
            self.assertIn(f"g.scalar('{name}', 1.)", text)  # these change nothing in the lab
        for name in ("Ashen", "HairIsSkin", "SkinLeast", "SkinEven", "SkinLift"):
            self.assertIn(f"g.scalar('{name}', 0.)", text)
        for values in [*res.TUNE.values(), *(v for own in res.person_values().values() for v in own.values())]:
            for name in values:
                self.assertIn(f"g.scalar('{name}', ", text)

    def test_the_importer_sets_names_that_exist(self):
        script = Path(res.__file__).read_text(encoding="utf8")
        for module, names in (("materials", ("BASE", "TEX", "shelf", "POOL", "WET", "EXPOSED", "PEAK", "ROOFED", "SKY_SOFT", "OVERHEAD", "SHUT",
                                                   "PLAIN_SHADOW", "TUNE", "EYE_SCATTERS")), ("people", ("home", "skeleton_name", "clip_name", "clear", "precise"))):
            text = (LAB / f"{module}.py").read_text(encoding="utf8")
            for name in names:
                self.assertRegex(script, rf"{module}\.{name}\b")
                self.assertRegex(text, rf"(?m)^(def {name}\(|(\w+, )*{name}(, \w+)* = )")


class Stitches(unittest.TestCase):
    def test_the_lab_keeps_the_original_plate_surface(self):
        materials, _ = lab_recipe()
        graph = mock.MagicMock()
        self.assertIs(materials.plate_relief(graph, None), graph.node_wire.return_value)
        materials.ue.LinearColor.assert_called_once_with(0., 0., 0., 0.)
        graph.node_wire.assert_called_once_with("Constant4Vector", constant=materials.ue.LinearColor.return_value)

    def test_the_mends_are_only_on_their_cloth(self):
        registered = {(i, slot) for i, slots in res.person_values().items() for slot, values in slots.items()
                      if values.get("MendSet") == i}
        self.assertEqual(registered, {(i, item[0]) for i, pieces in res.MENDS.items() for item in pieces})
        self.assertEqual(len(registered), 10)
        materials, _ = lab_recipe()
        self.assertIsNone(materials.MEND_ROWS)
        self.assertIsNone(materials.GARMENT_LOD)

    @unittest.skipUnless(np and DELIVERED, "Needs delivered meshes and NumPy")
    def test_projected_stitches(self):
        if not all(fetched(res.STAGE / "GLB" / f"{res.stem(i, res.roster()[i])}.glb") for i in res.MENDS):
            self.skipTest("GLBs are not fetched")
        rows = res.stitch_rows()
        recipe, _ = lab_recipe()
        self.assertLessEqual(set(recipe.MEND_SIDES), {(row["person"], row["chart"][0]) for row in rows})
        self.assertEqual([len(row["lines"]) for row in rows],
                         [32, 26, 26, 30, 34, 34, 26, 30, 30, 30, 26, 32, 34, 30, 30])
        for row in rows:
            p = np.array(row["lines"]).reshape(-1, 2, 2)
            self.assertTrue(np.all(np.linalg.norm(p[:, 0] - p[:, 1], axis=-1) > .1))
            for axis, edge in enumerate((p[:row["split"]], p[row["split"]:])):
                # The shader only inspects nearby stations of the closer edge.
                self.assertLessEqual(len(edge), 18)
                along = np.arange(len(edge)) // 2 * 11.
                self.assertLess(np.abs(edge[:, :, axis] - along[:, None]).max(), 13.)
                # A thread can be wider along the visible hem of a curved patch. It must
                # still lie inside the 14 mm search interval in the cloth shader.
                sides = recipe.MEND_SIDES.get((row["person"], row["chart"][0]), (.9, .9)) if axis else (.9, .9)
                radius = np.array(sides)[np.arange(len(edge)) % 2]
                self.assertTrue(np.all(radius > 0))
                self.assertLess((np.abs(edge[:, :, axis] - along[:, None]) + radius[:, None]).max(), 14.)
                side = edge[:, :, 1 - axis] > row["size"][1 - axis] / 2
                self.assertFalse(side[::2].any())
                self.assertTrue(side[1::2].all())
        self.assertTrue(np.allclose(rows[6]["dye"], [.0639, .05744, .04041], atol=.0001))
        self.assertTrue(np.allclose(rows[9]["dye"], [.23162, .19318, .1416], atol=.0001))


@unittest.skipUnless(np, "NumPy is not installed")
class Eyes(unittest.TestCase):
    def test_a_sunken_iris_does_not_move_the_ball(self):
        rng = np.random.default_rng(1)
        way = rng.normal(size=(600, 3))
        way /= np.linalg.norm(way, axis=1)[:, None]
        points = way * 1.8 + (3., 7., 150.)
        points[:90] -= way[:90] * .3
        centre, radius, error, share = res.ball(points)
        self.assertLess(np.linalg.norm(centre - (3., 7., 150.)), .001)
        self.assertAlmostEqual(radius, 1.8, places=3)
        self.assertAlmostEqual(share, 510 / 600, places=2)

    def test_directions(self):
        self.assertEqual(res.aim((1., 1., 0.)), [45., 0.])
        self.assertAlmostEqual(res.between(np.array((0., 1., 0.)), np.array((0., 1., 1.))), 45.)
        self.assertEqual(res.unreal_axes(np.array([[.1, 1.7, .2]])).round(6).tolist(), [[10., 20., 170.]])

    def test_joint_matrices(self):
        half = 2 ** -.5  # a quarter turn about Z takes +X to +Y
        self.assertTrue(np.allclose(res.turned((1., 2., 3., 0., 0., half, half)) @ (1., 0., 0., 1.), (1., 3., 3., 1.)))

    @unittest.skipUnless(res.EYES.is_file(), "eyes.json is not here")
    def test_the_record(self):
        rows = {r["id"]: r for r in json.loads(res.EYES.read_text(encoding="utf8"))["residents"]}
        self.assertEqual(sorted(rows), list(range(1, 25)))
        for i, row in rows.items():
            left, right = row["eyes"]["leftCm"], row["eyes"]["rightCm"]
            self.assertTrue(5. < left[0] - right[0] < 8., i)
            self.assertTrue(all(140. < eye[2] < 175. and eye[1] > 0. for eye in (left, right)), i)
            for side, sign in (("left", 1.), ("right", -1.)):  # each shape turns the eye the way its name says
                aims = row["measured"][side]["lookAimDeg"]
                self.assertTrue(sign * aims["out"][0] > 20. and sign * aims["in"][0] < -20., i)
                self.assertTrue(aims["up"][1] > 15. and aims["down"][1] < -15., i)
                self.assertLess(max(map(abs, row["measured"][side]["restAimDeg"])), .1, i)
        self.assertEqual([i for i, r in rows.items() if not r["contactShadow"]], [19])

    @unittest.skipUnless(res.EYES.is_file() and fetched(res.STAGE / "GLB/SK_SJ2_24_Watchman.glb"), "The GLB is not here")
    def test_one_person_measured_again(self):
        row, = [r for r in json.loads(res.EYES.read_text(encoding="utf8"))["residents"] if r["id"] == 24]
        self.assertEqual(res.measure_eyes(24, "Watchman"), row)


@unittest.skipUnless(res.GAME.is_file(), "game.json is not here")
class Record(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(res.GAME.read_text(encoding="utf8"))
        cls.rows = {r["id"]: r for r in cls.data["residents"]}

    def test_everybody_was_read_back(self):
        self.assertEqual(sorted(self.rows), list(range(1, 25)))
        self.assertEqual(self.data["validation"], "reopened")
        for row in self.rows.values():
            self.assertEqual((row["joints"], row["faceShapes"], len(row["levels"]), len(row["vertices"])), (89, 51, 3, 3), row["key"])
            self.assertLessEqual(max(row["jointErrorMm"].values()), res.LIMIT, row["key"])
            self.assertEqual({"Bind", "Stand", "Idle", "Walk"} - {re.sub("Mesh|Skeleton", "", k) for k in row["jointErrorMm"]}, set())
            self.assertTrue(all(v > .3 for n in ("level0", "level1") for v in row["shapeMovesCm"][n].values()), row["key"])
            self.assertFalse(any(row["shapeMovesCm"]["level2"].values()), row["key"])
            self.assertGreaterEqual(min(row["widenedCm"]["negative"] + row["widenedCm"]["positive"]), res.MARGIN - .01, row["key"])
            self.assertEqual([level["fromCm"] for level in row["levels"]], [0., *res.FARTHER.get(row["id"], res.SWITCH)], row["key"])  # or the record is outdated
            for level in row["levels"][1:]:
                self.assertAlmostEqual(level["screenSize"], res.screen_size(row["sphereRadiusCm"], level["fromCm"]), places=3)

    def test_it_stands_for_the_delivered_files(self):
        known = res.pins()
        for name, value in [*self.data["sharedSources"].items(), *(p for r in self.rows.values() for p in r["sources"].items())]:
            self.assertEqual(known[name], value, name)

    def test_the_cloth_joints_are_those_of_the_designs(self):
        for i, row in self.rows.items():
            self.assertEqual("cloth" in row, res.design(i).is_file(), row["key"])
            if "cloth" in row:
                self.assertEqual(row["cloth"]["sha256"], res.digest(res.design(i)), f"{row['key']} was imported with another design")
                self.assertTrue(row["cloth"]["joints"] > 0 and row["cloth"]["offCm"] < res.CLOTH_CM, row["key"])

    def test_weather_and_textures(self):
        self.assertEqual(self.data["weather"], dict(collection=res.POOL, scalar="Wetness", exposedSlot=0))
        self.assertEqual(self.data["eyeFilm"], res.FILM)
        self.assertEqual(self.data["garmentLodSlot"], res.GARMENT_LOD)
        self.assertEqual(tuple(self.data[k] for k in ("asideSlot", "seatSlot", "slimSlot")), (res.ASIDE, res.SEAT, res.SLIM))
        import resident_contact
        contact = self.data["soleContact"]
        self.assertEqual(contact["sourceSha256"], resident_contact.source_hash())
        self.assertEqual(contact["asset"], resident_contact.PATH)
        self.assertGreater(contact["instructions"], 0)
        self.assertEqual(contact["channels"], list(resident_contact.CHANNELS))
        self.assertEqual({k for k, v in self.data["parents"].items() if v["wet"]}, set(res.PARENTS) - {"Eye", "Mouth"})
        used = {t for r in self.rows.values() for m in r["materials"].values() for t in m["textures"].values()}
        self.assertEqual(used, set(self.data["textures"]))
        for name, row in self.data["textures"].items():
            self.assertTrue(row["streams"], name)
            if not name.startswith("T_SJ2Lab_"):
                self.assertGreaterEqual(min(row["size"]), 512, name)
        self.assertEqual(self.rows[19]["noShadowSlots"], ["M_SJ2_Rope"])
        self.assertEqual({i: r["note"] for i, r in self.rows.items() if "note" in r}, res.NOTES)

    def test_no_path_of_one_computer(self):
        homes = "|".join(f"/{folder}/" for folder in ("Users", "home"))  # put together here, because no file may hold such a path
        found = re.compile(rf"[A-Za-z]:[\\/]|{homes}").search
        for sample in ("C:" + "/x", "D:" + chr(92) + "x", "/".join(("", "Users", "x")), "/".join(("", "home", "x"))):
            self.assertIsNotNone(found(sample))
        for path in (res.GAME, res.EYES):
            self.assertIsNone(found(path.read_text(encoding="utf8")), path.name)


if __name__ == "__main__":
    unittest.main()
