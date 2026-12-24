"""T-TOOL-16. Reload west foundation geometry and sample the shipped terrain."""
import itertools
import math
from pathlib import Path
import sys
import unittest

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT/'tools/dcc'), str(ROOT/'tools/art')]
import build_shuangjin_doors as doors
import shuangjin_common as sj
from lint_art import inspect_fbx_extended
from test_shuangjin_d2_foundation import h16_diagonals_cm, obb_gap_2d, ray_top_z, world_verts_cm
from test_shuangjin_floors import intersections, triangles
from test_shuangjin_sites import landscape, placements, surface, world
from tools.terrain.test_shuangjin_terrain import check_veranda
from tools.terrain.generate_shuangjin_terrain import V0214_CORRIDORS, WEST_RIBBONS


class WestFoundation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.city = sj.load_layout()
        cls.catalog = sj.load_catalog()
        cls.lots = {r['id']: r for r in cls.city['Lots'] if r['districtId'][:2] in ('D1', 'D2', 'D3')}
        cls.modular = [r for r in cls.lots.values() if r['kind'] == 'Modular']
        cls.kits = {stem: cls.mesh(stem) for stem in sorted({r['design'] for r in cls.modular})}
        with Image.open(ROOT/'Staging/Terrain/T_Shuangjin_H16.png') as im:
            cls.ground = (np.asarray(im, dtype=float)-32768)*100/128

    @classmethod
    def mesh(cls, stem):
        return inspect_fbx_extended(ROOT/cls.catalog[stem]['mesh'])

    def test_all_shoes_bear_on_both_diagonals(self):
        sheds = [r for r in self.lots.values() if r['kind'] == 'OpenAir']
        self.assertEqual({r['id'] for r in sheds},
                         {'OA_D1_01', 'OA_D1_02', 'OA_D1_03', 'OA_D2_01', 'OA_D2_02'})
        for lot in sheds:
            stem = lot['design']
            index = int(stem[-2:])
            mesh = self.mesh(stem)
            verts = np.asarray(mesh.render_verts_m)*100
            bottom = (-270, -225, -170)[index-1]
            np.testing.assert_allclose(mesh.sockets_cm[f'SOCKET_{stem}_Floor'], 0, atol=.1)
            self.assertAlmostEqual(verts[:, 2].min(), bottom, delta=.01)
            for u, v in itertools.product(np.linspace(-268, 268, index+2), (-193, 193)):
                foot = verts[(abs(verts[:, 0]-u)<39) & (abs(verts[:, 1]-v)<39)]
                shoe = foot[abs(foot[:, 2]-bottom)<.01]
                self.assertGreaterEqual(len(shoe), 4)
                for a, b in [(u, v), *shoe[:, :2]]:
                    x, y, z = sj.transform_cm((a, b, bottom), lot['centerCm'], lot['yawDeg'])
                    low, _ = h16_diagonals_cm(self.ground, x, y)
                    self.assertLessEqual(z, low, (lot['id'], x, y, low))
                    if lot['id'] in ('OA_D1_01', 'OA_D1_03'):
                        self.assertGreaterEqual(low-z, 16 if index == 1 else 25)

    def test_veranda_board_and_rain_line(self):
        with Image.open(ROOT/'Staging/Terrain/T_Shuangjin_Mask_InteriorDry.png') as im:
            check_veranda(self, np.asarray(im))

    def assert_disjoint_geometry(self, a, b):
        """Stepped neighbours can share XY eaves. Prove separation in XYZ.

        Iteratively discard triangles outside the other mesh's remaining
        bounds. No surviving candidates proves there is no contact.
        """
        def geometry(lot):
            mesh = self.kits[lot['design']]
            vertices = world_verts_cm(mesh, lot['centerCm'], lot['yawDeg'])
            return vertices[np.asarray(mesh.render_polys)]

        left, right = geometry(a), geometry(b)
        while len(left) and len(right):
            size = len(left)+len(right)
            for _ in range(2):
                low, high = right.min(axis=(0, 1)), right.max(axis=(0, 1))
                left = left[((left.max(axis=1) >= low) & (left.min(axis=1) <= high)).all(axis=1)]
                if not len(left):
                    return
                left, right = right, left
            self.assertLess(len(left)+len(right), size, (a['id'], b['id']))

    def test_rendered_roof_clearances(self):
        bounds = {}
        self.assertEqual(len(self.kits), 30)
        for stem, mesh in self.kits.items():
            points = np.asarray(mesh.render_verts_m)*100
            bounds[stem] = points.min(axis=0), points.max(axis=0)
            self.assertLessEqual(points[:, 2].min(), -24)
            if stem in sj.TIGHT_SIDE_KITS:
                sample = next(l for l in self.modular if l['design'] == stem)
                half = -sample['footprintCm'][0][0]
                self.assertLessEqual(abs(points[:, 0]).max(), half+8.001, stem)
        close = dict(D1=0, D2=0, D3=0)
        for a, b in itertools.combinations(self.modular, 2):
            if math.dist(a['centerCm'][:2], b['centerCm'][:2]) > 2000:
                continue
            def gap(roof):
                args = []
                for lot in (a, b):
                    limits = bounds[lot['design']] if roof else lot['footprintCm'][::2]
                    args.extend((lot['centerCm'], lot['yawDeg'], *limits))
                return obb_gap_2d(*args)
            if gap(False) < 120 and a['districtId'] == b['districtId']:
                close[a['districtId'][:2]] += 1
            if gap(True) <= 0:
                self.assert_disjoint_geometry(a, b)
        for district, count in zip(close, (20, 32, 11)):
            self.assertGreaterEqual(close[district], count, close)

    def test_west_door_sweeps_and_open_bays(self):
        rules = self.city['DoorsIndex']['variants']
        leaves = {}
        for variant in rules:
            (points, _), = self.mesh(f'SM_Door_{variant}_01').collision_hulls.values()
            v = np.asarray(points)*100
            leaves[variant] = v.min(axis=0), v.max(axis=0)
        frames = {k: doors.envelope(self.mesh(k)) for k in self.catalog if k.startswith('SM_Storefront_')}
        checked = set()
        bays = 0
        for stem in sorted({r['design'] for r in self.lots.values() if r['kind'] != 'OpenAir'}):
            parts = [self.kits[stem]] if stem in self.kits else [self.mesh(stem+s) for s in ('_Ext', '_Int')]
            doors.check_treads(parts, stem not in self.kits or self.catalog[stem]['typology'] != '1StoryWork')
            bounds = [np.vstack(group) for group in zip(*(doors.envelope(m) for m in parts))]
            for lot in self.lots.values():
                if lot['design'] != stem:
                    continue
                if lot['apertureKind'] == 'OpenStorefront':
                    sill = parts[0].sockets_cm[f'SOCKET_{stem}_Storefront']
                    frame = frames[lot['storefrontFrame']]
                    lo, hi = [np.vstack((a-sill, b)) for a, b in zip(bounds, frame)]
                    mask = (lo[:, 2] < 279.999) & (hi[:, 2] > .001)
                    doors.assert_clear((lo[mask, :2]+hi[mask, :2])/2, (hi[mask, :2]-lo[mask, :2])/2,
                                       (0, 0), (120, 100), 0)
                    bays += 1
                for leaf in self.city['Doors']:
                    if leaf['buildingId'] != lot['id']:
                        continue
                    pivot = sj.local_cm(leaf['locationCm'], lot['centerCm'], lot['yawDeg'])
                    stops = doors.mounted_stops(lot, leaf, self.city, rules)
                    variant = leaf['variant']
                    width = doors.sweep(leaf, rules[variant], tuple(p-pivot for p in bounds), leaves[variant], stops)
                    self.assertGreaterEqual(width, 160, leaf['doorId'])
                    checked.add(leaf['doorId'])
        # Includes the seven working doors and six bays in the D3 infill.
        self.assertEqual((len(checked), bays), (219, 108))

    def test_wharf_stone_follows_partial_landscape_cells(self):
        """The lower corner can lie outside the street bounds even at a dry quay."""
        street = self.mesh('SM_Street_D1_Connections')
        vertices = np.asarray(street.render_verts_m)*100
        masonry = street.material_names.index('CanalMasonryWrap')
        faces = vertices[np.asarray(street.render_polys)[np.asarray(street.poly_material_indices) == masonry]]
        # Shipyard, water stair, pier, arrival sling, barge landing and the
        # steep uphill return. Sample obliquely across both H16 diagonals.
        cells = [(-16600,-26800), (-16800,-9600), (-17000,-1500),
                 (-16900,500), (-16900,700), (-16900,900), (-16800,1800),
                 (-16700,2400), (-16500,3700), (-14600,13200),
                 (-14400,14100), (-14400,14800)]
        grid = np.mgrid[2:100:4, 3:100:4].reshape(2,-1).T
        probes = []
        for cell in cells:
            xy = grid + cell
            top = landscape(self.ground, xy).max(axis=0) + 2
            strip = np.column_stack((xy, top))[(top >= -40) & (top <= 330)]
            self.assertTrue(np.any(strip[:,2] > 0), cell)
            probes.append(strip)
        probes = np.vstack(probes)
        z = surface(faces, probes, 1)
        np.testing.assert_allclose(z, probes[:,2], atol=.03, rtol=0)

    def test_landing_heads_clear_the_planking(self):
        """Keep the tide stair and outer pier free of masonry up through the deck."""
        street = self.mesh('SM_Street_D1_Connections')
        links = {r['id']: r for r in self.city['Links']}
        for kind, faces in triangles(street):
            lo, hi = faces.min(axis=1), faces.max(axis=1)
            for name, start, stop, half in (('Landing_02', -131, -1, 162),
                                             ('FreightPier_04', -180, -48, 246)):
                x,y,z = links['LNK_Port_'+name]['pointsCm'][0]
                window = ((hi[:,0] >= x+start) & (lo[:,0] <= x+stop) &
                          (hi[:,1] >= y-half) & (lo[:,1] <= y+half))
                xy = np.mgrid[start:stop+1:3,-half:half+1:6].reshape(2,-1).T + (x,y)
                probes = np.column_stack((xy,np.full(len(xy),z)))
                with self.subTest(kind=kind, name=name):
                    self.assertLessEqual(surface(faces[window], probes, 40).max(), z-1.99)
                    self.assertLess(landscape(self.ground, xy).max(), z-.55)

            # Check across the clear width of the new sill and the flags
            # behind it. Allow for the dressed joints on the visible course.
            x,y,z = links['LNK_Port_FreightPier_04']['pointsCm'][0]
            window = ((hi[:,0] >= x-47) & (lo[:,0] <= x+220) &
                      (hi[:,1] >= y-250) & (lo[:,1] <= y+250))
            for start, stop, level in ((-45, 4, z+8), (7, 219, z+10)):
                xy = np.mgrid[start:stop:5,-246:247:6].reshape(2,-1).T + (x,y)
                probes = np.column_stack((xy,np.full(len(xy),level)))
                top = np.concatenate([surface(faces[window], s, 40) for s in np.array_split(probes,12)])
                np.testing.assert_allclose(top, level, atol=1.84 if kind=='visible' else .05, rtol=0)
                self.assertTrue(np.all(top > landscape(self.ground, xy)))
            # A flush sill z-fights with the vertical rubbing strip below
            # the post. Check the lip on the boat side of both strips.
            half = self.catalog[links['LNK_Port_FreightPier_04']['design']]['spanCm'][1]/2
            ends = np.array([(x+u, y+s*(half+1), z+8)
                             for s in (-1,1) for u in (-41,-23,-3)])
            np.testing.assert_allclose(surface(faces, ends, 10), z+8, atol=.05, rtol=0)

    def test_west_port_steps_from_street_to_boat(self):
        """Check the assembled surfaces. The stone coping can bury the first risers."""
        rows = placements(1)

        def deployed(key):
            row = rows[key]
            return {kind: world(t.reshape(-1,3), row).reshape(-1,3,3)
                    for kind, t in triangles(self.mesh(row['variant']))}

        street = deployed('Street_D1')
        links = {r['id']: r for r in self.city['Links']}
        # Pier 03 is the protected cargo skid. Pier 04 meets the street directly.
        for name, bank in (('FreightPier_01', 1), ('Landing_01', 2),
                           ('FreightPier_02', 3), ('FreightPier_04', None)):
            key = 'LNK_Port_'+name
            stair = name == 'Landing_01'
            (x,y,z), (end,_,bottom) = links[key]['pointsCm']
            parts = [street, deployed(key+'_01')]
            if bank:
                parts.append(deployed(f'LNK_Port_Embankment_01_{bank:02}'))
            distance = np.arange(-239.5, x-end, 1)
            for kind in street:
                faces = []
                for part in parts:
                    t = part[kind]
                    lo, hi = t.min(axis=1), t.max(axis=1)
                    faces.append(t[(hi[:,0] >= end) & (lo[:,0] <= x+240) &
                                   (hi[:,1] >= y-100) & (lo[:,1] <= y+100)])
                faces = np.vstack(faces)
                for offset in (-100, -50, 0, 50, 100):
                    with self.subTest(name=name, kind=kind, offset=offset):
                        probes = np.column_stack((x-distance, np.full(len(distance), y+offset),
                                                  np.full(len(distance), z)))
                        top = np.maximum(surface(faces, probes, 160), landscape(self.ground, probes).max(axis=0))
                        self.assertLessEqual(abs(np.diff(top)).max(), 18)
                        if kind == 'collision':
                            # Start just outside the stone coping on each deck.
                            deck = top[distance > (200 if stair else 300)]
                            self.assertAlmostEqual(deck[0], z, delta=.05)
                            self.assertAlmostEqual(deck[-1], bottom, delta=.05)
                            rises = -np.diff(deck)
                            expected = [100/7]*7 if stair else [10]*2
                            np.testing.assert_allclose(rises[abs(rises) > .1], expected, atol=.05)
                            if stair:
                                np.testing.assert_allclose(deck[-250:], bottom, atol=.05)

    def test_street_floors_grades_and_cross_alleys(self):
        lots = [r for r in self.city['Lots'] if r['kind'] == 'Modular']
        for district in (1, 2, 3):
            mesh = self.mesh(f'SM_Street_D{district}_Connections')
            self.assertLessEqual(len(mesh.render_polys), 280000)
            for kind, faces in triangles(mesh):
                with self.subTest(district=district, kind=kind):
                    self.assertEqual(list(intersections(faces, lots)), [])
                lo, hi = faces.min(axis=1), faces.max(axis=1)
                if district == 2:
                    for key, x, y, z in (('BLD_D2_085', 2450, -9350, 350), ('BLD_D2_095', 3950, 10300, 438)):
                        self.assertEqual(self.lots[key]['centerCm'][2], z)
                        top = ray_top_z(faces, lo, hi, x, y)
                        self.assertIsNotNone(top, key)
                        self.assertLessEqual(abs(top-z), 25, (key, kind))
                    continue
                additions = [r for r in V0214_CORRIDORS if r['district'] == district]
                self.assertEqual(len(additions), 4)
                for link in additions:
                    path = WEST_RIBBONS.get(link['id'], link['pointsCm'])
                    for a, b in itertools.pairwise(np.array(path)):
                        keep = ((hi[:, :2] >= np.minimum(a, b)[:2]-1) &
                                (lo[:, :2] <= np.maximum(a, b)[:2]+1)).all(axis=1)
                        local = faces[keep], lo[keep], hi[keep]
                        samples = np.linspace(a, b, math.ceil(math.dist(a, b)/40)+1)
                        tops = [ray_top_z(*local, x, y, z+80) for x, y, z in samples[1:-1]]
                        with self.subTest(link=link['id'], kind=kind, start=a.tolist()):
                            self.assertNotIn(None, tops)
                            self.assertLessEqual(max(abs(np.diff(tops))), 18)


if __name__ == '__main__':
    unittest.main()
