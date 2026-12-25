"""Staged Shuangjin contact and walkway checks. All distances are centimetres.

Run with project Python from the repository root. Read the actual FBXs and
placement pages so a stale export cannot pass by matching its own recipe.
"""
from collections import Counter
from functools import lru_cache
import json
import math
from pathlib import Path
import re
import sys
import unittest

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/'tools/art'),str(ROOT/'tools/ue_import')]
from test_shuangjin_floors import inspect_fbx_extended, sj, triangles
from build_shuangjin_scenes import terrain
from assemble_shuangjin import check_outdoor, light_plan, local_batches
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


@lru_cache(maxsize=256)
def mesh(model):
    return inspect_fbx_extended(ROOT/catalog()[model]['mesh'])


@lru_cache(maxsize=1)
def catalog():
    return sj.load_catalog()


def feet(row, rim_cm=.15):
    """Return the contact rim, including the shallow bottom bevel."""
    verts = np.asarray(mesh(row['variant']).render_verts_m)*100
    return world(np.unique(verts[verts[:,2]<verts[:,2].min()+rim_cm],axis=0),row)


def placements(district):
    return {row['id']:row for row in sj.read_table(ROOT/f'Staging/City/Placement_D{district}.json')}


def component_ids(fbx):
    """Label connected triangles by shared FBX vertices, including UV seams."""
    faces = np.asarray(fbx.render_polys)
    edges = faces.ravel(),np.roll(faces,-1,axis=1).ravel()
    graph = coo_matrix((np.ones(faces.size),edges))
    _,labels = connected_components(graph,directed=False)
    return labels[faces[:,0]]


def mesh_parts(fbx):
    groups = component_ids(fbx)
    for label in np.unique(groups):
        yield np.flatnonzero(groups==label)


def closed_shell(faces):
    """Each edge must occur once in each direction on an oriented solid."""
    edges = Counter(edge for a,b,c in faces for edge in ((a,b),(b,c),(c,a)))
    return all(count==1 and edges[b,a]==1 for (a,b),count in edges.items())


def teahouse_surfaces():
    """Join the registered shells without mixing visible faces and simple collision."""
    ext = mesh('SM_Landmark_GrandTeahouse_Ext')
    interior = mesh('SM_Landmark_GrandTeahouse_Int')
    for (kind,outer),(other,inner) in zip(triangles(ext),triangles(interior),strict=True):
        if kind != other:
            raise ValueError('Mismatched shell surfaces')
        yield kind, np.concatenate((outer,inner))


def customs_surfaces():
    """Join the registered CustomsHouse shells without mixing visible faces and collision."""
    ext = mesh('SM_Landmark_CustomsHouse_Ext')
    interior = mesh('SM_Landmark_CustomsHouse_Int')
    for (kind,outer),(other,inner) in zip(triangles(ext),triangles(interior),strict=True):
        if kind != other:
            raise ValueError('Mismatched shell surfaces')
        yield kind, np.concatenate((outer,inner))


def assert_sign_letters(case, name, cells, vertical=False):
    """Check both faces of a hanging sign, including curved fabric strips."""
    sign = mesh(name)
    letters = catalog()[name]["slots"].index("LetteringClamp")
    tris = np.asarray(sign.render_verts_m)[np.asarray(sign.render_polys)]
    uv = np.asarray(sign.uv0_per_corner).reshape(-1, 3, 2)
    ink = np.asarray(sign.poly_material_indices) == letters
    a, b, c = tris.transpose(1, 0, 2)
    normal_y = np.cross(b-a, c-a)[:, 1]
    case.assertTrue(np.all(normal_y[ink] != 0))
    for side in (-1, 1):
        with case.subTest(sign=name, side=side):
            mask = ink & (normal_y * side > 0)
            spans = tris[mask][:, :, [0, 2]] * (side, 1)
            tex = uv[mask]
            tile = np.floor(tex * (4, -4) + (0, 4)).astype(int)
            case.assertTrue((tile == tile[:, :1]).all(), "crosses a glyph gutter")
            marks = tile[:, 0, 0] + tile[:, 0, 1] * 4
            case.assertCountEqual(np.unique(marks), cells)
            # All three corners of every letter triangle must agree on
            # the right and up axes, even when seen from the other side.
            geometry = spans - spans.mean(axis=1, keepdims=True)
            texture = tex - tex.mean(axis=1, keepdims=True)
            case.assertTrue(((geometry * texture).sum(axis=1) > 0).all(), "mirrored glyph")
            axis = spans[:, :, 1 if vertical else 0]
            centers = [axis[marks == glyph].mean() for glyph in cells]
            case.assertEqual(centers, sorted(centers, reverse=True))


def assert_room_bearings_and_fixture_bay(case, space, items, plan, primary_doors):
    """Verify open-front Counter/Shelves IDs, FBX tabletop bearings (<= 0.1 cm), and ground-floor light bay."""
    space_id = space['id']
    indexed = {entry['id']: entry for entry in items}
    if space['hasOpenFrontCounter']:
        for req_id in ('Counter', 'Shelves'):
            case.assertIn(req_id, indexed, f'{space_id} missing required {req_id} item ID')
    for entry in items:
        sup_id = entry['supportId']
        if sup_id == 'Ground':
            continue
        top_cm = float((np.asarray(mesh(indexed[sup_id]['variant']).render_verts_m)[:, 2] * 100.0).max())
        case.assertLessEqual(abs(entry['offsetCm'][2] - top_cm), 0.1, f"{space_id}/{entry['id']}")
    if space['floor'] == 0:
        is_hearth = space['purpose'] in ('Kitchen', 'Dining', 'Workshop', 'TeaParlor')
        family, limit = ('HearthEmbers', 4) if is_hearth else ('InteriorLamp', 6)
        door_row = primary_doors.get(space['buildingId'])
        clear_bay = any(
            plan.floor_fixture(space, f'SM_Light_{family}_{idx:02d}', door_row, items, 0)
            for idx in range(1, limit + 1)
        )
        case.assertTrue(clear_bay, f'{space_id}: no clear floor_fixture bay for {family}')


def assert_pitch_ground_contacts(case, pitch_plan, heights, street_vis, street_col, max_err_cm=1.0):
    """Verify <= max_err_cm foot contact against visual & collision street decks for pitch items and backStock."""
    probes = []
    for entry in pitch_plan['items']:
        if entry['supportId'] == 'Ground':
            wx, wy, wz = sj.transform_cm(entry['offsetCm'], pitch_plan['centerCm'], pitch_plan['yawDeg'])
            pose = {'variant': entry['variant'], 'locationCm': [wx, wy, wz], 'yawDeg': pitch_plan['yawDeg'] + entry['yawDeg']}
            probes.append((entry['id'], 'contact', feet(pose)))
    for stock in pitch_plan.get('backStock', ()):
        if stock['supportId'] == 'Ground':
            probes.append((stock['id'], 'backStock', feet(dict(stock, yawDeg=pitch_plan['workYawDeg'] + stock['yawDeg']))))
    for item_id, label, rim_pts in probes:
        ground_z = landscape(heights, rim_pts)
        vis_err = float(np.max(np.abs(rim_pts[:, 2] - np.maximum(surface(street_vis, rim_pts, 150.0), ground_z))))
        col_err = float(np.max(np.abs(rim_pts[:, 2] - np.maximum(surface(street_col, rim_pts, 150.0), ground_z))))
        case.assertLessEqual(max(vis_err, col_err), max_err_cm, f'{item_id} {label} error {max(vis_err, col_err):.3f} cm')


def assert_site_item_contact(case, item_key, plan_rows, heights, street_vis, max_err_cm=1.0):
    """Verify <= max_err_cm ground, tabletop, or soffit-hanging contact for a site item."""
    entry = plan_rows[item_key]
    sup_key = entry['supportId']
    if sup_key == 'Ground':
        rim = feet(entry)
        deck_z = np.maximum(surface(street_vis, rim, 150.0), landscape(heights, rim))
        err_cm = float(np.max(np.abs(rim[:, 2] - deck_z)))
        case.assertLessEqual(err_cm, max_err_cm, f'Site {item_key} ground contact {err_cm:.3f} cm')
        return False
    sup_row = plan_rows[sup_key]
    is_hanging = entry['variant'].startswith('SM_Light_StreetLantern_')
    _, sup_tris = next(triangles(mesh(sup_row['variant'])))
    sup_world = world(sup_tris, sup_row)
    if is_hanging:
        sup_world = sup_world[:, ::-1] * np.array([1.0, 1.0, -1.0])
        verts_world = world(np.asarray(mesh(entry['variant']).render_verts_m) * 100.0, entry)
        top_cap = verts_world[:, 2].max() - 0.15
        probe_pts = verts_world[verts_world[:, 2] > top_cap] * np.array([1.0, 1.0, -1.0])
    else:
        probe_pts = feet(entry)
    err_cm = float(np.max(np.abs(probe_pts[:, 2] - surface(sup_world, probe_pts, 5.0))))
    case.assertLessEqual(err_cm, max_err_cm, f'Site {item_key} contact {err_cm:.3f} cm on {sup_key}')
    return is_hanging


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
            if row['category'] in ('Sign', 'CrestSign'):
                separate.add('LetteringClamp')
            self.assertEqual(set(row['slots'])-set(slots),separate)
            maps = [materials.binding(row,s) for s in slots]
            self.assertEqual(len({m[2] for m in maps}),len(slots))
            self.assertTrue(all(m[1]==family and m[3]==maps[0][3] for m in maps))
            targets[family].add(maps[0][0])
        self.assertTrue(all(len(paths)==1 for paths in targets.values()))
        # Reuse the authored cloth, joinery and cargo plates in dry rooms.
        # Check the dry bindings and crest masonry against the 24-instance budget.
        props = [r for r in catalog().values() if r['counted']]
        additions = {'Registry', 'Atelier', 'Weaving', 'SilkShop', 'SilkBanner', 'CrestWork',
                     'CrestCraft', 'CrestSign', 'Orchard', 'Harvest', 'Persimmon'}
        wharf = {'Shipyard', 'WharfGarden', 'Quayside', 'QuayShop', 'NetLoft'}
        prior = {materials.binding(r,s)[0] for r in props if r['category'] not in additions | wharf
                 and r['id'] not in sj.FLOOR_MATS for s in r['slots']}
        crest = {materials.binding(r,s)[0] for r in props if r['category'] not in wharf for s in r['slots']}
        active = {materials.binding(r,s)[0] for r in props for s in r['slots']}
        self.assertEqual(len(prior),19)
        self.assertEqual(crest-prior, {
            '/Game/Environment/Shuangjin/Waterfront/MI_SJ_CoastalBank_CanalMasonryWrap',
            '/Game/Environment/Shuangjin/Detail/MI_SJ_InteriorProp_JoineryClamp_Dry',
            '/Game/Environment/Shuangjin/Detail/MI_SJ_InteriorProp_TextileClamp_Dry',
            '/Game/Environment/Shuangjin/Detail/MI_SJ_InteriorProp_TradeClamp_Dry',
        })
        self.assertEqual(len(crest),23)
        self.assertEqual(active-crest, {
            '/Game/Environment/Shuangjin/Detail/MI_SJ_Architecture_JoineryClamp',
        })
        self.assertEqual(materials.audit_atlases({k:(None,None,v) for k,v in catalog().items()}),24)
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

    def test_fitted_pitch_replay(self):
        """Standalone compilation must retain the published foot survey, including stock."""
        from assemble_shuangjin import outdoor_recipes
        from build_shuangjin_scenes import plans, check_pitch_coverage

        layout = sj.load_layout()
        recipes = plans(layout, terrain())
        staged = {r['id']: r for r in outdoor_recipes()}
        seeds = {r['id'] for family in ('Stalls','Scenes') for r in layout[family]}
        self.assertEqual(staged.keys(), seeds)
        self.assertEqual({r['id'] for r in recipes}, seeds)
        for r in recipes:
            self.assertEqual(r, staged[r['id']], r['id'])

        stalls = [r for r in recipes if 'hubId' in r]
        scenes = [r for r in recipes if 'hubId' not in r]
        self.assertEqual((len(stalls), len(scenes)), (290,250))
        for change in ('missing', 'duplicate', 'district', 'infill', 'task'):
            with self.subTest(change=change), self.assertRaises(ValueError):
                changed = [dict(r) for r in scenes]
                if change=='missing':
                    changed.pop()
                elif change=='duplicate':
                    changed[1]['id'] = changed[0]['id']
                elif change=='district':
                    changed[0]['district'] = 2
                elif change=='infill':
                    next(r for r in changed if r['id']=='SCN_D3_29')['id'] = 'SCN_D3_99'
                else:
                    changed[1]['task'] = changed[0]['task']
                check_pitch_coverage(stalls, changed)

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
            # DEC-139 / DEC-141: CONN_D5_011 five-step +89.5 cm tailor_lane Z-envelope to reseated BLD_D5_045 (Z=1760)
            (5,'CONN_D5_011',(0,-161),(0,368),100,(-10,170),18),
            (5,'CONN_D5_011',(0,368),(-870,368),100,(10,170),18),
            (5,'CONN_D5_011',(-870,368),(-870,784),100,(10,170),18),
            (5,'CONN_D5_011',(-870,784),(-986,784),60,(10,170),18),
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
        prefixes = ('WharfTea_', 'PierCargo_', 'QuayLift_', 'QuayTea_', 'SilkBay_', 'BLD_D2_065_Sp_01_',
                    'CustomsScale_', 'CustomsGate_', 'CustomsYard_', 'LanternFork_',
                    'NightMarket_', 'TailorLane_', 'TideGate_', 'Pilgrim_', 'CONN_D5_031')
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

    def test_grand_teahouse_solids(self):
        """A reversed eave panel can disappear with one-sided materials."""
        for name in ('SM_Landmark_GrandTeahouse_Ext', 'SM_Landmark_GrandTeahouse_Int'):
            fbx = mesh(name)
            fbx_v = np.asarray(fbx.render_verts_m)*100
            b = catalog()[name]['boundsCm']
            for axis in range(3):
                self.assertGreaterEqual(float(fbx_v[:,axis].min()), b[axis]-0.5)
                self.assertLessEqual(float(fbx_v[:,axis].max()), b[axis+3]+0.5)
            self.assertLessEqual(float(fbx_v[:,2].min()), -24.0)
            faces = np.asarray(fbx.render_polys)
            self.assertTrue(closed_shell(faces), name)
            # Sum signed tetrahedron volumes per solid. A whole-mesh sum would
            # let the much larger roof hide inside-out panels below the balcony.
            a, b, c = fbx_v[faces].transpose(1,0,2)
            volumes = np.bincount(component_ids(fbx), weights=(a*np.cross(b,c)).sum(axis=1)/6)
            self.assertGreater(float(volumes.min()), 0, f'{name}: inward solid {volumes.argmin()}')

        # In the short gallery bays the paired knee braces must reach the
        # underside of the deck without crossing at the center of the bay.
        _, interior = next(triangles(mesh('SM_Landmark_GrandTeahouse_Int')))
        along_x = interior[:,:,[1,2,0]]
        for x in (-415,415):
            for level in (380,740):
                with self.subTest(post=x, deck=level):
                    tips = np.array([(y,level-17,x) for y in (-8,8)])
                    np.testing.assert_allclose(surface(along_x,tips,6),x+4.75,atol=.01)
                    gap = np.array([(0,z,x) for z in range(level-60,level-34)])
                    self.assertFalse(np.isfinite(surface(along_x,gap,6)).any(), 'Crossed braces')

    def test_grand_teahouse_baseboards(self):
        """Probe the stone skirt on both sides of floor level, excluding Door_01."""
        fbx = mesh('SM_Landmark_GrandTeahouse_Int')
        _, faces = next(triangles(fbx))
        stone = faces[np.asarray(fbx.material_names)[fbx.poly_material_indices]=='StoneWrapDry']
        for axis, wall, length in ((0,1240,1028), (1,1040,1228)):
            for sign in (-1,1):
                # Cast outward along the wall normal using the vertical ray helper.
                # Reverse winding for the two left-handed changes of basis.
                rotated = stone[:,:,[1-axis,2,axis]] * [1,1,sign]
                if (axis == 1) != (sign < 0):
                    rotated = rotated[:,::-1]
                along = np.arange(-length,length+1,2)
                if axis == 1 and sign < 0:
                    along = along[abs(along)>=166]
                points = np.array([(u,z,wall-12.) for z in (-24,0,24) for u in along])
                hit = surface(rotated,points,12.01)
                self.assertTrue(np.isfinite(hit).all(), f'Gap at wall {axis}, side {sign}: {points[~np.isfinite(hit)][:1]}')

    def test_grand_teahouse_stage_steps(self):
        """The three stage steps and their UBXs must lead flush onto the 39 cm deck."""
        # Sample through the joint behind the top cap where the inset platform
        # courses would otherwise expose a drop between the steps and the deck.
        y = np.arange(160.5, 285, 1.)
        points = np.array([(x,v,20.) for x in (-115,0,115) for v in y])
        expected = 13 * np.searchsorted([171,201,231],points[:,1])
        for kind,faces in teahouse_surfaces():
            with self.subTest(surface=kind):
                np.testing.assert_allclose(surface(faces,points,25),expected,atol=.01)

    def test_grand_teahouse_doors(self):
        """Sweep both hinged leaves and the sliding panel against the two shells."""
        layout = sj.load_layout()
        lot = next(l for l in layout['Lots'] if l['id']=='LM_GrandTeahouse')
        rows = placements(4)
        doors = [d for d in layout['Doors'] if d['buildingId']==lot['id']]
        self.assertCountEqual([d['variant'] for d in doors], ['DoubleHinged','SlidingLattice'])
        for kind, faces in teahouse_surfaces():
            lo, hi = faces.min(axis=1), faces.max(axis=1)
            for door in doors:
                row = rows[door['doorId']]
                rule = layout['DoorsIndex']['variants'][door['variant']]
                mount = sj.local_cm(row['locationCm'],lot['centerCm'],lot['yawDeg'])
                yaw = row['yawDeg'] - lot['yawDeg']
                leaf = mesh(row['variant'])
                # Include both the visible brasswork and the full collision box.
                vertices = np.vstack([leaf.render_verts_m, *(v for v,_ in leaf.collision_hulls.values())])*100
                bounds = []
                for t in np.linspace(0.,1.,211):
                    travel = t * row['hingeSign']
                    if door['variant']=='SlidingLattice':
                        poses = [(travel*rule['slideDistanceCm'],0)]
                    else:
                        angle = travel*rule['openAngleDeg']
                        poses = [(0,angle),(rule['clearWidthCm'],180-angle)]
                    for offset,turn in poses:
                        pivot = sj.transform_cm((offset,0,0),mount,yaw)
                        v = world(vertices,dict(locationCm=pivot,yawDeg=yaw+turn))
                        bounds.append((v.min(axis=0),v.max(axis=0)))
                # Conservative boxes suffice here: even their bounds are clear.
                # Permit flush contact with the finished floor and the stops.
                low, high = np.asarray(bounds).transpose(1,0,2)
                near = ((lo<high.max(axis=0)-.001) & (hi>low.min(axis=0)+.001)).all(axis=1)
                hits = ((lo[near]<high[:,None]-.001) & (hi[near]>low[:,None]+.001)).all(axis=2)
                self.assertFalse(hits.any(), f"{door['doorId']} obstructed by {kind} shell")

    def _check_teahouse_flight(self, faces, underside, x_center, z0, z1):
        # Check both edges of a 204 cm clear path as well as its center.
        ys = np.arange(38., 808.1, 2.)
        xs = x_center + np.array([-102., 0., 102.])
        pts = np.column_stack((np.repeat(xs,len(ys)), np.tile(ys,3),
                               np.tile(np.linspace(z0,z1,len(ys)),3)))
        zs = surface(faces,pts,40.).reshape(3,-1)
        self.assertTrue(np.isfinite(zs).all(), 'Missing stair tread')
        rises = np.diff(zs,axis=1,prepend=z0,append=z1)
        self.assertGreaterEqual(float(rises.min()), -.01)
        self.assertGreaterEqual(int((rises>2.).sum(axis=1).min()), 18)
        self.assertLessEqual(float(rises.max()), 18.)
        # Search from 1 to 1201 cm above the actual treads, ignoring the treads themselves.
        pts[:,2] = zs.ravel()+601
        ceiling = -surface(underside,pts*[1,1,-1],600)
        self.assertTrue(np.isfinite(ceiling).all(), 'Missing ceiling')
        self.assertGreaterEqual(float((ceiling-zs.ravel()).min()),320.)

        # Clear width at mid-flight y = 423 cm between z_mid + 35..125 cm
        ym = 423.0
        zm = float(zs[1,len(ys)//2])
        ym_tris = faces[(faces[:,:,1].min(axis=1)<=ym+2.0) & (faces[:,:,1].max(axis=1)>=ym-2.0)]
        left_w, right_w = np.inf, np.inf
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
        self.assertTrue(np.isfinite([left_w,right_w]).all(), 'Missing stair rail')
        self.assertGreaterEqual(left_w + right_w, 204.0)

    def test_grand_teahouse_atrium_and_stairs(self):
        """Check both flights and the atrium on the visible mesh and simple collision."""
        for kind, faces in teahouse_surfaces():
            # Reflect Z and reverse winding so the highest hit is the lowest soffit.
            underside = faces[:,::-1]*[1,1,-1]
            for x, start, end in ((602.,0.,380.), (-602.,380.,740.)):
                with self.subTest(surface=kind, x=x):
                    self._check_teahouse_flight(faces, underside, x, start, end)
            with self.subTest(surface=kind, area='atrium'):
                ceiling = -surface(underside, np.array([[0,150,-650]]), 600)[0]
                self.assertTrue(np.isfinite(ceiling), 'Open atrium ceiling')
                self.assertGreaterEqual(ceiling, 690.)

    def test_grand_teahouse_contacts(self):
        """Use the actual floor, parent furniture or ceiling for every contact."""
        lot = next(l for l in sj.load_layout()['Lots'] if l['id']=='LM_GrandTeahouse')
        _, local = next(teahouse_surfaces())
        shell = world(local, dict(locationCm=lot['centerCm'],yawDeg=lot['yawDeg']))
        underside = shell[:,::-1]*[1,1,-1]
        d4 = placements(4)
        checked = Counter()
        # Include the full 2.5 mm contact bevel used in the review measurements.
        rim_cm = .25
        for key, row in d4.items():
            if not key.startswith('LM_GrandTeahouse_Sp_'):
                continue
            if catalog()[row['variant']]['pivot']=='Suspension':
                v = world(np.asarray(mesh(row['variant']).render_verts_m)*100,row)
                pts = v[v[:,2]>v[:,2].max()-rim_cm]*[1,1,-1]
                support = underside
                checked['hanging'] += 1
            else:
                pts = feet(row, rim_cm)
                if row['supportId']=='Ground':
                    support = shell
                    checked['floor'] += 1
                else:
                    parent = d4[row['supportId']]
                    _, faces = next(triangles(mesh(parent['variant'])))
                    support = world(faces,parent)
                    checked['tabletop'] += 1
            z = surface(support,pts,10.)
            self.assertLessEqual(float(abs(pts[:,2]-z).max()), 1.0, key)
        self.assertGreaterEqual(checked['floor'], 28)
        self.assertGreaterEqual(checked['tabletop'], 36)
        self.assertEqual(checked['hanging'], 6)

    def test_grand_teahouse_remediation_geometry(self):
        """Guard against stage canopy coplanar overlap, eave clash, air holes, and solid lanterns."""
        ext = mesh('SM_Landmark_GrandTeahouse_Ext')
        inti = mesh('SM_Landmark_GrandTeahouse_Int')

        # 1. ClothStage canopy coffer ceiling: zero same-normal coplanar overlaps
        vi = np.asarray(inti.render_verts_m) * 100.0
        ti = vi[np.asarray(inti.render_polys)]
        lo, hi = ti.min(axis=1), ti.max(axis=1)
        ct = ti[(lo[:,0]>=-295)&(hi[:,0]<=295)&(lo[:,1]>=325)&(hi[:,1]<=615)&(lo[:,2]>=460)&(hi[:,2]<=500)]
        horiz = np.where((ct[:,:,2].max(axis=1) - ct[:,:,2].min(axis=1)) < 0.05)[0]
        by_z = {}
        for idx in horiz:
            by_z.setdefault(round(float(ct[idx,:,2].mean()) * 20) / 20.0, []).append(idx)
        for zkey, idxs in by_z.items():
            sub = ct[idxs]
            x0, x1 = sub[:,:,0].min(axis=1), sub[:,:,0].max(axis=1)
            y0, y1 = sub[:,:,1].min(axis=1), sub[:,:,1].max(axis=1)
            nz = np.cross(sub[:,1]-sub[:,0], sub[:,2]-sub[:,0])[:,2]
            for i in range(len(idxs)):
                for j in range(i+1, len(idxs)):
                    if nz[i]*nz[j] <= 0:
                        continue
                    if min(x1[i],x1[j]) - max(x0[i],x0[j]) > 0.5 and min(y1[i],y1[j]) - max(y0[i],y0[j]) > 0.5:
                        va = set(map(tuple, np.round(sub[i], 3)))
                        vb = set(map(tuple, np.round(sub[j], 3)))
                        self.assertGreaterEqual(len(va & vb), 2, f'Coplanar overlap on ClothStage canopy at z={zkey}')

        # 2. Floor 3 intermediate eave clears balcony fascia, joists & veranda brackets
        ve = np.asarray(ext.render_verts_m) * 100.0
        te = ve[np.asarray(ext.render_polys)]
        mats = np.asarray(ext.material_names)[ext.poly_material_indices]
        loe, hie = te.min(axis=1), te.max(axis=1)
        eave_tile = (mats=='RoofTileWrap')&(loe[:,2]>=675)&(hie[:,2]<=750)&(loe[:,1]<-325)
        balc_wood = (mats=='TimberWrap')&(loe[:,2]>=660)&(hie[:,2]<=745)&(loe[:,1]>=-340)&(hie[:,1]<=-200)&(hie[:,1]>-335)&~(loe[:,1]<-360)
        et_lo, et_hi = loe[eave_tile], hie[eave_tile]
        bw_lo, bw_hi = loe[balc_wood], hie[balc_wood]
        self.assertGreater(len(et_lo), 0)
        overlaps = sum(1 for i in range(len(et_lo)) if ((et_lo[i]<bw_hi-0.05)&(et_hi[i]>bw_lo+0.05)).all(axis=1).any())
        self.assertEqual(overlaps, 0, 'Floor 3 intermediate eave intersects balcony timber')

        # 3. No unglazed sky-holes on North/South walls (Floors 1-3) or West court partitions
        for xw, ym in ((-1234.0, 320.8), (1234.0, 529.2)):
            for zm in (180.0, 560.0, 910.0):
                cnt = int(((loe[:,0]<=xw+12)&(hie[:,0]>=xw-12)&(loe[:,1]<=ym+70)&(hie[:,1]>=ym-70)&(loe[:,2]<=zm+50)&(hie[:,2]>=zm-50)).sum())
                self.assertGreater(cnt, 20, f'Open sky-hole on side wall x={xw} z={zm}')
        for xm in (-761.0, 761.0):
            cnt = int(((lo[:,0]<=xm+70)&(hi[:,0]>=xm-70)&(lo[:,1]<=-190)&(hi[:,1]>=-210)&(lo[:,2]<=240)&(hi[:,2]>=150)).sum())
            self.assertGreater(cnt, 20, f'Open hole on west court partition x={xm}')

        # 4. Exterior Door_01 & Floor 3 corner lanterns have LatticeClamp glow panels
        for name, (x0,x1,y0,y1,z0,z1) in (
            ('Door_01_N', (-230,-185,-1125,-1070,245,310)),
            ('Door_01_S', (185,230,-1125,-1070,245,310)),
            ('F3_Corner_N', (-1235,-1180,-425,-385,650,730)),
            ('F3_Corner_S', (1180,1235,-425,-385,650,730)),
        ):
            in_b = (loe[:,0]>=x0)&(hie[:,0]<=x1)&(loe[:,1]>=y0)&(hie[:,1]<=y1)&(loe[:,2]>=z0)&(hie[:,2]<=z1)
            self.assertGreaterEqual(int((in_b&(mats=='LatticeClamp')).sum()), 8, f'{name} missing LatticeClamp panels')

    def test_grand_teahouse_kitchen_and_guestrooms(self):
        """Guard Kitchen veranda shelter, Guestrooms walkway headroom, and study screen non-coplanarity."""
        _, local_faces = next(teahouse_surfaces())
        underside = local_faces[:,::-1]*[1,1,-1]
        # 1. All 6 Kitchen working stations have finite overhead shelter (veranda roof <= 368 cm)
        k_pts = np.array([[-580.,-320.,0.],[-741.,-382.,0.],[-428.,-388.,0.],
                          [-580.,-475.,0.],[-740.,-250.,0.],[-452.,-278.,0.]])
        k_fz = surface(local_faces, k_pts, 30.)
        k_q = k_pts.copy(); k_q[:,2] = -(k_fz + 350.)
        k_cz = -surface(underside, k_q, 300.)
        self.assertTrue(np.isfinite(k_cz).all(), f'Unsheltered Kitchen probe: {k_cz}')
        self.assertGreaterEqual(float((k_cz[:4] - k_fz[:4]).min()), 320.0)

        # 2. Guestrooms arrival, portal, center & study walkways preserve >= 320 cm headroom
        g_pts = np.array([[-420.,200.,740.],[0.,-100.,740.],[0.,80.,740.],[247.,117.,740.],[0.,260.,740.]])
        g_fz = surface(local_faces, g_pts, 30.)
        g_q = g_pts.copy(); g_q[:,2] = -(g_fz + 240.)
        g_cz = -surface(underside, g_q, 200.)
        self.assertTrue(np.isfinite(g_cz).all(), 'Missing Guestrooms ceiling')
        self.assertGreaterEqual(float((g_cz - g_fz).min()), 320.0)

        # 3. Kitchen & Guestrooms architectural geometry & placements present
        inti = mesh('SM_Landmark_GrandTeahouse_Int')
        vi = np.asarray(inti.render_verts_m)*100.0
        ti = vi[np.asarray(inti.render_polys)]
        lo, hi = ti.min(axis=1), ti.max(axis=1)
        k_tris = int(((hi[:,0]>=-900)&(lo[:,0]<=-310)&(hi[:,1]>=-590)&(lo[:,1]<=-205)&(hi[:,2]>=5)&(lo[:,2]<=375)).sum())
        g_tris = int(((hi[:,0]>=-460)&(lo[:,0]<=460)&(hi[:,1]>=-190)&(lo[:,1]<=360)&(hi[:,2]>=745)&(lo[:,2]<=1079)).sum())
        self.assertGreaterEqual(k_tris, 2500)
        self.assertGreaterEqual(g_tris, 2000)
        d4 = placements(4)
        self.assertGreaterEqual(sum(1 for k in d4 if k.startswith('LM_GrandTeahouse_Sp_Kitchen_')), 11)
        self.assertGreaterEqual(sum(1 for k in d4 if k.startswith('LM_GrandTeahouse_Sp_Guestrooms_')), 13)

        # 4. Attachment & non-floating guards (PR #34 art-review remediation):
        #    - Kitchen spice rack anchored to floor (z=0) and wall face (y=-206)
        #    - Kitchen chimney flue & veranda roof deck seated into Ext Floor 1 balcony soffit (z>=364.5)
        #    - Guestrooms bedside lantern rod seated into overhead rafter rv=116 (z>=1072)
        base_n = 59476
        new_mask = np.arange(len(ti)) >= base_n
        sr = new_mask & (hi[:,0]>=-790) & (lo[:,0]<=-650) & (hi[:,1]>=-240) & (lo[:,1]<=-200) & (hi[:,2]>=0) & (lo[:,2]<=185)
        self.assertTrue(sr.any(), 'Missing Kitchen spice rack')
        self.assertLessEqual(float(lo[sr,2].min()), 0.5, 'Kitchen spice rack not floor-anchored')
        self.assertGreaterEqual(float(hi[sr,1].max()), -206.0, 'Kitchen spice rack detached from wall')

        hf = new_mask & (hi[:,0]>=-565) & (lo[:,0]<=-495) & (hi[:,1]>=-250) & (lo[:,1]<=-195) & (hi[:,2]>=270)
        self.assertTrue(hf.any(), 'Missing Kitchen chimney flue')
        self.assertGreaterEqual(float(hi[hf,2].max()), 364.5, 'Kitchen chimney flue detached from Ext balcony soffit')
        self.assertGreaterEqual(float(hi[hf,1].max()), -206.0, 'Kitchen chimney flue detached from partition wall')

        vr = new_mask & (hi[:,0]>=-875) & (lo[:,0]<=-320) & (hi[:,1]>=-560) & (lo[:,1]<=-320) & (hi[:,2]>=355)
        self.assertGreaterEqual(float(hi[vr,2].max()), 364.5, 'Kitchen veranda roof deck below Ext balcony soffit')

        lr = new_mask & (hi[:,0]>=-210) & (lo[:,0]<=-200) & (hi[:,1]>=112) & (lo[:,1]<=120) & (hi[:,2]>=1000)
        self.assertTrue(lr.any(), 'Missing Guestrooms bedside lantern rod')
        self.assertGreaterEqual(float(hi[lr,2].max()), 1072.0, 'Bedside lantern rod detached from ceiling rafter')

        # 5. Canopy bed drapes must not clip placed bed Bay0
        lm = d4['SM_Landmark_GrandTeahouse_Int']
        bed = d4['LM_GrandTeahouse_Sp_Guestrooms_Bay0']
        bv_world = world(np.asarray(mesh(bed['variant']).render_verts_m) * 100.0, bed)
        ang = -math.radians(lm['yawDeg'])
        cs, sn = math.cos(ang), math.sin(ang)
        bv = (bv_world - lm['locationCm']) @ np.array([[cs, sn, 0], [-sn, cs, 0], [0, 0, 1]])
        mats = np.asarray(inti.material_names)[inti.poly_material_indices]
        drape_mask = new_mask & (mats=='HouseholdClampDry') & (lo[:,0]>=-380) & (hi[:,0]<=-260) & (lo[:,1]>=0) & (hi[:,1]<=215) & (lo[:,2]>=760) & (hi[:,2]<=990)
        self.assertTrue(drape_mask.any(), 'Missing canopy drapes')
        cids = component_ids(inti)
        for cid in np.unique(cids[drape_mask]):
            dm = cids == cid
            dlo, dhi = lo[dm].min(axis=0), hi[dm].max(axis=0)
            self.assertEqual(int(((bv > dlo) & (bv < dhi)).all(axis=1).sum()), 0, 'Canopy drape clips Bay0 bed')

        # 5b. Zero-floating-component guard across all new teahouse_kitchen_and_guestrooms geometry
        all_cids = np.unique(cids)
        cid_lo = {c: lo[cids == c].min(axis=0) for c in all_cids}
        cid_hi = {c: hi[cids == c].max(axis=0) for c in all_cids}
        new_cids = list(np.unique(cids[base_n:]))
        new_cid_set = set(new_cids)
        old_cids = [c for c in all_cids if c not in new_cid_set]
        old_los = np.array([cid_lo[c] for c in old_cids])
        old_his = np.array([cid_hi[c] for c in old_cids])
        new_los = np.array([cid_lo[c] for c in new_cids])
        new_his = np.array([cid_hi[c] for c in new_cids])
        tol = 0.1
        anchored = set()
        for c in new_cids:
            clo, chi = cid_lo[c], cid_hi[c]
            if (clo[2] <= 0.5
                    or (chi[2] >= 364.0 and clo[2] < 400.0)
                    or chi[2] >= 1070.0
                    or np.any((old_los <= chi + tol).all(axis=1) & (old_his >= clo - tol).all(axis=1))):
                anchored.add(c)
        adj = {c: [] for c in new_cids}
        for i, c in enumerate(new_cids):
            hits = np.flatnonzero((new_los <= new_his[i] + tol).all(axis=1) & (new_his >= new_los[i] - tol).all(axis=1))
            for j in hits:
                if i != j:
                    adj[c].append(new_cids[j])
        visited = set(anchored)
        queue = list(anchored)
        while queue:
            u = queue.pop()
            for v in adj[u]:
                if v not in visited:
                    visited.add(v)
                    queue.append(v)
        floating = [int(c) for c in new_cids if c not in visited]
        self.assertEqual(floating, [], f'Floating new components in GrandTeahouse_Int: {floating}')

        # 6. Coplanar Z-fighting regression lock (new-vs-new AND new-vs-existing interior geometry)
        all_idx = np.arange(len(ti))
        a, b, c = ti.transpose(1, 0, 2)
        nv = np.cross(b - a, c - a)
        ln = np.linalg.norm(nv, axis=1)
        ok = ln > 1e-5
        all_idx, nv = all_idx[ok], nv[ok] / ln[ok, None]
        pd = np.einsum('ij,ij->i', nv, ti[all_idx, 0])
        planes = {}
        for il, idx in enumerate(all_idx):
            key = (round(float(nv[il,0]),2), round(float(nv[il,1]),2), round(float(nv[il,2]),2), round(float(pd[il])*10)/10.0)
            planes.setdefault(key, []).append(int(idx))
        def _clip2d(subj, clip):
            out = list(subj)
            for k in range(len(clip)):
                p0, p1 = clip[k], clip[(k+1)%len(clip)]
                ed = p1 - p0
                inp, out = out, []
                if not inp:
                    break
                s = inp[-1]
                for e in inp:
                    ein = ed[0]*(e[1]-p0[1]) - ed[1]*(e[0]-p0[0]) >= -1e-7
                    sin = ed[0]*(s[1]-p0[1]) - ed[1]*(s[0]-p0[0]) >= -1e-7
                    if ein != sin:
                        dv = e - s
                        den = ed[0]*dv[1] - ed[1]*dv[0]
                        if abs(den) > 1e-12:
                            t = ((s[0]-p0[0])*ed[1] - (s[1]-p0[1])*ed[0]) / den
                            out.append(s + t*dv)
                    if ein:
                        out.append(e)
                    s = e
            return np.asarray(out) if len(out) >= 3 else np.empty((0,2))
        mixed_pairs, large_plane_areas = 0, []
        for pkey, idxs in planes.items():
            if len(idxs) < 2 or not any(idx >= base_n for idx in idxs):
                continue
            drop = int(np.argmax(np.abs(pkey[:3])))
            ax = [k for k in range(3) if k != drop]
            p2s, bbs = [], []
            for idx in idxs:
                p2 = ti[idx][:, ax]
                if (p2[1,0]-p2[0,0])*(p2[2,1]-p2[0,1]) - (p2[1,1]-p2[0,1])*(p2[2,0]-p2[0,0]) < 0:
                    p2 = p2[[0,2,1]]
                p2s.append(p2); bbs.append((p2.min(axis=0), p2.max(axis=0)))
            plane_area = 0.0
            for i in range(len(idxs)):
                for j in range(i+1, len(idxs)):
                    if idxs[i] < base_n and idxs[j] < base_n:
                        continue
                    if bbs[i][1][0]<=bbs[j][0][0]+1e-3 or bbs[j][1][0]<=bbs[i][0][0]+1e-3 or bbs[i][1][1]<=bbs[j][0][1]+1e-3 or bbs[j][1][1]<=bbs[i][0][1]+1e-3:
                        continue
                    inter = _clip2d(p2s[i], p2s[j])
                    if len(inter) >= 3:
                        area = 0.5*abs(float(np.dot(inter[:,0], np.roll(inter[:,1],-1)) - np.dot(inter[:,1], np.roll(inter[:,0],-1))))
                        if area > 1.0:
                            plane_area += area
                            if mats[idxs[i]] != mats[idxs[j]]:
                                mixed_pairs += 1
            if plane_area > 25.0:
                large_plane_areas.append((pkey, round(plane_area, 1)))
        self.assertEqual(mixed_pairs, 0, f'Mixed-material coplanar Z-fighting pairs: {mixed_pairs}')
        self.assertEqual(large_plane_areas, [], f'Large coplanar Z-fighting planes (>25 cm2): {large_plane_areas}')

    def test_customs_house_and_connective_solids(self):
        """CustomsHouse shells and D3 connectives must be closed oriented solids inside catalog bounds."""
        for name in ('SM_Landmark_CustomsHouse_Ext', 'SM_Landmark_CustomsHouse_Int',
                     'SM_Conn_Paifang_03', 'SM_Conn_MasonryRetain_03'):
            fbx = mesh(name)
            v = np.asarray(fbx.render_verts_m) * 100.0
            b = catalog()[name]['boundsCm']
            for axis in range(3):
                self.assertGreaterEqual(float(v[:, axis].min()), b[axis] - 0.5, f'{name} axis {axis} min')
                self.assertLessEqual(float(v[:, axis].max()), b[axis + 3] + 0.5, f'{name} axis {axis} max')
            self.assertEqual(list(fbx.material_names), list(catalog()[name]['slots']), name)
            faces = np.asarray(fbx.render_polys)
            self.assertTrue(closed_shell(faces), name)
            a, bb, c = v[faces].transpose(1, 0, 2)
            vols = np.bincount(component_ids(fbx), weights=(a * np.cross(bb, c)).sum(axis=1) / 6.0)
            self.assertGreater(float(vols.min()), 0.0, f'{name}: inward solid {vols.argmin()}')

    def test_customs_house_baseboards(self):
        """Continuous >=24 cm StoneWrapDry skirt along all four interior walls, excluding Door_01."""
        fbx = mesh('SM_Landmark_CustomsHouse_Int')
        _, faces = next(triangles(fbx))
        stone = faces[np.asarray(fbx.material_names)[fbx.poly_material_indices] == 'StoneWrapDry']
        for axis, wall_c, length in ((0, 1090, 928), (1, 940, 1078)):
            for sign in (-1, 1):
                rotated = stone[:, :, [1 - axis, 2, axis]] * [1, 1, sign]
                if (axis == 1) != (sign < 0):
                    rotated = rotated[:, ::-1]
                along = np.arange(-length, length + 1, 2)
                if axis == 1 and sign < 0:
                    along = along[abs(along) >= 166]
                pts = np.array([(u, z, wall_c - 12.0) for z in (-24, 0, 24) for u in along])
                hit = surface(rotated, pts, 12.01)
                self.assertTrue(np.isfinite(hit).all(), f'CustomsHouse baseboard gap axis={axis} sign={sign}')

    def test_customs_house_doors(self):
        """Exact leaf-frame OBB 211-pose sweep for Door_01 (CourtyardGate) and Door_02 (SlidingLattice)."""
        layout = sj.load_layout()
        lot = next(l for l in layout['Lots'] if l['id'] == 'LM_CustomsHouse')
        rows = placements(3)
        doors = [d for d in layout['Doors'] if d['buildingId'] == lot['id']]
        self.assertCountEqual([d['variant'] for d in doors], ['CourtyardGate', 'SlidingLattice'])
        for kind, faces in customs_surfaces():
            for door in doors:
                row = rows[door['doorId']]
                rule = layout['DoorsIndex']['variants'][door['variant']]
                mount = sj.local_cm(row['locationCm'], lot['centerCm'], lot['yawDeg'])
                yaw = row['yawDeg'] - lot['yawDeg']
                leaf = mesh(row['variant'])
                verts = np.vstack([leaf.render_verts_m, *(v for v, _ in leaf.collision_hulls.values())]) * 100.0
                lmin, lmax = verts.min(axis=0), verts.max(axis=0)
                y_ref = mount[1]
                near_f = faces[
                    (faces[:, :, 0].max(axis=1) > -260) & (faces[:, :, 0].min(axis=1) < 260)
                    & (faces[:, :, 1].max(axis=1) > y_ref - 200) & (faces[:, :, 1].min(axis=1) < y_ref + 200)
                    & (faces[:, :, 2].min(axis=1) < 340)
                ]
                for t in np.linspace(0.0, 1.0, 211):
                    travel = t * row['hingeSign']
                    if door['variant'] == 'SlidingLattice':
                        poses = [(travel * rule['slideDistanceCm'], 0)]
                    else:
                        angle = travel * rule['openAngleDeg']
                        poses = [(0, angle), (rule['clearWidthCm'], 180 - angle)]
                    for offset, turn in poses:
                        piv = np.asarray(sj.transform_cm((offset, 0, 0), mount, yaw))
                        rad = math.radians(-(yaw + turn))
                        c, s = math.cos(rad), math.sin(rad)
                        rot = np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])
                        lf = (near_f - piv) @ rot
                        lo, hi = lf.min(axis=1), lf.max(axis=1)
                        ov = ((lo < lmax - 0.05) & (hi > lmin + 0.05)).all(axis=1)
                        self.assertFalse(ov.any(), f"{door['doorId']} obstructed by {kind} shell at t={t:.3f}")

    def test_customs_house_stair_and_well(self):
        """Grand staircase (>=204 cm clear, <=18 cm rise, >=320 cm headroom) and double-height weighing well."""
        x_stair = 929.0
        ys = np.arange(38.0, 705.1, 2.0)
        xs = x_stair + np.array([-102.0, 0.0, 102.0])
        pts = np.column_stack((np.repeat(xs, len(ys)), np.tile(ys, 3), np.tile(np.linspace(0.0, 380.0, len(ys)), 3)))
        for kind, faces in customs_surfaces():
            underside = faces[:, ::-1] * [1, 1, -1]
            zs = surface(faces, pts, 45.0).reshape(3, -1)
            self.assertTrue(np.isfinite(zs).all(), f'{kind}: missing CustomsHouse stair tread')
            rises = np.diff(zs, axis=1, prepend=0.0, append=380.0)
            self.assertGreaterEqual(float(rises.min()), -0.01)
            self.assertLessEqual(float(rises.max()), 18.0)
            self.assertGreaterEqual(int((rises > 2.0).sum(axis=1).min()), 20)
            pts_c = pts.copy()
            pts_c[:, 2] = zs.ravel() + 601.0
            ceil_z = -surface(underside, pts_c * [1, 1, -1], 600.0)
            self.assertGreaterEqual(float((ceil_z - zs.ravel()).min()), 320.0)
            # Weighing well open ceiling above the double-height open bay (clear of gantry beam at y=348)
            well_c = -surface(underside, np.array([[-465.0, 240.0, -650.0]]), 600.0)[0]
            self.assertTrue(np.isfinite(well_c) and well_c >= 690.0, f'{kind}: blocked weighing well ceiling')

    def test_customs_house_contacts(self):
        """Every LM_CustomsHouse_Sp_* interior item must bear within 1.0 cm on floor or parent."""
        lot = next(l for l in sj.load_layout()['Lots'] if l['id'] == 'LM_CustomsHouse')
        _, local = next(customs_surfaces())
        shell = world(local, dict(locationCm=lot['centerCm'], yawDeg=lot['yawDeg']))
        d3 = placements(3)
        checked = Counter()
        for key, row in d3.items():
            if not key.startswith('LM_CustomsHouse_Sp_'):
                continue
            pts = feet(row, 0.25)
            if row['supportId'] == 'Ground':
                support = shell
                checked['floor'] += 1
            else:
                parent = d3[row['supportId']]
                _, pfaces = next(triangles(mesh(parent['variant'])))
                support = world(pfaces, parent)
                checked['tabletop'] += 1
            z = surface(support, pts, 10.0)
            self.assertLessEqual(float(abs(pts[:, 2] - z).max()), 1.0, key)
        self.assertGreaterEqual(checked['floor'], 28)
        self.assertGreaterEqual(checked['tabletop'], 30)

    def test_customs_house_enclosure_and_causeway(self):
        """Guard against exterior/court air-holes, paifang blockage, and HUB_D3_01 causeway step regression."""
        ext = mesh('SM_Landmark_CustomsHouse_Ext')
        inti = mesh('SM_Landmark_CustomsHouse_Int')
        ve = np.asarray(ext.render_verts_m) * 100.0
        te = ve[np.asarray(ext.render_polys)]
        loe, hie = te.min(axis=1), te.max(axis=1)
        mats = np.asarray(ext.material_names)[ext.poly_material_indices]
        vi = np.asarray(inti.render_verts_m) * 100.0
        ti = vi[np.asarray(inti.render_polys)]
        loi, hii = ti.min(axis=1), ti.max(axis=1)
        # 1. Zero unglazed sky-holes on exterior walls & court partitions
        for xw, ym in ((-1092.0, 350.0), (1092.0, 350.0)):
            for zm in (190.0, 560.0):
                cnt = int(((loe[:, 0] <= xw + 25) & (hie[:, 0] >= xw - 25) & (loe[:, 1] <= ym + 70) & (hie[:, 1] >= ym - 70) & (loe[:, 2] <= zm + 50) & (hie[:, 2] >= zm - 50)).sum())
                self.assertGreater(cnt, 8, f'Open exterior sky-hole x={xw} z={zm}')
        for xm in (-680.0, 680.0):
            cnt = int(((loi[:, 0] <= xm + 70) & (hii[:, 0] >= xm - 70) & (loi[:, 1] <= -185) & (hii[:, 1] >= -215) & (loi[:, 2] <= 240) & (hii[:, 2] >= 150)).sum())
            self.assertGreater(cnt, 20, f'Open court partition hole x={xm}')
        # 2. Portico & upper veranda open-cage LatticeClamp lanterns present
        for name, (x0, x1, y0, y1, z0, z1) in (
            ('Portico_E', (-225, -190, -1025, -990, 250, 305)),
            ('Portico_W', (190, 225, -1025, -990, 250, 305)),
        ):
            in_b = (loe[:, 0] >= x0) & (hie[:, 0] <= x1) & (loe[:, 1] >= y0) & (hie[:, 1] <= y1) & (loe[:, 2] >= z0) & (hie[:, 2] <= z1)
            self.assertGreaterEqual(int((in_b & (mats == 'LatticeClamp')).sum()), 8, f'{name} missing LatticeClamp')
        # 3. Paifang passage strictly clear below z=420 cm for |y|<100
        pf = mesh('SM_Conn_Paifang_03')
        for kind, pfaces in triangles(pf):
            lo, hi = pfaces.min(axis=1), pfaces.max(axis=1)
            self.assertFalse(((lo[:, 1] < 100.0) & (hi[:, 1] > -100.0) & (lo[:, 2] < 420.0) & (hi[:, 2] > 5.0)).any(),
                             f'SM_Conn_Paifang_03 {kind} passage blocked')
        # 4. HUB_D3_01 -> CONN_D3_041 -> Door_01 walkway smoothness (<=15 cm step)
        d3 = placements(3)
        pav = d3['Street_D3']
        c41 = d3['CONN_D3_041']
        lot = next(l for l in sj.load_layout()['Lots'] if l['id'] == 'LM_CustomsHouse')
        lot_pose = dict(locationCm=lot['centerCm'], yawDeg=lot['yawDeg'])
        heights = terrain()
        ys = np.arange(-16800.0, -20601.0, -4.0)
        xs = np.array([-4260.0, -4200.0, -4140.0])
        wpts = np.column_stack((np.repeat(xs, len(ys)), np.tile(ys, 3), np.full(len(ys) * 3, 495.0)))
        for kind, sfaces in triangles(mesh(pav['variant'])):
            _, c41_f = [t for t in triangles(mesh(c41['variant'])) if t[0] == kind][0]
            _, lm_f = [t for t in customs_surfaces() if t[0] == kind][0]
            fl = landscape(heights, wpts).max(axis=0)
            for fw in (world(sfaces, pav), world(c41_f, c41), world(lm_f, lot_pose)):
                fl = np.maximum(fl, surface(fw, wpts, 80.0))
            max_step = float(abs(np.diff(fl.reshape(3, -1), axis=1)).max())
            self.assertLessEqual(max_step, 15.0, f'HUB_D3_01 causeway step {max_step:.2f} cm > 15 cm ({kind})')

    def test_customs_house_remediation_guards(self):
        """Guard against floating components, mixed-material coplanar Z-fighting, window clips, and prop overlaps."""
        tol = 0.1

        def floating_count(name, anchor_meshes=()):
            fbx = mesh(name)
            v = np.asarray(fbx.render_verts_m) * 100.0
            f = np.asarray(fbx.render_polys)
            cids = component_ids(fbx)
            uc = np.unique(cids)
            lo = np.array([v[f[cids == c]].min(axis=(0, 1)) for c in uc])
            hi = np.array([v[f[cids == c]].max(axis=(0, 1)) for c in uc])
            ext_lo, ext_hi = [], []
            for am in anchor_meshes:
                af = mesh(am)
                av = np.asarray(af.render_verts_m) * 100.0
                afp = np.asarray(af.render_polys)
                ac = component_ids(af)
                for c in np.unique(ac):
                    ext_lo.append(av[afp[ac == c]].min(axis=(0, 1)))
                    ext_hi.append(av[afp[ac == c]].max(axis=(0, 1)))
            ext_lo = np.array(ext_lo) if ext_lo else np.empty((0, 3))
            ext_hi = np.array(ext_hi) if ext_hi else np.empty((0, 3))
            anchored = set()
            for i in range(len(uc)):
                if lo[i, 2] <= 0.5:
                    anchored.add(i)
                elif len(ext_lo) and np.any((ext_lo <= hi[i] + tol).all(axis=1) & (ext_hi >= lo[i] - tol).all(axis=1)):
                    anchored.add(i)
            visited = set(anchored)
            q = list(anchored)
            while q:
                u = q.pop()
                for j in np.flatnonzero((lo <= hi[u] + tol).all(axis=1) & (hi >= lo[u] - tol).all(axis=1)):
                    if j not in visited:
                        visited.add(j)
                        q.append(j)
            return len(uc) - len(visited)

        # 1. Zero floating components in CustomsHouse Int (Ext+Int graph), CustomsHouse Ext, and Paifang_03
        self.assertEqual(floating_count('SM_Landmark_CustomsHouse_Int', ('SM_Landmark_CustomsHouse_Ext',)), 0)
        self.assertEqual(floating_count('SM_Landmark_CustomsHouse_Ext'), 0)
        self.assertEqual(floating_count('SM_Conn_Paifang_03'), 0)

        # 2. Mixed-material coplanar Z-fighting guard (Paifang_03 full mesh; CustomsHouse_Int crafted zones)
        def _clip2d(subj, clip):
            out = list(subj)
            for k in range(len(clip)):
                p0, p1 = clip[k], clip[(k + 1) % len(clip)]
                ed = p1 - p0
                inp, out = out, []
                if not inp:
                    break
                s = inp[-1]
                for e in inp:
                    ein = ed[0] * (e[1] - p0[1]) - ed[1] * (e[0] - p0[0]) >= -1e-7
                    sin = ed[0] * (s[1] - p0[1]) - ed[1] * (s[0] - p0[0]) >= -1e-7
                    if ein != sin:
                        dv = e - s
                        den = ed[0] * dv[1] - ed[1] * dv[0]
                        if abs(den) > 1e-12:
                            t = ((s[0] - p0[0]) * ed[1] - (s[1] - p0[1]) * ed[0]) / den
                            out.append(s + t * dv)
                    if ein:
                        out.append(e)
                    s = e
            return np.asarray(out) if len(out) >= 3 else np.empty((0, 2))

        def mixed_coplanar_hits(fbx, tri_mask=None):
            v = np.asarray(fbx.render_verts_m) * 100.0
            ti = v[np.asarray(fbx.render_polys)]
            mats = np.asarray(fbx.material_names)[fbx.poly_material_indices]
            if tri_mask is not None:
                ti = ti[tri_mask]
                mats = mats[tri_mask]
            a, b, c = ti.transpose(1, 0, 2)
            nv = np.cross(b - a, c - a)
            ln = np.linalg.norm(nv, axis=1)
            ok = ln > 1e-5
            idx_all = np.flatnonzero(ok)
            nv = nv[ok] / ln[ok, None]
            pd = np.einsum('ij,ij->i', nv, ti[idx_all, 0])
            planes = {}
            for il, idx in enumerate(idx_all):
                key = (round(float(nv[il, 0]), 2), round(float(nv[il, 1]), 2),
                       round(float(nv[il, 2]), 2), round(float(pd[il]) * 10) / 10.0)
                planes.setdefault(key, []).append(int(idx))
            hits = []
            for pkey, idxs in planes.items():
                if len(idxs) < 2 or len(set(mats[idxs])) < 2:
                    continue
                drop = int(np.argmax(np.abs(pkey[:3])))
                ax = [k for k in range(3) if k != drop]
                p2s, bbs = [], []
                for idx in idxs:
                    p2 = ti[idx][:, ax]
                    if (p2[1, 0] - p2[0, 0]) * (p2[2, 1] - p2[0, 1]) - (p2[1, 1] - p2[0, 1]) * (p2[2, 0] - p2[0, 0]) < 0:
                        p2 = p2[[0, 2, 1]]
                    p2s.append(p2)
                    bbs.append((p2.min(axis=0), p2.max(axis=0)))
                area_m = 0.0
                for i in range(len(idxs)):
                    for j in range(i + 1, len(idxs)):
                        if mats[idxs[i]] == mats[idxs[j]]:
                            continue
                        if (bbs[i][1][0] <= bbs[j][0][0] + 1e-3 or bbs[j][1][0] <= bbs[i][0][0] + 1e-3
                                or bbs[i][1][1] <= bbs[j][0][1] + 1e-3 or bbs[j][1][1] <= bbs[i][0][1] + 1e-3):
                            continue
                        inter = _clip2d(p2s[i], p2s[j])
                        if len(inter) >= 3:
                            area = 0.5 * abs(float(np.dot(inter[:, 0], np.roll(inter[:, 1], -1))
                                                   - np.dot(inter[:, 1], np.roll(inter[:, 0], -1))))
                            if area > 1.0:
                                area_m += area
                if area_m > 1.0:
                    hits.append((pkey, round(area_m, 1)))
            return hits

        self.assertEqual(mixed_coplanar_hits(mesh('SM_Conn_Paifang_03')), [], 'SM_Conn_Paifang_03 mixed coplanar')
        inti = mesh('SM_Landmark_CustomsHouse_Int')
        vi = np.asarray(inti.render_verts_m) * 100.0
        ti = vi[np.asarray(inti.render_polys)]
        lo, hi = ti.min(axis=1), ti.max(axis=1)
        zones = (
            ('Door_02_transom', (lo[:, 0] >= -95) & (hi[:, 0] <= 95) & (lo[:, 1] >= -226) & (hi[:, 1] <= -174) & (lo[:, 2] >= 260) & (hi[:, 2] <= 346)),
            ('DeclarationCounters_top', (lo[:, 1] >= -95) & (hi[:, 1] <= -25) & (lo[:, 2] >= 105) & (hi[:, 2] <= 135)),
            ('InspectionYard_skids', (lo[:, 1] >= -610) & (hi[:, 1] <= -510) & (lo[:, 2] >= 12) & (hi[:, 2] <= 95)),
            ('WeighingScales_bales', (lo[:, 1] >= 780) & (hi[:, 1] <= 860) & (lo[:, 2] >= 0.2) & (hi[:, 2] <= 125)),
        )
        for zname, mask in zones:
            with self.subTest(zone=zname):
                self.assertEqual(mixed_coplanar_hits(inti, mask), [], f'CustomsHouse_Int {zname} coplanar Z-fighting')

        # 3. HUB_D3_01 CustomsYard_* prop-vs-prop clearance check (zero solid AABB interpenetration)
        d3 = placements(3)
        cy = {k: r for k, r in d3.items() if k.startswith('CustomsYard_')}
        boxes = {}
        for k, r in cy.items():
            wv = world(np.asarray(mesh(r['variant']).render_verts_m) * 100.0, r)
            boxes[k] = (wv.min(axis=0), wv.max(axis=0))
        keys = sorted(boxes)
        for i in range(len(keys)):
            for j in range(i + 1, len(keys)):
                k1, k2 = keys[i], keys[j]
                if cy[k1]['supportId'] == k2 or cy[k2]['supportId'] == k1:
                    continue
                ov = np.minimum(boxes[k1][1], boxes[k2][1]) - np.maximum(boxes[k1][0], boxes[k2][0])
                self.assertFalse((ov > 0.5).all(), f'{k1} clips {k2} by {np.round(ov, 1)} cm')

    def test_v0212_d2_unified_census_and_gpu_batches(self):
        """Verify the current D2 census, 5B/8A seam, Counter keys, outdoor recipes, and <=64/batch GPU caps."""
        layout = sj.load_layout()
        cat = catalog()
        rows = {k: r for d in range(1, 7) for k, r in placements(d).items()}
        d2_lots = [l for l in layout['Lots'] if layout['DistrictById'][l['id']] == 2]
        d2_standing = [l for l in d2_lots if l['kind'] != 'OpenAir']
        d2_spaces = [s for s in layout['Spaces'] if layout['DistrictById'][s['buildingId']] == 2]
        d2_doors = [d for d in layout['Doors'] if layout['DistrictById'][d['buildingId']] == 2]
        d2_open_sf = [l for l in d2_standing if l.get('apertureKind') == 'OpenStorefront']
        d2_conns = [c for c in layout['Connectives'] if layout['DistrictById'][c['id']] == 2]
        d2_stalls = [s for s in layout['Stalls'] if layout['DistrictById'][s['id']] == 2]
        d2_scenes = [s for s in layout['Scenes'] if layout['DistrictById'][s['id']] == 2]
        for data, minimum in (
                (d2_standing, 102), (d2_lots, 104), (layout['Lots'], 445),
                (d2_spaces, 196), (layout['Spaces'], 844), (d2_open_sf, 60),
                (d2_doors, 94), (layout['Doors'], 426)):
            self.assertGreaterEqual(len(data), minimum)
        self.assertEqual((len(d2_standing), len(d2_lots), len(layout['Lots'])), (105, 107, 536))
        self.assertEqual((len(d2_spaces), len(layout['Spaces'])), (200, 987))
        self.assertEqual((len(d2_open_sf), len(d2_doors), len(layout['Doors'])), (62, 96, 485))
        self.assertEqual((len(d2_conns), len(layout['Connectives']), len(cat)), (30, 134, sj.EXPECTED_MODELS))
        self.assertEqual((len(d2_stalls), len(d2_scenes)), (112, 63))
        self.assertIn('SM_Conn_MarketArcade_09', cat)
        d2_rows = placements(2)
        counter_rooms = [s for s in d2_spaces if s.get('hasOpenFrontCounter')]
        self.assertEqual(len(counter_rooms), 62)
        for sp in counter_rooms:
            self.assertIn(f"{sp['id']}_Counter", d2_rows, f"Missing Counter row for {sp['id']}")
        # 5B/8A seam checks: BLD_D2_065 open-front counter & CONN_D2_022 veranda cover box
        bld_065 = next(l for l in d2_standing if l['id'] == 'BLD_D2_065')
        self.assertEqual(bld_065.get('apertureKind'), 'OpenStorefront')
        self.assertIn('BLD_D2_065_Sp_01_Counter', d2_rows)
        conn_022 = next(c for c in d2_conns if c['id'] == 'CONN_D2_022')
        self.assertEqual(conn_022['design'], 'SM_Conn_MarketArcade_04')
        self.assertEqual(conn_022['centerCm'], [180, 8260, 350])
        self.assertEqual(conn_022['yawDeg'], 174)
        cov_022 = next(cv for cv in layout['Cover'] if cv['id'] == 'COV_CONN_D2_022')
        self.assertEqual(cov_022['ownerId'], 'CONN_D2_022')
        self.assertEqual(cov_022['boxCm'], [-265, 7958, 350, 625, 8562, 730])
        check_outdoor(layout, rows, cat)
        batches = local_batches(layout, rows, cat)
        self.assertLessEqual(len(batches), 48)
        self.assertGreaterEqual(sum(len(v) for v in batches.values()), 180)
        for (dist, kind), sites in batches.items():
            self.assertTrue(1 <= len(sites) <= 64, f'D{dist} {kind} has {len(sites)} sites')
        self.assertIn((2, 'Drip'), batches)
        self.assertIn((5, 'Drip'), batches)
        for req_id in ('CONN_D2_022', 'BLD_D2_065', 'CONN_D2_062', 'CONN_D2_067', 'CONN_D2_069',
                       'CONN_D2_098', 'CONN_D2_099', 'CONN_D2_100'):
            self.assertIn(req_id, d2_rows)

    def test_v0213_d5_unified_census_and_gpu_batches(self):
        """Verify current D5 census, relocated CONN_D5_053 stair margin, and 15 Counter keys."""
        layout = sj.load_layout()
        cat = catalog()
        d5_lots = [l for l in layout['Lots'] if layout['DistrictById'][l['id']] == 5]
        d5_standing = [l for l in d5_lots if l['kind'] != 'OpenAir']
        d5_spaces = [s for s in layout['Spaces'] if layout['DistrictById'][s['buildingId']] == 5]
        d5_doors = [d for d in layout['Doors'] if layout['DistrictById'][d['buildingId']] == 5]
        d5_open_sf = [l for l in d5_standing if l.get('apertureKind') == 'OpenStorefront']
        d5_conns = [c for c in layout['Connectives'] if layout['DistrictById'][c['id']] == 5]
        d5_stalls = [s for s in layout['Stalls'] if layout['DistrictById'][s['id']] == 5]
        d5_scenes = [s for s in layout['Scenes'] if layout['DistrictById'][s['id']] == 5]
        self.assertEqual((len(d5_standing), len(d5_lots), len(layout['Lots'])), (112, 112, 536))
        self.assertEqual((len(d5_spaces), len(layout['Spaces'])), (208, 987))
        self.assertEqual((len(d5_open_sf), len(d5_doors), len(layout['Doors'])), (15, 109, 485))
        self.assertEqual((len(d5_conns), len(layout['Connectives']), len(cat)), (25, 134, sj.EXPECTED_MODELS))
        self.assertEqual((len(d5_stalls), len(d5_scenes)), (28, 50))
        self.assertEqual((len(layout['Stalls']), len(layout['Scenes'])), (290, 250))
        self.assertIn('SM_Conn_MarketArcade_10', cat)
        self.assertIn('SM_Conn_MasonryRetain_11', cat)
        # DEC-144 relocated CONN_D5_053 scholar well coordinates & >= 100 cm stair-margin assertion
        c53 = next(c for c in d5_conns if c['id'] == 'CONN_D5_053')
        self.assertEqual(c53['centerCm'], [18525, 1710, 1948])
        climb = next(l for l in layout['Links'] if l['id'] == 'LNK_D5_ScholarCourtClimb')
        wx, wy = c53['centerCm'][:2]
        pts = climb['pointsCm']
        min_d = min(
            math.hypot(
                wx - (pts[i][0] + max(0.0, min(1.0, ((wx - pts[i][0]) * (pts[i + 1][0] - pts[i][0])
                                                     + (wy - pts[i][1]) * (pts[i + 1][1] - pts[i][1]))
                                               / max(1e-6, (pts[i + 1][0] - pts[i][0]) ** 2
                                                     + (pts[i + 1][1] - pts[i][1]) ** 2)))
                      * (pts[i + 1][0] - pts[i][0])),
                wy - (pts[i][1] + max(0.0, min(1.0, ((wx - pts[i][0]) * (pts[i + 1][0] - pts[i][0])
                                                     + (wy - pts[i][1]) * (pts[i + 1][1] - pts[i][1]))
                                               / max(1e-6, (pts[i + 1][0] - pts[i][0]) ** 2
                                                     + (pts[i + 1][1] - pts[i][1]) ** 2)))
                      * (pts[i + 1][1] - pts[i][1])),
            )
            for i in range(len(pts) - 1)
        )
        well_b = cat[c53['design']]['boundsCm']
        well_r = max(abs(well_b[0]), abs(well_b[3]), abs(well_b[1]), abs(well_b[4]))
        stair_margin_cm = min_d - climb['widthCm'] / 2.0 - well_r
        self.assertGreaterEqual(stair_margin_cm, 100.0, f'CONN_D5_053 stair margin {stair_margin_cm:.1f} cm < 100 cm')
        d5_rows = placements(5)
        counter_rooms = [s for s in d5_spaces if s.get('hasOpenFrontCounter')]
        self.assertEqual(len(counter_rooms), 15)
        for sp in counter_rooms:
            self.assertIn(f"{sp['id']}_Counter", d5_rows, f"Missing Counter row for {sp['id']}")
        for req_id in ('CONN_D5_079', 'CONN_D5_083', 'CONN_D5_084', 'CONN_D5_053',
                       'BLD_D5_057', 'BLD_D5_110', 'BLD_D5_111', 'BLD_D5_112'):
            self.assertIn(req_id, d5_rows)

    def test_v0214_city_wide_census_and_batches(self):
        """Verify all-six-district census totals, closed SJ0221 inventory, counters and GPU batches."""
        layout = sj.load_layout()
        cat = catalog()
        dmap = layout['DistrictById']
        standing_by_d = Counter(dmap[l['id']] for l in layout['Lots'] if l['kind'] != 'OpenAir')
        rooms_by_d = Counter(dmap[s['buildingId']] for s in layout['Spaces'])
        sf_by_d = Counter(dmap[l['id']] for l in layout['Lots']
                          if l['kind'] != 'OpenAir' and l.get('apertureKind') == 'OpenStorefront')
        doors_by_d = Counter(dmap[d['buildingId']] for d in layout['Doors'])
        ground_links_by_d = Counter(
            int(l['ownerId'][1:]) if str(l.get('ownerId', '')).startswith('D') and str(l['ownerId'])[1:].isdigit()
            else dmap.get(l['id'], 0)
            for l in layout['Links']
            if l.get('kind') not in ('hub', 'air', 'canal')
        )
        conns_by_d = Counter(dmap[c['id']] for c in layout['Connectives'])
        stalls_by_d = Counter(dmap[s['id']] for s in layout['Stalls'])
        scenes_by_d = Counter(dmap[s['id']] for s in layout['Scenes'])
        self.assertEqual(dict(standing_by_d), {1: 139, 2: 105, 3: 65, 4: 72, 5: 112, 6: 38})
        self.assertEqual(dict(rooms_by_d), {1: 236, 2: 200, 3: 130, 4: 143, 5: 208, 6: 70})
        self.assertEqual(dict(sf_by_d), {1: 85, 2: 62, 3: 20, 4: 41, 5: 15, 6: 14})
        self.assertEqual(dict(doors_by_d), {1: 111, 2: 96, 3: 64, 4: 69, 5: 109, 6: 36})
        self.assertEqual(sum(ground_links_by_d.values()), 87)
        self.assertEqual(dict(conns_by_d), {1: 22, 2: 30, 3: 21, 4: 20, 5: 25, 6: 16})
        self.assertEqual(len({c['design'] for c in layout['Connectives']}), 69)
        self.assertEqual(dict(stalls_by_d), {1: 46, 2: 112, 3: 32, 4: 52, 5: 28, 6: 20})
        self.assertEqual(dict(scenes_by_d), {1: 36, 2: 63, 3: 36, 4: 41, 5: 50, 6: 24})
        self.assertGreaterEqual(len(layout['Cover']), 488)
        self.assertEqual(len(layout['Cover']), 582)
        self.assertGreaterEqual(len(cat), 810)
        self.assertEqual(len(cat), 1090)
        for stem in ('SM_Conn_MarketArcade_11', 'SM_Conn_MasonryRetain_12', 'SM_Conn_Paifang_07',
                     'SM_Conn_OverheadSpan_13', 'SM_Conn_CivicFocal_13'):
            self.assertIn(stem, cat, f'Missing v0.2.16 connective {stem} in catalog')
        rows = {k: r for d in range(1, 7) for k, r in placements(d).items()}
        counter_rooms = [s for s in layout['Spaces'] if s.get('hasOpenFrontCounter')]
        self.assertEqual(len(counter_rooms), 237)
        for sp in counter_rooms:
            self.assertIn(f"{sp['id']}_Counter", rows, f"Missing Counter row for {sp['id']}")
        batches = local_batches(layout, rows, cat)
        self.assertLessEqual(len(batches), 48)
        for (dist, kind), sites in batches.items():
            self.assertTrue(1 <= len(sites) <= 64, f'D{dist} {kind} has {len(sites)} sites')

    def test_v0216_d3_census_and_relocated_paifang(self):
        """Verify current D3 counts, COV_CONN_D3_109, zero Bedroom ground trade rooms, and relocated CONN_D3_103."""
        layout = sj.load_layout()
        dmap = layout['DistrictById']
        d3_lots = [l for l in layout['Lots'] if dmap[l['id']] == 3]
        d3_standing = [l for l in d3_lots if l['kind'] != 'OpenAir']
        d3_spaces = [s for s in layout['Spaces'] if dmap[s['buildingId']] == 3]
        d3_doors = [d for d in layout['Doors'] if dmap[d['buildingId']] == 3]
        d3_sf = [l for l in d3_standing if l.get('apertureKind') == 'OpenStorefront']
        d3_conns = [c for c in layout['Connectives'] if dmap[c['id']] == 3]
        d3_stalls = [s for s in layout['Stalls'] if dmap[s['id']] == 3]
        d3_scenes = [s for s in layout['Scenes'] if dmap[s['id']] == 3]
        d3_cover = [cv for cv in layout['Cover']
                    if '_D3_' in cv['id'] or 'LM_CustomsHouse' in cv['id'] or 'LM_PortGuildhall' in cv['id']]
        self.assertEqual((len(d3_standing), len(d3_lots), len(d3_spaces)), (65, 65, 130))
        self.assertEqual((len(d3_sf), len(d3_doors), len(d3_conns)), (20, 64, 21))
        self.assertEqual((len(d3_stalls), len(d3_scenes), len(d3_cover)), (32, 36, 73))

        # Relocated CONN_D3_103 clears CONN_D3_015 by >= 20 m (resolves PROBE2-03).
        c103 = next(c for c in d3_conns if c['id'] == 'CONN_D3_103')
        c015 = next(c for c in d3_conns if c['id'] == 'CONN_D3_015')
        self.assertEqual(c103['centerCm'], [4200, -25100, 630])
        self.assertGreaterEqual(math.hypot(c103['centerCm'][0] - c015['centerCm'][0],
                                           c103['centerCm'][1] - c015['centerCm'][1]), 2000.0)

        # Additive receiving arcade COV_CONN_D3_109 present; zero Bedroom ground rooms in D3 trade lots.
        cov_ids = {cv['id'] for cv in d3_cover}
        self.assertIn('COV_CONN_D3_109', cov_ids)
        self.assertIn('COV_CONN_D3_104', cov_ids)
        bad_bedrooms = [s['id'] for s in d3_spaces if s.get('floor') == 0 and s.get('purpose') == 'Bedroom']
        self.assertEqual(bad_bedrooms, [], f'Residual ground-floor Bedroom rooms in D3: {bad_bedrooms}')
        d3_rows = placements(3)
        for req_id in ('BLD_D3_040', 'BLD_D3_051', 'BLD_D3_055', 'BLD_D3_056',
                       'CONN_D3_103', 'CONN_D3_109', 'CONN_D3_110', 'CONN_D3_111', 'CONN_D3_112'):
            self.assertIn(req_id, d3_rows)

    def test_v0214_protected_motion_sites(self):
        from assemble_shuangjin import outdoor_recipes
        from shuangjin_street_levels import PROTECTED_ALL
        layout, cat = sj.load_layout(), catalog()
        rows = {k:r for d in range(1,7) for k,r in placements(d).items()}
        batches = local_batches(layout,rows,cat)
        self.assertEqual(batches,local_batches(layout,rows,cat))
        protected = 0
        for recipe in outdoor_recipes():
            if recipe['id'] not in PROTECTED_ALL or 'resolvedCanopyBoxCm' not in recipe:
                continue
            primary = rows[recipe['items'][0]['id']]
            x,y,_,u,v,w = recipe['resolvedCanopyBoxCm']
            depth = cat[primary['variant']]['spanCm'][1]
            pos = sj.transform_cm((0,-depth/2,-60),((x+u)/2,(y+v)/2,w),recipe['workYawDeg'])
            self.assertIn((pos,(35,35,60)),batches[recipe['district'],'Drip'],recipe['id'])
            protected += 1
        self.assertEqual(protected,31)

    def test_v0214_offline_viewer(self):
        from regions.shuangjin import iter_districts
        folder = ROOT/'docs/reviews/v0.2.14-shuangjin-all'
        html = (folder/'index.html').read_text(encoding='utf8')
        data = (folder/'city.js').read_text(encoding='utf8')
        self.assertNotRegex(html+data, r'(?i)https?://|//cdn\.|\bfetch\(')
        for control in ('cycle','split','map','model','frame','kpis'):
            self.assertIn(f'id="{control}"',html)
        city = json.loads(data.removeprefix('const city=').rstrip(';\n'))
        lots = {r['id'] for r in sj.load_layout()['Lots'] if r['kind']!='OpenAir'}
        viewer_lots = {r[0] for r in city['lots']}
        self.assertEqual(len(viewer_lots), 432)
        self.assertTrue(viewer_lots.issubset(lots))
        self.assertEqual(sum(r[-1] for r in city['lots']),58)
        self.assertEqual(len(city['cameras']),12)
        images = folder/'images'
        for district, mod in iter_districts():
            cameras = mod.collect_cycles_cameras()
            ids = [key for key in city['cameras'] if key.startswith(district.upper()+'_')]
            self.assertEqual(len(ids),2)
            for key in ids:
                self.assertEqual(city['cameras'][key],json.loads(json.dumps(cameras[key])))
                source = folder.with_name(folder.name+'-proposal')/'images/baseline'/f'{key}.jpg'
                self.assertEqual(source.read_bytes(),(images/source.name).read_bytes())
                self.check_frames(images,key,3,(1280,720))
        for hero in ('BlackMarketDen','PortGuildhall','MartialHall','MarketArcade_11'):
            self.assertIn(f'value="{hero}"',html)
            self.check_frames(images,hero,12,(1024,1024))

    def check_frames(self, images, key, count, size):
        from PIL import Image
        unique = set()
        for frame in range(count):
            path = images/f'{key}-{frame}.jpg'
            self.assertFalse(path.is_symlink())
            with Image.open(path) as im:
                self.assertEqual(im.size,size)
                im.load()
                unique.add(im.resize((32,32)).tobytes())
        self.assertEqual(len(unique),count,key)

    def test_v0214_compiled_staging_parity(self):
        """Verify compiled Staging/City resolves Textile_24, BLD_D5_031 Keepsake/LastTask, and Wave-1 D4 parity."""
        import hashlib
        from assemble_shuangjin import outdoor_recipes
        from regions.shuangjin import d4
        from test_shuangjin_d5_a import _bvh_tris_intersect, _world_tris

        layout = sj.load_layout()
        recipes = {r['id']: r for r in outdoor_recipes() if r['district'] == 4}
        d4_order = [s['id'] for s in layout['Stalls'] + layout['Scenes'] if layout['DistrictById'][s['id']] == 4]
        protected_d4 = [recipes[k] for k in d4_order if k in d4.PROTECTED_D4_IDS]
        self.assertEqual(len(protected_d4), 14)
        self.assertEqual(
            hashlib.sha256(json.dumps(protected_d4, sort_keys=True).encode()).hexdigest(),
            '1fbd978b4a1fb7bb6f270897832db9d450b7fe6b64dd7c876d2ccb0c779abef8',
        )
        d4_rows = placements(4)
        rim = feet(d4_rows['STL_D4_032_Item_0'])
        for kind, faces in triangles(mesh('SM_Street_D4_Connections')):
            self.assertLessEqual(float(np.max(abs(rim[:, 2] - surface(faces, rim, 250)))), 1.0, kind)

        d1_rows = placements(1)
        sew = d1_rows['BLD_D1_054_Sp_01_Sewing1']
        self.assertEqual(sew['variant'], 'SM_Trace_Textile_24')
        sew_parent = d1_rows[sew['supportId']]
        sew_top = _world_tris(mesh(sew_parent['variant']), sew_parent['locationCm'], sew_parent['yawDeg'])
        self.assertLessEqual(float(np.max(abs(feet(sew)[:, 2] - surface(sew_top, feet(sew), 2)))), 1.0)

        d5_rows = placements(5)
        keep, last = d5_rows['BLD_D5_031_Sp_01_Keepsake'], d5_rows['BLD_D5_031_Sp_01_LastTask']
        table = d5_rows[keep['supportId']]
        table_top = _world_tris(mesh(table['variant']), table['locationCm'], table['yawDeg'])
        for row in (keep, last):
            self.assertLessEqual(float(np.max(abs(feet(row)[:, 2] - surface(table_top, feet(row), 2)))), 1.0, row['id'])
        keep_tris = _world_tris(mesh(keep['variant']), keep['locationCm'], keep['yawDeg'], 0.01)
        last_tris = _world_tris(mesh(last['variant']), last['locationCm'], last['yawDeg'], 0.01)
        self.assertFalse(_bvh_tris_intersect(keep_tris, last_tris))
        self.assertFalse(_bvh_tris_intersect(keep_tris, table_top))

    def test_v0212_canal_warehouse_contacts_and_bounds(self):
        """LM_CanalWarehouse Ext/Int match SJ0212 catalog bounds and all 4-hall props seat <=1.0 cm."""
        cat = catalog()
        for name in ('SM_Landmark_CanalWarehouse_Ext', 'SM_Landmark_CanalWarehouse_Int'):
            fbx = mesh(name)
            v = np.asarray(fbx.render_verts_m) * 100.0
            b = cat[name]['boundsCm']
            for axis in range(3):
                self.assertGreaterEqual(float(v[:, axis].min()), b[axis] - 0.5, f'{name} axis {axis} min')
                self.assertLessEqual(float(v[:, axis].max()), b[axis + 3] + 0.5, f'{name} axis {axis} max')
            self.assertEqual(list(fbx.material_names), list(cat[name]['slots']), name)
        lot = next(l for l in sj.load_layout()['Lots'] if l['id'] == 'LM_CanalWarehouse')
        ext_f = next(triangles(mesh('SM_Landmark_CanalWarehouse_Ext')))[1]
        int_f = next(triangles(mesh('SM_Landmark_CanalWarehouse_Int')))[1]
        shell = world(np.concatenate((ext_f, int_f)), dict(locationCm=lot['centerCm'], yawDeg=lot['yawDeg']))
        d2 = placements(2)
        checked = Counter()
        for key, row in d2.items():
            if not key.startswith('LM_CanalWarehouse_Sp_'):
                continue
            pts = feet(row, 0.25)
            if row['supportId'] == 'Ground':
                support = shell
                checked['floor'] += 1
            else:
                parent = d2[row['supportId']]
                support = world(next(triangles(mesh(parent['variant'])))[1], parent)
                checked['parent'] += 1
            z = surface(support, pts, 10.0)
            self.assertLessEqual(float(abs(pts[:, 2] - z).max()), 1.0, key)
        self.assertGreaterEqual(checked['floor'], 20)
        self.assertGreaterEqual(checked['parent'], 10)

    def test_v0212_d2_offline_change_viewer_integrity(self):
        """Verify docs/reviews/v0.2.12-shuangjin-d2/index.html is zero-CDN with valid relative assets."""
        viewer_dir = ROOT / 'docs/reviews/v0.2.12-shuangjin-d2'
        index_path = viewer_dir / 'index.html'
        self.assertTrue(index_path.is_file(), 'Missing offline District Interactive Change Viewer')
        html = index_path.read_text(encoding='utf-8')
        self.assertGreater(len(html), 4000)
        # Zero external CDN or HTTP(S) asset links (XML SVG namespace is the only permitted URI)
        urls = re.findall(r'https?://[^\s"\'<>]+|//cdn\.[^\s"\'<>]+', html, flags=re.IGNORECASE)
        external = [u for u in urls if u != 'http://www.w3.org/2000/svg']
        self.assertEqual(external, [], f'External/CDN URLs forbidden in offline viewer: {external}')
        m = re.search(r'const DATA = (\{.*?\});\s*\n', html, flags=re.DOTALL)
        self.assertIsNotNone(m, 'Missing embedded DATA payload in index.html')
        data = json.loads(m.group(1))
        self.assertEqual(len(data['plates']), 10, 'Expected C1-C10 before/after plates')
        for plate in data['plates']:
            for key in ('before', 'after', 'alt'):
                rel = plate.get(key)
                if not rel:
                    continue
                self.assertFalse(rel.startswith(('/', 'http://', 'https://')), rel)
                p = (viewer_dir / rel).resolve()
                self.assertTrue(p.is_file() and p.stat().st_size > 1024, f'Missing plate asset: {rel}')
        self.assertEqual(len(data['cycles']), 5, 'Expected 5 Wave 2 sub-zones in cycle scrubber')
        for sz in data['cycles']:
            self.assertEqual(len(sz['frames']), 4, f"{sz['id']} must have 4 critique cycles")
            for fr in sz['frames']:
                for key in ('primary', 'detail', 'night'):
                    p = (viewer_dir / fr[key]).resolve()
                    self.assertTrue(p.is_file() and p.stat().st_size > 1024, f"Missing cycle asset: {fr[key]}")
        self.assertGreaterEqual(len(data['turntable']), 12, 'Expected >=12 LM_CanalWarehouse 360 turntable frames')
        for tf in data['turntable']:
            p = (viewer_dir / tf['src']).resolve()
            self.assertTrue(p.is_file() and p.stat().st_size > 1024, f"Missing turntable asset: {tf['src']}")
        self.assertEqual(len(data['map']['lots']), 100)
        self.assertEqual(len(data['map']['connectives']), 22)
        self.assertEqual(len(data['map']['voids']), 12)
        self.assertEqual(len(data['map']['cameras']), 10)
        for rel in ('images/baseline-map.jpg', 'images/proposed-map.jpg'):
            p = (viewer_dir / rel).resolve()
            self.assertTrue(p.is_file() and p.stat().st_size > 1024, f'Missing map image: {rel}')
        self.assertGreaterEqual(len(data['census']), 10)
        self.assertGreaterEqual(len(data['gates']), 5)


if __name__=='__main__':
    unittest.main(verbosity=2)
