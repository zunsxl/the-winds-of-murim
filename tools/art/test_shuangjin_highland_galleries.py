"""Check the upper rooms and gate eaves in the reloaded D5 and D6 shells."""
from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'tools/dcc'), str(ROOT / 'tools/art')]
import shuangjin_common as sj
from lint_art import inspect_fbx_extended
from test_shuangjin_d2_foundation import ray_top_z


class HighlandGalleries(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = sj.load_catalog()

    def test_arms_end_in_the_wall_at_each_upper_floor(self):
        for district in (5, 6):
            for variant in range(3, 11):
                stem = f'SM_Kit_D{district}_{variant:02d}'
                row = self.catalog[stem]
                mesh = inspect_fbx_extended(ROOT / row['mesh'])
                vertices = np.asarray(mesh.render_verts_m) * 100
                w = row['boundsCm'][3] - sj.kit_side_reach(stem, row['typology'])
                d = -row['sockets']['Door_01'][1]
                for name, (_, _, z) in row['sockets'].items():
                    if not name.startswith('Floor_') or z == 0:
                        continue
                    # The top arm is 13 cm wide and 8 cm proud of the boards.
                    # Measure both edges in each wall's own inward direction.
                    x, y = vertices[np.abs(vertices[:, 2] - z - 8) < .02, :2].T
                    sides = ((x, d+y, w), (y, w-x, d), (-x, d-y, w), (-y, w+x, d))
                    for side, (u, inward, half) in enumerate(sides):
                        if side % 2 and row['typology'] == 'PartyShophouse':
                            continue
                        outside = -24 if district == 6 and side % 2 == 0 else -7.5
                        for station in (49-half, 0, half-49):
                            with self.subTest(stem=stem, floor=name, side=side, at=station):
                                for edge in (station-6.5, station+6.5):
                                    ends = inward[(abs(u-edge) < .02) & (abs(inward) < 50)]
                                    # Retain the projecting end and house the other
                                    # end inside the 24 cm lining.
                                    np.testing.assert_allclose(sorted(ends), [outside, 22], atol=.02)

    def test_closed_well_has_one_corner_post_and_two_guards(self):
        for district in (5, 6):
            for variant in (5, 6, 8, 9, 10):
                stem = f'SM_Kit_D{district}_{variant:02d}'
                row = self.catalog[stem]
                mesh = inspect_fbx_extended(ROOT / row['mesh'])
                w = row['boundsCm'][3] - sj.kit_side_reach(stem, row['typology'])
                d = -row['sockets']['Door_01'][1]
                x = -w + 26 + 204 + 7
                y = -d + (188 if variant == 10 else 128) - 6
                end = d - (132 if variant == 10 else 192)
                z = row['sockets']['Floor_1'][2]
                with self.subTest(stem=stem):
                    # One turned finial sits on the joint, clear of the steps.
                    v = np.asarray(mesh.render_verts_m) * 100
                    tip = v[(abs(v[:, 2]-z-117) < .02) &
                            (abs(v[:, 0]-x) < 12) & (abs(v[:, 1]-y) < 12)]
                    self.assertEqual(len(tip), 8)
                    np.testing.assert_allclose(tip.mean(axis=0), [x, y, z+117], atol=.02)
                    b = np.asarray([v for v, _ in mesh.collision_hulls.values()]) * 100
                    start = b.min(axis=1)
                    stop = b.max(axis=1)
                    for a, c in (((x-211, y, z), (x, y, z+105)),
                                 ((x, y, z), (x, end, z+105))):
                        spans = (start <= np.add(a, .02)) & (stop >= np.subtract(c, .02))
                        self.assertTrue(spans.all(axis=1).any(), (a, c))

    def test_entrance_roof_shelters_gate_and_clears_both_wings(self):
        for district in (5, 6):
            for variant in (8, 9, 10):
                stem = f'SM_Kit_D{district}_{variant:02d}'
                row = self.catalog[stem]
                mesh = inspect_fbx_extended(ROOT / row['mesh'])
                v = np.asarray(mesh.render_verts_m) * 100
                tile = mesh.material_names.index('RoofTileWrap')
                faces = np.asarray(mesh.render_polys)[np.asarray(mesh.poly_material_indices) == tile]
                roof = v[faces]
                low, high = roof.min(axis=1), roof.max(axis=1)
                boxes = np.array([np.asarray(b) * 100 for b, _ in mesh.collision_hulls.values()])
                bmin, bmax = boxes.min(axis=1), boxes.max(axis=1)
                w = row['boundsCm'][3] - sj.kit_side_reach(stem, row['typology'])
                front = row['sockets']['Door_01'][1]
                floor = row['sockets']['Floor_1'][2]
                wings = [(-w + 26, -146)]
                if variant == 9:
                    wings.append((182, w - 26))
                for left, right in wings:
                    with self.subTest(stem=stem, wing=left):
                        # Inside the skirting and up to the stair guard at +117.5.
                        a = (left, front + 27, floor + .1)
                        b = (right, front + 115, floor + 315)
                        self.assertFalse(((high > a) & (low < b)).all(axis=1).any(), 'tiles')
                        self.assertFalse(((bmax > a) & (bmin < b)).all(axis=1).any(), 'collision')
                with self.subTest(stem=stem, over='gate'):
                    # The L and corner plans have no return wing above
                    # the east shop window. Carry the tile across it.
                    stations = [-120, 0, 150]
                    if variant != 9:
                        stations.extend((230, w-26))
                    for x in stations:
                        for y in (-36, 32, 100):
                            z = ray_top_z(roof, low, high, x, front + y, 500)
                            self.assertIsNotNone(z, (x, y))
                            self.assertGreater(z, 350)


if __name__ == '__main__':
    unittest.main()
