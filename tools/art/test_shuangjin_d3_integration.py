"""T-TOOL-41. Replay the merged district against published city records."""
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'ue_import'))
import assemble_shuangjin as city


# The opening v0.2.14 district checks cover every record, including these
# old furniture transforms. Keep only the changed fields, in room coordinates
# with world yaw. Pin the replacements and additions separately below.
ISSUED_FURNISHINGS = {
    'BLD_D2_003_Sp_02_F3': (-170, -156, 0, 171),
    'BLD_D2_018_Sp_02_F3': (-171, -156, 0, -8),
    'BLD_D2_052_Sp_03_SideTools': (278, -202, 55.0, 81),
    'BLD_D2_052_Sp_03_SideTrace': (328, -198, 55.0, 68),
    'BLD_D2_057_Sp_01_ActivityA': (364, 270, 78.0, 172),
    'BLD_D2_057_Sp_01_StationTools': (300, 258, 78.0, -174),
    'BLD_D2_076_Sp_01_SideTools': (166, -100, 55.0, -83),
    'BLD_D2_076_Sp_01_SideTrace': (216, -96, 55.0, -64),
    'BLD_D2_077_Sp_01_SideTools': (336, -120, 55.0, -83),
    'BLD_D2_077_Sp_01_SideTrace': (386, -116, 55.0, -62),
    'BLD_D2_078_Sp_02_ActivityA': (364, 270, 78.0, -5),
    'BLD_D2_078_Sp_02_ActivityB': (368, 242, 78.0, 24),
    'BLD_D2_078_Sp_02_StationTools': (300, 258, 78.0, 7),
    'BLD_D2_081_Sp_02_SideStation': (350, -14, 0, -95),
    'BLD_D2_081_Sp_02_SideTools': (326, -14, 55.0, -95),
    'BLD_D2_081_Sp_02_SideTrace': (376, -10, 55.0, -77),
    'BLD_D2_097_Sp_01_WorkDetail': (-220, 166, 78.0, -69),
    'BLD_D2_097_Sp_01_WorkTools': (-263, 160, 78.0, -90),
    'BLD_D4_040_Sp_02_GuestCup': (328, -110, 78, 4),
    'BLD_D4_063_Sp_01_Practice0': (170, -43, 78, -92),
    'BLD_D5_027_Sp_02_SideStation': (-170, -326, 0, 178),
    'BLD_D5_057_Sp_02_SideStation': (-170, -326, 0, 0),
    'BLD_D5_057_Sp_02_SideTools': (-180, -326, 96.0, 0),
}
# Reconstruct the 81 article poses before the D5 and D6 stair repairs.
# The room anchors, support, model, layers and remaining fields stay frozen.
ISSUED_HILL_FURNITURE = {
    'BLD_D5_003_Sp_01_Brocade': (-313, 262, 78, 86),
    'BLD_D5_003_Sp_01_Keepsake': (-279, 262, 78, 86),
    'BLD_D5_003_Sp_01_LastTask': (-251, 222, 78, 86),
    'BLD_D5_003_Sp_01_Light': (-175, -282, 0, 86),
    'BLD_D5_003_Sp_01_Return': (-262, -275, 0, -94),
    'BLD_D5_003_Sp_01_Roll': (-288, -275, 96, -94),
    'BLD_D5_003_Sp_01_Tool': (-238, -275, 96, -94),
    'BLD_D5_003_Sp_01_WarpBoard': (-239, 250, 78, 86),
    'BLD_D5_003_Sp_01_Wear': (-313, 226, 78, 86),
    'BLD_D5_003_Sp_01_WorkBench': (-273, 250, 0, 86),
    'BLD_D5_018_Sp_01_F3': (-168, 237, 0, -85),
    'BLD_D5_018_Sp_01_Stock': (-123, -154, 0, 95),
    'BLD_D5_018_Sp_02_F3': (-168, -265, 0, 95),
    'BLD_D5_018_Sp_02_Stock': (-140, 224, 0, -85),
    'BLD_D5_018_Sp_03_F3': (-168, -265, 0, 95),
    'BLD_D5_018_Sp_03_F5': (-123, 23, 0, 5),
    'BLD_D5_018_Sp_03_Stock': (-122, 175, 0, -85),
    'BLD_D5_026_Sp_01_SideStation': (314, -106, 0, 4),
    'BLD_D5_026_Sp_01_SideTools': (310, -106, 96.0, 4),
    'BLD_D5_026_Sp_02_Shelves': (-314, 278, 0, 4),
    'BLD_D5_026_Sp_02_SideStation': (314, -226, 0, 4),
    'BLD_D5_026_Sp_02_SideTools': (314, -226, 96.0, 4),
    'BLD_D5_026_Sp_03_Shelves': (-314, 278, 0, 4),
    'BLD_D5_026_Sp_03_SideStation': (326, -238, 0, 4),
    'BLD_D5_026_Sp_03_SideTools': (323, -238, 96.0, 4),
    'BLD_D5_054_Sp_01_SideStation': (326, -106, 0, -4),
    'BLD_D5_054_Sp_01_SideTools': (326, -106, 96.0, -4),
    'BLD_D5_054_Sp_02_Shelves': (-314, 278, 0, -4),
    'BLD_D5_054_Sp_02_SideStation': (314, -226, 0, -4),
    'BLD_D5_054_Sp_02_SideTools': (310, -226, 96.0, -4),
    'BLD_D5_054_Sp_03_Shelves': (-314, 278, 0, -4),
    'BLD_D5_054_Sp_03_SideStation': (314, -226, 0, -4),
    'BLD_D5_054_Sp_03_SideTools': (309, -226, 96.0, -4),
    'BLD_D5_056_Sp_01_Light': (259, -137, 0, -94),
    'BLD_D5_056_Sp_01_SideStation': (326, -106, 0, -4),
    'BLD_D5_056_Sp_01_SideTools': (320, -106, 96.0, -4),
    'BLD_D5_056_Sp_02_Shelves': (-314, 278, 0, -4),
    'BLD_D5_056_Sp_02_SideStation': (326, -238, 0, -4),
    'BLD_D5_056_Sp_02_SideTools': (322, -238, 96.0, -4),
    'BLD_D5_056_Sp_03_Shelves': (-314, 278, 0, -4),
    'BLD_D5_056_Sp_03_SideStation': (326, -226, 0, -4),
    'BLD_D5_056_Sp_03_SideTrace': (328, -222, 96.0, -16),
    'BLD_D5_074_Sp_01_Light': (150, -140, 0, -94),
    'BLD_D5_087_Sp_01_SideStation': (314, -106, 0, -3),
    'BLD_D5_087_Sp_01_SideTrace': (318, -102, 96.0, 9),
    'BLD_D5_087_Sp_02_Shelves': (-314, 278, 0, -3),
    'BLD_D5_087_Sp_02_SideStation': (326, -238, 0, -3),
    'BLD_D5_087_Sp_02_SideTrace': (335, -234, 96.0, -24),
    'BLD_D5_087_Sp_03_Shelves': (-314, 278, 0, -3),
    'BLD_D5_087_Sp_03_SideStation': (326, -238, 0, -3),
    'BLD_D5_087_Sp_03_SideTools': (317, -238, 96.0, -3),
    'BLD_D5_087_Sp_03_SideTrace': (336, -234, 96.0, 13),
    'BLD_D5_103_Sp_01_Light': (-320, -270, 0, 88),
    'BLD_D5_103_Sp_01_ShelfLamp': (37, 0, 198, 178),
    'BLD_D5_103_Sp_01_Shelves': (314, 278, 0, 178),
    'BLD_D5_103_Sp_01_WorkBench': (242, 266, 0, 178),
    'BLD_D5_103_Sp_01_WorkNote': (268, 248, 78.0, 169),
    'BLD_D5_103_Sp_01_WorkTools': (217, 266, 78.0, 178),
    'BLD_D5_103_Sp_02_Shelves': (-314, 278, 0, 178),
    'BLD_D5_103_Sp_02_SideStation': (326, -226, 0, 178),
    'BLD_D5_103_Sp_02_SideTools': (321, -226, 96.0, 178),
    'BLD_D5_103_Sp_03_Shelves': (-314, 278, 0, 178),
    'BLD_D5_103_Sp_03_SideStation': (326, -238, 0, 178),
    'BLD_D5_103_Sp_03_SideTools': (316, -238, 96.0, 178),
    'BLD_D5_108_Sp_01_F3': (-170, 237, 0, 88),
    'BLD_D5_108_Sp_01_Stock': (-123, -154, 0, -92),
    'BLD_D5_108_Sp_02_F3': (-170, -265, 0, -92),
    'BLD_D5_108_Sp_02_Stock': (-140, 224, 0, 88),
    'BLD_D5_108_Sp_03_F3': (-170, -265, 0, -92),
    'BLD_D5_108_Sp_03_F5': (-123, 23, 0, 178),
    'BLD_D5_108_Sp_03_Stock': (-140, 218, 0, 88),
    'BLD_D6_019_Sp_01_Light': (-175, -282, 0, 48),
    'BLD_D6_019_Sp_01_Offering0': (-228, -276, 96, -132),
    'BLD_D6_019_Sp_01_Offering1': (-268, -274, 96, -132),
    'BLD_D6_019_Sp_01_Offering2': (-301, -282, 96, -132),
    'BLD_D6_019_Sp_01_Offering3': (-303, -267, 96, -132),
    'BLD_D6_019_Sp_01_Return': (-262, -275, 0, -132),
    'BLD_D6_019_Sp_01_TradeTools': (-237, 250, 78, 48),
    'BLD_D6_019_Sp_01_Wear': (-311, 223, 78, 48),
    'BLD_D6_019_Sp_01_Work': (-311, 250, 78, 48),
    'BLD_D6_019_Sp_01_WorkBench': (-273, 250, 0, 48),
}
# The ground-floor work tables, stool and lights at the Middle Terrace well.
# Preserve the earlier poses independently of the three-storey stair repairs.
ISSUED_WELL_FURNITURE = {
    'BLD_D5_054_Sp_01_ActivityB': (298, 286, 78.0, -105),
    'BLD_D5_054_Sp_01_LastSip': (266, 277, 78.0, -94),
    'BLD_D5_054_Sp_01_Light': (282, -152, 0, -94),
    'BLD_D5_054_Sp_01_MainTable': (266, 302, 0, -94),
    'BLD_D5_054_Sp_01_SideStation': (326, -106, 0, 176),
    'BLD_D5_054_Sp_01_SideTools': (326, -106, 96.0, 176),
    'BLD_D5_054_Sp_01_StationTools': (230, 302, 78.0, -94),
    'BLD_D5_103_Sp_01_Counter': (278, -274, 0, 88),
    'BLD_D5_103_Sp_01_Light': (262, 81, 0, 88),
    'BLD_D5_103_Sp_01_Seat': (182, -262, 0, 88),
    'BLD_D5_103_Sp_01_ShelfLamp': (37, 0, 198, -2),
    'BLD_D5_103_Sp_01_Shelves': (314, 278, 0, -2),
    'BLD_D5_103_Sp_01_TradeWares': (256, -274, 96.0, 88),
    'BLD_D5_103_Sp_01_WorkBench': (-302, 266, 0, 178),
    'BLD_D5_103_Sp_01_WorkNote': (-276, 248, 78.0, 169),
    'BLD_D5_103_Sp_01_WorkTools': (-327, 266, 78.0, 178),
}
ADDED_FURNISHINGS = {
    f'BLD_{space}_{item}' for space, names in {
        'D2_003_Sp_01': 'GlazeChip GlazeShelf OpenRegister Order SampleBowl SampleCup SampleDesk SampleSeat',
        'D2_003_Sp_02': 'Prep Sauce SidePlate Steamer',
        'D2_018_Sp_01': 'DeskSeat GrainBin Measure Packed Portion Receipt SampleJar WeighingDesk WeightBook',
        'D2_018_Sp_02': 'GuestSeat Kettle TeaReturn TeaService',
        'D2_052_Sp_03': 'Bedside',
        'D2_076_Sp_01': 'Bedside',
        'D2_077_Sp_01': 'Bedside',
        'D5_027_Sp_02': 'ServingJar ServingTray TastingBowl',
        'D5_057_Sp_02': 'DeliverySlip',
    }.items() for item in names.split()
}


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
        for key, totals in dict(Standing=(60, 444), Fronts=(18, 175), Spaces=(122, 848),
                                Doors=(60, 428), Connectives=(21, 131), Stalls=(32, 290),
                                Scenes=(36, 250), Cover=(68, 492)).items():
            rows = tables[key]
            local = sum(self.layout['DistrictById'][r.get('id', r.get('doorId'))] == 3 for r in rows)
            self.assertEqual((local, len(rows)), totals, key)
        for lot in fronts:
            if lot['districtId'].startswith('D3_'):
                self.assertIn(lot['id'] + '_Sp_01_Counter', self.rows)

    @staticmethod
    def restore_poses(rows, moved, previous, spaces):
        owners = {r['id']:r for r in rows}
        # Shelf lamps are local to the shelf. Restore that parent first.
        for row in sorted(moved, key=lambda r: r['id'].endswith('_ShelfLamp')):
            lot, space = owners[row['ownerId']], spaces[row['spaceId']]
            anchor = city.sj.transform_cm(space['anchorCm'], lot['locationCm'], lot['yawDeg'])
            if row['id'].endswith('_ShelfLamp'):
                lot = owners[row['supportId']]
                anchor = lot['locationCm']
            *offset, yaw = previous[row['id']]
            row.update(offsetCm=offset, yawDeg=yaw,
                       locationCm=city.sj.transform_cm(offset, anchor, lot['yawDeg']))

    def before_mid_lane(self, rows):
        # Verify the complete group, then recover the published flight and its lamps.
        flight = [r for r in rows if r['ownerId'] == 'CONN_D5_043']
        self.assertEqual(len(flight), 3)
        self.assertEqual(city.digest(flight), '0f7616f16962c25322db74af707ce77ad3adb3f32c2420684299c7d904fb10da')
        for row in flight:
            row['yawDeg'] = 94
            row['locationCm'] = city.sj.transform_cm(row['offsetCm'], [18620, -16900, 1679], 94)
        self.assertEqual(city.digest(flight), '2ae8f4447ecade099d4d4421603846639feff68fb56d9ee3335258d2ebe42909')

    def before_well(self, rows, spaces):
        families = ('SM_Int_Weaving_', 'SM_Int_SilkShop_', 'SM_Trade_SilkBanner_')
        new = [r for r in rows if r['variant'].startswith(families)]
        moved = [r for r in rows if r['id'] in ISSUED_WELL_FURNITURE]
        self.assertEqual((len(new), len(moved)), (15, 16))
        self.assertEqual(city.digest(new), '4631e77642a8c3fbf722aa42aec2c676f1a05fcb414d770967272c83714342ff')
        self.assertEqual(city.digest(moved), '3f2419e21c7f7e92bb408d22328ad589343e48b672e862fb7450fe051d3f7dbc')
        self.restore_poses(rows, moved, ISSUED_WELL_FURNITURE, spaces)
        return [r for r in rows if not r['variant'].startswith(families)]

    def before_orchard(self, rows):
        """Check the new work first, then reconstruct just the previous site poses."""
        added = [r for r in rows if r['id'].startswith('SouthOrchard_')]
        self.assertEqual(len(added), 34)
        self.assertEqual(city.digest(added), '37141504c001efb746cc8a1349d696ff6b191216e34b210d1806d828f629fb4d')
        rows = [r for r in rows if not r['id'].startswith('SouthOrchard_')]
        by_id = {r['id']:r for r in rows}
        previous = {
            'CrestCloister_BronzeBrazier': (-24., -132., 117., 15),
            'CrestCloister_CloisterTeaFlask': (-46., 124., 117., 21),
            'CrestCloister_StrawRainCape': (-82., 126., 117., -17),
            'OrchardMoonGate_Lamp_E': (210., -56., 344., 0),
            'OrchardMoonGate_Lamp_W': (-210., -56., 344., 0),
            'SouthOverlook_BenchTeaCup': (8., -34., 46., -18),
            'SouthOverlook_BenchTeapot': (-24., -37., 46., 16),
        }
        arcade = 'CONN_D5_083'
        moved = [r for r in rows if r['ownerId'] == arcade or r['id'] in previous]
        self.assertEqual(len(moved), 11)
        self.assertEqual(city.digest(moved), '4145cae1a6e57f6170659cfc19e1fbb095087516bb230e4d70487ba67e338686')
        by_id[arcade]['locationCm'][2] = 2163
        for row in moved:
            if row['id'] == arcade:
                continue
            if row['id'] in previous:
                *offset, yaw = previous[row['id']]
                row.update(offsetCm=offset, yawDeg=yaw)
            owner = by_id[row['ownerId']]
            row['locationCm'] = city.sj.transform_cm(row['offsetCm'], owner['locationCm'], owner['yawDeg'])
        pot = by_id['SouthOverlook_BenchTeapot']
        pot['steamSourceCm'] = [round(v) for v in pot['locationCm']]
        return rows

    def test_frozen_placements(self):
        # Semantic row hashes from the issued v0.2.14 city, independent of paging.
        spaces = {s['id']:s for s in self.layout['Spaces']}
        repaired = ISSUED_FURNISHINGS.keys() | ADDED_FURNISHINGS
        for d, expected in {
            1: '7af5ac7545df9492599aecd071d6334cdeaf2c2cba72340cda5de0f7a7f5585d',
            2: '7a5117de270def1c668c002f1f2386555476c5da0299010ac905482b2e7da73a',
            4: '71d3eec070b03959cb7599d5554755313cca227edc937f57a4b0b9def8d62cc2',
            5: '18dc2061fba79ac7afc2bb607f6ab6ffacc30a73ce4927134720d18159cd17c4',
            6: 'f742b6180c6c3a32b2e321b2f25f50d99ac64fe76086bbeda65a433274a8f099',
        }.items():
            rows = city.sj.read_table(city.STAGE/f'Placement_D{d}.json')
            if d == 5:
                self.before_mid_lane(rows)
                rows = self.before_well(rows, spaces)
                rows = self.before_orchard(rows)
            if d == 6:
                # Check the complete new block before isolating the older records.
                owners = {f'BLD_D6_{n:03}' for n in range(34, 38)}
                added = [r for r in rows if r['ownerId'] in owners]
                self.assertEqual(len(added), 88)
                self.assertEqual(city.digest(added), 'd4e9f036eaa6d91ad5a577f2cea9a917416771711ca6a82c29617bdb444fb3b3')
                rows = [r for r in rows if r['ownerId'] not in owners]
            if d in (5, 6):
                moved = [r for r in rows if r['id'] in ISSUED_HILL_FURNITURE]
                snapshots = {
                    5: (71, 'b4dc811cc768e5f163699e8c7ff235e73beaafc51dbbc23670f4d1026f5e3f35'),
                    6: (10, '247578a4a6636e9b88c8a68b5a73532c3d87161f034c34faa9a796ff5f2e8c57'),
                }
                self.assertEqual((len(moved), city.digest(moved)), snapshots[d])
                self.restore_poses(rows, moved, ISSUED_HILL_FURNITURE, spaces)
            if d in (2, 4, 5):
                checksums = {
                    2: 'd7266934fd3b01ebdca5c55f800412f0c48a945533c6643b9e4fa718a074f401',
                    4: '980e2d3545736a94c9dcf8c948e1a8921990b1cc0f6e5a3c0675415cb3568974',
                    5: '7e14dfc8a1edb27ce7544dd7d652ed59a57ade8a86e0e62a850f694d19089496',
                }
                self.assertEqual(city.digest([r for r in rows if r['id'] in repaired]), checksums[d])
                rows = [r for r in rows if r['id'] not in ADDED_FURNISHINGS]
                by_id = {r['id']:r for r in rows}
                for key in ISSUED_FURNISHINGS.keys() & by_id.keys():
                    row = by_id[key]
                    lot, space = by_id[row['ownerId']], spaces[row['spaceId']]
                    anchor = city.sj.transform_cm(space['anchorCm'], lot['locationCm'], lot['yawDeg'])
                    *offset, yaw = ISSUED_FURNISHINGS[key]
                    row.update(offsetCm=offset, yawDeg=yaw,
                               locationCm=city.sj.transform_cm(offset, anchor, lot['yawDeg']))
                    if row['supportId'] == space['id']+'_Bedside':
                        row['supportId'] = space['id']+'_SideStation'
                    if key == 'BLD_D2_081_Sp_02_SideStation':
                        row['variant'] = 'SM_Int_Furniture_45'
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
