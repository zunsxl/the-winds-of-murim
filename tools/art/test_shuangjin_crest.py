"""Shrine East Cross and south headland checks against the published FBXs, in cm."""

from collections import Counter
import math
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_shuangjin_sites import catalog, feet, landscape, mesh, placements, sj, surface, terrain, triangles, world
import assemble_shuangjin as city
import build_shuangjin_doors as doors
import build_shuangjin_scenes as scenes


HOUSES = {
    "BLD_D6_034": (11, "Workshop", "FoldedShutter", 234),
    "BLD_D6_035": (12, "TeaParlor", "SingleHinged", 550),
    "BLD_D6_036": (13, "Archive", "DoubleHinged", 327),
    "BLD_D6_037": (14, "MerchantShop", "ArcadeBay", 550),
}


# Loaded work positions in centimetres from the floor centre. Keep a
# straight, 84 cm wide approach to each one from the main aisle.
WORK_POSITIONS = {
    "BLD_D6_034": ("BrushRest", 146, 80),
    "BLD_D6_035": ("TeaRange", -152, 136),
    "BLD_D6_036": ("Ink", 130, 91),
    "BLD_D6_037": ("Bundle", 180, -113),
}


def part_bounds(row, house):
    """Transform the actual triangles and whole collision boxes into the house frame."""
    model = mesh(row["variant"])
    position = sj.local_cm(row["locationCm"], house["locationCm"], house["yawDeg"])
    frame = dict(locationCm=position, yawDeg=row["yawDeg"]-house["yawDeg"])
    vertices = world(np.asarray(model.render_verts_m)*100, frame)
    render = vertices[np.asarray(model.render_polys)]
    lo, hi = render.min(axis=1), render.max(axis=1)
    if model.collision_hulls:
        boxes = world(np.asarray([v for v, _ in model.collision_hulls.values()])*100, frame)
        lo = np.vstack((lo, boxes.min(axis=1)))
        hi = np.vstack((hi, boxes.max(axis=1)))
    return lo, hi


class ShrineCross(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layout = sj.load_layout()
        cls.lots = {r["id"]: r for r in cls.layout["Lots"]}
        cls.doors = {r["buildingId"]: r for r in cls.layout["Doors"] if r["buildingId"] in HOUSES}
        cls.items = placements(6)
        cls.pieces = {k: [r for r in cls.items.values() if r["ownerId"] == k] for k in HOUSES}
        cls.street = {}
        cls.heightmap = terrain()
        street = cls.items["Street_D6"]
        for kind, faces in triangles(mesh(street["variant"])):
            faces = world(faces, street)
            low, high = faces.min(axis=1), faces.max(axis=1)
            local = (low[:, 0] < 14300) & (high[:, 0] > 10300) & (low[:, 1] < 26100) & (high[:, 1] > 22300)
            cls.street[kind] = faces[local]

    def test_households_and_consumers(self):
        required = {f"SM_Kit_D6_{n:02}" for n in range(11, 15)}
        for family, count in (("Int_CrestCraft", 13), ("Trade_CrestWork", 7), ("Trade_CrestSign", 3)):
            required.update(f"SM_{family}_{i:02}" for i in range(1, count+1))
        used = Counter(r["variant"] for items in self.pieces.values() for r in items)
        self.assertEqual({k for k in catalog() if "Crest" in k or k in sj.CREST_HOUSES}, required)
        self.assertEqual({k: used[k] for k in required}, dict.fromkeys(required, 1))
        self.assertEqual(len(self.doors), 2)
        for key, (number, purpose, entry, _) in HOUSES.items():
            room, = [r for r in self.layout["Spaces"] if r["buildingId"] == key]
            self.assertEqual(self.items[key]["variant"], f"SM_Kit_D6_{number:02}")
            self.assertEqual((room["purpose"], room["floor"]), (purpose, 0))
            if room["hasOpenFrontCounter"]:
                self.assertNotIn(key, self.doors)
                self.assertEqual(self.items[key+"_Front"]["variant"], f"SM_Storefront_{entry}_01")
                self.assertTrue(self.items[room["id"]+"_Counter"]["shelteredInterior"])
            else:
                self.assertEqual(self.doors[key]["variant"], entry)
            self.assertTrue({"Primary", "Functional", "Incidental", "Fixture"} <=
                            {r["layer"] for r in self.pieces[key] if r["spaceId"] == room["id"]})

        # Only fittings on the registered sill returns are outside the stall recipes.
        fittings = {k: catalog()[k] for k in required if "CrestWork" in k}
        scenes.validate([], fittings)
        fittings["SM_Trade_CrestWork_08"] = fittings["SM_Trade_CrestWork_01"]
        with self.assertRaisesRegex(ValueError, "Unassigned freestanding trades"):
            scenes.validate([], fittings)

    def test_sills_and_two_metre_approaches(self):
        for key, (_, _, _, distance) in HOUSES.items():
            half = self.lots[key]["footprintCm"][2][1]
            length = np.linspace(0, distance, 1+math.ceil(distance/3))
            u, v = np.meshgrid(np.arange(-100, 101, 5), -half-length, indexing="ij")
            sample = np.c_[u.ravel(), v.ravel(), np.zeros(u.size)]
            poses = world(sample, self.items[key])
            ground = landscape(self.heightmap, poses)
            for kind, faces in self.street.items():
                with self.subTest(house=key, surface=kind):
                    levels = surface(faces, poses, 100)
                    self.assertTrue(np.isfinite(levels).all())
                    self.assertTrue((ground <= levels+.01).all())
                    grid = levels.reshape(u.shape)
                    self.assertLessEqual(abs(grid[len(grid)//2, 0]-poses[0, 2]), 1)
                    self.assertLessEqual(abs(np.diff(grid, axis=1)).max(), 18.01)

    def test_seven_work_bays_and_sign_cleats(self):
        for pieces in self.pieces.values():
            for row in pieces:
                name = row["variant"]
                if name.startswith("SM_Trade_CrestWork_"):
                    self.assertEqual(row["supportId"], "Street_D6")
                    points = feet(row)
                    for kind, faces in self.street.items():
                        with self.subTest(station=row["id"], surface=kind):
                            self.assertLessEqual(abs(surface(faces, points, 1)-points[:, 2]).max(), 1)
                if name.startswith("SM_Trade_CrestSign_"):
                    owner = self.items[row["ownerId"]]
                    self.assertEqual(row["supportId"], owner["id"])
                    point = catalog()[owner["variant"]]["sockets"]["TradeSign"]
                    np.testing.assert_allclose(row["locationCm"], world(point, owner), atol=.01)
                    # Measure the gap to the timber underside at every hanging loop.
                    sign = world(np.asarray(mesh(name).render_verts_m)*100, row)
                    tips = sign[sign[:, 2] >= sign[:, 2].max()-.41]
                    roof = world(dict(triangles(mesh(owner["variant"])))["visible"], owner)
                    flip = np.array([1, 1, -1])
                    bearing = -surface(roof[:, ::-1]*flip, tips*flip, 1)
                    self.assertLessEqual(abs(bearing-tips[:, 2]).max(), 1, row["id"])

    def test_inside_lane_staff_turns_and_loaded_door_sweeps(self):
        variants = self.layout["DoorsIndex"]["variants"]
        for key, pieces in self.pieces.items():
            house, lot = self.items[key], self.lots[key]
            depth = lot["footprintCm"][2][1]
            # Public passage above the thin woven mat. Doorways have their
            # own swept envelope below. Neither volume can borrow wall space.
            zones = [(-100, -depth+100, 1.1, 100, depth-80, 320)]
            name, u, v = WORK_POSITIONS[key]
            zones.append((min(0, u)-42, v-42, 1.1, max(0, u)+42, v+42, 205))
            # Approach the tool itself, not just a clear corner of its desk.
            tool = self.items[f"{key}_Sp_01_{name}"]
            worker = sj.transform_cm((u, v, 0), house["locationCm"], house["yawDeg"])
            if name == "TeaRange":
                targets = np.array([tool["steamSourceCm"]])  # kettle spout
            else:
                targets = world(np.asarray(mesh(tool["variant"]).render_verts_m)*100, tool)
            self.assertLessEqual(np.linalg.norm(targets[:, :2]-worker[:2], axis=1).min(), 85, name)
            if key not in self.doors:
                x, y, end = (-234, -154, -35) if key.endswith("034") else (-235, -185, -27)
                # Continuous 84 cm turn from the middle aisle around the end
                # of the counter, then along the worker's side to its centre.
                zones.extend(((x-42, y-42, 1.1, 42, y+42, 205),
                              (x-42, y-42, 1.1, x+42, end+42, 205)))
            bounds = []
            for row in pieces:
                if row["layer"] == "Door":
                    continue
                lo, hi = part_bounds(row, house)
                bounds.append((lo, hi))
                for zone in zones:
                    crosses = ((lo < np.array(zone[3:])-.01) & (hi > np.array(zone[:3])+.01)).all(axis=1)
                    self.assertFalse(crosses.any(), (row["id"], zone))
            if key in self.doors:
                door = self.doors[key]
                stop = doors.mounted_stops(lot, door, self.layout, variants)
                pivot = sj.local_cm(door["locationCm"], lot["centerCm"], lot["yawDeg"])
                fixed = tuple(np.vstack(s)-pivot for s in zip(*bounds))
                leaf = mesh("SM_Door_"+door["variant"]+"_01")
                (vertices, _), = leaf.collision_hulls.values()
                points = np.array(vertices)*100
                free = doors.sweep(door, variants[door["variant"]], fixed,
                                   (points.min(axis=0), points.max(axis=0)), stop)
                self.assertGreaterEqual(free, 160, key)

    def test_steam_follows_cup_and_spout(self):
        rows = {k: r for d in range(1, 7) for k, r in placements(d).items()}
        batches = city.local_batches(self.layout, rows, catalog())
        self.assertLessEqual(len(batches), 48)
        self.assertTrue(all(0 < len(v) <= 64 for v in batches.values()))
        for key in ("BLD_D6_035_TeaSeat", "BLD_D6_035_Sp_01_TeaRange"):
            row = rows[key]
            offset, plume = sj.CREST_TEA[row["variant"]]
            xyz = world(offset, row)
            self.assertIn("M11", row["motionIds"])
            np.testing.assert_allclose(xyz, row["steamSourceCm"], atol=.01)
            self.assertEqual(sum(math.dist(src, xyz) < .01 and tuple(size) == plume
                                 for src, size in batches[6, "Cooking"]), 1)


if __name__ == "__main__":
    unittest.main()
