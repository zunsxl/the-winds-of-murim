"""D1 cargo junks. Check the shipped geometry and the two live mooring paths.

Units here are Unreal centimetres. The actor uses a waterline pivot and
six cylinders per line. Model the stationary and extreme poses without
requiring a map, a renderer or engine-side simulation.
"""

from collections import Counter
from itertools import product
from pathlib import Path
import json
import math
import sys
import unittest

import numpy as np
from scipy.spatial.transform import Rotation

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/p) for p in ('tools/art','tools/dcc','tools/ue_import','quality-gates')]

from build_shuangjin_materials_vfx import binding
import shuangjin_common as sj
from test_shuangjin_d5_a import _bvh_tris_intersect
from test_shuangjin_floors import triangles
from test_shuangjin_sites import catalog, closed_shell, mesh, mesh_parts, placements, world


JUNKS = {f'SM_Vessel_Junk_{i:02}': panels for i,panels in enumerate((9,15,17,16),1)}
MOTION = json.loads((ROOT/'Content/Data/ShuangjinMotion.json').read_bytes())
# MurimMotionModel::MaxBerthTiltDeg and MurimBerthActor's stationary envelope.
TILT = 1.5
HEAVE = 15


def poses(berth):
    for heave,pitch,roll in product((0,-HEAVE,HEAVE), (0,-TILT,TILT), (0,-TILT,TILT)):
        rot = Rotation.from_euler('ZYX',[berth['yawDeg'],-pitch,-roll],degrees=True).as_matrix()
        yield (heave,pitch,roll),rot,np.array(berth['centerCm'])+[0,0,heave]


def overlaps_rope(faces,a,b):
    """Separating-axis test against a square enclosing a 3.5 cm rope section."""
    axis = b-a
    unit = axis/np.linalg.norm(axis)
    left = np.array([-unit[1],unit[0],0])
    left /= np.linalg.norm(left)
    frame = np.array((unit,left,np.cross(unit,left)))
    half = np.array([np.linalg.norm(axis)*.5,3.5,3.5])
    points = (faces-(a+b)*.5)@frame.T
    # The three box axes discard most of the rig.
    inside = points[((points.min(1)<half)&(points.max(1)>-half)).all(1)]
    if not len(inside):
        return False
    # Each remaining face supplies its normal and nine edge cross products.
    edges = np.roll(inside,1,axis=1)-inside
    normals = np.cross(edges[:,0],edges[:,1])[:,None,:]
    cross = np.cross(edges[:,:,None,:],np.eye(3)).reshape(len(inside),9,3)
    axes = np.concatenate((normals,cross),axis=1)
    radii = abs(axes)@half
    projection = inside@axes.transpose(0,2,1)
    separate = (projection.min(1)>radii+1e-8)|(projection.max(1)<-radii-1e-8)
    return not separate.any(1).all()


def line_segments(berth,start,side,r,origin):
    # Work in the boat frame. Sag is vertical in the world frame.
    end = (berth['shore'+side+'Cm']-origin)@r
    f = np.arange(7)[:,None]/6
    points = (1-f)*start+f*end-4*f*(1-f)*MOTION['ropeSagCm']*r[2]
    # Allow the rope to bear on its own wrapped bitt at the starting pin.
    points[0] += 25*(points[1]-start)/np.linalg.norm(points[1]-start)
    return zip(points,points[1:])


class TestWharfJunks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layout = sj.load_layout()
        cls.boats = {b['id']:b for b in cls.layout['Berths'] if b['design'] in JUNKS}
        cls.rows = placements(1)

    def test_berths_and_live_sockets(self):
        self.assertEqual(len(self.layout['Berths']),84)
        self.assertEqual(set(self.boats),{f'BRTH_{i:03}' for i in range(1,13)})
        self.assertEqual(Counter(b['design'] for b in self.boats.values()),{k:3 for k in JUNKS})
        for key,b in self.boats.items():
            with self.subTest(berth=key):
                name = b['design']
                row = self.rows[key]
                spec = catalog()[name]
                self.assertEqual((row['variant'],row['locationCm'],row['yawDeg'],row['loadId']),
                                 (name,b['centerCm'],b['yawDeg'],b['loadId']))
                self.assertEqual((spec['pivot'],row['locationCm'][2]),('Waterline',0))
                self.assertEqual(row['motionIds'],['M06','M07','M08'])
                self.assertEqual(row['waterSetting'],b['waterSetting'])
                length,beam,_ = spec['spanCm']
                for label,dx in (('LineA',-.35),('LineB',.35),('RigRoot',0)):
                    pin = mesh(name).sockets_cm[f'SOCKET_{name}_{label}']
                    np.testing.assert_allclose(pin,[dx*length,0,round(beam*.4)],atol=.01)
                    np.testing.assert_allclose(pin,spec['sockets'][label],atol=.01)
                for side in 'AB':
                    peg = f'{key}_Bollard{side}'
                    np.testing.assert_allclose(catalog()['SM_Street_D1_Connections']['sockets'][peg],
                                               b['shore'+side+'Cm'],atol=.01)

    def test_closed_courses_sails_and_deck_loads(self):
        for name in JUNKS:
            with self.subTest(boat=name):
                fb = mesh(name)
                points = np.asarray(fb.render_verts_m)*100
                faces = np.asarray(fb.render_polys)
                stock = catalog()[name]
                self.assertLessEqual(len(faces),68000)
                self.assertEqual(fb.material_names,stock['slots'])
                self.assertEqual(set(fb.poly_material_indices),set(range(6)))
                self.assertGreater(len(fb.collision_hulls),4)
                self.assertTrue(all(k.startswith('UCX_'+name+'_') for k in fb.collision_hulls))
                np.testing.assert_allclose(np.r_[points.min(0),points.max(0)],stock['boundsCm'],atol=.06)
                self.assertTrue(closed_shell(faces))
                for group in mesh_parts(fb):
                    f = faces[group]
                    a,b,c = (points[f]-points[f[0,0]]).transpose(1,0,2)
                    self.assertGreater(np.sum(a*np.cross(b,c)),.001,(name,group[0]))

    def test_only_the_free_cloth_moves(self):
        for name,count in JUNKS.items():
            with self.subTest(boat=name):
                fb = mesh(name)
                xyz = np.asarray(fb.render_verts_m)*100
                faces = np.asarray(fb.render_polys)
                colours = np.asarray(fb.color_layers['WindWeights']).reshape(-1,3,4)
                weights = colours[:,:,0]
                fabric = [binding(catalog()[name],s)[1]=='StreetFabric' for s in fb.material_names]
                self.assertFalse(weights[~np.asarray(fabric)[fb.poly_material_indices]].any())
                _,first,inverse = np.unique(faces.ravel(),return_index=True,return_inverse=True)
                rgba = colours.reshape(-1,4)
                np.testing.assert_array_equal(rgba,rgba[first][inverse.reshape(-1)])
                cuts = list(mesh_parts(fb))
                panels = [i for i,p in enumerate(cuts) if weights[p].max()>.001]
                self.assertEqual(len(panels),count)
                self.assertAlmostEqual(weights.max(),.79,places=5)
                t = xyz[faces]
                lo = np.array([t[p].min((0,1)) for p in cuts])
                hi = np.array([t[p].max((0,1)) for p in cuts])
                for i in panels:
                    p = cuts[i]
                    self.assertEqual(weights[p].min(),0)
                    # Attachment edges meet their battens. Check the free
                    # centre of each moving panel against the rest of the rig.
                    belly = t[p[weights[p].min(1)>.008]]
                    self.assertGreater(len(belly),0)
                    near = np.flatnonzero(((hi>lo[i])&(lo<hi[i])).all(1))
                    for j in near:
                        if j!=i:
                            self.assertFalse(_bvh_tris_intersect(belly,t[cuts[j]]),(name,i,j))

    def test_lines_clear_both_rails(self):
        self.assertLessEqual(max(MOTION['amplitudeCm']),HEAVE)
        for name in JUNKS:
            fb = mesh(name)
            t = np.asarray(fb.render_verts_m)[np.asarray(fb.render_polys)]*100
            lo,hi = t.min(1),t.max(1)
            for key,b in self.boats.items():
                if b['design']!=name:
                    continue
                for side in 'AB':
                    start = np.asarray(fb.sockets_cm[f'SOCKET_{name}_Line{side}'])
                    with self.subTest(boat=key,side=side):
                        for pose,r,origin in poses(b):
                            for a,z in line_segments(b,start,side,r,origin):
                                # sqrt(2) times the enclosing half-width.
                                near = ((lo<np.maximum(a,z)+5)&(hi>np.minimum(a,z)-5)).all(1)
                                if near.any():
                                    self.assertFalse(overlaps_rope(t[near],a,z),pose)

    def test_slung_load_clears_the_first_boat(self):
        # The first jib is the one piece of loading gear projecting into
        # a stationary vessel envelope. The actual load must clear the sail.
        b = self.boats['BRTH_001']
        crane = self.rows['Receiving_Crane']
        hull = mesh(b['design'])
        points = np.array(hull.render_verts_m)*100
        indices = np.array(hull.render_polys)
        length,beam,span = catalog()[b['design']]['spanCm']
        tilt = math.sin(math.radians(TILT))
        xy,z = span*tilt+8,(length+beam)*.5*tilt+HEAVE+8
        pad = np.array([xy,xy,z])
        for kind,local in triangles(mesh(crane['variant'])):
            t = world(local.reshape(-1,3),crane).reshape(-1,3,3)
            faces = points[indices]+b['centerCm']
            near = ((faces.min(1)-pad<t.max((0,1)))&(faces.max(1)+pad>t.min((0,1)))).all(1)
            self.assertTrue(near.any())
            for pose,r,origin in poses(b):
                moving = (points@r.T+origin)[indices[near]]
                self.assertFalse(_bvh_tris_intersect(moving,t),(kind,pose))
