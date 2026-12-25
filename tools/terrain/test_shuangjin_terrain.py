"""T-TOOL-07, T-TOOL-11, T-TOOL-12: Shuangjin terrain stages, relief, lint, and parity contracts."""
import copy
import hashlib
import inspect
import itertools
import json
import math
import sys
import tempfile
from pathlib import Path
import unittest
from unittest import mock

import numpy as np
from PIL import Image
from scipy.ndimage import label, map_coordinates, maximum_filter

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools.terrain import generate_shuangjin_terrain as terrain
from tools.art import lint_art

sj = terrain.sj


def _legacy_h16():
    from tools.art.test_shuangjin_d5_foundation import _load_lfs_blob_at_commit
    return _load_lfs_blob_at_commit('Staging/Terrain/T_Shuangjin_H16.png',
                                    '0e99205d0708fc828ea2398a865c7cfdcb248d30')


def _steep_cells(h16):
    z = h16.astype(float)/128
    dx, dy = np.diff(z, axis=1), np.diff(z, axis=0)
    for horizontal in (dx[:-1], dx[1:]):
        for vertical in (dy[:, :-1], dy[:, 1:]):
            yield np.hypot(horizontal, vertical) > math.tan(math.radians(18))


def check_veranda(case, dry):
    """Trace board, inner curb and exposed quay in centimetres through TF_NEAREST."""
    a = math.radians(174)
    co, si = math.cos(a), math.sin(a)
    for start, end, height in ((-112, 220, 730), (258, 284, 0)):
        v, u = np.mgrid[start:end+1, -420:421]
        col = ((180+co*u-si*v+26400)/25).astype(int)
        row = ((8260+si*u+co*v+28800)/28.125).astype(int)
        pixels = dry[row, col]
        roof = (pixels[..., 1].astype(int)*256+pixels[..., 2])*6000/65535
        case.assertLessEqual(float(abs(roof-height).max()), .05)
        case.assertTrue((pixels[..., 0] == (255 if height else 0)).all())


class ShuangjinTerrain(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg, cls.controls, cls.districts, cls.city = terrain.load_inputs()
        cls.maps = {}
        for fp in terrain.OUTPUT.glob('T_Shuangjin_*.png'):
            with Image.open(fp) as image:
                cls.maps[fp.stem.removeprefix('T_Shuangjin_')] = np.array(image)
        cls.z = (cls.maps['H16'].astype(float) - 32768) / 128

    def test_repeatable_bake(self):
        rebuilt = terrain.generate(self.cfg, self.controls, self.districts, self.city)
        self.assertEqual(len(rebuilt), 14)
        self.assertEqual(self.maps.keys(), rebuilt.keys())
        for name, pixels in rebuilt.items():
            with self.subTest(name=name):
                np.testing.assert_array_equal(self.maps[name], pixels, strict=True)

    def test_cartway_and_shipyard_seating_preserve_customs_and_old_foundations(self):
        """Check the old district line including the weathering kernel and both triangulations."""
        yard = {f'BLD_D1_{n:03d}' for n in range(66, 71)}
        new_ids = {'BLD_D2_102', 'BLD_D2_103', 'BLD_D2_104'} | yard | terrain.EAST_RIM_IDS | terrain.COURT_IDS
        new_ids.update(f'BLD_D6_{n:03}' for n in range(34, 38))
        new_ids.update(sj.WHARF_LOTS | sj.WHARF_BAYS)
        prior = dict(self.city)
        prior['Connectives'] = [r for r in prior['Connectives'] if r['id'] not in sj.WHARF_BAYS]
        prior['Lots'] = [r for r in prior['Lots'] if r['id'] not in new_ids]
        prior['Cover'] = [r for r in prior['Cover'] if r['ownerId'] not in new_ids]
        prior['Links'] = [r for r in prior['Links'] if r['ownerId'] not in new_ids
                          and r['id'] not in ('LNK_D1_KeelLane', 'LNK_D1_LoftCross')
                          and r['id'] not in sj.WHARF_ROADS]
        self.assertEqual(len(prior['Links']), 545)
        self.assertEqual(sum(l['kind'] != 'OpenAir' for l in prior['Lots']),440)
        self.assertEqual(sum(l['apertureKind'] == 'OpenStorefront' for l in prior['Lots']),173)
        self.assertEqual(len(prior['Cover']),488)
        # Compare with the authenticated pre-infill maps. Regenerating the old
        # page set with the new catalog could obscure a change to the recipe.
        from tools.art.test_shuangjin_d5_foundation import _load_lfs_blob_at_commit
        source = 'e55955de0682d2da3e1f8526aa89c548bbe55388'
        before = {}
        for name in self.maps:
            path = f'Staging/Terrain/T_Shuangjin_{name}.png'
            with Image.open(_load_lfs_blob_at_commit(path, source)) as image:
                before[name] = np.array(image)
        changed = set()
        for name,old in before.items():
            # Each district pair must survive unchanged, even at the edge of a filter kernel.
            path = f'Staging/Terrain/T_Shuangjin_{name}.png'
            with Image.open(_load_lfs_blob_at_commit(path, 'f0b39edf3ca8efba734846f36feb0f1a3cf41166')) as image:
                west = np.array(image)
            with Image.open(_load_lfs_blob_at_commit(path, '89e0ac74b90e0813de0d2b682740a47b68892500')) as image:
                hills = np.array(image)
            self.assertFalse(((west != old) & (hills != old)).any(), name)
            with Image.open(_load_lfs_blob_at_commit(path, '5241623cf09f7906936c0cb00d650d1236c258ec')) as image:
                issued = np.array(image)
            np.testing.assert_array_equal(issued, np.where(hills != old, hills, west))
            delta = west != old
            if delta.ndim == 3:
                delta = delta.any(axis=-1)
            if not delta.any():
                continue
            changed.add(name)
            v,u = np.where(delta)
            if name == 'Mask_InteriorDry':
                x,y = (u+.5)*.25-264, (v+.5)*.28125-288
            else:
                x,y = u-504,v-504
            cartway = (x >= -4) & (x <= 56) & (y >= -143) & (y <= -116)
            # Cavity and puddle filters extend beyond the graded area.
            wharf = (x >= -148) & (x <= -97) & (y >= -3) & (y <= 64)
            east_rim = (x >= 90) & (x <= 145) & (y >= -242) & (y <= -167)
            lantern_court = (x >= 78) & (x <= 141) & (y >= -152) & (y <= -85)
            self.assertTrue((cartway | wharf | east_rim | lantern_court).all(), name)
            self.assertTrue(cartway.any() and wharf.any(), name)
        self.assertEqual(changed, {'H16','Mask_PavingExclude','Mask_Cavity','Mask_Puddle','Mask_InteriorDry'})
        x,y = np.meshgrid(np.arange(-504,505),np.arange(-504,505))
        with Image.open(_load_lfs_blob_at_commit(
                'Staging/Terrain/T_Shuangjin_H16.png', 'f0b39edf3ca8efba734846f36feb0f1a3cf41166')) as image:
            west_h16 = np.array(image)
        delta = west_h16 != before['H16']
        east_d34 = (((x >= 101) & (x <= 134) & (y >= -231) & (y <= -178))
                    | ((x >= 89) & (x <= 130) & (y >= -141) & (y <= -96)))
        h16_d12 = np.where(east_d34, before['H16'], west_h16)
        delta_d12 = h16_d12 != before['H16']
        # The two street ends reach old work. Their approach stones carry
        # the grade, so the earthwork must stop short of all four joins.
        north = delta_d12 & (y < 0)
        self.assertEqual(int(north.sum()), 179)
        dock = delta_d12 & ~north
        self.assertEqual(int(dock.sum()), 535)
        pads = np.zeros_like(dock)
        for lot in self.city['Lots']:
            if lot['id'] in yard:
                sl, _, cells = terrain.lot_field(x, y, lot)
                pads[sl] |= cells
        self.assertEqual((int(pads.sum()), int((pads & dock).sum())), (392, 388))
        self.assertFalse((dock & terrain._protected_routes(x, y, self.city)).any())
        lanes = [r for r in self.city['Links'] if r['id'] in ('LNK_D1_KeelLane', 'LNK_D1_LoftCross')]
        self.assertEqual(len(lanes), 2)
        flags, _, _ = terrain.paving_fields(x.astype(float), y.astype(float), dict(Links=lanes), ribbons_only=True)
        cuts = dock & ~pads
        self.assertFalse((cuts & ~flags).any())
        self.assertTrue(((x >= -139) & (x <= -105) & (y >= 9) & (y <= 60))[cuts].all())
        diff = h16_d12.astype(int) - before['H16']
        self.assertTrue((diff[cuts] < 0).all())
        self.assertLessEqual(abs(diff[dock]).max()/1.28, 9.375)
        for lot in prior['Lots']:
            sl, _, cells = terrain.lot_field(x, y, lot)
            self.assertFalse(delta[sl][cells].any(),lot['id'])

        for was,now in zip(_steep_cells(before['H16']),_steep_cells(h16_d12),strict=True):
            self.assertFalse((now & ~was).any())

    @classmethod
    def _before_wharves(cls):
        return dict(cls.city,
                    Lots=[r for r in cls.city['Lots'] if r['id'] not in sj.WHARF_LOTS],
                    Links=[r for r in cls.city['Links'] if r['ownerId'] not in sj.WHARF_LOTS
                           and r['id'] not in sj.WHARF_ROADS],
                    Connectives=[r for r in cls.city['Connectives'] if r['id'] not in sj.WHARF_BAYS],
                    Cover=[r for r in cls.city['Cover'] if r['ownerId'] not in sj.WHARF_LOTS | sj.WHARF_BAYS])

    def test_wharf_floors_and_lanes_preserve_the_issued_water_and_other_districts(self):
        """Remove the shop rows, reproduce the issued maps, and bound the new earthworks."""
        from tools.art.test_shuangjin_d5_foundation import _load_lfs_blob_at_commit
        old_city = self._before_wharves()
        self.assertEqual(len(old_city['Lots']), 468)
        self.assertEqual(len(old_city['Cover']), 511)
        with mock.patch.object(sj, 'build_catalog', return_value=sj.build_catalog(self.city)):
            old = terrain.generate(self.cfg, self.controls, self.districts, old_city)
        changed = set()
        for name, pixels in old.items():
            path = f'Staging/Terrain/T_Shuangjin_{name}.png'
            with Image.open(_load_lfs_blob_at_commit(path, '5241623cf09f7906936c0cb00d650d1236c258ec')) as image:
                np.testing.assert_array_equal(pixels, np.asarray(image), err_msg=name)
            delta = pixels != self.maps[name]
            if not delta.any():
                continue
            changed.add(name)
            if delta.ndim == 3:
                delta = delta.any(axis=-1)
            v, u = np.where(delta)
            if name == 'Mask_InteriorDry':
                x, y = (u+.5)*.25-264, (v+.5)*.28125-288
            else:
                x, y = u-504, v-504
            self.assertTrue(((x >= -168) & (x < -81) & (y >= -279) & (y <= 158)).all(), name)
            self.assertFalse((terrain.outside(name, len(pixels)) & delta).any(), name)
        self.assertEqual(changed, {'H16', 'Mask_InteriorDry', 'Mask_Cavity', 'Mask_Puddle', 'Mask_PavingExclude'})
        diff = self.maps['H16'].astype(int) - old['H16']
        y, x = np.mgrid[-504.:505, -504.:505]
        np.testing.assert_array_equal(old['H16'] > 32768, self.maps['H16'] > 32768)
        for then, now in zip(_steep_cells(old['H16']), _steep_cells(self.maps['H16']), strict=True):
            self.assertFalse((now & ~then).any())
        self.assertFalse(diff[terrain._protected_routes(x, y, self.city)].any())
        pads = np.zeros_like(diff, dtype=bool)
        for lot in self.city['Lots']:
            if lot['id'] in sj.WHARF_LOTS:
                sl, _, cells = terrain.lot_field(x, y, lot)
                pads[sl] |= cells
        lanes = [r for r in self.city['Links'] if r['id'] in sj.WHARF_ROADS]
        self.assertEqual(len(lanes), 5)
        flags, _, _ = terrain.paving_fields(x, y, dict(Links=lanes), ribbons_only=True)
        cuts = (diff != 0) & ~pads
        self.assertTrue(cuts.any())
        self.assertTrue((diff[cuts] < 0).all())
        self.assertFalse((cuts & ~flags).any())
        for lot in old_city['Lots']:
            if lot['kind'] != 'OpenAir':
                sl, _, cells = terrain.lot_field(x, y, lot)
                # The shared skirt of a pair must take the lower floor.
                self.assertFalse(diff[sl][cells & ~pads[sl]].any(), lot['id'])
                self.assertTrue((diff[sl][cells] <= 0).all(), lot['id'])

    def test_landscape_profile_and_seating(self):
        self.assertEqual(self.maps['H16'].dtype, np.uint16)
        self.assertEqual(self.z.shape, (1009, 1009))
        self.assertLess(self.z[:, 0].max(), -8)
        self.assertGreater(self.z[:, -1].min(), 26)
        # The inland climb from timber through market and tea street to the two residential benches.
        profile = self.z[504, np.array([-200, -150, -55, 32, 109, 170, 212, 232, 380]) + 504]
        self.assertTrue((np.diff(profile) > 0).all(), profile)
        lots = self.city['Lots']
        self.assertEqual(sum(lot['kind'] != 'OpenAir' for lot in lots),531)
        self.assertEqual(sum(lot['kind'] == 'OpenAir' for lot in lots),5)
        limits = np.full_like(self.z, np.inf)
        for lot in lots:
            x,y,z = lot['centerCm']
            # Independently project the footprint, including fractional edge cells.
            a = math.radians(lot['yawDeg'])
            c,s = math.cos(a),math.sin(a)
            bounds = np.array(lot['footprintCm']) @ np.array([[c,s],[-s,c]])+[x,y]
            xs,ys = [slice(503+math.ceil(min(v)/100-1e-8),506+math.floor(max(v)/100+1e-8)) for v in bounds.T]
            with self.subTest(building=lot['id']):
                if lot['kind'] == 'OpenAir':
                    center = map_coordinates(self.z, [[504+y/100], [504+x/100]], order=1)[0]
                    self.assertLessEqual(center*100, z-2)
                    # Bound all vertices of every touched cell, including both
                    # possible triangle diagonals at the sub-metre margins.
                    self.assertLessEqual(self.z[ys,xs].max()*100, z-2)
                    self.assertIn(lot['districtId'][:2], ('D1', 'D2'))
                    self.assertLess(self.z[ys,xs].min(), -1.6)
                else:
                    # Rasterize intersecting cells with projections onto both local axes.
                    yy, xx = np.mgrid[ys,xs]
                    uv = np.stack((xx-504-x/100, yy-504-y/100), axis=-1) @ [[c,-s],[s,c]]
                    hit = np.all(abs(uv) <= np.max(lot['footprintCm'],axis=0)/100 + abs(c)+abs(s)+1e-8,axis=2)
                    np.minimum(limits[ys,xs],z/100-0.02,where=hit,out=limits[ys,xs])
                    center = map_coordinates(self.z, [[504+y/100], [504+x/100]], order=1)[0]
                    self.assertAlmostEqual(center, z/100-0.02, delta=0.004)
        pads = np.isfinite(limits)
        np.testing.assert_allclose(self.z[pads],limits[pads],atol=0.004)
        for link in self.city['Links']:
            if 'FreightPier' in link['design']:
                x,y,_ = link['pointsCm'][-1]
                self.assertTrue(-3.5 < self.z[504+round(y/100),504+round(x/100)] < -1.6)

    def test_east_rim_seats_leave_the_bank_and_other_districts_intact(self):
        """Rebuild without the five foundations, including the original east-bank smoothing."""
        ids = {f'BLD_D3_{i:03}' for i in range(59, 64)}
        self.assertEqual(ids, terrain.EAST_RIM_IDS)
        old_city = dict(self.city,
                        Lots=[r for r in self.city['Lots'] if r['id'] not in ids],
                        Cover=[r for r in self.city['Cover'] if r['ownerId'] not in ids])
        # The contact field uses only harbor geometry. Keep the issued
        # inventory when rebaking the branch with the earlier foundations.
        catalog = sj.build_catalog(self.city)
        with mock.patch.object(sj, 'build_catalog', return_value=catalog):
            old = terrain.generate(self.cfg, self.controls, self.districts, old_city)
        y, x = np.mgrid[-504:505, -504:505]
        allowed = np.zeros_like(x, dtype=bool)
        paving = np.zeros_like(allowed)
        changed = self.maps['H16'] != old['H16']
        for lot in self.city['Lots']:
            if lot['id'] in ids:
                sl, distance, cells = terrain.lot_field(x, y, lot)
                self.assertTrue((cells & changed[sl]).any(), lot['id'])
                self.assertFalse((cells & allowed[sl]).any(), lot['id'])
                allowed[sl] |= cells
                paving[sl] |= distance <= 2
                if lot['id'] in ('BLD_D3_060', 'BLD_D3_063'):
                    # Independent 96 cm extension from the sill, including both
                    # possible terrain triangulations along the porch.
                    a = math.radians(lot['yawDeg'])
                    cx, cy, z = lot['centerCm']
                    w, d = lot['footprintCm'][2]
                    pad = dict(lot, centerCm=[cx+(d+48)*math.sin(a), cy-(d+48)*math.cos(a), z],
                               footprintCm=[[-w, -48], [w, -48], [w, 48], [-w, 48]])
                    section, _, apron = terrain.lot_field(x, y, pad)
                    allowed[section] |= apron
                    self.assertLessEqual(abs(self.z[section][apron]*100 - (z-2)).max(), .391)
        self.assertFalse((changed & ~allowed).any())
        self.assertFalse((changed & (x >= 142)).any())
        delta = self.maps['H16'].astype(int) - old['H16'].astype(int)
        self.assertLessEqual(abs(delta).max() / 1.28, 18)
        self.assertFalse(((self.maps['Mask_PavingExclude'] != old['Mask_PavingExclude']) & ~paving).any())
        for name, previous in old.items():
            current = self.maps[name]
            if name in ('Mask_Puddle', 'Mask_Cavity'):
                # Cavity and puddle filtering samples the ground outside a footprint.
                local = (x >= 90) & (x <= 145) & (y >= -242) & (y <= -167)
                np.testing.assert_array_equal(current[~local], previous[~local])
            elif name == 'Mask_InteriorDry':
                dry = (previous != current).any(axis=2)
                yy, xx = np.nonzero(dry)
                self.assertTrue(len(xx))
                self.assertTrue(((xx + .5)*25 - 26400 >= 10100).all())
                self.assertTrue(((xx + .5)*25 - 26400 <= 13400).all())
                self.assertTrue(((yy + .5)*28.125 - 28800 >= -23100).all())
                self.assertTrue(((yy + .5)*28.125 - 28800 <= -17800).all())
            elif name not in ('H16', 'Mask_PavingExclude'):
                np.testing.assert_array_equal(current, previous, err_msg=name)

    def test_lantern_court_seats_stop_at_the_six_plot_edges(self):
        """The slope between the court and the guild walk carries no new grade."""
        ids = {f'BLD_D4_{n:03}' for n in range(65, 71)}
        self.assertEqual(ids, terrain.COURT_IDS)
        plots = [row for row in self.city['Lots'] if row['id'] in ids]
        self.assertEqual(len(plots), 6)
        old_city = dict(self.city,
                        Lots=[r for r in self.city['Lots'] if r['id'] not in ids],
                        Cover=[r for r in self.city['Cover'] if r['ownerId'] not in ids])
        # Contact-map inputs are the same harbor assets on either side.
        with mock.patch.object(sj, 'build_catalog', return_value=sj.build_catalog(self.city)):
            old = terrain.generate(self.cfg, self.controls, self.districts, old_city)

        y, x = np.mgrid[-504.:505., -504.:505.]
        occupied = terrain._protected_routes(x, y, self.city)
        occupied |= np.isfinite(terrain.paving_fields(x, y, self.city)[2])
        for lot in old_city['Lots']:
            sl, _, cells = terrain.lot_field(x, y, lot)
            occupied[sl] |= cells
        pads = np.zeros_like(x, dtype=bool)
        paving = np.zeros_like(pads)
        delta = self.maps['H16'].astype(int) - old['H16'].astype(int)
        for lot in plots:
            sl, distance, cells = terrain.lot_field(x, y, lot)
            self.assertFalse((cells & (occupied[sl] | pads[sl])).any(), lot['id'])
            self.assertTrue(delta[sl][cells].any(), lot['id'])
            target = lot['centerCm'][2] - 2
            self.assertLessEqual(abs(self.z[sl][cells]*100 - target).max(), .391)
            pads[sl] |= cells
            paving[sl] |= distance <= 2
        self.assertFalse((delta[~pads] != 0).any())
        self.assertLessEqual(abs(delta).max() / 1.28, 68)
        self.assertTrue(((x[pads] >= 89) & (x[pads] <= 130) & (y[pads] >= -141) & (y[pads] <= -96)).all())
        np.testing.assert_array_equal(self.maps['Mask_PavingExclude'][~paving],
                                      old['Mask_PavingExclude'][~paving])
        for name, previous in old.items():
            current = self.maps[name]
            if name in ('Mask_Cavity', 'Mask_Puddle'):
                # A 2.8 m Gaussian has 11 vertices of support in each direction.
                edge = maximum_filter(pads, 23)
                np.testing.assert_array_equal(current[~edge], previous[~edge])
                # The filter reaches the empty slope behind the last guild house.
                guild = (y <= -147) & occupied
                np.testing.assert_array_equal(current[guild], previous[guild])
            elif name == 'Mask_InteriorDry':
                yy, xx = np.nonzero((current != previous).any(axis=2))
                self.assertTrue(len(xx))
                u, v = (xx + .5)*25 - 26400, (yy + .5)*28.125 - 28800
                covered = np.zeros_like(xx, dtype=bool)
                for row in self.city['Cover']:
                    if row['ownerId'] in ids:
                        a, b, _, c, d, _ = row['boxCm']
                        hit = (u >= a) & (u <= c) & (v >= b) & (v <= d)
                        self.assertTrue(hit.any(), row['id'])
                        covered |= hit
                self.assertTrue(covered.all())
            elif name not in ('H16', 'Mask_PavingExclude'):
                np.testing.assert_array_equal(current, previous, err_msg=name)

    def test_paving_exclusion(self):
        mask = self.maps['Mask_PavingExclude']
        self.assertEqual(mask.shape, self.z.shape)
        self.assertEqual(mask.dtype, np.uint8)
        np.testing.assert_array_equal(np.unique(mask), [0, 255])
        self.assertFalse(mask[:, :200].any())
        beds = np.zeros_like(mask, bool)
        y,x = np.ogrid[-504:505,-504:505]
        for row in self.city['Connectives']:
            if row['treePitBoundsCm']:
                a,b,c,d = row['treePitBoundsCm']
                beds |= (x*100>=a)&(x*100<=c)&(y*100>=b)&(y*100<=d)
        self.assertTrue(beds.any())
        self.assertFalse(mask[beds].any())
        for link in self.city['Links']:
            if link['kind'] == 'hub':
                cx,cy,_ = link['centerCm']
                hx,hy = link['halfCm']
                self.assertTrue(mask[(abs(x*100-cx)<=hx)&(abs(y*100-cy)<=hy)&~beds].all())
            elif link['kind'] in ('street','alley','quay','stair_street','gallery'):
                for p,q in itertools.pairwise(np.array(link['pointsCm'])[:,:2]):
                    u,v = q-p
                    normal = np.array([-v,u])/np.hypot(u,v)
                    for offset in (-0.5,0,0.5):
                        pts = np.linspace(p,q,300) + normal*link['widthCm']*offset
                        i,j = np.rint(pts/100+504).astype(int).T
                        self.assertTrue(((mask[j,i]==255)|beds[j,i]).all(),link['id'])

    def test_protected_perimeter(self):
        for name,pixels in self.maps.items():
            if name in ('ContactMap', 'Mask_PavingExclude'):
                continue
            n = len(pixels)
            if name == 'Mask_InteriorDry':
                x,y = (np.arange(n)+0.5)*25-26400,(np.arange(n)+0.5)*28.125-28800
            elif n == 1024:
                x = y = (np.arange(n)+0.5)*100800/1024-50400
            else:
                x = y = (np.arange(n)-504)*100
            collar = (x<=-25500) | (x>=23500) | (abs(y[:,None])>=28000)
            with self.subTest(name=name):
                np.testing.assert_array_equal(pixels[collar],terrain.baseline_map(name)[collar],strict=True)

    def test_navigable_troughs_and_directed_current(self):
        self.assertEqual(label(self.z < 0)[1], 1)
        flow = self.maps['WaterFlowMap']
        self.assertEqual(flow.shape, (1024, 1024, 3))
        self.assertEqual(flow.dtype, np.uint8)
        self.assertTrue(np.all(flow[:, 0, 1] > 128))
        self.assertTrue(np.all(flow[:, 0, 2] > 0))
        for name, canal in self.cfg['canals'].items():
            self.assertGreaterEqual(len(canal['pointsM']), 2)
            for a, b in itertools.pairwise(canal['pointsM']):
                with self.subTest(canal=name, start=a):
                    tangent = np.subtract(b, a)
                    length = np.linalg.norm(tangent)
                    centers = np.linspace(a, b, int(4 * length) + 1)
                    # Sample a swath, not just the control points. Bilinear sampling
                    # catches a single dry vertex or plug between stations.
                    normal = np.array([-tangent[1], tangent[0]]) / length
                    for offset in range(-3, 4):
                        coords = (centers + offset * normal + 504).T[::-1]
                        self.assertLess(map_coordinates(self.z, coords, order=1).max(), -1.6)
                    cols, rows = ((centers + 504) * 1024 / 1008).astype(int).T
                    values = flow[rows, cols]
                    self.assertGreater(values[:, 2].min(), 0)
                    self.assertGreater(np.dot(values[len(values) // 2, :2] - 127.5, tangent), 0)

    def test_six_normalized_districts_and_weather_inputs(self):
        total = np.zeros_like(self.z, dtype=np.uint16)
        for i, name in enumerate(terrain.LAYERS):
            mask = self.maps['Mask_' + name]
            self.assertEqual(mask.shape, self.z.shape)
            self.assertEqual(mask.dtype, np.uint8)
            total += mask
            d = self.districts[i]
            x, y = (int(v / 100) + 504 for v in d['centroidCm'])
            self.assertEqual(mask[y, x], 255)
            self.assertTrue(((mask > 0) & (mask < 255)).any())
        self.assertTrue((total == 255).all())
        for name in ('Flow', 'Cavity', 'Puddle'):
            mask = self.maps['Mask_' + name]
            self.assertEqual(mask.shape, self.z.shape)
            self.assertEqual(mask.dtype, np.uint8)
            self.assertGreater(np.ptp(mask), 0)
        self.assertFalse(self.maps['Mask_Puddle'][self.z < 0].any())

    def test_contact_distances_berths_and_clear_channel(self):
        contact = self.maps['ContactMap']
        self.assertEqual(contact.shape,(2048,2048,4))
        self.assertEqual(contact.dtype,np.uint8)
        self.assertTrue(all(np.ptp(c)>0 for c in contact.transpose(2,0,1)))
        # Directly interpolate the zero crossings across the North reach.
        for x in (-113,-96,-72,-48):
            i = round((x+504)*2048/1008-0.5)
            col = self.z[:,504+x]
            j, = np.flatnonzero((col[425:445]<0)&(col[424:444]>=0))+424
            shore = j+col[j]/(col[j]-col[j+1])-504
            for k in range(-4,5):
                v = int((shore+504)*2048/1008)+k
                dist = abs((v+0.5)*1008/2048-504-shore)
                self.assertAlmostEqual(contact[v,i,0]/255,min(1,dist/2),delta=0.05)
        catalog = sj.load_catalog()
        self.assertEqual(len(self.city['Berths']),84)
        routes = {name: canal['pointsM'] for name,canal in self.cfg['canals'].items()}
        # In v3 two merchant moorings straddle the *estuary extension* of
        # North. Prove a continuous 4 m fairway around them to the mouth,
        # then follow the authored centreline throughout the actual canal.
        origin, *rest = routes['North']
        routes['North'] = [origin, [-191,-57.4], [-171,-57.4], [-171,-62], *rest]
        for p,q in itertools.pairwise(np.asarray(routes['North'])):
            tangent = (q-p)/np.linalg.norm(q-p)
            for offset in range(-2,3):
                pts = np.linspace(p,q,400) + offset*np.array([-tangent[1],tangent[0]])
                self.assertLess(map_coordinates(self.z,(pts+504).T[::-1],order=1).max(),-1.6)
        for berth in self.city['Berths']:
            x,y,h = berth['centerCm']
            self.assertEqual(h,0)
            i,j = ((np.array([x,y])+50400)*2048//100800)
            self.assertEqual(contact[j,i,1],0)
            self.assertEqual(contact[j,i,3],255)
            # Test entire nominal waterline against actual decoded terrain and
            # the reserved four-metre swath, including junctions and bends.
            l,w,_ = catalog[berth['design']]['spanCm']
            t = np.linspace(0,2*np.pi,129)
            a = np.deg2rad(berth['yawDeg'])
            border = np.column_stack((l*np.cos(t),w*np.sin(t)))/2
            xy = border @ np.array([[np.cos(a),np.sin(a)],[-np.sin(a),np.cos(a)]])+[x,y]
            with self.subTest(berth=berth['id']):
                depths = -map_coordinates(self.z,(xy/100+504).T[::-1],order=1)
                self.assertGreater(depths.min(),-catalog[berth['design']]['boundsCm'][2]/100)
                for route in routes.values():
                    for p,q in itertools.pairwise(np.asarray(route)*100):
                        u = (q-p)/np.linalg.norm(q-p)
                        proj = np.clip((xy-p)@u,0,np.linalg.norm(q-p))
                        self.assertGreaterEqual(np.linalg.norm(xy-p-proj[:,None]*u,axis=1).min(),200)
        # A known straight midships normal, far from anchors and other hulls.
        x,y,_ = next(b['centerCm'] for b in self.city['Berths'] if b['id']=='BRTH_001')
        for delta in (0.2,0.8,1.4,2.4):
            col = int((x/100+504)*2048/1008)
            row = int((y/100-2.08-delta+504)*2048/1008)
            dist = y/100-2.08-((row+0.5)*1008/2048-504)
            self.assertAlmostEqual(contact[row,col,1]/255,min(1,dist/2),delta=0.01)

    def test_flow_settings_and_seam(self):
        flow = self.maps['WaterFlowMap']
        for (x,y),speed in zip([(-230,0),(-172,0),(-85,-64),(-17,-35),(-52,-64),(-32,78)],
                               [65,28,45,18,35,12], strict=True):
            i,j = ((np.array([x,y])+504)*1024/1008).astype(int)
            self.assertAlmostEqual(flow[j,i,2]*100.0/255,speed,delta=0.20*speed)
        for y in (-62,75):
            u,v = ((np.array([-140,y])+504)*1024/1008).astype(int)
            seam = flow[v,u-1:u+2].astype(float)
            self.assertLess(np.ptp(seam,axis=0).max(),0.1*seam[:,2].min())
        np.testing.assert_array_equal(flow[512,512],[128,128,0])

    def test_closed_roof_boxes_and_deck_exposure(self):
        dry = self.maps['Mask_InteriorDry']
        self.assertEqual(dry.shape, (2048, 2048, 4))
        self.assertEqual(dry.dtype, np.uint8)
        self.assertEqual(dry.nbytes, 16 * 1024**2)
        decoded = (dry[..., 1].astype(float) * 256 + dry[..., 2]) * 6000 / 65535
        covered = np.zeros(decoded.shape, dtype=bool)
        self.assertNotIn('roofFootprints',self.cfg)
        self.assertEqual(len(self.city['Cover']),582)
        owners = {r['ownerId'] for r in self.city['Cover']}
        arcades = {r['id'] for r in self.city['Connectives'] if r['subfamily']=='MarketArcade'}
        self.assertEqual(owners, {r['id'] for r in self.city['Lots']} | arcades)
        self.assertEqual(len(arcades), 24)
        self.assertEqual(sum(l['apertureKind']=='OpenStorefront' and l['id'] in owners
                             for l in self.city['Lots']),237)
        highest = np.zeros_like(decoded)
        x,y = (np.arange(2048)+0.5)*25-26400,(np.arange(2048)+0.5)*28.125-28800
        for row in self.city['Cover']:
            a,b,floor,c,d,top = row['boxCm']
            sl = np.ix_((b<=y)&(y<=d),(a<=x)&(x<=c))
            if row['id'] == 'COV_CONN_D2_022':
                self.assertEqual(top, 730)
                j, i = np.meshgrid(sl[0].ravel(), sl[1].ravel(), indexing='ij')
                a6 = math.radians(6)
                co, si = math.cos(a6), math.sin(a6)
                u = (180-x[i])*co + (y[j]-8260)*si
                v = (180-x[i])*si + (8260-y[j])*co
                hit = ((abs(u) <= 420+12.5*co+14.0625*si) & (abs(v) <= 252)
                       & (v+12.5*si+14.0625*co < 258))
                sl = j[hit], i[hit]
            covered[sl] = True
            highest[sl] = np.maximum(highest[sl],top)
            self.assertTrue((decoded[sl]-20>floor).all())
            self.assertGreater(np.ptp(dry[sl][...,3]),0)
        encoded = dry[...,1].astype(int)*256+dry[...,2]
        np.testing.assert_array_equal(encoded,np.rint(highest*65535/6000))
        np.testing.assert_array_equal(dry[...,0],covered*255)
        self.assertFalse(decoded[~covered].any())
        # Rooms below the lookout may shelter lower floors but must never
        # cover any texel at the deck elevation. Its centre is fully open.
        deck, = (s for s in self.city['Spaces'] if s['layout']=='LM_BeaconDeck')
        lot = next(l for l in self.city['Lots'] if l['id']==deck['buildingId'])
        cx,cy,cz = sj.transform_cm(deck['anchorCm'],lot['centerCm'],lot['yawDeg'])
        self.assertFalse(covered[int((cy+28800)/28.125),int((cx+26400)/25)])
        self.assertLess(decoded[np.ix_(abs(y-cy)<=230,abs(x-cx)<=230)].max(),cz)
        for row in self.city['Lots'] + self.city['Connectives']:
            if row.get('apertureKind')=='OpenStorefront' or row['id'] in arcades:
                cx,cy,cz = row['centerCm']
                self.assertGreater(decoded[int((cy+28800)/28.125),int((cx+26400)/25)], cz, row['id'])

    def test_veranda_nearest_texels(self):
        check_veranda(self, self.maps['Mask_InteriorDry'])

    def test_table_byte_and_record_limits(self):
        """SP-5: include page metadata, brackets, separators and LF in the limit."""
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'Catalog.json'
            part = path.with_name('Catalog_001.json')
            row = {'id': 'A', 'text': '津'}
            sj.write_table(path, [row])
            row['text'] += 'x' * (65536 - part.stat().st_size)
            rows = [row, {'id': 'B'}]
            self.assertEqual(sj.write_table(path, rows), 2)
            self.assertEqual(part.stat().st_size, 65536)
            self.assertEqual(sj.read_table(path), rows)
            with self.assertRaisesRegex(ValueError, 'oversized record'):
                sj.write_table(path, [dict(row, text=row['text']+'x')])
            self.assertEqual(sj.read_table(path), rows)  # no partial publication
            with part.open('ab') as handle:
                handle.write(b' ')
            with self.assertRaisesRegex(ValueError, 'oversized input'):
                sj.read_table(path)
            small = [{'id': f'R{i:03}'} for i in range(257)]
            self.assertEqual(sj.write_table(path, reversed(small)), 2)
            self.assertEqual(len(json.loads(part.read_bytes())['rows']), 256)
            self.assertEqual(sj.read_table(path), small)

    def test_catalog_bounds_and_pages(self):
        catalog = sj.load_catalog()
        items,_,_ = lint_art.load_effective_contract(terrain.ROOT,terrain.ROOT/'docs/specs/v0.2.16-technical-spec.md')
        self.assertEqual(len(items),1331)
        models = {d.rel_path:d for d in items if d.model_rule and d.model_rule.max_span_xyz_m}
        self.assertEqual({r['mesh'] for r in catalog.values()},models.keys())
        self.assertEqual(len(catalog),1090)
        self.assertGreaterEqual(len(catalog),810)
        counted = sum(r['counted'] for r in catalog.values())
        self.assertEqual(counted,867)
        self.assertGreaterEqual(counted,609)
        # Preserve the SJ0217 inventory independently of the new placements.
        added = {f'SM_{group}_{i:02d}' for group,first,last in (
            ('Trade_Shipyard',1,8), ('Trade_WharfGarden',1,7), ('Trade_Quayside',1,12),
            ('Trade_QuayShop',1,20), ('Trade_NetLoft',1,6), ('Conn_MarketArcade',12,12),
            ('Trade_Freight',41,45), ('Trade_Sign',43,62), ('Trade_Domestic',29,29),
            ('Int_Furniture',52,65), ('Int_Decor',49,62), ('Int_Registry',1,35),
            ('Int_Atelier',1,45), ('Trace_Wear',33,50),
            ('Kit_D1',14,18), ('Kit_D2',11,13), ('Kit_D3',11,13), ('Kit_D4',11,16),
            ('Kit_D6',11,14), ('Int_CrestCraft',1,13), ('Int_Weaving',1,6), ('Int_SilkShop',1,7),
            ('Trade_CrestSign',1,3), ('Trade_CrestWork',1,7), ('Trade_Harvest',1,6),
            ('Trade_Persimmon',1,4), ('Trade_Orchard',1,5), ('Trade_SilkBanner',1,2),
        ) for i in range(first,last+1)}
        self.assertLessEqual(added, catalog.keys())
        prior = [r for k,r in catalog.items() if k not in added]
        self.assertEqual(len(prior),810)
        self.assertEqual(sum(r['counted'] for r in prior),609)
        self.assertEqual(len(items) - len(added),1051)
        for row in catalog.values():
            d = models[row['mesh']]
            lo,hi = np.reshape(row['boundsCm'],(2,3))
            np.testing.assert_allclose(hi-lo,row['spanCm'])
            # Compare in the contract's metres. Converting 4.60 m to cm
            # rounds down and rejects a runner measuring exactly 460 cm.
            self.assertTrue(((hi-lo)/100<=np.array(d.model_rule.max_span_xyz_m)).all(),row['id'])
            self.assertLessEqual(len(row['slots']),d.model_rule.max_materials)
            if row['category'] == 'Kit' or row['variant'].endswith('_Ext'):
                self.assertIn('LatticeClamp', row['slots'])
                self.assertIn('TimberWrapDry', row['slots'])
            for pt in row['sockets'].values():
                self.assertTrue((lo<=pt).all() and (hi>=pt).all())
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'Catalog.json'
            sj.write_table(path,catalog.values())
            for part in path.parent.glob('*.json'):
                self.assertLessEqual(part.stat().st_size,65536)
                self.assertEqual(part.read_bytes(),(terrain.ROOT/'Staging/City'/part.name).read_bytes())
            path.with_name('Catalog_001.json').write_bytes(b'{}')
            with self.assertRaises(ValueError):
                sj.read_table(path)

    def test_stage1_natural_base_grid_seed_and_snapshot_isolation(self):
        """T-TOOL-11: Stage 1 1009^2 float32 grid, seed separation (108020 vs 108022), and snapshot isolation."""
        cfg_before = copy.deepcopy(self.cfg)
        controls_before = copy.deepcopy(self.controls)
        x, y, noise, z, bed, wet, vx, vy, original = terrain._build_natural_base(self.cfg, self.controls)
        self.assertEqual(self.cfg, cfg_before)
        self.assertEqual(self.controls, controls_before)
        self.assertTrue(callable(noise))
        for grid in (x, y):
            self.assertEqual(grid.shape, (1009, 1009))
            self.assertEqual(grid.dtype, np.float32)
        self.assertEqual((float(x[0, 0]), float(x[0, -1]), float(y[0, 0]), float(y[-1, 0])), (-504.0, 504.0, -504.0, 504.0))
        self.assertTrue(np.all(np.diff(x[0]) == 1.0) and np.all(np.diff(y[:, 0]) == 1.0))
        for field in (z, bed, wet, vx, vy, original):
            self.assertEqual(field.shape, (1009, 1009))
            self.assertEqual(field.dtype, np.float64)

        explicit_default = terrain._build_natural_base(self.cfg, self.controls, seed=108020)
        for arr_a, arr_b in zip((x, y, z, bed, wet, vx, vy, original),
                                (*explicit_default[:2], *explicit_default[3:]), strict=True):
            np.testing.assert_array_equal(arr_a, arr_b, strict=True)

        alt_x, alt_y, _, alt_z, _, _, _, _, alt_original = terrain._build_natural_base(
            self.cfg, self.controls, seed=108022
        )
        self.assertEqual(self.cfg, cfg_before)
        np.testing.assert_array_equal(x, alt_x, strict=True)
        np.testing.assert_array_equal(y, alt_y, strict=True)
        self.assertFalse(np.array_equal(z, alt_z))
        self.assertFalse(np.array_equal(original, alt_original))

        original_snapshot = original.copy()
        self.assertFalse(np.shares_memory(original, z))
        self.assertFalse(np.shares_memory(original, bed))
        self.assertFalse(np.shares_memory(original, wet))
        z[:] += 25.0
        bed[:] -= 10.0
        wet[:] = 1.0
        np.testing.assert_array_equal(original, original_snapshot, strict=True)

    def test_stage3_caller_non_mutation_and_city_over_relief_precedence(self):
        """T-TOOL-11: Stage 3 preserves caller arrays, restores outer collar, and enforces standing ceilings."""
        x, y, _, z, bed, wet, vx, vy, original = terrain._build_natural_base(self.cfg, self.controls)
        snapshots = [arr.copy() for arr in (z, original, x, y, bed, wet, vx, vy)]
        cfg_before = copy.deepcopy(self.cfg)
        city_before = copy.deepcopy(self.city)

        baseline_out = terrain._integrate_city_terrain(
            z, original=original, x=x, y=y, cfg=self.cfg, city=self.city, bed=bed, wet=wet, vx=vx, vy=vy
        )
        z_base = baseline_out[0]
        self.assertIsNot(z_base, z)
        self.assertFalse(np.shares_memory(z_base, z))
        for actual, expected in zip((z, original, x, y, bed, wet, vx, vy), snapshots, strict=True):
            np.testing.assert_array_equal(actual, expected, strict=True)
        self.assertEqual(self.cfg, cfg_before)
        self.assertEqual(self.city, city_before)

        # Compute independent standing-building foundation cells and expected ceilings.
        standing_ceilings = np.full(z.shape, np.inf, dtype=np.float64)
        for lot in self.city['Lots']:
            if lot['kind'] == 'OpenAir':
                continue
            sl, _, cells = terrain.lot_field(x, y, lot)
            np.minimum(standing_ceilings[sl], (lot['centerCm'][2] - 2) / 100, out=standing_ceilings[sl], where=cells)
        standing_mask = np.isfinite(standing_ceilings)
        collar = terrain.outside('H16', 1009)
        allow_all = np.ones(z.shape, dtype=bool)
        ones = np.ones(z.shape, dtype=np.float64)

        for signed_delta in (5.0, -5.0):
            with self.subTest(delta_m=signed_delta):
                perturbed = terrain._apply_local_relief(z, np.full(z.shape, signed_delta), ones, allow_all)
                self.assertFalse(np.array_equal(perturbed[collar], original[collar]))
                self.assertFalse(np.array_equal(perturbed[standing_mask], standing_ceilings[standing_mask]))
                z_perturbed_out = terrain._integrate_city_terrain(
                    perturbed, original=original, x=x, y=y, cfg=self.cfg, city=self.city,
                    bed=bed, wet=wet, vx=vx, vy=vy,
                )[0]
                np.testing.assert_array_equal(z_perturbed_out[collar], original[collar], strict=True)
                np.testing.assert_array_equal(z_perturbed_out[collar], z_base[collar], strict=True)
                np.testing.assert_array_equal(
                    z_perturbed_out[standing_mask], standing_ceilings[standing_mask], strict=True
                )

    def test_fresh_input_repeat_whole_map_parity(self):
        """T-TOOL-11: two fresh load_inputs() -> generate() runs match across all 14 maps with 0 diff."""
        first = terrain.generate(*terrain.load_inputs())
        second = terrain.generate(*terrain.load_inputs())
        self.assertEqual(len(first), 14)
        self.assertEqual(set(first.keys()), set(self.maps.keys()))
        self.assertIn('ContactMap', first)
        self.assertIn('Mask_PavingExclude', first)
        for name in sorted(self.maps.keys()):
            with self.subTest(name=name):
                self.assertEqual(np.count_nonzero(first[name] != second[name]), 0)
                np.testing.assert_array_equal(first[name], second[name], strict=True)
                np.testing.assert_array_equal(first[name], self.maps[name], strict=True)

    def test_layers_and_cross_module_symbol_contract(self):
        """T-TOOL-11: LAYERS constant and all lint_art.py / assemble_shuangjin.py symbols stay compatible."""
        expected_layers = (
            'WharfTimber', 'CanalFlagstone', 'CivicPlinth', 'TeahouseStone', 'TerraceAlley', 'ShrineHeadland'
        )
        self.assertEqual(terrain.LAYERS, expected_layers)
        self.assertEqual(len(terrain.LAYERS), 6)

        required_symbols = (
            'generate', 'load_inputs', 'baseline_map', 'outside', 'lot_field', 'shelter_texture', 'read_json',
            'LAYERS', 'BASELINE', 'ROOT', 'OUTPUT', 'CONFIG', 'PREVIEW', 'sj', 'SHELTER_SIZE', 'ROOF_RANGE_CM',
        )
        for sym in required_symbols:
            self.assertTrue(hasattr(terrain, sym), f'Missing symbol {sym} on terrain module')

        expected_params = {
            'generate': ['cfg', 'controls', 'districts', 'city', 'seed'],
            'load_inputs': ['config', 'root'],
            'baseline_map': ['name', 'root'],
            'outside': ['name', 'size'],
            'lot_field': ['x', 'y', 'lot'],
            'shelter_texture': ['cfg', 'cover'],
            'read_json': ['path'],
        }
        for fn_name, params in expected_params.items():
            sig = inspect.signature(getattr(terrain, fn_name))
            self.assertEqual(list(sig.parameters.keys()), params, fn_name)

        # Verify lint_art.py's imported module alias exposes the identical API and constants.
        for sym in ('read_json', 'BASELINE', 'load_inputs', 'shelter_texture', 'lot_field',
                    'LAYERS', 'generate', 'baseline_map', 'outside'):
            self.assertTrue(hasattr(lint_art.shuangjin, sym), f'Missing symbol {sym} on lint_art.shuangjin')
        self.assertEqual(lint_art.shuangjin.LAYERS, expected_layers)
        self.assertEqual(lint_art.shuangjin.BASELINE, terrain.BASELINE)

        # Verify assemble_shuangjin.py-consumed baseline_map and outside predicates.
        h16_base = terrain.baseline_map('H16')
        self.assertEqual((h16_base.shape, h16_base.dtype), ((1009, 1009), np.uint16))
        self.assertEqual(terrain.outside('H16', 1009).shape, (1009, 1009))
        self.assertEqual(terrain.outside('Mask_InteriorDry', 2048).shape, (2048, 2048))
        self.assertEqual(terrain.outside('WaterFlowMap', 1024).shape, (1024, 1024))

    @classmethod
    def _prior_grade(cls, *, crest):
        """Reconstruct the city before the orchard cut, with or without the four D6 lots."""
        city = cls._before_wharves()
        lots = city['Lots']
        if not crest:
            ids = {f'BLD_D6_{i:03}' for i in range(34, 38)}
            lots = [lot for lot in lots if lot['id'] not in ids]
            if len(lots) != 464:
                raise AssertionError('The pre-crest replay needs the 464 earlier lots')
        x, y, _, z, bed, wet, vx, vy, original = terrain._build_natural_base(cls.cfg, cls.controls)
        with mock.patch.object(terrain, '_dress_d5_orchard', return_value=None):
            prior, *_ = terrain._integrate_city_terrain(
                terrain._apply_local_relief(z), original=original, x=x, y=y, cfg=cls.cfg,
                city=dict(city, Lots=lots), bed=bed, wet=wet, vx=vx, vy=vy)
        return np.rint(32768 + prior * 128).astype('<u2')

    def _before_orchard(self):
        cls = type(self)
        if not hasattr(cls, '_crest_h16'):
            cls._crest_h16 = self._prior_grade(crest=True)
        self.assertEqual(hashlib.sha256(cls._crest_h16.tobytes()).hexdigest(),
                         '3cfc065bcd6371ab6624a6de5463e00ca06fd51a469e67f5e0676fa5480fd31d')
        return cls._crest_h16

    def check_expansion(self, x, y, old):
        changed = self._prior_grade(crest=False) != old
        allowed = np.zeros_like(changed)
        city = self._before_wharves()
        legacy = terrain._v0213_city(city)
        old_lots = {r['id']: r['centerCm'] for r in legacy['Lots']}
        for lot in city['Lots']:
            if lot['kind'] == 'OpenAir' or old_lots.get(lot['id']) != lot['centerCm']:
                sl, _, cells = terrain.lot_field(x, y, lot)
                allowed[sl] |= cells
        old_links = {r['id'] for r in legacy['Links']}
        links = [r for r in city['Links'] if r['id'] not in old_links and r['kind'] in terrain.STREETS]
        self.assertEqual(len(links), 18)
        ids = {r['id'] for r in links}
        old_roads = {r['id'] for r in terrain.V0214_CORRIDORS}
        self.assertEqual(len(old_roads), 16)
        self.assertEqual(ids, old_roads | {'LNK_D1_KeelLane', 'LNK_D1_LoftCross'})
        allowed |= (y >= -96) & (y <= -91) & (x >= 13) & (x <= 38)
        allowed |= (x >= 37) & (x <= 42) & (y >= 99) & (y <= 107)
        links = [dict(r, pointsCm=terrain.WEST_RIBBONS.get(r['id'], r['pointsCm'])) for r in links]
        allowed |= terrain.paving_fields(x, y, dict(Links=links), ribbons_only=True)[0]
        self.assertEqual(len(terrain.V0214_STAGE3_PATCH_BOUNDS), 5)
        for name, (a,b,c,d) in terrain.V0214_STAGE3_PATCH_BOUNDS.items():
            zone = (x >= a) & (x <= b) & (y >= c) & (y <= d)
            self.assertTrue((changed & zone & ~allowed).any(), name)
            allowed |= zone
        for a,b,c,d in ((142,150,-270,-150), (-78,-64,-250,-205)):
            zone = (x > a) & (x < b) & (y > c) & (y < d)
            self.assertTrue((changed & zone & ~allowed).any())
            allowed |= zone
        for cx,cy,w,d in ((-2080,-19850,260,420), (-2320,-18400,58,270), (-952,-21970,58,270)):
            allowed |= (abs(x*100-cx)<w+100) & (abs(y*100-cy)<d+100)
        self.assertFalse((changed & ~allowed).any())
        self.assertFalse((changed & terrain._protected_routes(x, y, self.city)).any())
        # Teahouse west approach, from the protected plaza to Door_01.
        court = self.z[475:489, 595:602] * 100
        self.assertLessEqual(abs(np.diff(court, axis=1)).max(), 18)
        self.assertAlmostEqual(court[1, -1], 798, delta=.4)
        np.testing.assert_array_equal(self.maps['H16'] > 32768, old > 32768)

    def test_shrine_cross_is_local_and_never_steepens_a_walk(self):
        """Replay the previous grade, then check all four triangles of every touched cell."""
        y, x = np.mgrid[-504:505, -504:505]
        original = self._prior_grade(crest=False)
        crest = self._before_orchard()
        # Pixel digest of the issued H16. Independent of PNG compressor version.
        self.assertEqual(hashlib.sha256(original.tobytes()).hexdigest(),
                         '15adf11c64ce1fb85c5bf0fffd02e99227a539fb6d45b06cf0874f3825cc7889')
        change = crest.astype(int) - original
        self.assertEqual(np.count_nonzero(change), 779)
        self.assertLessEqual(np.abs(change).max(), 59)
        allowed = (x > 105) & (x < 140) & (y > 226) & (y < 253)
        self.assertFalse(change[~allowed].any())
        self.assertFalse(change[terrain._protected_routes(x, y, self.city)].any())

        def steepest(height):
            # The two diagonal choices cover all four pairings of adjacent edges.
            dx = np.abs(np.diff(height, axis=1))
            dy = np.abs(np.diff(height, axis=0))
            return np.hypot(np.maximum(dx[:-1], dx[1:]), np.maximum(dy[:, :-1], dy[:, 1:]))

        before = steepest((original.astype(float)-32768)/128)
        after = steepest((crest.astype(float)-32768)/128)
        limit = math.tan(math.radians(18))
        self.assertFalse(((after > limit) & (after > before)).any())
        self.assertEqual(np.count_nonzero((before > limit) & (after <= limit)), 6)

    def test_orchard_stone_seats_preserve_pads_and_all_other_grades(self):
        """Verify each of the three dressed returns down to individual H16 ticks."""
        y, x = np.mgrid[-504:505, -504:505]
        prior = self._before_orchard()
        from tools.art.test_shuangjin_d5_foundation import _load_lfs_blob_at_commit
        path = 'Staging/Terrain/T_Shuangjin_H16.png'
        with Image.open(_load_lfs_blob_at_commit(path, '5241623cf09f7906936c0cb00d650d1236c258ec')) as image:
            change = np.array(image).astype(int) - prior
        self.assertEqual(np.count_nonzero(change), 149)
        self.assertLessEqual(change.max(), 0)
        self.assertGreaterEqual(change.min(), -454)
        protected = terrain._protected_routes(x, y, self.city)
        pads = terrain.seat_pads(self.z.copy(), x, y, self.city)
        self.assertFalse(change[protected | np.isfinite(pads) | (prior <= 32768)].any())
        for zone, count, expected in (
            ((205, 213, 86, 99), 79, 'c2638ea819d0ad2497201ae6288b3324576cd3e30aa6ebc939b898b1ab969c13'),
            ((180, 183, 80, 83), 10, '9aa7feadbb1d1cb1778b1c83d56d7dca6c76808ea60e012ef412b2880d93998f'),
            ((176, 187, 145, 152), 60, '65d0c484549bd921a9c19a8bacb3b97a971f611f29746e273760f0fd515078d1'),
        ):
            west, east, north, south = zone
            inside = (x >= west) & (x <= east) & (y >= north) & (y <= south)
            ticks = change[inside].astype('<i2')
            self.assertEqual(np.count_nonzero(ticks), count)
            self.assertEqual(hashlib.sha256(ticks.tobytes()).hexdigest(), expected)

    def test_d2_stage3_patches_non_drift_and_water_stair_contact(self):
        """T-TOOL-07 (v0.2.13): Stage-3 D2 & D5 patches stay clamped with 0 diff across D1/D3/D4/D6 and 0 D2 drift."""
        x, y, _, z_base, bed, wet, vx, vy, original = terrain._build_natural_base(self.cfg, self.controls)
        legacy = terrain._v0213_city(self.city)
        z_ref, *_ = terrain._integrate_city_pass(
            z_base, original=original, x=x, y=y, cfg=self.cfg, city=terrain._d2_baseline_city(legacy),
            bed=bed, wet=wet, vx=vx, vy=vy, apply_d2_patches=False, apply_d5_patches=False,
        )
        z_d2_v0212, *_ = terrain._integrate_city_pass(
            z_base, original=original, x=x, y=y, cfg=self.cfg, city=terrain._v0212_city(legacy),
            bed=bed, wet=wet, vx=vx, vy=vy, apply_d2_patches=True, apply_d5_patches=False,
        )
        d2_blend = (
            terrain.smooth(x, -80.0, -76.0)
            * (1.0 - terrain.smooth(x, 62.0, 65.0))
            * terrain.smooth(y, -145.0, -141.0)
            * (1.0 - terrain.smooth(y, 157.0, 160.0))
        )
        protected_hub = (
            terrain.smooth(x, -68.0, -64.0)
            * (1.0 - terrain.smooth(x, -24.0, -22.0))
            * terrain.smooth(y, -21.0, -18.0)
            * (1.0 - terrain.smooth(y, 25.0, 27.0))
        )
        z_v0212 = np.where(d2_blend * (1.0 - protected_hub) > 0.0,
                           terrain.mix(z_ref, z_d2_v0212, d2_blend * (1.0 - protected_hub)), z_ref)
        h16_ref = np.rint(self.cfg['u16ZeroElevation'] + z_ref * self.cfg['u16UnitsPerMeter']).astype(np.uint16)
        h16_v0212 = np.rint(self.cfg['u16ZeroElevation'] + z_v0212 * self.cfg['u16UnitsPerMeter']).astype(np.uint16)
        z_old, *_ = terrain._integrate_v0213(
            z_base, original=original, x=x, y=y, cfg=self.cfg, city=legacy,
            bed=bed, wet=wet, vx=vx, vy=vy)
        h16_cur = np.rint(32768 + z_old*128).astype(np.uint16)
        # Verify the historical pipeline independently of the new earthwork.
        with Image.open(_legacy_h16()) as old:
            np.testing.assert_array_equal(h16_cur, np.asarray(old))
        self.check_expansion(x, y, h16_cur)
        diff_ref = h16_cur != h16_ref
        diff_v0212 = h16_cur != h16_v0212
        for d in self.districts:
            x0, x1 = int(d['minXCm']) // 100, int(d['maxXCm']) // 100
            y0, y1 = int(d['minYCm']) // 100, int(d['maxYCm']) // 100
            sub_ref = diff_ref[y0 + 504:y1 + 504, x0 + 504:x1 + 504]
            sub_v0212 = diff_v0212[y0 + 504:y1 + 504, x0 + 504:x1 + 504]
            if d['id'].startswith('D2_'):
                self.assertGreater(int(sub_ref.sum()), 0)
                self.assertEqual(int(sub_v0212.sum()), 0, f"D2 H16 drifted vs v0.2.12 by {int(sub_v0212.sum())} cells")
            elif d['id'].startswith('D5_'):
                self.assertGreater(int(sub_ref.sum()), 0)
                self.assertGreater(int(sub_v0212.sum()), 0)
            else:
                self.assertEqual(int(sub_ref.sum()), 0, f"{d['id']} H16 drifted by {int(sub_ref.sum())} cells")
        # Each of the 4 localized Stage-3 D2 patch zones has active terrain modifications.
        for name, (a, b, c, d_) in terrain.D2_STAGE3_PATCH_BOUNDS.items():
            sl = np.s_[c + 504:d_ + 505, a + 504:b + 505]
            self.assertGreater(int(diff_ref[sl].sum()), 0, f'{name} had zero effect')
        # Each of the 3 localized Stage-3 D5 scarp repair zones has active terrain modifications vs v0.2.12.
        for name, (a, b, c, d_) in terrain.D5_STAGE3_PATCH_BOUNDS.items():
            sl = np.s_[c + 504:d_ + 505, a + 504:b + 505]
            self.assertGreater(int(diff_v0212[sl].sum()), 0, f'{name} had zero effect')
        # Protected HUB_D5_01 odd stalls (STL_D5_001..013 odd) keep 0 H16 diff vs v0.2.12.
        for st in self.city['Stalls']:
            if st['id'] in {f'STL_D5_{n:03d}' for n in range(1, 14, 2)}:
                cx, cy, _ = st['centerCm']
                ix, iy = 504 + round(cx / 100), 504 + round(cy / 100)
                self.assertEqual(int(diff_v0212[iy - 2:iy + 3, ix - 2:ix + 3].sum()), 0, st['id'])
        # MOON_BEDS['CONN_D5_017'] == (199, 52) has 32/32 unpaved bamboo cells in Mask_PavingExclude.
        self.assertEqual(sj.MOON_BEDS['CONN_D5_017'], (199, 52))
        u, v = sj.MOON_BEDS['CONN_D5_017']
        bed = self.maps['Mask_PavingExclude'][v + 504:v + 512, u + 504:u + 508]
        self.assertEqual(bed.shape, (8, 4))
        self.assertEqual(int(np.count_nonzero(bed)), 0)
        # LNK_D2_WarehouseWaterStair is stamped into ContactMap using link['widthCm'].
        contact = self.maps['ContactMap']
        i = int((-22.0 + 504) * 2048 / 1008)
        j = int((-71.5 + 504) * 2048 / 1008)
        self.assertEqual(int(contact[j, i, 1]), 0)
        self.assertEqual(int(contact[j, i, 3]), 255)


class ShuangjinLint(unittest.TestCase):
    """Exercise LINT-ART-02..06 and LINT-ART-11 before downstream FBXs are available."""

    def test_sj022_scope_and_catalog_negative_cases(self):
        spec = terrain.ROOT/'docs/specs/v0.2.2-technical-spec.md'
        rules,_,_ = lint_art.load_effective_contract(terrain.ROOT,spec)
        scoped,_ = lint_art.resolve_scoped_deliverables(rules,terrain.ROOT,['Staging/Terrain'])
        self.assertEqual(len(scoped),14)
        for invalid in ('../Staging','Staging/Unknown','Staging/Meshes/../Terrain'):
            with self.assertRaises(ValueError):
                lint_art.resolve_scoped_deliverables(rules,terrain.ROOT,[invalid])
        row = sj.load_catalog()['SM_Vessel_Junk_01']
        rule = next(d.model_rule for d in rules if d.rel_path==row['mesh'])
        sockets = {f"SOCKET_{row['id']}_{key}":value for key,value in row['sockets'].items()}
        lo,hi = np.reshape(row['boundsCm'],(2,3))/100
        ext = lint_art.FbxExtendedInfo(render_verts_m=[lo,hi],material_names=row['slots'],sockets_cm=sockets)
        self.assertFalse(lint_art.check_catalog_mesh(ext,row,rule))
        for delta in ([0.14,0,0],[0,0.05,0],[0,0,0.14]):
            ext.render_verts_m = [lo,hi+delta]
            self.assertTrue(lint_art.check_catalog_mesh(ext,row,rule))
        ext.render_verts_m = [lo+1,hi+1]
        self.assertTrue(lint_art.check_catalog_mesh(ext,row,rule))
        ext.render_verts_m = [lo,hi]
        sockets.pop(next(iter(sockets)))
        self.assertTrue(lint_art.check_catalog_mesh(ext,row,rule))

    def test_sj022_passages(self):
        layout = sj.load_layout()
        catalog = sj.load_catalog()
        openings = [r for r in layout['Connectives'] if r['subfamily'] in ('MarketArcade','Paifang','OverheadSpan')]
        self.assertEqual(len(openings), 63)
        self.assertEqual([(p['design'], p['linkId']) for p in openings if p['id']=='CONN_D1_134'],
                         [('SM_Conn_MarketArcade_12', 'LNK_D1_RibWalk')])
        for placement in openings:
            row = catalog[placement['design']]
            link = next(l for l in layout['Links'] if l['id']==placement['linkId'])
            self.assertGreaterEqual(row['headroomClearCm'],link['headroomMinCm'])
            self.assertEqual(row['fabric'], row['category']=='OverheadSpan')
            height = row['headroomClearCm']/100
            verts = list(itertools.product([-1,1],[-2,2],[height,height+0.1]))
            ext = lint_art.FbxExtendedInfo(render_verts_m=verts, collision_hulls={'beam':(verts,[])})
            self.assertFalse(lint_art.check_connective(ext, row, layout))
            ext.collision_hulls['beam'] = ([(x,y,z-0.01) for x,y,z in verts], [])
            self.assertTrue(lint_art.check_connective(ext, row, layout))
        for width in (239,240):
            verts = list(itertools.product([width/200, 1.7],[-0.1,0.1],[0,3]))
            ext = lint_art.FbxExtendedInfo(collision_hulls={'post':(verts,[])})
            self.assertEqual(lint_art.passage_blocked(ext, (0,0,0),240,280), width<240)

    def test_contact_and_ubx_geometry(self):
        triangles = np.array([[[0,0,0],[100,0,0],[0,100,0]]])
        self.assertTrue(lint_art.touches_surface(triangles,[40,40,2],2))
        self.assertFalse(lint_art.touches_surface(triangles,[80,80,0],2))
        cube = list(itertools.product([0,1],repeat=3))
        self.assertTrue(lint_art.is_oriented_box(cube))
        cube[0] = (0,0.2,0)
        self.assertFalse(lint_art.is_oriented_box(cube))

    def test_sill_needs_both_render_and_collision_contact(self):
        """LINT-ART-11: a correct socket cannot hide a missing or sunken landing."""
        verts = [(0,0,0), (1,0,0), (1,1,0), (0,1,0)]
        target = {'Sill_A': (50,50,0)}
        ext = lint_art.FbxExtendedInfo(render_verts_m=verts, render_polys=[(0,1,2),(0,2,3)],
            sockets_cm={'SOCKET_Street_Sill_A': target['Sill_A']},
            collision_hulls={'UBX_Street_01': (verts, [(0,1,2,3)])})
        self.assertEqual(lint_art.connection_errors(ext, 'Street', target, 1), [])
        sunken = [(x,y,-0.02) for x,y,_ in verts]
        ext.collision_hulls['UBX_Street_01'] = (sunken, [(0,1,2,3)])
        self.assertEqual(lint_art.connection_errors(ext, 'Street', target, 1),
                         ['Street: no collision contact at Sill_A'])
        ext.render_verts_m = sunken
        self.assertIn('Street: no render contact at Sill_A', lint_art.connection_errors(ext, 'Street', target, 1))

    def test_transformed_clone_and_motif(self):
        """LINT-ART-12: geometry, not mesh label, material, transform or UV offset."""
        vertices = np.array([[0,0,0],[2,0,0],[0,3,0],[0,0,4],[2,1,1]],float)
        ext = lint_art.FbxExtendedInfo(render_verts_m=vertices,
            render_polys=[(0,1,2),(0,1,3),(2,3,4)],uv0_per_corner=[(0,0),(0,1),(1,1)]*3)
        before = lint_art.geometry_signature(ext)
        ext.render_verts_m = vertices @ np.array([[0,2,0],[-4,0,0],[0,0,5]])+[6,7,8]
        ext.material_names = ['Tint']
        ext.uv0_per_corner = np.asarray(ext.uv0_per_corner)+[0.3,0.2]
        self.assertEqual(before[:2],lint_art.geometry_signature(ext)[:2])
        ext.render_verts_m[4,0] += 1
        self.assertNotEqual(before[0],lint_art.geometry_signature(ext)[0])

    def test_neighbor_and_support_signatures(self):
        """LINT-ART-12: no credit for shuffled, rotated, scaled or renamed arrangements."""
        catalog = sj.load_catalog()
        items = [{'id':f'I{i}','variant':v,'supportId':s,'offsetCm':p} for i,(v,s,p) in enumerate([
            ('SM_Int_Furniture_01','Ground',[0,0,0]),('SM_Int_Decor_01','I0',[0,0,78]),
            ('SM_Trace_Ceramic_01','I0',[40,0,78])])]
        sig = lint_art.arrangement_signature(items,catalog)
        rotated = [dict(i,offsetCm=np.array(sj.transform_cm(i['offsetCm'],[1,2,3],90))*2) for i in items]
        self.assertEqual(sig,lint_art.arrangement_signature(rotated[::-1],catalog))
        rotated[2]['offsetCm'] += [75,50,0]
        self.assertNotEqual(sig,lint_art.arrangement_signature(rotated,catalog))
        items[0]['supportId'] = 'I2'
        with self.assertRaises(ValueError):
            lint_art.arrangement_signature(items,catalog)
        lots = [dict(id=str(i),centerCm=[x,y,0],yawDeg=yaw,footprintCm=[[-2,-2],[-2,2],[2,2],[2,-2]])
                for i,(x,y,yaw) in enumerate([(0,0,0),(10,0,0),(20,0,0),(0,-10,180)])]
        self.assertEqual(lint_art.neighbor_pairs(lots),[('0','1'),('0','3'),('1','2')])

    def test_lattice_transmission_is_not_cutout_coverage(self):
        screen = np.full((16, 16, 4), 128, dtype=np.uint8)
        screen[:8, :, :] = 0
        errors, _ = lint_art.check_dielectric_albedo_array(screen, 'screen', seamless_wrap=False,
                                                          translucency_in_alpha=True)
        self.assertTrue(any('p05' in err for err in errors))

    def test_trim_seam_only_wraps_horizontally(self):
        band = np.zeros((256, 256, 3), dtype=np.uint8)
        band[:128] = 255
        self.assertFalse(lint_art.check_seamless_tile_quality(band, 'trim', seamless_4way=False)[0])
        band[:, -1] = 50
        self.assertTrue(lint_art.check_seamless_tile_quality(band, 'trim', seamless_4way=False)[0])

    def test_alpha_contracts_and_urban_band(self):
        spec = terrain.ROOT / 'docs/specs/v0.2.0-technical-spec.md'
        assets, _, _ = lint_art.load_effective_contract(terrain.ROOT, spec)
        city = [d for d in assets if '/Shuangjin/' in d.rel_path]
        self.assertEqual(sum(map(lint_art.is_height_alpha_albedo, city)), 10)
        self.assertEqual([d.filename for d in city if lint_art.is_translucency_alpha_albedo(d)], ['T_Arch_LatticeScreen_D.png'])
        self.assertEqual(len(lint_art.METAL_SHEETS), 6)
        ext = lint_art.FbxExtendedInfo(render_verts_m=[(0, 0, 0), (1, 0, 0), (0, 1, 0)], render_polys=[(0, 1, 2)],
                                        uv0_per_corner=[(0, 0), (0.1, 0), (0, 0.1)], material_names=['TimberWrap'])
        self.assertTrue(lint_art.validate_fbx_slot_uvs(ext, 'Shuangjin/Kits/Shell.fbx'))
        self.assertFalse(lint_art.validate_fbx_slot_uvs(ext, 'Shuangjin/Terrain/Ring.fbx'))

    def test_hull_run_requires_closed_consecutive_matching_hulls(self):
        tetra = ([(0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1)], [(0, 1, 2), (0, 3, 1), (1, 3, 2), (2, 3, 0)])
        row = '| `SM_Test.fbx` | `UCX_SM_Test_01..NN` |'
        required = lint_art.parse_expected_collisions(row)['SM_Test.fbx']
        hulls = {'UCX_SM_Test_01': tetra, 'UCX_SM_Test_02': tetra}
        self.assertFalse(lint_art.collision_errors('test', required, hulls))
        for name in ('UCX_SM_Test_04', 'UBX_SM_Test_03', 'UCX_SM_Test_03_copy'):
            self.assertTrue(lint_art.collision_errors('test', required, {**hulls, name: tetra}))
        self.assertTrue(lint_art.collision_errors('test', required, {'UCX_SM_Test_01': (tetra[0], tetra[1][:-1])}))

    def test_rail_and_hinges(self):
        doors = json.loads((terrain.ROOT / 'Content/Data/ShuangjinDoors.json').read_text())
        for variant, width in [('SingleHinged', 1.7), ('DoubleHinged', 1.2), ('CourtyardGate', 1.4), ('SlidingLattice', 1.75)]:
            rule = doors['variants'][variant]
            start = -width / 2 if variant == 'SlidingLattice' else 0
            verts = [(start, -0.06, 0), (start + width, 0.06, rule['clearHeightCm'] / 100)]
            ext = lint_art.FbxExtendedInfo(render_verts_m=verts, collision_hulls={'UBX': (verts, [])})
            self.assertFalse(lint_art.check_door_pivot(ext, variant, rule))
            ext.render_verts_m = [(x + 0.01, y, z) for x, y, z in verts]
            self.assertTrue(lint_art.check_door_pivot(ext, variant, rule))

    def test_stair_width_and_archway(self):
        def box(x, y, z):
            return list(itertools.product(x, y, z)), []

        ext = lint_art.FbxExtendedInfo(render_verts_m=[(0, 0, 0)])
        for width in (1.9, 2.0):
            ext.collision_hulls = {str(i): box([i * 0.3, (i + 1) * 0.3], [0, width], [0, 0.16 * (i + 1)])
                                   for i in range(4)}
            errors = lint_art.check_building_clearance(ext, 'SM_Kit_D6_ShrineTerraceWall_01')
            self.assertEqual(bool(errors), width < 2)
        for height in (2.44, 2.45):
            ext.collision_hulls = {'left': box([-6, -1], [0, 0.2], [0, 4]), 'right': box([1, 6], [0, 0.2], [0, 4]),
                                   'lintel': box([-1, 1], [0, 0.2], [height, 4])}
            errors = lint_art.check_building_clearance(ext, 'SM_Kit_D5_TerraceAlleyWall_01')
            self.assertEqual(bool(errors), height < 2.45)

    def test_clearance_requires_open_door_and_interior_headroom(self):
        def probe(gap, ceiling):
            ext = lint_art.FbxExtendedInfo(render_verts_m=[(0, 0, 0)])
            walls = [(-3, -3, 3, -2.9), (-3, -3, -2.9, 3), (2.9, -3, 3, 3),
                     (-3, 2.9, -gap / 2, 3), (gap / 2, 2.9, 3, 3)]
            for i, (x, y, u, v) in enumerate(walls):
                ext.collision_hulls[str(i)] = (list(itertools.product([x, u], [y, v], [0, 4])), [])
            ext.collision_hulls['ceiling'] = (list(itertools.product([-3, 3], [-3, 3], [ceiling, 4])), [])
            return lint_art.check_building_clearance(ext, 'SM_Kit_D1_WharfHouse_01')
        self.assertFalse(probe(1.6, 3.2))
        self.assertTrue(probe(1.59, 3.2))
        self.assertTrue(probe(1.6, 3.19))


class ShuangjinLocalReliefStage(unittest.TestCase):
    """T-TOOL-12: pure synthetic in-memory tests for Stage 2 _apply_local_relief (independent of PNGs)."""

    def test_inactive_identity_zero_copy_arithmetic_dtype_and_prng(self):
        """Inactive local relief returns base directly without copy, arithmetic, dtype cast, or PRNG draws."""
        mask_false = np.zeros((4, 5), dtype=bool)
        mask_mixed = np.array([[True, False, True, False, True]] * 4, dtype=bool)
        rng_state = np.random.get_state()[1]
        with mock.patch.object(np.random, 'default_rng', side_effect=AssertionError('PRNG must not be called')):
            for dtype in (np.float64, np.float32):
                base = np.full((4, 5), -0.0, dtype=dtype)
                base[0, 0] = 3.25
                base[2, 3] = -1.5
                for mask in (None, mask_false, mask_mixed):
                    with self.subTest(dtype=dtype.__name__, has_mask=mask is not None):
                        result = terrain._apply_local_relief(base, allowed_mask=mask)
                        self.assertIs(result, base)
                        self.assertEqual(result.dtype, dtype)
                        self.assertTrue(np.signbit(result[1, 1]))
        np.testing.assert_array_equal(np.random.get_state()[1], rng_state)

    def test_active_signed_deltas_feathering_zero_weight_and_denied_cells(self):
        """Signed deltas apply only where allowed & weight > 0; zero-weight and denied cells keep exact bits."""
        for dtype in (np.float64, np.float32):
            with self.subTest(dtype=dtype.__name__):
                base = np.array(
                    [
                        [-0.0, 2.0, -0.0, 5.5],
                        [1.25, -3.5, 4.0, -0.0],
                        [0.0, 10.0, -2.0, 7.5],
                    ],
                    dtype=dtype,
                )
                delta = np.array(
                    [
                        [4.0, 1.5, -2.25, 3.0],
                        [-1.0, 2.0, 6.0, 9.0],
                        [0.5, -4.0, 1.25, -0.5],
                    ],
                    dtype=dtype,
                )
                weight = np.array(
                    [
                        [0.0, 1.0, 0.5, 0.25],
                        [0.75, 0.5, 0.0, 1.0],
                        [1.0, 0.25, 1.0, 0.0],
                    ],
                    dtype=dtype,
                )
                allowed = np.array(
                    [
                        [True, True, False, True],
                        [True, True, True, False],
                        [False, True, True, False],
                    ],
                    dtype=bool,
                )

                with mock.patch.object(np.random, 'default_rng', side_effect=AssertionError('PRNG must not be called')):
                    result = terrain._apply_local_relief(base, delta, weight, allowed)

                self.assertIsNot(result, base)
                self.assertEqual(result.dtype, dtype)
                active = allowed & (weight > 0)
                expected_active = base[active] + delta[active] * weight[active]
                np.testing.assert_array_equal(result[active], expected_active.astype(dtype), strict=True)
                # Denied and zero-weight cells retain exact input bits (including -0.0 sign bits).
                np.testing.assert_array_equal(result[~active], base[~active], strict=True)
                self.assertTrue(np.signbit(result[0, 0]))  # allowed, zero weight
                self.assertTrue(np.signbit(result[0, 2]))  # denied, non-zero weight
                self.assertTrue(np.signbit(result[1, 3]))  # denied, weight 1.0

        # Integer delta/weight arrays are accepted as real numeric 2-D inputs while preserving float base dtype.
        base_f32 = np.ones((2, 2), dtype=np.float32) * 3.0
        int_result = terrain._apply_local_relief(
            base_f32,
            np.array([[2, -1], [4, 5]], dtype=np.int32),
            np.array([[1, 0], [1, 1]], dtype=np.int64),
            np.array([[True, True], [False, True]], dtype=bool),
        )
        self.assertEqual(int_result.dtype, np.float32)
        np.testing.assert_array_equal(int_result, np.array([[5.0, 3.0], [3.0, 8.0]], dtype=np.float32), strict=True)

    def test_validation_rejects_invalid_inputs_and_overflow(self):
        """Partial patch, missing mask, bad rank/shape/dtype, non-finite, out-of-range weight, and overflow fail."""
        base = np.zeros((3, 4), dtype=np.float64)
        delta = np.ones((3, 4), dtype=np.float64)
        weight = np.full((3, 4), 0.5, dtype=np.float64)
        mask = np.ones((3, 4), dtype=bool)

        bad_nan = np.zeros((3, 4), dtype=np.float64)
        bad_nan[2, 3] = np.nan
        bad_inf = np.zeros((3, 4), dtype=np.float64)
        bad_inf[0, 0] = np.inf
        bad_ninf = np.zeros((3, 4), dtype=np.float64)
        bad_ninf[1, 2] = -np.inf
        weight_neg = np.full((3, 4), 0.5, dtype=np.float64)
        weight_neg[0, 1] = -0.01
        weight_gt1 = np.full((3, 4), 0.5, dtype=np.float64)
        weight_gt1[2, 0] = 1.01

        overflow_base = np.full((2, 2), np.finfo(np.float32).max, dtype=np.float32)
        overflow_delta = np.full((2, 2), np.finfo(np.float32).max, dtype=np.float32)
        overflow_weight = np.ones((2, 2), dtype=np.float32)
        overflow_mask = np.array([[True, False], [False, False]], dtype=bool)

        cases = [
            ('partial_delta_only', (base, delta, None, mask)),
            ('partial_delta_only_no_mask', (base, delta, None, None)),
            ('partial_weight_only', (base, None, weight, mask)),
            ('partial_weight_only_no_mask', (base, None, weight, None)),
            ('missing_allowed_mask', (base, delta, weight, None)),
            ('base_1d', (np.zeros(12, dtype=np.float64), delta, weight, mask)),
            ('base_3d', (np.zeros((1, 3, 4), dtype=np.float64), delta, weight, mask)),
            ('base_int_dtype', (np.zeros((3, 4), dtype=np.int32), delta, weight, mask)),
            ('base_bool_dtype', (np.zeros((3, 4), dtype=bool), delta, weight, mask)),
            ('delta_1d', (base, np.ones(12, dtype=np.float64), weight, mask)),
            ('delta_3d', (base, np.ones((3, 4, 1), dtype=np.float64), weight, mask)),
            ('delta_shape_mismatch', (base, np.ones((3, 5), dtype=np.float64), weight, mask)),
            ('weight_shape_mismatch', (base, delta, np.ones((4, 3), dtype=np.float64), mask)),
            ('mask_shape_mismatch', (base, delta, weight, np.ones((2, 4), dtype=bool))),
            ('delta_bool_dtype', (base, np.ones((3, 4), dtype=bool), weight, mask)),
            ('weight_bool_dtype', (base, delta, np.ones((3, 4), dtype=bool), mask)),
            ('delta_complex_dtype', (base, np.ones((3, 4), dtype=np.complex128), weight, mask)),
            ('weight_string_dtype', (base, delta, np.full((3, 4), '0.5'), mask)),
            ('delta_object_dtype', (base, np.full((3, 4), 1.0, dtype=object), weight, mask)),
            ('mask_uint8_dtype', (base, delta, weight, np.ones((3, 4), dtype=np.uint8))),
            ('mask_float_dtype', (base, delta, weight, np.ones((3, 4), dtype=np.float64))),
            ('mask_1d', (base, delta, weight, np.ones(12, dtype=bool))),
            ('base_nan', (bad_nan, delta, weight, mask)),
            ('base_inf', (bad_inf, delta, weight, mask)),
            ('delta_nan', (base, bad_nan, weight, mask)),
            ('delta_ninf', (base, bad_ninf, weight, mask)),
            ('weight_nan', (base, delta, bad_nan, mask)),
            ('weight_inf', (base, delta, bad_inf, mask)),
            ('weight_negative', (base, delta, weight_neg, mask)),
            ('weight_above_one', (base, delta, weight_gt1, mask)),
            ('overflow_pos_float32', (overflow_base, overflow_delta, overflow_weight, overflow_mask)),
            ('overflow_neg_float32', (-overflow_base, -overflow_delta, overflow_weight, overflow_mask)),
        ]
        for label_name, args in cases:
            with self.subTest(case=label_name):
                with self.assertRaises(ValueError):
                    terrain._apply_local_relief(*args)

    def test_input_non_mutation_repeatability_and_baseline_recovery(self):
        """Inputs remain untouched (even read-only), active calls repeat exactly, and removal recovers base."""
        base = np.array([[1.0, -2.5, 4.0], [0.5, 3.25, -1.75]], dtype=np.float64)
        delta = np.array([[0.75, -1.25, 2.0], [-0.5, 1.5, 0.25]], dtype=np.float64)
        weight = np.array([[0.25, 0.5, 1.0], [0.0, 0.8, 0.4]], dtype=np.float64)
        mask = np.array([[True, True, False], [True, True, True]], dtype=bool)
        snapshots = [arr.copy() for arr in (base, delta, weight, mask)]
        for arr in (base, delta, weight, mask):
            arr.flags.writeable = False

        first = terrain._apply_local_relief(base, delta, weight, mask)
        second = terrain._apply_local_relief(base, delta, weight, mask)
        np.testing.assert_array_equal(first, second, strict=True)
        for arr, expected in zip((base, delta, weight, mask), snapshots, strict=True):
            np.testing.assert_array_equal(arr, expected, strict=True)

        recovered = terrain._apply_local_relief(base)
        self.assertIs(recovered, base)
        np.testing.assert_array_equal(recovered, snapshots[0], strict=True)


if __name__ == '__main__':
    unittest.main()
