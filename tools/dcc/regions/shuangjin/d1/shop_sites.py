"""Work facing the five new streets. Distances in cm from the sill."""

# Lettering plate. Reserve 舟 and 舟行 for boatbuilders and forwarding
# agents, 水 for the fishing trades, 布 for cloth, and 南 / 北 for origins.
# Small bays take single pennants. A wide board needs both end clearances.
BOARDS = {
    75:3, 76:33, 78:12, 80:9, 82:23, 83:8, 84:39, 85:39, 89:41,
    90:7, 93:19, 94:12, 95:17, 98:12, 99:33, 101:9, 102:1,
    105:16, 106:18, 108:3, 109:8, 110:32, 111:17, 112:14, 114:39,
    116:13, 118:38, 119:35, 120:18, 121:9, 122:23, 123:19, 124:38,
    129:8, 131:33, 133:12, 134:5, 136:17,
}


def board(key):
    number = BOARDS[int(key.rsplit('_',1)[1])]
    return f'SM_Trade_Sign_{number:02}'


# The token forms the last part of the stable placement ID. The list
# follows the QuayShop series in the catalogue. A trade can occupy one
# pier of the opening, or both piers and the head for a wider address.
NAMES = (
    'IndigoShade', 'Oilskin', 'Petals', 'ReedShade', 'Sail',
    'Carp', 'Coil', 'Abacus', 'Hawsers', 'Net',
    'Fish', 'Canvas', 'Receipts', 'Model', 'Tea',
    'Case', 'Shuttles', 'Knot', 'TeaCakes', 'Tools',
)

# Keys are D1 building numbers. 045, 046, 049 and 055 face the new work.
# The short returns at 119, 135 and 137 can only take a shallow pin rack.
FITTINGS = {
    45: (3, 19), 46: (2, 16), 49: (1, 20), 55: (4, 15), 71: (7, 9), 72: (4, 10, 17),
    73: (1, 12), 74: (5, 14), 76: (2, 16), 77: (7, 18), 78: (3, 20), 79: (5,),
    81: (4, 16), 82: (19,), 83: (4, 9), 85: (2, 13), 86: (12,), 87: (20,),
    88: (8, 16), 91: (5, 20), 92: (18,), 94: (1, 14), 95: (2, 16), 96: (7, 9, 18),
    97: (5, 12), 99: (4, 20), 100: (18,), 102: (3, 15), 103: (8, 13), 104: (4,),
    107: (6, 10, 17), 108: (4, 20), 109: (12,), 110: (8, 15), 112: (1, 13),
    113: (14,), 114: (4, 10), 115: (2, 15), 116: (7, 18), 117: (4, 13), 119: (19,),
    120: (7, 9), 122: (19,), 123: (8, 13), 125: (8, 16), 126: (6, 11), 127: (4, 20),
    128: (3, 17), 130: (7, 9), 131: (5, 20), 132: (4, 12), 134: (1, 15), 135: (18,),
    137: (17,), 138: (4, 12),
}


def seat(i):
    """Back of the iron shoe, in the local frame of the storefront."""
    left = i in (5,6,7,8,9,12,13,15,17)
    h = 254 if i<=4 else 249 if i<=8 else 68 if 12<=i<=16 else 182
    return (-187.25 if left else 187.25, -7.9, h)


def fit(plan):
    for n, stock in FITTINGS.items():
        key = f'BLD_D1_{n:03}_Front'
        frame = plan.rows[key]['variant']
        if frame not in ('SM_Storefront_FoldedShutter_01','SM_Storefront_ArcadeBay_01'):
            raise ValueError(f'{key} needs a tapered storefront post')
        place = plan.site_items(1, f'Display{n:03}', key, frame[3:])
        for i in stock:
            stem = f'Trade_QuayShop_{i:02}'
            pivot = plan.catalog['SM_'+stem]['sockets']['Support']
            xyz = tuple(round(a-b,4) for a,b in zip(seat(i),pivot))
            place(NAMES[i-1],stem,xyz)
