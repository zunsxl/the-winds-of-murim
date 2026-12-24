"""T-TOOL-41. Replay the merged district against published city records."""
import math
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
            rows = city.sj.read_table(city.STAGE/f'Placement_D{d}.json')
            if d == 4:
                # Check both versions of the six repaired Lantern Street
                # screens. Restore only their two changed fields in memory
                # before comparing the complete historical district digest.
                by_id = {r['id']:r for r in rows}
                for number in (3, 7, 22, 33, 54, 62):
                    key = f'BLD_D4_{number:03}'
                    door = by_id[key+'_UpperDoor_01']
                    lot = by_id[key]
                    def mount(x):
                        a, b, z = city.sj.transform_cm((x, 140, 360), lot['locationCm'], lot['yawDeg'])
                        return [round(a, 0), round(b, 0), int(z)]
                    self.assertEqual((door['locationCm'], door['hingeSign']), (mount(40), -1))
                    door.update(locationCm=mount(0), hingeSign=1)
            self.assertEqual(city.digest(rows), expected)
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
        arch = self.rows['CONN_D3_103']
        wall = self.rows['CONN_D3_015']
        self.assertEqual(arch['locationCm'], [4200, -25100, 630])
        self.assertGreaterEqual(math.dist(arch['locationCm'][:2], wall['locationCm'][:2]), 2076)

    def test_distinct_market_arrangements(self):
        # Compare the actual stock across zones, independent of task labels,
        # item ordering, rotation and translation.
        arrangements = {}
        for recipe in city.outdoor_recipes():
            if recipe['district'] != 3:
                continue
            items = recipe['items'] + recipe.get('backStock', [])
            stock = tuple(sorted(item['variant'] for item in items))
            self.assertNotIn(stock, arrangements, (recipe['id'], arrangements.get(stock)))
            arrangements[stock] = recipe['id']
        self.assertEqual(len(arrangements), 32 + 36)

    def test_arcade_rain_sources_clear_dry_work_areas(self):
        batches = city.local_batches(self.layout, self.rows, self.catalog)
        covers = {r['ownerId']: r['boxCm'] for r in self.layout['Cover']}
        for owner, prefix in [('CONN_D3_104', 'BullionArcade_'), ('CONN_D3_109', 'ReceivingArcade_')]:
            left, bottom, floor, right, top, ceiling = covers[owner]
            work = [r for r in self.rows.values() if r['id'].startswith(prefix)]
            self.assertTrue(work)
            for row in work:
                x, y, z = row['locationCm']
                self.assertTrue(row['shelteredInterior'], row['id'])
                self.assertTrue(left <= x <= right and bottom <= y <= top
                                and floor - 1 <= z <= ceiling, row['id'])
            for kind in ('Drip', 'Splash'):
                at_eave = 0
                for (x, y, _), (dx, dy, _) in batches[3, kind]:
                    self.assertTrue(x + dx < left or x - dx > right or y + dy < bottom or y - dy > top,
                                    (owner, kind, x, y, dx, dy))
                    if owner == 'CONN_D3_109':
                        at_eave += y == (bottom + top) / 2 and x + dx == left - 1 and dy > dx
                    else:
                        at_eave += x == (left + right) / 2 and y - dy == top + 1 and dx > dy
                self.assertEqual(at_eave, 1, (owner, kind))

    def test_infill_eaves_survive_batch_selection(self):
        batches = city.local_batches(self.layout, self.rows, self.catalog)
        for number in range(51, 59):
            owner = f'BLD_D3_{number:03}'
            row = self.rows[owner]
            kit = self.catalog[row['variant']]
            door = kit['sockets']['Door_01']
            threshold = city.sj.transform_cm(door, row['locationCm'], row['yawDeg'])
            # Both sources must meet at this frontage, on the street side
            # of the door. A missing eave can hide behind valid city totals.
            positions = []
            for kind in ('Drip', 'Splash'):
                nearby = [pos for pos, _ in batches[3, kind]
                          if math.dist(pos[:2], threshold[:2]) < 100]
                self.assertEqual(len(nearby), 1, (owner, kind))
                pos = nearby[0]
                self.assertGreater(math.dist(pos[:2], row['locationCm'][:2]),
                                   math.dist(threshold[:2], row['locationCm'][:2]), owner)
                positions.append(pos)
            drip, splash = positions
            self.assertEqual(drip[:2], splash[:2], owner)
            self.assertGreater(drip[2], splash[2], owner)

    def test_motion_and_lighting_limits(self):
        batches = city.local_batches(self.layout, self.rows, self.catalog)
        self.assertEqual(batches, city.local_batches(self.layout, self.rows, self.catalog))
        self.assertLessEqual(len(batches), 48)
        self.assertTrue(all(0 < len(sites) <= 64 for sites in batches.values()))
        lights = city.light_plan(self.layout, self.rows, self.catalog)
        self.assertLessEqual(len(lights), 140)
        self.assertLessEqual(sum(p.get('shadow', False) for p in lights.values()), 32)
        for lamp in ('ReceivingArcade_EastLantern', 'BullionArcade_NorthLantern', 'BrokerNorth_SideLantern'):
            self.assertEqual(lights['Entry_' + lamp]['pos'][:2], tuple(self.rows[lamp]['locationCm'][:2]))
