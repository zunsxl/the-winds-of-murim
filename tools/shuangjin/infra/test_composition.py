"""Read back the walls and west gallery. Check the turn at the inspection eye, including the view back to sea."""
import json
import unittest

import numpy as np

from tools.shuangjin.common import frame
from tools.shuangjin.dressing import footing
from tools.shuangjin.engine import solids, tables, views
from tools.shuangjin.infra import check, kit, walls
from tools.shuangjin.infra.streets import Strip
from tools.shuangjin.survey import ground


def staged(name):
    group = "Works" if name == "WestWalkGallery" else "Walls"
    return frame.STAGE / "Meshes" / group / f"SM_{name}.fbx"


def position(view):
    e, s, h = views.VIEWS[view][:3]
    return np.array([e, s, h + views.EYE])


class CompositionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.city = frame.load_city()
        cls.faces = np.concatenate([footing.triangles(staged(name)) for name in
                                    ("SlipScreen", "CourtApproachWall", "WestWalkGallery")])
        cls.faces *= [1, -1, 1]
        cls.faces += [*frame.CENTRE, 0]
        cls.lo, cls.hi = cls.faces.min(1), cls.faces.max(1)

    def sees(self, eye, point):
        ray = np.asarray(point) - eye
        # Clip the sightline to bounds before tracing the exported triangles.
        keep = (self.lo <= np.maximum(eye, point)).all(1) & (self.hi >= np.minimum(eye, point)).all(1)
        return solids.ahead(eye, ray, self.faces[keep]) > 1.

    def test_slip_steps_down_on_the_turn_side_only(self):
        eye = position("SJ-02-5-back")
        # At the slip, the roofline on the island subtends only a few tenths of a metre.
        # Keep a glimpse over the lower left stretch and a solid wall to the right and below it.
        for s in (259.2, 260.5, 262.65, 264.2):
            for h in (11.56, 11.84):
                ray = np.array([271.8, s, h]) - eye
                self.assertEqual(self.sees(eye, eye + 2 * ray), h > 11.7, (s, h))
        self.assertFalse(self.sees(eye, [270, 257, 12.6]))

    def test_bridge_rays_cannot_crest_the_lowered_parapet(self):
        z = 11.8  # top standing point in the court audit
        for stop in ("SJ-01-crown", "SJ-01-landing"):
            eye = position(stop)
            eye[2] += .6  # the taller of the two audit eyes
            at_screen = eye[2] + (z - eye[2]) * (271.8 - eye[0]) / (282.5 - eye[0])
            self.assertLess(at_screen, walls.SLIP_COPING)
            for s in (259.0, 261.5, 265.0):
                target = eye + (np.array([271.8, s, at_screen]) - eye) * 1.05
                self.assertFalse(self.sees(eye, target), (stop, s))

    def test_window_fittings_and_gallery_keep_the_three_sightlines(self):
        eye = position("SJ-03-centre")
        self.assertTrue(self.sees(eye, self.city["sightline"]["to"]))
        for stop in ("SJ-03-mid", "SJ-03-west"):
            self.assertFalse(self.sees(position(stop), self.city["sightline"]["to"]), stop)
        self.assertTrue(self.sees(eye, eye + 2 * (np.asarray(walls.MOON[:3]) - eye)))
        # The outer stone jamb already clips 154.3 and 154.4 degrees on the shipped approach.
        for yaw in np.radians([152., 153.2, 154.2]):
            for distance in (300., 900.):
                target = eye + [distance * np.cos(yaw), distance * np.sin(yaw), -eye[2]]
                self.assertTrue(self.sees(eye, target), (yaw, distance))

    def test_gate_jamb_keeps_the_floor_reveal_on_the_turn(self):
        # Five cell centres graze the end of the wall on the original approach.
        # The 2 m survey splits Rain bend to Tiled walk into 13 intervals.
        # The shoe hides the first cell at the last sample before Tiled walk.
        rain, tiled = np.array(views.WALK[1:3])
        eye = tiled + (rain - tiled) / 13 + [0, 0, views.EYE]
        self.assertFalse(self.sees(eye, [283.5, 249.5, 10.02]))
        # The lime above the shoe must leave the other four visible as we round the corner.
        for s, east, south in ((263., 295.5, 251.5), (262.5, 292.5, 255.5),
                               (261.5, 289.5, 260.5), (259., 285.5, 266.5)):
            eye = np.array([274., s, 10. + views.EYE])
            self.assertTrue(self.sees(eye, [east, south, 10.02]), (s, east, south))

    def test_gate_and_recess_clear_the_four_metre_walk(self):
        way = next(t for t in self.city["streets"] if t["id"] == "ST-26")
        walk = Strip(way["points"][-10:], way["width"])
        # Include edge interiors, which can cross the path even when a brace's two ends are outside.
        for name in ("SlipScreen", "CourtApproachWall"):
            tris = footing.triangles(staged(name)) * [1, -1, 1] + [*frame.CENTRE, 0]
            p = tris[(tris[:, :, 1].min(1) < 274) & (tris[:, :, 1].max(1) > 253)]
            for fraction in (0, .25, .5, .75):
                v = (p + fraction * (np.roll(p, 1, axis=1) - p)).reshape(-1, 3)
                at = v[(v[:, 2] > 10.01) & (v[:, 2] < 10 + walls.GATE_CLEAR - .001)]
                self.assertGreaterEqual(walk.sdf(at[:, :2]).min(), -.001, name)

    def test_yard_corner_keeps_the_exit_and_the_edges_of_the_jar_rest_exposed(self):
        street = next(t for t in self.city["streets"] if t["id"] == "ST-58d")
        way = Strip(street["points"], street["width"])
        v = footing.geometry(staged("CourtWalls"))[0] * [1, -1, 1] + [*frame.CENTRE, 0]
        wall = v[v[:, 1] > 270.]
        self.assertGreater(way.sdf(wall[:, :2]).min(), .25)
        self.assertGreaterEqual(wall[wall[:, 2] < 12.4, 0].min(), 288.90)
        # The exposed bench ends at E288.775, the first water jar starts at E293.504.
        lip = wall[wall[:, 1] > 271.6]
        self.assertGreater(lip[:, 0].min(), 288.80)
        self.assertLess(lip[:, 0].max(), 293.48)
        self.assertGreater(lip[:, 1].max(), 272.15)

    def test_the_splayed_cheek_carries_the_window_hood(self):
        cheek = next(w for w in self.city["walls"] if w["id"] == "Court reveal")
        e, s = cheek["line"][-1][:2]
        # Shoot up either side of the post. Both rays must meet the same low purlin.
        for offset in (-.14, .11):
            start = np.array([e + .02, s + offset, 12.0])
            rise = solids.ahead(start, [0, 0, 1], self.faces)
            self.assertLess(rise, .13)

    def test_all_six_window_hood_rafters_bear_on_the_plate(self):
        # Shoot up inside the joint. The long north-south plate must end just above
        # the underside of each east-west rafter, without cutting deep into the timber.
        bay = self.faces[(self.lo[:, 0] < 276.27) & (self.hi[:, 0] > 276.27) &
                         (self.lo[:, 2] < 12.20) & (self.hi[:, 2] > 12.15)]
        span = np.ptp(bay, axis=1)
        for south in (265.30, 265.67, 266.02, 266.39, 266.76, 267.10):
            with self.subTest(south=south):
                start = np.array([276.27, south, 12.15])
                rafter = solids.ahead(start, [0, 0, 1], bay[span[:, 0] > .50])
                plate = solids.ahead(start, [0, 0, 1], bay[span[:, 1] > 1.5])
                self.assertTrue(0 <= plate - rafter <= .010, (plate, rafter))

    def test_gallery_repair_keeps_a_running_bond_below_the_plain_lime(self):
        # Look west from the gap between the seat and the wall. Alternating
        # stretcher faces and joints should all have solid backing.
        bay = self.faces[(self.hi[:, 0] > 277.45) & (self.lo[:, 0] < 277.65) &
                         (self.hi[:, 1] > 261.6) & (self.lo[:, 1] < 263.9)]

        def face(s, z):
            return 277.70 - solids.ahead([277.70, s, z], [-1, 0, 0], bay)

        for s in (262.21, 262.48, 262.75, 263.02):
            with self.subTest(south=s):
                for y, z, offset in ((s, 11.003, .135), (s + .135, 11.069, -.135)):
                    self.assertAlmostEqual(face(y, z), 277.501, delta=.006)
                    self.assertAlmostEqual(face(y + offset, z), 277.488, delta=.002)
                self.assertAlmostEqual(face(s, 11.036), 277.488, delta=.002)
                self.assertAlmostEqual(face(s, 11.50), 277.520, delta=.008)

    def test_sailcloth_sits_on_the_arms_with_stationary_edges(self):
        shade = kit.Mesh("hem")
        ax = kit.Axis(*frame.CENTRE, 1, 0)
        walls.packing_shade(shade, ax, 3.76, 1, ((1.12, .36), (1.54, .55), (1.28, .42)))
        v = np.vstack(shade.v)
        arms = np.array([v[[f[0], a, b]] for f, k in zip(shade.faces, shade.fmat) if shade.slots[k] == "Timber_Dark"
                         for a, b in zip(f[1:], f[2:])])
        self.assertEqual(len(shade.sway), 2)
        for start, weights in shade.sway:
            # The lower surface of each sewn edge should just meet the top of the spar.
            p = v[start:start + len(weights)].reshape(2, 18, -1, 3)
            w = weights.reshape(p.shape[:3])
            np.testing.assert_allclose(w[:, :, [0, -1]], 0., atol=1e-7)
            np.testing.assert_allclose(w[:, [0, -1]], 0., atol=1e-7)
            for point in p[1, :, [0, -1]].reshape(-1, 3):
                drop = solids.ahead(point + [0, 0, .04], [0, 0, -1], arms)
                self.assertAlmostEqual(drop, .04, delta=.004)

    def test_hauling_line_seats_on_the_horns_behind_the_bank_jambs(self):
        bank = next(w for w in self.city["walls"] if w["id"] == "Bank wall")
        run = np.array([p[:2] for p in bank["line"] if p[1] >= 270.9])
        end = run[-1] - run[0]
        centre = run[0] + end * (11.5 / 14)
        ax = kit.Axis(*centre, *(-end), 11.07)
        # Use the exported triangles. Exclude the rubble face behind the plate.
        p = ax.local(footing.triangles(staged("BankWall_C")).reshape(-1, 3))
        x, y, z = p.T
        section = (abs(x) < 1.4) & (abs(z) < .98) & (y < -.10)
        self.assertTrue(section.any())
        self.assertGreater(y[section].min(), -.38)
        for side in (-1, 1):
            offset = x - side * .72
            radius = np.hypot(offset, z)
            for depth in (.126, .174, .222, .270):
                top = (abs(y + depth) < .021) & (abs(offset) < .035) & (z > .04)
                self.assertTrue(top.any())
                self.assertAlmostEqual(radius[top].min(), .066, delta=.005)
            # The keeper stands proud of the outer turn. The line ends stay off the street.
            self.assertGreater(radius[section & (abs(offset) < .11) & (y < -.32)].max(), .085)
        self.assertGreater(z[section].min(), -.92)

    def test_rain_cape_and_hat_hang_clear_of_the_seat_and_the_walk(self):
        bank = next(w for w in self.city["walls"] if w["id"] == "Bank wall")
        run = np.array([p[:2] for p in bank["line"] if p[1] >= 270.9])
        end = run[-1] - run[0]
        ax = kit.Axis(*(run[0] + end*(13.5/14)), *(-end), 9.966)
        x, y, z = ax.local(footing.triangles(staged("BankWall_C")).reshape(-1, 3)).T
        # The recess is 1.75 m of bench at the downhill end. Its rubble back lies behind the board.
        gear = (x > -.09) & (x < 1.77) & (z > .55) & (z < 1.9) & (y < -.10)
        cape, hat = gear & (abs(x - 1.274) < .37) & (z < 1.7), gear & (abs(x - .361) < .34) & (z < 1.66)
        self.assertGreater(cape.sum(), 9000)
        self.assertGreater(hat.sum(), 1500)
        self.assertGreater(y[gear].min(), -.43)             # behind the jambs, well off the paving
        self.assertGreater(z[cape].min(), .60)             # someone can still sit or set a load under the hem
        self.assertAlmostEqual(np.ptp(x[hat]), .61, delta=.05)

    def test_bank_drains_open_into_a_recess_instead_of_a_flush_panel(self):
        outlets = [np.multiply(row["at"], (.01, -.01, .01)) for path in sorted((frame.STAGE / "Placements").glob("effects_*.json"))
                   for row in json.loads(path.read_text(encoding="utf-8"))["rows"]
                   if row["kind"] == "Drain" and row["owner"] == "Bank wall"]
        self.assertEqual(len(outlets), 7)
        along, out = np.array([2, 3]) / 13**.5, np.array([-3, 2]) / 13**.5
        tris = np.concatenate([footing.triangles(staged("BankWall_" + k)) for k in "ABC"]).astype(float)
        for lip in outlets:
            q = tris - lip
            q = q[(np.linalg.norm(q[..., :2], axis=-1) < 1.2).all(1)]
            u, y, z = q[..., :2] @ along, q[..., :2] @ out, q[..., 2]
            front = y[(abs(u) < .30) & (z > .40) & (z < .46)].max()
            for a, b in ((a, b) for a in (-.12, 0, .12) for b in (.17, .22, .30)):  # above the rims of the tray
                # Look straight into the wall and find the first face behind the mouth.
                (u0, u1, u2), (z0, z1, z2) = u.T - a, z.T - b
                w = np.stack([u1*z2 - u2*z1, u2*z0 - u0*z2, u0*z1 - u1*z0], 1)
                hit = (w >= 0).all(1) | (w <= 0).all(1)
                area = w.sum(1)
                hit &= abs(area) > 1e-9
                depth = front - ((w * y).sum(1)[hit] / area[hit]).max()
                self.assertTrue(.06 < depth < .11, (lip, a, b, depth))

    def test_a_tall_load_can_pass_the_benches_and_drying_bays(self):
        # The long leg of ST-26 is straight but its grade changes at every little landing.
        st = next(t for t in self.city["streets"] if t["id"] == "ST-26")
        path = np.array(st["points"])
        start, end = (np.array(views.WALK[k][:2]) for k in (0, 3))
        run = end - start
        left = np.array([run[1], -run[0]]) / np.linalg.norm(run)
        for name in ("BankWall_A", "BankWall_B", "BankWall_C", "SlingLane", "TileLane"):
            tri = footing.triangles(staged(name)) * [1, -1, 1] + [*frame.CENTRE, 0]
            d = abs((tri[:, :, :2] - start) @ left) - st["width"] / 2
            near = (d.min(1) < 0) & (tri[:, :, 1].min(1) >= end[1]) & (tri[:, :, 1].max(1) <= start[1])
            p, side = tri[near], d[near]
            # The lowest point of an inclined brace over the lane may be partway along its edge.
            a, b = np.roll(p, 1, axis=1), np.roll(side, 1, axis=1)
            crossing = (side <= 0) & (b > 0)
            t = -side[crossing] / (b - side)[crossing]
            edges = p[crossing] + t[:, None] * (a - p)[crossing]
            over = np.vstack([p[side < 0], edges])
            lane = np.interp(over[:, 1], path[::-1, 1], path[::-1, 2])
            self.assertGreaterEqual((over[:, 2] - lane).min(), 2.40, name)

    def test_roofs_include_finials_in_the_limit_and_clear_the_signal(self):
        heights = {w["id"]: w["top"] for w in self.city["walls"] + self.city["covers"]}
        signal = self.city["sightline"]
        skiff = Strip(frame.load_plan()["water"], 8.)
        eye = position("SJ-03-centre")
        vector = np.array(signal["to"]) - eye
        along = vector[:2] / np.linalg.norm(vector[:2])
        for name, owner in (("WestWalkGallery", "West walk"), ("SlipScreen", "Slip screen"),
                            ("CourtApproachWall", "Bank wall"), ("CourtWalls", "Court south wall"),
                            ("BankWall_A", "Bank wall"), ("BankWall_B", "Bank wall"), ("BankWall_C", "Bank wall"),
                            ("SlingLane", "Sling lane"), ("TileLane", "Tile lane")):
            v = footing.geometry(staged(name))[0]
            self.assertLessEqual(v[:, 2].max(), heights[owner] + .001, name)
            low = v[(v[:, 2] > -.3) & (v[:, 2] < 5.)]
            if len(low):
                self.assertGreaterEqual(skiff.sdf(low[:, :2] * [1, -1] + frame.CENTRE).min(), 0., name)
            xy = v[:, :2] * [1, -1] + frame.CENTRE - eye[:2]
            d = xy @ along
            off = np.abs(xy @ [-along[1], along[0]])
            in_strip = (d > .5) & (d < signal["length"]) & (off < signal["clear"])
            self.assertFalse((in_strip & (v[:, 2] > eye[2] + d * vector[2] / signal["length"])).any(), name)

    def test_gallery_clearance_above_the_exported_paving(self):
        # A raised paving slab can consume the entire margin above the survey floor. Bound the two
        # ends separately so we don't put the crown at the turn under a distant gable.
        assets = tables.manifest_rows()
        for cover in self.city["covers"]:
            cx = cover["e"] + cover["w"] / 2
            a, b = cover["s"], cover["s"] + cover["d"]
            name = check.COVERS[cover["id"]]
            roof = footing.triangles(frame.STAGE / assets[name]["file"]) * [1, -1, 1] + [*frame.CENTRE, 0]
            self.assertLessEqual(roof[:, :, 2].max(), cover["top"])
            beds = []
            for row in assets.values():
                if row["group"] not in ("Streets", "Terrain"):
                    continue
                box = np.array([row["min"], row["max"]])[:, :2] * [1, -1] + frame.CENTRE
                if (box.max(0) < [cx - 1.5, a]).any() or (box.min(0) > [cx + 1.5, b]).any():
                    continue
                t = footing.triangles(frame.STAGE / row["file"]) * [1, -1, 1] + [*frame.CENTRE, 0]
                beds.append(t[(t[:, :, 0].max(1) >= cx - 1.5) & (t[:, :, 0].min(1) <= cx + 1.5)])
            bed = np.concatenate(beds)
            for start, end in ((a, a + 1), (a + 1, b - 1), (b - 1, b)):
                band = dict(cover, s=start, d=end - start)
                p = check.walk_points(band, bed)
                crown = (p[:, 2] - ground.height(p[:, 0], p[:, 1])).max()
                low, _ = check.cover_section(band, roof, ground.height)
                needs = 3.2 if cover["id"] == "West walk" else cover["clear"]
                self.assertGreaterEqual(low - max(0., crown), needs, (name, start, end))


if __name__ == "__main__":
    unittest.main()
