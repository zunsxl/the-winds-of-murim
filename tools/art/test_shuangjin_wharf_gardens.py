"""Reopen the D1 shade courts, natural roots and grade in centimetres."""
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import pairwise
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/path) for path in ('tools/art', 'tools/dcc', 'tools/ue_import', 'quality-gates')]

import assemble_shuangjin as assembly
from build_shuangjin_scenes import terrain
from lint_art import inspect_fbx_extended
from regions.shuangjin.d1 import garden_sites, wharf_groves
import shuangjin_common as sj
from test_shuangjin_cartway import pierces
from test_shuangjin_floors import triangles
from test_shuangjin_keel_lane import STREET
from test_shuangjin_sites import catalog, closed_shell, feet, landscape, mesh, placements, surface, world


@lru_cache(maxsize=20)
def plant(family):
    group = 'Debris' if family.startswith('Debris_') else 'Foliage'
    return inspect_fbx_extended(ROOT/f'Staging/Meshes/{group}/SM_{family}.fbx')


def corridors(layout):
    """The two-metre cart paths and the four-metre navigable channels."""
    for link in layout['Links']:
        if link['kind'] in ('air','hub'):
            continue
        width = 200 if link['kind']=='canal' else 100
        for a,b in pairwise(np.asarray(link['pointsCm'])):
            length = np.linalg.norm((b-a)[:2])
            if length>0 and min(a[0],b[0]) < -6500:
                yield link['id'],a,b,length,(b-a)[:2]/length,width


def intrusions(runs, posed):
    """Clip actual faces, including those spanning a lane with no vertex inside it."""
    low,high = posed.min((0,1)),posed.max((0,1))
    for key,a,b,length,axis,half in runs:
        if ((low[:2] > np.maximum(a,b)[:2]+half).any()
                or (high[:2] < np.minimum(a,b)[:2]-half).any()):
            continue
        local = posed-a
        along = local[:,:,:2] @ axis
        cross = local[:,:,:2] @ [-axis[1],axis[0]]
        z = local[:,:,2]-along*(b[2]-a[2])/length
        if pierces(np.stack((along,cross,z),axis=2), (0,-half,-2,length,half,320)):
            yield key


class WharfGardens(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layout = sj.load_layout()
        cls.h16 = terrain()
        cls.rows = placements(1)
        cls.beds = {key.removeprefix('WharfGarden_'):row for key,row in cls.rows.items()
                    if key.startswith('WharfGarden_')}
        cls.street = dict(triangles(mesh(STREET)))
        with Image.open(ROOT/'Staging/Terrain/T_Shuangjin_H16.png') as image:
            cls.raw = np.asarray(image,dtype=np.float64)
        cls.trees = {r['id'].removeprefix('Wharf_'):r for r in wharf_groves.canopy(
            cls.rows,catalog(),sj.transform_cm,lambda x,y:assembly.grade(cls.raw,x,y))}

    def test_all_wells_and_flower_displays_installed(self):
        counts = Counter(r['variant'] for r in self.beds.values())
        self.assertEqual(counts,{f'SM_Trade_WharfGarden_{i:02}':n
                                for i,n in enumerate((4,6,4,10,7,17,17),1)})
        self.assertEqual(len(self.trees),91)
        self.assertEqual(set(self.beds) & set(self.trees),set(wharf_groves.WELLS))
        self.assertEqual(len(wharf_groves.WELLS),31)
        for name,n,x,y,z,yaw in garden_sites.BEDS:
            r = self.beds[name]
            self.assertEqual(r['variant'], f'SM_Trade_WharfGarden_{n:02}',name)
            self.assertEqual((r['ownerId'],r['supportId']),('D1','Street_D1'),name)
            self.assertFalse(r['shelteredInterior'])
            center = sj.transform_cm((*garden_sites.CENTERS[n-1],0),(x,y,z),yaw)
            np.testing.assert_allclose(r['locationCm'],center,atol=.001)
            self.assertEqual((r['yawDeg']-yaw)%360,0)
        for stem in counts:
            asset = mesh(stem)
            self.assertTrue(closed_shell(asset.render_polys),stem)
            self.assertTrue(asset.collision_hulls)
            self.assertTrue(all(k.startswith('UBX_') for k in asset.collision_hulls))
            self.assertEqual(set(asset.poly_material_indices),{0,1,2,3})
            self.assertEqual(asset.material_names,catalog()[stem]['slots'])
            skin = next(triangles(asset))[1]
            for name in catalog()[stem]['sockets']:
                if name=='Support':
                    continue
                p = np.array([asset.sockets_cm[f'SOCKET_{stem}_{name}']])
                np.testing.assert_allclose(surface(skin,p,3),p[:,2],atol=.09,err_msg=stem+' '+name)

    def test_stone_courses_carry_the_whole_rim(self):
        points = []
        for r in self.beds.values():
            p = world(np.array([mesh(r['variant']).sockets_cm[f"SOCKET_{r['variant']}_Support"]]),r)
            points.extend([p,feet(r)])
        all_points = np.vstack(points)
        rise = all_points[:,2]-landscape(self.h16,all_points)
        self.assertGreater(rise.min(),0)
        self.assertLessEqual(rise.max(),18)
        for kind,tri in self.street.items():
            level = surface(tri,all_points,20)
            np.testing.assert_allclose(level,all_points[:,2],atol=1,err_msg=kind)

    def test_planted_and_wild_root_rings_touch_the_issued_soil(self):
        mask = assembly.paving_mask()
        probes = 0
        for key,site in self.trees.items():
            with self.subTest(root=key):
                x,y,z,yaw = site['point']
                self.assertFalse(mask[504+round(y/100),504+round(x/100)])
                name = site['family']
                verts = np.asarray(plant(name).render_verts_m)*100
                # Broadleaf trunk cuts, radial pine roots and all bamboo
                # stems have different non-horizontal basal rings.
                counts = {'Tree_Deciduous_01':12, 'Tree_Deciduous_02':12, 'Tree_Deciduous_03':12,
                          'Tree_Pine_01':42, 'Tree_Pine_02':40, 'Tree_Willow_01':16, 'Tree_Willow_02':16,
                          'Bamboo_Grove_01':130, 'Bamboo_Grove_02':110}
                rim = verts[np.argsort(verts[:,2])[:counts[name]]]
                probes += len(rim)
                roots = world(rim,dict(locationCm=[x,y,z],yawDeg=yaw))
                self.assertTrue(np.all(roots[:,0]<=-8100),key)
                self.assertTrue(np.all(roots[:,1]>=-27800),key)
                if key in self.beds:
                    r = self.beds[key]
                    stem = r['variant']
                    fb = mesh(stem)
                    p = world(np.array([fb.sockets_cm[f'SOCKET_{stem}_Soil']]),r)
                    np.testing.assert_allclose(p[0,:2],[x,y],atol=.01)
                    soil = surface(world(next(triangles(fb))[1],r),roots,27)
                else:
                    soil = landscape(self.h16,roots).min(axis=0)
                self.assertTrue(np.isfinite(soil).all())
                self.assertLessEqual((roots[:,2]-soil).max(),.01)
                self.assertGreater((roots[:,2]-soil).min(),-35)
        self.assertEqual(probes,5914)

    def test_low_scatter_reuses_the_wharf_draw_and_buries_each_foot(self):
        rows = {key:r for d in range(1,7) for key,r in placements(d).items()}
        ties = list(assembly.garland_ties(self.layout,rows,catalog(),self.raw))
        draws = []
        distribute = wharf_groves.understory

        def record(source,*args):
            draws.extend(source)
            yield from distribute(draws,*args)

        with patch.object(wharf_groves,'understory',record):
            result = list(assembly.planting(self.layout,rows,catalog(),self.raw,ties))
        self.assertEqual(result[len(draws):],list(self.trees.values()))
        space = assembly.reservations(self.layout,rows,catalog(),ties,groundcover=True)
        moved = defaultdict(list)
        for original,final in zip(draws,result[:len(draws)],strict=True):
            if original==final:
                continue
            name = final['family']
            x,y,z,yaw = final['point']
            ox,oy,_,turn = original['point']
            self.assertEqual((original['id'],original['family'],turn),(final['id'],name,yaw))
            self.assertTrue(-16700<=ox<=-11300 and -27900<=oy<-21300)
            radius = assembly.PLANTS[name][1]*100
            self.assertTrue(-16550+radius<x<-8100-radius and -27800+radius<y<14500-radius)
            self.assertFalse(space.occupied(x,y,radius))
            moved[name].append(dict(locationCm=[x,y,z],yawDeg=yaw))
        self.assertGreater(sum(map(len,moved.values())),3000)
        for family,poses in moved.items():
            verts = np.asarray(plant(family).render_verts_m)*100
            skirt = verts[verts[:,2]<.6]
            points = np.vstack([world(skirt,r) for r in poses])
            gap = points[:,2] - landscape(self.h16,points).min(axis=0)
            self.assertLessEqual(gap.max(),.01,family)
            self.assertGreater(gap.min(),-33 if family.startswith('Debris_') else -10,family)

    def test_swept_routes_and_air_shafts(self):
        runs = list(corridors(self.layout))
        shafts = []
        for link in self.layout['Links']:
            if link['kind']!='air':
                continue
            for a,b in pairwise(link['pointsCm']):
                if a[:2]==b[:2]:
                    x,y = a[:2]
                    h = link['widthCm']/2
                    shafts.append((link['id'], (x-h,y-h,min(a[2],b[2]),x+h,y+h,max(a[2],b[2]))))
        for k,r in self.beds.items():
            for kind,faces in triangles(mesh(r['variant'])):
                self.assertFalse(list(intrusions(runs,world(faces,r))),(k,kind))
        for k,site in self.trees.items():
            x,y,z,yaw = site['point']
            for kind,faces in triangles(plant(site['family'])):
                placed = world(faces,dict(locationCm=[x,y,z],yawDeg=yaw))
                self.assertFalse(list(intrusions(runs,placed)),(k,kind))
                for link,shaft in shafts:
                    if abs(x-shaft[0])<960 and abs(y-shaft[1])<960:
                        self.assertFalse(pierces(placed,shaft),(k,kind,link))

    def test_overhead_segments_do_not_block_soil_or_release_landing(self):
        # Use a high span followed by a descent. The authored passes and
        # updated wharf scatter must agree at the bottom of the shaft.
        link = dict(kind='air',widthCm=240,pointsCm=[[0,0,6500],[6000,3200,6500],[6000,3200,390]])
        layout = dict(Links=[link],Cover=[],Doors=[],Berths=[])
        with patch.object(assembly,'outdoor_recipes',return_value=[]):
            original = assembly.reservations(layout,{}, {},[])
            new = assembly.reservations(layout,{}, {},[],groundcover=True)
        self.assertTrue(original.occupied(3000,1600,90))
        self.assertFalse(new.occupied(3000,1600,90))
        self.assertTrue(new.occupied(6000,3200,90))


if __name__ == '__main__':
    unittest.main()
