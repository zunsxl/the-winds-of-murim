"""Physical connections from the five Keel Lane lots to the bridge."""

from itertools import pairwise
import math
from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/path) for path in ('tools/art', 'tools/dcc', 'tools/ue_import', 'quality-gates')]
import assemble_shuangjin as assembly
from build_shuangjin_scenes import terrain
from lint_art import connection_errors
import shuangjin_common as sj
from test_shuangjin_cartway import pierces
from test_shuangjin_floors import triangles
from test_shuangjin_sites import landscape, mesh, placements, surface, world


STREET = 'SM_Street_D1_Connections'
BRIDGE = 'LNK_Port_TimberSouthMouth_01'
LINKS = {'LNK_D1_KeelLane': (360, 320), 'LNK_D1_LoftCross': (420, 340)}
YARD = {'BLD_D1_066': 323, 'BLD_D1_067': 353, 'BLD_D1_068': 351,
        'BLD_D1_069': 452, 'BLD_D1_070': 447}


def near(triangles, a, b, pad):
    """Discard geometry outside the XY span of a section."""
    low, high = np.minimum(a, b)[:2]-pad, np.maximum(a, b)[:2]+pad
    return triangles[((triangles.min(1)[:, :2] <= high) & (triangles.max(1)[:, :2] >= low)).all(1)]


class KeelLane(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.city = sj.load_layout()
        cls.catalog = sj.load_catalog()
        cls.rows = placements(1)
        cls.h = terrain()
        cls.lots = {r['id']: r for r in cls.city['Lots'] if r['id'] in YARD}
        cls.paths = {r['id']: r for r in cls.city['Links'] if r['id'] in LINKS}
        cls.road = dict(triangles(mesh(STREET)))

    def assert_route(self, key, pts, shape, bridge=False):
        # Both diagonals can occur at a landscape tile boundary. Check
        # crossfall as well as every longitudinal section.
        ground = landscape(self.h, pts)
        for kind, street in self.road.items():
            tri = near(street, pts.min(0), pts.max(0), 1)
            if bridge:
                deck = self.rows[BRIDGE]
                span = dict(triangles(mesh(deck['variant'])))[kind]
                tri = np.concatenate((tri, world(span, deck)))
            z = surface(tri, pts, 55)
            with self.subTest(route=key, skin=kind):
                self.assertTrue(np.isfinite(z).all())
                self.assertLess((ground-z).max(), 0)
                for axis in (0, 1):
                    self.assertLessEqual(abs(np.diff(z.reshape(shape), axis=axis)).max(), 18.001)

    def test_five_lot_approaches(self):
        street = mesh(STREET)
        self.assertEqual(set(YARD), set(self.lots))
        targets = {'Sill_'+k: world((0, lot['footprintCm'][0][1], 0), self.rows[k])
                   for k, lot in self.lots.items()}
        self.assertEqual(connection_errors(street, STREET, targets, 1), [])
        for key, lot in self.lots.items():
            name = lot['design']
            local = mesh(name).sockets_cm['SOCKET_'+name+'_Door_01']
            point = world(local, self.rows[key])
            np.testing.assert_allclose(street.sockets_cm['SOCKET_'+STREET+'_Sill_'+key], point,
                                       atol=.01, rtol=0)
            # Test the entire joint from the foot of the timber apron
            # to the centre of the street it joins.
            y = np.linspace(.3, YARD[key], math.ceil(YARD[key]/5)+1)
            x, y = np.meshgrid(np.linspace(-129, 129, 27), y)
            probes = np.column_stack((x.ravel(), -y.ravel(), np.zeros(x.size)))
            self.assert_route(key, world(probes+local, self.rows[key]), x.shape)

    def test_full_width_and_bridge_return(self):
        self.assertEqual(set(LINKS), set(self.paths))
        for name, route in self.paths.items():
            self.assertEqual((route['widthCm'], route['heightCm']), LINKS[name])
            half = route['widthCm']/2
            for first, last in pairwise(route['pointsCm']):
                a, b = np.array(first), np.array(last)
                length = np.linalg.norm((b-a)[:2])
                turn = (b-a)[[1, 0, 2]]*[-1, 1, 0]/length
                t, across = np.meshgrid(np.linspace(0, 1, math.ceil(length/10)+1),
                                        np.linspace(.2-half, half-.2, math.ceil(half/4)+1))
                p = a+t.reshape(-1, 1)*(b-a)+across.reshape(-1, 1)*turn
                self.assert_route((name, first), p, t.shape, last[1] == 6550)
        x, y = np.meshgrid(np.linspace(-13327, -13027, 31), np.arange(6110., 6621., 2.))
        self.assert_route(BRIDGE, np.c_[x.ravel(), y.ravel(), np.full(x.size, 236.)], x.shape, True)

    def test_overhangs_and_shopfronts(self):
        # A 200 cm path on the mapped axis, clear of the hull, sail,
        # cross-street lights and fully dressed fronts. Clip the real faces
        # in the inclined frame of each graded run.
        checks = []
        for key, route in self.paths.items():
            for a, b in pairwise(route['pointsCm']):
                checks.append((key, np.array(a), np.array(b), LINKS[key][1]))
        items = list(YARD) + ['Slipway_Sail', 'Slipway_Skiff']
        for row in self.rows.values():
            if row['ownerId'] not in items and row['ownerId'] not in LINKS and row['id'] not in items:
                continue
            for kind, faces in triangles(mesh(row['variant'])):
                if not faces.size:
                    continue
                tri = world(faces, row)
                for key, a, b, height in checks:
                    local = near(tri, a, b, 101)-a
                    if not len(local):
                        continue
                    length = np.linalg.norm((b-a)[:2])
                    ux, uy = (b-a)[:2]/length
                    along = local[:, :, :2] @ [ux, uy]
                    across = local[:, :, :2] @ [-uy, ux]
                    z = local[:, :, 2]-along*(b[2]-a[2])/length
                    self.assertFalse(pierces(np.stack((along, across, z), axis=2),
                                             (0, -100, -1, length, 100, height)),
                                     (row['id'], key, kind))

    def test_freight_bearings(self):
        for key in ('Slipway_Skiff', 'Slipway_Sail'):
            row = self.rows[key]
            self.assertEqual(row['supportId'], 'Street_D1')
            for kind, faces in triangles(mesh(row['variant'])):
                pts = faces.reshape(-1, 3)
                low = pts[:, 2].min()
                self.assertAlmostEqual(low, 0, delta=.01)
                feet = world(np.unique(pts[pts[:, 2] <= low+.01], axis=0), row)
                self.assertGreaterEqual(len(feet), 4)
                landing = surface(self.road[kind], feet, 20)
                np.testing.assert_allclose(landing, feet[:, 2], atol=1, rtol=0, err_msg=key+' '+kind)
                if key == 'Slipway_Skiff':
                    # A raised peg can sit between the four corners of a
                    # sleeper. Check the full underside in skiff space.
                    boards = near(self.road[kind], feet.min(0), feet.max(0), 2)
                    local = boards-row['locationCm']
                    yaw = math.radians(row['yawDeg'])
                    c, s = math.cos(yaw), math.sin(yaw)
                    local = local @ np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
                    for x in (-153, 0, 153):
                        self.assertFalse(pierces(local, (x-14.5, -123, .01, x+14.5, 123, 10)),
                                         (kind, x))

    def test_warehouse_party_walls(self):
        # View across the street from the ropemaker and the sail loft.
        # At the plinth and floor belt the original lime, timber and stone
        # all finished on the same plane. Trace rays through both storeys,
        # counting the nearest face but ignoring concealed construction.
        for key in ('BLD_D1_062', 'BLD_D1_063'):
            lot = next(row for row in self.city['Lots'] if row['id'] == key)
            width, depth = lot['footprintCm'][2]
            fbx = mesh(lot['design'])
            faces = np.asarray(fbx.render_verts_m)[np.asarray(fbx.render_polys)]*100
            # Offset the grid from the shared diagonals of the courses.
            samples = np.arange(-depth+20.37, depth-19, 11.13)[:, None]
            for side in (-1, 1):
                inset = width - faces[:, :, 0]*side
                take = (inset.max(1) <= 20.001) & (np.ptp(inset, axis=1) < .0001)
                a, b, c = faces[take, :, 1:].transpose(1, 0, 2)
                u, v = (b-a).T, (c-a).T
                area = u[0]*v[1] - u[1]*v[0]
                dist = inset[take, 0]
                for z in (17, 36, 116, 193, 270, 338, 352, 361, 385, 401, 520, 610, 703):
                    with self.subTest(building=key, side=side, height=z):
                        dy, dz = samples-a[:, 0], z+.271-a[:, 1]
                        # Signed barycentric numerators. Work in the same
                        # direction on the two opposing exterior faces.
                        front = area*side > .00001
                        i = (dy*v[1] - dz*v[0])*side
                        j = (dz*u[0] - dy*u[1])*side
                        hit = front & (i >= 0) & (j >= 0) & (i+j <= area*side)
                        visible = np.where(hit, dist, np.inf).min(1)
                        self.assertTrue(np.isfinite(visible).all())
                        # The existing shop returns include a 1.5 cm post
                        # foot just inside the first 90 cm of the apron.
                        limit = np.where(samples[:, 0] < 90-depth, -1.501, -.001)
                        self.assertTrue((visible >= limit).all())
                        same = hit & (dist <= visible[:, None]+.001)
                        self.assertEqual(same.sum(1).max(), 1)

    def test_new_stays_and_market_return(self):
        # The lashings land on exposed work. Starting over the roof
        # and hitting tile en route to a wall is a failed attachment.
        targets = {
            'LNK_D1_CenterMarketLane_Arc_0_0_Right': ('BLD_D1_003', 'TimberWrap'),
            'LNK_D1_WharfQuaySouth_Arc_2_0_Right': ('BLD_D1_050', 'TimberWrap'),
            'LNK_D1_KeelLane_Arc_0_0_Right': ('BLD_D1_066', 'TimberWrap'),
            'LNK_D1_LoftCross_Arc_0_0_Left': ('BLD_D1_131', 'TimberWrap'),
            'LNK_D1_LoftCross_Arc_1_0_Left': ('BLD_D1_068', 'TimberWrap'),
            'LNK_D1_LoftCross_Arc_1_0_Right': ('BLD_D1_069', 'TimberWrap'),
            'LNK_D1_CenterMarketLane_Arc_1_1_Left': ('BLD_D1_006', 'RoofTileWrap'),
            'LNK_D1_CenterMarketLane_Arc_1_1_Right': ('BLD_D1_070', 'RoofTileWrap'),
        }
        ties = {s['id']: s for s in assembly.garland_ties(self.city, self.rows, self.catalog, self.h*1.28+32768)}
        ends = [s for k, s in ties.items() if k.startswith(tuple(name+'_Arc_' for name in LINKS))]
        self.assertEqual(len(ends), 10)
        # The new shipwright's eave takes the former western corner mast.
        self.assertEqual(sum(s['foot'] is not None for s in ends), 6)
        for key, (owner, finish) in targets.items():
            stay = ties[key]
            self.assertIsNone(stay['foot'])
            host = self.rows[owner]
            a, b = [np.asarray(sj.local_cm(stay[k], host['locationCm'], host['yawDeg'])) for k in ('end','anchor')]
            asset = mesh(host['variant'])
            p, q, r = (np.asarray(asset.render_verts_m)[np.asarray(asset.render_polys)]*100).transpose(1, 0, 2)
            direction = (b-a)/np.linalg.norm(b-a)
            e, f, s = q-p, r-p, a-p
            h, n = np.cross(direction, f), np.cross(s, e)
            det = np.einsum('ij,ij->i', e, h)
            inv = np.divide(1, det, out=np.zeros_like(det), where=abs(det) > 1e-9)
            u = np.einsum('ij,ij->i', s, h)*inv
            v = (n@direction)*inv
            t = np.einsum('ij,ij->i', f, n)*inv
            t[(t <= 0) | (u < 0) | (v < 0) | (u+v > 1)] = np.inf
            i = np.argmin(t)
            self.assertEqual(asset.material_names[asset.poly_material_indices[i]], finish, key)
            self.assertTrue(0 < np.linalg.norm(b-a)-t[i] < 10, key)


if __name__ == '__main__':
    unittest.main()
