"""T-TOOL-07: independently sample the staged Landscape, flow and dry-mask contracts."""
import itertools
import math
import sys
import tempfile
from pathlib import Path
import json
import unittest

import numpy as np
from PIL import Image
from scipy.ndimage import label, map_coordinates

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools.terrain import generate_shuangjin_terrain as terrain
from tools.art import lint_art

sj = terrain.sj


class ShuangjinTerrain(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg, cls.controls, cls.districts, cls.city = terrain.load_inputs()
        cls.maps = {}
        for fp in terrain.OUTPUT.glob('T_Shuangjin_*.png'):
            with Image.open(fp) as image:
                cls.maps[fp.stem.removeprefix('T_Shuangjin_')] = np.array(image)
        cls.z = (cls.maps['H16'].astype(float) - 32768) / 128

    def test_repeatable_bake(self):
        rebuilt = terrain.generate(self.cfg, self.controls, self.districts, self.city)
        self.assertEqual(len(rebuilt), 14)
        self.assertEqual(self.maps.keys(), rebuilt.keys())
        for name, pixels in rebuilt.items():
            with self.subTest(name=name):
                np.testing.assert_array_equal(self.maps[name], pixels, strict=True)

    def test_landscape_profile_and_seating(self):
        self.assertEqual(self.maps['H16'].dtype, np.uint16)
        self.assertEqual(self.z.shape, (1009, 1009))
        self.assertLess(self.z[:, 0].max(), -8)
        self.assertGreater(self.z[:, -1].min(), 26)
        # The inland climb from timber through market and tea street to the two residential benches.
        profile = self.z[504, np.array([-200, -150, -55, 32, 109, 170, 212, 232, 380]) + 504]
        self.assertTrue((np.diff(profile) > 0).all(), profile)
        lots = self.city['Lots']
        self.assertEqual(sum(lot['kind'] != 'OpenAir' for lot in lots),340)
        self.assertEqual(sum(lot['kind'] == 'OpenAir' for lot in lots),5)
        limits = np.full_like(self.z, np.inf)
        for lot in lots:
            x,y,z = lot['centerCm']
            # Independently project the footprint, including fractional edge cells.
            a = math.radians(lot['yawDeg'])
            c,s = math.cos(a),math.sin(a)
            bounds = np.array(lot['footprintCm']) @ np.array([[c,s],[-s,c]])+[x,y]
            xs,ys = [slice(503+math.ceil(min(v)/100-1e-8),506+math.floor(max(v)/100+1e-8)) for v in bounds.T]
            with self.subTest(building=lot['id']):
                if lot['kind'] == 'OpenAir':
                    center = map_coordinates(self.z, [[504+y/100], [504+x/100]], order=1)[0]
                    self.assertLessEqual(center*100, z-2)
                    # Bound all vertices of every touched cell, including both
                    # possible triangle diagonals at the sub-metre margins.
                    self.assertLessEqual(self.z[ys,xs].max()*100, z-2)
                    self.assertIn(lot['districtId'][:2], ('D1', 'D2'))
                    self.assertLess(self.z[ys,xs].min(), -1.6)
                else:
                    # Rasterize intersecting cells with projections onto both local axes.
                    yy, xx = np.mgrid[ys,xs]
                    uv = np.stack((xx-504-x/100, yy-504-y/100), axis=-1) @ [[c,-s],[s,c]]
                    hit = np.all(abs(uv) <= np.max(lot['footprintCm'],axis=0)/100 + abs(c)+abs(s)+1e-8,axis=2)
                    np.minimum(limits[ys,xs],z/100-0.02,where=hit,out=limits[ys,xs])
                    center = map_coordinates(self.z, [[504+y/100], [504+x/100]], order=1)[0]
                    self.assertAlmostEqual(center, z/100-0.02, delta=0.004)
        pads = np.isfinite(limits)
        np.testing.assert_allclose(self.z[pads],limits[pads],atol=0.004)
        for link in self.city['Links']:
            if 'FreightPier' in link['design']:
                x,y,_ = link['pointsCm'][-1]
                self.assertTrue(-3.5 < self.z[504+round(y/100),504+round(x/100)] < -1.6)

    def test_paving_exclusion(self):
        mask = self.maps['Mask_PavingExclude']
        self.assertEqual(mask.shape, self.z.shape)
        self.assertEqual(mask.dtype, np.uint8)
        np.testing.assert_array_equal(np.unique(mask), [0, 255])
        self.assertFalse(mask[:, :200].any())
        beds = np.zeros_like(mask, bool)
        y,x = np.ogrid[-504:505,-504:505]
        for row in self.city['Connectives']:
            if row['treePitBoundsCm']:
                a,b,c,d = row['treePitBoundsCm']
                beds |= (x*100>=a)&(x*100<=c)&(y*100>=b)&(y*100<=d)
        self.assertTrue(beds.any())
        self.assertFalse(mask[beds].any())
        for link in self.city['Links']:
            if link['kind'] == 'hub':
                cx,cy,_ = link['centerCm']
                hx,hy = link['halfCm']
                self.assertTrue(mask[(abs(x*100-cx)<=hx)&(abs(y*100-cy)<=hy)&~beds].all())
            elif link['kind'] in ('street','alley','quay','stair_street','gallery'):
                for p,q in itertools.pairwise(np.array(link['pointsCm'])[:,:2]):
                    u,v = q-p
                    normal = np.array([-v,u])/np.hypot(u,v)
                    for offset in (-0.5,0,0.5):
                        pts = np.linspace(p,q,300) + normal*link['widthCm']*offset
                        i,j = np.rint(pts/100+504).astype(int).T
                        self.assertTrue(((mask[j,i]==255)|beds[j,i]).all(),link['id'])

    def test_protected_perimeter(self):
        for name,pixels in self.maps.items():
            if name in ('ContactMap', 'Mask_PavingExclude'):
                continue
            n = len(pixels)
            if name == 'Mask_InteriorDry':
                x,y = (np.arange(n)+0.5)*25-26400,(np.arange(n)+0.5)*28.125-28800
            elif n == 1024:
                x = y = (np.arange(n)+0.5)*100800/1024-50400
            else:
                x = y = (np.arange(n)-504)*100
            collar = (x<=-25500) | (x>=23500) | (abs(y[:,None])>=28000)
            with self.subTest(name=name):
                np.testing.assert_array_equal(pixels[collar],terrain.baseline_map(name)[collar],strict=True)

    def test_navigable_troughs_and_directed_current(self):
        self.assertEqual(label(self.z < 0)[1], 1)
        flow = self.maps['WaterFlowMap']
        self.assertEqual(flow.shape, (1024, 1024, 3))
        self.assertEqual(flow.dtype, np.uint8)
        self.assertTrue(np.all(flow[:, 0, 1] > 128))
        self.assertTrue(np.all(flow[:, 0, 2] > 0))
        for name, canal in self.cfg['canals'].items():
            self.assertGreaterEqual(len(canal['pointsM']), 2)
            for a, b in itertools.pairwise(canal['pointsM']):
                with self.subTest(canal=name, start=a):
                    tangent = np.subtract(b, a)
                    length = np.linalg.norm(tangent)
                    centers = np.linspace(a, b, int(4 * length) + 1)
                    # Sample a swath, not just the control points. Bilinear sampling
                    # catches a single dry vertex or plug between stations.
                    normal = np.array([-tangent[1], tangent[0]]) / length
                    for offset in range(-3, 4):
                        coords = (centers + offset * normal + 504).T[::-1]
                        self.assertLess(map_coordinates(self.z, coords, order=1).max(), -1.6)
                    cols, rows = ((centers + 504) * 1024 / 1008).astype(int).T
                    values = flow[rows, cols]
                    self.assertGreater(values[:, 2].min(), 0)
                    self.assertGreater(np.dot(values[len(values) // 2, :2] - 127.5, tangent), 0)

    def test_six_normalized_districts_and_weather_inputs(self):
        total = np.zeros_like(self.z, dtype=np.uint16)
        for i, name in enumerate(terrain.LAYERS):
            mask = self.maps['Mask_' + name]
            self.assertEqual(mask.shape, self.z.shape)
            self.assertEqual(mask.dtype, np.uint8)
            total += mask
            d = self.districts[i]
            x, y = (int(v / 100) + 504 for v in d['centroidCm'])
            self.assertEqual(mask[y, x], 255)
            self.assertTrue(((mask > 0) & (mask < 255)).any())
        self.assertTrue((total == 255).all())
        for name in ('Flow', 'Cavity', 'Puddle'):
            mask = self.maps['Mask_' + name]
            self.assertEqual(mask.shape, self.z.shape)
            self.assertEqual(mask.dtype, np.uint8)
            self.assertGreater(np.ptp(mask), 0)
        self.assertFalse(self.maps['Mask_Puddle'][self.z < 0].any())

    def test_contact_distances_berths_and_clear_channel(self):
        contact = self.maps['ContactMap']
        self.assertEqual(contact.shape,(2048,2048,4))
        self.assertEqual(contact.dtype,np.uint8)
        self.assertTrue(all(np.ptp(c)>0 for c in contact.transpose(2,0,1)))
        # Directly interpolate the zero crossings across the North reach.
        for x in (-113,-96,-72,-48):
            i = round((x+504)*2048/1008-0.5)
            col = self.z[:,504+x]
            j, = np.flatnonzero((col[425:445]<0)&(col[424:444]>=0))+424
            shore = j+col[j]/(col[j]-col[j+1])-504
            for k in range(-4,5):
                v = int((shore+504)*2048/1008)+k
                dist = abs((v+0.5)*1008/2048-504-shore)
                self.assertAlmostEqual(contact[v,i,0]/255,min(1,dist/2),delta=0.05)
        catalog = sj.load_catalog()
        self.assertEqual(len(self.city['Berths']),84)
        routes = {name: canal['pointsM'] for name,canal in self.cfg['canals'].items()}
        # In v3 two merchant moorings straddle the *estuary extension* of
        # North. Prove a continuous 4 m fairway around them to the mouth,
        # then follow the authored centreline throughout the actual canal.
        origin, *rest = routes['North']
        routes['North'] = [origin, [-191,-57.4], [-171,-57.4], [-171,-62], *rest]
        for p,q in itertools.pairwise(np.asarray(routes['North'])):
            tangent = (q-p)/np.linalg.norm(q-p)
            for offset in range(-2,3):
                pts = np.linspace(p,q,400) + offset*np.array([-tangent[1],tangent[0]])
                self.assertLess(map_coordinates(self.z,(pts+504).T[::-1],order=1).max(),-1.6)
        for berth in self.city['Berths']:
            x,y,h = berth['centerCm']
            self.assertEqual(h,0)
            i,j = ((np.array([x,y])+50400)*2048//100800)
            self.assertEqual(contact[j,i,1],0)
            self.assertEqual(contact[j,i,3],255)
            # Test entire nominal waterline against actual decoded terrain and
            # the reserved four-metre swath, including junctions and bends.
            l,w,_ = catalog[berth['design']]['spanCm']
            t = np.linspace(0,2*np.pi,129)
            a = np.deg2rad(berth['yawDeg'])
            border = np.column_stack((l*np.cos(t),w*np.sin(t)))/2
            xy = border @ np.array([[np.cos(a),np.sin(a)],[-np.sin(a),np.cos(a)]])+[x,y]
            with self.subTest(berth=berth['id']):
                depths = -map_coordinates(self.z,(xy/100+504).T[::-1],order=1)
                self.assertGreater(depths.min(),-catalog[berth['design']]['boundsCm'][2]/100)
                for route in routes.values():
                    for p,q in itertools.pairwise(np.asarray(route)*100):
                        u = (q-p)/np.linalg.norm(q-p)
                        proj = np.clip((xy-p)@u,0,np.linalg.norm(q-p))
                        self.assertGreaterEqual(np.linalg.norm(xy-p-proj[:,None]*u,axis=1).min(),200)
        # A known straight midships normal, far from anchors and other hulls.
        x,y,_ = next(b['centerCm'] for b in self.city['Berths'] if b['id']=='BRTH_001')
        for delta in (0.2,0.8,1.4,2.4):
            col = int((x/100+504)*2048/1008)
            row = int((y/100-2.08-delta+504)*2048/1008)
            dist = y/100-2.08-((row+0.5)*1008/2048-504)
            self.assertAlmostEqual(contact[row,col,1]/255,min(1,dist/2),delta=0.01)

    def test_flow_settings_and_seam(self):
        flow = self.maps['WaterFlowMap']
        for (x,y),speed in zip([(-230,0),(-172,0),(-85,-64),(-17,-35),(-52,-64),(-32,78)],
                               [65,28,45,18,35,12], strict=True):
            i,j = ((np.array([x,y])+504)*1024/1008).astype(int)
            self.assertAlmostEqual(flow[j,i,2]*100.0/255,speed,delta=0.20*speed)
        for y in (-62,75):
            u,v = ((np.array([-140,y])+504)*1024/1008).astype(int)
            seam = flow[v,u-1:u+2].astype(float)
            self.assertLess(np.ptp(seam,axis=0).max(),0.1*seam[:,2].min())
        np.testing.assert_array_equal(flow[512,512],[128,128,0])

    def test_closed_roof_boxes_and_deck_exposure(self):
        dry = self.maps['Mask_InteriorDry']
        self.assertEqual(dry.shape, (2048, 2048, 4))
        self.assertEqual(dry.dtype, np.uint8)
        self.assertEqual(dry.nbytes, 16 * 1024**2)
        decoded = (dry[..., 1].astype(float) * 256 + dry[..., 2]) * 6000 / 65535
        covered = np.zeros(decoded.shape, dtype=bool)
        self.assertNotIn('roofFootprints',self.cfg)
        self.assertEqual(len(self.city['Cover']),375)
        owners = {r['ownerId'] for r in self.city['Cover']}
        arcades = {r['id'] for r in self.city['Connectives'] if r['subfamily']=='MarketArcade'}
        self.assertEqual(owners, {r['id'] for r in self.city['Lots']} | arcades)
        self.assertEqual(len(arcades), 8)
        self.assertEqual(sum(l['apertureKind']=='OpenStorefront' and l['id'] in owners
                             for l in self.city['Lots']),114)
        highest = np.zeros_like(decoded)
        x,y = (np.arange(2048)+0.5)*25-26400,(np.arange(2048)+0.5)*28.125-28800
        for row in self.city['Cover']:
            a,b,floor,c,d,top = row['boxCm']
            sl = np.ix_((b<=y)&(y<=d),(a<=x)&(x<=c))
            covered[sl] = True
            highest[sl] = np.maximum(highest[sl],top)
            self.assertTrue((decoded[sl]-20>floor).all())
            self.assertGreater(np.ptp(dry[sl][...,3]),0)
        encoded = dry[...,1].astype(int)*256+dry[...,2]
        np.testing.assert_array_equal(encoded,np.rint(highest*65535/6000))
        np.testing.assert_array_equal(dry[...,0],covered*255)
        self.assertFalse(decoded[~covered].any())
        # Rooms below the lookout may shelter lower floors but must never
        # cover any texel at the deck elevation. Its centre is fully open.
        deck, = (s for s in self.city['Spaces'] if s['layout']=='LM_BeaconDeck')
        lot = next(l for l in self.city['Lots'] if l['id']==deck['buildingId'])
        cx,cy,cz = sj.transform_cm(deck['anchorCm'],lot['centerCm'],lot['yawDeg'])
        self.assertFalse(covered[int((cy+28800)/28.125),int((cx+26400)/25)])
        self.assertLess(decoded[np.ix_(abs(y-cy)<=230,abs(x-cx)<=230)].max(),cz)
        for row in self.city['Lots'] + self.city['Connectives']:
            if row.get('apertureKind')=='OpenStorefront' or row['id'] in arcades:
                cx,cy,cz = row['centerCm']
                self.assertGreater(decoded[int((cy+28800)/28.125),int((cx+26400)/25)], cz, row['id'])

    def test_table_byte_and_record_limits(self):
        """SP-5: include page metadata, brackets, separators and LF in the limit."""
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'Catalog.json'
            part = path.with_name('Catalog_001.json')
            row = {'id': 'A', 'text': '津'}
            sj.write_table(path, [row])
            row['text'] += 'x' * (65536 - part.stat().st_size)
            rows = [row, {'id': 'B'}]
            self.assertEqual(sj.write_table(path, rows), 2)
            self.assertEqual(part.stat().st_size, 65536)
            self.assertEqual(sj.read_table(path), rows)
            with self.assertRaisesRegex(ValueError, 'oversized record'):
                sj.write_table(path, [dict(row, text=row['text']+'x')])
            self.assertEqual(sj.read_table(path), rows)  # no partial publication
            with part.open('ab') as handle:
                handle.write(b' ')
            with self.assertRaisesRegex(ValueError, 'oversized input'):
                sj.read_table(path)
            small = [{'id': f'R{i:03}'} for i in range(257)]
            self.assertEqual(sj.write_table(path, reversed(small)), 2)
            self.assertEqual(len(json.loads(part.read_bytes())['rows']), 256)
            self.assertEqual(sj.read_table(path), small)

    def test_catalog_bounds_and_pages(self):
        catalog = sj.load_catalog()
        items,_,_ = lint_art.load_effective_contract(terrain.ROOT,terrain.ROOT/'docs/specs/v0.2.2-technical-spec.md')
        self.assertEqual(len(items),1040)
        models = {d.rel_path:d for d in items if d.model_rule and d.model_rule.max_span_xyz_m}
        self.assertEqual({r['mesh'] for r in catalog.values()},models.keys())
        self.assertEqual(len(catalog),799)
        self.assertEqual(sum(r['counted'] for r in catalog.values()),606)
        for row in catalog.values():
            d = models[row['mesh']]
            lo,hi = np.reshape(row['boundsCm'],(2,3))
            np.testing.assert_allclose(hi-lo,row['spanCm'])
            self.assertTrue((hi-lo<=np.array(d.model_rule.max_span_xyz_m)*100).all())
            self.assertLessEqual(len(row['slots']),d.model_rule.max_materials)
            if row['category'] == 'Kit' or row['variant'].endswith('_Ext'):
                self.assertIn('LatticeClamp', row['slots'])
                self.assertIn('TimberWrapDry', row['slots'])
            for pt in row['sockets'].values():
                self.assertTrue((lo<=pt).all() and (hi>=pt).all())
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'Catalog.json'
            sj.write_table(path,catalog.values())
            for part in path.parent.glob('*.json'):
                self.assertLessEqual(part.stat().st_size,65536)
                self.assertEqual(part.read_bytes(),(terrain.ROOT/'Staging/City'/part.name).read_bytes())
            path.with_name('Catalog_001.json').write_bytes(b'{}')
            with self.assertRaises(ValueError):
                sj.read_table(path)


class ShuangjinLint(unittest.TestCase):
    """Exercise LINT-ART-02..06 and LINT-ART-11 before downstream FBXs are available."""

    def test_sj022_scope_and_catalog_negative_cases(self):
        spec = terrain.ROOT/'docs/specs/v0.2.2-technical-spec.md'
        rules,_,_ = lint_art.load_effective_contract(terrain.ROOT,spec)
        scoped,_ = lint_art.resolve_scoped_deliverables(rules,terrain.ROOT,['Staging/Terrain'])
        self.assertEqual(len(scoped),14)
        for invalid in ('../Staging','Staging/Unknown','Staging/Meshes/../Terrain'):
            with self.assertRaises(ValueError):
                lint_art.resolve_scoped_deliverables(rules,terrain.ROOT,[invalid])
        row = sj.load_catalog()['SM_Vessel_Junk_01']
        rule = next(d.model_rule for d in rules if d.rel_path==row['mesh'])
        sockets = {f"SOCKET_{row['id']}_{key}":value for key,value in row['sockets'].items()}
        lo,hi = np.reshape(row['boundsCm'],(2,3))/100
        ext = lint_art.FbxExtendedInfo(render_verts_m=[lo,hi],material_names=row['slots'],sockets_cm=sockets)
        self.assertFalse(lint_art.check_catalog_mesh(ext,row,rule))
        for delta in ([0.14,0,0],[0,0.05,0],[0,0,0.14]):
            ext.render_verts_m = [lo,hi+delta]
            self.assertTrue(lint_art.check_catalog_mesh(ext,row,rule))
        ext.render_verts_m = [lo+1,hi+1]
        self.assertTrue(lint_art.check_catalog_mesh(ext,row,rule))
        ext.render_verts_m = [lo,hi]
        sockets.pop(next(iter(sockets)))
        self.assertTrue(lint_art.check_catalog_mesh(ext,row,rule))

    def test_sj022_passages(self):
        layout = sj.load_layout()
        catalog = sj.load_catalog()
        openings = [r for r in layout['Connectives'] if r['subfamily'] in ('MarketArcade','Paifang','OverheadSpan')]
        self.assertEqual(len(openings), 26)
        for placement in openings:
            row = catalog[placement['design']]
            link = next(l for l in layout['Links'] if l['id']==placement['linkId'])
            self.assertGreaterEqual(row['headroomClearCm'],link['headroomMinCm'])
            self.assertEqual(row['fabric'], row['category']=='OverheadSpan')
            height = row['headroomClearCm']/100
            verts = list(itertools.product([-1,1],[-2,2],[height,height+0.1]))
            ext = lint_art.FbxExtendedInfo(render_verts_m=verts, collision_hulls={'beam':(verts,[])})
            self.assertFalse(lint_art.check_connective(ext, row, layout))
            ext.collision_hulls['beam'] = ([(x,y,z-0.01) for x,y,z in verts], [])
            self.assertTrue(lint_art.check_connective(ext, row, layout))
        for width in (239,240):
            verts = list(itertools.product([width/200, 1.7],[-0.1,0.1],[0,3]))
            ext = lint_art.FbxExtendedInfo(collision_hulls={'post':(verts,[])})
            self.assertEqual(lint_art.passage_blocked(ext, (0,0,0),240,280), width<240)

    def test_contact_and_ubx_geometry(self):
        triangles = np.array([[[0,0,0],[100,0,0],[0,100,0]]])
        self.assertTrue(lint_art.touches_surface(triangles,[40,40,2],2))
        self.assertFalse(lint_art.touches_surface(triangles,[80,80,0],2))
        cube = list(itertools.product([0,1],repeat=3))
        self.assertTrue(lint_art.is_oriented_box(cube))
        cube[0] = (0,0.2,0)
        self.assertFalse(lint_art.is_oriented_box(cube))

    def test_sill_needs_both_render_and_collision_contact(self):
        """LINT-ART-11: a correct socket cannot hide a missing or sunken landing."""
        verts = [(0,0,0), (1,0,0), (1,1,0), (0,1,0)]
        target = {'Sill_A': (50,50,0)}
        ext = lint_art.FbxExtendedInfo(render_verts_m=verts, render_polys=[(0,1,2),(0,2,3)],
            sockets_cm={'SOCKET_Street_Sill_A': target['Sill_A']},
            collision_hulls={'UBX_Street_01': (verts, [(0,1,2,3)])})
        self.assertEqual(lint_art.connection_errors(ext, 'Street', target, 1), [])
        sunken = [(x,y,-0.02) for x,y,_ in verts]
        ext.collision_hulls['UBX_Street_01'] = (sunken, [(0,1,2,3)])
        self.assertEqual(lint_art.connection_errors(ext, 'Street', target, 1),
                         ['Street: no collision contact at Sill_A'])
        ext.render_verts_m = sunken
        self.assertIn('Street: no render contact at Sill_A', lint_art.connection_errors(ext, 'Street', target, 1))

    def test_transformed_clone_and_motif(self):
        """LINT-ART-12: geometry, not mesh label, material, transform or UV offset."""
        vertices = np.array([[0,0,0],[2,0,0],[0,3,0],[0,0,4],[2,1,1]],float)
        ext = lint_art.FbxExtendedInfo(render_verts_m=vertices,
            render_polys=[(0,1,2),(0,1,3),(2,3,4)],uv0_per_corner=[(0,0),(0,1),(1,1)]*3)
        before = lint_art.geometry_signature(ext)
        ext.render_verts_m = vertices @ np.array([[0,2,0],[-4,0,0],[0,0,5]])+[6,7,8]
        ext.material_names = ['Tint']
        ext.uv0_per_corner = np.asarray(ext.uv0_per_corner)+[0.3,0.2]
        self.assertEqual(before[:2],lint_art.geometry_signature(ext)[:2])
        ext.render_verts_m[4,0] += 1
        self.assertNotEqual(before[0],lint_art.geometry_signature(ext)[0])

    def test_neighbor_and_support_signatures(self):
        """LINT-ART-12: no credit for shuffled, rotated, scaled or renamed arrangements."""
        catalog = sj.load_catalog()
        items = [{'id':f'I{i}','variant':v,'supportId':s,'offsetCm':p} for i,(v,s,p) in enumerate([
            ('SM_Int_Furniture_01','Ground',[0,0,0]),('SM_Int_Decor_01','I0',[0,0,78]),
            ('SM_Trace_Ceramic_01','I0',[40,0,78])])]
        sig = lint_art.arrangement_signature(items,catalog)
        rotated = [dict(i,offsetCm=np.array(sj.transform_cm(i['offsetCm'],[1,2,3],90))*2) for i in items]
        self.assertEqual(sig,lint_art.arrangement_signature(rotated[::-1],catalog))
        rotated[2]['offsetCm'] += [75,50,0]
        self.assertNotEqual(sig,lint_art.arrangement_signature(rotated,catalog))
        items[0]['supportId'] = 'I2'
        with self.assertRaises(ValueError):
            lint_art.arrangement_signature(items,catalog)
        lots = [dict(id=str(i),centerCm=[x,y,0],yawDeg=yaw,footprintCm=[[-2,-2],[-2,2],[2,2],[2,-2]])
                for i,(x,y,yaw) in enumerate([(0,0,0),(10,0,0),(20,0,0),(0,-10,180)])]
        self.assertEqual(lint_art.neighbor_pairs(lots),[('0','1'),('0','3'),('1','2')])

    def test_lattice_transmission_is_not_cutout_coverage(self):
        screen = np.full((16, 16, 4), 128, dtype=np.uint8)
        screen[:8, :, :] = 0
        errors, _ = lint_art.check_dielectric_albedo_array(screen, 'screen', seamless_wrap=False,
                                                          translucency_in_alpha=True)
        self.assertTrue(any('p05' in err for err in errors))

    def test_trim_seam_only_wraps_horizontally(self):
        band = np.zeros((256, 256, 3), dtype=np.uint8)
        band[:128] = 255
        self.assertFalse(lint_art.check_seamless_tile_quality(band, 'trim', seamless_4way=False)[0])
        band[:, -1] = 50
        self.assertTrue(lint_art.check_seamless_tile_quality(band, 'trim', seamless_4way=False)[0])

    def test_alpha_contracts_and_urban_band(self):
        spec = terrain.ROOT / 'docs/specs/v0.2.0-technical-spec.md'
        assets, _, _ = lint_art.load_effective_contract(terrain.ROOT, spec)
        city = [d for d in assets if '/Shuangjin/' in d.rel_path]
        self.assertEqual(sum(map(lint_art.is_height_alpha_albedo, city)), 10)
        self.assertEqual([d.filename for d in city if lint_art.is_translucency_alpha_albedo(d)], ['T_Arch_LatticeScreen_D.png'])
        self.assertEqual(len(lint_art.METAL_SHEETS), 6)
        ext = lint_art.FbxExtendedInfo(render_verts_m=[(0, 0, 0), (1, 0, 0), (0, 1, 0)], render_polys=[(0, 1, 2)],
                                        uv0_per_corner=[(0, 0), (0.1, 0), (0, 0.1)], material_names=['TimberWrap'])
        self.assertTrue(lint_art.validate_fbx_slot_uvs(ext, 'Shuangjin/Kits/Shell.fbx'))
        self.assertFalse(lint_art.validate_fbx_slot_uvs(ext, 'Shuangjin/Terrain/Ring.fbx'))

    def test_hull_run_requires_closed_consecutive_matching_hulls(self):
        tetra = ([(0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1)], [(0, 1, 2), (0, 3, 1), (1, 3, 2), (2, 3, 0)])
        row = '| `SM_Test.fbx` | `UCX_SM_Test_01..NN` |'
        required = lint_art.parse_expected_collisions(row)['SM_Test.fbx']
        hulls = {'UCX_SM_Test_01': tetra, 'UCX_SM_Test_02': tetra}
        self.assertFalse(lint_art.collision_errors('test', required, hulls))
        for name in ('UCX_SM_Test_04', 'UBX_SM_Test_03', 'UCX_SM_Test_03_copy'):
            self.assertTrue(lint_art.collision_errors('test', required, {**hulls, name: tetra}))
        self.assertTrue(lint_art.collision_errors('test', required, {'UCX_SM_Test_01': (tetra[0], tetra[1][:-1])}))

    def test_rail_and_hinges(self):
        doors = json.loads((terrain.ROOT / 'Content/Data/ShuangjinDoors.json').read_text())
        for variant, width in [('SingleHinged', 1.7), ('DoubleHinged', 1.2), ('CourtyardGate', 1.4), ('SlidingLattice', 1.75)]:
            rule = doors['variants'][variant]
            start = -width / 2 if variant == 'SlidingLattice' else 0
            verts = [(start, -0.06, 0), (start + width, 0.06, rule['clearHeightCm'] / 100)]
            ext = lint_art.FbxExtendedInfo(render_verts_m=verts, collision_hulls={'UBX': (verts, [])})
            self.assertFalse(lint_art.check_door_pivot(ext, variant, rule))
            ext.render_verts_m = [(x + 0.01, y, z) for x, y, z in verts]
            self.assertTrue(lint_art.check_door_pivot(ext, variant, rule))

    def test_stair_width_and_archway(self):
        def box(x, y, z):
            return list(itertools.product(x, y, z)), []

        ext = lint_art.FbxExtendedInfo(render_verts_m=[(0, 0, 0)])
        for width in (1.9, 2.0):
            ext.collision_hulls = {str(i): box([i * 0.3, (i + 1) * 0.3], [0, width], [0, 0.16 * (i + 1)])
                                   for i in range(4)}
            errors = lint_art.check_building_clearance(ext, 'SM_Kit_D6_ShrineTerraceWall_01')
            self.assertEqual(bool(errors), width < 2)
        for height in (2.44, 2.45):
            ext.collision_hulls = {'left': box([-6, -1], [0, 0.2], [0, 4]), 'right': box([1, 6], [0, 0.2], [0, 4]),
                                   'lintel': box([-1, 1], [0, 0.2], [height, 4])}
            errors = lint_art.check_building_clearance(ext, 'SM_Kit_D5_TerraceAlleyWall_01')
            self.assertEqual(bool(errors), height < 2.45)

    def test_clearance_requires_open_door_and_interior_headroom(self):
        def probe(gap, ceiling):
            ext = lint_art.FbxExtendedInfo(render_verts_m=[(0, 0, 0)])
            walls = [(-3, -3, 3, -2.9), (-3, -3, -2.9, 3), (2.9, -3, 3, 3),
                     (-3, 2.9, -gap / 2, 3), (gap / 2, 2.9, 3, 3)]
            for i, (x, y, u, v) in enumerate(walls):
                ext.collision_hulls[str(i)] = (list(itertools.product([x, u], [y, v], [0, 4])), [])
            ext.collision_hulls['ceiling'] = (list(itertools.product([-3, 3], [-3, 3], [ceiling, 4])), [])
            return lint_art.check_building_clearance(ext, 'SM_Kit_D1_WharfHouse_01')
        self.assertFalse(probe(1.6, 3.2))
        self.assertTrue(probe(1.59, 3.2))
        self.assertTrue(probe(1.6, 3.19))


if __name__ == '__main__':
    unittest.main()
