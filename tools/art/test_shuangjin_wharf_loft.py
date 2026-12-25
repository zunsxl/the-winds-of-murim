"""Follow Rib Walk through the staged net loft. Distances in world centimetres."""

from functools import lru_cache
from itertools import combinations
from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/path) for path in ('tools/art', 'tools/dcc', 'tools/ue_import', 'quality-gates')]

import assemble_shuangjin as assembly
import shuangjin_common as sj
from test_shuangjin_cartway import pierces
from test_shuangjin_d5_a import _bvh_tris_intersect
from test_shuangjin_floors import triangles
from test_shuangjin_sites import catalog, closed_shell, feet, mesh, placements, surface, world


HALL = 'CONN_D1_134'
FLOOR = 'Street_D1'
RIB = 'LNK_D1_RibWalk'
WORK = ('Seine', 'Drift', 'Tender', 'Shuttles', 'Reel', 'Creels')
BAYS = {f'NetLoft_{name}': f'SM_Trade_NetLoft_{n:02}' for n,name in enumerate(WORK, 1)}
LAMPS = {f'NetLoft_Light{i}' for i in range(1, 7)}


class NetLoft(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = placements(1)
        cls.city = sj.load_layout()
        cls.goods = {k:r for k,r in cls.rows.items() if k.startswith('NetLoft_')}
        cls.cover, = [r for r in cls.city['Cover'] if r['ownerId']==HALL]

    @classmethod
    @lru_cache(maxsize=36)
    def pose(cls, key):
        r = cls.rows[key]
        return {s:world(f,r) for s,f in triangles(mesh(r['variant'])) if f.size}

    def test_open_arcade_and_twelve_fixtures(self):
        hall, = [r for r in self.city['Connectives'] if r['id']==HALL]
        self.assertEqual((hall['design'],hall['linkId']),('SM_Conn_MarketArcade_12',RIB))
        self.assertEqual(self.rows[HALL]['locationCm'],[-12870,-16975,203])
        self.assertEqual(self.rows[HALL]['yawDeg']%360,270)
        self.assertEqual(hall['headroomClearCm'],360)
        self.assertEqual(self.cover['kind'],'Arcade')
        self.assertEqual(self.cover['boxCm'],[-13350,-17855,202,-12390,-16095,639])
        low,high = np.reshape(self.cover['boxCm'],(2,3))
        self.assertEqual(self.goods.keys(),BAYS.keys() | LAMPS)
        for key,row in self.goods.items():
            with self.subTest(key=key):
                stem = row['variant']
                self.assertEqual(row['ownerId'],HALL)
                self.assertEqual(row['connectorIds'],[RIB])
                self.assertTrue(row['shelteredInterior'])
                self.assertEqual(row['materialClass'],'Dry')
                if key in BAYS:
                    self.assertEqual(stem,BAYS[key])
                    self.assertEqual(row['supportId'],FLOOR)
                    self.assertFalse(row['motionIds'])
                    self.assertTrue(closed_shell(mesh(stem).render_polys))
                    self.assertTrue(mesh(stem).collision_hulls)
                else:
                    self.assertEqual(catalog()[stem]['category'],'StreetLantern')
                    self.assertEqual(row['supportId'],HALL)
                verts = self.pose(key)['visible'].reshape(-1,3)
                self.assertTrue((verts>=low-.08).all() and (verts<=high+.08).all())

    def test_bases_stands_and_worktops(self):
        # Probe every bottom edge, including the east row of higher stone shoes.
        # A single point at the centre of the hall misses the fall in the flags.
        for key in (HALL,*BAYS):
            r = self.rows[key]
            with self.subTest(stand=key):
                asset = mesh(r['variant'])
                if key!=HALL:
                    def socket(name):
                        return world([asset.sockets_cm[f"SOCKET_{r['variant']}_{name}"]],r)
                    top = socket('Top')
                    z = surface(self.pose(key)['visible'],top,5)
                    np.testing.assert_allclose(z,top[:,2],atol=.1)
                    probes = [feet(r),socket('Support')]
                else:
                    v = np.asarray(asset.render_verts_m)*100
                    rim = np.unique(v[v[:,2]<3],axis=0)
                    self.assertEqual(len(rim),12*8)
                    probes = [world(rim,r)]
                hits = 0
                for vertices,_ in asset.collision_hulls.values():
                    v = np.asarray(vertices)*100
                    if v[:,2].min()<3:
                        probes.append(world(v[v[:,2]<v[:,2].min()+.08],r))
                        hits += 1
                self.assertGreater(hits,0)
                if key==HALL:
                    self.assertEqual(hits,12)
                p = np.vstack(probes)
                for name,floor in self.pose(FLOOR).items():
                    z = surface(floor,p,5)
                    np.testing.assert_allclose(z,p[:,2],atol=1,err_msg=name)

    def test_fixtures_bear_on_crossbeams_and_stirrups(self):
        ceiling = self.pose(HALL)['visible'][:,::-1]*[1,1,-1]
        for key in sorted(LAMPS):
            with self.subTest(lamp=key):
                v = self.pose(key)['visible'].reshape(-1,3)
                p = v[v[:,2]>v[:,2].max()-.15]*[1,1,-1]
                np.testing.assert_allclose(surface(ceiling,p,5),p[:,2],atol=.15)
                self.assertGreater(v[:,2].min(),203+245)

    def test_both_public_aisles_and_thresholds(self):
        # The two routes reach past the drip lines. Check the complete
        # volumes against the visible FBX and simple collision independently.
        boxes = ((-12970,-17900,205,-12770,-16050,565),
                 (-13400,-17075,205,-12340,-16875,565))
        for key,r in self.rows.items():
            if r['spaceId']:
                continue
            x,y,_ = r['locationCm']
            span = np.linalg.norm(catalog()[r['variant']]['spanCm'][:2])
            if abs(x+12870)>span+530 or abs(y+16975)>span+925:
                continue
            for kind,tri in self.pose(key).items():
                for box in boxes:
                    self.assertFalse(pierces(tri,box),(key,kind,box))
        for box in boxes:
            xs = np.arange(box[0],box[3]+1,10)
            ys = np.arange(box[1],box[4]+1,10)
            p = np.array([[x,y,203] for x in xs for y in ys])
            visible,solid = [surface(self.pose(FLOOR)[kind],p,8) for kind in ('visible','collision')]
            self.assertTrue(np.isfinite(visible).all() and np.isfinite(solid).all())
            np.testing.assert_allclose(visible,solid,atol=1)
            for z in (visible,solid):
                for axis in (0,1):
                    self.assertLessEqual(abs(np.diff(z.reshape(len(xs),-1),axis=axis)).max(),18)

    def test_neighbours_and_clearances(self):
        others = ('BLD_D1_049','BLD_D1_059','BLD_D1_094','Display094_IndigoShade',
                  'LNK_D1_RibWalk_Arc_0_0','LNK_D1_RibWalk_Arc_1_0')
        checks = [*combinations((HALL,*self.goods),2),*((HALL,k) for k in others)]
        for a,b in checks:
            for kind,tri in self.pose(a).items():
                if kind not in self.pose(b):
                    continue
                with self.subTest(a=a,b=b,kind=kind):
                    other = self.pose(b)[kind]
                    if a==HALL and b in LAMPS:
                        other = other-[0,0,.1]  # release the intentional top contact
                    self.assertFalse(_bvh_tris_intersect(tri,other))

    def test_task_lights_and_rain_outlets(self):
        rows = {k:r for d in range(1,7) for k,r in placements(d).items()}
        light = assembly.light_plan(self.city,rows,catalog())
        for key in ('Entry_BLD_D1_028_Lantern','Entry_BLD_D1_027_Lantern'):
            self.assertTrue(light[key]['shadow'])
        for name,work in (('NetLoft_Light3','Shuttles'),('NetLoft_Light5','Tender')):
            pool = light['Entry_'+name]
            self.assertFalse(pool['shadow'])
            self.assertEqual((pool['power'],pool['radius']),(880,410))
            source = np.array(pool['pos'])
            target = np.array(self.rows['NetLoft_'+work]['locationCm'])+[0,0,100]
            self.assertLess(np.linalg.norm(source-target),pool['radius'])
        fx = assembly.local_batches(self.city,rows,catalog())
        low,high = np.reshape(self.cover['boxCm'],(2,3))
        for kind in ('Drip','Splash'):
            sites = [(p,e) for p,e in fx[1,kind]
                     if low[0]-50<p[0]<high[0]+50 and low[1]<p[1]<high[1]]
            self.assertEqual(sorted(p[:2] for p,e in sites),[(-13366,-17295),(-12374,-16655)])
            for p,e in sites:
                self.assertTrue(p[0]+e[0]<low[0] or p[0]-e[0]>high[0])
                self.assertLessEqual(e[0],16)
                self.assertLessEqual(e[1],80)


if __name__ == '__main__':
    unittest.main()
