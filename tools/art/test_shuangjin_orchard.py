"""Read back the southern D5 harvest, moon gate and covered staircase in cm."""

from collections import Counter
from itertools import product
import math
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_shuangjin_sites import catalog, feet, landscape, mesh, placements, sj, surface, terrain, triangles, world
from test_shuangjin_floors import cut, inspect_fbx_extended
import assemble_shuangjin as city


def surfaces(item):
    for kind, faces in triangles(mesh(item["variant"])):
        if len(faces):
            yield kind, world(faces, item)


def crosses(faces, low, high):
    """Clip the whole face. A long beam can cross the aisle with all its vertices outside."""
    nearby = ((faces.max(axis=1) > low) & (faces.min(axis=1) < high)).all(axis=1)
    for face in faces[nearby]:
        for axis in range(3):
            face = cut(face, axis, low[axis], 1)
            if not face:
                break
            face = cut(face, axis, high[axis], -1)
            if not face:
                break
        if face:
            return True
    return False


class SouthOrchard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        layout = sj.load_layout()
        cls.links = {r["id"]: r for r in layout["Links"]}
        cls.cover = {r["id"]: r["boxCm"] for r in layout["Cover"]}
        cls.lots = {r["id"]: r for r in layout["Lots"]}
        cls.items = placements(5)
        cls.harvest = {k: r for k, r in cls.items.items() if k.startswith("SouthOrchard_")}
        cls.ground = terrain()
        cls.supports = {}
        for key in ("Street_D5", "CONN_D5_082", "CONN_D5_083", "CONN_D5_084"):
            table = {}
            for kind, faces in surfaces(cls.items[key]):
                if key == "Street_D5":
                    low, high = faces.min(axis=1), faces.max(axis=1)
                    faces = faces[(low[:, 0] < 22800) & (high[:, 0] > 16100)
                                  & (low[:, 1] < 14700) & (high[:, 1] > 6900)]
                table[kind] = faces
            cls.supports[key] = table
        cls.street = cls.supports["Street_D5"]

    def test_stock_and_owners(self):
        expected = set()
        for family, designs, placed in (("Persimmon", 4, 8), ("Orchard", 5, 19), ("Harvest", 6, 7)):
            stock = {f"SM_Trade_{family}_{i:02}" for i in range(1, designs+1)}
            self.assertEqual({k for k, v in catalog().items() if v["category"] == family}, stock)
            self.assertEqual(sum(r["variant"] in stock for r in self.harvest.values()), placed)
            expected.update(stock)
        self.assertEqual({r["variant"] for r in self.harvest.values()}, expected)
        for model in expected:
            layers = mesh(model).color_layers
            if model.startswith("SM_Trade_Persimmon_") or model.startswith("SM_Trade_Orchard_") and not model.endswith("_05"):
                red = np.asarray(layers["WindWeights"])[:, 0]
                self.assertEqual(red.min(), 0, model)
                self.assertGreater(red.max(), 0, model)
            else:
                self.assertNotIn("WindWeights", layers, model)
        self.assertEqual(Counter(r["ownerId"] for r in self.harvest.values()),
                         {"CONN_D5_118": 20, "CONN_D5_082": 14})
        street = mesh(self.items["Street_D5"]["variant"])
        self.assertEqual(street.material_names, ["StoneWrap", "WharfTimberWrap", "CanalMasonryWrap",
                                                "ContactClamp", "CurvedFlagstoneClamp", "SoilWrap"])
        self.assertEqual(len(street.sockets_cm), sum(k.startswith("BLD_D5_") for k in self.lots))

    def test_footings_and_hangers(self):
        for key, row in self.harvest.items():
            self.assertEqual(row["supportId"], "Street_D5")
            rim = feet(row)
            self.assertTrue(len(rim), key)
            for kind, faces in self.street.items():
                with self.subTest(piece=key, deck=kind):
                    # Check the terrace itself and both landscape diagonals.
                    z = surface(faces, rim, 250)
                    self.assertLessEqual(abs(rim[:, 2]-z).max(), 1)
                    self.assertLessEqual((landscape(self.ground, rim)-z).max(), 1)

        # Measure the foot of the wall, not the stair on top of its sleeper.
        for key in ("CONN_D5_082", "CONN_D5_083", "CONN_D5_118"):
            rim = feet(self.items[key])
            for kind, faces in self.street.items():
                self.assertLessEqual(abs(surface(faces, rim, 4)-rim[:, 2]).max(), .35, (key, kind))

        self.assertEqual(self.cover["COV_CONN_D5_083"], [20230, 14090, 2364, 21070, 14610, 2744])
        for owner, prefix, count in (("CONN_D5_082", "OrchardMoonGate_Lamp_", 2),
                                     ("CONN_D5_083", "CrestCloister_", 6),
                                     ("CONN_D5_084", "SouthOverlook_BenchTea", 2)):
            props = [v for k, v in self.items.items() if k.startswith(prefix)]
            self.assertEqual(len(props), count)
            for row in props:
                key = row["id"]
                self.assertEqual(row["supportId"], owner, key)
                if "Lamp_" in key:
                    # Only the visible bracket carries a hanging lantern.
                    # Reflect its upper rim and the downward-facing timber.
                    v = world(np.asarray(mesh(row["variant"]).render_verts_m)*100, row)
                    top = v[v[:, 2] >= v[:, 2].max()-.15] * [1, 1, -1]
                    underside = self.supports[owner]["visible"][:, ::-1] * [1, 1, -1]
                    self.assertLessEqual(abs(surface(underside, top, 4)-top[:, 2]).max(), .2, key)
                else:
                    rim = feet(row)
                    for kind, faces in self.supports[owner].items():
                        self.assertLessEqual(abs(surface(faces, rim, 4)-rim[:, 2]).max(), .2, (key, kind))

    def check_walk(self, x, y, *, gate=False):
        x, y = np.broadcast_arrays(x, y)
        points = np.column_stack((x.ravel(), y.ravel(), np.full(x.size, 2125)))
        soil = landscape(self.ground, points)
        decks = []
        for kind, faces in self.street.items():
            z = surface(faces, points, 1200)
            if gate:
                sill = surface(self.supports["CONN_D5_082"][kind], points, 6)
                z = np.maximum(z, sill)
            self.assertTrue(np.isfinite(z).all(), kind)
            self.assertLessEqual((soil-z).max(), .02, kind)
            self.assertLessEqual(abs(np.diff(z.reshape(x.shape), axis=1)).max(), 18, kind)
            decks.append(z)
        self.assertLessEqual(abs(decks[0]-decks[1]).max(), 4)

    def test_risers_landings_and_turns(self):
        # Sample across, then along, each ribbon. Include both oblique
        # junctions and the raised west approach to the covered arcade.
        for path, start, end, reverse in (("SouthOrchardCross", 16350, 22256, False),
                                          ("SouthTerraceCrest", 16590, 22650, False),
                                          ("UpperRidgeHutong", 7400, 14201, True),
                                          ("MidTerraceHutong", 7400, 9800, True)):
            with self.subTest(path=path):
                axis = int(reverse)
                route = np.array(self.links["LNK_D5_"+path]["pointsCm"])
                along = np.arange(start+.2, end, 4)
                across = np.interp(along, route[:, axis], route[:, 1-axis])+np.arange(-100, 101, 20)[:, None]
                if reverse:
                    self.check_walk(across, along)
                else:
                    self.check_walk(along, across)
        offsets = np.arange(-100, 101, 10)[:, None]
        self.check_walk(20680+offsets, np.arange(8450.35, 9320, 3), gate=True)
        self.check_walk(np.arange(20690.35, 19934, -3), 9220+offsets)
        self.check_walk(17138+offsets, np.arange(8450.2, 9225, 3))
        self.check_walk(17950+offsets*.45, np.arange(14354.55, 14531, 3))

        sills = catalog()[self.items["Street_D5"]["variant"]]["sockets"]
        for number in (59, 60, 90, 91, 108, 109, 110):
            with self.subTest(house=number):
                key = f"BLD_D5_{number:03}"
                x, y, _ = sills["Sill_"+key]
                yaw = math.radians(self.lots[key]["yawDeg"])
                c, s = math.cos(yaw), math.sin(yaw)
                road = 19370 if number in (59, 60) else 22110
                distance = 376 if number == 110 else abs(x-road)
                a, b = offsets*.88, np.arange(.15, distance, 2.5)
                self.check_walk(x+c*a+s*b, y+s*a-c*b)

    def test_aisles_and_headroom(self):
        # A 2 m passage by the ladder and drying rack, the round side
        # gate, and the full 360 cm clearance promised under the arcade.
        clear = {
            "picker": ((17038, 8609, 1745), (17238, 9225, 2063)),
            "garden seat": ((19990, 10424, 2164), (20248, 10615, 2420)),
            "drying rack": ((19961, 8752, 2103), (20161, 9080, 2420)),
            "yard": ((19961, 9080.3, 2099), (20161, 9320, 2416)),
            "turn": ((19970, 9118, 2126), (20777, 9318, 2410)),
            "moon gate": ((20580, 8867, 2130), (20780, 9038, 2387)),
            "arcade": ((20240, 14250, 2367), (21050, 14450, 2724)),
        }
        for key, row in self.items.items():
            bounds = catalog()[row["variant"]]["boundsCm"]
            vertices = world(list(product(*zip(bounds[:3], bounds[3:]))), row)
            lo, hi = vertices.min(axis=0), vertices.max(axis=0)
            for name, (low, high) in clear.items():
                if (lo >= high).any() or (hi <= low).any():
                    continue
                decks = self.supports[key].items() if key in self.supports else surfaces(row)
                for kind, faces in decks:
                    self.assertFalse(crosses(faces, low, high), (name, key, kind))

    def test_bamboo_at_the_garden_seat(self):
        # Read the actual seed replay and all eleven stems. The same
        # clump under a later ID would renumber the remaining courtyards.
        rows = {k: r for i in range(1, 7) for k, r in placements(i).items()}
        layout = sj.load_layout()
        height = city.checked_height(rows, layout)
        ties = list(city.garland_ties(layout, rows, catalog(), height))
        grove = [site for site in city.planting(layout, rows, catalog(), height, ties)
                 if site["id"] == "Bamboo_Grove_02_0004"]
        self.assertEqual(len(grove), 1)
        self.assertEqual(grove[0]["family"], "Bamboo_Grove_02")
        x, y, z, yaw = grove[0]["point"]
        self.assertEqual([x, y, z, yaw], [20400, 10520, 2234, 113])
        source = city.ROOT / "Staging/Meshes/Foliage/SM_Bamboo_Grove_02.fbx"
        v = np.asarray(inspect_fbx_extended(source).render_verts_m)*100
        root = world(v[v[:, 2] < 1], dict(locationCm=[x, y, z], yawDeg=yaw))
        self.assertGreater(len(root), 0)
        self.assertLess((landscape(self.ground, root)-root[:, 2]).max(), 0)
        for kind, faces in self.street.items():
            buried = surface(faces, root, 30)-root[:, 2]
            self.assertGreaterEqual(buried.min(), 3.5, kind)
            self.assertLessEqual(buried.max(), 4.1, kind)
        self.check_walk(np.arange(19980.25, 20248, 2), np.arange(10426, 10615, 12)[:, None])

    def test_work_positions(self):
        # Stand at the ladder or on the working side of each sorting and
        # drying station. Test the rotated footprint as well as the soles.
        for name, width, back, front in (("Picker", 80, -135, -55), ("Sorting", 94, -124, -40),
                                         ("SunRack", 74, -124, -40)):
            row = self.harvest["SouthOrchard_"+name]
            with self.subTest(station=name):
                low, high = (-width/2, back, 1), (width/2, front, 215)
                points = world(list(product(np.linspace(-width/2, width/2, 9),
                                            np.linspace(back, front, 9), [0])), row)
                for kind, faces in self.street.items():
                    z = surface(faces, points, 70)
                    self.assertLessEqual(abs(points[:, 2]-z).max(), 1, kind)

                origin = row["locationCm"]
                inverse = dict(locationCm=[0, 0, 0], yawDeg=-row["yawDeg"])
                for key, piece in self.harvest.items():
                    if math.dist(origin, piece["locationCm"]) > 700:
                        continue
                    for kind, faces in surfaces(piece):
                        local = world(faces-origin, inverse)
                        self.assertFalse(crosses(local, low, high), (key, kind))

    def test_rails_climb_with_the_grips(self):
        # Independently surveyed post centres. A level box across a sloping
        # span used to stand over 20 cm proud of the grip at the lower end.
        edges = (
            ((19725.5, 14444.6, 2196), (19863.2, 14457.1, 2244), (19980.9, 14472.5, 2292),
             (20116, 14502.8, 2340), (20232, 14524, 2364)),
            ((19759.4, 14072.2, 2196), (19897, 14084.7, 2244), (20014, 14098.3, 2280),
             (20128.4, 14122.1, 2316), (20226, 14143, 2352)),
        )
        for edge in edges:
            for a, b in zip(edge, edge[1:]):
                points = np.linspace(a, b, 21)[3:-3]+[0, 0, 92]
                for kind, faces in self.street.items():
                    self.assertLessEqual(abs(surface(faces, points, 20)-points[:, 2]).max(), 1, (a, kind))


if __name__ == "__main__":
    unittest.main()
