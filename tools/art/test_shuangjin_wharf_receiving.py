"""D1 transfer from a working pier to the two covered bays, in world cm.

Use both surfaces from the shipped FBXs. The landscape cannot stand in
for the walking surface on a piled jetty, or the street for a shelf.
"""

from collections import Counter
from functools import lru_cache
from itertools import combinations
from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/path) for path in ('tools/art', 'tools/dcc', 'tools/ue_import', 'quality-gates')]

import shuangjin_common as sj
from build_shuangjin_scenes import terrain
from regions.shuangjin.d1.loading_stages import DECK, PILE_TOE, STAGES, piles, wall
from test_shuangjin_cartway import pierces
from test_shuangjin_d5_a import _bvh_tris_intersect
from test_shuangjin_floors import cut, triangles
from test_shuangjin_sites import (
    catalog, closed_shell, feet, landscape, mesh, mesh_parts, placements, surface, world,
)


# From inboard of the signal braziers to the east ends of the court.
# The second quay path turns out around an old pair of square newels.
# The last three transfer runs descend to walk on the lower deck.
RUNS = (
    (-18926,-22600,202, -15694,-22400,522),
    (-18809,-14300,202, -15220,-14100,522),
    (-16212,-22599,202, -16012,-20995,522),
    (-16230,-15498,202, -16030,-14100,522),
    (-16633,-23970,202, -16433,-21015,522),
    (-16705,-15530,202, -16505,-14545,522),
    (-16762,-14595,202, -16562,-13710,522),
    (-16700,-13884,202, -16500,-13093,522),
    (-17104,-22231,189, -16904,-21081,509),
    (-17030,-15546,189, -16830,-14484,509),
    (-16990,-13920,189, -16790,-13108,509),
)

BAYS = ('CONN_D1_132','CONN_D1_133')
EMBANKMENTS = tuple(f'LNK_Port_Embankment_01_{i:02}' for i in range(1,4))


def _projection_distance(face):
    """Distance from the winding spindle, restricted to the treadwheel slab."""
    for limit,sign in ((-256,1),(-128,-1)):
        face = cut(face,1,limit,sign)
        if len(face)<3:
            return np.inf
    p = np.array(face)[:,::2]-[-149,186]
    d = np.roll(p,-1,axis=0)-p
    turns = p[:,0]*d[:,1]-p[:,1]*d[:,0]
    # The axis enters the polygon. Side-on faces can also project
    # to a line segment, in which case use its closest point below.
    if abs(turns.sum())>1e-7 and (np.all(turns>=0) or np.all(turns<=0)):
        return 0.
    along = -(p*d).sum(1)/np.maximum((d*d).sum(1),1e-12)
    return np.linalg.norm(p+d*np.clip(along,0,1)[:,None],axis=1).min()


class WharfReceiving(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = placements(1)
        cls.fittings = {k:r for k,r in cls.rows.items() if k.startswith('Receiving_')}
        cls.goods = {k:r for k,r in cls.fittings.items()
                     if r['variant'].startswith('SM_Trade_Quayside_')}
        cls.cover = {row['ownerId']:row for row in sj.load_layout()['Cover']
                     if row['ownerId'] in BAYS}

    @classmethod
    @lru_cache(maxsize=64)
    def pose(cls,key):
        r = cls.rows[key]
        return {s:world(f,r) for s,f in triangles(mesh(r['variant'])) if f.size}

    def test_delivery(self):
        expected = {k:v for k,v in sj.SITE_TRADES.items() if k.startswith('Receiving_')}
        self.assertEqual({k:r['variant'] for k,r in self.goods.items()},expected)
        totals = Counter(r['variant'] for r in self.goods.values())
        self.assertEqual(totals,{f'SM_Trade_Quayside_{n:02}':1+int(n in (6,10,11))
                                 for n in range(1,13)})
        self.assertEqual(set(self.cover),set(BAYS))
        self.assertEqual(Counter(r['ownerId'] for r in self.fittings.values()),
                         {'D1':13, BAYS[0]:14, BAYS[1]:10})
        for k,r in self.fittings.items():
            self.assertEqual(r['shelteredInterior'],r['ownerId'] in BAYS,k)
            if k in self.goods:
                self.assertEqual(r['supportId'],'Street_D1',k)
            else:
                self.assertEqual(r['supportId'],r['ownerId'],k)

    def test_joinery_and_anchored_fabric(self):
        for k,r in self.goods.items():
            with self.subTest(station=k):
                stem = r['variant']
                obj = mesh(stem)
                self.assertEqual(obj.material_names,[
                    'TimberWrap','TradeClamp','StreetDressingClamp','JoineryClamp'])
                self.assertEqual(set(obj.poly_material_indices),set(range(4)))
                self.assertTrue(closed_shell(obj.render_polys))
                self.assertTrue(obj.collision_hulls)
                self.assertTrue(all(n.startswith('UBX_') for n in obj.collision_hulls))
                p = world([obj.sockets_cm[f'SOCKET_{stem}_Top']],r)
                np.testing.assert_allclose(surface(self.pose(k)['visible'],p,6),p[:,2],atol=.08)
                cloth = stem[-2:] in ('01','02','09')
                self.assertEqual(catalog()[stem]['fabric'],cloth)
                if not cloth:
                    self.assertFalse(r['motionIds'])
                    continue
                motion = ['M01','W09'] if stem.endswith('_01') else ['M03','W09','W07']
                self.assertEqual(r['motionIds'],motion)
                red = np.array(obj.color_layers['WindWeights']).reshape(-1,3,4)[:,:,0]
                self.assertGreater(red.max(),.3)
                self.assertFalse(red[np.asarray(obj.poly_material_indices)!=2].any())

    def test_scale_shelves_lamps_and_covered_work(self):
        for k,r in self.fittings.items():
            with self.subTest(fitting=k):
                posed = self.pose(r['supportId'])
                asset = catalog()[r['variant']]
                if 'Support' in asset['sockets']:
                    p = world([asset['sockets']['Support']],r)
                    probes = np.vstack([p,feet(r)])
                    for kind,tri in posed.items():
                        if kind=='collision' and r['supportId']!='Street_D1':
                            continue
                        np.testing.assert_allclose(surface(tri,probes,6),probes[:,2],atol=1)
                else:
                    # Read a hanging pivot downwards against the girder soffit.
                    self.assertEqual(asset['category'],'StreetLantern')
                    p = world([asset['sockets']['Suspension']],r)*[1,1,-1]
                    ceiling = posed['visible'][:,::-1]*[1,1,-1]
                    np.testing.assert_allclose(surface(ceiling,p,5),p[:,2],atol=.1)
                if r['ownerId'] in self.cover:
                    lower,upper = np.reshape(self.cover[r['ownerId']]['boxCm'],(2,3))
                    verts = self.pose(k)['visible'].reshape(-1,3)
                    self.assertTrue((verts>=lower-.1).all())
                    self.assertTrue((verts<=upper+.1).all())

    def test_piles_bear_on_the_bottom(self):
        """Probe centre and outer rim under every frame, on both H16 diagonals."""
        height = terrain()
        floor = self.pose('Street_D1')
        for index,stage in enumerate(STAGES):
            xx,yy = piles(stage)
            centres = np.array([(x,y,PILE_TOE) for x in xx for y in yy])
            rim = np.vstack([centres+[19*np.cos(a),19*np.sin(a),0]
                             for a in np.arange(10)*np.pi/5])
            self.assertTrue((landscape(height,rim)>PILE_TOE).all(),index)
            for kind,t in floor.items():
                underside = t[:,::-1]*[1,1,-1]
                z = surface(underside,centres*[1,1,-1],2)
                np.testing.assert_allclose(z,-PILE_TOE,atol=.01,err_msg=kind)

    def test_deck_contacts_and_stone_nosings(self):
        floor = self.pose('Street_D1')
        for j,(x0,y0,y1,_,_) in enumerate(STAGES):
            edge,direction = (y0,-1) if j%2 else (y1,1)
            out = np.array([(x,edge,DECK) for x in np.linspace(x0+49,wall(edge)-55,71)])
            quay = np.array([(wall(y),y,DECK) for y in np.linspace(y0+11,y1-11,97)])
            pier = self.pose(f'LNK_Port_FreightPier_{1+j//2:02}_01')
            for kind,t in floor.items():
                with self.subTest(deck=j,skin=kind):
                    # Below the stone post bases the cap is unchanged. Take
                    # the bearing section itself, up to the face of the post.
                    a = np.vstack([self.pose(key)[kind] for key in EMBANKMENTS])
                    cap = a[a[:,:,2].max(1)<190.1]
                    for near,far,bed in (
                        (out-[0,direction*3,0],out+[0,direction*3,0],pier[kind]),
                        (quay-[3,0,0],quay+[11,0,0],cap),
                    ):
                        z = surface(t,near,3)
                        np.testing.assert_allclose(z,DECK,atol=.65)
                        rise = surface(bed,far,24)-z
                        self.assertLessEqual(abs(rise).max(),18.001)
                    if kind=='collision':
                        # The cap's simple hull is 5 cm narrower than its face.
                        # The apron collision must run underneath that lip.
                        for shift in (0,3,6):
                            np.testing.assert_allclose(surface(t,quay+[shift,0,0],3),DECK,atol=.01)

    def test_transfer_aisles_clear_both_surfaces(self):
        for key,r in self.rows.items():
            if r['spaceId']:
                continue
            x,y,_ = r['locationCm']
            span = np.linalg.norm(catalog()[r['variant']]['spanCm'][:2])
            aisles = [box for box in RUNS if x+span>box[0] and x-span<box[3]
                      and y+span>box[1] and y-span<box[4]]
            if not aisles:
                continue
            for kind,tri in triangles(mesh(r['variant'])):
                if not tri.size:
                    continue
                posed = world(tri,r)
                for box in aisles:
                    self.assertFalse(pierces(posed,box),(key,kind,box))

    def test_contacts_with_neighbours(self):
        for a,b in combinations(self.fittings,2):
            self.assertFalse(_bvh_tris_intersect(
                self.pose(a)['visible'],self.pose(b)['visible']),(a,b))
        # Specifically guard the two limits to the rigging bay's westward
        # adjustment and the clearances about the two active ships.
        for key,others in (
            (BAYS[1],('BLD_D1_050',*EMBANKMENTS)),
            ('Receiving_Crane',('BRTH_001','LNK_Port_FreightPier_01_01')),
            ('Receiving_Sail',('BRTH_004','LNK_Port_FreightPier_02_01')),
        ):
            for other in others:
                self.assertFalse(_bvh_tris_intersect(
                    self.pose(key)['visible'],self.pose(other)['visible']),(key,other))

    def test_swept_treadwheel(self):
        obj = mesh('SM_Trade_Quayside_01')
        verts = np.asarray(obj.render_verts_m)*100+[265.141,0,0]
        t = verts[np.array(obj.render_polys)]
        rotating = 0
        for group in mesh_parts(obj):
            xyz = t[group].reshape(-1,3)
            low,high = xyz[:,1].min(),xyz[:,1].max()
            if low>-128 or high<-256:
                continue
            radii = np.linalg.norm(xyz[:,::2]-[-149,186],axis=1)
            if radii.max()<35:
                continue  # journals and winding axle
            if low>=-257 and high<=-127 and radii.max()<=156:
                rotating += 1
                continue
            for face in t[group]:
                self.assertGreater(_projection_distance(face)-155,4.)
        self.assertEqual(rotating,98)


if __name__ == '__main__':
    unittest.main()
