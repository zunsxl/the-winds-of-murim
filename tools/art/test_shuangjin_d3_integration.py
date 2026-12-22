"""T-TOOL-41. Replay the merged district against published city records."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'ue_import'))
import assemble_shuangjin as city


class DistrictIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layout = city.sj.load_layout()
        cls.catalog = city.imported_catalog()
        cls.rows = city.placements(cls.layout, cls.catalog)

    def test_census(self):
        lots = [r for r in self.layout['Lots'] if r['kind'] != 'OpenAir']
        fronts = [r for r in lots if r['apertureKind'] == 'OpenStorefront']
        tables = dict(self.layout, Standing=lots, Fronts=fronts)
        for key, totals in dict(Standing=(60, 440), Fronts=(18, 173), Spaces=(122, 844),
                                Doors=(60, 426), Connectives=(21, 131), Stalls=(32, 290),
                                Scenes=(36, 250), Cover=(68, 488)).items():
            rows = tables[key]
            local = sum(self.layout['DistrictById'][r.get('id', r.get('doorId'))] == 3 for r in rows)
            self.assertEqual((local, len(rows)), totals, key)
        for lot in fronts:
            if lot['districtId'].startswith('D3_'):
                self.assertIn(lot['id'] + '_Sp_01_Counter', self.rows)

    def test_frozen_placements(self):
        # Semantic row hashes from the issued v0.2.14 city, independent of paging.
        for d, expected in {
            1: '7af5ac7545df9492599aecd071d6334cdeaf2c2cba72340cda5de0f7a7f5585d',
            2: '7a5117de270def1c668c002f1f2386555476c5da0299010ac905482b2e7da73a',
            4: '71d3eec070b03959cb7599d5554755313cca227edc937f57a4b0b9def8d62cc2',
            5: '18dc2061fba79ac7afc2bb607f6ab6ffacc30a73ce4927134720d18159cd17c4',
            6: 'f742b6180c6c3a32b2e321b2f25f50d99ac64fe76086bbeda65a433274a8f099',
        }.items():
            self.assertEqual(city.digest(city.sj.read_table(city.STAGE/f'Placement_D{d}.json')), expected)
        owners = {'LM_CustomsHouse', 'HUB_D3_01', 'CONN_D3_003', 'CONN_D3_041', 'CONN_D3_057'}
        owners.update(f'STL_D3_{i:03}' for i in range(1, 16, 2))
        protected = [r for r in self.rows.values() if r['ownerId'] in owners]
        self.assertEqual(city.digest(protected), 'd6dec277c4fa4ca8a5da48ed9858d9521397b28e7b21845d36d50622c4c31e9a')

    def test_trade_identity_and_shelter(self):
        for number, plaque in [(40, 'BrokerNorth_GuildPlaque'), (55, 'NorthTerminus_GuildPlaque'),
                               (56, 'AssayHouse_Sign')]:
            owner = f'BLD_D3_{number:03}'
            self.assertEqual(self.rows[plaque]['ownerId'], owner)
            self.assertNotIn(owner+'_Sign', self.rows)
        cover = {r['ownerId'] for r in self.layout['Cover']}
        self.assertTrue({'CONN_D3_104', 'CONN_D3_109'} <= cover)
        self.assertEqual(self.rows['CONN_D3_103']['locationCm'][:2], [4200, -25100])

    def test_motion_and_lighting_limits(self):
        batches = city.local_batches(self.layout, self.rows, self.catalog)
        self.assertEqual(batches, city.local_batches(self.layout, self.rows, self.catalog))
        self.assertLessEqual(len(batches), 48)
        self.assertTrue(all(0 < len(sites) <= 64 for sites in batches.values()))
        self.assertLessEqual(len(city.light_plan(self.layout, self.rows, self.catalog)), 140)
