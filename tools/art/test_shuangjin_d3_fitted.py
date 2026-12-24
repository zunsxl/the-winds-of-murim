"""Reload the fitted D3 guild interiors. These checks run without UE or Blender."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / sub) for sub in ("art", "city", "dcc", "ue_import")]
import build_shuangjin_interiors as rooms
import district_design
import import_shuangjin_assets as importer
from lint_art import inspect_fbx_extended
import object_library
import shuangjin_common as sj


# Independent of the generated catalog and the DCC dimensions. A substituted
# file or an equally sized, wrong set of stems must fail the release checks.
REGISTRY = {
    "01": ((156, 66, 96), {49: "Counter"}),
    "02": ((54, 36, 16), {47: "RegistrarSeal", 49: "SoapstoneSeal"}),
    "03": ((132, 80, 197), {49: "DispatchPress"}),
    "04": ((198, 70, 96), {48: "Counter"}),
    "05": ((151, 90, 176), {48: "PieceGoods"}),
    "06": ((168, 62, 156), {47: "DocketReturn"}),
    "07": ((33, 28, 43), {47: "BrushStand", 48: "ContractBrushes", 49: "BrushStand"}),
    "08": ((176, 80, 198), {48: "FreightScale"}),
    "09": ((156, 64, 62), {49: "DispatchChest"}),
}
COVERINGS = {
    "33": ((192, 526, .7), {49: "Runner"}),
    "34": ((158, 264, .7), {48: "SampleMat"}),
    "35": ((174, 342, .7), {47: "ClerkMat"}),
}


class GuildRecords(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layout = sj.load_layout()
        cls.catalog = sj.load_catalog()
        cls.lots = {r["id"]: r for r in cls.layout["Lots"]}
        cls.spaces = {r["id"]: r for r in cls.layout["Spaces"]}
        cls.placements = sj.read_table(ROOT / "Staging/City/Placement_D3.json")

    def test_registry_and_mats_reach_consumers(self):
        library = object_library.load(ROOT)
        for prefix, expected in (("SM_Int_Registry_", REGISTRY), ("SM_Trace_Wear_", COVERINGS)):
            for suffix, (size, uses) in expected.items():
                stem = prefix + suffix
                with self.subTest(model=stem):
                    row = self.catalog[stem]
                    self.assertEqual(row["spanCm"], list(size))
                    self.assertEqual(library[stem]["sizeCm"], list(size))
                    expected_uses = {f"BLD_D3_{n:03}_Sp_01_{item}" for n, item in uses.items()}
                    issued = [p for p in self.placements if p["variant"] == stem]
                    self.assertLessEqual(expected_uses, {p["id"] for p in issued})
                    self.assertTrue(all(p["shelteredInterior"] and p["materialClass"] == "Dry" for p in issued))
                    self.assertEqual(row["sockets"], {"Support": [0, 0, 0], "Top": [0, 0, size[2]]})
                    self.assertTrue(row["counted"])
                    self.assertFalse(row["fabric"])
                    fbx = inspect_fbx_extended(ROOT / row["mesh"])
                    v = np.asarray(fbx.render_verts_m) * 100
                    np.testing.assert_allclose(np.r_[v.min(axis=0), v.max(axis=0)], row["boundsCm"], atol=.01)
                    self.assertEqual(list(fbx.material_names), row["slots"])
                    self.assertTrue(all(slot.endswith("Dry") for slot in row["slots"]))
                    self.assertEqual(set(fbx.sockets_cm), {f"SOCKET_{stem}_{s}" for s in row["sockets"]})
                    for key, target in row["sockets"].items():
                        np.testing.assert_allclose(fbx.sockets_cm[f"SOCKET_{stem}_{key}"], target, atol=.01)
                    faces = np.asarray(fbx.render_polys)
                    self.assertEqual(faces.shape[1], 3)
                    self.assertEqual(len(fbx.uv0_per_corner), len(faces)*3)
                    self.assertTrue(np.isfinite(fbx.uv0_per_corner).all())
                    edges = np.concatenate([faces[:, [n, (n+1) % 3]] for n in range(3)])
                    # A closed surface has precisely one reversed edge for every directed edge.
                    self.assertEqual(len(set(map(tuple, edges))), len(edges))
                    self.assertEqual(set(map(tuple, edges)), set(map(tuple, edges[:, ::-1])))
                    if suffix in COVERINGS:
                        self.assertFalse(fbx.collision_hulls)
                        self.assertEqual(row["pivot"], "ContactPlane")
                        self.assertLessEqual(len(faces), 5500)
                    else:
                        self.assertTrue(fbx.collision_hulls)
                        self.assertEqual(row["pivot"], "BottomCenter")
                        self.assertLessEqual(len(faces), 18000)

    def test_eye_level_floor_and_clear_walk(self):
        for n in (47, 48, 49):
            lot = self.lots[f"BLD_D3_{n:03}"]
            space = self.spaces[lot["id"] + "_Sp_01"]
            items = rooms.furnished_rooms(space)
            rooms.validate(items, space, self.catalog, lot)
            placed = {}
            for item in items:
                w, d, h = self.catalog[item["variant"]]["spanCm"]
                x, y, z = item["offsetCm"]
                if item["id"] == "TradeLamp":
                    z -= h
                b = district_design.box(x, y, (w, d, h), item["yawDeg"], z)
                placed[item["id"]] = {"box": b}
                if b[0] < 100 and b[3] > -100:
                    self.assertIn(item["variant"], sj.FLOOR_MATS)
                    self.assertEqual(b[2], 0)
                    self.assertLessEqual(b[5], 1)
                    self.assertEqual(self.catalog[item["variant"]]["collision"], "none")
            _, flight = district_design.keep_clear(space, lot)
            self.assertLess(district_design.bare_view(space, lot, placed, flight), .5, lot["id"])

    def test_walk_and_stair_return_in_the_finished_shell(self):
        # A nominal 2 m strip down local X=0 fails on the narrow party house.
        # The rail stands at X=-40.5. Trace a 2 m walk alongside it and
        # the full return across the back, including the 3.2 m headroom.
        runs = {
            47: [(-100, -267, 100, 226)],
            48: [(-100, -267, 100, 226)],
            49: [(-35, -318, 165, 280), (-249, 114, 100, 314)],
        }
        for n, passages in runs.items():
            lot = self.lots[f"BLD_D3_{n:03}"]
            sid = lot["id"] + "_Sp_01"
            for p in self.placements:
                if p["id"] != lot["id"] and p["spaceId"] != sid:
                    continue
                row = self.catalog[p["variant"]]
                fbx = inspect_fbx_extended(ROOT / row["mesh"])
                origin = sj.local_cm(p["locationCm"], lot["centerCm"], lot["yawDeg"])
                angle = np.radians(p["yawDeg"] - lot["yawDeg"])
                c, s = np.cos(angle), np.sin(angle)
                basis = np.array(((c, s, 0), (-s, c, 0), (0, 0, 1)))
                visible = np.array(fbx.render_verts_m)[np.array(fbx.render_polys)]
                boxes = [points for points, _ in fbx.collision_hulls.values()]
                for surfaces in (visible, boxes):
                    if not len(surfaces):
                        continue
                    world = np.asarray(surfaces) @ basis * 100 + origin
                    lo, hi = world.min(axis=1), world.max(axis=1)
                    for left, front, right, back in passages:
                        self.assertGreaterEqual(min(right-left, back-front), 200)
                        # Floor seams and the 7 mm runner occupy the first cm.
                        hit = ((lo < (right, back, 320)) & (hi > (left, front, 1))).all(axis=1)
                        self.assertFalse(hit.any(), p["id"])

    def test_no_corridor_exemption_for_furniture_or_raised_surfaces(self):
        lot = self.lots["BLD_D3_049"]
        space = self.spaces[lot["id"] + "_Sp_01"]
        items = rooms.furnished_rooms(space)
        index = next(i for i, obj in enumerate(items) if obj["id"] == "Runner")
        for fields in (dict(variant=rooms.model("W5")), dict(variant=rooms.model("F14")),
                       dict(offsetCm=[33, 11, 2]), dict(offsetCm=[-52, 11, 0]),
                       dict(offsetCm=[33, -75, 0]), dict(layer="Primary")):
            with self.subTest(change=fields):
                trial = deepcopy(items)
                trial[index].update(fields)
                with self.assertRaises(ValueError):
                    rooms.validate(trial, space, self.catalog, lot)
        key = items[index]["variant"]
        for fields in (dict(collision="UBX"), dict(spanCm=[192, 526, 4]), dict(pivot="BottomCenter")):
            with self.subTest(change=fields):
                catalog = {**self.catalog, key: dict(self.catalog[key], **fields)}
                with self.assertRaises(ValueError):
                    rooms.validate(items, space, catalog, lot)

    def test_reject_missing_mesh_even_at_the_correct_count(self):
        wrong = dict(self.catalog)
        wrong["SM_Int_Registry_99"] = wrong.pop("SM_Int_Registry_02")
        self.assertEqual(len(wrong), len(self.catalog))
        with patch.object(sj, "load_catalog", return_value=wrong):
            with self.assertRaisesRegex(ValueError, "catalog"):
                importer.manifest()
        with self.assertRaisesRegex(ValueError, "placement"):
            importer.check_placements(wrong)
