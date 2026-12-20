"""D1 North Pier. All dimensions in cm, +Y from the quay into the den."""
from __future__ import annotations

import math

SUBZONE_ID = "c"
OWNED_CONNECTIVES = ("SM_Conn_CivicFocal_07", "SM_Conn_MasonryRetain_07")
OWNED_LANDMARKS = ("SM_Landmark_BlackMarketDen_Ext", "SM_Landmark_BlackMarketDen_Int")
DEN = "LM_BlackMarketDen"


def _quay_counter(m):
    """Tally bench with stone drum feet, through-tenons and brass strapwork."""
    from build_shuangjin_connectives import BED, BRASS, PLAIN, SCROLL, WOOD

    for x in (-86, 86):
        # The eastern drum bears on the next raised course.
        toe = 3.90625 if x > 0 else 0
        for z, h, r, material in ((toe, 8-toe, 42, BED), (8, 5, 38, PLAIN), (13, 14, 33, SCROLL),
                                  (27, 4, 36, PLAIN), (31, 36, 26, WOOD), (67, 6, 32, BRASS)):
            m.tube(material, [(x, 0, z), (x, 0, z+h)], r, 16)
        m.block((x, 0, 37+toe/2), (55, 55, 74-toe))
        for side in (-1, 1):
            m.beam(WOOD, (x, side*17, 39), (x, side*48, 78), (11, 13))
            m.tube(BRASS, [(x, side*23, 45), (x, side*28, 45)], 5, 12)
        m.box(WOOD, (x, 0, 78), (28, 117, 12), 1.2)
    m.box(WOOD, (0, 0, 45), (246, 16, 15), 1.3, solid=True)
    for s in (-1, 1):
        m.box(BRASS, (s*118, 0, 45), (5, 19, 21), .8)
        m.box(WOOD, (0, s*41, 78), (251, 12, 16), 1.5)
        m.box(SCROLL, (0, s*48, 76), (239, 4, 9), .6)
        for x in (-104, -64, 64, 104):
            m.beam(WOOD, (x, s*41, 75), (x*.72, s*28, 52), (8, 9))
            m.tube(BRASS, [(x, s*49, 80), (x, s*52, 80)], 3.2, 10)
    m.box(BED, (0, 0, 89), (262, 118, 10), 1.5)
    m.box(PLAIN, (0, 0, 98), (273, 125, 8), 1.5, solid=True)
    m.eye, m.inside = ((130, -324, 165), (0, 0, 60)), ((-185, 230, 120), (0, 0, 55))


def _root_curb(m):
    """Rebated coping, incised wave panels and squat lotus corner bosses."""
    from build_shuangjin_connectives import BED, FLAG, PLAIN, SCROLL

    # The edge of the adjacent raised flag runs diagonally below the
    # western return. Cut the recessed heel to the flag line, leaving
    # the soil plane at spanZ - 13 for the assembly's root placement.
    def heel(z):
        return [(-111, -130, z), (137, -130, z), (137, 131, z), (-138, 131, z)]

    m.loft([heel(0), heel(4.5)], BED)
    m.box('SoilWrap', (0, 0, 21.75), (242, 242, 34.5))
    for sign in (-1, 1):
        for cross in (-1, 1):
            x, y = 130*sign, 130*cross
            m.box(BED, (x, y, 23.25), (20, 20, 37.5), 1, solid=True)
            m.box(FLAG, (x, y, 45), (20, 20, 6), 1.1)
            m.tube(PLAIN, [(x, y, 48), (x, y, 52)], 8, 12)
        for swap in (False, True):
            def ashlar(mat, t, r, z, length, depth, h):
                pos = (sign*r, t) if swap else (t, sign*r)
                size = (depth, length) if swap else (length, depth)
                m.box(mat, (*pos, z), (*size, h), min(.95, depth*.22))
            for j in (-90, -30, 30, 90):
                ashlar(BED, j, 130, 7.25, 59.9, 19.8, 5.5)
                ashlar(PLAIN, j, 129, 24, 59.8, 17, 28)
                ashlar(SCROLL, j, 138, 24, 49, 3, 19)
                for u in (-26, 26):
                    ashlar(FLAG, j+u, 138, 24, 3, 4, 23)
            for j in (-80, 0, 80):
                ashlar(FLAG, j, 130, 40, 79.8, 19, 4)
                ashlar(PLAIN, j, 130, 46, 79.8, 20, 8)
            pos = (sign*130, 0) if swap else (0, sign*130)
            size = (20, 240) if swap else (240, 20)
            m.block((*pos, 27.25), (*size, 45.5))
    m.eye, m.inside = ((242, -294, 166), (0, 0, 32)), ((-99, 183, 260), (0, 0, 31))


def _exterior(m, layout):
    import build_shuangjin_landmarks as hall

    style = hall.HALLS['BlackMarketDen']
    m.entrance = layout['DoorsIndex']['variants']['DoubleHinged']
    # Use the shared multi-roof tessellation for nested tile courses.
    m.headland = True
    # Narrow the gate canopy where the neighboring shophouse turns in.
    # Keep both the original sill and full-width main hall.
    hall.perimeter(m, 900, 750, 920, (340, 1, .3, 294, 'scarf'))
    # The stock perimeter projects a 70 cm wide footing below each
    # return. Rebate its outside edge by 22 cm under the adjacent shop,
    # preserving the sill, floor datum and the matching UBX faces.
    def rebate(point):
        x, y, z = point
        if x >= 160 and z <= 0 and y == -809:
            return x, -787, z
        return point

    m.points[:] = [rebate(p) for p in m.points]
    m.hulls[:] = [[rebate(p) for p in hull] for hull in m.hulls]
    hall.hall_shell(m, 900, 750, 920, style)
    timber = hall.WOOD
    # Tide-scroll returns and a blank framed tally board. Keep the two
    # pivot rebates free, including the last 15 degrees beyond the stops.
    for s in (-1, 1):
        hall.stone_frieze(m, s*595, -758, 15, 544, 64)
        for x in (207, 235):
            m.turned(hall.STONE, s*x, -783, -36,
                     [(14, 0), (14, 49), (13, 55), (12, 67), (14, 73)], 12)
            m.beam(timber, (s*x, -784, 264), (s*(x-52), -784, 335), 9, 12)
        m.box(timber, s*192, -785, 310, 10, 62, 10)
        m.box(timber, s*192, -807, 279, 4, 4, 32)
        hall.framed_lantern(m, s*192, -807, 234, 26, 39, timber)
        for x in (153, 459, 765):
            m.turned(hall.STONE, s*x, -300, 0, [(21, 0), (21, 9), (16, 17), (14, 31)], 12)
            m.beam(timber, (s*x, -300, 260), (s*(x+58), -300, 316), 9, 10)
    for z, w, h in ((307, 263, 8), (315, 249, 40), (355, 268, 7)):
        m.box(timber, 0, -798, z, w, 12, h)
    for x in range(-108, 109, 36):
        for side in (-1, 1):
            m.beam(timber, (x, -806, 322), (x+side*15, -806, 337), 3, 4)
            m.beam(timber, (x, -806, 352), (x+side*15, -806, 337), 3, 4)
    for x in range(-864, 865, 48):
        m.beam(timber, (x, -201, 699), (x, -273, 681), 8, 9)
        m.box(timber, x, -272, 312, 9, 108, 12)


def _vault(m, hall):
    """Segmental stone ribs with a raised keystone over each freight bay."""
    for y in (88, 431, 665):
        for x in (-726, -234):
            hall.teahouse_post(m, x, y, 0, 218, 11)
            m.box(hall.STONE, x, y, 218, 37, 32, 13)
        for i in range(17):
            angles = [(i+t)*math.pi/17 for t in (0, 1)]
            drop = 7 if i == 8 else 0
            # Sweep a closed annular sector along Y. Lower and upper
            # rings have matching winding viewed from above.
            pts = []
            for r, h in ((232, 76-drop), (260, 94)):
                for a, v in ((angles[1], -12), (angles[0], -12),
                             (angles[0], 12), (angles[1], 12)):
                    pts.append((-480+r*math.cos(a), y+v, 230+h*math.sin(a)))
            m.solid(hall.STONE, pts)
    for x in (-726, -234):
        m.box(hall.DRY, x, 378, 207, 14, 614, 16)
    hall.freight(m, -522, 580, 0, 3)


def _screen(m, hall, width, height):
    """Tied silk, carved sill and a backed silk-paper lattice."""
    for s in (-1, 1):
        hall.teahouse_post(m, s*width/2, 0, 0, height, 8, shoe=False)
        m.box(hall.DRY, s*(width/2-30), -16, height-25, 64, 22, 7)
        hall.drape(m, s*(width/2-30), -17, 32, 56, height-55, 5, s)
    m.box(hall.DRY, 0, 0, height-22, width, 20, 22)
    m.box(hall.LIME, 0, 0, 0, width, 14, 58, hit=True)
    m.box('wave', 0, -8, 12, width-15, 3, 31)
    m.box(hall.DRY, 0, 0, 55, width, 20, 9)
    m.box(hall.PAPER, 0, 6, 64, width-12, 2, height-86)
    hall.lattice(m, 0, 64, width-12, height-86, 2, y=0)
    m.hull(0, 0, 64, width, 10, height-64)


def _interior(m):
    import build_shuangjin_landmarks as hall

    wood, stone = hall.DRY, hall.STONE
    m.box(stone, 0, 0, -40, 1780, 1480, 25, hit=True)
    # Two flush sill mortises. Keep the slider rail below the leaf (-5 cm collision).
    m.box(stone, 0, -200, -39, 201, 43, 34, hit=True)
    m.box(stone, 0, -475, -15, 1780, 514, 15, hit=True)
    for s in (-1, 1):
        m.box(stone, s*525, -736, -15, 730, 8, 15)
        m.box(wood, s*488.75, -200, -15, 802.5, 36, 15)
        m.box(stone, s*879, 0, -36, 22, 1480, 64)
        m.box(wood, s*866, 0, 26, 6, 1460, 10)
        m.box(stone, s*537, -725, -36, 702, 22, 64)
        m.box(wood, s*537, -712, 26, 702, 6, 10)
        for v in (-21, 21):
            m.box(stone, s*497, -200+v, -36, 780, 14, 64)
    m.box(stone, 0, 729, -36, 1740, 22, 64)
    m.box(wood, 0, 715, 26, 1740, 6, 10)
    hall.teahouse_boards(m, -889, 889, -182, 738, 0, 15)
    hall.interior_gate(m, 888, 340, 'scarf')
    # Raised lattice fanlights above the inner door. Repeat on the
    # passenger side, framing the slider without piercing its pocket.
    for face in (-1, 1):
        m.box(hall.PAPER, 0, -200+face*22, 270, 166, 2, 46)
        hall.lattice(m, 0, 271, 166, 44, 2, y=-200+face*27)
        for s in (-1, 1):
            x = s*131
            m.box(wood, x, -200+face*42, 240, 9, 40, 9)
            hall.framed_lantern(m, x, -200+face*50, 200, 22, 34, wood, hall.PAPER)
    # Dock canopy, strapped cargo and pendant beams.
    for s in (-1, 1):
        hall.freight(m, s*499, -617, 0, 2 if s < 0 else 3)
        m.box(wood, s*446, -469, 322, 16, 524, 17)
        for y in (-675, -390):
            hall.teahouse_post(m, s*313, y, 0, 322, 12)
            m.beam(wood, (s*313, y, 251), (s*389, y, 321), 9, 11)
            m.box(wood, s*523, y, 322, 524, 18, 19)
        for x in range(277, 761, 24):
            m.box(wood, s*x, -475, 341, 7, 495, 6)
        m.box(wood, s*521, -475, 347, 520, 501, 7)
    # Continuous gallery except for the actual 220 cm flight. 324 cm
    # soffit, 230 cm landing, 21 risers, no transverse beam above the run.
    for rect in ((-888, 588, -198, 735), (588, 888, -198, -20), (588, 888, 490, 735)):
        hall.teahouse_boards(m, *rect, 340)
    with m.at(733, -20, 0, math.pi/2):
        hall.teahouse_grand_stair(m, 510, 340, width=220)
    with m.at(581, 229, 340, math.pi/2):
        hall.teahouse_rail(m, 0, 0, 0, 518, wood, accent=True)
    hall.teahouse_rail(m, 736, -44, 340, 264, wood)
    _vault(m, hall)
    # Silk trade backdrop with a walk-through gap on the stair side.
    with m.at(214, 318):
        _screen(m, hall, 309, 324)
    with m.at(-507, -45, 0, math.pi/2):
        _screen(m, hall, 192, 324)
    with m.at(302, 418, 340):
        _screen(m, hall, 422, 338)
    with m.at(29, 170, 340, math.pi/2):
        _screen(m, hall, 360, 338)
    for x in (-803, -542, -264, -9, 311, 560, 853):
        m.box(wood, x, 264, 662, 16, 925, 18)
    for y in (-113, 140, 391, 656):
        m.box(wood, 0, y, 660, 1750, 16, 16)
    for x in (-773, -488, -179):
        hall.freight(m, x, 612, 340, 2)
    # Rolled account scrolls in a wall rack above the study return.
    # Face the desk, with alternating occupied and empty pigeonholes.
    with m.at(320, 382, 340):
        for x in (-136, -68, 0, 68, 136):
            m.box(wood, x, 0, 0, 5, 34, 210)
        for level in (0, 70, 114, 158, 202):
            m.box(wood, 0, 0, level, 281, 36, 6)
        for x, z, count in ((-102, 76, 3), (-34, 76, 2), (102, 76, 3),
                            (-34, 120, 3), (34, 120, 3), (-102, 164, 2), (102, 164, 3)):
            for j in range(count):
                u = x+(j-1)*18
                m.turned(hall.PAPER, u, 14, z+8, [(8, 0), (8, 30)], 12, horizontal=True)
                m.turned(wood, u, -16, z+8, [(3, 0), (3, 3)], 8, horizontal=True)
        m.hull(0, 0, 0, 281, 36, 210)
    # Framed hanging rail and gathered valance above the account table.
    for s in (-1, 1):
        m.box(wood, s*193, -153, 320, 10, 58, 4)
        hall.drape(m, s*183, -137, 62, 82, 258, 6, s)
    m.box(wood, 0, -137, 320, 463, 18, 4)


def build_meshes(ctx):
    stem, mesh = ctx['stem'], ctx['mesh']
    if stem == OWNED_LANDMARKS[0]:
        _exterior(mesh, ctx['layout'])
    elif stem == OWNED_LANDMARKS[1]:
        _interior(mesh)
    elif stem == OWNED_CONNECTIVES[0]:
        _quay_counter(mesh)
    elif stem == OWNED_CONNECTIVES[1]:
        _root_curb(mesh)
    else:
        return False
    return True


# Each destination has a particular interrupted task. The trade desk and
# weighing chest deliberately face across the centre walk.
_HALLS = {
    'LM_DockApproach': (
        ('F35', -157, 35, 90, 'stock'), ('F29', 155, 53, -90, 'lamp'),
        ('D31', -151, -46, 0), ('D25', 163, -32, 0)),
    'LM_TradeChamber': (
        ('F25', -261, -20, 90, 'smuggle'), ('F26', -165, -30, -90),
        ('F34', -369, -5, 90), ('F27', 275, 172, 90, 'customs'),
        ('F29', 321, -73, 0, 'stores'), ('D30', 209, -66, 0)),
    'LM_FreightAlcoves': (
        ('F28', -161, -37, 90), ('F34', 155, -93, -90),
        ('F29', 162, 62, -90, 'stock'), ('D25', -145, 82, 0),
        ('D30', -151, -144, 0), ('D31', -185, 76, 0), ('D37', -155, 142, 0)),
    'LM_PrivateRoom': (
        ('F19', -162, -34, 90, 'chart'), ('F20', -147, 101, 0),
        ('F24', 189, 15, -90), ('D30', 135, 46, 0),
        ('F17', 135, -106, -90, 'scrolls')),
}

# Lot -> (fit seed, counter sample or household trace, contact mark) by floor.
# Shop kits keep the serving socket, stove and the measured TradeLamp soffit.
_LOTS = {
    'BLD_D1_035': ((16, 'E5', 0), (25, 'T8', 7)),
    'BLD_D1_036': ((28, 'C1', 0), (42, 'B4', 8)),
    'BLD_D1_037': ((37, 'E9', 0), (56, 'B10', 9)),
    'BLD_D1_038': ((49, 'C9', 0), (63, 'B12', 10), (81, 'E3', 11)),
    'BLD_D1_063': ((79, 'B2', 12), (58, 'P3', 14)),
    'BLD_D1_064': ((94, 'E1', 0), (87, 'B6', 19)),
    'BLD_D1_065': ((35, 'P1', 20),),
}


def _furnish(space, lot, catalog):
    import build_shuangjin_interiors as bi

    if lot['id'] == DEN:
        result = []
        for i, (code, x, y, turn, *service) in enumerate(_HALLS[space['layout']]):
            model = bi.model(code)
            layer = 'Primary' if code.startswith('F') else 'Functional'
            parent = bi.item(f'Bay{i}', model, (x, y, 0), turn, layer)
            result.append(parent)
            if service:
                parent['topCm'] = catalog[model]['spanCm'][2]
                for j, (part, u, v) in enumerate(bi.SERVICE[service[0]]):
                    layer = 'Functional' if part.startswith('D') else 'Incidental'
                    result.append(bi.on_top(parent, f'Set{i}_{j}', bi.model(part), (u, v), layer))
        return result
    seed, sample, mark = _LOTS[lot['id']][space['floor']]
    if space['hasOpenFrontCounter']:
        items = bi.storefront(space, lot, catalog, seed)
        next(o for o in items if o['id'] == 'Sample')['variant'] = bi.model(sample)
        bi.trade_lamp(lot, items)
        return items
    template = bi.template(space['purpose'], space['layout'])
    traces = [bi.contact_mark(template, template['items'][0], mark)]
    fit = bi.fit_bay(template, space, lot, traces, catalog, seed)
    return bi.apply_task(template, dict(useVariant=bi.model(sample), additional=traces, berths=fit))


def build_room_specs(layout, bounds_probe=None):
    return {s['id']: _furnish for s in layout['Spaces']
            if s['buildingId'] == DEN or s['buildingId'] in _LOTS}


_STALLS = {
    'STL_D1_002': ('PierWeighing S2:G49,O5,I7,G7,C1 G2', 'F1'),
    'STL_D1_005': ('PorterBroth S5 G35', 'F1'),
    'STL_D1_008': ('IndigoNetExchange S8 N8', 'F1'),
    'STL_D1_044': ('ScreenedJadeLots S11 N10 G22', 'N1'),
    'STL_D1_045': ('BraisedDuckCart S9 G35', 'F3'),
    'STL_D1_046': ('DyePacketBooth S12 N12 G24', 'N1'),
}

_SCENES = {
    'SCN_D1_33': 'OilclothTrunkTally F8 A17:T4,O5,I6,C1 F9',
    'SCN_D1_34': 'PierNightTea P3 A18:C3,M3,G9 P4',
    'SCN_D1_35': 'VeiledJadeAppraisal G10 A21:I7,C4,T4,I3 D2',
    'SCN_D1_36': 'HarborWaysideOffering R1 A22:C5,O6,H1 R2',
}


def build_stall_and_scene_specs(layout, terrain_probe=None):
    return {'stalls': {k: dict(recipe=r, back_stock=b) for k, (r, b) in _STALLS.items()},
            'scenes': dict(_SCENES), 'ground_bearings': {}}


def build_site_items(plan):
    """Anchor props to the actual bench top and the underside of each rail."""
    # Seat at the exported paving / H16 levels. Preserve plan seed XY
    # and heading, and keep the same correction on the local offset.
    for key, bed in (('CONN_D1_045', 196.875), ('CONN_D1_055', 202.15625)):
        if key in plan.rows:
            row = plan.rows[key]
            x, y, z = row['locationCm']
            row['locationCm'] = [x, y, bed]
            row['offsetCm'][2] += bed-z
    if 'CONN_D1_055' in plan.rows:
        tally = plan.site_items(1, 'PierTally', 'CONN_D1_055', 'Conn_CivicFocal_07')
        tally('Parcel', 'Trade_Goods_13', (-88, 6, 102), -8)
        tally('Tally', 'Trace_Document_05', (-11, -12, 102), 14)
        tally('Weight', 'Trace_Personal_07', (21, 12, 102), -17)
        tally('Pot', 'Trace_Ceramic_04', (87, 24, 102), 9)
        tally('Cup', 'Trace_Ceramic_01', (62, -8, 102), 33)
        tally('Lamp', 'Light_InteriorLamp_01', (30, -31, 102))
    for frame, name, cart, point in (
        ('STL_D1_005_Item_0', 'Broth', 'Trade_Stall_05', (0, 17, 232.026)),
        ('STL_D1_045_Item_0', 'Duck', 'Trade_Stall_09', (0, 17, 230.379)),
    ):
        if frame in plan.rows:
            hang = plan.site_items(1, 'PierCart', frame, cart)
            hang(name, 'Light_StreetLantern_03', point)
    if OWNED_LANDMARKS[1] in plan.rows:
        den = plan.site_items(1, 'Den', OWNED_LANDMARKS[1], 'Landmark_BlackMarketDen_Int', dry=True)
        for name, point in (('Unloading', (-446, -486, 322)), ('Trade', (274, 30, 324)),
                            ('Vault', (-452, 268, 324)), ('Study', (311, 255, 662))):
            den(name, 'Light_StreetLantern_05', point)
        den('Chest', 'Trade_Freight_09', (547, -448, 0), -6)
        den('Parcel', 'Trade_Goods_13', (405, -463, 0), 12)


def get_cycles_cameras():
    views = {
        'D1_C4_SubZone_B': ('baseline_overview', (-14200, 11300, 589), (-12800, 12200, 429), 23.46),
        'D1C_PierReverse': ('reverse', (-11275, 11524, 380), (-11738, 11250, 415), 19),
        'D1C_Tally': ('detail_2_3m', (-12968, 11850, 375), (-13250, 11850, 304), 27),
        'D1C_RootCurb': ('detail_curb', (-13333, -14904, 372), (-13650, -14800, 237), 30),
        'D1C_Threshold': ('threshold', (-11817, 10920, 354), (-11800, 11250, 374), 21),
    }
    def world(p):
        return -11800-p[0], 10500-p[1], 180+p[2]

    for key, eye, target in (
        ('DockApproach', (-140, -640, 168), (150, -390, 120)),
        ('TradeChamber', (-48, -116, 167), (428, 294, 108)),
        ('FreightAlcoves', (-640, 160, 168), (-310, 440, 120)),
        ('PrivateRoom', (160, 50, 508), (480, 320, 460)),
    ):
        views[key] = ('hall', world(eye), world(target), 20)
    cameras = {key: dict(role=role, locationCm=eye, targetCm=target, lensMm=lens, time='11:00')
               for key, (role, eye, target, lens) in views.items()}
    cameras['D1C_PierDusk'] = dict(cameras['D1C_PierReverse'], role='dusk_1830', time='18:30')
    cameras['D1C_PierNight'] = dict(cameras['D1C_Tally'], role='night_2300', time='23:00')
    return cameras
