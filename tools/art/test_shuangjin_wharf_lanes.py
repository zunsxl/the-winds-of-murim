"""Walk the D1 shop streets on the exported mesh and its simple collision (cm)."""
from itertools import pairwise
import math
from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / path) for path in ('tools/art', 'tools/dcc', 'tools/ue_import', 'quality-gates')]

import assemble_shuangjin as assembly
from build_shuangjin_scenes import terrain
from lint_art import connection_errors
from regions.shuangjin.d1.wharf_lanes import APRONS
from regions.shuangjin.d1.wharf_rigging import WHARF_CLEATS, WHARF_RIDGE_STAYS
import shuangjin_common as sj
from shuangjin_street_levels import WEST_RIBBONS
from test_shuangjin_cartway import pierces
from test_shuangjin_floors import triangles
from test_shuangjin_keel_lane import STREET
from test_shuangjin_sites import catalog, feet, landscape, mesh, placements, surface, world


def center_distance(sill, link):
    """The den and the quay use fitted stone returns inside the coarse route line."""
    path = WEST_RIBBONS.get(link['id'], link['pointsCm'])
    best = math.inf
    for a, b in pairwise(np.array(path)[:, :2]):
        along = b-a
        t = np.clip((sill[:2]-a) @ along / (along @ along), 0, 1)
        best = min(best, np.linalg.norm(sill[:2]-a-t*along))
    return best


class WharfLanes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.city = sj.load_layout()
        cls.rows = placements(1)
        cls.height = terrain()
        cls.links = {r['id']: r for r in cls.city['Links']}
        cls.shops = {r['id']: r for r in cls.city['Lots'] if r['id'] in sj.WHARF_LOTS}
        cls.road = {}
        for kind, faces in triangles(mesh(STREET)):
            cls.road[kind] = (faces, faces[:, :, :2].min(1), faces[:, :, :2].max(1))

    def samples(self, points, reach):
        low = points[:, :2].min(0)-.01
        high = points[:, :2].max(0)+.01
        for kind, (faces, lo, hi) in self.road.items():
            mask = ((lo <= high) & (hi >= low)).all(1)
            yield kind, surface(faces[mask], points, reach)

    def walk(self, name, points, shape):
        soil = landscape(self.height, points).max(0)
        skins = []
        for kind, grade in self.samples(points, 65):
            with self.subTest(run=name, surface=kind):
                self.assertTrue(np.isfinite(grade).all())
                self.assertLess(float((soil-grade).max()), 0)
                for axis in (0, 1):
                    self.assertLessEqual(abs(np.diff(grade.reshape(shape), axis=axis)).max(), 18.001)
                skins.append(grade)
        if len(skins) == 2:
            self.assertLessEqual(abs(skins[0]-skins[1]).max(), 2.1, name)

    def test_every_entrance_meets_its_lane(self):
        self.assertEqual(set(self.shops), {f'BLD_D1_{i:03}' for i in range(71, 139)})
        self.assertEqual(set(APRONS), set(range(71, 139)))
        targets = {'Sill_'+k: world((0, lot['footprintCm'][0][1], 0), self.rows[k])
                   for k, lot in self.shops.items()}
        self.assertEqual(connection_errors(mesh(STREET), STREET, targets, 1), [])
        for key, lot in self.shops.items():
            index = int(key[-3:])
            name = lot['design']
            local = mesh(name).sockets_cm['SOCKET_'+name+'_Door_01']
            point = world(local, self.rows[key])
            socket = mesh(STREET).sockets_cm['SOCKET_'+STREET+'_Sill_'+key]
            np.testing.assert_allclose(socket, point, atol=.01, rtol=0)
            run = APRONS[index][0]
            distance = center_distance(point, self.links[lot['streetLinkId']])
            # These two face a turning fan beyond the end of the mapped line.
            end = run+55 if index in (76, 138) else max(run+20, round(distance)+15)
            half = 109 if index == 75 else 129
            y = np.linspace(.3, end, math.ceil(end/5)+1)
            y, x = np.meshgrid(y, np.linspace(-half, half, 21), indexing='ij')
            probes = np.column_stack((x.ravel(), -y.ravel(), np.zeros(x.size)))
            self.walk(key, world(probes+local, self.rows[key]), x.shape)

    def test_full_width_through_turns_and_crossings(self):
        self.assertEqual(len(sj.WHARF_ROADS), 5)
        for name in sorted(sj.WHARF_ROADS):
            row = self.links[name]
            width = row['widthCm']
            self.assertGreaterEqual(width, 276)
            for i, (a, b) in enumerate(pairwise(np.array(row['pointsCm']))):
                length = np.linalg.norm((b-a)[:2])
                across = (b-a)[[1, 0, 2]]*[-1, 1, 0]/length
                t, v = np.meshgrid(np.linspace(0, 1, math.ceil(length/8)+1),
                                   np.linspace(.5-width/2, width/2-.5, math.ceil(width/10)+1))
                pts = a + t.reshape(-1, 1)*(b-a) + v.reshape(-1, 1)*across
                self.walk((name, i), pts, t.shape)

    def test_cart_clearance_under_shopfronts_and_cords(self):
        runs = []
        for key in sj.WHARF_ROADS:
            for a, b in pairwise(np.array(self.links[key]['pointsCm'])):
                length = np.linalg.norm((b-a)[:2])
                runs.append((key, a, b, length, (b-a)[:2]/length))
        for row in self.rows.values():
            if row['spaceId'] or (row['ownerId'] not in sj.WHARF_LOTS | sj.WHARF_ROADS
                                  and row['id'] not in self.shops):
                continue
            for kind, faces in triangles(mesh(row['variant'])):
                if not faces.size:
                    continue
                posed = world(faces, row)
                low, high = posed.min((0, 1)), posed.max((0, 1))
                for key, a, b, length, axis in runs:
                    if (low[:2] > np.maximum(a, b)[:2]+100).any() or (high[:2] < np.minimum(a, b)[:2]-100).any():
                        continue
                    local = posed-a
                    along = local[:, :, :2] @ axis
                    cross = local[:, :, :2] @ [-axis[1], axis[0]]
                    z = local[:, :, 2]-along*(b[2]-a[2])/length
                    self.assertFalse(pierces(np.stack((along, cross, z), axis=2),
                                             (0, -100, -1, length, 100, 320)), (key, row['id'], kind))

    def test_original_stock_still_bears_on_the_new_grade(self):
        for row in self.rows.values():
            if (not row['id'].startswith(('STL_D1_', 'SCN_D1_', 'Shipyard_'))
                    or row['spaceId'] or row['supportId'] not in ('Ground', 'Street_D1')):
                continue
            points = feet(row)
            height = landscape(self.height, points).max(0)
            for _, z in self.samples(points, 200):
                height = np.maximum(height, z)
            self.assertLessEqual(abs(points[:, 2]-height).max(), 1, row['id'])

    def test_lashings_stop_at_the_outer_beam_or_finial(self):
        ties = {t['id']: t for t in assembly.garland_ties(self.city, self.rows, catalog(), self.height*1.28+32768)}
        self.assertEqual(len(WHARF_CLEATS), 66)
        self.assertEqual(len(WHARF_RIDGE_STAYS), 26)
        self.assertEqual({k for k,t in ties.items() if k.startswith('LNK_D1_') and not t['foot']},
                         set(WHARF_CLEATS))
        for key, (host, _) in WHARF_CLEATS.items():
            self.assertIsNone(ties[key]['foot'], key)
            row = self.rows[host]
            a, b = [np.array(sj.local_cm(ties[key][side], row['locationCm'], row['yawDeg']))
                    for side in ('end', 'anchor')]
            asset = mesh(row['variant'])
            p, q, r = (np.asarray(asset.render_verts_m)[np.asarray(asset.render_polys)]*100).transpose(1, 0, 2)
            reach = np.linalg.norm(b-a)
            direction = (b-a)/reach
            e, f, s = q-p, r-p, a-p
            h, n = np.cross(direction, f), np.cross(s, e)
            det = np.einsum('ij,ij->i', e, h)
            inv = np.divide(1, det, out=np.zeros_like(det), where=abs(det) > 1e-9)
            u = np.einsum('ij,ij->i', s, h)*inv
            v = (n@direction)*inv
            t = np.einsum('ij,ij->i', f, n)*inv
            t[(t <= 0) | (u < 0) | (v < 0) | (u+v > 1)] = np.inf
            i = np.argmin(t)
            surface_name = asset.material_names[asset.poly_material_indices[i]]
            expected = ('RoofTileWrap',) if key in WHARF_RIDGE_STAYS else ('TimberWrap', 'TimberWrapDry')
            self.assertLessEqual(reach, 550 if key in WHARF_RIDGE_STAYS else 375, key)
            members = list(assembly.rig_members([ties[key]]))
            if b[2] < a[2]:
                self.assertEqual([m[1] for m in members], ['Timber', 'Band', 'Band', 'Band'], key)
                self.assertAlmostEqual(math.dist(*members[0][2:4]), reach+5, places=4)
            else:
                self.assertEqual([m[1] for m in members], ['Cord'], key)
            self.assertIn(surface_name, expected, key)
            self.assertTrue(0 < reach-t[i] < 5, key)


if __name__ == '__main__':
    unittest.main()
