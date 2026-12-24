"""Harvest on the dressed stones, from the lower tea tables to the moon gate."""

from .orchard_walk import BEDS

# Each stem is the catalogue bottom centre, including the sweep of the
# canopy. Feet and foliage are measured separately in the site tests.
TREES = (
    ('LadderFork', 1, 'Root', 16796, 8874, -24),
    ('LongLeader', 2, 'Tall', 17559, 9181, 34),
    ('KitchenTree', 4, 'Lower', 17000, 9622, -76),
    ('OfferingTree', 3, 'Shrine', 17736, 7785, 20),
    ('HillFork', 1, 'High', 18176, 9004, 159),
    ('HouseTree', 4, 'North', 19954, 8060, 177),
    ('BrowTree', 3, 'Brow', 20648, 7787, 169),
    ('RoundWindow', 4, 'Gate', 20557, 9506, 58),
)

BEDSIDE = (
    ('PickingGreens', 1, 'Fork', 16774, 8743, 3),
    ('HillGreens', 1, 'Upper', 18477, 8928, -7),
    ('HouseGreens', 1, 'Greens', 20228, 8086, 178),
    ('BackVines', 3, 'Lower', 16857, 9680, -4),
    ('BackBorder', 2, 'Lower', 16865, 9575, 6),
    ('BackOnions', 4, 'Lower', 17030, 9714, 175),
    ('LowerMums', 2, 'Tall', 17505, 8935, -6),
    ('LowerWater', 5, 'Tall', 17620, 8980, 37),
    ('WindRow', 3, 'Vine', 17736, 9553, 90),
    ('OfferingMums', 2, 'Shrine', 17755, 7906, 1),
    ('BankMums', 2, 'Bank', 18120, 8800, -1),
    ('HillOnions', 4, 'High', 18291, 8950, -86),
    ('HouseMums', 2, 'North', 19899, 8148, 175),
    ('CourtyardHerbs', 4, 'North', 20029, 7970, -9),
    ('BrowMums', 2, 'Apron', 20505, 7936, -91),
    ('BrowHerbs', 4, 'Apron', 20504, 7770, 89),
    ('UpperHerbs', 4, 'Lip', 20642, 8009, -6),
    ('GateWater', 5, 'Well', 20333, 9522, 20),
    ('GateMums', 2, 'Well', 20414, 9512, 93),
)

PICKING = (
    ('Picker', 1, 'Fork', 16921, 8947, 20),
    ('BoundLoad', 2, 'Fork', 16810, 9042, 5),
    ('FreshSlices', 3, 'Fork', 16944, 8742, 6),
    ('FirstDry', 3, 'Dry', 19894, 8825, -9),
    ('Sorting', 4, 'Dry', 19886, 8987, 83),
    ('SunRack', 5, 'Dry', 20203, 8916, -90),
    ('SpareTrays', 6, 'Carry', 17349, 8959, 85),
)

STOCK = (('Persimmon', TREES), ('Orchard', BEDSIDE), ('Harvest', PICKING))


def plant(plan):
    shrine = plan.site_items(5, 'SouthOrchard', 'CONN_D5_118', 'Conn_CivicFocal_13', 'Street_D5')
    gate = plan.site_items(5, 'SouthOrchard', 'CONN_D5_082', 'Conn_CourtyardWall_11', 'Street_D5')
    for group, stock in STOCK:
        for name, variant, terrace, x, y, angle in stock:
            z = BEDS[terrace][4]
            model = f'Trade_{group}_{variant:02}'
            if x < 19300:
                shrine(name, model, (x-18150, y-8150, z-1803), angle)
            else:
                gate(name, model, (x-20680, y-8950, z-2121), angle)
