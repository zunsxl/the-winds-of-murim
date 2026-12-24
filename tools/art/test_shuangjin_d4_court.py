"""Reopen the six lantern court kits, their boards, pendants and moving leaves."""

from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / name) for name in ("art", "dcc", "city", "ue_import")]
from test_shuangjin_d4_approach import placed
from test_shuangjin_d5_a import _bvh_tris_intersect
from test_shuangjin_sites import (
    assert_sign_letters, feet, landscape, mesh, placements, sj, surface, terrain, triangles, world,
)


def leaves(pose, kind, rule, fraction):
    sign = pose["hingeSign"]
    yaw, start = pose["yawDeg"], pose["locationCm"]
    if rule["slideDistanceCm"]:
        offset = rule["slideDistanceCm"] * sign * fraction
        yield dict(pose, locationCm=sj.transform_cm((offset, 0, 0), start, yaw))
    else:
        swing = rule["openAngleDeg"] * fraction * sign
        yield dict(pose, yawDeg=yaw+swing)
        if kind in ("DoubleHinged", "CourtyardGate"):
            far = sj.transform_cm((rule["clearWidthCm"], 0, 0), start, yaw)
            yield dict(pose, locationCm=far, yawDeg=yaw+180-swing)


def in_box(tris, lo, hi):
    return tris[(tris.max(axis=1) > lo+.004).all(axis=1) &
                (tris.min(axis=1) < hi-.004).all(axis=1)]


class LanternCourt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = placements(4)
        cls.layout = sj.load_layout()
        cls.lots = {r["id"]: r for r in cls.layout["Lots"] if r["id"] in sj.COURT_LOTS}
        cls.shells = {key: placed(cls.plan[key]) for key in cls.lots}
        cls.height = terrain()

    def test_boards_face_both_approaches(self):
        for number, cells in enumerate(((15,), (14,), (11,), (2, 5), (0,), (12, 13)), 48):
            name = f"SM_Trade_Sign_{number}"
            self.assertEqual(self.plan[f"BLD_D4_{number+17:03d}_Sign"]["variant"], name)
            assert_sign_letters(self, name, cells, vertical=True)

    def test_both_eave_pins_bite_only_into_the_beam(self):
        for key, kit in self.shells.items():
            mounted = []
            for tag in ("Sign", "Lantern"):
                row = self.plan[key+"_"+tag]
                point = np.array(row["locationCm"])
                fixture = placed(row)["visible"]
                with self.subTest(item=row["id"]):
                    self.assertEqual(row["supportId"], key)
                    self.assertAlmostEqual(fixture[:, :, 2].max(), point[2], delta=.01)
                    # Cast upwards against the underside of the carrier.
                    flip = (1, 1, -1)
                    beam = -surface(kit["visible"][:, ::-1]*flip, point[None, :]*flip, 1)
                    self.assertAlmostEqual(point[2]-beam[0], .6, delta=.02)
                    self.assertTrue(_bvh_tris_intersect(kit["visible"], fixture))
                    lower = kit["visible"][kit["visible"][:, :, 2].min(axis=1) < point[2]-.62]
                    self.assertFalse(_bvh_tris_intersect(lower, fixture))
                    for other in mounted:
                        self.assertFalse(_bvh_tris_intersect(other, fixture))
                mounted.append(fixture)

    def test_sky_through_the_work_lights(self):
        # View down Y. Sample within the actual clear rebate, away from the
        # head and sill. A filled panel or the old bare cutout both fail.
        for key, lot in self.lots.items():
            name = lot["design"]
            half, depth = lot["footprintCm"][2]
            bays = max(2, round(half/(78+5*((6+sj.COURT_STYLES[name]) % 5))))
            pitch = (half*2-18)/bays
            center = 0 if bays % 2 else -pitch/2
            x, z = np.meshgrid(center+np.linspace(18-pitch/2, pitch/2-18, 53),
                               np.linspace(96, 286, 71))
            rays = np.c_[x.ravel(), z.ravel(), np.full(x.size, depth-10)]
            shell = next(triangles(mesh(name)))[1]
            with self.subTest(kit=name):
                # Swapping axes reverses winding. Either side is sufficient
                # here as all members of the work light are closed solids.
                open_area = np.mean(~np.isfinite(surface(shell[:, :, [0, 2, 1]], rays, 14)))
                self.assertGreater(open_area, .63)
                self.assertLess(open_area, .92)

    def test_five_200_cm_flights_and_their_turns(self):
        count = 0
        for key, lot in self.lots.items():
            name = lot["design"]
            if name == "SM_Kit_D4_16":
                center, start, end = -159.75, 104, -276
            elif name in sj.LANTERN_STAIRS:
                center = lot["footprintCm"][0][0]+128
                start, end = sj.LANTERN_STAIRS[name]
            else:
                continue
            direction = np.sign(end-start)
            run = start+(end-start)*(np.arange(20)+.5)/20
            reach = 130 if name == "SM_Kit_D4_15" else 209
            top = min(200, lot["footprintCm"][2][1]-abs(end)-50)
            ys = np.r_[start-direction*np.linspace(reach, 14, 9), run,
                       end+direction*np.linspace(15, top, 9)]
            x, y = np.meshgrid(center+np.linspace(-100, 100, 21), ys)
            elevations = np.r_[np.zeros(9), np.arange(18, 361, 18), np.full(9, 360)]
            for level in range(2 if name == "SM_Kit_D4_12" else 1):
                count += 1
                pts = np.c_[x.ravel(), y.ravel(), np.repeat(elevations+level*360, x.shape[1])]
                for kind, faces in triangles(mesh(name)):
                    with self.subTest(kit=name, floor=level, surface=kind):
                        foot = surface(faces, pts, 1)
                        np.testing.assert_allclose(foot, pts[:, 2], atol=1)
                        flip = (1, 1, -1)
                        head = (pts + (0, 0, 160))*flip
                        low = surface(faces[:, ::-1]*flip, head, 159.99)
                        self.assertFalse(np.isfinite(low).any(), "low soffit")
        self.assertEqual(count, 5)

    def test_studio_copings_meet_once_and_tea_gutter_projects_past_the_timber(self):
        # On a stepped wall the central pair of slabs has the same height.
        # Their old 7 cm overlap rendered a black line down the joint.
        roof = next(triangles(mesh("SM_Kit_D4_16")))[1]
        coping = ((np.abs(roof[:, :, 0]) >= 249.99) & (np.abs(roof[:, :, 2]-873) < .01))
        crest = roof[coping.all(axis=1)]
        self.assertFalse(((crest[:, :, 1].min(axis=1) < -.01) &
                          (crest[:, :, 1].max(axis=1) > .01)).any())
        gutter = next(triangles(mesh("SM_Kit_D4_15")))[1]
        for side in (-1, 1):
            points = np.array([(side*x, y, 873) for x in (260, 271, 279) for y in (-5, -.5, 0, .5, 5)])
            np.testing.assert_allclose(surface(crest, points, 1), 873, atol=.01)
            # The slate continues past the side of the wall at X = ±370.
            lip = np.array([(side*375, 301+y, 705) for y in (-13, 0, 13)])
            np.testing.assert_allclose(surface(gutter, lip, 1), 705, atol=.01)

    def test_leaf_sweeps_clear_shop_fittings_kit_and_street(self):
        doors = [d for d in self.layout["Doors"] if d["buildingId"] in self.lots]
        self.assertEqual(len(doors), 5)
        road = placed(self.plan["Street_D4"])
        for door in doors:
            owner, kind = door["buildingId"], door["variant"]
            rule = self.layout["DoorsIndex"]["variants"][kind]
            row = self.plan[door["doorId"]]
            self.assertEqual(row["hingeSign"], door["hingeSign"])
            poses = [p for t in np.linspace(0, 1, 17) for p in leaves(row, kind, rule, t)]
            soles = np.vstack([feet(p) for p in poses])
            self.assertGreater(np.min(soles[:, 2] - landscape(self.height, soles)), 0)
            neighbors = [(owner, self.shells[owner]), ("Street_D4", road)]
            neighbors += [(k, placed(p)) for k, p in self.plan.items()
                          if p["ownerId"] == owner and k not in (owner, row["id"])]
            for shape, part in triangles(mesh(row["variant"])):
                sweep = np.vstack([world(part, p) for p in poses])
                lo, hi = sweep.min(axis=(0, 1)), sweep.max(axis=(0, 1))
                for label, body in neighbors:
                    if shape not in body:
                        continue
                    relevant = in_box(body[shape], lo, hi)
                    if len(relevant):
                        with self.subTest(door=row["id"], against=label, shape=shape):
                            self.assertFalse(_bvh_tris_intersect(relevant, sweep))
