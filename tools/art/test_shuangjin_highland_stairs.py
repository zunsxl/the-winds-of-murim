"""Walk the two hillside three-storey plans, including the return between flights."""
from pathlib import Path
import math
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'tools/dcc'), str(ROOT / 'tools/art')]
import build_shuangjin_doors as doors
import shuangjin_common as sj
from build_shuangjin_kits import corners
from lint_art import inspect_fbx_extended


def standing_boxes():
    """Swept in local cm. Each rectangle starts on its walking surface."""
    for base in (0, 360):
        yield -266, -201, base, 200, 200, 320
        for i in range(14):
            yield -266, -101+19*(i+.5), base+18*(i+1), 200, 19, 320
        yield -266, 266, base+270, 200, 200, 320
        for i in range(5):
            yield -165+19*(i+.5), 266, base+288+18*i, 19, 200, 320
        # The last tread is already flush with the exit.
        yield 11, 266, base+360, 200, 200, 320


def local_box(points, origin, yaw):
    return [sj.transform_cm(p, origin, yaw) for p in points]


def clear(boxes, sections):
    """Test oriented boxes, including the undersides of both stringers."""
    boxes = np.asarray(boxes)
    centers = boxes.mean(axis=1)
    spans = np.ptp(boxes, axis=1)
    for x, y, z, w, d, h in sections:
        origin = np.array([x, y, z+h/2])
        half = np.array([w, d, h])/2
        if not doors.section_clear(boxes, centers, spans, origin, half):
            yield x, y, z


class HighlandStairs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.city = sj.load_layout()
        cls.catalog = sj.load_catalog()
        cls.kits = {stem: inspect_fbx_extended(ROOT / cls.catalog[stem]['mesh'])
                    for stem in ('SM_Kit_D5_07', 'SM_Kit_D6_07')}
        cls.rows = [row for d in (5, 6)
                    for row in sj.read_table(ROOT / f'Staging/City/Placement_D{d}.json')]
        cls.rules = cls.city['DoorsIndex']['variants']
        cls.leaves = {}
        for variant in cls.rules:
            row = cls.catalog['SM_Door_'+variant+'_01']
            (hull, _), = inspect_fbx_extended(ROOT / row['mesh']).collision_hulls.values()
            cls.leaves[variant] = np.array(hull)*100

    def test_two_full_flights_and_guarded_top(self):
        for name, kit in self.kits.items():
            boxes = np.array([v for v, _ in kit.collision_hulls.values()])*100
            lo, hi = boxes.min(axis=1), boxes.max(axis=1)
            with self.subTest(kit=name):
                self.assertEqual(doors.check_treads([kit]), 40)
                self.assertEqual(list(clear(boxes, standing_boxes())), [])
                # Check the leading and trailing edges as well as the
                # centre of every turn, tread and full-height landing.
                for x, y, z, w, d, _ in standing_boxes():
                    level = abs(hi[:, 2]-z) < .01
                    for u in (x-w/2+.1, x, x+w/2-.1):
                        for v in (y-d/2+.1, y, y+d/2-.1):
                            inside = ((lo[:, :2] <= (u, v)) & ((u, v) <= hi[:, :2])).all(axis=1)
                            self.assertTrue((level & inside).any(), (name, u, v, z))
                for p, q in (((-367, -107, 720), (-160, -107, 825)),
                             ((-160, -107, 720), (-160, 160, 825)),
                             ((-160, 160, 720), (-110, 160, 825))):
                    guard = (lo <= np.array(p)+.01).all(axis=1) & (hi >= np.array(q)-.01).all(axis=1)
                    self.assertTrue(guard.any(), (name, p, q))

    def test_furnished_approaches_with_doors_open(self):
        lots = [lot for lot in self.city['Lots'] if lot['design'] in self.kits]
        self.assertEqual({lot['design'] for lot in lots}, set(self.kits))
        for lot in lots:
            key = lot['id']
            kit = self.kits[lot['design']]
            boxes = [np.array(v)*100 for v, _ in kit.collision_hulls.values()]
            with self.subTest(house=key):
                furnishings = [r for r in self.rows if r['spaceId'].startswith(key+'_Sp_')]
                self.assertEqual(len({r['spaceId'] for r in furnishings}), 3)
                for row in furnishings:
                    spec = self.catalog[row['variant']]
                    w, d, h = spec['spanCm']
                    bottom = -h if spec['pivot'] == 'Suspension' else 0
                    xyz = sj.local_cm(row['locationCm'], lot['centerCm'], lot['yawDeg'])
                    boxes.append(local_box(corners(0, 0, bottom, w, d, h), xyz, row['yawDeg']-lot['yawDeg']))
                # An inward door may overhang the approach in its open
                # position. Walk past its tip and then turn onto the stair.
                self.assertEqual(list(clear(boxes, standing_boxes())), [])
                entry, screen = 0, 0
                for door in self.city['Doors']:
                    if door['buildingId'] != key:
                        continue
                    variant = door['variant']
                    rule = self.rules[variant]
                    sign = door['hingeSign']
                    cx, cy, cz = sj.local_cm(door['locationCm'], lot['centerCm'], lot['yawDeg'])
                    for stop in doors.mounted_stops(lot, door, self.city, self.rules):
                        boxes.append(np.array(corners(*stop))+[cx, cy, cz])
                    width = rule['clearWidthCm']
                    travel = rule['slideDistanceCm']
                    hull = self.leaves[variant]
                    if travel:
                        boxes.append(hull+[cx+sign*travel, cy, cz])
                        center = cx+sign*(travel-width)/2
                    else:
                        arc = sign*rule['openAngleDeg']
                        boxes.append(local_box(hull, (cx-width/2, cy, cz), arc))
                        center = cx
                        if variant == 'SingleHinged':
                            center += np.ptp(hull[:, 1])*abs(math.sin(math.radians(arc)))/4
                        else:
                            boxes.append(local_box(hull, (cx+width/2, cy, cz), 180-arc))
                    if door['from'].startswith('PUB_'):
                        entry = center
                    else:
                        screen = center
                path = [(entry, -245, 0, 160, 510, 240), (-133, -165, 0, 266, 100, 240),
                        (screen, 33, 360, 160, 466, 240), (-133, -201, 360, 266, 160, 240),
                        (0, 36, 720, 160, 460, 240)]
                self.assertEqual(list(clear(boxes, path)), [])


    def test_brazier_tending_space_beside_stair_and_work_bays(self):
        houses = {lot['id']: lot for lot in self.city['Lots'] if lot['design'] == 'SM_Kit_D5_07'}
        seen = set()
        for row in self.rows:
            key = row['ownerId']
            if key not in houses or not row['variant'].startswith('SM_Light_HearthEmbers_'):
                continue
            with self.subTest(house=key):
                lot = houses[key]
                seen.add(key)
                kit = self.kits[lot['design']]
                boxes = [np.array(v)*100 for v, _ in kit.collision_hulls.values()]
                for other in self.rows:
                    if other['spaceId'] != row['spaceId'] or other == row:
                        continue
                    w, d, h = self.catalog[other['variant']]['spanCm']
                    pos = sj.local_cm(other['locationCm'], lot['centerCm'], lot['yawDeg'])
                    boxes.append(local_box(corners(0, 0, 0, w, d, h), pos, other['yawDeg']-lot['yawDeg']))
                x, y, z = sj.local_cm(row['locationCm'], lot['centerCm'], lot['yawDeg'])
                w, d, h = self.catalog[row['variant']]['spanCm']
                self.assertAlmostEqual(z, 0)
                self.assertEqual(list(clear(boxes, [(x, y, z, w+120, d+120, h+100)])), [])
        self.assertTrue({'BLD_D5_056', 'BLD_D5_074', 'BLD_D5_103'} <= seen)


if __name__ == '__main__':
    unittest.main()
