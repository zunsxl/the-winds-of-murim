"""T-TOOL-31. Refit D6 against production reservations, without publishing city pages."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'tools' / folder) for folder in ('dcc', 'art', 'ue_import')]

import build_shuangjin_interiors as interiors
import build_shuangjin_scenes as scenes
import import_shuangjin_assets as assembly
import regions.shuangjin as hooks
from regions.shuangjin.d6 import FROZEN_D6_FBXS, PROTECTED_D6_IDS, subzone_a as zone
import shuangjin_common as sj
from test_shuangjin_d5_a import _bvh_tris_intersect
from test_shuangjin_sites import closed_shell, feet, landscape, mesh, surface, triangles, world

PREVIEWS = ROOT / 'Saved/Previews/ARCH-018'
FROZEN = {
    'SM_Conn_MasonryRetain_06': '6776b787b50a89143c48d1e2d1c849d14a389cff14e14dc73ec338cc0982c43d',
    'SM_Conn_Paifang_06': 'b69d4c08017c1e5d54979e1597ff9416a72c53f1c1c1f5c2d4ce5a91e7f50f30',
    'SM_Landmark_HarborShrine_Ext': 'a8ebe8927259a4aa1d1d5523132fc8d6d91f63b1cce09c68b327fc5a74cb674d',
    'SM_Landmark_HarborShrine_Int': 'a7bb8007b303397c0ada278ff7003f51a8da311133c8251f74463cab93133af0',
    'SM_Landmark_SignalTower_Ext': '46048ae215139a10c29482dc7a11e15eb08f21e73507ae0d4c55b320ef63af35',
    'SM_Landmark_SignalTower_Int': '795a031db4d656a81ba72510ca124a1f74eeeeae48d11d514f08121077cfc673',
}


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def district(layout, catalog, heights):
    lots, links, parts = ({r['id']: r for r in layout[group]}
                         for group in ('Lots', 'Links', 'Connectives'))
    rules = hooks.collect_stall_and_scene_specs(layout, heights)
    context = catalog, lots, links, parts, layout['DistrictById'], heights, rules
    reserved = scenes.reservations(layout, catalog)
    rows = [scenes.resolve(seed, context, reserved) for group in ('Stalls', 'Scenes')
            for seed in layout[group] if layout['DistrictById'][seed['id']] == 6]
    stocks = {key+'_Stock' for group in ('stalls', 'scenes') for key in rules[group]}
    scenes.back_stock(rows, links, reserved, catalog, heights, rules, rules['ground_bearings'], stocks)
    return {row['id']: row for row in rows}


def place(layout, catalog, pitches):
    plan = assembly.Plan(layout, catalog)
    plan.infrastructure()
    plan.shrine_approach()
    for key, row in pitches.items():
        for i in row['items'] + row.get('backStock', []):
            stock = 'locationCm' in i
            plan.add(6, i['id'], key, i['variant'], i.get('locationCm', row['centerCm']),
                     row['workYawDeg'] if stock else row['yawDeg'], i.get('offsetCm', (0, 0, 0)),
                     i['yawDeg'], i['supportId'], i['layer'])
    zone.build_site_items(plan)
    return plan



class PilgrimMarket(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layout = sj.load_layout()
        cls.catalog = sj.load_catalog()
        cls.heights = scenes.terrain()
        cls.pitches = district(cls.layout, cls.catalog, cls.heights)
        cls.plan = place(cls.layout, cls.catalog, cls.pitches)
        cls.specs = zone.build_stall_and_scene_specs(cls.layout)
        cls.owned = set(cls.specs['stalls']) | set(cls.specs['scenes'])
        cls.props = [r for r in cls.plan.districts[6]
                     if r['ownerId'] in cls.owned or r['id'].startswith('Petition')]

    def test_protected_procession(self):
        self.assertEqual(set(FROZEN), FROZEN_D6_FBXS)
        for key, expected in FROZEN.items():
            self.assertEqual(hashlib.sha256((ROOT / self.catalog[key]['mesh']).read_bytes()).hexdigest(),
                             expected, key)
        self.assertTrue(PROTECTED_D6_IDS.isdisjoint(self.owned))
        even = [self.pitches[f'STL_D6_{n:03d}'] for n in range(2, 13, 2)]
        self.assertEqual(digest(even), 'c15011ec5fc7a174d5e8703cfdd12825035ae448a8b23580f9497ba475e00a15')
        approach = [r for k, r in self.plan.rows.items() if k.startswith(('Pilgrim_', 'TideGate_'))]
        self.assertEqual(digest(approach), 'c3780aa5e795f5c9402484efb30c8c07bb347180e38675cd8ecb9b8772b96d84')
        protected = {'HUB_D6_02', 'LNK_D6_ShrineProcession', 'CONN_D6_006', 'CONN_D6_044', 'LM_HarborShrine'}
        route = [r for group in ('Links', 'Connectives', 'Lots') for r in self.layout[group]
                 if r['id'] in protected]
        self.assertEqual(digest(route), '7cddbef3efd0ae53598a5f4ed354f3562a084d3b7227bb599b41848d6e1f6042')

    def test_mesh_shells_clearance_and_hems(self):
        for key in zone.OWNED_CONNECTIVES:
            fbx = mesh(key)
            points = np.asarray(fbx.render_verts_m)*100
            self.assertTrue(closed_shell(np.asarray(fbx.render_polys)))
            self.assertGreater(len(fbx.render_polys), 712)
            self.assertLessEqual(len(fbx.render_polys), 25000)
            np.testing.assert_allclose(np.r_[points.min(0), points.max(0)],
                                       self.catalog[key]['boundsCm'], atol=.001)
            self.assertEqual(fbx.material_names, self.catalog[key]['slots'])
        censer, span = map(mesh, zone.OWNED_CONNECTIVES)
        self.assertIn('JoineryClamp', censer.material_names)
        np.testing.assert_allclose(np.ptp(censer.render_verts_m, axis=0)*100, (62, 62, 137), atol=.001)
        cloth = np.repeat(np.asarray(span.poly_material_indices) == 1, 3)
        red = np.asarray(span.color_layers['WindWeights'])[:, 0]
        self.assertTrue((red[~cloth] == 0).all())
        self.assertEqual(red[cloth].min(), 0)
        self.assertGreater(red[cloth].max(), 0)
        self.assertTrue((np.asarray(span.uv1_per_corner)[cloth, 0] > 0).all())
        for _, faces in triangles(span):
            corridor = faces[np.any(abs(faces[:, :, 1]) <= 270, axis=1)]
            if len(corridor):
                self.assertGreaterEqual(corridor[:, :, 2].min(), 350)

    def test_stock_and_prayer_desks(self):
        self.assertEqual(set(self.specs['stalls']), {f'STL_D6_{n:03d}' for n in (1, 3, 5, 7, 9, 11, 13, 14)})
        self.assertEqual(set(self.specs['scenes']), {'SCN_D6_13', 'SCN_D6_14'})
        self.assertEqual(len({self.pitches[k]['task'] for k in self.owned}), 10)
        for key in self.owned:
            row = self.pitches[key]
            self.assertGreaterEqual(row['walkLaneClearCm'], 200)
            if key in self.specs['stalls']:
                self.assertEqual(row['hubId'], 'HUB_D6_01')
                self.assertEqual(row['items'][0]['variant'], row['design'])
                self.assertTrue(row.get('backStock') or f'WishCart{int(key[-3:])}_Offering' in self.plan.rows)
            else:
                self.assertGreaterEqual(sum(i['supportId'] != 'Ground' for i in row['items']), 5)
                self.assertTrue(any('Document' in i['variant'] for i in row['items']))
        for owner in ('CONN_D6_120', 'CONN_D6_121'):
            variants = {self.catalog[r['variant']]['category'] for r in self.props if r['ownerId'] == owner}
            self.assertTrue({'InteriorLamp', 'Ritual'} <= variants)

    def test_fixture_clearance(self):
        # Reserve both the public road and the full published customer lanes.
        space = scenes.reservations(self.layout, self.catalog)
        for row in self.pitches.values():
            w, d = row['apronCm']
            depth = d + row['walkLaneClearCm']
            yaw = row['workYawDeg']
            center = sj.transform_cm((0, -depth/2, 0), row['workAnchorCm'], yaw)
            space.add(scenes.box(center, w, depth, yaw))
            for item in row.get('backStock', []):
                width, length, _ = self.catalog[item['variant']]['spanCm']
                space.add(scenes.box(item['locationCm'], width, length, yaw+item['yawDeg']))
        for row in self.props:
            if row['id'].startswith('Petition'):
                width, length, _ = self.catalog[row['variant']]['spanCm']
                rect = scenes.box(row['locationCm'], width, length, row['yawDeg'])
                self.assertFalse(space.blocked(rect), row['id'])
                space.add(rect)

    def test_ground_and_counter_bearings(self):
        ground = [r for r in self.props if r['supportId'] in ('Ground', 'Street_D6')]
        rims = [feet(r) for r in ground]
        limits = np.cumsum([0]+list(map(len, rims)))
        points = np.vstack(rims)
        for kind, faces in triangles(mesh('SM_Street_D6_Connections')):
            level = np.maximum(surface(faces, points, 150), landscape(self.heights, points))
            for r, a, b in zip(ground, limits[:-1], limits[1:], strict=True):
                with self.subTest(key=r['id'], surface=kind):
                    self.assertLessEqual(np.max(abs(points[a:b, 2]-level[:, a:b])), 1.)
        for row in self.props:
            if row in ground:
                continue
            parent = self.plan.rows[row['supportId']]
            faces = world(next(triangles(mesh(parent['variant'])))[1], parent)
            rim = feet(row)
            with self.subTest(key=row['id']):
                self.assertLessEqual(np.max(abs(surface(faces, rim, 5)-rim[:, 2])), 1.)

    def test_lifted_bvh(self):
        seen = []
        for row in self.props:
            faces = world(next(triangles(mesh(row['variant'])))[1], row)
            lo, hi = faces.min((0, 1)), faces.max((0, 1))
            for other, low, high, key in seen:
                if np.all(lo < high) and np.all(hi > low):
                    with self.subTest(pair=(key, row['id'])):
                        self.assertFalse(_bvh_tris_intersect(faces + [0, 0, .01], other))
            seen.append((faces, lo, hi, row['id']))


    def test_shoes_and_plinth(self):
        for key in ('CONN_D6_032', 'CONN_D6_054'):
            row = self.plan.rows[key]
            self.assertEqual(row['offsetCm'][:2], [0, 0])
            local = np.asarray(mesh(row['variant']).render_verts_m)*100
            pads = (local[local[:, 1] < -300], local[local[:, 1] > 300]) if key.endswith('032') else (local,)
            for pad in pads:
                p = world(pad[pad[:, 2] < pad[:, 2].min()+.15], row)
                for kind, faces in triangles(mesh('SM_Street_D6_Connections')):
                    level = np.maximum(surface(faces, p, 150), landscape(self.heights, p))
                    self.assertLessEqual(np.max(abs(p[:, 2]-level)), 1., (key, kind))

    def test_rooms(self):
        rooms = zone.build_room_specs(self.layout)
        self.assertEqual(len(rooms), 21)
        counters = set()
        for space in self.layout['Spaces']:
            if space['id'] not in rooms:
                continue
            lot = self.plan.lots[space['buildingId']]
            items = rooms[space['id']](space, lot, self.catalog)
            interiors.validate(items, space, self.catalog, lot)
            if space['hasOpenFrontCounter']:
                ids = {i['id'] for i in items}
                self.assertTrue({'Counter', 'Shelves', 'TradeLamp', 'WorkBench', 'Kettle'} <= ids)
                self.assertTrue(any(i['supportId'] == 'Counter' for i in items))
                self.assertTrue(any(i['variant'] in ('SM_Int_Decor_43', 'SM_Int_Decor_45') for i in items))
                counters.add(lot['id'])
            by_id = {i['id']: dict(i, locationCm=i['offsetCm']) for i in items}
            for item in by_id.values():
                if item['supportId'] == 'Ground' or (not space['hasOpenFrontCounter'] and item['id'] != 'Use'):
                    continue
                parent = by_id[item['supportId']]
                faces = world(next(triangles(mesh(parent['variant'])))[1], parent)
                rim = feet(item)
                self.assertLessEqual(np.max(abs(surface(faces, rim, 5)-rim[:, 2])), 1., item['id'])
        self.assertEqual(counters, {f'BLD_D6_{n:03d}' for n in range(14, 20)})

    def test_cameras_and_beacon(self):
        cameras = zone.get_cycles_cameras()
        locked = cameras['D6_C3_SubZone_A']
        self.assertEqual(locked['locationCm'], (-4800, 17900, 2780))
        self.assertEqual(locked['targetCm'], (-3400, 18800, 2620))
        self.assertAlmostEqual(np.degrees(2*np.arctan(18/locked['lensMm'])), 75, delta=.05)
        self.assertTrue({'approach', 'reverse', 'detail_2_3m', 'threshold', 'plan', 'dusk_1830',
                         'night_2300'} <= {v['role'] for v in cameras.values()})
        camera = cameras['Beacon']
        self.assertEqual(camera['time'], '18:30')
        eye = np.array(camera['locationCm'])
        target = np.array(camera['targetCm'])
        lot = self.plan.lots['LM_HarborShrine']
        deck = self.catalog['SM_Landmark_SignalTower_Ext']['sockets']['LM_BeaconDeck']
        # The lamp occupies +116,+100 on the deck. Aim above the rail at
        # the upper beacon, still within its 260 cm vertical envelope.
        tip = sj.transform_cm(np.add(deck, [116, 100, 200]), lot['centerCm'], lot['yawDeg'])
        np.testing.assert_allclose(target, tip)
        shell = dict(locationCm=lot['centerCm'], yawDeg=lot['yawDeg'])
        obstacles = [dict(shell, variant=k) for k in FROZEN if k.startswith('SM_Landmark')]
        for obj in self.props+obstacles:
            tri = world(next(triangles(mesh(obj['variant'])))[1], obj)
            a, b, c = tri.transpose(1, 0, 2)
            ray = target-eye
            cross = np.cross(ray, c-a)
            den = ((b-a)*cross).sum(1)
            mask = abs(den) > 1e-7
            diff = eye-a[mask]
            q = np.cross(diff, (b-a)[mask])
            u = (diff*cross[mask]).sum(1)/den[mask]
            v = (q @ ray)/den[mask]
            t = ((c-a)[mask]*q).sum(1)/den[mask]
            self.assertFalse(((u >= 0) & (v >= 0) & (u+v <= 1) & (t > 0) & (t < 1)).any(), obj['variant'])

    def test_local_cycles_evidence(self):
        # Preview evidence stays local. A checkout without renders still runs
        # camera geometry and sightline checks.
        if not (PREVIEWS/'cycle_01').exists():
            self.skipTest('No local Cycles evidence in this worktree')
        for i in range(1, 5):
            for camera in zone.get_cycles_cameras():
                path = PREVIEWS/f'cycle_{i:02d}'/f'{camera}.png'
                with path.open('rb') as png:
                    header = png.read(24)
                self.assertEqual(header[:8], b'\x89PNG\r\n\x1a\n')
                self.assertEqual(int.from_bytes(header[16:20], 'big'), 1024)
                self.assertEqual(int.from_bytes(header[20:24], 'big'), 1024)
            self.assertTrue((PREVIEWS/f'cycle_{i:02d}'/'verdict.md').is_file())

    def test_repeat_export(self):
        blender = os.environ.get('BLENDER_BIN')
        if not blender:
            self.skipTest('BLENDER_BIN is unset')
        def hashes():
            return [hashlib.sha256((ROOT/self.catalog[k]['mesh']).read_bytes()).hexdigest()
                    for k in zone.OWNED_CONNECTIVES]
        before = hashes()
        subprocess.run([blender, '-b', '-t', '2', '--factory-startup', '--python-exit-code', '1',
                        '--python', 'tools/dcc/build_shuangjin_connectives.py', '--', '--subzone', 'd6-a'],
                       cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True, check=True, timeout=120)
        self.assertEqual(hashes(), before)
