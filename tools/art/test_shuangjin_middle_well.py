"""Read back the two D5 cloth rooms, eave samples and their shared approaches."""
from pathlib import Path
import sys
import unittest

import numpy as np
from scipy.ndimage import distance_transform_edt, label

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_shuangjin_crest import part_bounds
from test_shuangjin_sites import (
    catalog, closed_shell, feet, landscape, mesh, placements, sj, surface, terrain, triangles, world,
)


WEAVER, MERCHANT = 'BLD_D5_103', 'BLD_D5_054'
# One place to stand beside each load, in the room's floor coordinates.
# Include both sides of the counter and the turn onto the stairs.
POSITIONS = {
    WEAVER: {
        'Seat': (42, -54), 'Loom': (144, -146), 'Hanks': (-44, 18),
        'Skeins': (56, 86), 'Spools': (188, -192), 'Wheel': (218, -183),
        'Swift': (136, 197), 'Shelves': (216, 183), 'Light': (-176, 253),
    },
    MERCHANT: {
        'Lengths': (121, -233), 'Measure': (191, -218), 'Draper': (160, -14),
        'Samples': (-44, 22), 'Silks': (209, 32), 'Hoop': (236, 121),
        'Packing': (-187, 206), 'MainTable': (211, 187), 'Shelves': (-219, 204),
    },
}


def floor_region(geometry):
    """Flood from outside the sill with an 84 cm diameter, 205 cm high load.

    Mark each intersecting triangle or box by its conservative XY bounds.
    A difference grid accumulates the rectangles at 1 cm intervals.
    Use four-neighbour moves and keep an extra centimetre for rounding.
    """
    origin = np.array([390, 510])
    counts = np.zeros((781, 901), dtype=np.int32)
    lo, hi = (np.vstack(parts) for parts in zip(*geometry))
    use = (lo[:, 2] < 205) & (hi[:, 2] > 1.1)
    a, b = np.clip(np.floor(lo[use, :2]+origin), 0, (779, 899)).astype(int).T
    c, d = np.clip(np.ceil(hi[use, :2]+origin), 0, (779, 899)).astype(int).T
    for xy, sign in (((a, b), 1), ((c+1, d+1), 1), ((a, d+1), -1), ((c+1, b), -1)):
        np.add.at(counts, xy, sign)
    blocked = counts.cumsum(axis=0).cumsum(axis=1) > 0
    blocked[[0, -1], :] = blocked[:, [0, -1]] = True
    regions, _ = label(distance_transform_edt(~blocked) >= 43)
    return regions, origin


class MiddleWell(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layout = sj.load_layout()
        cls.rows = placements(5)
        cls.rooms = {k: [p for p in cls.rows.values() if p['spaceId'] == k+'_Sp_01']
                     for k in POSITIONS}

    def test_craft_stock_and_bindings(self):
        """Each new design is staged once at its registered owner."""
        for family, count, owner in (('Int_Weaving', 6, WEAVER), ('Int_SilkShop', 7, MERCHANT),
                                     ('Trade_SilkBanner', 2, None)):
            prefix = 'SM_'+family+'_'
            stems = {prefix+f'{i:02}' for i in range(1, count+1)}
            self.assertEqual({k for k in catalog() if k.startswith(prefix)}, stems)
            cases = [p for p in self.rows.values() if p['variant'] in stems]
            self.assertCountEqual([p['variant'] for p in cases], stems)
            for item in cases:
                stem = item['variant']
                with self.subTest(stem=stem):
                    expected = owner or (WEAVER if stem.endswith('01') else MERCHANT)
                    self.assertEqual(item['ownerId'], expected)
                    data = mesh(stem)
                    self.assertTrue(closed_shell(data.render_polys))
                    self.assertGreater(len(data.collision_hulls), 0)
                    self.assertEqual(set(data.material_names), set(catalog()[stem]['slots']))
                    self.assertEqual(set(data.poly_material_indices), {0, 1, 2})
                    self.assertIn('TextileClampDry' if owner else 'TextileClamp', data.material_names)
                    self.assertEqual(item['shelteredInterior'], bool(owner))

    def test_bearings_and_hangers(self):
        for key, articles in self.rooms.items():
            house = self.rows[key]
            shell = world(dict(triangles(mesh(house['variant'])))['visible'], house)
            for item in articles:
                with self.subTest(item=item['id']):
                    bearing = shell
                    if item['supportId'] != 'Ground':
                        parent = self.rows[item['supportId']]
                        self.assertEqual(parent['spaceId'], item['spaceId'])
                        bearing = world(dict(triangles(mesh(parent['variant'])))['visible'], parent)
                    points = feet(item, .011)
                    self.assertLessEqual(abs(surface(bearing, points, 3)-points[:, 2]).max(), 1)
            hook = self.rows[key+'_Silk']
            self.assertEqual((hook['supportId'], hook['layer']), (key, 'Fixture'))
            self.assertEqual(catalog()[hook['variant']]['pivot'], 'Suspension')
            points = world(np.asarray(mesh(hook['variant']).render_verts_m)*100, hook)
            self.assertGreaterEqual(points[:, 2].min()-house['locationCm'][2], 205)
            tips = points[points[:, 2] >= points[:, 2].max()-.01]
            self.assertGreater(np.ptp(tips[:, :2], axis=0).max(), 40)
            # A down-facing beam surface should just cover both top pads.
            flip = np.array([1, 1, -1])
            z = -surface(shell[:, ::-1]*flip, tips*flip, 2)
            np.testing.assert_allclose(tips[:, 2]-z, .35, atol=.05)

    def test_access_from_the_open_door(self):
        for key, goals in POSITIONS.items():
            house = self.rows[key]
            geometry = []
            for row in self.rows.values():
                if row['ownerId'] != key:
                    continue
                if row['layer'] == 'Door':
                    leaf = next(d for d in self.layout['Doors'] if d['doorId'] == row['id'])
                    self.assertEqual(leaf['variant'], 'SlidingLattice')
                    slide = self.layout['DoorsIndex']['variants'][leaf['variant']]['slideDistanceCm']
                    position = sj.transform_cm((slide*leaf['hingeSign'], 0, 0),
                                               row['locationCm'], row['yawDeg'])
                    row = dict(row, locationCm=position)
                geometry.append(part_bounds(row, house))
            regions, offset = floor_region(geometry)
            outside = regions[tuple(offset+[0, -450])]
            self.assertGreater(outside, 0)
            for xy in ((0, 112), (-219, -168), (0, 272), *goals.values()):
                self.assertEqual(regions[tuple(offset+xy)], outside, (key, xy))
            for name, xy in goals.items():
                item = self.rows[key+'_Sp_01_'+name]
                p = world((*xy, 0), house)
                vertices = world(np.asarray(mesh(item['variant']).render_verts_m)*100, item)
                distance = np.linalg.norm(vertices[:, :2]-p[:2], axis=1).min()
                self.assertLessEqual(distance, 100, item['id'])

    def test_sill_aprons_and_cloister_turn(self):
        street = self.rows['Street_D5']
        ground = terrain()
        paving = {}
        for kind, faces in triangles(mesh(street['variant'])):
            chunk = world(faces, street)
            lo, hi = chunk.min(axis=1), chunk.max(axis=1)
            near = (lo[:, 0] < 21200) & (hi[:, 0] > 17400) & (lo[:, 1] < 2300) & (hi[:, 1] > -2800)
            paving[kind] = chunk[near]

        def check(owner, x, y):
            u, v = np.meshgrid(x, y, indexing='ij')
            points = world(np.c_[u.ravel(), v.ravel(), np.zeros(u.size)], self.rows[owner])
            levels = [surface(faces, points, 180) for faces in paving.values()]
            for z in levels:
                self.assertTrue(np.isfinite(z).all(), owner)
                self.assertTrue((landscape(ground, points) <= z+.01).all(), owner)
                self.assertLessEqual(abs(np.diff(z.reshape(u.shape), axis=1)).max(), 18.01, owner)
                if owner in POSITIONS:
                    self.assertLessEqual(abs(z[::len(y)]-points[0, 2]).max(), 1, owner)
            self.assertLessEqual(abs(levels[0]-levels[1]).max(), 4, owner)

        for key, span in ((WEAVER, 378), (MERCHANT, 258)):
            depth = next(lot for lot in self.layout['Lots'] if lot['id'] == key)['footprintCm'][2][1]
            check(key, np.arange(-118, 119, 4), -depth-np.arange(.29, span, 3))
        check('CONN_D5_079', np.arange(361.55, 752, 3), np.arange(-109.53, -21, 3))
        check('CONN_D5_079', np.arange(360.26, 497, 3), np.arange(-191.53, -108, 3))


if __name__ == '__main__':
    unittest.main()
