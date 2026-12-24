"""The lamp stair must stay outside the court rooms and meet the paved lane."""
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_shuangjin_sites import landscape, mesh, placements, sj, surface, terrain, triangles, world
from test_shuangjin_d5_foundation import obb_gap_2d


def envelope(row):
    fbx = mesh(row['variant'])
    parts = [fbx.render_verts_m, *(v for v, _ in fbx.collision_hulls.values())]
    xy = np.concatenate(parts)[:, :2] * 100
    return row['locationCm'], row['yawDeg'], xy.min(0), xy.max(0)


class TestShuangjinMidLane(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = placements(5)
        cls.stair = cls.rows['CONN_D5_043']

    def test_clear_of_houses_and_tea_service(self):
        step = envelope(self.stair)
        neighbors = ['BLD_D5_043', 'BLD_D5_044', 'BLD_D5_047', 'BLD_D5_048',
                     'Hutong_047_Bamboo', 'Hutong_048_Bamboo']
        for scene in ('SCN_D5_20_', 'SCN_D5_21_'):
            items = [key for key in self.rows if key.startswith(scene)]
            self.assertTrue(items, scene)
            neighbors.extend(items)
        for key in neighbors:
            with self.subTest(neighbor=key):
                self.assertGreater(obb_gap_2d(*step, *envelope(self.rows[key])), 0)

    def test_gate_sweeps(self):
        # The far leaf of 047 travels past perpendicular into the stair approach.
        layout = sj.load_layout()
        doors = {d['doorId']: d for d in layout['Doors']}
        step = envelope(self.stair)
        for house in ('043', '044', '047', '048'):
            key = f'BLD_D5_{house}_Door_01'
            door = doors[key]
            rule = layout['DoorsIndex']['variants'][door['variant']]
            pivot, yaw, low, high = envelope(self.rows[key])
            leaves = [(pivot, yaw, door['hingeSign'])]
            if door['variant'] == 'CourtyardGate':
                far = sj.transform_cm([rule['clearWidthCm'], 0, 0], pivot, yaw)
                leaves.append((far, yaw + 180, -door['hingeSign']))
            for hinge, start, sign in leaves:
                with self.subTest(door=key, pivot=hinge):
                    angles = np.linspace(0, rule['openAngleDeg'], 106)
                    gap = min(obb_gap_2d(*step, hinge, start + sign*a, low, high) for a in angles)
                    self.assertGreater(gap, 0)

    def test_walk_over_paving(self):
        # Sample a two metre walk including the landings and both approaches.
        # Riser edges have a bevel and recessed mortar. Check every rise on
        # both surfaces, and compare levels where the foot lands on each tread.
        centres = np.linspace(-365, 365, 31)[1::2]
        samples = np.union1d(np.arange(-610, 611, 5), centres)
        x, y = np.meshgrid(samples, np.arange(-100, 101, 10))
        local = np.column_stack((x.ravel(), y.ravel(), np.zeros(x.size)))
        points = world(local, self.stair)
        rock = landscape(terrain(), points).max(axis=0)
        flight = mesh(self.stair['variant'])
        road = mesh(self.rows['Street_D5']['variant'])
        heights = {}
        for (kind, steps), (layer, paving) in zip(triangles(flight), triangles(road), strict=True):
            self.assertEqual(layer, kind)
            bed = surface(paving, points, 150)
            self.assertTrue(np.isfinite(bed).all(), kind)
            stone = surface(steps, local, 150) + self.stair['locationCm'][2]
            inside = np.abs(local[:, 0]) < 365
            self.assertTrue(np.isfinite(stone[inside]).all(), kind)
            grade = np.maximum(bed, rock)
            self.assertGreater((stone[inside] - grade[inside]).min(), 0, kind)
            walk = np.maximum(stone, grade).reshape(x.shape)
            self.assertLessEqual(np.abs(np.diff(walk, axis=1)).max(), 18, kind)
            heights[kind] = walk[:, np.isin(samples, centres) | (np.abs(samples) > 365)]
        self.assertLessEqual(np.abs(heights['visible'] - heights['collision']).max(), 2.5)


if __name__ == '__main__':
    unittest.main()
