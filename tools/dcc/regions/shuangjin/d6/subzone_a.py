"""ARCH-018 • Pilgrim Stairway. All dimensions are local centimetres."""

from __future__ import annotations

from math import cos, pi, sin, tau

SUBZONE_ID = "a"
OWNED_CONNECTIVES = ("SM_Conn_CivicFocal_06", "SM_Conn_OverheadSpan_06")
OWNED_LANDMARKS = ()


def _censer(m):
    """Faceted lotus seat, three splayed feet and a rolled-lip bronze casting."""
    from build_shuangjin_connectives import BRASS, PLAIN, SCROLL, WOOD
    from build_shuangjin_world_infra import BRONZE, cell

    def turned(material, levels, sides=48):
        angles = [i*tau/sides for i in range(sides)]
        m.loft([[(r*cos(a), r*sin(a), z) for a in angles] for z, r in levels], material)

    turned(PLAIN, [(0, 30), (1, 31), (6, 31), (8, 29), (9, 26)], 8)
    turned(SCROLL, [(9, 26), (11, 27), (14, 22), (22, 22), (24, 26)], 8)
    turned(PLAIN, [(24, 26), (26, 28), (29, 30), (33, 30), (35, 28)], 8)
    m.block((0, 0, 17.5), (54, 54, 35))
    for angle in (30, 150, 270):
        with m.frame((0, 0, 0), angle):
            m.tube(BRONZE, [(r, 0, z) for r, z in (
                (19, 35), (19, 36), (18, 38), (16, 41), (13, 54), (14, 59), (17, 65))],
                [4, 4.5, 4, 2.4, 3.4, 5, 4], 16)
            m.tube(BRASS, [(r, 0, z) for r, z in (
                (19, 38), (16, 49), (19, 56), (22, 59), (21, 62), (18, 63), (17, 60))],
                [.5, .8, 1.3, 1.6, 1.5, 1.2, .9])
    turned(BRONZE, [(59, 10), (60, 15), (63, 19), (67, 22), (72, 24),
                    (77, 24.5), (82, 24), (86, 21), (90, 20), (92, 21),
                    (93, 23), (94, 23), (94, 19), (91, 18), (88, 18)])
    for z, r in ((70, 23.5), (79, 24.5), (83, 23.8), (91, 21)):
        turned(BRASS, [(z-1, r-.6), (z-.5, r+.6), (z+.5, r+.6), (z+1, r-.6)])
    for angle in range(0, 360, 15):
        with m.frame((0, 0, 0), angle):
            m.tube(BRASS, [(16, 0, 61), (20, 0, 64), (22, 0, 66), (23, 0, 69)],
                   [.45, 1.6, 1.8, .35])
            m.tube(BRASS, [(24, -2, 75), (25, -1, 77), (25, 1, 77), (24, 2, 75),
                           (25, 1, 73), (25, -1, 73), (24, -2, 75)], .52, 6)
    for sign in (-1, 1):
        # High arched ears leave a hand-sized void above the shoulder.
        with m.frame((0, 0, 0), 90*sign):
            m.tube(BRONZE, [(r, y, z) for r, y, z in (
                (21, -7, 84), (25, -7, 88), (27, -7, 99), (28, -6, 103),
                (28, -4, 104), (28, 4, 104), (28, 6, 103), (27, 7, 99),
                (25, 7, 88), (21, 7, 84))], 2.2, 12)
            for y in (-7, 7):
                m.tube(BRASS, [(26, y, 94), (26.5, y, 96)], 2.7, 12)
    turned(PLAIN, [(88, 18), (90, 18.5), (91.5, 12)], 32)
    for x, y, lean, h in ((-6, 2, -5, 127), (-3, -1, -2, 134), (0, 2, 1, 137),
                          (4, 1, 3, 131), (6, -3, 6, 124), (-2, -5, 0, 112)):
        m.tube(WOOD, [(x, y, 90), (x+lean, y, h-2)], .47)
        m.tube(cell('JoineryClamp', 0, 2), [(x+lean, y, h-2), (x+lean, y, h)], .48)
    m.block((0, 0, 65), (43, 43, 60))
    m.eye = ((197, -132, 162), (0, 0, 70))
    m.inside = ((106, 46, 121), (0, 0, 81))


def _ribbon(m, x, y, z, width, drop, phase):
    """Double the pleated strip and stitch all four edges, including the pinned fold."""
    material = 'BazaarClothClamp'
    grids = []
    for offset in (-.14, .14):
        grid = []
        for j in range(11):
            t = j/10
            def point(u):
                fold = 1.1*sin(3*pi*u + phase + t) + t*3*sin(6*t + phase)
                return (x + offset + fold, y + width*u + 4*t*t*cos(phase),
                        z - drop*t + t*(3*abs(u) + sin(phase + 4*u)))
            row = m.points(point(i/6-.5) for i in range(7))
            for v in row:
                m.wind[v] = (t, phase/tau, .72, .86+.14*t)
            grid.append(row)
        grids.append(grid)
        for j, (a, b) in enumerate(zip(grid, grid[1:])):
            for i in range(6):
                ids = [a[i], a[i+1], b[i+1], b[i]]
                # The upper atlas field carries the undyed LD2 working hem.
                uv = [(.03+.94*u/6, .99-.48*v/10)
                      for u, v in ((i, j), (i+1, j), (i+1, j+1), (i, j+1))]
                if offset > 0:
                    ids.reverse()
                    uv.reverse()
                m.face(ids, material, uv)
    def edge(g):
        return g[0]+[row[-1] for row in g[1:]]+g[-1][-2::-1]+[row[0] for row in g[-2::-1]]
    front, back = map(edge, grids)
    for a, b, c, d in zip(front, front[1:], back, back[1:]):
        m.face([b, a, c, d], material, [(.1, .52), (.9, .52), (.9, .53), (.1, .53)])


def _span(m):
    from build_shuangjin_connectives import WOOD

    d, w, h = m.row['spanCm']
    for sign in (-1, 1):
        y = sign*(w/2-16)
        # Two surveyed H16 banks. The uphill shoe is 1.5 cm shorter.
        base = 1.5 if sign > 0 else 0
        m.box(WOOD, (0, y, 18+base/2), (34, 26, 36-base), 2, solid=True)
        m.box(WOOD, (0, y, 33), (36, 32, 6), 1)
        # Below the crossarms pilgrims have tied wishes to a pair of pegs.
        for z in (137, 178):
            m.box(WOOD, (0, y, z), (108, 7, 7), 1)
            for side in (-1, 1):
                m.tube(WOOD, [(side*31, y+v, z) for v in (-6, 6)], 2.4)
                for u, length in ((18, 14), (29, 19), (43, 16)):
                    x = side*u
                    m.tube(WOOD, [(x, y+4, z+1), (x, y, z+4), (x, y-4, z),
                                  (x, y-4, z-9)], .56, 6)
                    m.box(WOOD, (x, y-4, z-8-length/2), (8, 1.6, length), .6)
                    m.box(WOOD, (x, y-5, z-5-length), (6, .7, 2), .2)
        m.tube(WOOD, [(0, y, z) for z in (34, 40, 45, 53, h-76, h-55, h-39)],
               [15, 15, 11, 10, 9, 11, 11], 16)
        m.block((0, y, (h+36)/2), (21, 21, h-36))
        for z, breadth, depth in ((h-48, 36, 28), (h-36, 74, 16), (h-24, 122, 23)):
            m.box(WOOD, (0, y, z), (breadth, depth, 12), 1.5)
        for side in (-1, 1):
            m.beam(WOOD, (0, y, h-93), (side*82, y, h-9), 10)
            for x, z in ((24, h-25), (49, h-15), (75, h-8)):
                m.box(WOOD, (side*x, y, z), (16, 30, 12), 1.3)
            m.tube(WOOD, [(side*19, y+v, h-36) for v in (-11, 11)], 2)
        m.box(WOOD, (0, y, h-6), (d, 22, 12), 1.4, solid=True)
    # Run two different cadences of broad petitions and narrow ties.
    for x, petitions in (
        (-68, [(-274, 28, 76), (-230, 16, 53), (-169, 39, 83), (-114, 22, 65),
               (-38, 44, 71), (25, 18, 58), (73, 30, 80), (152, 43, 75),
               (207, 20, 68), (263, 32, 87)]),
        (68, [(-289, 18, 61), (-207, 31, 74), (-136, 19, 54), (-78, 29, 68),
              (5, 29, 76), (110, 28, 69), (183, 18, 63), (242, 26, 51), (291, 17, 73)]),
    ):
        def height(y):
            return h - 7 - 23*(1-(y/334)**2)
        m.tube(WOOD, [(x, y, height(y)) for y in range(-340, 341, 10)], 2.3, 10)
        for i, (y, width, drop) in enumerate(petitions):
            _ribbon(m, x, y, height(y), width, drop, .51*i+1)
            for side in (-1, 1):
                u = y + side*(width/2-2)
                m.tube(WOOD, [(x, u-1, height(u)), (x, u+1, height(u))], 3.4)
    # Turn horizontal timber charts along their grain without changing density.
    start = 0
    for face, slot in zip(m.faces, m.indices):
        end = start+len(face)
        if slot == 0:
            chart = m.uvs[start:end]
            u, v = zip(*chart)
            if max(u)-min(u) > max(v)-min(v):
                m.uvs[start:end] = [(-b, a) for a, b in chart]
        start = end
    # PortMesh owns creation. Add the plain-hem selector only on this instance.
    create = m.create

    def create_with_hem(*, preview=False):
        obj = create(preview=preview)
        data = obj.data
        selector = data.uv_layers.new(name='PlainHem', do_init=False)
        selector.data.foreach_set('uv', [value for face in data.polygons
                                         for _ in face.loop_indices
                                         for value in (float(face.material_index), 0.)])
        data.uv_layers.active_index = 0
        return obj

    m.create = create_with_hem
    m.eye = ((-495, 75, 170), (0, 0, 322))
    m.inside = ((-212, -185, 207), (0, -150, 425))


def build_meshes(ctx):
    if ctx['stem'] not in OWNED_CONNECTIVES:
        return False
    builder = _censer if ctx['stem'] == OWNED_CONNECTIVES[0] else _span
    builder(ctx['mesh'])
    return True


# Keep seed designs and the measured front row. The rear tables face the
# attendant, with enough room for the petition and a second person's seal.
_STANDS = {
    1: ("SealFirstWish S1 R1", "A2:O1,C1,H1"),
    3: ("WeighJuniper S3 R3", "A2:H7,O4,H3,C9"),
    5: ("WrapTempleCakes S5 R5", "R4"),
    7: ("SortSandalwood S7 R7", "A2:O6,H5,C17,I1"),
    9: ("PourOfferingTea S9 R9", "A2:C1,O9,C9,H9"),
    11: ("BundleWishSlips S11 R11", "A2:O3,H13,O4"),
    13: ("CopySandalwoodPrayer S35 R1", "A2:O3,I1,C1,O4"),
    14: ("TieSilkBlessing S13 R5", "A2:T5,C9,H1"),
}


def build_stall_and_scene_specs(layout, terrain_probe=None):
    stalls = {f'STL_D6_{n:03d}': dict(recipe=task, back_stock=stock)
              for n, (task, stock) in _STANDS.items()}
    # Clear two paving seams without changing the public seeds.
    stalls['STL_D6_005']['pitch'] = (-3233, 17823, 131)
    stalls['STL_D6_014']['pitch'] = (-4110, 20185, 311)
    return {
        'stalls': stalls,
        'scenes': {
            'SCN_D6_13': dict(recipe='SealVotivePetition R11 A22 R12', place_settings={
                'A22': [('O3', -26, -8, -7), ('I1', 8, -15, 12),
                        ('H9', 34, -12, 0), ('O2', 17, 16, 6), ('C1', -29, 18, 0)]}),
            'SCN_D6_14': dict(recipe='RestBetweenPrayers P28 A25 P29', place_settings={
                'A25': [('C9', -59, -6, 0), ('M1', -32, 7, 0),
                        ('O1', 5, -6, 8), ('C1', 34, 9, 0), ('H1', 57, -4, 0)]}),
        },
        'ground_bearings': {},
    }


# Each storefront retains the fitted lamp, kettle, serving counter and stairs.
# Read across the street-facing counter, rear bench and wide shop return.
_SHOPS = {
    14: (17, 'B4', 'D45', 'M1', 'sutra'),
    15: (31, 'M3', 'D43', 'B4', 'votive'),
    16: (47, 'B8', 'D45', 'B2', 'scrolls'),
    17: (53, 'M7', 'D43', 'M5', 'sutra'),
    18: (69, 'B12', 'D45', 'B6', 'votive'),
    19: (83, 'M11', 'D43', 'B9', 'lamp'),
}


def _shop(space, lot, catalog):
    import build_shuangjin_interiors as rooms

    seed, sample, tool, work, service = _SHOPS[int(lot['id'][-3:])]
    items = rooms.storefront(space, lot, catalog, seed, return_service=service)
    items = [o for o in items if not o['id'].startswith('Wares')]
    by_id = {o['id']: o for o in items}
    by_id['Sample']['variant'] = rooms.model(sample)
    by_id['TradeTools']['variant'] = rooms.model(tool)
    by_id['Work']['variant'] = rooms.model(work)
    if 'Return' in by_id:
        for i, (code, x, y) in enumerate(rooms.SERVICE[service]):
            layer = 'Functional' if code.startswith('D') else 'Incidental'
            items.append(rooms.on_top(by_id['Return'], f'Offering{i}', rooms.model(code), (x, y), layer))
    rooms.trade_lamp(lot, items)
    return items


# Personal articles left open upstairs and in the approach houses. Preserve
# each room's original use and let the shared fitter solve doors and flights.
_HOUSEHOLDS = {
    9: ('B4', 'M1'), 10: ('M3', 'B8'), 11: ('M5', 'B1'),
    12: ('B12',), 13: ('M7',), 14: (None, 'B16'), 15: (None, 'M9'),
    16: (None, 'B5'), 17: (None, 'M13'), 18: (None, 'B9'), 19: (None, 'M15', 'B13'),
}


def _household(space, lot, catalog):
    import build_shuangjin_interiors as rooms

    n = int(lot['id'][-3:])
    code = _HOUSEHOLDS[n][space['floor']]
    preset = rooms.template(space['purpose'], space['layout'])
    mark = rooms.contact_mark(preset, preset['items'][0], 2)
    berths = rooms.fit_bay(preset, space, lot, [mark], catalog, n)
    return rooms.apply_task(preset, dict(useVariant=rooms.model(code), additional=[mark], berths=berths))


def build_room_specs(layout, bounds_probe=None):
    lots = {f'BLD_D6_{n:03d}' for n in _HOUSEHOLDS}
    return {s['id']: _shop if s['hasOpenFrontCounter'] else _household
            for s in layout['Spaces'] if s['buildingId'] in lots}


def build_site_items(plan):
    # Seat only the two replaced assets, keeping the public seed positions,
    # XY footprints and local catalog envelopes. Both H16 diagonals matter.
    for key, z in (('CONN_D6_032', 2396.75), ('CONN_D6_054', 2402.15625)):
        if key in plan.rows:
            row = plan.rows[key]
            row['offsetCm'][2] = z - 2400
            row['locationCm'] = [*row['locationCm'][:2], z]
    # Freestanding paper lights on the flanking flags. No suspension or
    # bearing depends on geometry from the other districts' arch and shrine.
    if 'CONN_D6_120' in plan.rows:
        gate = plan.site_items(6, 'PetitionGate', 'CONN_D6_120', 'Conn_Paifang_07', 'Street_D6')
        gate('WestLight', 'Light_InteriorLamp_03', (-130, 565, -.3125), 12)
        gate('EastLight', 'Light_InteriorLamp_01', (-45, -506, 4.375), -9)
        gate('Censer', 'Trade_Ritual_07', (60, -510, 2.8125))
    if 'CONN_D6_121' in plan.rows:
        shrine = plan.site_items(6, 'PetitionShrine', 'CONN_D6_121', 'Conn_CivicFocal_13', 'Street_D6')
        shrine('Light', 'Light_InteriorLamp_04', (145, -98, 2.8125), 18)
        shrine('Incense', 'Trade_Ritual_03', (142, -37, 3), -11)
        shrine('Tablets', 'Trade_Ritual_05', (148, 51, 3), 6)
    for n, paper, yaw in ((1, 'Document_03', -8), (5, 'Document_01', 11),
                          (9, 'Medicine_01', -6), (14, 'Document_02', 7)):
        key = f'STL_D6_{n:03d}_Item_0'
        if key in plan.rows:
            place = plan.site_items(6, f'WishCart{n}', key, 'Trade_Stall_13' if n == 14 else f'Trade_Stall_{n:02d}')
            place('Offering', 'Trace_'+paper, (0, 21, 88), yaw)


def get_cycles_cameras():
    def view(role, eye, target, lens=24, time='11:00'):
        return dict(role=role, locationCm=eye, targetCm=target, lensMm=lens, time=time)

    return {
        'D6_C3_SubZone_A': view('baseline_overview', (-4800, 17900, 2780), (-3400, 18800, 2620), 23.46),
        'Votive': view('approach', (-2670, 17845, 2572), (-3480, 18630, 2520)),
        'Return': view('reverse', (-3700, 19180, 2572), (-2990, 18135, 2535)),
        'Tripod': view('detail_2_3m', (-5350, 23660, 2560), (-5550, 23780, 2476), 46),
        'Wishes': view('span', (-10720, 21030, 2570), (-10320, 21392, 2700)),
        'Shop': view('threshold', (-5025, 20580, 2565), (-5410, 20493, 2515)),
        'Steps': view('plan', (-3490, 18700, 4900), (-3490, 18701, 2400)),
        'Beacon': view('dusk_1830', (-2850, 18010, 2570), (-5876, 22060, 4600), 34, '18:30'),
        'Lanterns': view('night_2300', (-3720, 19480, 2570), (-4100, 19850, 2530), 25, '23:00'),
    }
