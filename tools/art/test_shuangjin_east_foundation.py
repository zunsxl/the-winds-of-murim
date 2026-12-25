'''T-TOOL-17. Measure the east foundation in exported centimetres.'''
import itertools
import math
from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT/'tools/dcc'), str(ROOT/'tools/art'), str(ROOT/'tools/city')]
import build_shuangjin_doors as doors
import build_shuangjin_interiors as rooms
import shuangjin_common as sj
import shuangjin_street_levels as levels
from shuangjin_v0214_tables import V0214_CORRIDORS
from PIL import Image
from lint_art import inspect_fbx_extended
from test_shuangjin_d2_foundation import h16_diagonals_cm, obb_gap_2d, ray_top_z, world_verts_cm
from test_shuangjin_d5_foundation import _load_lfs_blob_at_commit
from test_shuangjin_floors import intersections, triangles
from tools.city.shuangjin_census import EXPECTED, MINIMUM

BASE = '2c314c9f94f50d9480736b98c02d94765f1511b0'
SEATS = {4: {40:952, 46:1052, 48:1054, 50:1114}, 6: {2:2300, 3:2300, 7:2358, 8:2380}}
# World XY survey rectangles inside Lantern Fork, the full tailor_steps
# moon-gate walk/return, and the Shrine Procession. Compare every local face,
# including collision.
PROTECTED = {4:(9300,-6700,10000,-6100), 5:(18950,-17850,20200,-16500),
             6:(-5150,23900,-4750,24800)}


def local_faces(faces, rect):
    mask = ((faces.min(axis=1)[:,:2] <= rect[2:]) &
            (faces.max(axis=1)[:,:2] >= rect[:2])).all(axis=1)
    # Preserve winding. Ignore reordering of independent collision boxes.
    return sorted(map(tuple, faces[mask].round(3).reshape(-1,9)))


def profile(faces):
    return faces, faces.min(axis=1), faces.max(axis=1)


def touches(a,b):
    '''Triangle SAT after hierarchical AABB rejection, including coplanar edges.'''
    for _ in range(2):
        lo, hi = b.min(axis=(0,1)), b.max(axis=(0,1))
        a = a[((a.max(axis=1)>=lo)&(a.min(axis=1)<=hi)).all(axis=1)]
        if not len(a):
            return False
        a,b = b,a
    if len(a)*len(b)>32768:
        if len(b)>len(a):
            a,b = b,a
        centers = a.mean(axis=1)
        axis = np.ptp(centers,axis=0).argmax()
        left,right = np.array_split(a[np.argsort(centers[:,axis])],2)
        return touches(left,b) or touches(right,b)
    i,j = np.where(((a.max(axis=1)[:,None]>=b.min(axis=1)) &
                    (a.min(axis=1)[:,None]<=b.max(axis=1))).all(axis=2))
    if not len(i):
        return False
    a,b = a[i],b[j]
    ea,eb = (np.roll(t,1,axis=1)-t for t in (a,b))
    na,nb = (np.cross(e[:,0],e[:,1]) for e in (ea,eb))
    axes = [na,nb]
    for k in range(3):
        axes.extend((np.cross(na,ea[:,k]),np.cross(nb,eb[:,k])))
        axes.extend(np.cross(ea[:,k],eb[:,m]) for m in range(3))
    da,db = (np.einsum('nij,knj->nik',t,np.asarray(axes)) for t in (a,b))
    return ((da.max(axis=1)>=db.min(axis=1)) & (db.max(axis=1)>=da.min(axis=1))).all(axis=1).any()


class EastFoundation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.city = sj.load_layout()
        cls.catalog = sj.load_catalog()
        cls.lots = {r['id']:r for r in cls.city['Lots'] if r['districtId'][:2] in ('D4','D5','D6')}
        cls.modular = [r for r in cls.lots.values() if r['kind']=='Modular']
        cls.kits = {k:cls.mesh(k) for k in sorted({r['design'] for r in cls.modular})}
        with Image.open(ROOT/'Staging/Terrain/T_Shuangjin_H16.png') as im:
            cls.ground = (np.asarray(im, dtype=float)-32768)*100/128

    @classmethod
    def mesh(cls, stem, original=False):
        path = cls.catalog[stem]['mesh']
        return inspect_fbx_extended(_load_lfs_blob_at_commit(path, BASE) if original else ROOT/path)

    def test_close_pairs_and_side_reach(self):
        original = {f'SM_Kit_D{d}_{n:02d}' for d in (4, 5, 6) for n in range(1, 11)}
        court = {f'SM_Kit_D4_{n}' for n in range(11, 17)}
        crest = {f'SM_Kit_D6_{n}' for n in range(11, 15)}
        self.assertEqual(set(self.kits), original | court | crest)
        bounds = {}
        for stem, mesh in self.kits.items():
            points = np.asarray(mesh.render_verts_m)*100
            bounds[stem] = points.min(axis=0), points.max(axis=0)
            if stem.startswith('SM_Kit_D6_') or stem in sj.D4_SIDE_EXTRA:
                self.assertLessEqual(len(mesh.render_polys), 65000, stem)
                half = next(r['footprintCm'][2][0] for r in self.modular if r['design']==stem)
                self.assertLessEqual(abs(points[:,0]).max(),half+8.001,stem)
                # Continuous sill pan behind the floor joints.
                pan = points[np.isclose(points[:,2], -27, atol=.01)]
                self.assertGreaterEqual(np.ptp(pan[:,0]),2*half-10,stem)
        close = dict(D4=0,D5=0,D6=0)
        for a,b in itertools.combinations(self.modular,2):
            if math.dist(a['centerCm'][:2],b['centerCm'][:2])>2000:
                continue
            def gap(roof):
                args = []
                for lot in (a,b):
                    limits = bounds[lot['design']] if roof else lot['footprintCm'][::2]
                    args.extend((lot['centerCm'],lot['yawDeg'],*limits))
                return obb_gap_2d(*args)
            if a['districtId']==b['districtId'] and gap(False)<120:
                close[a['districtId'][:2]] += 1
            if gap(True)<=0:
                with self.subTest(pair=(a['id'],b['id'])):
                    def geometry(lot):
                        m = self.kits[lot['design']]
                        return world_verts_cm(m,lot['centerCm'],lot['yawDeg'])[np.asarray(m.render_polys)]
                    self.assertFalse(touches(geometry(a),geometry(b)))
        for district,count in zip(close,(1,30,4)):
            self.assertGreaterEqual(close[district],count,close)

    def test_front_elevations(self):
        for stem, mesh in self.kits.items():
            if stem.startswith('SM_Kit_D4_'):
                y = self.catalog[stem]['sockets']['Door_01'][1]
                def facade(part):
                    v = np.asarray(part.render_verts_m)
                    return v[v[:,1]*100 < y+1]
                current = facade(mesh)
                self.assertGreater(len(current), 100, stem)
                if stem in sj.COURT_STYLES:
                    # These six houses postdate BASE. The front drip line
                    # stands 55 cm beyond the sill and spans the whole bay.
                    lot = next(r for r in self.modular if r['design'] == stem)
                    half, depth = lot['footprintCm'][2]
                    self.assertEqual(y, -depth, stem)
                    self.assertAlmostEqual(current[:, 1].min()*100, y-55, delta=.01, msg=stem)
                    self.assertLessEqual(current[:, 0].min()*100, -half+.01, stem)
                    self.assertGreaterEqual(current[:, 0].max()*100, half-.01, stem)
                else:
                    before = facade(self.mesh(stem,True))
                    self.assertGreater(len(before),100)
                    np.testing.assert_array_equal(before,current,err_msg=stem)

    def check_grand_stairs(self, parts):
        '''The 224 cm grand flights exceed the modular detector's 220 cm maximum.'''
        boxes = np.asarray([v for mesh in parts for v,_ in mesh.collision_hulls.values()])*100
        size = np.ptp(boxes,axis=1)
        centers = boxes.mean(axis=1)
        run,width = np.sort(size[:,:2],axis=1).T
        treads = (run>=23.99)&(run<=65)&(abs(width-224)<.01)&(size[:,2]>15)&(size[:,2]<=18.001)
        self.assertEqual(treads.sum(),43)
        for i in np.flatnonzero(treads):
            half = np.array([100.,100.,160.])
            half[np.argmin(size[i,:2])] = .01
            center = centers[i]+[0,0,160+size[i,2]/2]
            self.assertTrue(doors.section_clear(boxes,centers,size,center,half),center)

    def test_door_sweeps_and_bays(self):
        variants = self.city['DoorsIndex']['variants']
        leaves = {}
        for variant in variants:
            (points,_), = self.mesh(f'SM_Door_{variant}_01').collision_hulls.values()
            v = np.asarray(points)*100
            leaves[variant] = v.min(axis=0), v.max(axis=0)
        frames = {k:doors.envelope(self.mesh(k)) for k in self.catalog if k.startswith('SM_Storefront_')}
        checked = set()
        bays = 0
        for stem in sorted({r['design'] for r in self.lots.values()}):
            parts = [self.kits[stem]] if stem in self.kits else [self.mesh(stem+s) for s in ('_Ext','_Int')]
            if stem.endswith('HarborShrine'):
                parts.extend(self.mesh('SM_Landmark_SignalTower'+s) for s in ('_Ext','_Int'))
            with self.subTest(stairs=stem):
                if stem=='SM_Landmark_GrandTeahouse':
                    self.check_grand_stairs(parts)
                else:
                    doors.check_treads(parts,stem not in self.kits or self.catalog[stem]['typology']!='1StoryWork')
            bounds = [np.vstack(group) for group in zip(*(doors.envelope(m) for m in parts))]
            for lot in self.lots.values():
                if lot['design']!=stem:
                    continue
                if lot['apertureKind']=='OpenStorefront':
                    sill = parts[0].sockets_cm[f'SOCKET_{stem}_Storefront']
                    frame = frames[lot['storefrontFrame']]
                    lo,hi = [np.vstack((a-sill,b)) for a,b in zip(bounds,frame)]
                    mask = (lo[:,2]<279.999) & (hi[:,2]>.001)
                    doors.assert_clear((lo[mask,:2]+hi[mask,:2])/2,(hi[mask,:2]-lo[mask,:2])/2,
                                       (0,0),(120,100),0)
                    bays += 1
                for leaf in self.city['Doors']:
                    if leaf['buildingId']!=lot['id']:
                        continue
                    checked.add(leaf['doorId'])
                    with self.subTest(door=leaf['doorId'],kit=stem):
                        pivot = sj.local_cm(leaf['locationCm'],lot['centerCm'],lot['yawDeg'])
                        stops = doors.mounted_stops(lot,leaf,self.city,variants)
                        kind = leaf['variant']
                        rel_bounds = tuple(p-pivot for p in bounds)
                        width = doors.sweep(leaf,variants[kind],rel_bounds,leaves[kind],stops)
                        self.assertGreaterEqual(width,160)
        for kind, actual in (('Doors', len(checked)), ('Fronts', bays)):
            self.assertGreaterEqual(actual, sum(MINIMUM[kind][3:]))
            self.assertEqual(actual, sum(EXPECTED[kind][3:]))

    def test_lantern_upper_approach(self):
        """Use the signed, quantized mounts in furnished rooms. Keep both well guards."""
        stem = 'SM_Kit_D4_03'
        kit = self.kits[stem]
        socket = kit.sockets_cm[f'SOCKET_{stem}_UpperDoor_01']
        self.assertEqual(doors.check_treads([kit]),20)
        boxes = np.array([v for v,_ in kit.collision_hulls.values()])*100
        lo,hi = boxes.min(axis=1),boxes.max(axis=1)
        for start,end in (((-57,-276,360),(-57,104,465)),((-260,109,360),(-58,109,465))):
            cover = (lo<=np.array(start)+.01).all(axis=1) & (hi>=np.array(end)-.01).all(axis=1)
            self.assertTrue(cover.any(),f'Unprotected stairwell from {start} to {end}')
        # The lower canopy arms must finish in the rear wall. Check the
        # visible faces as well as collision, right up to the skirting.
        start,end = doors.envelope(kit)
        toe = (start < (244,385.4,376)).all(axis=1) & (end > (-244,345,360.01)).all(axis=1)
        self.assertFalse(toe.any(),'Bracket comes through the boards')

        rows = sj.read_table(ROOT/'Staging/City/Placement_D4.json')
        mounts = {r['id']:r for r in rows if r['layer']=='Door'}
        screens = {d['doorId']:d for d in self.city['Doors'] if d['doorId'].endswith('_UpperDoor_01')}
        rule = self.city['DoorsIndex']['variants']['SlidingLattice']
        extra = (rule['clearWidthCm']-rule['slideDistanceCm'])/2
        occupied = {}
        for lot in self.modular:
            if lot['design']!=stem:
                continue
            key = lot['id']
            door = key+'_UpperDoor_01'
            with self.subTest(lot=key):
                opening = np.array(socket, dtype=float)
                if lot['apertureKind']=='OpenStorefront':
                    row = mounts[door]
                    self.assertEqual(row['hingeSign'], -1)
                    self.assertEqual(row['locationCm'], screens[door]['locationCm'])
                    self.assertEqual((row['yawDeg']-lot['yawDeg'])%360,0)
                    opening = np.array(sj.local_cm(row['locationCm'],lot['centerCm'],lot['yawDeg']))
                    self.assertLessEqual(math.dist(opening,socket),1)
                    opening[0] -= row['hingeSign']*extra
                else:
                    self.assertNotIn(door,mounts)
                aisle = (*(opening-[80,120,0]), *(opening+[80,120,250]))
                # The 200 cm passage beside the rail narrows only at the
                # doorway. Reserve the full standing height on the way in.
                passage = (-54,-248,360,146,112,680)
                furniture = [r for r in rows if r['spaceId']==key+'_Sp_02']
                occupied[key] = len(furniture)
                for item in furniture:
                    local = sj.local_cm(item['locationCm'],lot['centerCm'],lot['yawDeg'])
                    data = dict(item,offsetCm=local,yawDeg=item['yawDeg']-lot['yawDeg'])
                    bounds = rooms.envelope(data,self.catalog)
                    self.assertFalse(rooms.overlaps(bounds,aisle),item['id'])
                    self.assertFalse(rooms.overlaps(bounds,passage),item['id'])
        self.assertEqual(set(occupied),{f'BLD_D4_{i:03}' for i in (3,7,22,33,47,54,62)})
        self.assertTrue(all(occupied.values()))

    def test_streets(self):
        modular = [lot for lot in self.city['Lots'] if lot['kind']=='Modular']
        for d,rect in PROTECTED.items():
            stem = f'SM_Street_D{d}_Connections'
            mesh = self.mesh(stem)
            self.assertLessEqual(len(mesh.render_polys),280000)
            baseline = self.mesh(stem,True)
            for (kind,faces),(_,original) in zip(triangles(mesh),triangles(baseline),strict=True):
                with self.subTest(district=d,kind=kind,check='protected'):
                    before = local_faces(original,rect)
                    self.assertTrue(before)
                    after = local_faces(faces,rect)
                    self.assertEqual(len(before),len(after))
                    self.assertTrue(before==after)
                with self.subTest(district=d,kind=kind,check='floors'):
                    self.assertEqual(list(intersections(faces,modular)),[])
                if d==5:
                    continue
                _,lo,hi = profile(faces)
                for number,z in SEATS[d].items():
                    key = f'BLD_D{d}_{number:03}'
                    lot = self.lots[key]
                    sill = mesh.sockets_cm[f'SOCKET_{stem}_Sill_{key}']
                    self.assertEqual(lot['centerCm'][2],z)
                    self.assertAlmostEqual(sill[2],z,delta=.01)
                    for run in (50,150,240,300):
                        x,y,_ = sj.transform_cm((0,-run,0),sill,lot['yawDeg'])
                        top = ray_top_z(faces,lo,hi,x,y)
                        self.assertIsNotNone(top,key)
                        self.assertLessEqual(abs(top-z),25,(key,kind,run,top))
                if d==4:
                    sill = mesh.sockets_cm[f'SOCKET_{stem}_Sill_LM_GrandTeahouse']
                    np.testing.assert_allclose(sill,[9750,-2800,800],atol=.01)
                    region = (hi[:,0]>=8950)&(lo[:,0]<=9750)&(hi[:,1]>=-3000)&(lo[:,1]<=-2600)
                    court = profile(faces[region])
                    for y in range(-2950,-2649,25):
                        tops = [ray_top_z(*court,x,y) for x in range(8985,9750,10)]
                        self.assertNotIn(None,tops)
                        self.assertLessEqual(max(abs(np.diff(tops))),18,(kind,y))
                        self.assertAlmostEqual(tops[-1],800,delta=1)
                    if kind=='visible':
                        full_region = (hi[:,0]>=9000)&(lo[:,0]<=9750)&(hi[:,1]>=-4400)&(lo[:,1]<=-1200)
                        full_court = profile(faces[full_region])
                        for y in range(-4350,-1249,50):
                            for x in range(9020,9745,25):
                                top = ray_top_z(*full_court,x,y)
                                if top is not None:
                                    self.assertGreaterEqual(top+0.5,h16_diagonals_cm(self.ground,x,y)[1],(x,y))
                    if kind=='collision':
                        for name,(hv,_) in mesh.collision_hulls.items():
                            arr = np.asarray(hv)*100
                            hlo,hhi = arr.min(0),arr.max(0)
                            sx,sy,sz = hhi-hlo
                            if sx>=80 and sy>=80 and 25<=sz<=350 and hlo[0]>=12600:
                                c_pts = [(hlo[0],hlo[1]),(hhi[0],hlo[1]),(hhi[0],hhi[1]),
                                         (hlo[0],hhi[1]),((hlo[0]+hhi[0])/2,(hlo[1]+hhi[1])/2)]
                                h_min = min(h16_diagonals_cm(self.ground,px,py)[0] for px,py in c_pts)
                                self.assertLessEqual(hlo[2],h_min+2.0,(name,hlo.tolist(),h_min))
                additions = [r for r in V0214_CORRIDORS if r['district']==d]
                self.assertEqual(len(additions),4)
                routes = list(additions)
                if d==6:
                    routes.append(next(r for r in self.city['Links'] if r['id']=='LNK_D6_EastRidgeVillage'))
                for link in routes:
                    path = levels.EAST_RIBBONS.get(link['id'],link['pointsCm'])
                    prev = None
                    for a,b in itertools.pairwise(path):
                        keep = ((hi[:,:2]>=np.minimum(a,b)[:2]-1) &
                                (lo[:,:2]<=np.maximum(a,b)[:2]+1)).all(axis=1)
                        local = profile(faces[keep])
                        samples = np.linspace(a,b,max(6,math.ceil(math.dist(a,b)/20))+1)
                        tops = [ray_top_z(*local,x,y) for x,y,_ in samples[1:-1]]
                        with self.subTest(link=link['id'],kind=kind,start=a):
                            self.assertNotIn(None,tops)
                            steps = [abs(q-p) for p,q in itertools.pairwise(tops)]
                            if prev is not None:
                                steps.append(abs(tops[0]-prev))
                            self.assertLessEqual(max(steps),18.01)
                            if kind=='visible':
                                for (x,y,_),z_top in zip(samples[1:-1],tops,strict=True):
                                    self.assertGreaterEqual(z_top+0.5,h16_diagonals_cm(self.ground,x,y)[1])
                        prev = tops[-1]
                if d==6 and kind=='collision':
                    for name,(hv,_) in mesh.collision_hulls.items():
                        arr = np.asarray(hv)*100
                        hlo,hhi = arr.min(0),arr.max(0)
                        sx,sy,sz = hhi-hlo
                        if sx>=80 and sy>=80 and 25<=sz<=350 and -16000<hlo[0]<-7000 and hlo[1]>19500:
                            c_pts = [(hlo[0],hlo[1]),(hhi[0],hlo[1]),(hhi[0],hhi[1]),
                                     (hlo[0],hhi[1]),((hlo[0]+hhi[0])/2,(hlo[1]+hhi[1])/2)]
                            h_min = min(h16_diagonals_cm(self.ground,px,py)[0] for px,py in c_pts)
                            self.assertLessEqual(hlo[2],h_min+2.0,(name,hlo.tolist(),h_min))

    def test_scholar_well(self):
        well = next(r for r in self.city['Connectives'] if r['id']=='CONN_D5_053')
        self.assertEqual(tuple(well['centerCm']),levels.SCHOLAR_WELL)
        x,y,z = levels.SCHOLAR_WELL
        # Prove >= 100 cm clearance off LNK_D5_ScholarCourtClimb stair edge.
        climb = next(r for r in self.city['Links'] if r['id']=='LNK_D5_ScholarCourtClimb')
        well_r = max(abs(v) for v in self.catalog[well['design']]['boundsCm'][:2])
        min_d = min(
            math.hypot(
                x - (a[0] + max(0.0, min(1.0, ((x-a[0])*(b[0]-a[0])+(y-a[1])*(b[1]-a[1]))
                                         / max(1e-6, (b[0]-a[0])**2+(b[1]-a[1])**2))) * (b[0]-a[0])),
                y - (a[1] + max(0.0, min(1.0, ((x-a[0])*(b[0]-a[0])+(y-a[1])*(b[1]-a[1]))
                                         / max(1e-6, (b[0]-a[0])**2+(b[1]-a[1])**2))) * (b[1]-a[1])),
            )
            for a,b in itertools.pairwise(climb['pointsCm'])
        )
        self.assertGreaterEqual(min_d - climb['widthCm']/2 - well_r, 100.0)
        # The former site was an enclosed room. The entire court installation
        # must bear on outdoor paving, including both collision and render faces.
        lot = self.lots['BLD_D5_055']
        gate = next(d for d in self.city['Doors'] if d['buildingId']=='BLD_D5_055')
        self.assertEqual(gate['hingeSign'], -1)
        street = self.mesh('SM_Street_D5_Connections')
        for kind,faces in triangles(street):
            with self.subTest(surface='street_threshold', kind=kind):
                p = profile(faces)
                for dx in (-well_r, 0, well_r):
                    for dy in (-well_r, 0, well_r):
                        self.assertAlmostEqual(ray_top_z(*p, x+dx, y+dy), z, delta=1.0)
                gate_front = ray_top_z(*p, 19450, 1080)
                self.assertIsNotNone(gate_front)
                self.assertAlmostEqual(gate_front, lot['centerCm'][2], delta=5.0)
                scn34 = ray_top_z(*p, 18720, 1440)
                self.assertIsNotNone(scn34)
                self.assertAlmostEqual(scn34, 1941, delta=5.0)

    def test_all_default_shop_bays(self):
        ids = set()
        lamps = set()
        for space in self.city['Spaces']:
            if not space['hasOpenFrontCounter']:
                continue
            lot = next(r for r in self.city['Lots'] if r['id']==space['buildingId'])
            app = rooms.issue(None,space,lot,({},set()),self.catalog)
            items = app['furniture']
            rooms.validate(items,space,self.catalog,lot)
            stock = {o['id']:o for o in items}
            ids.add(space['id']+'_'+stock['Counter']['id'])
            self.assertEqual(stock['Counter']['variant'],rooms.model('F29'))
            self.assertEqual(stock['Shelves']['variant'],rooms.model('F16'))
            self.assertEqual(stock['Kettle']['variant'],rooms.model('D13'))
            self.assertEqual(stock['Kettle']['supportId'],'Counter')
            self.assertEqual(self.catalog[stock['TradeLamp']['variant']]['pivot'],'Suspension')
            self.assertTrue(any(o['id'] in ('F1','Stool0') for o in items))
            if lot['design'] not in lamps:
                lamps.add(lot['design'])
                mesh = self.kits.get(lot['design']) or self.mesh(lot['design'])
                boxes = np.asarray([v for v,_ in mesh.collision_hulls.values()])*100
                lo,hi = boxes.min(axis=1),boxes.max(axis=1)
                lamp = stock['TradeLamp']
                self.assertTrue(rooms.lamp_bears_on_soffit(mesh,lamp['offsetCm']),lot['design'])
                box = rooms.envelope(lamp,self.catalog)
                self.assertFalse(((lo<np.array(box[3:])-.01)&(hi>np.array(box[:3])+.01)).all(axis=1).any(),
                                 lot['design'])
        cartway = {'BLD_D2_102_Sp_01_Counter', 'BLD_D2_103_Sp_01_Counter'}
        yard = {f'BLD_D1_{n:03d}_Sp_01_Counter' for n in (66,67,68,70)}
        d34_infill = {f'{lot}_Sp_01_Counter' for lot in sj.COURT_LOTS | sj.RIM_FITTINGS.keys()}
        self.assertLessEqual(cartway | yard, ids)
        crest = {f'BLD_D6_{n:03d}_Sp_01_Counter' for n in (34, 37)}
        self.assertLessEqual(crest, ids)
        wharf = {lot['id'] + '_Sp_01_Counter' for lot in self.city['Lots']
                 if lot['id'] in sj.WHARF_LOTS and lot['apertureKind'] == 'OpenStorefront'}
        self.assertEqual(len(wharf), 51)
        self.assertLessEqual(wharf, ids)
        self.assertEqual(len(ids-cartway-yard-d34_infill-crest-wharf), sum(MINIMUM['Fronts']))
        self.assertEqual(len(ids-cartway-yard-wharf), 180)
        self.assertEqual(len(ids-yard-wharf), 182)
        self.assertGreaterEqual(len(ids), sum(MINIMUM['Fronts']))
        self.assertEqual(len(ids), sum(EXPECTED['Fronts']))
        compiled = [a for preset in rooms.rooms() for a in preset['applications'] if a.get('hasOpenFrontCounter')]
        self.assertEqual({a['spaceId']+'_Counter' for a in compiled},ids)
        for app in compiled:
            self.assertEqual(sum(o['id']=='Counter' for o in app['furniture']),1,app['spaceId'])


if __name__=='__main__':
    unittest.main()
