"""Check loaded timber stairs and reloaded stone entrances. Staged tests use the exported FBXs."""
import json
import unittest
from concurrent.futures import ProcessPoolExecutor
from types import SimpleNamespace

import numpy as np

from tools.shuangjin.arch.check_stairs import read_faces, read_mesh
from tools.shuangjin.arch.geo import rz
from tools.shuangjin.arch.joinery import MAX_RISE
from tools.shuangjin.arch.landmarks import check_stairs, doorways, stairways
from tools.shuangjin.common import frame
from tools.shuangjin.dressing.footing import rotation
from tools.shuangjin.engine import solids
from tools.shuangjin.navigation.dressing import bounds, dressing

NAMES = [n for n, _ in stairways.LOT.values()]


def room(foot_gap):
    """A floor 6 m square, walled on the west side, with a post foot_gap metres from that wall."""
    def slab(x0, y0, x1, y1, z0, z1):
        p = np.array([[x, y, z] for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))], float)
        f = [(4, 5, 6, 7), (3, 2, 1, 0), *[(i, (i + 1) % 4, (i + 1) % 4 + 4, i + 4) for i in range(4)]]
        return doorways.triangles(f, p)
    return np.concatenate([slab(0, 0, 6, 6, -.1, 0), slab(-.1, 0, 0, 6, 0, 3), slab(foot_gap, 2.9, 6, 3.1, 0, 3)])


class RouteWidth(unittest.TestCase):
    def test_measures_a_known_gap(self):
        for gap in (.3, 1.2, 1.6):
            found, at = stairways.width(room(gap), 0, (.1, 4, gap, 5), (3, 1))
            self.assertLessEqual(found, gap + stairways.CELL)
            self.assertGreaterEqual(found, gap - 3 * stairways.CELL)
            self.assertLess(abs(at[1] - 3), .8)

    def test_closed_wall_gives_no_route(self):
        self.assertEqual(stairways.width(room(-.05), 0, (1, 4, 2, 5), (3, 1))[0], 0)


class StairChecks:
    def test_foot_and_head_admit_a_carrier(self):
        self.assertEqual(sum(map(len, self.found.values())), len(check_stairs.TIMBER))
        for name, rows in self.found.items():
            for r in rows:
                with self.subTest(landmark=name, flight=r["flight"]):
                    self.assertTrue(r["ok"], f"foot {r['foot']:.2f} m near {r['at'][0]}, head {r['head']:.2f} m near {r['at'][1]}")

    def test_customs_approach(self):
        # The first flight of 24 began 0.32 m from the west wall. The hall door on the way is 1.6 m wide and reads up to 5 cm short.
        low, high = self.found["customs"]
        self.assertGreater(low["foot"], 1.55)
        self.assertGreater(min(low["head"], high["foot"]), 1.9)     # a landing as deep as the stair is wide

    def test_customs_stair_is_two_metres_wide(self):
        # The primary stair rule in architecture.md. The lower flight was once 1.6 m.
        for r in self.found["customs"]:
            self.assertGreaterEqual(round(r["clear"], 3), 2.0, r["flight"])


class BuiltStairs(StairChecks, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with ProcessPoolExecutor(4) as ex:
            cls.found = dict(zip(NAMES, ex.map(stairways.measured, NAMES)))


class StagedStairs(StairChecks, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.found = {n: stairways.survey(doorways.staged(i), n) for n, i in stairways.LOT.values()}


class StagedEntrances(unittest.TestCase):
    def test_non_blocking_prop_bounds_cover_the_rendered_meshes(self):
        # Compare the bake's upright boxes against raw FBX vertices after the full placement transform.
        # The fast route test independently clips all shipped links against the expanded boxes.
        vertices = {}
        for row, mesh in dressing():
            name = row["mesh"]
            if name not in vertices:
                vertices[name] = read_mesh(mesh, np.eye(3))[0] * [100, -100, 100]
            raw = vertices[name] * row.get("scale", 1)
            world = rotation(SimpleNamespace(**row)).apply(raw) + row["at"]
            center, half, yaw = bounds(row, mesh)
            local = (world - center) @ rz(yaw)
            # The manifest rounds dimensions in metres. Allow 0.2 mm, inside the 1 mm route tolerance.
            self.assertLessEqual((abs(local) - half).max(), .02, (row["owner"], name, row["at"]))
        self.assertTrue(vertices)

    def test_loft_routes_go_around_the_drying_sails(self):
        # Only the lower battens have collision. Include the full rendered panels in this check.
        lot = next(lot for lot in frame.load_city()["lots"] if lot["id"] == "D1-01")
        self.assertEqual(lot["yaw"], 0)
        data = frame.ROOT / "Content/Data/Footpaths"
        pages = [json.loads(path.read_bytes()) for path in sorted(data.glob("[0-9][0-9][0-9].json"))]
        points = np.array([point for page in pages for point in page["points"]])
        pairs = np.array([link[:2] for page in pages for link in page["links"]])
        local = points * (.01, -.01, .01) - frame.world_bl(lot["e"], lot["s"], lot["floor"])
        links = local[pairs]
        loft = links[((abs(links[:, :, 0]) < lot["w"] / 2) & (abs(links[:, :, 1]) < lot["d"] / 2)
                      & (abs(links[:, :, 2] - 4) < .2)).all(axis=1)]
        self.assertTrue(len(loft))
        meshes = doorways.read("Manifest/Landmarks.json")["meshes"]
        fixtures = next(row for row in meshes if row["name"] == "SM_BlackMarketDen_Fixtures")
        faces, slots = read_faces(fixtures, np.eye(3))
        cloth = faces[slots == fixtures["slots"].index("Cloth_Sail")].reshape(-1, 3)
        # Bound each panel in plan. Even on an 8 m link every point is within 1 cm of a sample.
        path = np.linspace(loft[:, 0, :2], loft[:, 1, :2], 401)
        for side in (-1, 1):
            panel = cloth[(cloth[:, 0] * side > 0) & (cloth[:, 2] > 4), :2]
            nearest = np.clip(path, panel.min(axis=0), panel.max(axis=0))
            self.assertGreater(np.linalg.norm(path - nearest, axis=2).min(), .31)
        # The room also has separate, non-colliding pieces with no faces in the fixture mesh.
        props = {"SM_Sail_Hung", "SM_Net_Hung"}
        stock = {r["name"]: r for r in doorways.read("Manifest/Trade.json")["meshes"]}
        dressing = doorways.read("Placements/rooms_dressing_D1.json")["rows"]
        panels = [r for r in dressing if r.get("room") == "D1-01_Loft" and r["mesh"] in props]
        self.assertEqual({p["mesh"] for p in panels}, props)
        for row in panels:
            self.assertFalse(row["solid"])
            self.assertEqual((row["yaw"], row.get("scale", 1)), (0, 1))
            vertices, *_ = read_mesh(stock[row["mesh"]], np.eye(3))
            origin = np.array(row["at"]) * (.01, -.01, .01) - frame.world_bl(lot["e"], lot["s"], lot["floor"])
            prop = vertices + origin
            self.assertLess(prop[:, 2].min(), 4 + 1.72)
            nearest = np.clip(path, prop[:, :2].min(axis=0), prop[:, :2].max(axis=0))
            self.assertGreater(np.linalg.norm(path - nearest, axis=2).min(), .31, row["mesh"])

    def test_service_alleys_leave_a_metre_of_tread_and_no_spouts(self):
        walls = {r["name"]: r for r in doorways.read("Manifest/Walls.json")["meshes"]}
        lots = {lot["id"]: lot for lot in frame.load_city()["lots"]}
        for lot, wall in (("D3-01", "SM_Retaining_03_02"), ("D4-01", "SM_Retaining_05_03")):
            with self.subTest(lot=lot):
                west, east = [f for f in check_stairs.ENTRIES[lot] if abs(f[3]) == 90]
                for name, x, y, yaw, bottom, top, count, going in (west, east):
                    slabs = (check_stairs.surfaces(name)["Stone_Step"] - (x, y, 0)) @ rz(yaw)
                    centre = slabs.mean(axis=1)
                    size = np.ptp(slabs, axis=1)
                    for k in range(count):
                        z = bottom + (top - bottom) * (k + 1) / count
                        depth = going if k < count - 1 else .95
                        at = k * going + depth / 2
                        tread = ((abs(centre[:, 0]) < .02) & (abs(centre[:, 1] - at) < .05)
                                 & (abs(centre[:, 2] - z) < .01) & (size[:, 2] < .001))
                        self.assertTrue((tread & (size[:, 0] >= 1.) & (size[:, 1] >= depth - .03)).any())

                # The retaining line lies 1.2 m north of each plinth. Read the other FBX in world metres.
                x, y, z = frame.world_bl(lots[lot]["e"], lots[lot]["s"], lots[lot]["floor"])
                outer = y + lots[lot]["d"] / 2 + 1.2
                vx, vy, vz = read_mesh(walls[wall], np.eye(3))[0].T
                # Include the garden wall on the west and continue east up to the return at the corner.
                near = ((vx > x + west[1] - 2.75) & (vx < x + lots[lot]["w"] / 2 + .6)
                        & (abs(vy - outer) < .6) & (vz > z + west[4]) & (vz < z + 1.8))
                self.assertTrue(near.any())
                self.assertLessEqual(outer - vy[near].min(), .061, "retaining wall projects over the treads")

    def test_no_ground_cover_through_the_service_steps(self):
        from tools.shuangjin.nature.repair import under_steps
        self.assertTrue(under_steps({"mesh": "SM_Grass_Mid_B", "at": [-5711.2, -21107.5, 797.0]}))
        self.assertFalse(under_steps({"mesh": "SM_Grass_Mid_B", "at": [-5711.2, -21107.5, 1100.0]}))
        rows = doorways.read("Placements/nature.json")["rows"]
        self.assertFalse([row["at"] for row in rows if under_steps(row)])

    def test_visible_steps_and_continuous_collision_up_to_the_sill(self):
        stock = {r["name"]: r for r in doorways.read("Manifest/Landmarks.json")["meshes"]}
        down = np.array([0, 0, -1])
        self.assertEqual(sum(map(len, check_stairs.ENTRIES.values())), 7)
        for lot, flights in check_stairs.ENTRIES.items():
            mesh = "SM_" + flights[0][0]
            faces, _ = solids.collision(mesh, stock[mesh])
            faces *= (.01, -.01, .01)  # Unreal centimetres to local metres, +Y north
            for flight in flights:
                _, x, y, yaw, bottom, top, count, going = flight
                with self.subTest(lot=lot, foot=(x, y)):
                    self.assertLessEqual(check_stairs.check(flight, timber=False), MAX_RISE)
                    local = (faces - (x, y, 0)) @ rz(yaw)
                    run = (count - 1) * going
                    # Side flights turn on a landing extending 95 cm to the door centre.
                    end = run + (.95 if abs(yaw) == 90 else .1)
                    stations = np.linspace(0, end, 1 + int(np.ceil(end / .1)))
                    for offset in (-.3, 0, .3):
                        z = np.array([top + .1 - solids.ahead((offset, s, top + .1), down, local) for s in stations])
                        self.assertTrue(np.isfinite(z).all(), f"missing support at offset {offset:g} m")
                        rises = np.diff(z, prepend=bottom)
                        self.assertGreaterEqual(min(rises), -.001)
                        self.assertLessEqual(max(rises), MAX_RISE)
                        np.testing.assert_allclose(z[stations >= run], top, atol=.01)


if __name__ == "__main__":
    unittest.main()
