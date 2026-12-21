"""T-TOOL-35. Reload the D3 street and door geometry in project Python."""
from pathlib import Path
import sys
import unittest

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/'tools/dcc'), str(ROOT/'tools/art')]
import build_shuangjin_doors as doors
import shuangjin_common as sj
from shuangjin_street_levels import WEST_RIBBONS
from lint_art import inspect_fbx_extended
from test_shuangjin_floors import triangles, intersections
from test_shuangjin_d5_foundation import ray_top_z, h16_diagonals_cm


class CustomsFoundation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.city = sj.load_layout()
        cls.catalog = sj.load_catalog()
        cls.lots = {r['id']: r for r in cls.city['Lots'] if r['districtId'].startswith('D3_')}
        cls.street = inspect_fbx_extended(ROOT/cls.catalog['SM_Street_D3_Connections']['mesh'])
        cls.faces = dict(triangles(cls.street))
        with Image.open(ROOT/'Staging/Terrain/T_Shuangjin_H16.png') as image:
            cls.h = (np.asarray(image).astype(float)-32768)/1.28

    def test_room_clearance(self):
        rooms = [r for r in self.city['Spaces'] if r['buildingId'] in self.lots]
        self.assertEqual((len(self.lots), len(rooms)), (60, 122))
        self.assertLessEqual(len(self.faces['visible']), 280000)
        for kind, faces in self.faces.items():
            self.assertFalse(list(intersections(faces, self.lots.values())), kind)
        for room in rooms:
            lot = self.lots[room['buildingId']]
            a,b,z,c,d,_ = room['clearBoxCm']
            for u in np.linspace(a,c,1+int(np.ceil((c-a)/50))):
                for v in np.linspace(b,d,1+int(np.ceil((d-b)/50))):
                    x,y,floor = sj.transform_cm((u,v,z), lot['centerCm'], lot['yawDeg'])
                    self.assertLess(max(h16_diagonals_cm(self.h,x,y)), floor, room['id'])

    def test_sweeps(self):
        limits = self.city['DoorsIndex']['variants']
        leaves, bounds = {}, {}
        rows = [r for r in self.city['Doors'] if r['buildingId'] in self.lots]
        self.assertEqual(len(rows), 60)
        for row in rows:
            lot = self.lots[row['buildingId']]
            stem, variant = lot['design'], row['variant']
            if variant not in leaves:
                mesh = inspect_fbx_extended(ROOT/self.catalog[f'SM_Door_{variant}_01']['mesh'])
                (verts,_), = mesh.collision_hulls.values()
                points = np.asarray(verts)*100
                leaves[variant] = points.min(0), points.max(0)
            if stem not in bounds:
                parts = [stem] if stem in self.catalog else [stem+'_Ext', stem+'_Int']
                boxes = [doors.envelope(inspect_fbx_extended(ROOT/self.catalog[k]['mesh'])) for k in parts]
                bounds[stem] = [np.vstack(axis) for axis in zip(*boxes)]
            p = sj.local_cm(row['locationCm'], lot['centerCm'], lot['yawDeg'])
            stops = doors.mounted_stops(lot,row,self.city,limits)
            with self.subTest(door=row['doorId']):
                width = doors.sweep(row,limits[variant],tuple(b-p for b in bounds[stem]),leaves[variant],stops)
                self.assertGreaterEqual(width,160)

    def test_street_rises(self):
        routes = [r for r in self.city['Links'] if r['ownerId']=='D3'
                  and r['kind'] in ('street','alley','quay','stair_street')]
        self.assertEqual(len(routes),7)
        faces = self.faces['collision']
        lo,hi = faces.min(1), faces.max(1)
        for route in routes:
            path = np.asarray(WEST_RIBBONS.get(route['id'],route['pointsCm']))
            with self.subTest(route=route['id']):
                heights = []
                for a,b in zip(path,path[1:]):
                    for x,y,z in np.linspace(a,b,1+int(np.ceil(np.linalg.norm(b-a)/25))):
                        top = ray_top_z(faces,lo,hi,x,y)
                        land = max(h16_diagonals_cm(self.h,x,y))
                        heights.append(land if top is None else max(top,land))
                delta = abs(np.diff(heights))
                self.assertLessEqual(delta.max(),18,delta.argmax())

    def test_open_space_walks(self):
        # 2 m cross-sections of the six reserved approaches, in world cm.
        faces = self.faces['collision']
        lo,hi = faces.min(1), faces.max(1)
        for name,x,y in (
            ('cart lane', -1350,-20200), ('ceremonial axis', -4200,-18200),
            ('transfer court', -1850,-18800), ('exchange plaza', 2600,-24200),
            ('guildhall west court', 400,-21400), ('north turnaround', -1140,-25700),
        ):
            with self.subTest(boundary=name):
                levels = []
                for u in range(x-100,x+101,10):
                    top = ray_top_z(faces,lo,hi,u,y)
                    land = max(h16_diagonals_cm(self.h,u,y))
                    levels.append(max(land,top) if top is not None else land)
                self.assertLessEqual(np.ptp(levels),18)

    def test_apron_steps(self):
        faces = self.faces['collision']
        lo,hi = faces.min(1), faces.max(1)
        sockets = self.catalog['SM_Street_D3_Connections']['sockets']
        for n in (37,38,*range(51,59)):
            key = f'BLD_D3_{n:03d}'
            sill = sockets['Sill_'+key]
            run = {37:292,38:254}.get(n,160)
            levels = [sill[2]]
            for d in range(5,run,5):
                x,y,_ = sj.transform_cm((0,-d,0),sill,self.lots[key]['yawDeg'])
                top = ray_top_z(faces,lo,hi,x,y)
                self.assertIsNotNone(top,key)
                levels.append(max(top,*h16_diagonals_cm(self.h,x,y)))
            self.assertLessEqual(abs(np.diff(levels)).max(),18,key)

    def test_clamped_banks_and_protected_pads(self):
        from test_shuangjin_d5_foundation import _load_lfs_blob_at_commit
        from tools.terrain import generate_shuangjin_terrain as terrain
        base = _load_lfs_blob_at_commit('Staging/Terrain/T_Shuangjin_H16.png',
                                        'ad81e48068828a64d378c487437f148b303ef50f')
        with Image.open(base) as image:
            old = (np.asarray(image).astype(float)-32768)/1.28
        y,x = np.mgrid[-504:505,-504:505]
        allowed = np.zeros_like(x,dtype=bool)
        for a,b,c,d in ((142,150,-270,-150),(-78,-64,-250,-205)):
            inside = (x>a)&(x<b)&(y>c)&(y<d)
            allowed |= inside
            def peak(h):
                return np.hypot(*np.gradient(h))[inside].max()
            self.assertLess(peak(self.h),peak(old))
        for n in range(51,59):
            sl,_,cells = terrain.lot_field(x,y,self.lots[f'BLD_D3_{n:03d}'])
            allowed[sl] |= cells
        for cx,cy,w,d in ((-2080,-19850,260,420),(-2320,-18400,58,270),(-895,-21970,58,270)):
            allowed |= (abs(x*100-cx)<w+100)&(abs(y*100-cy)<d+100)
        protected = terrain._protected_routes(x,y,self.city)
        sl,_,cells = terrain.lot_field(x,y,self.lots['LM_CustomsHouse'])
        protected[sl] |= cells
        self.assertFalse(((self.h!=old)&(~allowed|protected)).any())
