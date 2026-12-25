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
from tools.city.shuangjin_census import EXPECTED, MINIMUM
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
        original = {f'SM_Kit_D{d}_{n:02d}' for d in (1, 2, 3) for n in range(1, 11)}
        rim = {f'SM_Kit_D3_{n}' for n in range(11, 14)}
        new_kits = {'SM_Kit_D2_11', 'SM_Kit_D2_12', 'SM_Kit_D2_13'}
        yard = {f'SM_Kit_D1_{n}' for n in range(14, 19)}
        self.assertEqual(set(self.kits), original | rim | new_kits | yard)
        self.assertEqual(len(self.kits.keys()-new_kits-yard-rim), 30)
        self.assertEqual(len(self.kits.keys()-yard-rim), 33)
        self.assertEqual(len(self.kits), 41)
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
        # Includes the seven working doors and six bays in the D3 infill, plus
        # the D3 east rim, D2 cartway, and D1 shipyard cohorts.
        added = {'BLD_D2_104_Door_01', 'BLD_D2_103_UpperDoor_01'}
        yard_doors = {'BLD_D1_068_UpperDoor_01', 'BLD_D1_069_Door_01'}
        rim_doors = {d for d in checked if d.startswith(tuple(sj.RIM_FITTINGS))}
        rim_bays = {lot['id'] for lot in self.lots.values() if lot['apertureKind'] == 'OpenStorefront'
                    and lot['id'] in sj.RIM_FITTINGS}
        wharf_doors = {d for d in checked if d.startswith(tuple(sj.WHARF_LOTS))}
        wharf_bays = {k for k in sj.WHARF_LOTS if self.lots[k]['apertureKind'] == 'OpenStorefront'}
        self.assertEqual((len(wharf_doors), len(wharf_bays)), (44, 51))
        earlier = {lot['id'] for lot in self.lots.values() if lot['apertureKind'] == 'OpenStorefront'
                   and lot['id'] not in sj.SHIPYARD_LOTS and lot['id'] not in sj.RIM_FITTINGS
                   and lot['id'] not in sj.WHARF_LOTS}
        original_bays = earlier - {'BLD_D2_102', 'BLD_D2_103'}
        prior = checked - wharf_doors - rim_doors
        self.assertEqual((len(prior-added-yard_doors), len(original_bays)), (219, 108))
        self.assertEqual((len(prior-yard_doors), len(earlier)), (221, 110))
        self.assertEqual((len(prior), bays-len(wharf_bays)-len(rim_bays)), (223, 114))
        for kind, actual in (('Doors', len(checked)), ('Fronts', bays)):
            self.assertGreaterEqual(actual, sum(MINIMUM[kind][:3]))
            self.assertEqual(actual, sum(EXPECTED[kind][:3]))

    def test_low_workshop_stone_clears_the_wall_sole(self):
        """One backing plane behind the dressed stone on both flanks and the rear."""
        for stem in ('SM_Kit_D1_01', 'SM_Kit_D1_02', 'SM_Kit_D2_02'):
            mesh = self.kits[stem]
            vertices = np.asarray(mesh.render_verts_m)*100
            faces = vertices[np.asarray(mesh.render_polys)]
            width, depth = next(r['footprintCm'][2] for r in self.modular if r['design']==stem)
            for axis, sign in ((0,1), (0,-1), (1,1)):
                with self.subTest(stem=stem, axis=axis, sign=sign):
                    along, out = (width,depth) if axis else (depth,width)
                    # Turn the outside of the wall up for a depth measurement.
                    t = faces[:,:,[1-axis,2,axis]] * [1,1,sign]
                    if (sign < 0) ^ bool(axis):
                        t = t[:,::-1]
                    lo, hi = t.min(1), t.max(1)
                    near = (hi[:,2]>out-4) & (lo[:,1]<12) & (hi[:,1]>0)
                    long = (lo[:,0]<-along+11) & (hi[:,0]>along-11)
                    # Both triangles of the old pan used to coincide with the sole.
                    self.assertEqual(np.count_nonzero(near & long & (abs(lo[:,2]-out+.5)<.01)), 2)
                    xy = np.mgrid[-along+11:along-11:3, .5:12:2].reshape(2,-1).T
                    probes = np.column_stack((xy, np.full(len(xy), out)))
                    face = surface(t[near], probes, 8)
                    self.assertTrue(np.all((face >= out-.52) & (face < out+4)))
                    self.assertGreater(np.mean(face > out+.1), .9)

    def test_grain_shop_step_at_north_bank(self):
        """Measure the drop from the actual bank edge instead of the road centre."""
        shop = self.lots['BLD_D2_041']
        street = self.mesh('SM_Street_D2_Connections')
        sill = street.sockets_cm['SOCKET_SM_Street_D2_Connections_Sill_'+shop['id']]
        distance = np.arange(.5, 161)
        for kind, faces in triangles(street):
            for offset in (-120, -80, 0, 80, 120):
                with self.subTest(kind=kind, offset=offset):
                    probes = np.array([sj.transform_cm((offset,-u,0),sill,shop['yawDeg'])
                                       for u in distance])
                    top = np.maximum(surface(faces, probes, 45), landscape(self.ground, probes).max(0))
                    self.assertLessEqual(abs(np.diff(top)).max(), 18)
                    self.assertAlmostEqual(top[0], sill[2], delta=1)
                    np.testing.assert_allclose(top[17:43], sill[2]+15, atol=.02, rtol=0)
                    self.assertGreater(top[-1], sill[2]+20)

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
