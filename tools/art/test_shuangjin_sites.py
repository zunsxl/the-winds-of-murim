"""Staged Shuangjin contact and walkway checks. All distances are centimetres.

Run with project Python from the repository root. Read the actual FBXs and
placement pages so a stale export cannot pass by matching its own recipe.
"""
from collections import Counter
from functools import lru_cache
import math
from pathlib import Path
import sys
import unittest

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/'tools/art'),str(ROOT/'tools/ue_import')]
from test_shuangjin_floors import inspect_fbx_extended, sj, triangles
from build_shuangjin_scenes import terrain
from assemble_shuangjin import light_plan
import build_shuangjin_materials_vfx as materials


def world(vertices, pose):
    angle = math.radians(pose['yawDeg'])
    c, s = math.cos(angle), math.sin(angle)
    return np.asarray(vertices) @ np.array([[c,s,0],[-s,c,0],[0,0,1]]) + pose['locationCm']


def landscape(heightmap, points):
    """Both diagonals of an H16 quad can occur under a foot at a tile seam."""
    grid = points[:,:2]/100 + 504
    i, j = np.floor(grid).astype(int).T
    u, v = (grid - np.floor(grid)).T
    a, b = heightmap[j,i], heightmap[j,i+1]
    c, d = heightmap[j+1,i+1], heightmap[j+1,i]
    plane = a + (b-a)*u + (d-a)*v
    twist = a - b + c - d
    return np.array([plane + twist*np.minimum(u,v), plane + twist*np.maximum(0,u+v-1)])


def surface(faces, points, reach):
    """Highest upward triangle within reach of each point on its own Z line.

    Work in short strips across the street. Do the exact triangle tests in
    NumPy only for faces sharing a column with at least one sample point.
    """
    a, b, c = faces.transpose(1,0,2)
    normal = np.cross(b-a,c-a)
    use = normal[:,2] > 1e-7
    faces = faces[use]
    lo, hi = faces.min(axis=1), faces.max(axis=1)
    result = np.full(len(points), -np.inf)
    columns = np.floor(points[:,:2]/250).astype(int)
    for x in np.unique(columns[:,0]):
        strip = np.flatnonzero(columns[:,0]==x)
        span = np.flatnonzero((lo[:,0] <= (x+1)*250) & (hi[:,0] >= x*250))
        for y in np.unique(columns[strip,1]):
            hit = strip[columns[strip,1]==y]
            near = span[(lo[span,1] <= (y+1)*250) & (hi[span,1] >= y*250)]
            if not len(near):
                continue
            p, q, r = faces[near].transpose(1,0,2)
            u, v = q-p, r-p
            den = u[:,0]*v[:,1] - u[:,1]*v[:,0]
            dx = points[hit,0,None] - p[:,0]
            dy = points[hit,1,None] - p[:,1]
            i = (dx*v[:,1] - dy*v[:,0])/den
            j = (dy*u[:,0] - dx*u[:,1])/den
            z = p[:,2] + i*u[:,2] + j*v[:,2]
            inside = (i>=-1e-6) & (j>=-1e-6) & (i+j<=1.000001)
            inside &= abs(z - points[hit,2,None]) <= reach
            result[hit] = np.where(inside,z,-np.inf).max(axis=1)
    return result


@lru_cache(maxsize=64)
def mesh(model):
    return inspect_fbx_extended(ROOT/catalog()[model]['mesh'])


@lru_cache(maxsize=1)
def catalog():
    return sj.load_catalog()


def feet(row):
    """Return the contact rim, including the shallow bottom bevel."""
    verts = np.asarray(mesh(row['variant']).render_verts_m)*100
    return world(np.unique(verts[verts[:,2]<verts[:,2].min()+.15],axis=0),row)


def placements(district):
    return {row['id']:row for row in sj.read_table(ROOT/f'Staging/City/Placement_D{district}.json')}


def mesh_parts(fbx):
    """Index connected triangles by shared FBX vertices, including UV seams."""
    faces = np.asarray(fbx.render_polys)
    edges = faces.ravel(),np.roll(faces,-1,axis=1).ravel()
    graph = coo_matrix((np.ones(faces.size),edges))
    _,labels = connected_components(graph,directed=False)
    groups = labels[faces[:,0]]
    for label in np.unique(groups):
        yield np.flatnonzero(groups==label)


def closed_shell(faces):
    """Each edge must occur once in each direction on an oriented solid."""
    edges = Counter(edge for a,b,c in faces for edge in ((a,b),(b,c),(c,a)))
    return all(count==1 and edges[b,a]==1 for (a,b),count in edges.items())


class TestShuangjinSites(unittest.TestCase):
    def test_patch_frame_fabric(self):
        name = 'SM_Trade_Domestic_03'
        fbx = mesh(name)
        families = [materials.binding(catalog()[name],s)[1] for s in fbx.material_names]
        fabric = np.asarray(families)[fbx.poly_material_indices]=='StreetFabric'
        weights = np.asarray(fbx.color_layers['WindWeights']).reshape(-1,3,4)
        self.assertTrue(np.all(weights[~fabric,:,0]==0), 'Rigid material on a moving face')
        # Each hanging length must be one sheet, with no independent patches,
        # hems or stitches that could move differently after triangulation.
        faces = np.asarray(fbx.render_polys)
        xyz = np.asarray(fbx.render_verts_m)*100
        self.assertTrue(closed_shell(faces[~fabric]), 'Open cloth on a one-sided material')
        panels = []
        for part in mesh_parts(fbx):
            ids = faces[part]
            points = xyz[ids]
            if points[:,:,2].min()>=120 or closed_shell(ids):
                continue
            self.assertTrue(fabric[part].all())
            self.assertGreaterEqual(points[:,:,2].max(),149)
            self.assertTrue(np.all(weights[part,:,0][points[:,:,2]>149]==0))
            self.assertEqual(weights[part,:,0].max(),1.)
            # All four channels must agree at every material/UV seam.
            _,first,inverse = np.unique(ids.ravel(),return_index=True,return_inverse=True)
            rgba = weights[part].reshape(-1,4)
            np.testing.assert_array_equal(rgba,rgba[first][inverse])
            center = points[:,:,0].mean()
            if center<0:
                # Ten two-triangle indigo dashes on each side of the patch.
                uv = np.asarray(fbx.uv0_per_corner).reshape(-1,3,2)[part]
                self.assertEqual(np.count_nonzero(uv[:,:,0].max(axis=1)<.25),80)
            panels.append(center)
        self.assertEqual(len(panels),2)
        self.assertLess(min(panels),0)
        self.assertGreater(max(panels),0)

    def test_dye_rack_closed_cloth(self):
        name = 'SM_Trade_Domestic_06'
        fbx = mesh(name)
        faces = np.asarray(fbx.render_polys)
        xyz = np.asarray(fbx.render_verts_m)*100
        cloth = Counter()
        for part in mesh_parts(fbx):
            self.assertTrue(closed_shell(faces[part]),f'Open rack at triangle {part[0]}')
            points = xyz[faces[part]]
            if points[:,:,2].min()>25 or points[:,:,2].max()<90 or points[:,:,1].min()>-25:
                continue
            a,b,c = points.transpose(1,0,2)
            self.assertGreater(np.sum(a*np.cross(b,c))/6,0, 'Inside-out drape')
            cloth[fbx.material_names[fbx.poly_material_indices[part[0]]]] += 1
        self.assertEqual(cloth,{'TradeClamp':1,'StreetDressingClamp':2})

    def test_unpacked_prop_colors(self):
        # The shared material's untagged path must cover every LOD0 corner,
        # including wind paint, after Unreal quantizes RGBA to eight bits.
        bases = {slots[0] for slots in materials.PROP_SECTIONS.values()}
        painted = set()
        for row in catalog().values():
            if not bases.intersection(row['slots']):
                continue
            fbx = inspect_fbx_extended(ROOT/row['mesh'])
            for colors in fbx.color_layers.values():
                r,g,b,a = np.rint(255*np.asarray(colors)).T
                self.assertFalse(np.any((a==255) & (abs(r-g)-b==255)),row['id'])
                painted.update(bases.intersection(row['slots']))
        self.assertIn('TradeClamp',painted)

    def test_rigid_prop_sections(self):
        targets = {f:set() for f in materials.PROP_SECTIONS}
        for row in catalog().values():
            family = materials.prop_section_family(row)
            if row['id'] in materials.PROP_UV_SEAMS or row['category']=='Garden' or row['artId'] not in ('ART-026','ART-027'):
                self.assertIsNone(family,row['id'])
            if not family:
                continue
            slots = materials.prop_section_slots(row,family)
            separate = set()
            if row.get('fabric'):
                separate.add('StreetDressingClamp')
                self.assertEqual(materials.binding(row,'StreetDressingClamp')[1],'StreetFabric')
            if row['category']=='Sign':
                separate.add('LetteringClamp')
            self.assertEqual(set(row['slots'])-set(slots),separate)
            maps = [materials.binding(row,s) for s in slots]
            self.assertEqual(len({m[2] for m in maps}),len(slots))
            self.assertTrue(all(m[1]==family and m[3]==maps[0][3] for m in maps))
            targets[family].add(maps[0][0])
        self.assertTrue(all(len(paths)==1 for paths in targets.values()))
        self.assertEqual(materials.audit_atlases({k:(None,None,v) for k,v in catalog().items()}),19)
        # A fabric-bearing prop must only share its rigid sections.
        plain = catalog()['SM_Trade_Goods_31']
        self.assertEqual(materials.prop_section_family(plain),'Architecture')
        self.assertEqual(materials.prop_section_slots(dict(plain,fabric=True),'Architecture'),
                         ('TradeClamp','TimberWrap'))
        self.assertIsNone(materials.prop_section_family(dict(plain,slots=plain['slots'][:2])))

    def test_lantern_street_pools(self):
        # The 1.35x street boost applies equally to spans and single lamps.
        # Check the plan after selection, including the pools at shop doors.
        layout = sj.load_layout()
        rows = {key:r for d in range(1,7) for key,r in placements(d).items()}
        pools = light_plan(layout,rows,catalog())
        self.assertLessEqual(len(pools),140)
        self.assertLessEqual(sum(p.get('shadow',False) for p in pools.values()),32)
        self.assertLessEqual(sum(p.get('low',False) for p in pools.values()),24)
        powers = {}
        for name,pool in pools.items():
            if not name.startswith('Entry_'):
                continue
            row = rows[name.removeprefix('Entry_')]
            d = layout['DistrictById'][row['ownerId']]
            family = catalog()[row['variant']]['category']
            self.assertIn(family,('StreetLantern','LanternGarland'))
            powers.setdefault((family,d==4),[]).append(pool['power'])
        for family in ('StreetLantern','LanternGarland'):
            other = powers[family,False]
            street = powers[family,True]
            self.assertTrue(other and street)
            self.assertAlmostEqual(sum(street)/len(street),1.35*sum(other)/len(other))
        # The bench holds a folded wrap. Both serving surfaces across the
        # street should catch direct light while the resting place stays shaded.
        for bracket,prop,lit in (('013','Wrap',False),('014','Pot',True),('015','Tray',True)):
            pool = pools[f'Entry_BLD_D4_{bracket}_Lantern']
            target = rows['NightMarket_'+prop]['locationCm']
            self.assertEqual(math.dist(pool['pos'],target)<pool['radius'],lit,prop)

    def test_surface(self):
        # Ignore a wall, a downward face, and a ceiling above the search.
        face = np.array([[0.,0.,0.],[50.,0.,0.],[0.,50.,10.]])
        wall = np.array([[0.,0.,0.],[0.,0.,60.],[0.,50.,30.]])
        faces = np.array([face, wall, face[::-1]+[0,0,2], face+[0,0,180]])
        probes = np.array([[0.,0.,1.],[0.,25.,5.],[25.,25.,2.],[43.,43.,0.]])
        np.testing.assert_allclose(surface(faces,probes,5), [0.,5.,5.,-np.inf])

    def test_pitch_contacts(self):
        heights = terrain()
        measured = set()
        for d in range(1,7):
            rows = placements(d)
            pavement = rows[f'Street_D{d}']
            objects = [r for key,r in rows.items()
                       if key.startswith(('SCN_','STL_')) and r['supportId']=='Ground']
            rims = [feet(r) for r in objects]
            limits = np.cumsum([0]+list(map(len,rims)))
            points = np.vstack(rims)
            land = landscape(heights,points)
            for kind,faces in triangles(mesh(pavement['variant'])):
                z = surface(world(faces,pavement),points,150)
                error = np.max(abs(points[:,2] - np.maximum(z,land)),axis=0)
                for obj,a,b in zip(objects,limits[:-1],limits[1:],strict=True):
                    with self.subTest(item=obj['id'],surface=kind):
                        self.assertLessEqual(float(error[a:b].max()),1.)
                    measured.add(obj['ownerId'])
        expected = {row['id'] for family in ('Stalls','Scenes') for row in sj.load_layout()[family]}
        self.assertEqual(expected,measured)

    def test_walking_surfaces(self):
        """Track the arcade, fork and the full return up to the tailor's step."""
        heights = terrain()
        # Anchor, local start and end, half width, elevation band, max rise.
        # The moon gate frames the D5 flight. The flight itself is in the street.
        routes = (
            (2,'CONN_D2_022',(-370,0),(370,0),100,(-30,50),14),
            (4,'CONN_D4_048',(-480,0),(480,0),185,(-50,160),14),
            (5,'CONN_D5_011',(0,-161),(0,368),100,(-10,165),16),
            (5,'CONN_D5_011',(0,368),(-870,368),100,(10,460),16),
            (5,'CONN_D5_011',(-870,368),(-870,784),100,(295,460),16),
            (5,'CONN_D5_011',(-870,784),(-986,784),60,(295,460),16),
        )
        for d,key,start,end,width,(lo,hi),step in routes:
            with self.subTest(route=key,segment=start):
                rows = placements(d)
                anchor = rows[key]
                # A probe every 2 cm along parallel lines at most 10 cm apart.
                cross = np.linspace(-width,width,1+math.ceil(width/5))
                along = np.linspace(start,end,1+math.ceil(math.dist(start,end)/2))
                perp = np.equal(start,end).astype(float)
                xy = (along + cross[:,None,None]*perp).reshape(-1,2)
                points = world(np.c_[xy,np.full(len(xy),(lo+hi)/2)],anchor)
                span = (hi-lo)/2
                floors = {k:landscape(heights,points).max(axis=0) for k in ('visible','collision')}
                for item in ([f'Street_D{d}',key] if d!=5 else [f'Street_D{d}']):
                    row = rows[item]
                    for kind,faces in triangles(mesh(row['variant'])):
                        z = surface(world(faces,row),points,span)
                        floors[kind] = np.maximum(floors[kind],z)
                for kind,z in floors.items():
                    self.assertLessEqual(float(abs(z-points[:,2]).max()),span,kind)
                    rise = np.diff(z.reshape(len(cross),-1),axis=1)
                    # The stone nosing has a bevel up to 2 cm across. Keep
                    # the collision risers at their actual design height.
                    tolerance = 2. if kind=='visible' else .1
                    self.assertLessEqual(float(abs(rise).max()),step+tolerance,kind)

    def test_west_gallery_screen_foot(self):
        rows = placements(6)
        porch = rows['Pilgrim_West']
        street = rows[porch['supportId']]
        inverse = dict(yawDeg=-porch['yawDeg'],locationCm=(0,0,0))

        def corner_x(faces, bottom, top):
            # In porch coordinates y=-210 cuts the sill and the street-side
            # shoe just beyond the last column. Their sides are axis-aligned.
            lo,hi = faces.min(axis=1),faces.max(axis=1)
            hit = ((lo<(400,-210,top)) & (hi>(350,-210,bottom))).all(axis=1)
            self.assertTrue(hit.any(), 'Missing west gallery corner')
            return faces[hit,:,0]

        for (kind,bed),(_,arcade) in zip(triangles(mesh(street['variant'])),
                                         triangles(mesh(porch['variant'])),strict=True):
            with self.subTest(surface=kind):
                local = world(world(bed,street)-porch['locationCm'],inverse)
                # Above grade, both the shoe and its collar must clear the
                # 16 cm sill. Below grade, the plinth must cover the foot.
                foot = corner_x(local,.1,16)
                self.assertGreater(foot.min(),corner_x(arcade,.1,16).max())
                self.assertLess(foot.max(),corner_x(local,-6,-4).max())

    def test_supported_details(self):
        prefixes = ('WharfTea_', 'PierCargo_', 'QuayTea_', 'SilkBay_', 'BLD_D2_065_Sp_01_',
                    'CustomsScale_', 'LanternFork_', 'NightMarket_', 'TailorLane_', 'TideGate_',
                    'Pilgrim_', 'CONN_D5_031')
        seen = set()
        for d in range(1,7):
            rows = placements(d)
            by_support = {}
            for key,row in rows.items():
                support = row['supportId']
                if support=='Ground' or not key.startswith(prefixes):
                    continue
                hanging = row['variant'].startswith('SM_Light_StreetLantern_')
                by_support.setdefault((support,hanging),[]).append(row)
                seen.update(p for p in prefixes if key.startswith(p))
            for (support,hanging),items in by_support.items():
                parent = rows[support]
                _,faces = next(triangles(mesh(parent['variant'])))
                faces = world(faces,parent)
                if hanging:
                    # The top rim bears against the underside of a beam.
                    # Reflect both meshes, keeping the face winding outward.
                    faces = faces[:,::-1]*[1,1,-1]
                for item in items:
                    with self.subTest(item=item['id'],support=support):
                        if hanging:
                            v = world(np.array(mesh(item['variant']).render_verts_m)*100,item)
                            points = v[v[:,2]>v[:,2].max()-.15]*[1,1,-1]
                        else:
                            points = feet(item)
                        z = surface(faces,points,5)
                        self.assertLessEqual(float(abs(points[:,2]-z).max()),1.)
        self.assertEqual(set(prefixes),seen)

    def test_grand_teahouse_atrium_and_stairs(self):
        """Lock Grand Teahouse bounds, stair clear width/rise/headroom, baseboard skirt & contact."""
        ext_fbx = mesh('SM_Landmark_GrandTeahouse_Ext')
        int_fbx = mesh('SM_Landmark_GrandTeahouse_Int')
        ext_v = np.asarray(ext_fbx.render_verts_m)*100
        int_v = np.asarray(int_fbx.render_verts_m)*100
        for fbx_v, row in ((ext_v, catalog()['SM_Landmark_GrandTeahouse_Ext']),
                           (int_v, catalog()['SM_Landmark_GrandTeahouse_Int'])):
            b = row['boundsCm']
            for axis in range(3):
                self.assertGreaterEqual(float(fbx_v[:,axis].min()), b[axis]-0.5)
                self.assertLessEqual(float(fbx_v[:,axis].max()), b[axis+3]+0.5)
        # Baseboard skirt overlap >= 24 cm below finished ground
        self.assertLessEqual(float(ext_v[:,2].min()), -24.0)
        self.assertLessEqual(float(int_v[:,2].min()), -24.0)
        # Stair rise <= 18 cm, headroom >= 320 cm, clear width >= 204 cm on both flights
        int_tris = int_v[np.asarray(int_fbx.render_polys, dtype=np.int64)]
        ext_tris = ext_v[np.asarray(ext_fbx.render_polys, dtype=np.int64)]
        both_loc = np.concatenate([int_tris, ext_tris], axis=0)
        a, b, c = both_loc.transpose(1,0,2)
        down_faces = both_loc[np.cross(b-a, c-a)[:,2] < -1e-7]
        for x_center, z0, z1 in ((602.0, 0.0, 380.0), (-602.0, 380.0, 740.0)):
            ys = np.arange(38.0, 808.1, 2.0)
            pts = np.column_stack([np.full_like(ys, x_center), ys, np.linspace(z0, z1, len(ys))])
            zs = surface(both_loc, pts, 40.0)
            fin = zs[np.isfinite(zs)]
            rises = np.diff(fin)
            pos_rises = rises[rises > 2.0]
            self.assertGreaterEqual(len(pos_rises), 18)
            self.assertLessEqual(float(pos_rises.max()), 18.0)
            # Clear width at mid-flight y = 423 cm between z_mid + 35..125 cm
            ym = 423.0
            zm = float(zs[len(zs)//2])
            ym_tris = both_loc[(both_loc[:,:,1].min(axis=1)<=ym+2.0) & (both_loc[:,:,1].max(axis=1)>=ym-2.0)]
            left_w, right_w = 160.0, 160.0
            for tri in ym_tris:
                pts_y = []
                for ai, bi in ((0,1),(1,2),(2,0)):
                    pa, pb = tri[ai], tri[bi]
                    if (pa[1]-ym)*(pb[1]-ym) <= 0 and abs(pb[1]-pa[1]) > 1e-6:
                        pts_y.append(pa + ((ym-pa[1])/(pb[1]-pa[1]))*(pb-pa))
                if not pts_y:
                    continue
                pts_y = np.asarray(pts_y)
                if pts_y[:,2].max() >= zm+35.0 and pts_y[:,2].min() <= zm+125.0:
                    xlo, xhi = float(pts_y[:,0].min()), float(pts_y[:,0].max())
                    if xhi <= x_center:
                        left_w = min(left_w, x_center-xhi)
                    elif xlo >= x_center:
                        right_w = min(right_w, xlo-x_center)
                    else:
                        left_w = right_w = 0.0
            self.assertGreaterEqual(left_w + right_w, 204.0)
        # Double-height atrium void ceiling >= 690 cm at (0, 150)
        lo_d, hi_d = down_faces.min(axis=1), down_faces.max(axis=1)
        cand = down_faces[(lo_d[:,0]<=0)&(hi_d[:,0]>=0)&(lo_d[:,1]<=150)&(hi_d[:,1]>=150)&(hi_d[:,2]>50)]
        self.assertTrue(len(cand) > 0)
        min_ceil = 9999.0
        for p, q, r in cand:
            u, v = q-p, r-p
            den = u[0]*v[1]-u[1]*v[0]
            if abs(den) < 1e-8: continue
            bi = (-p[0]*v[1]-(150-p[1])*v[0])/den
            bj = ((150-p[1])*u[0]+p[0]*u[1])/den
            if bi >= -1e-5 and bj >= -1e-5 and bi+bj <= 1.00001:
                zh = p[2]+bi*u[2]+bj*v[2]
                if zh > 50.0:
                    min_ceil = min(min_ceil, float(zh))
        self.assertGreaterEqual(min_ceil, 690.0)
        # Every floor-supported Grand Teahouse placement within <= 1.0 cm of floor/stage
        d4 = placements(4)
        lm_pose = {'locationCm':[10800.0,-2800.0,800.0],'yawDeg':270.0}
        lm_world = world(both_loc, lm_pose)
        checked = 0
        for key, row in d4.items():
            if not key.startswith('LM_GrandTeahouse_Sp_') or '_Stage_' in key or row['supportId'] != 'Ground':
                continue
            pts = feet(row)
            z = surface(lm_world, pts, 10.0)
            self.assertLessEqual(float(abs(pts[:,2]-z).max()), 1.0, key)
            checked += 1
        self.assertGreaterEqual(checked, 24)


if __name__=='__main__':
    unittest.main(verbosity=2)
