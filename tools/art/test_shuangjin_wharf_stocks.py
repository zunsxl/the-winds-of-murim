"""D1 pier two. Probe the shipped kit and its collision in world cm."""
from itertools import combinations
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/path) for path in ('tools/art', 'tools/dcc', 'tools/ue_import', 'quality-gates')]

import shuangjin_common as sj
from build_shuangjin_scenes import terrain
from import_shuangjin_assets import check_site_trades
from lint_art import check_closed_inventory, load_effective_contract
from regions.shuangjin.d1.stock_sites import DATUM, PAD
from test_shuangjin_cartway import pierces
from test_shuangjin_d5_a import _bvh_tris_intersect
from test_shuangjin_floors import triangles
from test_shuangjin_keel_lane import STREET
from test_shuangjin_sites import catalog, closed_shell, feet, landscape, mesh, placements, surface, world


STOCKS = ('Hull', 'Hoists', 'TarStage', 'Sailmaker', 'Sawyer', 'Strakes', 'Net', 'Anchor')
# Longitudinal routes and the two traverses between landing, house and quay.
# Ground contact and headroom are independent. Test up through 320 cm above
# the highest course rather than letting the H16 absorb a crossing rope.
AISLES = (
    # Outboard of the merchant's mooring and just inboard of the post
    # of CONN_D1_033. The last 32 cm of the cart track ride on the apron.
    (-16689,-13900,209, -16489,-11396,522),
    (-15114,-13896,209, -14914,-11396,522),
    (-16689,-13896,209, -14914,-13696,522),
    (-16689,-11596,209, -14858,-11396,522),
)


class PierTwo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = placements(1)
        cls.stock = {k:r for k,r in cls.rows.items() if k.startswith('Stocks_')}
        cls.pieces = {k:dict((kind, world(faces, r)) for kind, faces in triangles(mesh(r['variant'])))
                      for k,r in cls.stock.items()}
        cls.bed = {}
        center, half = np.array(DATUM[:2]), np.array(PAD[::-1])/2
        for kind, tri in triangles(mesh(STREET)):
            mask = (tri[:,:,:2].min(1) < center+half).all(axis=1)
            mask &= (tri[:,:,:2].max(1) > center-half).all(axis=1)
            cls.bed[kind] = tri[mask]

    def test_station_order_and_inventory(self):
        expected = {'Stocks_'+s:f'SM_Trade_Shipyard_{i:02}' for i,s in enumerate(STOCKS,1)}
        self.assertEqual({k:r['variant'] for k,r in self.stock.items()},expected)
        self.assertEqual({k:v for k,v in sj.SITE_TRADES.items() if k.startswith('Stocks_')},expected)
        for k,r in self.stock.items():
            self.assertEqual((r['supportId'],r['ownerId'],r['yawDeg']),('Street_D1','D1',90),k)
            self.assertIn('LNK_Port_FreightPier_02',r['connectorIds'])
            self.assertFalse(r['shelteredInterior'])
        # Replacing the hull by a second hoist preserves length, support
        # graph and counts but must be rejected even before importing.
        rows = {k:r for d in range(1,7) for k,r in placements(d).items()}
        check_site_trades(rows)
        rows['Stocks_Hull'] = dict(rows['Stocks_Hull'],variant=expected['Stocks_Hoists'])
        with self.assertRaisesRegex(ValueError, 'Stocks_Hull'):
            check_site_trades(rows)

    def test_closed_recipe_refuses_a_surplus_substitute(self):
        spec = ROOT/'docs/specs/v0.2.16-technical-spec.md'
        all_rules,_,_ = load_effective_contract(ROOT,spec)
        rules = [r for r in all_rules if '/SM_Trade_Shipyard_' in r.rel_path]
        self.assertEqual(len(rules),len(STOCKS))
        with TemporaryDirectory() as folder, patch('lint_art._git_lines',return_value=[]):
            repo = Path(folder)
            for rule in rules:
                p = repo/rule.rel_path
                p.parent.mkdir(parents=True,exist_ok=True)
                p.write_bytes(b'example')
            self.assertFalse(check_closed_inventory(repo,rules,rules,[],False))
            substitute = p.with_name('SM_Trade_Shipyard_99.fbx')
            p.rename(substitute)
            errors = check_closed_inventory(repo,rules,rules,[],False)
            self.assertTrue(any(p.name in e and 'missing' in e for e in errors))
            self.assertTrue(any(substitute.name in e and 'unexpected' in e for e in errors))

    def test_assembly_surfaces_and_fabric(self):
        for k,r in self.stock.items():
            with self.subTest(station=k):
                asset = mesh(r['variant'])
                data = catalog()[r['variant']]
                self.assertTrue(closed_shell(asset.render_polys))
                self.assertEqual(set(asset.poly_material_indices),set(range(4)))
                self.assertEqual(asset.material_names,list(data['slots']))
                self.assertTrue(asset.collision_hulls)
                self.assertTrue(all(n.startswith('UBX_') for n in asset.collision_hulls))
                a,b,c = np.array(asset.uv0_per_corner).reshape(-1,3,2).transpose(1,0,2)
                u,v = (b-a).T
                self.assertTrue((np.abs(u*(c-a)[:,1]-v*(c-a)[:,0])>1e-13).all())
                crown = world(np.array([asset.sockets_cm[f"SOCKET_{r['variant']}_Top"]]),r)
                high = surface(self.pieces[k]['visible'],crown,5)
                np.testing.assert_allclose(high,crown[:,2],atol=.08)
                if k in ('Stocks_Hoists','Stocks_Sailmaker'):
                    self.assertTrue(data['fabric'])
                    free = np.array(asset.color_layers['WindWeights']).reshape(-1,3,4)[:,:,0]
                    fixed = [i for i,slot in enumerate(data['slots'])
                             if slot not in ('StreetDressingClamp','VesselsCanvasClamp')]
                    self.assertFalse(free[np.isin(asset.poly_material_indices,fixed)].any())
                    self.assertGreater(free.max(),.3)
                    self.assertEqual(r['motionIds'][0], 'M01' if k=='Stocks_Hoists' else 'M03')
                else:
                    self.assertFalse(data['fabric'])
                    self.assertFalse(r['motionIds'])

    def test_all_feet_on_the_sleeper_course(self):
        for k,r in self.stock.items():
            p = world(np.array([mesh(r['variant']).sockets_cm[f"SOCKET_{r['variant']}_Support"]]),r)
            probes = np.vstack([p,feet(r)])
            self.assertGreater(len(probes),8,k)
            for kind,tri in self.bed.items():
                with self.subTest(station=k,skin=kind):
                    z = surface(tri,probes,10)
                    np.testing.assert_allclose(probes[:,2],z,atol=1)
            for kind,part in self.pieces[k].items():
                self.assertTrue((abs(part[:,:,:2]-DATUM[:2]) <= np.array(PAD[::-1])/2).all(),(k,kind))
        x,y,z = DATUM
        dy,dx = (int(span/2) for span in PAD)
        a,b = np.arange(-dx,dx+1),np.arange(-dy,dy+1)
        rim = np.vstack([np.column_stack((x+a,np.full_like(a,y+end))) for end in (-dy,dy)]
                        +[np.column_stack((np.full_like(b,x+side),y+b)) for side in (-dx,dx)])
        step = z-landscape(terrain(),rim)
        self.assertTrue((step > 0).all())
        self.assertLessEqual(step.max(),18.001)

    def test_sling_windlasses_and_workbenches_clear_one_another(self):
        for a,b in combinations(self.pieces,2):
            self.assertFalse(_bvh_tris_intersect(self.pieces[a]['visible'],self.pieces[b]['visible']),(a,b))

    def test_cart_passages_clear_in_both_skins(self):
        for k,r in self.rows.items():
            if r['spaceId']:
                continue
            q = catalog()[r['variant']]
            x,y,_ = r['locationCm']
            margin = np.linalg.norm(q['spanCm'][:2])
            if abs(x-DATUM[0])>1200+margin or abs(y-DATUM[1])>1600+margin:
                continue
            for kind,tri in triangles(mesh(r['variant'])):
                if not tri.size:
                    continue
                posed = world(tri,r)
                for aisle in AISLES:
                    self.assertFalse(pierces(posed,aisle),(k,kind,aisle))


if __name__ == '__main__':
    unittest.main()
