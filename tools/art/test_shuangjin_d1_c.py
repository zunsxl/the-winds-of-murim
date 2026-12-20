"""T-TOOL-20. Reload the North Pier FBXs, including their collision bodies."""
from hashlib import sha256
from pathlib import Path
import sys
import unittest

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT/'tools/dcc'), str(ROOT/'tools/art')]
import build_shuangjin_doors as doors
import build_shuangjin_interiors as interiors
import build_shuangjin_scenes as scenes
import shuangjin_common as sj
from regions.shuangjin.d1 import FROZEN_D1_FBXS, PROTECTED_D1_IDS, subzone_c as zone
from regions.shuangjin import d1
from test_shuangjin_sites import closed_shell, feet, landscape, mesh, surface, triangles, world
from tools.ue_import.import_shuangjin_assets import Plan

FROZEN_D1_HASHES = {
    'SM_Conn_MarketArcade_01': '9490e9d29c42d1b6cc226d069a748cf917ccd085cfe7655ca023d26dd7aaebdc',
}


def pier_plans(layout, catalog, heights):
    """Resolve in publication order, reserving all D1 pitches before back stock."""
    lots, links, conns = ({r['id']: r for r in layout[k]} for k in ('Lots', 'Links', 'Connectives'))
    specs = zone.build_stall_and_scene_specs(layout)
    hooks = d1.collect_stall_and_scene_specs(layout, heights)
    context = catalog, lots, links, conns, layout['DistrictById'], heights, hooks
    space = scenes.reservations(layout, catalog)
    rows = [scenes.resolve(r, context, space) for k in ('Stalls', 'Scenes')
            for r in layout[k] if r['id'].startswith(('STL_D1_', 'SCN_D1_'))]
    owned = specs['stalls'].keys() | specs['scenes'].keys()
    selected = [r for r in rows if r['id'] in owned]
    scenes.back_stock(rows, links, space, catalog, heights, hooks, hooks['ground_bearings'], owned)
    return selected


def pitch_objects(pitches):
    for row in pitches:
        for obj in row['items']:
            point = sj.transform_cm(obj['offsetCm'], row['centerCm'], row['yawDeg'])
            yield dict(obj, locationCm=point, yawDeg=row['yawDeg']+obj['yawDeg'])
        for obj in row.get('backStock', []):
            yield dict(obj, yawDeg=row['workYawDeg']+obj['yawDeg'])


def pier_sites(layout, catalog, pitches):
    plan = Plan(layout, catalog)
    lot = next(r for r in layout['Lots'] if r['id'] == zone.DEN)
    for stem in zone.OWNED_LANDMARKS:
        plan.add(1, stem, zone.DEN, stem, lot['centerCm'], lot['yawDeg'])
    for r in layout['Connectives']:
        if r['design'] in zone.OWNED_CONNECTIVES:
            plan.add(1, r['id'], r['id'], r['design'], r['centerCm'], r['yawDeg'])
    for obj in pitch_objects(pitches):
        if obj['id'] in ('STL_D1_005_Item_0', 'STL_D1_045_Item_0'):
            plan.add(1, obj['id'], obj['id'].split('_Item')[0], obj['variant'], obj['locationCm'], obj['yawDeg'])
    zone.build_site_items(plan)
    return plan.rows


class NorthPier(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layout, cls.catalog = sj.load_layout(), sj.load_catalog()
        cls.heights = scenes.terrain()
        cls.pitches = pier_plans(cls.layout, cls.catalog, cls.heights)
        cls.parts = [mesh(k) for k in zone.OWNED_LANDMARKS]
        cls.sites = pier_sites(cls.layout, cls.catalog, cls.pitches)
        cls.lots = {r['id']: r for r in cls.layout['Lots']}

    def test_reloaded_catalog(self):
        for stem in zone.OWNED_LANDMARKS + zone.OWNED_CONNECTIVES:
            with self.subTest(stem=stem):
                model, stock = mesh(stem), self.catalog[stem]
                self.assertTrue(model.collision_hulls)
                self.assertEqual(model.material_names, stock['slots'])
                self.assertEqual(set(model.poly_material_indices), set(range(len(stock['slots']))))
                self.assertLessEqual(len(model.render_polys), 120000 if stock['artId'] == 'ART-025' else 25000)
                if stem != zone.OWNED_LANDMARKS[0]:
                    self.assertTrue(closed_shell(np.asarray(model.render_polys)))
                xyz = np.asarray(model.render_verts_m)*100
                np.testing.assert_allclose(np.ptp(xyz, axis=0), stock['spanCm'], atol=1, rtol=.01)
                for name, target in stock['sockets'].items():
                    np.testing.assert_allclose(model.sockets_cm[f'SOCKET_{stem}_{name}'], target, atol=.01)

    def test_shophouse_roof_gap(self):
        from test_shuangjin_d2_a import _bvh_tris_intersect, _world_tris

        den = self.lots[zone.DEN]
        neighbor = self.lots['BLD_D1_037']
        gate = _world_tris(self.parts[0], den['centerCm'], den['yawDeg'])
        shop = _world_tris(mesh(neighbor['design']), neighbor['centerCm'], neighbor['yawDeg'])
        self.assertFalse(_bvh_tris_intersect(gate, shop))

    def test_fitted_doors(self):
        rules = self.layout['DoorsIndex']['variants']
        lot = self.lots[zone.DEN]
        bounds = [np.vstack(group) for group in zip(*(doors.envelope(m) for m in self.parts))]
        leaves = [r for r in self.layout['Doors'] if r['buildingId'] == zone.DEN]
        self.assertEqual(len(leaves), 2)
        for leaf in leaves:
            name = leaf['variant']
            (vertices, _), = mesh(f'SM_Door_{name}_01').collision_hulls.values()
            v = np.asarray(vertices)*100
            pivot = sj.local_cm(leaf['locationCm'], lot['centerCm'], lot['yawDeg'])
            stops = doors.mounted_stops(lot, leaf, self.layout, rules)
            width = doors.sweep(leaf, rules[name], tuple(b-pivot for b in bounds),
                                (v.min(axis=0), v.max(axis=0)), stops)
            self.assertGreaterEqual(width, 160)

    def test_stair_and_clearance(self):
        doors.check_treads(self.parts)
        boxes = np.array([v for m in self.parts for v, _ in m.collision_hulls.values()])*100
        center, span = boxes.mean(axis=1), np.ptp(boxes, axis=1)
        steps = boxes[(abs(span[:, 0]-220)<.01) & (abs(span[:, 1]-510/21)<.01)]
        tops = np.sort(steps[:, :, 2].max(axis=1))
        self.assertEqual(len(tops), 21)
        self.assertLessEqual(max(np.diff(np.r_[0, tops])), 18)
        self.assertAlmostEqual(tops[-1], 340, places=3)
        for x, y, z in [(0, y, 0) for y in range(-680, 500, 12)] + [(733, 605, 340)]:
            for height, half in ((96, (42, 42, 95.9)), (170, (28, 28, 28))):
                self.assertTrue(doors.section_clear(boxes, center, span, np.array([x, y, z+height]),
                                                    np.array(half)), (x, y, z))
        # Continuous Door_02 threshold slab keeps sliding-door step <= 5 cm (matching hall_inside).
        _, col_faces = [f for _, f in triangles(self.parts[1])]
        sill_z = surface(col_faces, np.array([(0, -200, 50)]), 100)[0]
        self.assertGreaterEqual(sill_z, -5.01)
        self.assertLessEqual(sill_z, -4.99)

    def test_solid_skirts(self):
        # Follow each baseboard, including both sides of the slide pocket.
        faces = next(triangles(self.parts[1]))[1]
        rays = [(s*879, y, 28) for y in range(-730, 731, 10) for s in (-1, 1)]
        rays += [(x, 729, 28) for x in range(-865, 866, 10)]
        rays += [(s*x, -725, 28) for s in (-1, 1) for x in range(186, 885, 10)]
        rays += [(s*x, y, 28) for s in (-1, 1) for y in (-221, -179) for x in range(107, 887, 10)]
        self.assertTrue((surface(faces, np.array(rays), 4.01) >= 24).all())

    def test_ground_and_routes(self):
        expected = {f'STL_D1_{n:03}' for n in (2, 5, 8, 44, 45, 46)}
        expected.update(f'SCN_D1_{n}' for n in (33, 34, 35, 36))
        self.assertEqual(expected, {p['id'] for p in self.pitches})
        self.assertFalse(expected & PROTECTED_D1_IDS)
        self.assertEqual(len({p['task'] for p in self.pitches}), 10)
        self.assertEqual(len({p['workYawDeg'] for p in self.pitches[:3]}), 3)
        for row in self.pitches:
            self.assertGreaterEqual(row['walkLaneClearCm'], 200)
            if 'hubId' in row:
                self.assertEqual(row['hubId'], 'HUB_D1_02')
                self.assertEqual(row['steamSource'], 'steamSourceCm' in row)
        rims = [feet(o) for o in pitch_objects(self.pitches) if o['supportId'] == 'Ground']
        rims.append(feet(self.sites['CONN_D1_045']))
        counter = self.sites['CONN_D1_055']
        verts = np.asarray(mesh(counter['variant']).render_verts_m)*100
        for side in (-1, 1):
            drum = verts[verts[:, 0]*side > 40]
            rims.append(world(drum[drum[:, 2] < drum[:, 2].min()+.01], counter))
        points = np.vstack(rims)
        ground = landscape(self.heights, points)
        for kind, faces in triangles(mesh('SM_Street_D1_Connections')):
            error = abs(points[:, 2]-np.maximum(ground, surface(faces, points, 150)))
            self.assertLessEqual(error.max(), 1, kind)

    def test_rooms(self):
        recipes = zone.build_room_specs(self.layout)
        self.assertEqual(len(recipes), 18)
        self.assertEqual(sum(k.startswith(zone.DEN) for k in recipes), 4)
        plan = Plan(self.layout, self.catalog)
        entry_doors = {d['buildingId']: d for d in self.layout['Doors'] if d['doorId'].endswith('_Door_01')}
        seen = {}
        for s in self.layout['Spaces']:
            if s['id'] not in recipes:
                continue
            lot = self.lots[s['buildingId']]
            items = recipes[s['id']](s, lot, self.catalog)
            interiors.validate(items, s, self.catalog, lot)
            if s['hasOpenFrontCounter']:
                self.assertTrue({'Counter', 'Kettle', 'TradeLamp', 'Shelves'} <= {o['id'] for o in items})
            if lot['kind'] == 'Modular' and s['floor'] == 0:
                family = 'HearthEmbers' if s['purpose'] in ('Kitchen', 'Dining', 'Workshop', 'TeaParlor') else 'InteriorLamp'
                self.assertIsNotNone(plan.floor_fixture(s, f'SM_Light_{family}_01', entry_doors.get(lot['id']), items))
            occupied = seen.setdefault(lot['id'], [])
            for item in items:
                bounds = np.asarray(interiors.envelope(item, self.catalog))+s['anchorCm']*2
                self.assertFalse(any(interiors.overlaps(bounds, old) for old in occupied), item['id'])
                occupied.append(bounds)


    def test_room_shells_and_contacts(self):
        recipes = zone.build_room_specs(self.layout)
        for s in self.layout['Spaces']:
            if s['id'] not in recipes:
                continue
            lot = self.lots[s['buildingId']]
            parts = self.parts if lot['id'] == zone.DEN else [mesh(lot['design'])]
            lo, hi = [np.vstack(group) for group in zip(*(doors.envelope(m) for m in parts))]
            parents = {}
            for obj in recipes[s['id']](s, lot, self.catalog):
                with self.subTest(space=s['id'], item=obj['id']):
                    local = interiors.envelope(obj, self.catalog)
                    box = np.asarray(local)+s['anchorCm']*2
                    for door in self.layout['Doors']:
                        if door['buildingId'] != lot['id']:
                            continue
                        # Same approach and escape volume as the room compiler.
                        x, y, z = sj.local_cm(door['locationCm'], lot['centerCm'], lot['yawDeg'])
                        rule = self.layout['DoorsIndex']['variants'][door['variant']]
                        half = rule['clearWidthCm']/2
                        reach = half*2 if door['variant'] == 'SingleHinged' else half
                        slide = rule['slideDistanceCm']
                        w = half+slide+7 if slide else half+reach*.27+46
                        d = 52 if slide else reach+46
                        self.assertFalse(interiors.overlaps(box, (x-w, y-d, z, x+w, y+d, z+320)))
                    hits = ((box[:3] < hi-.001) & (box[3:] > lo+.001)).all(axis=1)
                    self.assertFalse(hits.any(), lo[hits])
                    parents[obj['id']] = obj
                    if obj['id'] == 'TradeLamp':
                        self.assertTrue(interiors.lamp_bears_on_soffit(parts[0], obj['offsetCm']))
                    elif obj['supportId'] == 'Ground':
                        for x in (box[0], box[3]):
                            for y in (box[1], box[4]):
                                inside = ((lo[:, :2]-.001 <= (x, y)) & ((x, y) <= hi[:, :2]+.001)).all(axis=1)
                                self.assertTrue((inside & (abs(hi[:, 2]-box[2]) < .001)).any())
                    else:
                        parent = parents[obj['supportId']]
                        corners = np.array([sj.local_cm((x, y, local[2]), parent['offsetCm'], parent['yawDeg'])
                                            for x in (local[0], local[3]) for y in (local[1], local[4])])
                        faces = next(triangles(mesh(parent['variant'])))[1]
                        self.assertTrue(np.isfinite(surface(faces, corners, 1)).all())

    def test_lifted_contacts(self):
        from test_shuangjin_d2_a import _bvh_tris_intersect, _world_tris

        placed = {}
        for obj in [*self.sites.values(), *pitch_objects(self.pitches)]:
            key = obj['id']
            if key in placed:
                continue
            model = mesh(obj['variant'])
            suspension = self.catalog[obj['variant']]['pivot'] == 'Suspension'
            lift = 0 if obj['supportId'] == 'Ground' else (-.01 if suspension else .01)
            faces = _world_tris(model, obj['locationCm'], obj['yawDeg'], lift)
            lo, hi = faces.min(axis=(0, 1)), faces.max(axis=(0, 1))
            for name, (old, low, high) in placed.items():
                if key in zone.OWNED_LANDMARKS and name in zone.OWNED_LANDMARKS:
                    continue  # The two pieces share a continuous plinth.
                if (lo < high).all() and (hi > low).all():
                    with self.subTest(first=key, second=name):
                        self.assertFalse(_bvh_tris_intersect(faces, old))
            if obj['supportId'] != 'Ground':
                parent = placed[obj['supportId']][0]
                if suspension:
                    self.assertTrue(np.isfinite(surface(parent[:, ::-1], np.array([obj['locationCm']]), 1)).all())
                else:
                    self.assertTrue(np.isfinite(surface(parent, feet(obj), 1)).all(), key)
            placed[key] = faces, lo, hi


    def test_site_lanterns_and_root_bed(self):
        lamps = {k for k, o in self.sites.items() if o['variant'].startswith('SM_Light_StreetLantern')}
        self.assertEqual(lamps, {'Den_Unloading', 'Den_Trade', 'Den_Vault', 'Den_Study',
                                 'PierCart_Broth', 'PierCart_Duck'})
        for key in lamps:
            self.assertIn('M04', self.sites[key]['motionIds'])
        pit = mesh('SM_Conn_MasonryRetain_07')
        visible, collision = [f for _, f in triangles(pit)]
        probes = np.array([(x, y, 39) for x in range(-115, 116, 10) for y in range(-115, 116, 10)])
        np.testing.assert_allclose(surface(visible, probes, 60), 39, atol=.01)
        self.assertFalse(np.isfinite(surface(collision, probes, 60)).any())

    def test_frozen_d1_zero_drift(self):
        self.assertEqual(set(FROZEN_D1_HASHES), FROZEN_D1_FBXS)
        for stem, expected in FROZEN_D1_HASHES.items():
            digest = sha256((ROOT/self.catalog[stem]['mesh']).read_bytes()).hexdigest()
            self.assertEqual(digest, expected, stem)
        specs = zone.build_stall_and_scene_specs(self.layout)
        owned = specs['stalls'].keys() | specs['scenes'].keys()
        self.assertTrue(PROTECTED_D1_IDS.isdisjoint(owned))

    def test_repeat_export_evidence(self):
        # An offline repeat must correspond to the same four current FBXs.
        record = ROOT/'Saved/Previews/ARCH-007/repeat.txt'
        if any(record.parent.glob('cycle_*')):
            self.assertTrue(record.is_file(), 'Missing offline repeat-export hashes')
        if record.exists():
            hashes = {line.split()[0]: line.split()[1:] for line in record.read_text().splitlines()}
            for stem in zone.OWNED_CONNECTIVES + zone.OWNED_LANDMARKS:
                digest = sha256((ROOT/self.catalog[stem]['mesh']).read_bytes()).hexdigest()
                self.assertEqual(hashes[stem], [digest, digest])
        self.assertEqual(set(d1.owned_stems('c', 'Landmarks')), set(zone.OWNED_LANDMARKS))
        self.assertEqual(set(d1.owned_stems('c', 'Connectives')), set(zone.OWNED_CONNECTIVES))

    def test_critique_cameras(self):
        cameras = zone.get_cycles_cameras()
        self.assertEqual(cameras['D1_C4_SubZone_B']['locationCm'], (-14200, 11300, 589))
        halls = {r['layout'][3:] for r in self.layout['Spaces'] if r['buildingId'] == zone.DEN}
        required = halls | {'D1_C4_SubZone_B', 'D1C_PierReverse'}
        self.assertTrue(required | {'D1C_Threshold', 'D1C_Tally', 'D1C_RootCurb'} <= cameras.keys())
        self.assertEqual(cameras['D1_C4_SubZone_B']['targetCm'], (-12800, 12200, 429))
        self.assertTrue({'18:30', '23:00'} <= {r['time'] for r in cameras.values()})
        # Offline contact sheets live only in the artist worktree.
        evidence = ROOT/'Saved/Previews/ARCH-007'
        if any(evidence.glob('cycle_*')):
            verdicts = (evidence/'critique_log.md').read_text(encoding='utf-8')
            for i in range(1, 5):
                self.assertRegex(verdicts, rf'Cycle {i} (PASS|REVISE)\b')
                folder = evidence/f'cycle_{i}'
                for key in required:
                    plate_path = folder/f'{key}.png'
                    if not plate_path.is_file() and key.startswith('D1C_'):
                        plate_path = folder/f'{key[4:]}.png'
                    with Image.open(plate_path) as plate:
                        self.assertEqual(plate.size, (1024, 1024))
                        plate.verify()


if __name__ == '__main__':
    unittest.main()
