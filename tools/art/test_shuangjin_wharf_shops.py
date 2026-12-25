"""Check the two storefront post sections at Twin-Ford in exported cm.

The contacts are at the backs of vertical iron plates. Treating a hanging
rack like a table on the ground misses a detached or reversed bracket.
"""
from collections import Counter
from functools import lru_cache
from itertools import product
from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / p) for p in ('tools/art','tools/dcc','tools/ue_import','quality-gates')]

import assemble_shuangjin as assembly
from build_shuangjin_scenes import terrain
from regions.shuangjin.d1 import shop_sites
import shuangjin_common as sj
from shuangjin_street_levels import WEST_RIBBONS
from test_shuangjin_cartway import pierces
from test_shuangjin_d5_a import _bvh_tris_intersect
from test_shuangjin_floors import triangles
from test_shuangjin_sites import catalog, closed_shell, mesh, placements, surface, world
from test_shuangjin_wharf_gardens import corridors, intrusions


USES = {
    'Shipwright': {5,14,20}, 'SailLoft': {5,12},
    'NetMending': {6,10,17}, 'FishCuring': {6,11},
    'CargoClerk': {8,13}, 'FreightDepot': {8,16},
    'RopeMaker': {7,9,18}, 'WharfStore': {8,15,19},
}


def _bounds(r):
    """Conservative world AABB, including offset pivots."""
    lo,hi = np.reshape(catalog()[r['variant']]['boundsCm'],(2,3))
    corners = world(list(product(*zip(lo,hi))),r)
    return corners.min(0)-.1, corners.max(0)+.1


def _rig(members):
    for sector,kind,start,end,radius in members:
        a,b = np.array(start),np.array(end)
        d = np.linalg.norm(b-a)
        z = (b-a)/d
        x = np.cross(z,[1,0,0] if abs(z[0])<.75 else [0,1,0])
        x /= np.linalg.norm(x)
        projection = np.stack((x,np.cross(z,x),z)).T
        yield sector,kind,a,b,radius,projection,d


class QuayShops(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layout = sj.load_layout()
        cls.rows = placements(1)
        cls.lots = {r['id']:r for r in cls.layout['Lots']}
        cls.displays = {k:r for k,r in cls.rows.items()
                        if r['variant'].startswith('SM_Trade_QuayShop_')}

    @classmethod
    @lru_cache(maxsize=64)
    def pose(cls,key):
        r = cls.rows[key]
        return {s:world(f,r) for s,f in triangles(mesh(r['variant'])) if f.size}

    def test_addresses_and_lettering(self):
        expected = {f'Display{n:03}_{shop_sites.NAMES[i-1]}':f'SM_Trade_QuayShop_{i:02}'
                    for n,series in shop_sites.FITTINGS.items() for i in series}
        self.assertEqual({k:r['variant'] for k,r in self.displays.items()},expected)
        self.assertEqual(len(expected),100)
        counts = Counter(expected.values())
        self.assertEqual(counts,{f'SM_Trade_QuayShop_{i:02}':n for i,n in enumerate(
            (5,5,4,12,5,2,6,5,5,3,1,6,5,3,5,6,4,6,4,8),1)})
        shops = {k for k in sj.WHARF_LOTS if self.lots[k]['storefrontFrame']}
        self.assertEqual(len(shops),51)
        self.assertEqual({r['ownerId'] for r in self.displays.values()},
                         shops | {f'BLD_D1_{i:03}' for i in (45,46,49,55)})
        for key,r in self.displays.items():
            n = int(r['variant'][-2:])
            owner = r['ownerId']
            self.assertEqual(r['supportId'],owner+'_Front',key)
            self.assertEqual(key[:10],'Display'+owner[-3:])
            self.assertEqual(r['layer'],'Functional')
            self.assertFalse(r['shelteredInterior'])
            if n>4:
                self.assertIn(n,USES[self.lots[owner]['use']],key)
        boards = {int(k[-3:]):self.rows[k+'_Sign'] for k in sj.WHARF_LOTS if k+'_Sign' in self.rows}
        self.assertEqual(set(boards),set(shop_sites.BOARDS))
        for n,r in boards.items():
            lot = self.lots[r['ownerId']]
            self.assertEqual(r['variant'],f'SM_Trade_Sign_{shop_sites.BOARDS[n]:02}')
            self.assertEqual(r['supportId'],lot['id'])
            gap = lot['footprintCm'][1][0]-17-(210 if lot['storefrontFrame'] else 165)
            self.assertGreaterEqual(gap-catalog()[r['variant']]['spanCm'][0],32)

    def test_closure_and_moving_hems(self):
        for stem in sorted({r['variant'] for r in self.displays.values()}):
            with self.subTest(model=stem):
                num = int(stem[-2:])
                fb = mesh(stem)
                self.assertTrue(closed_shell(fb.render_polys))
                self.assertTrue(fb.collision_hulls)
                self.assertTrue(all(k.startswith('UBX_') for k in fb.collision_hulls))
                self.assertEqual(fb.material_names,
                                 ['TimberWrap','TradeClamp','StreetDressingClamp','JoineryClamp'])
                self.assertEqual(set(fb.poly_material_indices),set(range(4)))
                top = np.array([fb.sockets_cm[f'SOCKET_{stem}_Top']])
                faces = dict(triangles(fb))['visible']
                np.testing.assert_allclose(surface(faces,top,4),top[:,2],atol=.01,rtol=0)
                moving = num in (1,2,3,4,12)
                self.assertEqual(catalog()[stem]['fabric'],moving)
                tags = ['M02','W09'] if num==12 else ['M03','W09','W07'] if moving else []
                for r in self.displays.values():
                    if r['variant']==stem:
                        self.assertEqual(r['motionIds'],tags,r['id'])
                if moving:
                    red = np.asarray(fb.color_layers['WindWeights']).reshape(-1,3,4)[:,:,0]
                    self.assertGreater(red.max(),.95)
                    self.assertFalse(red[np.array(fb.poly_material_indices)!=2].any())

    def test_each_shoe_is_mortised_into_its_column(self):
        for key,r in self.displays.items():
            stem = r['variant']
            index = int(stem[-2:])
            front = self.rows[r['supportId']]
            self.assertEqual(front['yawDeg'],r['yawDeg'],key)
            fb = mesh(stem)
            seats = ['Support','Other'] if index<=4 else ['Support']
            local = np.array([fb.sockets_cm[f'SOCKET_{stem}_{side}'] for side in seats])
            points = local+r['offsetCm']
            np.testing.assert_allclose(world(local,r),world(points,front),atol=.01,rtol=0)
            np.testing.assert_allclose(points[0],shop_sites.seat(index),atol=.01,rtol=0)
            if len(points)>1:
                np.testing.assert_allclose(points[1],points[0]*[-1,1,1],atol=.01,rtol=0)
            # Turn the post outward normal into +Z. Check a vertical
            # line of three fasteners through each iron shoe.
            anchors = np.vstack([points+[0,0,d] for d in (-14,0,14)])
            post = dict(triangles(mesh(front['variant'])))['visible']
            q = anchors[:,[0,2,1]]*[1,1,-1]
            bite = surface(post[:,:,[0,2,1]]*[1,1,-1],q,10)-q[:,2]
            self.assertTrue(np.all((bite>1.2)&(bite<3.5)),(key,bite))
            # Probe back through the actual iron plate in the other direction.
            plate = dict(triangles(fb))['visible'] + r['offsetCm']
            q = anchors[:,[0,2,1]]*[1,-1,1]
            rear = surface(plate[:,:,[0,2,1]]*[1,-1,1],q,2)
            np.testing.assert_allclose(rear,q[:,2],atol=.01,rtol=0,err_msg=key)
            if index in (12,13,15):
                self.assertFalse(pierces(plate,(-187,-24.5,93,-121,24.5,100)),key)

    def test_shop_openings_cartways_and_overhead_cables(self):
        links = [dict(link,pointsCm=WEST_RIBBONS.get(link['id'],link['pointsCm']))
                 for link in self.layout['Links']]
        runs = list(corridors(dict(Links=links)))
        ties = assembly.garland_ties(self.layout,self.rows,catalog(),terrain()*1.28+32768)
        rig = list(_rig(assembly.rig_members(ties)))
        for key,r in self.displays.items():
            for kind,faces in self.pose(key).items():
                with self.subTest(fitting=key,skin=kind):
                    local = dict(triangles(mesh(r['variant'])))[kind] + r['offsetCm']
                    self.assertFalse(pierces(local,(-120,-300,-1,120,0,320)))
                    self.assertEqual(list(intrusions(runs,faces)),[])
                    lo,hi = faces.min((0,1)),faces.max((0,1))
                    for sector,name,a,b,radius,mat,length in rig:
                        if ((np.minimum(a,b)-radius>hi).any() or
                                (np.maximum(a,b)+radius<lo).any()):
                            continue
                        bounds = (-radius,-radius,0,radius,radius,length)
                        self.assertFalse(pierces((faces-a)@mat,bounds),(sector,name,a,b))

    def test_trim_clears_houses_lamps_stock_and_other_fittings(self):
        # The supporting storefront is the only permitted bearing.
        keys = [k for k,r in self.rows.items()
                if not r['variant'].startswith(('SM_Street_','SM_Shuangjin','SM_Canal_'))]
        boxes = np.array([_bounds(self.rows[k]) for k in keys])
        for key,r in self.displays.items():
            lo,hi = _bounds(r)
            near = ((boxes[:,0]<hi)&(boxes[:,1]>lo)).all(1)
            for i in np.flatnonzero(near):
                other = keys[i]
                if other==r['supportId'] or other in self.displays and other<=key:
                    continue
                for kind,tri in self.pose(other).items():
                    close = ((tri.min(1)<hi)&(tri.max(1)>lo)).all(1)
                    if close.any():
                        self.assertFalse(_bvh_tris_intersect(self.pose(key)[kind],tri[close]),
                                         (key,other,kind))


if __name__ == '__main__':
    unittest.main()
