"""Construction checks for roof ends, window leaves, gallery walks and the structural check itself."""
import copy
import math
import unittest
from unittest.mock import patch

import numpy as np

from tools.shuangjin.arch import check, doors, houses, joinery, roofs, softview
from tools.shuangjin.arch.geo import Fast
from tools.shuangjin.arch.landmarks import kit
from tools.shuangjin.common import frame


class ProjectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        city = frame.load_city()
        cls.lots = {q["id"]: q for q in city["lots"]}
        cls.context = houses.context(city)

    def house(self, lot):
        joined, canopy = self.context[lot]
        return houses.House(self.lots[lot], canopy, joined)

    def test_joined_ridge_ends_close_against_the_verge(self):
        # All three chains have wall seams of only 2 mm. Check the actual
        # ridge and the tile courses including the cap's projecting face.
        for lot, q in self.lots.items():
            if not any(q["joined"].values()):
                continue
            with self.subTest(lot=lot):
                h = self.house(lot)
                m = h.build()
                v = np.vstack(m.v)
                for material in ("Tile_Ridge", "Tile_Roof"):
                    faces = [f for f, k in zip(m.faces, m.fmat) if m.slots[k] == material]
                    roof = v[np.unique(np.concatenate(faces))]
                    for side in h.joined:
                        sign = 1 if houses.MAP[h.door_side][side] == "E" else -1
                        gap = q["w"] / 2 - (roof[:, 0] * sign).max()
                        self.assertGreaterEqual(gap, 0., (lot, side, material))
                        self.assertLess(gap, .02, (lot, side, material))

    def test_bookbinder_pent_fits_the_gable_gap(self):
        h = self.house("D4-44")
        m = h.build()
        v = np.vstack(m.v)
        limit = min(1., h.lot["gaps"]["W"] / 2 - .25)
        for planes in (v, np.vstack(m.hulls)):
            edge = -planes[planes[:, 2] > .30, 0].min() - h.W / 2
            self.assertLessEqual(edge, limit)
        self.assertGreater(h.sk.P, .70)

    def test_keeper_shutters_clear_each_other_and_the_entry_stones(self):
        h = self.house("D6-30")
        leaves = []
        build = joinery.shutter

        def track(m, *args, **kwargs):
            first = m.count
            build(m, *args, **kwargs)
            leaves.append(slice(first, m.count))

        sashes, sash = [], joinery.awning_sash

        def seen(m, x, y, z, *args, **kwargs):
            sashes.append((x, y, z))
            sash(m, x, y, z, *args, **kwargs)

        with patch.object(joinery, "shutter", track), patch.object(joinery, "awning_sash", seen):
            v = np.vstack(h.build().v)
        # Built facing south: a propped sash in the front windows would pass through the leaves.
        self.assertFalse([q for q in sashes if q[1] < h.y0 + .05 and q[2] < 2])
        north = h.D / 2
        panels = [v[k] for k in leaves if v[k, 1].max() > north + .20]
        self.assertEqual(len(panels), 4)
        panels.sort(key=lambda p: p[:, 0].min())
        end = h.rooms_out["steps"]["rect"][2]
        for panel in panels:
            self.assertGreater(panel[:, 0].min(), end)
            self.assertLessEqual(panel[:, 1].max() - north, h.lot["eaves"]["N"])
            self.assertLess(panel[:, 1].min(), north)
            end = panel[:, 0].max()

    def test_upturned_ridge_ends_keep_the_surveyed_limit(self):
        for lot, side in (("D4-37", "E"), ("D5-06", "W"), ("D6-08", "W"), ("D6-09", "S")):
            with self.subTest(lot=lot):
                h = self.house(lot)
                m = h.build()
                v = np.vstack(m.v)
                tile = [f for f, k in zip(m.faces, m.fmat) if m.slots[k] == "Tile_Ridge"]
                p = v[np.unique(np.concatenate(tile))]
                ridge = p[p[:, 2] > h.roof.ridge_z - .60]
                axis = 0 if side in "EW" else 1
                half = h.lot["w" if axis == 0 else "d"] / 2
                reach = ((1 if side == "E" else -1) * ridge[:, axis]).max() - half
                self.assertLessEqual(reach, h.lot["eaves"][side])
                self.assertGreater(reach, h.lot["eaves"][side] - .02)

    def test_ridge_end_limits_leave_other_roofs_alone(self):
        def make():
            return roofs.Roof(-5, 5, -4, 4, 4, over=.8, ridge_kind="curl", ridge_h=.32, seed="t")

        plain, same, drawn = Fast("a", 1), Fast("a", 1), Fast("a", 1)
        make().build(plain)
        make().build(same, curl_limits={})
        make().build(drawn, curl_limits={"E": .8})
        a, b, c = (np.vstack(m.v) for m in (plain, same, drawn))
        self.assertTrue(np.array_equal(a, b))
        self.assertAlmostEqual(a[:, 0].max() - 5, make().curl_tip("E"), delta=.02)
        self.assertGreater(a[:, 0].max(), 6.1)
        self.assertLessEqual(c[:, 0].max(), 5.86)
        self.assertAlmostEqual(a[:, 0].min(), c[:, 0].min())

    def test_packing_fills_the_gap_and_moves_nothing_else(self):
        def make(exposed):
            return roofs.Roof(-5, 5, -4, 4, 4, over=.8, tiers=2, seed="t", exposed=exposed)

        full, bare = Fast("a", 1), Fast("a", 1)
        make(True).build(full)
        with patch.object(roofs.Roof, "_packing", lambda *a: None):
            make(True).build(bare)
        a, b = np.vstack(full.v), np.vstack(bare.v)
        self.assertGreater(len(a), len(b))
        self.assertLess(full.triangles - bare.triangles, 2500)
        keep = {tuple(q) for q in a.round(6)}
        self.assertTrue(all(tuple(q) in keep for q in b.round(6)))
        with patch.object(roofs.Roof, "_packing", side_effect=AssertionError("hidden rafters need no packing")):
            make(False).build(Fast("a", 1))

    def test_gallery_walks_are_wide_and_clear(self):
        # D3-04 had a sash standing 0.8 m into a 1.0 m walk, D5-14 half-open shutters.
        for lot in ("D3-04", "D5-14"):
            with self.subTest(lot=lot):
                h = self.house(lot)
                v = np.vstack(h.build().v)
                room = next(r for r in h.rooms_out["rooms"] if r["purpose"] == "gallery")
                x0, y0, x1, y1 = room["rect"]
                self.assertGreaterEqual(min(x1 - x0, y1 - y0), 1.1)
                self.assertEqual(len(check.obstructions(v, room)), 0)
                middle = np.array([[(x0 + x1) / 2, -(y0 + y1) / 2, room["floor"] + 1.2]])
                self.assertEqual(len(check.obstructions(middle, room)), 1)

    def plan(self, lot):
        """Everything outside the walls of a house: plan east, south and height above water, vertices only."""
        h = self.house(lot)
        v, q = np.vstack(h.build().v), h.lot
        v = v[(np.abs(v[:, :2]) > [q["w"] / 2 + .06, q["d"] / 2 + .06]).any(1) & (v[:, 2] > .45)]
        return np.column_stack([*frame.lot_to_plan(q, v[:, 0], -v[:, 1]), v[:, 2] + q["floor"]])

    def test_corner_eaves_keep_clear_of_a_climbing_street_and_a_turned_neighbour(self):
        # ST-03a climbs past the rear corner of D5-02 at eave height.
        p = self.plan("D5-02")
        street = next(t for t in frame.load_city()["streets"] if t["id"] == "ST-03a")
        for a, b in zip(np.array(street["points"], float), np.array(street["points"][1:], float)):
            u = b - a
            t = np.clip((p[:, :2] - a[:2]) @ u[:2] / (u[:2] @ u[:2]), 0, 1)
            edge = np.linalg.norm(p[:, :2] - a[:2] - t[:, None] * u[:2], axis=1) - street["width"] / 2
            low = p[:, 2] - a[2] - t * u[2] < 2.4
            self.assertGreater(edge[low].min(initial=9), .25)
        # D3-36 turns a corner toward D3-31. Neighbours elsewhere keep about half a metre.
        a, b = self.plan("D3-31"), self.plan("D3-36")
        near = b[(b[:, None, :2] > a[:, :2].min(0) - 1).all((1, 2)) & (b[:, None, :2] < a[:, :2].max(0) + 1).all((1, 2))]
        self.assertGreater(min(np.linalg.norm(a - q, axis=1).min() for q in near), .5)

    def test_raised_loading_bays_have_a_step(self):
        # Three open sides of the south sling shed stand 0.25 m above the ground.
        h = self.house("D1-03")
        h.build()
        steps = [q for q in h.m.hulls if .33 < min(np.ptp(q[:, 0]), np.ptp(q[:, 1])) < .35 and -.18 < q[:, 2].max() < -.05]
        self.assertGreaterEqual(len(steps), 6)
        for q in steps:
            x, y = q[:, 0].mean(), q[:, 1].mean()
            out = np.array([x, y]) / [h.W / 2, h.D / 2]
            k = int(np.argmax(np.abs(out)))
            foot = [x, y]
            foot[k] += np.sign(out[k]) * .3
            self.assertLessEqual(-q[:, 2].max(), .18)
            self.assertLessEqual(q[:, 2].max() - h.ground(*foot), .18)

    def test_raised_shed_bay_is_railed(self):
        h = self.house("D1-09")
        h.build()
        bays = [o for o in h.openings if o["storey"] == 0 and o["kind"] == "open" and o["side"] == "W"]
        self.assertEqual([o["sill"] for o in bays], [.95])

    def test_propped_sash_hangs_outward_on_its_stick(self):
        for yaw in (0, 90, 180, -90):
            with self.subTest(yaw=yaw):
                panel, whole = Fast("a", 1), Fast("a", 1)
                joinery.lattice(panel, 0, 0, 1, .8, 1.4, yaw, "grid", True, 0, tilt=40)
                joinery.awning_sash(whole, 0, 0, 1, .8, 1.4, yaw, 40)
                frame_ = joinery._frame(yaw)
                a, b = (np.vstack(m.v) @ frame_ for m in (panel, whole))      # across, up, out
                low = a[a[:, 1] < a[:, 1].min() + .05]
                self.assertGreater(low[:, 2].min(), .8)                 # the foot is outside
                self.assertGreater(a[:, 2].min(), -.05)                 # nothing hangs into the room
                self.assertAlmostEqual(a[:, 1].max(), 2.4, delta=.05)   # hung from its head
                stick = b[len(a):]
                self.assertGreater(stick[:, 2].min(), -.01)
                self.assertLess(stick[:, 1].min(), 1.05)                # from the sill
                head = stick[stick[:, 1] > stick[:, 1].mean()].mean(0)
                t = math.radians(40)
                inner = 1.4 * math.sin(t) - (head[1] - 1 - 1.4 * (1 - math.cos(t))) * math.tan(t)
                self.assertAlmostEqual(head[2], inner, delta=.05)       # to the panel it carries

    def test_sashes_clear_shutters_walls_and_the_allowance(self):
        # Wide shutters (D6-30), sashes and folded leaves on one window (D3-09,
        # D5-01), a tight side gap (D4-44) and one gallery front (D3-04).
        for lot in ("D3-04", "D3-09", "D4-44", "D5-01", "D6-30"):
            h, leaves = self.house(lot), []
            shutter, sash = joinery.shutter, joinery.awning_sash

            def track(build, kind):
                def call(m, *args, **kwargs):
                    first = m.count
                    build(m, *args, **kwargs)
                    leaves.append((kind, first, m.count, args))
                return call

            with patch.object(joinery, "shutter", track(shutter, "shutter")), patch.object(joinery, "awning_sash", track(sash, "sash")):
                h.build()
            v = np.vstack(h.m.v)
            self.assertTrue([q for q in leaves if q[0] == "sash"], lot)
            taken = np.zeros(len(v), bool)
            for _, i, j, _ in leaves:
                taken[i:j] = True
            for kind, i, j, args in leaves:
                if kind != "sash":
                    continue
                with self.subTest(lot=lot, at=[round(float(q), 2) for q in args[:3]]):
                    at, w, height, tilt = np.array(args[:3]), args[3], args[4], math.radians(args[6])
                    f = joinery._frame(args[5])
                    side = "S" if f[1, 2] < -.5 else "N" if f[1, 2] > .5 else "E" if f[0, 2] > .5 else "W"
                    half = (h.D if side in "NS" else h.W) / 2
                    self.assertLessEqual((v[i:j] @ f[:, 2]).max() - half, h.eave[side])

                    def struck(points):
                        """Points in the wedge between the shut and the open sash, which also holds the stick."""
                        a = (points - at) @ f
                        depth = height - a[:, 1]                        # below the head
                        swing = np.arctan2(a[:, 2], depth)
                        reach = np.hypot(a[:, 2], depth)
                        return (np.abs(a[:, 0]) < w / 2 - .005) & (swing > .0) & (swing < tilt + .02) & (reach < height) & (a[:, 2] > .10)

                    for other, k, n, _ in leaves:
                        if k != i:
                            q = v[k:n]
                            q = np.concatenate([q[:-1] + (q[1:] - q[:-1]) * t for t in np.linspace(0, 1, 9)])
                            self.assertFalse(struck(q).any(), other)
                    self.assertFalse(struck(v[~taken]).any(), "part of the shell")


class BoardTests(unittest.TestCase):
    """No lamp shows between boards: no way through, and nothing edge-on that a shadowless lamp behind could light."""

    def uncovered(self, mesh, box, axis, tilts=((0, 0), (.6, .2), (-1.2, -.5))):
        """Share of straight and slanted sight lines through a box (lo, hi) that meet no face."""
        lo, hi = np.array(box, float)
        u, w = [i for i in range(3) if i != axis]
        v = np.vstack(mesh.v)
        tri = np.concatenate([v[[(f[0], f[i], f[i + 1]) for i in range(1, len(f) - 1)]] for f in mesh.faces])
        out = 0.0
        for a, b in tilts:
            q = tri.copy()
            q[..., u] += a * (q[..., axis] - (lo[axis] + hi[axis]) / 2)
            q[..., w] += b * (q[..., axis] - (lo[axis] + hi[axis]) / 2)
            cell = np.array([.0005, .02]) if hi[u] - lo[u] < 2.5 else np.array([.001, .05])
            size = np.ceil((hi[[u, w]] - lo[[u, w]]) / cell).astype(int)
            xy = (q[:, :, [u, w]] - lo[[u, w]]) / cell
            depth, _, _ = softview.raster(xy, np.zeros(xy.shape[:2]), *size)
            out = max(out, float(np.isinf(depth).mean()))
        return out

    def test_plank_doors_and_shutters_are_closed(self):
        for name in ("SM_Door_Plank_90", "SM_Door_Shutter_80", "SM_Door_Gate_120"):
            leaf = next(m for m in doors.leaves() if m.name == name)
            w = np.vstack(leaf.v)[:, 0].max()
            self.assertEqual(self.uncovered(leaf, ((.05, -.02, .08), (w - .05, .02, 2.40)), 1), 0, name)
        m = Fast("a", 1)
        joinery.shutter(m, 0, 0, 0, .9, 1.4)
        self.assertEqual(self.uncovered(m, ((-.40, -.02, .06), (.40, .02, 1.34)), 1), 0)
        # with the core taken out the same measure finds the joints
        core = m.faces[:6]
        m.faces[:6], m.fmat[:6], m.fuv[:6] = [], [], []
        self.assertEqual(len(core), 6)
        self.assertGreater(self.uncovered(m, ((-.40, -.02, .06), (.40, .02, 1.34)), 1), 0)

    def test_boarded_floors_are_closed(self):
        m = Fast("a", 1)
        joinery.floor_boards(m, 0, 2, 0, 2, 0)
        self.assertEqual(self.uncovered(m, ((.02, .02, -.05), (1.98, 1.98, .01)), 2), 0)
        m = Fast("a", 1)
        kit.planks(m, 0, 2, 0, 2, 0)
        self.assertEqual(self.uncovered(m, ((.02, .02, -.05), (1.98, 1.98, .01)), 2), 0)
        # A joint is a few millimetres deep, so a coarse level of detail has no black pit to open.
        v = np.vstack(m.v)
        beds = [v[list(f)][:, 2] for f in m.faces if .03 > np.ptp(v[list(f)], axis=0)[1] > .015 and np.ptp(v[list(f)][:, 2]) < 1e-6]
        self.assertGreater(max(z.max() for z in beds if z.max() < -.002), -.006)

    def test_boarded_walls_face_only_outward(self):
        for kind in ("planks", "worn", "lap"):
            m = Fast("a", 1)
            joinery.skin(m, (0, 0), (3, 0), 0, 2.4, kind, .085, edges=False)
            v = np.vstack(m.v)
            for f in m.faces:
                p = v[list(f)]
                n = np.cross(p[2] - p[0], p[3] - p[1])
                self.assertLess(n[1] / np.linalg.norm(n), -.99, kind)
            self.assertEqual(self.uncovered(m, ((.02, -.12, .02), (2.98, -.05, 2.38)), 1, ((0, 0),)), 0, kind)

    def test_the_city_check_sees_a_stepped_board(self):
        q = {"w": 6, "d": 6}
        m = Fast("a", 1)
        joinery.skin(m, (-2.88, -2.88), (2.88, -2.88), 0, 2.4, "planks", .085)
        self.assertEqual(check.lamp_edges(m, q), [])
        for x in (-1, 0, 1):        # the riser between two boards, as it was
            m.add([(x, -2.955, 0), (x + .006, -2.975, 0), (x + .006, -2.975, 2.4), (x, -2.955, 2.4)], [(0, 1, 2, 3)], "Timber_Dark")
        self.assertEqual(check.lamp_edges(m, q), [("S", 3, 7.2)])

    def test_no_daylight_beside_a_shop_counter(self):
        room = {"counters": [{"room": "x", "from": [-1.0, 0.0], "to": [1.0, 0.0]}]}

        def shop(gap):
            m = Fast("a", 1)
            joinery.counter(m, (-1 + gap, 0), (1 - gap, 0), 0)
            for x in (-1.115, 1.115):
                joinery.post(m, x, -.16, 0, 2.5, .23)
            return m

        self.assertEqual(check.counter_slits(shop(0), room), [])
        self.assertEqual({e for _, e, _ in check.counter_slits(shop(.05), room)}, {"from", "to"})

    def test_one_window_is_lit_or_dark_as_a_whole(self):
        def away(build):
            """Vacancy written on each piece of paper that the call makes."""
            m = Fast("a", 1)
            build(m)
            k, c = m.slots.index("Paper_Window"), np.vstack(m.c)
            return {float(c[f[0], 2]) for f, j in zip(m.faces, m.fmat) if j == k}

        for seed in range(12):
            def pane(m, seed=seed):
                m.rng.seed(seed)
                joinery.lattice(m, 0, 0, 0, 1.2, 1.4, retainers=bool(seed % 2))
            self.assertEqual(len(away(pane)), 1)        # a pasted patch follows its pane
        for name in ("SM_Door_Slide_120", "SM_Door_Slide_120_L", "SM_Door_Lattice_90"):
            leaf = next(m for m in doors.leaves() if m.name == name)
            k, c = leaf.slots.index("Paper_Window"), np.vstack(leaf.c)
            self.assertEqual({float(c[f[0], 2]) for f, j in zip(leaf.faces, leaf.fmat) if j == k}, {0.0}, name)


class CheckTests(unittest.TestCase):
    """The structural check reports a fault through its exit code."""
    @classmethod
    def setUpClass(cls):
        city = frame.load_city()
        cls.lot = next(q for q in city["lots"] if q["id"] == "D6-30")
        joined, canopy = houses.context(city)["D6-30"]
        h = houses.House(cls.lot, canopy, joined)
        cls.mesh = h.build()
        cls.rooms, cls.doors = h.rooms_out, h.door_rows(frame.lot_to_plan, frame.ue)

    def test_clean_house_and_blocked_door(self):
        self.assertEqual(check.findings(self.mesh, self.lot, self.rooms, self.doors), {})
        mesh = copy.deepcopy(self.mesh)
        e, s, _ = frame.plan(*self.doors[0]["at"][:2])
        r = -np.radians(self.lot["yaw"])
        de, ds = e - self.lot["e"], s - self.lot["s"]
        mesh.hull_box((de * np.cos(r) - ds * np.sin(r), -(de * np.sin(r) + ds * np.cos(r)), 1.2), (.6, .6, 1.0))
        self.assertIn("door blocked", check.findings(mesh, self.lot, self.rooms, self.doors))

    def test_street_doors_swing_clear(self):
        # The stair post stood in the arc at D2-19 and D4-31, the annex wall at D3-21 and D3-45. D6-17 has a back door too.
        # check.py sweeps the doors of all 205 houses.
        city = frame.load_city()
        near = houses.context(city)
        for lot in ("D2-19", "D3-21", "D3-45", "D4-31", "D6-17"):
            with self.subTest(lot=lot):
                q = next(x for x in city["lots"] if x["id"] == lot)
                h = houses.House(q, near[lot][1], near[lot][0])
                mesh = h.build()
                rows = h.door_rows(frame.lot_to_plan, frame.ue)
                self.assertTrue(all(d["width"] >= 160 for d in rows))
                self.assertEqual(check.struck(mesh, q, rows), [])
                self.assertEqual(check.findings(mesh, q, h.rooms_out, rows).get("door blocked"), None)
        # Hung on the wall's centre line, as they were, the leaves dig into their jambs.
        old = [{**d, "at": [*frame.ue(*frame.lot_to_plan(q, *h.local(*h.doors[0]["c"])), q["floor"])]} for d in rows[:1]]
        self.assertTrue(check.struck(mesh, q, old))

    def test_every_fault_fails_and_accepted_bays_are_exact(self):
        rooms = [{"rooms": [{"id": i, "openings": [{"kind": "open", "width": w}]}]} for i, w in check.ACCEPTED.items()]
        narrow = [(i, "alcove", w) for i, w in check.ACCEPTED.items()]
        self.assertEqual(check.faults({"narrow": narrow}, rooms), {})
        self.assertIn("door blocked", check.faults({"narrow": narrow, "door blocked": [1]}, rooms))
        self.assertIn("narrow", check.faults({"narrow": narrow + [("D9-01_R1", "alcove", 1.0)]}, rooms))
        self.assertIn("narrow", check.faults({"narrow": [(i, k, w - .05) for i, k, w in narrow]}, rooms))
        self.assertIn("narrow", check.faults({"narrow": [(i, "gallery", w) for i, k, w in narrow]}, rooms))
        self.assertIn("accepted but not found", check.faults({"narrow": narrow[1:]}, rooms))
        for found, code in (({"narrow": narrow}, 0), ({"narrow": narrow, "door blocked": [("x", 0, 0)]}, 1)):
            with patch.object(check, "ProcessPoolExecutor") as pool, patch("builtins.print"), \
                    patch.object(check, "faults", lambda bad, _, real=check.faults: real(bad, rooms)):
                pool.return_value.__enter__.return_value.map.return_value = [found]
                self.assertEqual(check.main(), code)


if __name__ == "__main__":
    unittest.main()
