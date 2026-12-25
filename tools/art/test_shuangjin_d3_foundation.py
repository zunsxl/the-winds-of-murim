"""T-TOOL-35. Reload the D3 street, terrain, shelter and door geometry in project Python."""
import hashlib
import math
from pathlib import Path
import sys
import unittest

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'tools/dcc'), str(ROOT / 'tools/art'), str(ROOT)]
import build_shuangjin_doors as doors
import shuangjin_common as sj
from shuangjin_street_levels import WEST_RIBBONS
from lint_art import inspect_fbx_extended
from test_shuangjin_floors import triangles, intersections
from test_shuangjin_d5_foundation import ray_top_z, h16_diagonals_cm, _load_lfs_blob_at_commit

BASE_COMMIT = 'ad81e48068828a64d378c487437f148b303ef50f'


class CustomsFoundation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.city = sj.load_layout()
        cls.catalog = sj.load_catalog()
        cls.lots = {r['id']: r for r in cls.city['Lots'] if r['districtId'].startswith('D3_')}
        cls.street = inspect_fbx_extended(ROOT / cls.catalog['SM_Street_D3_Connections']['mesh'])
        cls.faces = dict(triangles(cls.street))
        with Image.open(ROOT / 'Staging/Terrain/T_Shuangjin_H16.png') as image:
            cls.h = (np.asarray(image).astype(float) - 32768) / 1.28

    def test_room_clearance(self):
        rooms = [r for r in self.city['Spaces'] if r['buildingId'] in self.lots]
        self.assertGreaterEqual(len(self.lots), 60)
        self.assertGreaterEqual(len(rooms), 122)
        self.assertEqual((len(self.lots), len(rooms)), (65, 130))
        self.assertLessEqual(len(self.faces['visible']), 280000)
        for kind, faces in self.faces.items():
            self.assertFalse(list(intersections(faces, self.lots.values())), kind)
        for room in rooms:
            lot = self.lots[room['buildingId']]
            a, b, z, c, d, _ = room['clearBoxCm']
            for u in np.linspace(a, c, 1 + int(np.ceil((c - a) / 50))):
                for v in np.linspace(b, d, 1 + int(np.ceil((d - b) / 50))):
                    x, y, floor = sj.transform_cm((u, v, z), lot['centerCm'], lot['yawDeg'])
                    self.assertLess(max(h16_diagonals_cm(self.h, x, y)), floor, room['id'])

    def test_zero_floating_slabs(self):
        floating = []
        for name, (hv, _) in self.street.collision_hulls.items():
            arr = np.asarray(hv) * 100.0
            lo, hi = arr.min(0), arr.max(0)
            sx, sy, sz = hi - lo
            if sx >= 80.0 and sy >= 80.0 and 25.0 <= sz <= 350.0:
                pts = (
                    (lo[0], lo[1]), (hi[0], lo[1]), (hi[0], hi[1]), (lo[0], hi[1]),
                    ((lo[0] + hi[0]) / 2.0, (lo[1] + hi[1]) / 2.0),
                )
                h_min = min(h16_diagonals_cm(self.h, px, py)[0] for px, py in pts)
                if lo[2] > h_min + 2.0:
                    floating.append((name, round(lo[2] - h_min, 1)))
        self.assertEqual(floating, [], f'Floating slabs detected: {floating[:5]}')

    def _d3_shells(self):
        stems = sorted({lot['design'] for lot in self.lots.values()})
        shells, envelopes = {}, {}
        for stem in stems:
            parts = [stem] if stem in self.catalog else [stem + '_Ext', stem + '_Int']
            geom = [inspect_fbx_extended(ROOT / self.catalog[k]['mesh']) for k in parts]
            shells[stem] = geom
            envelopes[stem] = [np.vstack(axis) for axis in zip(*(doors.envelope(g) for g in geom))]
        return shells, envelopes

    def test_sweeps_storefronts_and_treads(self):
        limits = self.city['DoorsIndex']['variants']
        shells, bounds = self._d3_shells()
        leaves = {}
        for variant in limits:
            mesh = inspect_fbx_extended(ROOT / self.catalog[f'SM_Door_{variant}_01']['mesh'])
            (verts, _), = mesh.collision_hulls.values()
            points = np.asarray(verts) * 100
            leaves[variant] = points.min(0), points.max(0)
        rows = [r for r in self.city['Doors'] if r['buildingId'] in self.lots]
        self.assertGreaterEqual(len(rows), 60)
        self.assertEqual(len(rows), 64)
        for row in rows:
            lot = self.lots[row['buildingId']]
            p = sj.local_cm(row['locationCm'], lot['centerCm'], lot['yawDeg'])
            stops = doors.mounted_stops(lot, row, self.city, limits)
            with self.subTest(door=row['doorId']):
                width = doors.sweep(row, limits[row['variant']],
                                    tuple(b - p for b in bounds[lot['design']]),
                                    leaves[row['variant']], stops)
                self.assertGreaterEqual(width, 160)
        frames = {
            f: doors.envelope(inspect_fbx_extended(ROOT / self.catalog[f]['mesh']))
            for f in ('SM_Storefront_ArcadeBay_01', 'SM_Storefront_FoldedShutter_01')
        }
        open_lots = [lot for lot in self.lots.values() if lot['apertureKind'] == 'OpenStorefront']
        self.assertGreaterEqual(len(open_lots), 18)
        self.assertEqual(len(open_lots), 20)
        for lot in open_lots:
            stem = lot['design']
            sill = shells[stem][0].sockets_cm['SOCKET_' + stem + '_Storefront']
            lo, hi = [np.vstack((a - sill, b)) for a, b in zip(bounds[stem], frames[lot['storefrontFrame']])]
            mask = (lo[:, 2] < 280 - .001) & (hi[:, 2] > .001)
            with self.subTest(storefront=lot['id']):
                doors.assert_clear((lo[mask, :2] + hi[mask, :2]) / 2,
                                   (hi[mask, :2] - lo[mask, :2]) / 2, (0, 0), (120, 100), 0)
        for stem, geom in shells.items():
            req = not stem.startswith('SM_Kit') or self.catalog[stem]['typology'] != '1StoryWork'
            with self.subTest(treads=stem):
                self.assertGreaterEqual(doors.check_treads(geom, req), 1 if req else 0)

    def test_street_rises(self):
        routes = [r for r in self.city['Links'] if r['ownerId'] == 'D3'
                  and r['kind'] in ('street', 'alley', 'quay', 'stair_street')]
        self.assertEqual(len(routes), 7)
        faces = self.faces['collision']
        vis = self.faces['visible']
        lo, hi = faces.min(1), faces.max(1)
        lo_v, hi_v = vis.min(1), vis.max(1)
        for route in routes:
            path = np.asarray(WEST_RIBBONS.get(route['id'], route['pointsCm']))
            with self.subTest(route=route['id']):
                heights = []
                for a, b in zip(path, path[1:]):
                    for x, y, _ in np.linspace(a, b, 1 + int(np.ceil(np.linalg.norm(b - a) / 25))):
                        top = ray_top_z(faces, lo, hi, x, y)
                        pv = ray_top_z(vis, lo_v, hi_v, x, y)
                        land = max(h16_diagonals_cm(self.h, x, y))
                        self.assertIsNotNone(pv, f"{route['id']} unpaved at ({x:.0f},{y:.0f})")
                        self.assertGreaterEqual(pv + 0.5, land, f"{route['id']} H16 above paving")
                        heights.append(land if top is None else max(top, land))
                delta = abs(np.diff(heights))
                self.assertLessEqual(delta.max(), 18, delta.argmax())

    def test_open_space_walks(self):
        # 2 m cross-sections of the six reserved approaches, in world cm.
        faces = self.faces['collision']
        lo, hi = faces.min(1), faces.max(1)
        for name, x, y in (
            ('cart lane', -1350, -20200), ('ceremonial axis', -4200, -18200),
            ('transfer court', -1850, -18800), ('exchange plaza', 2600, -24200),
            ('guildhall west court', 400, -21400), ('north turnaround', -1140, -25700),
        ):
            with self.subTest(boundary=name):
                levels = []
                for u in range(x - 100, x + 101, 10):
                    top = ray_top_z(faces, lo, hi, u, y)
                    land = max(h16_diagonals_cm(self.h, u, y))
                    levels.append(max(land, top) if top is not None else land)
                self.assertLessEqual(np.ptp(levels), 18)

    def test_apron_steps(self):
        faces = self.faces['collision']
        lo, hi = faces.min(1), faces.max(1)
        sockets = self.catalog['SM_Street_D3_Connections']['sockets']
        for key, lot in sorted(self.lots.items()):
            sill = sockets.get('Sill_' + key)
            if not sill:
                continue
            levels = [sill[2]]
            for d in range(5, 325, 5):
                x, y, _ = sj.transform_cm((0, -d, 0), sill, lot['yawDeg'])
                top = ray_top_z(faces, lo, hi, x, y)
                land = max(h16_diagonals_cm(self.h, x, y))
                if key in ('BLD_D3_037', 'BLD_D3_038') or (key.startswith('BLD_D3_05') and int(key[-2:]) >= 51):
                    if d <= {37: 300, 38: 250}.get(int(key[-3:]), 155):
                        self.assertIsNotNone(top, f'{key} missing apron at d={d}')
                levels.append(max(top, land) if top is not None else land)
            with self.subTest(lot=key):
                self.assertLessEqual(abs(np.diff(levels)).max(), 18, key)

    def test_clamped_banks_dry_mask_and_protected_pads(self):
        from tools.terrain import generate_shuangjin_terrain as terrain
        base = _load_lfs_blob_at_commit('Staging/Terrain/T_Shuangjin_H16.png', BASE_COMMIT)
        with Image.open(base) as image:
            old = (np.asarray(image).astype(float) - 32768) / 1.28
        y, x = np.mgrid[-504:505, -504:505]
        allowed = np.zeros_like(x, dtype=bool)
        for name, a, b, c, d, cap in (
            ('EastCliff', 142, 150, -270, -150, 38.0),
            ('WestBank', -78, -64, -250, -205, 26.0),
        ):
            inside = (x > a) & (x < b) & (y > c) & (y < d)
            allowed |= inside
            cur_deg = math.degrees(math.atan(np.hypot(*np.gradient(self.h))[inside].max() / 100.0))
            old_deg = math.degrees(math.atan(np.hypot(*np.gradient(old))[inside].max() / 100.0))
            self.assertLess(cur_deg, old_deg, name)
            self.assertLessEqual(cur_deg, cap, name)
        for n in range(51, 59):
            sl, _, cells = terrain.lot_field(x, y, self.lots[f'BLD_D3_{n:03d}'])
            allowed[sl] |= cells
        # Only the five new foundation seats, including the two uphill
        # apron returns. Verify the seat height as well as the change mask.
        rim = np.zeros_like(allowed)
        for n in range(59, 64):
            lot = self.lots[f'BLD_D3_{n:03d}']
            sl, _, cells = terrain.lot_field(x, y, terrain._east_rim_bench(lot))
            self.assertTrue(cells.any())
            self.assertFalse((cells & (allowed[sl] | rim[sl])).any())
            self.assertLessEqual(np.abs(self.h[sl][cells] - (lot['centerCm'][2] - 2)).max(), .4)
            rim[sl] |= cells
        self.assertEqual(int(rim.sum()), 550)
        self.assertFalse((rim & ((x < 101) | (x > 134) | (y < -231) | (y > -178))).any())
        allowed |= rim
        for cx, cy, w, d in ((-2080, -19850, 260, 420), (-2320, -18400, 58, 270), (-952, -21970, 58, 270)):
            allowed |= (abs(x * 100 - cx) < w + 100) & (abs(y * 100 - cy) < d + 100)
        # The historical H16 covers every district. Check the six new D4
        # pads independently, retaining the original bank and route limits.
        court = np.zeros_like(allowed)
        old_pads = np.zeros_like(allowed)
        for lot in self.city['Lots']:
            if lot['kind'] == 'OpenAir':
                continue
            sl, _, cells = terrain.lot_field(x, y, lot)
            if lot['id'] not in sj.COURT_LOTS:
                old_pads[sl] |= cells
                continue
            self.assertTrue(cells.any())
            self.assertFalse((cells & (allowed[sl] | court[sl])).any())
            self.assertLessEqual(np.abs(self.h[sl][cells] - (lot['centerCm'][2] - 2)).max(), .4)
            court[sl] |= cells
        self.assertEqual(int(court.sum()), 538)
        self.assertFalse((court & ((x < 89) | (x > 130) | (y < -141) | (y > -96))).any())
        protected = terrain._protected_routes(x, y, self.city)
        self.assertFalse((court & (old_pads | protected)).any())
        allowed |= court
        sl, _, cells = terrain.lot_field(x, y, self.lots['LM_CustomsHouse'])
        protected[sl] |= cells
        # The shrine crest was graded after D3. Require its exact signed
        # H16 delta against this same base, including unchanged vertices.
        # Protected routes must still match the original in all three districts.
        crest = (x > 105) & (x < 140) & (y > 226) & (y < 253)
        ticks = np.rint((self.h[crest] - old[crest]) * 1.28).astype('<i2')
        self.assertEqual(np.count_nonzero(ticks), 779)
        self.assertEqual(hashlib.sha256(ticks.tobytes()).hexdigest(),
                         'a4199fa2b4dde5ba7180adebc5c14470c8370b6db262c13eba51e0815f71d0e3')
        allowed |= crest
        # Compare all three D5 returns to the same issued terrain, with
        # the untouched vertices between them included in the signature.
        orchard = (x >= 176) & (x <= 213) & (y >= 80) & (y <= 152)
        ticks = np.rint((self.h[orchard] - old[orchard]) * 1.28).astype('<i2')
        self.assertEqual(np.count_nonzero(ticks), 149)
        self.assertEqual(hashlib.sha256(ticks.tobytes()).hexdigest(),
                         '91350a32ec023d964440ed32a80372612636d2518f82800920f1c32698bbbf19')
        allowed |= orchard
        # Keep the original customs comparison intact. The only later
        # height changes are the bounded sets in D1, D2, D3 east rim, D4 lantern court, D5 orchard and D6 crest.
        before = _load_lfs_blob_at_commit('Staging/Terrain/T_Shuangjin_H16.png',
                                          'e55955de0682d2da3e1f8526aa89c548bbe55388')
        with Image.open(before) as image:
            previous = (np.asarray(image).astype(float) - 32768) / 1.28
        self.assertFalse(((previous != old) & (~(allowed & ~(rim | court)) | protected)).any())
        cartway = np.zeros_like(allowed)
        for lot in self.city['Lots']:
            if lot['id'] in ('BLD_D2_102', 'BLD_D2_103', 'BLD_D2_104'):
                sl, _, cells = terrain.lot_field(x, y, lot)
                cartway[sl] |= cells
        self.assertFalse((cartway & allowed).any())
        # The north cut crosses five cells in the footprint of the old
        # yard test. Verify its entire signed change separately, including
        # all zeroes. Compare the issued yard to its own foundation map.
        before_wharves = _load_lfs_blob_at_commit('Staging/Terrain/T_Shuangjin_H16.png',
                                                  '5241623cf09f7906936c0cb00d650d1236c258ec')
        with Image.open(before_wharves) as image:
            issued = (np.asarray(image).astype(float) - 32768) / 1.28
        wharf = np.rint((self.h - issued) * 1.28).astype('<i2')
        self.assertEqual(np.count_nonzero(wharf), 5644)
        self.assertEqual(hashlib.sha256(wharf.tobytes()).hexdigest(),
                         'b206ad3b17a1be76e08e6c0d6a1e7bfd713d9593298b79ec79b932bde5da8b7c')
        self.assertFalse(wharf[protected | allowed | cartway].any())
        delta = issued != previous
        yard = np.zeros_like(allowed)
        lots = {r['id']: r for r in self.city['Lots']}
        for n in range(66, 71):
            sl, _, cells = terrain.lot_field(x, y, lots[f'BLD_D1_{n:03d}'])
            yard[sl] |= cells
        links = [r for r in self.city['Links'] if r['id'] in ('LNK_D1_KeelLane', 'LNK_D1_LoftCross')]
        flags, _, _ = terrain.paving_fields(x.astype(float), y.astype(float), dict(Links=links), ribbons_only=True)
        yard |= flags & (x >= -139) & (x <= -105) & (y >= 9) & (y <= 60)
        self.assertFalse((yard & (allowed | cartway)).any())
        self.assertEqual(np.count_nonzero(delta & cartway), 179)
        self.assertEqual(np.count_nonzero(delta & yard), 535)
        self.assertFalse((delta & (~(cartway | yard | rim | court | orchard | crest) | protected)).any())
        self.assertFalse(((issued != old) & (~(allowed | cartway | yard) | protected)).any())
        # Verify dry shelter mask on all 13 infill lots + covered arcades CONN_D3_109 & CONN_D3_104.
        with Image.open(ROOT / 'Staging/Terrain/T_Shuangjin_Mask_InteriorDry.png') as dry_img:
            dry = np.asarray(dry_img)
        conns = {r['id']: r for r in self.city['Connectives']}
        targets = [*(self.lots[f'BLD_D3_{n:03d}']['centerCm'] for n in range(51, 64)),
                   conns['CONN_D3_109']['centerCm'], conns['CONN_D3_104']['centerCm']]
        for cx, cy, _ in targets:
            ix = int(math.floor((cx + 26400) / 25.0))
            iy = int(math.floor((cy + 28800) / 28.125))
            self.assertEqual(int(dry[iy, ix, 0]), 255, f'Missing dry cover at ({cx},{cy})')


if __name__ == '__main__':
    unittest.main(verbosity=2)
