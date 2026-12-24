"""Customs cartway checks against the published placement pages and staged FBXs."""
from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/'tools/art'), str(ROOT/'tools/ue_import')]
import test_shuangjin_sites as sites
import import_shuangjin_assets as batch

SHOP = 'BLD_D2_097'
ROOM = SHOP+'_Sp_01'


class CartwayWorkshop(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {r['id']: r for d in range(1, 7)
                    for r in sites.sj.read_table(batch.STAGE/f'Placement_D{d}.json')}
        cls.catalog = sites.sj.load_catalog()

    def test_cutting_plaiting_and_packing(self):
        # None of the additions may substitute for the other workstations
        # or travel with a shared room preset to an unrelated shop.
        expected = {
            'Counter': ('Furniture_52', 'Ground'), 'Return': ('Furniture_53', 'Ground'),
            'Sieves': ('Furniture_54', 'Ground'), 'WorkBench': ('Furniture_55', 'Ground'),
            'Seasoning': ('Furniture_56', 'Ground'), 'Basket': ('Decor_49', 'WorkBench'),
            'TradeWares': ('Decor_50', 'Counter'), 'TeaCase': ('Decor_51', 'Return'),
            'WorkTools': ('Decor_52', 'WorkBench'), 'Carrier': ('Decor_53', 'Return'),
        }
        uses = {ROOM+'_'+item: ('SM_Int_'+stem, base if base == 'Ground' else ROOM+'_'+base)
                for item, (stem, base) in expected.items()}
        models = {stem for stem, _ in uses.values()}
        self.assertEqual({key: (r['variant'], r['supportId']) for key, r in self.rows.items()
                          if r['variant'] in models}, uses)
        for key in uses:
            self.assertEqual(self.rows[key]['spaceId'], ROOM)
            self.assertTrue(self.rows[key]['shelteredInterior'])
            self.assertEqual(self.rows[key]['materialClass'], 'Dry')
        # A substitute file with the same count must still fail the importer.
        swapped = self.catalog.copy()
        swapped['SM_Int_Decor_999'] = swapped.pop('SM_Int_Decor_49')
        with self.assertRaisesRegex(ValueError, 'complete placement'):
            batch.check_placements(swapped)

    def test_customer_and_worker_access(self):
        # Dimensions in cm in shop coordinates. Reserve the 240 cm storefront,
        # the full 2 m interior aisle and an 84 x 192 standing body moving
        # round the return to serve the customer from behind the counter.
        routes = {
            'open bay': (-120, -434, .1, 120, -240, 280),
            'aisle': (-100, -240, .1, 100, 158, 320),
            'turn': (-42, 75, .1, 236, 159, 192),
            'service': (152, -47, .1, 236, 159, 192),
        }
        lot = self.rows[SHOP]
        self.assertEqual(lot['yawDeg'], -180)
        for row in self.rows.values():
            if row['ownerId'] != SHOP:
                continue
            for kind, tris in sites.triangles(sites.mesh(row['variant'])):
                if not tris.size:
                    continue
                local = (sites.world(tris, row) - lot['locationCm']) * [-1, -1, 1]
                low, high = local.min(axis=1), local.max(axis=1)
                for name, box in routes.items():
                    hits = ((low < np.array(box[3:])-.001) & (high > np.array(box[:3])+.001)).all(axis=1)
                    self.assertFalse(hits.any(), f"{row['id']} {kind} enters {name}")

    def test_shade_and_tub_mounts(self):
        sign = self.rows[SHOP+'_Sign']
        tub = self.rows['Basketry_SoakTub']
        batch.check_site_trades(self.rows)
        for row, model in ((sign, 'SM_Trade_Sign_43'), (tub, 'SM_Trade_Domestic_29')):
            self.assertEqual(row['supportId'], SHOP)
            self.assertEqual([r['id'] for r in self.rows.values() if r['variant'] == model], [row['id']])
            substitute = self.rows.copy()
            substitute[row['id']] = dict(row, variant='SM_Trade_Domestic_09')
            with self.assertRaisesRegex(ValueError, row['id']):
                batch.check_site_trades(substitute)
        # The ground height is below the sill. Check the entire foot against
        # both representations of the actual sill on the support building.
        lot = self.rows[SHOP]
        rim = sites.feet(tub)
        for kind, tris in sites.triangles(sites.mesh(lot['variant'])):
            deck = sites.world(tris, lot)
            np.testing.assert_allclose(sites.surface(deck, rim, 5), rim[:,2], atol=.01, err_msg=kind)

        # The five cleats on the sign touch the outer face of the fascia.
        # Rotate into the XZ plane to measure the gap along the wall normal.
        fbx = sites.mesh(sign['variant'])
        shade = sites.world(next(sites.triangles(fbx))[1], sign)
        points = np.array([[x, z, -325] for x in (-259, -212, 0, 212, 259) for z in (341, 342, 343)])
        rear = ((shade-lot['locationCm'])*[-1,-1,1])[:,::-1,[0,2,1]]
        back = sites.surface(rear, points, 3)
        for kind, kit in sites.triangles(sites.mesh(lot['variant'])):
            front = kit[:,:,[0,2,1]]*[1,1,-1]
            face = sites.surface(front, points*[1,1,-1], 3)
            np.testing.assert_allclose(face, -back, atol=.1, err_msg=kind)

    def test_shade_seams_and_wind(self):
        # The panel colours have separate UVs. Both seams must stay welded
        # and the seal, ropes, cleats and frame must keep their shape.
        row = self.rows[SHOP+'_Sign']
        self.assertEqual(row['motionIds'], ['M01', 'W09'])
        fbx = sites.mesh(row['variant'])
        weights = np.asarray(fbx.color_layers['WindWeights']).reshape(-1,3,4)[:,:,0]
        parts = sites.component_ids(fbx)
        moving = np.unique(parts[weights.max(axis=1) > 0])
        self.assertEqual(len(moving), 1)
        fabric = parts == moving[0]
        slots = np.asarray(fbx.poly_material_indices)
        self.assertTrue(np.all(slots[fabric] == fbx.material_names.index('StreetDressingClamp')))
        self.assertGreater(weights[fabric].max(), .9)
        self.assertEqual(weights[fabric].min(), 0)
        self.assertEqual(weights[~fabric].max(), 0)
        triangles = np.asarray(fbx.render_polys)[fabric]
        self.assertTrue(sites.closed_shell(triangles))
        verts = np.asarray(fbx.render_verts_m)[triangles]*100
        self.assertGreater(np.ptp(verts[:,:,0]), 550)

    def test_trade_lamp_preserves_entry_lighting(self):
        pools = sites.light_plan(sites.sj.load_layout(), self.rows, self.catalog)
        for number in (70, 81, 90):
            self.assertIn(f'Entry_BLD_D2_{number:03}_Lantern', pools)
        self.assertNotIn('Entry_'+ROOM+'_TradeLamp', pools)
        counter = self.rows[ROOM+'_Counter']['locationCm']
        for prefix in ('Shop_', 'Bounce_'):
            np.testing.assert_allclose(pools[prefix+ROOM]['pos'], np.array(counter)+[0, 0, 202])


if __name__ == '__main__':
    unittest.main()
