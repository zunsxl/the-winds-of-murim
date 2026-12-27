"""The gallery turn, the bed under paved approaches and the wear of the practice yard. Plain Python, no cached layout."""
import math
import unittest
import unittest.mock

import numpy as np

from tools.shuangjin.common import frame
from tools.shuangjin.dressing.footing import Surface
from tools.shuangjin.infra import kit, streets, turn
from tools.shuangjin.infra import stone as st
from tools.shuangjin.survey import ground


def spans(quad):
    """Least corner angle in degrees and least width of a convex stone."""
    a, b = np.roll(quad, 1, 0) - quad, np.roll(quad, -1, 0) - quad
    angle = np.degrees(np.arccos((a * b).sum(1) / np.linalg.norm(a, axis=1) / np.linalg.norm(b, axis=1)))
    side = b / np.linalg.norm(b, axis=1)[:, None]
    across = [np.ptp(quad @ [-d[1], d[0]]) for d in side]
    return angle.min(), min(across)


class TurnTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.laid = turn.courses()

    def test_no_stone_is_a_wedge_or_a_sliver(self):
        for kind, quads in self.laid.items():
            for q in quads:
                angle, width = spans(q)
                self.assertGreater(angle, 40, f"{kind} at {q.mean(0)}")
                self.assertGreater(width, .19, f"{kind} at {q.mean(0)}")

    def test_the_turn_fills_the_way_once_with_even_joints(self):
        g = np.stack(np.meshgrid(np.arange(272.02, 277.7, .02), np.arange(257.02, 270.38, .02)), -1).reshape(-1, 2)
        g = g[turn.region(*g.T)]
        count, near = np.zeros(len(g), int), np.full(len(g), 9.)
        for q in sum(self.laid.values(), []):
            d = streets.Poly(q).sdf(g)
            count += d < 0
            near = np.minimum(near, d)
        self.assertEqual(count.max(), 1)
        self.assertLess(near.max(), .025)          # no gap wider than a joint, corners included
        self.assertLess(np.mean(count == 0), .06)

    def test_the_worn_band_runs_unbroken_from_the_gallery_round_to_the_bend(self):
        walk = np.array(next(s["points"] for s in frame.load_city()["streets"] if s["id"] == "ST-26"))[:, :2]
        self.assertTrue(((walk == (274, 259)).all(1)).any())  # the surveyed corner the band goes round
        arc = np.linspace(0, math.pi / 2, 40)
        line = np.vstack([np.stack([np.linspace(turn.EAST - .05, 276, 30), np.full(30, 259.)], 1),
                          np.stack([276 - 2 * np.sin(arc), 261 - 2 * np.cos(arc)], 1),
                          np.stack([np.full(80, 274.), np.linspace(261, turn.SOUTH - .05, 80)], 1)])
        for kind, offsets in (("tread", (-.35, 0., .35)), ("border", (-.6, .6))):
            along = np.gradient(line, axis=0)
            side = np.stack([-along[:, 1], along[:, 0]], 1) / np.linalg.norm(along, axis=1)[:, None]
            for off in offsets:
                d = np.min([streets.Poly(q).sdf(line + side * off) for q in self.laid[kind]], axis=0)
                self.assertLess(d.max(), .02)

    def test_only_whole_stones_of_the_walk_are_exchanged(self):
        def tile(quads):
            m = kit.Mesh(turn.TILE)
            q = np.array(quads, float)[:, ::-1]
            st.slabs(m, np.stack([q[..., 0] - 225, 275 - q[..., 1], np.full(q.shape[:2], 10.)], 2), .1, "Stone_Paver")
            m.grid(kit.P(0, 0, 0) + np.array([[[270., -272., 9.95], [279., -272., 9.95]], [[270., -255., 9.95], [279., -255., 9.95]]]), "Gravel")
            return m
        box = lambda a, b, c, d: [[a, b], [c, b], [c, d], [a, d]]  # noqa: E731
        kept = [box(272.02, 270.42, 273, 271), box(277.74, 257.02, 278.5, 258)]
        m = tile([box(272.02, 262, 273, 263), box(276.5, 258, 277.7, 259), *kept])
        turn.relay(m)
        v, new = np.vstack(m.v), kit.Mesh("new")
        turn.lay(new)
        for q in kept:
            corner = kit.P(*np.mean(q, axis=0), 10.)
            self.assertLess(np.linalg.norm(v[:, :2] - corner[:2], axis=1).min(), .5)
        self.assertEqual(m.triangles - new.triangles, tile(kept).triangles)
        self.assertEqual(m.count, len(v))
        with self.assertRaisesRegex(ValueError, "joints moved"):
            turn.relay(tile([box(275.5, 262, 276.6, 263)]))


class ApproachBedTests(unittest.TestCase):
    """The survey cuts 0.36 m under a stair street from end to end. Its paved lengths once lay over that cut without a bed."""

    @classmethod
    def setUpClass(cls):
        cls.city = frame.load_city()

    def bedded(self, cx, cy):
        m = kit.Mesh(f"SM_Paving_{cx + 1:02d}_{cy + 1:02d}")
        far = np.array([[cx * 50 + 1 - 225, 275 - cy * 50 - 1, -50.]])
        m.add(np.vstack([far, far + [.01, 0, 0], far + [0, .01, 0]]), [(0, 1, 2)], "Gravel")
        m.v, m.c = [np.vstack(m.v)], [np.vstack(m.c)]
        streets.back_landings(m, self.city, cx, cy)
        v = np.vstack(m.v)
        t = np.array([f for f in m.faces if len(f) == 3])[1:]
        return v[t] * [1, -1, 1] + [225, 275, 0]

    def test_the_headland_junction_is_bedded_on_every_branch(self):
        tris = np.concatenate([self.bedded(4, 9), self.bedded(4, 8)])
        g = np.stack(np.meshgrid(np.arange(212.05, 218, .1), np.arange(451.05, 457, .1)), -1).reshape(-1, 2)
        g = g[ground.zone(*g.T) == 4]
        self.assertGreater(len(g), 900)
        a, b, c = tris[:, 0, :2], tris[:, 1, :2] - tris[:, 0, :2], tris[:, 2, :2] - tris[:, 0, :2]
        det = b[:, 0] * c[:, 1] - b[:, 1] * c[:, 0]
        d = g[:, None] - a
        u, w = (d[..., 0] * c[:, 1] - d[..., 1] * c[:, 0]) / det, (d[..., 1] * b[:, 0] - d[..., 0] * b[:, 1]) / det
        hit = (u >= -1e-6) & (w >= -1e-6) & (u + w <= 1 + 1e-6)
        self.assertTrue(hit.any(1).mean() > .97, f"{hit.any(1).mean():.2f} of the stair street has a bed")
        k = hit.argmax(1)
        i = np.arange(len(g))
        z = tris[k, 0, 2] + u[i, k] * (tris[k, 1, 2] - tris[k, 0, 2]) + w[i, k] * (tris[k, 2, 2] - tris[k, 0, 2])
        under = (ground.height(*g.T) - z)[hit.any(1)]
        self.assertGreater(under.min(), .02)  # below the flags
        self.assertLess(under.max(), .12)     # and close enough that no joint is a slot

    def test_no_bed_stands_above_a_tread(self):
        tris = np.concatenate([self.bedded(3, 9), self.bedded(4, 9)])
        v = tris.reshape(-1, 3)
        for f in (q for q in self.city["stairs"] if q["street"] == "ST-39"):
            a, b = sorted(np.array([f["from"], f["to"]], float), key=lambda q: q[2])
            run = math.dist(a[:2], b[:2])
            d = (b - a)[:2] / run
            x, y = (v[:, :2] - a[:2]) @ d, abs((v[:, :2] - a[:2]) @ [-d[1], d[0]])
            k = (x > 0) & (x < run) & (y < f["width"] / 2)
            tread = a[2] + f["rise"] * (np.floor(x[k] / f["going"]) + 1)
            self.assertTrue((v[k, 2] < tread - .05).all(), f["id"])
            self.assertFalse(((x > streets.HOUSED + .55) & (x < run - streets.HOUSED - .55) & (y < f["width"] / 2 - .3)).any(), f["id"])

    def test_every_stair_street_has_its_approaches_bedded(self):
        on = {}
        for s in (q for q in self.city["streets"] if q["kind"] == "stair"):
            for a, b in zip(np.array(s["points"]), np.array(s["points"])[1:]):
                n = max(2, int(math.dist(a[:2], b[:2]) / .5))
                on.setdefault(s["id"], []).extend(a[:2] + (b - a)[:2] * (k + .5) / n for k in range(n))
        cells = {}
        for sid, p in on.items():
            p = np.array(p)
            p = p[~streets.stair_beds(self.city, *p.T)[0] & (ground.zone(*p.T) == 4)]
            for q in p:
                key = tuple((q // 50).astype(int))
                if key not in cells:
                    cells[key] = set(streets.approach_cells(self.city, *key))
                i = tuple(((q - np.array(key) * 50) / (50 / 139)).astype(int))
                near = {(i[0] + dx, i[1] + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
                self.assertTrue(near & cells[key], f"{sid} at {q.round(2)}")


class JointTests(unittest.TestCase):
    def test_grit_is_lowered_only_where_a_stone_lies_low(self):
        m = kit.Mesh("tile")
        for x, top in ((1., 9.99), (3., 9.94)):  # one stone in place, one 5 cm low
            st.slabs(m, np.array([[[x - .4 - 225, 275 - 1.4, top], [x + .4 - 225, 275 - 1.4, top], [x + .4 - 225, 275 - .6, top], [x - .4 - 225, 275 - .6, top]]]), .1, "Stone_Paver")
        sheet = np.full((12, 14), 9.977)
        z = streets.seat_grit(sheet, m, 0., 0., .36)
        self.assertGreater(z[:, :5].min(), 9.977 - .010)  # no more than the bevel of the stone asks for
        np.testing.assert_array_equal(z[6:], sheet[6:])
        self.assertLess(z[2:4, 8:9].max(), 9.94)
        self.assertTrue((z <= sheet).all())

    def test_fan_chips_are_left_out(self):
        self.assertTrue(streets.chip(np.array([[0, 0], [.35, .05], [0, .12]])))
        self.assertFalse(streets.chip(np.array([[0, 0], [.6, 0], [.6, .5], [0, .5]])))


class RimTests(unittest.TestCase):
    """Along lanes without a kerb the bed dived under the soil from as far as 36 cm inside the edge, and left a row of dark wedges."""

    def test_the_bed_closes_a_slanting_lane_up_to_its_open_edge(self):
        for (cx, cy), box in (((4, 7), (236., 380., 243., 388.)), ((5, 1), (260., 59., 268., 65.))):   # ST-49 and ST-52
            m = kit.Mesh("rim")
            e, s = cx * 50 + 1., cy * 50 + 1.                      # one stone far away: the sheet is fitted to what is there
            st.slabs(m, np.array([[[e - 225, 275 - s - 1, 0.], [e - 224, 275 - s - 1, 0.], [e - 224, 275 - s, 0.], [e - 225, 275 - s, 0.]]]), .1, "Stone_Paver")
            streets.grit_sheet(m, ground.load(), cx, cy, [])
            v = np.vstack(m.v)
            bed = Surface([np.array([v[[f[0], f[k - 1], f[k]]] for f, i in zip(m.faces, m.fmat) if m.slots[i] == "Gravel" for k in range(2, len(f))])])
            p = np.stack(np.meshgrid(np.arange(box[0], box[2], .05), np.arange(box[1], box[3], .05)), -1).reshape(-1, 2)
            zone, depth = ground.zone(*p.T), ground.load().depth(*p.T)
            inside = (zone == 3) & (depth > ground.RIM)            # past the lip where the terrain itself is only 4 cm down
            self.assertGreater(inside.sum(), 5000)
            self.assertGreater((bed.top(p[inside]) - ground.height(*p[inside].T)).min(), -.05)
            self.assertFalse(np.isfinite(bed.top(p[np.isin(zone, (1, 2))])).any())     # and none of it lies in the soil

    def test_a_kerbed_way_keeps_its_plain_sheet(self):
        """More triangles would only coarsen the walking collision there. The kerb hides the dive."""
        e, s = np.meshgrid(np.arange(200., 250., .5), np.arange(350., 400., .5))
        kerbs = [np.array([[0, 0], [.5, 0], [.5, .2], [0, .2]]) + k for k in np.stack([e.ravel(), s.ravel()], 1)]
        for laid, calls in (((), 1), (kerbs, 0)):
            m = kit.Mesh("rim")
            st.slabs(m, np.array([[[-24., -76., 0.], [-23., -76., 0.], [-23., -75., 0.], [-24., -75., 0.]]]), .1, "Stone_Paver")
            with unittest.mock.patch.object(streets, "rim_cells") as rim:
                streets.grit_sheet(m, ground.load(), 4, 7, [], laid)
            self.assertEqual(rim.call_count, calls)


class MendingTests(unittest.TestCase):
    """Where two lanes meet at different heights the layout used to leave bare earth between broken rows (D4, E338 S236)."""

    def test_a_rocking_stone_is_cut_into_pieces_that_stay_inside_it(self):
        stone = np.array([[0, 0], [1.3, .05], [1.25, .7], [.05, .66]])
        for longest in (.42, .24):
            bits = streets.quarter(stone, longest)
            self.assertGreater(sum(st.area(q) for q in bits), (.85 if longest > .3 else .7) * st.area(stone))
            self.assertLess(max(np.linalg.norm(q[:, None] - q[None], axis=2).max() for q in bits), longest * 1.6)
            self.assertLess(streets.Poly(stone).sdf(np.vstack(bits)).max(), .001)

    def test_small_flags_follow_a_twist_that_one_slab_cannot(self):
        ground_ = lambda e, s: .5 * np.asarray(e) * np.asarray(s)  # noqa: E731
        slab = np.array([[-.7, -.7], [.7, -.7], [.7, .7], [-.7, .7]]) + .001
        cell = lambda q: (q, "lantern", "slab", 0., np.array([1., 0.]), None, False)  # noqa: E731
        self.assertGreater(streets.misfit([cell(slab)], ground_)[-1][0], .16)
        self.assertLess(streets.misfit([cell(q) for q in streets.quarter(slab, .24)], ground_)[-1].max(), .05)

    def test_a_flag_is_fitted_between_its_neighbours(self):
        beside = [np.array([[0, 0], [1, 0], [1, 1], [0, 1.]]) + (a, b) for a, b in ((-1.02, 0), (.62, 0), (0, -1.02), (0, .62))]
        g = np.stack(np.meshgrid(np.arange(.05, .6, .1), np.arange(.05, .6, .1)), -1).reshape(-1, 2)
        q = streets.fitted(g, beside)
        self.assertGreater(st.area(q), .3)
        for k in beside:
            self.assertGreater(streets.Poly(k).sdf(q).min(), .005)

    def test_a_bed_cell_across_a_step_is_noticed_and_one_beside_soil_is_not(self):
        cell = np.array([[[0., 1.], [1., 1.], [1., 0.], [0., 0.]]])
        low = np.full((1, 4), 9.94)
        for base, height, sunk in ((lambda e: np.where(e > .5, 10., 9.8), 10.15, True),    # half of it under the upper street
                                   (lambda e: np.full(e.shape, 9.85), 10., False),         # an even street
                                   (lambda e: np.full(e.shape, 10.), 10., False)):         # soil comes up to the surface by design
            with unittest.mock.patch.multiple(streets.ground, subgrade=lambda e, s, f=base: f(np.asarray(e)), height=lambda e, s, h=height: np.full(np.shape(e), h)):
                self.assertEqual(streets.sunk_cells(cell, low).tolist(), [sunk])

    def test_a_step_between_two_pavings_has_grit_on_both_sides(self):
        """West of ST-49 and west of the D6 yard two ways meet 15 to 30 cm apart. One coarse cell sank into the upper one."""
        city, n = frame.load_city(), round(50 / .36)
        for tile, box in (((6, 4), (335.95, 234.45, 336.9, 235.)), ((4, 8), (205.9, 414.4, 207.2, 414.9))):
            origin, pitch = np.array(tile) * 50., 50 / n
            lo, hi = (np.floor((np.array(k) - origin) / pitch).astype(int) for k in (box[:2], box[2:]))
            m = kit.Mesh("bed")
            st.slabs(m, np.array([[[0., 0., 10.], [.8, 0., 10.], [.8, .6, 10.], [0., .6, 10.]]]), .1, "Stone_Paver")
            streets.fine_bed(m, city, origin, pitch, [(x, y) for x in range(lo[0], hi[0] + 1) for y in range(lo[1], hi[1] + 1)])
            v = np.vstack(m.v) * [1, -1, 1] + [225, 275, 0]
            top = np.array([v[list(f)] for f, k in zip(m.faces, m.fmat) if m.slots[k] == "Gravel"])
            top = top[abs(np.cross(top[:, 1] - top[:, 0], top[:, 3] - top[:, 0])[:, 2]) > 1e-4]
            # Every corner keeps the level of its own side. Between them a cell may slope from one side to the other.
            corner = top.reshape(-1, 3)
            under = ground.height(*corner[:, :2].T) - corner[:, 2]
            self.assertGreater(under.min(), .05)
            self.assertLess(under.max(), .11)
            g = np.stack(np.meshgrid(np.arange(box[0], box[2], .05), np.arange(box[1], box[3], .05)), -1).reshape(-1, 2)
            gap = np.abs(g[:, None] - top.mean(1)[None, :, :2]).max(2).min(1)
            self.assertGreater((gap < pitch / 8 + 1e-6).mean(), .93)  # the face of the step itself stays earth

    def test_no_court_slab_reaches_over_the_foot_of_st_53(self):
        """The Well court gave up that strip. A slab laid to its old edge stood 1.7 m clear of the ground."""
        names = [(n, r) for n, r, _, _ in streets.rank_regions(frame.load_city())]
        first = next(n for n, r in names if (r.sdf(np.array([[366.0, 159.0]])) < 0).any())
        self.assertEqual(first, "sunk")

    def test_the_known_hole_is_found_and_filled(self):
        city = frame.load_city()
        around = [k for k in range(8)]
        hole = np.array([337.8, 236.2])
        ring = [hole + .75 * np.array([math.cos(a), math.sin(a)]) for a in np.array(around) * math.pi / 4]
        cells = [(np.array([[-.32, -.32], [.32, -.32], [.32, .32], [-.32, .32]]) + c, "lantern", "slab", 0., np.array([1., 0.]), None, False) for c in ring]
        laid = streets.fill_gaps(city, cells)
        near = [k for k in laid if np.linalg.norm(k[0].mean(0) - hole) < .4]
        self.assertTrue(near)
        self.assertEqual({k[2] for k in near}, {"mend"})

    def test_a_stone_over_a_drop_gets_sides_down_to_the_ground(self):
        m = kit.Mesh("edge")
        st.slabs(m, np.array([[[0., 0., 10.], [.8, 0., 10.], [.8, .6, 10.], [0., .6, 10.]]]), .1, "Stone_Paver")
        before = m.v[0].copy()
        with unittest.mock.patch.object(streets.ground, "subgrade", side_effect=lambda e, s: np.where(np.asarray(e) > 225.4, 9.6, 9.95)):
            streets.seat_sides(m)
        moved = m.v[0][:, 2] < before[:, 2] - 1e-9
        self.assertTrue(moved.any())
        self.assertAlmostEqual(m.v[0][moved & (m.v[0][:, 0] > .5), 2].max(), 9.57)
        np.testing.assert_array_equal(m.v[0][:, :2], before[:, :2])
        np.testing.assert_array_equal(m.v[0][before[:, 2] > 9.97], before[before[:, 2] > 9.97])


class CheekTests(unittest.TestCase):
    def test_the_highest_public_rises_have_a_level_contact_per_tread(self):
        """Complex collision follows the bevelled joints. On ST-39 the walk met 18.1 cm on a rise of 17.8."""
        steep = {f["street"] for f in frame.load_city()["stairs"] if f["rise"] >= .1775}
        self.assertIn("ST-39", steep)
        self.assertLessEqual(steep, streets.TREAD_HULLS)

    def test_no_slot_is_left_between_a_cheek_and_the_ground(self):
        class Flat:
            def surface(self, e, s):
                return np.full(len(e), 10.), np.ones(len(e), int)
        for side in (1, -1):
            m = kit.Mesh("fill")
            streets.backfill(m, kit.Axis(225, 275, 1, 0), 0., 3., side, 1.5, Flat())
            v = np.vstack(m.v)
            y = abs(v[:, 1])
            self.assertLess(y.min(), 1.5 + .35)                 # in under the coping of the cheek
            self.assertGreater(y.max(), 1.5 + ground.CHEEK)     # out past the edge of the cut
            top = np.array([v[list(f)] for f in m.faces if np.ptp(v[list(f), 2]) < 1e-9])
            self.assertTrue((np.cross(top[:, 1] - top[:, 0], top[:, 2] - top[:, 0])[:, 2] > 0).all())
            self.assertTrue((v[:, 2] < 10.).all())


class YardTests(unittest.TestCase):
    def test_the_floor_is_worn_where_people_train_and_silted_at_the_walls(self):
        city = frame.load_city()
        at = lambda *p: streets.yard_use(city, np.array(p, float))  # noqa: E731
        lane = np.stack([np.linspace(283, 299, 60), np.full(60, 259.)], 1)
        quiet = np.stack([np.full(40, 284.), np.linspace(249.5, 255., 40)], 1)
        self.assertGreater(at(*lane)[0].mean(), 2 * at(*quiet)[0].mean() + .2)
        foot = np.stack([np.linspace(290, 299, 60), np.full(60, 270.7)], 1)
        self.assertGreater(at(*foot)[1].mean(), .4)
        self.assertLess(at(*lane)[1].max(), .05)
        self.assertEqual(max(abs(k).max() for k in at((281., 259.), (301., 259.))), 0)

    def test_wear_never_moves_a_vertex(self):
        m = kit.Mesh("SM_Paving_06_06")
        m.grid(np.array([[[60., 5., 10.], [70., 5., 10.]], [[60., 15., 10.], [70., 15., 10.]]]), "Stone_Paver", (.3, .2, .1, 0))
        before = m.v[0].copy()
        streets.yard_wear(m, frame.load_city())
        np.testing.assert_array_equal(before, m.v[0])
        self.assertGreater(m.c[0][:, 1].max(), .2)


if __name__ == "__main__":
    unittest.main()
