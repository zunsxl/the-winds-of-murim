"""North Border Cartway. Exercise the issued meshes and placements, in centimetres."""
from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/path) for path in ('tools/art', 'tools/dcc', 'tools/ue_import', 'quality-gates')]
import assemble_shuangjin as assembly
import build_shuangjin_doors as doors
from build_shuangjin_scenes import terrain
from lint_art import connection_errors
import shuangjin_common as sj
from test_shuangjin_floors import cut, triangles
from test_shuangjin_sites import closed_shell, landscape, mesh, placements, surface, world


# Kit, hanging sign, primary fixture, small work, owner rows, approach length.
TRADES = {
    'BLD_D2_102': (13, 44, 'DryBins', 57, 'Scale', 54, 16, 590),
    'BLD_D2_103': (11, 45, 'Shelves', 58, 'Mending', 55, 33, 602),
    'BLD_D2_104': (12, 46, 'Loom', 59, 'Cutting', 56, 16, 144),
}


def relative(row, frame):
    return dict(locationCm=sj.local_cm(row['locationCm'], frame['locationCm'], frame['yawDeg']),
                yawDeg=row['yawDeg']-frame['yawDeg'])


def pierces(tri, box):
    """Clip individual faces at the sides of a clear path, allowing flush contact."""
    low, high = np.array(box[:3])+.008, np.array(box[3:])-.008
    near = (tri.min(1) < high).all(1) & (tri.max(1) > low).all(1)
    for face in tri[near]:
        for axis in (2, 0, 1):
            face = cut(face, axis, low[axis], 1)
            if not len(face):
                break
            face = cut(face, axis, high[axis], -1)
            if not len(face):
                break
        if len(face):
            return True
    return False


class Cartway(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.city = sj.load_layout()
        cls.catalog = sj.load_catalog()
        cls.lots = {r['id']: r for r in cls.city['Lots'] if r['id'] in TRADES}
        cls.rows = placements(2)
        cls.height = terrain()
        cls.doors = {d['buildingId']: d for d in cls.city['Doors'] if d['buildingId'] in TRADES}

    def test_new_designs_and_consumers(self):
        self.assertEqual(set(self.lots), set(TRADES))
        self.assertEqual(set(self.doors), {'BLD_D2_103', 'BLD_D2_104'})
        for key, (kit, sign, fixture, large, task, small, count, _) in TRADES.items():
            items = {p['id']: p for p in self.rows.values() if p['ownerId'] == key}
            self.assertEqual(len(items), count)
            self.assertEqual(self.lots[key]['streetLinkId'], 'LNK_D2_NorthBorderCartway')
            for suffix, name, art in (
                ('', f'SM_Kit_D2_{kit}', 'ART-022'),
                ('_Sign', f'SM_Trade_Sign_{sign}', 'ART-027'),
                ('_Sp_01_'+fixture, f'SM_Int_Furniture_{large}', 'ART-026'),
                ('_Sp_01_'+task, f'SM_Int_Decor_{small}', 'ART-026'),
            ):
                row = items[key+suffix]
                self.assertEqual(row['variant'], name)
                self.assertEqual(self.catalog[name]['artId'], art)
                self.assertEqual(self.catalog[name]['counted'], bool(suffix))
                asset = mesh(name)
                self.assertEqual(set(asset.material_names), set(self.catalog[name]['slots']))
                self.assertTrue(asset.collision_hulls and asset.sockets_cm)
                self.assertTrue(closed_shell(asset.render_polys), name)
                self.assertLessEqual(len(asset.render_polys), 65000)
                uv = np.asarray(asset.uv0_per_corner).reshape((-1, 3, 2))
                a, b, c = uv.transpose(1, 0, 2)
                u, v = (b-a).T
                self.assertTrue(np.all(abs(u*(c-a)[:, 1]-v*(c-a)[:, 0]) > 1e-13), name)
            small_work = items[key+'_Sp_01_'+task]
            parent = items[small_work['supportId']]
            top = self.catalog[parent['variant']]['spanCm'][2]
            self.assertAlmostEqual(relative(small_work, parent)['locationCm'][2], top, delta=.1)

    def test_sills_meet_the_cartway(self):
        street = 'SM_Street_D2_Connections'
        road = mesh(street)
        targets = {'Sill_'+key: world((0, lot['footprintCm'][0][1], 0), self.rows[key])
                   for key, lot in self.lots.items()}
        self.assertEqual(connection_errors(road, street, targets, 1), [])
        for kind, faces in triangles(road):
            for key, lot in self.lots.items():
                model = lot['design']
                sill = mesh(model).sockets_cm['SOCKET_'+model+'_Door_01']
                point = world(sill, self.rows[key])
                np.testing.assert_allclose(road.sockets_cm['SOCKET_'+street+'_Sill_'+key], point, atol=.01, rtol=0)
                # Start just before the timber apron. Check the crossfall as
                # well as the running grade, including both H16 diagonals.
                x, y = np.meshgrid(np.linspace(-125.75, 125.75, 13), -np.arange(52.25, TRADES[key][-1], 5))
                probes = np.column_stack((x.ravel(), y.ravel(), np.zeros(x.size)))
                pts = world(probes+sill, self.rows[key])
                bed = surface(faces, pts, 100)
                self.assertTrue(np.isfinite(bed).all(), (key, kind))
                self.assertTrue((landscape(self.height, pts) < bed).all(), (key, kind))
                level = bed.reshape(x.shape)
                for step in (level[0]-point[2], np.diff(level, axis=0), np.diff(level, axis=1)):
                    self.assertLessEqual(abs(step).max(), 18, (key, kind))

    def test_cartway_bends_and_overhanging_signs(self):
        lane = next(r for r in self.city['Links'] if r['id'] == 'LNK_D2_NorthBorderCartway')
        self.assertEqual((lane['widthCm'], lane['heightCm']), (380, 280))
        # The kerb follows a spline. Inspect the straight mapped route as
        # well, including the last half centimetre on the outside of a bend.
        offsets = np.r_[-190., -189.5, np.arange(-189., 190., 7.), 189.5, 190.]
        road = dict(triangles(mesh('SM_Street_D2_Connections')))
        for i in range(2, 6):
            a, b = np.asarray(lane['pointsCm'][i:i+2], dtype=float)
            d = b-a
            length = np.linalg.norm(d[:2])
            forward = d[:2]/length
            left = forward[::-1]*(-1, 1)
            u, v = np.meshgrid(np.linspace(0, length, int(np.ceil(length/4))+1), offsets)
            pts = a+u.reshape(-1, 1)*d/length
            pts[:, :2] += v.reshape(-1, 1)*left
            for kind, faces in road.items():
                stones = surface(faces, pts, 65)
                self.assertTrue(np.isfinite(stones[abs(v.ravel()) <= 100]).all(), (i, kind))
                for ground in landscape(self.height, pts):
                    level = np.maximum(ground, stones).reshape(v.shape)
                    for axis in (0, 1):
                        self.assertLessEqual(abs(np.diff(level, axis=axis)).max(), 18, (i, kind))
            for key in TRADES:
                sign = self.rows[key+'_Sign']
                for kind, faces in triangles(mesh(sign['variant'])):
                    tri = world(faces, sign)-a
                    x = tri[:, :, :2] @ forward
                    y = tri[:, :, :2] @ left
                    z = tri[:, :, 2] - x*d[2]/length
                    self.assertFalse(pierces(np.stack((x, y, z), axis=2),
                                             (0, -190, 0, length, 190, 280)), (key, kind))

    def test_ceramics_return_flight(self):
        for kind, faces in triangles(mesh('SM_Kit_D2_11')):
            # 200 cm measured inside the rail and wall, through both landings.
            x, y = np.meshgrid(np.linspace(-250.75, -50.75, 21), np.arange(183, -224, -1))
            pts = np.column_stack((x.ravel(), y.ravel(), np.clip((178-y.ravel())*360/380, 0, 360)))
            floor = surface(faces, pts, 38)
            self.assertTrue(np.isfinite(floor).all(), kind)
            levels = floor.reshape(x.shape)
            np.testing.assert_allclose(levels[0], 0, atol=.001)
            np.testing.assert_allclose(levels[-1], 360, atol=.001)
            delta = np.diff(levels, axis=0)
            self.assertGreaterEqual(delta.min(), -.001, kind)
            self.assertLessEqual(delta.max(), 18.001, kind)
            # Invert winding with the reflection. Find the first soffit.
            pts[:, 2] = -floor-401
            ceiling = -surface(faces[:, ::-1]*[1, 1, -1], pts, 400)
            self.assertTrue(np.isfinite(ceiling).all(), kind)
            self.assertGreaterEqual((ceiling-floor).min(), 320, kind)

    def test_door_motion_with_stock_in_place(self):
        variants = self.city['DoorsIndex']['variants']
        for key, door in self.doors.items():
            leaf = mesh(self.rows[door['doorId']]['variant'])
            v = np.vstack([leaf.render_verts_m, *(q for q, _ in leaf.collision_hulls.values())])*100
            stops = doors.mounted_stops(self.lots[key], door, self.city, variants)
            obstacles = []
            for row in self.rows.values():
                if row['ownerId'] != key or row['layer'] == 'Door':
                    continue
                for _, faces in triangles(mesh(row['variant'])):
                    if faces.size:
                        tri = world(faces, relative(row, door))
                        obstacles.append((tri.min(1), tri.max(1)))
            # Test the whole sliding interval or a padded 360-part sweep
            # of *both* hinged leaves, including the rebate behind them.
            bounds = tuple(np.concatenate(parts) for parts in zip(*obstacles))
            clear = doors.sweep(door, variants[door['variant']], bounds, (v.min(0), v.max(0)), stops)
            self.assertGreaterEqual(clear, 160, key)

    def test_furnished_passages(self):
        # 200 cm paths through the main rooms and turns. The woven surfaces
        # sit below +0.54 cm. The 250 cm screen and 280 cm open bays use
        # their own clear heights at the portals.
        zones = {
            'BLD_D2_102': [(-120,-306,3,120,-200,280), (-100,-197,.54,100,99,320),
                           (-96,-30,.54,104,187,320)],
            'BLD_D2_103': [(-120,-527,3,120,-440,280), (-100,-430,.54,100,-246,320),
                           (-98,-416,.54,148,-216,320), (-36,-255,.54,164,351,320),
                           (-250.75,190,.54,164,390,320), (-250.75,-415,360,157,-215,680),
                           (-35,-396,360,165,189,680), (-30,187,360,130,269,610),
                           (-53,253,360,147,442,680)],
            'BLD_D2_104': [(-100,-270,3,100,-170,280), (-100,-166,0,100,144,320)],
        }
        for row in self.rows.values():
            key = row['ownerId']
            if key not in zones or row['layer'] == 'Door':
                continue
            for kind, faces in triangles(mesh(row['variant'])):
                if not faces.size:
                    continue
                tri = world(faces, relative(row, self.rows[key]))
                for area in zones[key]:
                    self.assertFalse(pierces(tri, area), (row['id'], kind, area))

    def test_rain_outside_dry_rooms_and_grid_capacity(self):
        # Mirror the inclusive 8 m cell span in FMurimShelterGrid.
        cells = np.zeros((72, 64), dtype=int)
        for cover in self.city['Cover']:
            x, y, z, u, v, roof = cover['boxCm']
            self.assertTrue(x < u and y < v and z < roof <= 6000, cover['id'])
            if u < -26400 or x > 24800 or v < -28800 or y > 28800:
                continue
            x0, x1 = np.clip((np.array([x, u])+26400)//800, 0, 63).astype(int)
            y0, y1 = np.clip((np.array([y, v])+28800)//800, 0, 71).astype(int)
            cells[y0:y1+1, x0:x1+1] += 1
        self.assertLessEqual(cells.max(), 32)
        city_rows = {k: r for d in range(1, 7) for k, r in placements(d).items()}
        batches = assembly.local_batches(self.city, city_rows, self.catalog)
        self.assertLessEqual(len(batches), 48)
        self.assertTrue(all(0 < len(batch) <= 64 for batch in batches.values()))
        for key in TRADES:
            box, = (r['boxCm'] for r in self.city['Cover'] if r['ownerId'] == key)
            host = self.rows[key]
            sill = self.catalog[host['variant']]['sockets']['Door_01'][1]
            for kind in ('Drip', 'Splash', 'Drain'):
                nearby = []
                for point, half in batches[2, kind]:
                    x, y, _ = sj.local_cm(point, host['locationCm'], host['yawDeg'])
                    if abs(x) < 330 and abs(y-sill) < 140:
                        nearby.append(point)
                        gap = np.maximum(np.subtract(box[:3], point), np.subtract(point, box[3:]))-half
                        self.assertGreater(gap.max(), 0, (key, kind))
                if kind != 'Drain':
                    self.assertEqual(len(nearby), 1, (key, kind))

    def test_stays_terminate_in_the_finial_and_post(self):
        ends = {'LNK_D2_NorthBorderCartway_Arc_3_0_Left': ('BLD_D2_104', 'RoofTileWrap'),
                'LNK_D2_NorthBorderCartway_Arc_6_0_Left': ('BLD_D2_103', 'TimberWrap')}
        ties = assembly.garland_ties(self.city, self.rows, self.catalog, self.height*1.28+32768)
        found = {t['id']: t for t in ties if t['id'] in ends}
        self.assertEqual(set(found), set(ends))
        for key, (owner, finish) in ends.items():
            tie = found[key]
            self.assertIsNone(tie['foot'])
            host = self.rows[owner]
            a, b = [np.array(sj.local_cm(tie[k], host['locationCm'], host['yawDeg'])) for k in ('end', 'anchor')]
            fbx = mesh(host['variant'])
            # First ray hit must be on the right material, just inside
            # the bearing. A cord through the roof hits much earlier.
            p, q, r = (np.asarray(fbx.render_verts_m)[np.asarray(fbx.render_polys)]*100).transpose(1, 0, 2)
            direction = (b-a)/np.linalg.norm(b-a)
            e, f, s = q-p, r-p, a-p
            h, n = np.cross(direction, f), np.cross(s, e)
            det = (h*e).sum(1)
            active = abs(det) > 1e-8
            divisor = np.where(active, det, 1)
            u, v, distance = (s*h).sum(1)/divisor, (n@direction)/divisor, (n*f).sum(1)/divisor
            hit = active & (u >= 0) & (v >= 0) & (u+v <= 1) & (distance > 0)
            self.assertTrue(hit.any(), key)
            first = np.argmin(np.where(hit, distance, np.inf))
            self.assertEqual(fbx.material_names[fbx.poly_material_indices[first]], finish)
            bite = np.linalg.norm(b-a)-distance[first]
            self.assertGreaterEqual(bite, 1.38, key)
            self.assertLessEqual(bite, 6, key)


if __name__ == '__main__':
    unittest.main()
