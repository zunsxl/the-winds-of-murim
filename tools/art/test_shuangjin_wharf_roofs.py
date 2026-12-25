"""D1 workshop pitches, flight paths and lantern headroom in staged centimetres."""
from collections import Counter
from functools import lru_cache
from itertools import pairwise
from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / path) for path in ('tools/art', 'tools/dcc', 'tools/ue_import')]

import assemble_shuangjin as assembly
from build_shuangjin_scenes import terrain
import shuangjin_common as sj
from test_shuangjin_cartway import pierces
from test_shuangjin_d5_a import _bvh_tris_intersect
from test_shuangjin_floors import triangles
from test_shuangjin_sites import catalog, mesh, placements, surface, world


def shafts(city):
    """A vertical link reserves a world-axis square, even on an oblique lot."""
    for link in city['Links']:
        if link['kind'] != 'air':
            continue
        half = link['widthCm']/2
        for a, b in pairwise(link['pointsCm']):
            if a[:2] == b[:2]:
                x, y, z = a
                yield link['id'], (x-half, y-half, min(z,b[2]), x+half, y+half, max(z,b[2]))


def crosses(a, b, radius, shaft):
    """Inflate the shaft by the section radius and clip the member to it."""
    low, high = np.reshape(shaft, (2,3))
    a, b = np.array(a), np.array(b)
    if np.any(np.maximum(a,b)+radius < low) or np.any(np.minimum(a,b)-radius > high):
        return False
    moving = np.abs(b-a) > 1e-6
    t = np.sort((np.array([low-radius, high+radius])-a)[:,moving]/(b-a)[moving], axis=0)
    return max(0, t[0].max()) < min(1, t[1].min())


@lru_cache(maxsize=12)
def skins(stem):
    return dict(triangles(mesh(stem)))


class WharfRoofs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = placements(1)
        cls.city = sj.load_layout()
        cls.paths = list(shafts(cls.city))

    def test_ridge_height_and_landing_surface(self):
        # Trace through both decks. A missing upper verge can put a foot on
        # the hip several metres below, even with both pitches watertight.
        for stem, peak in sj.WHARF_RIDGES.items():
            with self.subTest(model=stem):
                x, y, z = catalog()[stem]['boundsCm'][3:]
                self.assertEqual(z, peak)
                count = sum(k.startswith('Floor_') for k in catalog()[stem]['sockets'])
                low = count*360
                inset = 35 if count == 3 else 17
                u, v = np.meshgrid(np.arange(-x+17, x-16, 12), np.arange(-y+inset, y-16, 12))
                samples = np.c_[u.ravel(), v.ravel(), np.full(u.size, z)]
                heights = {}
                for kind, faces in skins(stem).items():
                    roof = faces[faces[:,:,2].max(1) >= low]
                    heights[kind] = surface(roof, samples, z-low)
                    self.assertTrue(np.isfinite(heights[kind]).all(), kind)
                    self.assertLessEqual(abs(roof[:,:,2].max()-peak), 10 if kind=='collision' else .1)
                error = abs(heights['visible']-heights['collision'])
                # Small projected tile tips need no individual physics shape.
                # Check a foot's breadth at the swept hips as well as the median.
                self.assertLess(np.percentile(error, 98), 14)
                self.assertLess(error.max(), 32)

    def test_buildings_and_lanterns_leave_all_flight_paths_open(self):
        owners = Counter()
        for row in self.rows.values():
            stem = row['variant']
            if stem not in sj.WHARF_RIDGES and catalog()[stem]['category'] != 'LanternGarland':
                continue
            owners[stem] += 1
            x,y,_ = row['locationCm']
            near = [(k,p) for k,p in self.paths if abs(p[0]-x)<915 and abs(p[1]-y)<915]
            for kind, faces in skins(stem).items():
                if not len(faces):
                    continue
                posed = world(faces, row)
                for name, shaft in near:
                    self.assertFalse(pierces(posed, shaft), (name, row['id'], kind))
        self.assertEqual([owners[f'SM_Kit_D1_{i:02}'] for i in (1,2,7)], [30,21,11])
        self.assertEqual(sum(owners.values()), 62+60)

    def test_cord_spars_and_curb_posts(self):
        ties = list(assembly.garland_ties(self.city, self.rows, catalog(), terrain()*1.28+32768))
        self.assertEqual(len(ties), 120)
        for tie in ties:
            x,y,_ = tie['end']
            near = [(k,p) for k,p in self.paths if abs(p[0]-x)<1050 and abs(p[1]-y)<1050]
            for _, material, a, b, radius in assembly.rig_members([tie]):
                for key, shaft in near:
                    self.assertFalse(crosses(a,b,radius,shaft), (tie['id'],material,key))

    def test_market_string_stays_between_the_eaves(self):
        span = self.rows['LNK_D1_CenterMarketLane_Arc_1_1']
        for name in ('BLD_D1_006','BLD_D1_070'):
            shop = self.rows[name]
            for kind, faces in skins(span['variant']).items():
                wall = skins(shop['variant'])[kind]
                self.assertFalse(_bvh_tris_intersect(world(faces,span), world(wall,shop)), (name,kind))


if __name__ == '__main__':
    unittest.main()
