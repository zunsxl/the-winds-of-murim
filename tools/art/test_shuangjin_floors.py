"""SJ022 regression: neither a street nor its simple collision can pave a room.

Run from the repository root with project Python. All values below are cm.
"""
import math
from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/'tools/dcc'), str(ROOT/'tools/art'), str(ROOT/'quality-gates')]
import shuangjin_common as sj
from lint_art import inspect_fbx_extended


def cut(face, axis, limit, direction):
    """Keep direction * (coordinate - limit) >= 0, including edge strikes."""
    result = []
    p = face[-1]
    for q in face:
        dp, dq = direction*(p[axis]-limit), direction*(q[axis]-limit)
        if (dp<0) != (dq<0):
            result.append(p+(q-p)*(dp/(dp-dq)))
        if dq>=0:
            result.append(q)
        p = q
    return result


def intersections(triangles, lots):
    """Clip all candidate triangles to each ground-floor interior."""
    lo,hi = triangles.min(axis=1), triangles.max(axis=1)
    for lot in lots:
        x,y,z = lot['centerCm']
        w,d = -np.array(lot['footprintCm'][0])
        angle = math.radians(lot['yawDeg'])
        c,s = math.cos(angle), math.sin(angle)
        # Stay inside the sole, skirting and jambs. Include cross-district
        # contacts, even when the street and the kit have different owners.
        w -= 20
        d -= 20
        a,b = w*abs(c)+d*abs(s), w*abs(s)+d*abs(c)
        mask = ((lo[:,0]<x+a)&(hi[:,0]>x-a)&(lo[:,1]<y+b)&(hi[:,1]>y-b)
                &(hi[:,2]>z+.1)&(lo[:,2]<z+110))
        if not mask.any():
            continue
        tri = (triangles[mask]-[x,y,z])@np.array([[c,-s,0],[s,c,0],[0,0,1]])
        for face in tri:
            for args in ((0,-w,1),(0,w,-1),(1,-d,1),(1,d,-1),(2,.1,1),(2,110,-1)):
                face = cut(face,*args)
                if not face:
                    break
            if face:
                yield lot['id'], tuple(round(float(i),2) for i in np.mean(face,axis=0))
                break


def triangles(mesh):
    yield 'visible', np.asarray(mesh.render_verts_m)[np.asarray(mesh.render_polys)]*100
    parts = []
    for verts,polys in mesh.collision_hulls.values():
        v = np.array(verts)*100
        for face in polys:
            for j in range(1,len(face)-1):
                parts.append(v[[face[0],face[j],face[j+1]]])
    yield 'collision', np.asarray(parts)


class TestShuangjinFloors(unittest.TestCase):
    def test_edges(self):
        lots = [dict(id='Test',centerCm=[12,8,56],yawDeg=90,footprintCm=[[-120,-120]])]
        # A sliver crosses one side with every vertex outside the room.
        crossing = np.array([[[111,-102,56.3],[130,134,56.3],[99,-103,56.3]]])
        # A broad-phase overlap alone is insufficient.
        near = np.array([[[113,-95,58],[113,-91,58],[108,-99,58]]])
        self.assertTrue(list(intersections(crossing,lots)))
        self.assertFalse(list(intersections(near,lots)))
        self.assertFalse(list(intersections(crossing-[0,0,1],lots)))

    def test_streets_clear_floors(self):
        lots = [lot for lot in sj.load_layout()['Lots'] if lot['kind']=='Modular']
        catalog = sj.load_catalog()
        self.assertTrue(lots)
        for d in range(1,7):
            street = f'SM_Street_D{d}_Connections'
            path = ROOT/catalog[street]['mesh']
            mesh = inspect_fbx_extended(path)
            for kind,faces in triangles(mesh):
                with self.subTest(street=street,kind=kind):
                    self.assertGreater(len(faces),0)
                    self.assertEqual([],list(intersections(faces,lots)))


if __name__=='__main__':
    unittest.main(verbosity=2)
