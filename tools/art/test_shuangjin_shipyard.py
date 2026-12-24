"""Keel Lane shipyard. Check the staged buildings and their contents in cm."""

import json
from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/path) for path in ('tools/art', 'tools/dcc', 'tools/ue_import', 'quality-gates')]
import assemble_shuangjin as assembly
import build_shuangjin_doors as doors
import shuangjin_common as sj
from test_shuangjin_cartway import pierces, relative
from test_shuangjin_floors import triangles
from test_shuangjin_sites import closed_shell, mesh, placements, surface, world


# Shell, fascia, work station, loose work and the total load of the building.
WORK = {
    'BLD_D1_066': (14, 47, 'RopeJack', 60, 'Fid', 57, 17),
    'BLD_D1_067': (15, 48, 'WorkBench', 61, 'Scarf', 58, 22),
    'BLD_D1_068': (16, 49, 'Bolts', 62, 'Palm', 59, 29),
    'BLD_D1_069': (17, 50, 'Stretcher', 63, 'Shuttles', 60, 17),
    'BLD_D1_070': (18, 51, 'Counter', 64, 'Blocks', 61, 18),
}


class KeelWorkshops(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.city = sj.load_layout()
        cls.catalog = sj.load_catalog()
        cls.rows = placements(1)
        cls.lots = {r['id']: r for r in cls.city['Lots'] if r['id'] in WORK}
        cls.doors = {d['buildingId']: d for d in cls.city['Doors'] if d['buildingId'] in WORK}

    def test_issued_stock_and_fittings(self):
        self.assertEqual(set(self.lots), set(WORK))
        self.assertEqual(set(self.doors), {'BLD_D1_068', 'BLD_D1_069'})
        issued = {'Slipway_Skiff': 'SM_Trade_Freight_44', 'Slipway_Sail': 'SM_Trade_Freight_45',
                  'BLD_D1_068_Sp_02_BoxBed': 'SM_Int_Furniture_65',
                  'BLD_D1_068_Sp_02_NeedleCase': 'SM_Int_Decor_62'}
        for key, (kit, sign, fixture, large, tool, small, count) in WORK.items():
            self.assertEqual(sum(r['ownerId'] == key for r in self.rows.values()), count)
            issued.update({
                key: f'SM_Kit_D1_{kit}', key+'_Sign': f'SM_Trade_Sign_{sign}',
                key+'_Sp_01_'+fixture: f'SM_Int_Furniture_{large}',
                key+'_Sp_01_'+tool: f'SM_Int_Decor_{small}',
            })
        self.assertEqual(len(set(issued.values())), 24)
        for key, name in issued.items():
            row = self.rows[key]
            self.assertEqual(row['variant'], name, key)
            spec = self.catalog[name]
            asset = mesh(name)
            self.assertTrue(closed_shell(asset.render_polys), key)
            self.assertEqual(set(asset.material_names), set(spec['slots']))
            self.assertEqual(set(asset.poly_material_indices), set(range(len(spec['slots']))))
            self.assertTrue(asset.collision_hulls and asset.sockets_cm, key)
            self.assertEqual(spec['counted'], key not in WORK)
            self.assertLessEqual(len(asset.render_polys), 65000)
            a, b, c = np.asarray(asset.uv0_per_corner).reshape(-1, 3, 2).transpose(1, 0, 2)
            u, v = (b-a).T
            self.assertTrue((abs(u*(c-a)[:, 1]-v*(c-a)[:, 0]) > 1e-13).all(), name)
            if name.startswith('SM_Int_Decor'):
                support = self.rows[row['supportId']]
                self.assertEqual(support['spaceId'], row['spaceId'])
                top = self.catalog[support['variant']]['spanCm'][2]
                self.assertAlmostEqual(relative(row, support)['locationCm'][2], top, delta=.1)
            if name.startswith('SM_Trade_Sign'):
                self.assertEqual(row['supportId'], row['ownerId'])
                self.assertEqual(row['yawDeg'], self.rows[row['ownerId']]['yawDeg'])
                self.assertEqual(spec['pivot'], 'Suspension')
            if name in ('SM_Trade_Sign_48', 'SM_Trade_Sign_51', 'SM_Trade_Freight_45'):
                self.assertTrue(spec['fabric'])
                red = np.array(asset.color_layers['WindWeights']).reshape(-1, 3, 4)[:, :, 0]
                cloth = np.asarray(asset.poly_material_indices) == spec['slots'].index('StreetDressingClamp')
                self.assertTrue((red[~cloth] == 0).all())
                # The sail is tied to six rigid battens. Only the free
                # hems on the two trade signs have the full excursion.
                peak = .24 if name == 'SM_Trade_Freight_45' else 1
                self.assertAlmostEqual(red[cloth].max(), peak, places=5)
                self.assertEqual(red[cloth].min(), 0)
                motion = 'M02' if name == 'SM_Trade_Freight_45' else 'M01'
                self.assertEqual(row['motionIds'], [motion, 'W09'])

    def test_view_past_the_ropemaker(self):
        # Preserve the saved view toward 032. A clear centre ray alone
        # misses the side-window cheek touching the 28 cm camera sphere.
        route = ROOT / 'tests/playtest/routes/routes_D1.json'
        book = json.loads(route.read_text(encoding='utf-8-sig'))
        shot, = [view for view in book['holdoutViewpoints'] if view['key'] == 'PT-21-D1-holdout-03']
        self.assertEqual(shot['subjectId'], 'BLD_D1_032')
        eye = np.asarray(shot['posCm'])
        forward = shot['targetCm'] - eye
        forward /= np.linalg.norm(forward)
        across = np.cross(forward, [0, 0, 1])
        across /= np.linalg.norm(across)
        frame = np.stack((forward, across, np.cross(across, forward)), axis=1)
        for row in self.rows.values():
            if row['ownerId'] != 'BLD_D1_066':
                continue
            for kind, faces in triangles(mesh(row['variant'])):
                if not faces.size:
                    continue
                t = world(faces, row) - eye
                # A conservative lower bound from every triangle box.
                gap = np.maximum(0, np.maximum(t.min(1), -t.max(1)))
                self.assertGreater(np.linalg.norm(gap, axis=1).min(), 28.1, (row['id'], kind))
                self.assertFalse(pierces(t @ frame, (30, -1, -1, 300, 1, 1)), (row['id'], kind))

    def test_door_sweeps_with_furniture_and_trims(self):
        rules = self.city['DoorsIndex']['variants']
        for key, door in self.doors.items():
            leaf = mesh(self.rows[door['doorId']]['variant'])
            v = np.vstack([leaf.render_verts_m, *(q for q, _ in leaf.collision_hulls.values())])*100
            stops = doors.mounted_stops(self.lots[key], door, self.city, rules)
            obstacles = []
            for row in self.rows.values():
                if row['ownerId'] != key or row['layer'] == 'Door':
                    continue
                for _, faces in triangles(mesh(row['variant'])):
                    if faces.size:
                        tri = world(faces, relative(row, door))
                        obstacles.append((tri.min(1), tri.max(1)))
            # Check the entire slider interval and padded sweeps for both
            # halves of the net worker's outward-opening door.
            bounds = tuple(np.concatenate(parts) for parts in zip(*obstacles))
            clear = doors.sweep(door, rules[door['variant']], bounds, (v.min(0), v.max(0)), stops)
            self.assertGreaterEqual(clear, 160, key)

    def test_flight_and_both_landings(self):
        # Twenty rises up the west screen. Reflect in Z to trace the
        # undersides from the same points used to measure the treads.
        for kind, faces in triangles(mesh('SM_Kit_D1_16')):
            x, y = np.meshgrid(np.linspace(-274.75, -74.75, 21), np.arange(183, -224, -1))
            pts = np.column_stack((x.ravel(), y.ravel(), np.clip((178-y.ravel())*360/380, 0, 360)))
            floor = surface(faces, pts, 38)
            self.assertTrue(np.isfinite(floor).all(), kind)
            levels = floor.reshape(x.shape)
            np.testing.assert_allclose(levels[0], 0, atol=.001)
            np.testing.assert_allclose(levels[-1], 360, atol=.001)
            steps = np.diff(levels, axis=0)
            self.assertGreaterEqual(steps.min(), -.001, kind)
            self.assertLessEqual(steps.max(), 18.001, kind)
            pts[:, 2] = -floor-401
            ceiling = -surface(faces[:, ::-1]*[1, 1, -1], pts, 400)
            self.assertTrue(np.isfinite(ceiling).all(), kind)
            self.assertGreaterEqual((ceiling-floor).min(), 320, kind)

    def test_dressed_passages(self):
        # 240 cm under each open front, then 200 cm through the rooms.
        # The woven mats end below 0.54 cm. At the two portals the actual
        # leaf sweep and the 160 cm clear interval are checked separately.
        routes = {}
        for key, lot in self.lots.items():
            y = lot['footprintCm'][0][1]
            width, height = (80, 250) if key == 'BLD_D1_069' else (120, 280)
            routes[key] = [(-width, y-90, 1, width, y+54, height)]
            if key != 'BLD_D1_068':
                routes[key].append((-100, y+50, .54, 100, -y-78, 320))
        routes['BLD_D1_068'].extend([
            (-100,-425,.54,100,-214,320), (-100,-415,.54,155,-215,320),
            (-45,-412,.54,155,402,320), (-274.75,194,.54,155,402,320),
            (-274.75,-415,360,157,-215,680), (-45,-403,360,155,189,680),
            (-30,187,360,130,269,610), (-70,252,360,130,421,680),
        ])
        for row in self.rows.values():
            key = row['ownerId']
            if key not in routes or row['layer'] == 'Door':
                continue
            for kind, faces in triangles(mesh(row['variant'])):
                if not faces.size:
                    continue
                tri = world(faces, relative(row, self.rows[key]))
                for box in routes[key]:
                    with self.subTest(item=row['id'], surface=kind, box=box):
                        self.assertFalse(pierces(tri, box))

    def test_lamps_and_rain(self):
        rows = {k: r for d in range(1, 7) for k, r in placements(d).items()}
        pools = assembly.light_plan(self.city, rows, self.catalog)
        self.assertEqual(len(pools), 140)
        self.assertIn('Entry_BLD_D1_008_Lantern', pools)
        batches = assembly.local_batches(self.city, rows, self.catalog)
        for key, lot in self.lots.items():
            box, = (r['boxCm'] for r in self.city['Cover'] if r['ownerId'] == key)
            for kind in ('Drip', 'Splash', 'Drain'):
                nearby = []
                for point, half in batches[1, kind]:
                    x, y, _ = sj.local_cm(point, lot['centerCm'], lot['yawDeg'])
                    if abs(x) < 368 and abs(y-lot['footprintCm'][0][1]) < 140:
                        nearby.append(point)
                        gap = np.maximum(np.subtract(box[:3], point), np.subtract(point, box[3:]))-half
                        self.assertGreater(gap.max(), 0, (key, kind))
                if kind != 'Drain':
                    self.assertEqual(len(nearby), 1, (key, kind))


if __name__ == '__main__':
    unittest.main()
