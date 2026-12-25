"""Twin-Ford shipwrights, cooperage and net quay (D1 A, ARCH-005)."""
from __future__ import annotations

from math import cos, pi, sin, tau

SUBZONE_ID = "a"
OWNED_CONNECTIVES = ("SM_Conn_CivicFocal_01", "SM_Conn_MasonryRetain_01",
                     "SM_Conn_OverheadSpan_01", "SM_Conn_MarketArcade_12")
OWNED_LANDMARKS = ()


def _well(m, kit):
    """Open tide well. Stagger radial joints under a worn projecting coping."""
    wood, brass = kit.WOOD, kit.BRASS
    for bottom, top, inside, outside, turn, stone in (
        (-1.45, 10, 49, 82, 0, kit.BED), (10, 31, 50, 74, .5, kit.PLAIN),
        (31, 52, 50, 74, 0, kit.PLAIN), (52, 58, 49, 77, .5, kit.SCROLL),
        (58, 72, 47, 81, 0, kit.PLAIN),
    ):
        for i in range(16):
            theta = (i + turn) * pi / 8
            rings = []
            for z, inset in ((bottom, .6), (bottom+.75, 0), (top-.75, 0), (top, .6)):
                half = .194 - inset / 80
                rings.append([(r*cos(theta+t), r*sin(theta+t), z) for r, t in (
                    (inside+inset, -half), (outside-inset, -half),
                    (outside-inset, half), (inside+inset, half))])
            m.loft(rings, stone)
            if bottom == 10:
                with m.frame((64*cos(theta), 64*sin(theta), 0), i*22.5+11.25):
                    m.block((0, 0, 35.3), (31, 25, 73.4))

    for s in (-1, 1):
        x = s * 86
        m.box(kit.BED, (0, s*87, 4.275), (101, 18, 11.45), 1, solid=True)
        m.box(kit.PLAIN, (x, 0, 9.275), (20, 49, 21.45), 1.1, solid=True)
        m.box(wood, (x, 0, 118), (14, 19, 196), 1.1, solid=True)
        for y in (-1, 1):
            m.beam(wood, (x, y*21, 20), (x, y*8, 70), (7, 6))
            m.tube(brass, [(x, y*9, 69), (x, y*11, 69)], 2.2)
        for z in (28, 33, 166, 196, 201):
            m.box(brass, (x, 0, z), (15, 20, 2.2), .35)
        m.box(wood, (x, 0, 218.275), (20, 30, 6.55), 1)
        m.tube(brass, [(s*93, 0, 181), (s*96, 0, 181)], 9, 16)
        m.tube(wood, [(s*34, 0, 181), (s*38, 0, 181)], 15, 20)

    m.tube(wood, [(-95, 0, 181), (95, 0, 181)], 7, 18)
    m.tube(wood, [(-34, 0, 181), (34, 0, 181)], 10, 20)
    # A continuous winding ends on the tangent of the descending line.
    cord = [(-28+2.8*i/18, 11.3*cos(i*tau/18), 181-11.3*sin(i*tau/18)) for i in range(361)]
    m.tube(wood, cord + [(28, 11.3, 12)], 1.28, 7)
    m.box(wood, (-94, 0, 164), (4, 7, 42), .6)
    m.tube(brass, [(-94, 0, 147), (-70, 0, 147)], 2.4)
    # Staved pail left draining on the south rim, bail laid back.
    for i in range(12):
        with m.frame((0, -64, 72), i*30):
            m.beam(wood, (10, 0, 0), (13, 0, 25), (1.8, 5))
    for z, radius in ((4, 11.5), (20, 13.4)):
        m.tube(brass, [(radius*cos(t), -64+radius*sin(t), z+72) for t in kit.series(0, tau, 24)], 1)
    m.tube(wood, [(14*cos(t), -64-6*sin(t), 92+16*sin(t)) for t in kit.series(0, pi, 16)], 1.1)
    m.eye = ((250, -314, 167), (0, 0, 119))


def _quay(m, kit):
    """Five battered courses, scuppers, pierced cloud rails and a grated toe drain."""
    # The bearing follows the shallow fall towards the lane.
    edges = (-265, -178, -89, 0, 86, 175, 265)
    for left, right, heel in zip(edges, edges[1:], (-.2, -.2, -.25, -.6, -.7, -.65)):
        x, w = (left+right)/2, right-left
        m.box(kit.BED, (x, 33, (heel+15)/2), (w, 136, 15-heel), .9, solid=True)
        m.box(kit.FLAG, (x, -68, 3.15), (w, 66, 6), .6, solid=True)
        m.box(kit.PLAIN, (x, -94, 10), (w, 14, 8), .8)
        m.block((x, -68, 10), (w, 66, 8))
        for j in range(6):
            m.box(kit.FLAG, (left+w*(j+.5)/6, -61, 10), (10, 52, 8), .6)

    m.block((0, 39, 71), (530, 124, 112))
    for z, front, joints in (
        (15, -33, (-192, -93, 26, 125, 208)), (35, -30, (-222, -132, -36, 72, 173)),
        (55, -27, (-175, -78, 29, 137, 221)), (75, -24, (-212, -121, -12, 95, 188)),
        (95, -21, (-158, -52, 42, 151)),
    ):
        for a, b in zip((-265, *joints), (*joints, 265)):
            m.box(kit.PLAIN, ((a+b)/2, (101+front)/2, z+10), (b-a, 101-front, 20), 1.15)

    for x in (-256.5, 256.5):
        m.box(kit.SCROLL, (x, 36, 121), (17, 130, 12), 1)
    for x in (-248, -124, 0, 124, 248):
        for z, w, h, mat in ((134, 32, 14, kit.SCROLL), (159, 20, 36, kit.PLAIN),
                             (180, 26, 6, kit.SCROLL), (186, 31, 6, kit.FLAG)):
            m.box(mat, (x, 12, z), (w, w, h), 1)
        m.tube(kit.PLAIN, [(x, 12, 189), (x, 12, 195), (x, 12, 199.3)], (14, 10, 4), 12)
        m.block((x, 12, 163), (26, 26, 72))
    for x in (-186, -62, 62, 186):
        m.box(kit.SCROLL, (x, 36, 121), (124, 130, 12), 1.3)
        m.box(kit.FLAG, (x, 12, 132), (92, 16, 10), .7)
        m.box(kit.PLAIN, (x, 12, 172), (104, 18, 10), 1.4)
        m.block((x, 12, 152), (104, 18, 50))
        for u in (-32, 0, 32):
            for side in (-1, 1):
                m.beam(kit.PLAIN, (x+u, 12, 137), (x+u+side*15, 12, 152), (5, 8))
                m.beam(kit.PLAIN, (x+u+side*15, 12, 152), (x+u, 12, 167), (5, 8))
            m.tube(kit.SCROLL, [(x+u, -27, 121), (x+u, -31, 121)], 4.5, 10)
    m.eye = ((-219, -431, 161), (0, 0, 103))


def _sail(m, kit):
    """Four lengths of work flax laced to paired stays over the centre quay."""
    wood = kit.WOOD
    flax = kit.CLOTH, (.07, .15, .92, .39)
    for side, bed in ((-1, 1.05), (1, -2.3)):
        y = side * 401
        m.box(wood, (0, y, bed+7), (86, 38, 14), 1.5, solid=True)
        m.box(wood, (0, y, (bed+14+473.7)/2), (24, 24, 459.7-bed), 1.4, solid=True)
        for z, w, d, h in ((420, 54, 28, 12), (432, 109, 20, 12), (445, 215, 23, 14)):
            m.box(wood, (0, y, z), (w, d, h), 1.2)
        for s in (-1, 1):
            m.beam(wood, (s*36, y, bed+14), (s*10, y, 84), (8, 10))
            m.beam(wood, (s*9, y, 374), (s*81, y, 439), (10, 9))
            m.box(wood, (s*91, y, 459), (12, 20, 14), 1)
            for z in (37, 42, 47, 380, 385):
                m.tube(flax, [(s*13, y+v, z) for v in (-13, 13)], 2)
                m.tube(flax, [(v, y+s*13, z) for v in (-13, 13)], 2)
        # Tenon and projecting hanger for the lantern bridle.
        m.box(wood, (0, side*368, 409), (11, 82, 10), .7)
        m.beam(wood, (0, side*393, 362), (0, side*346, 405), 7)

    def stay(y):
        return 461 - 28*(1-(y/401)**2)

    for x in (-91, 91):
        m.tube(flax, [(x, y, stay(y)) for y in kit.series(-401, 401, 48)], 1.9, 10)
    panels = ((-369, -202, -355, -178, 27), (-185, -16, -162, 19, 41),
              (9, 202, 34, 180, 31), (226, 351, 201, 369, 23))
    for a, b, c, d, depth in panels:
        def cut(u, v):
            y = (1-v)*(a+(b-a)*u) + v*(c+(d-c)*u)
            fold = 3*cos(18*u+v)+1.6*sin(37*u-2*v)
            return (172*v-86, y, stay(y)-2-sin(pi*v)*(depth+fold-8*(2*u-1)**2))

        kit.cloth(m, cut, depth/50, False, horizontal=True)
        for edge, sign in ((0, -1), (1, 1)):
            m.tube(wood, [cut(u, edge) for u in kit.series(0, 1, 20)], 1.4)
            for u in (.015, .25, .5, .75, .985):
                x, y, z = cut(u, edge)
                m.tube(flax, [(x, y-1, z-1), (x+7*sign, y-1, z+1),
                              (x+6*sign, y+1, z+4), (x, y+1, z+1)], .84, 7)
    m.block((0, 0, 432), (184, 776, 88))
    m.eye = ((-402, -96, 170), (0, 0, 350))


def build_meshes(ctx):
    from .net_loft import drying_hall
    builders = dict(zip(OWNED_CONNECTIVES, (_well, _quay, _sail, drying_hall), strict=True))
    builder = builders.get(ctx.get("stem"))
    if not builder:
        return False
    import build_shuangjin_connectives as kit

    mesh = ctx["mesh"]
    builder(mesh, kit)
    # The shared projection assumes vertical plank grain. Turn the long
    # horizontal faces of the axle, yokes and braces with their members.
    start = 0
    for face, slot in zip(mesh.faces, mesh.indices, strict=True):
        end = start+len(face)
        if mesh.row["slots"][slot] == kit.WOOD:
            u, v = zip(*mesh.uvs[start:end])
            if max(u)-min(u) > max(v)-min(v):
                mesh.uvs[start:end] = [(-y, x) for x, y in mesh.uvs[start:end]]
        start = end
    if not mesh.inside:
        mesh.inside = ((234, 330, 171), mesh.eye[1])
    return True


# Each ledger entry follows the building's rooms in floor order. The second
# element is the preferred bench station, in cm, within that room's bay.
ROOMS = {
    9: (("guest", 55), ("supper", -85)), 10: (("tally", 17), ("clerk", 38)),
    11: (("tea", -62),), 12: (("sewing", 74), ("tea", 36)),
    13: (("chart", -106),), 14: (("clerk", 46), ("weigh", -58)),
    15: (("sewing", -87), ("tally", 40)),
    16: (("prep", 21), ("tea", 71), ("supper", -34)),
    17: (("chart", 39),), 18: (("weigh", 14), ("tally", -89)),
    19: (("clerk", -54),), 20: (("weigh", 22), ("tea", -91)),
    21: (("tea", 32), ("supper", 61)), 22: (("supper", 16), ("weigh", 84)),
    39: (("weigh", 82),), 40: (("sewing", -28),),
    41: (("clerk", 3), ("chart", 67)), 42: (("tally", -66),),
    43: (("weigh", 23),), 44: (("chart", 34), ("prayer", -63)),
    45: (("tally", 26), ("clerk", -36)), 46: (("chart", 10), ("tally", -74)),
    47: (("weigh", -83),), 48: (("sewing", 59),),
    49: (("clerk", 28), ("prep", 32)), 50: (("chart", 89), ("clerk", -46)),
    51: (("tally", 43), ("prayer", 24)), 52: (("clerk", -81), ("tribute", 51)),
    53: (("chart", 68), ("prep", 79), ("tea", -72)),
    54: (("sewing", 12),), 55: (("tally", 35), ("chart", -76)),
    56: (("sewing", 54), ("prayer", 16)), 57: (("prep", 30), ("tribute", -42)),
    58: (("sewing", -102), ("guest", -37)), 59: (("weigh", 25), ("guest", 86)),
    60: (("supper", 31),),
}


def _room(service, station):
    def furnish(space, lot, catalog):
        import build_shuangjin_interiors as bi

        if space["hasOpenFrontCounter"]:
            items = bi.storefront(space, lot, catalog, station)
            bi.trade_lamp(lot, items)
            bench = next(obj for obj in items if obj["id"] == "WorkBench")
            items = [obj for obj in items if obj["supportId"] != bench["id"]]
        else:
            preset = bi.template(space["purpose"], space["layout"])
            bench = preset["items"][0]
            # Preserve the household storage, change the working surface and
            # its articles together. The joiner works along the long edge.
            bench["offsetCm"][1] = station
            preset["items"] = [obj for obj in preset["items"] if obj["supportId"] != bench["id"]]
            berths = bi.fit_bay(preset, space, lot, [], catalog, station)
            items = bi.apply_task(preset, {"berths": berths, "additional": []})
            bench = items[0]
        for i, (code, x, y) in enumerate(bi.SERVICE[service]):
            layer = "Functional" if code.startswith("D") else "Incidental"
            key = "Tools" if i == 0 else service.title()+str(i)
            if space["id"] == "BLD_D1_054_Sp_01" and key == "Sewing1":
                code = "T24"
            items.append(bi.on_top(bench, key, bi.model(code), (x, y), layer))
        return items
    return furnish


def build_room_specs(layout, bounds_probe=None):
    from regions.shuangjin.d1 import keel_rooms

    result = {f"BLD_D1_{lot:03}_Sp_{floor:02}": _room(*setting)
              for lot, floors in ROOMS.items() for floor, setting in enumerate(floors, 1)}
    result.update({s["id"]: keel_rooms.furnish for s in layout["Spaces"]
                   if s["id"] in keel_rooms.ROOMS})
    return result


# Pitches refer to the centre of the reserved work apron, not the stall pivot.
# Preserve the cuts in the D1 street mesh under the front and backing courses.
STALLS = {
    "STL_D1_003": ("SeineCordage S3 N3", "N1", (-14560, -17340, 83)),
    "STL_D1_006": ("ShipwrightFittings S6 G6", "F3", (-14450, -18100, 262)),
    "STL_D1_009": ("QuayProvisions S9 G39", "F7", (-14740, -18975, 263)),
    "STL_D1_037": ("OakumPitch S4 N1 G12", "N5", (-14218, -26165, 12)),
    "STL_D1_038": ("OysterGingerBroth S1 G31", "F1", (-11573, -26196, 1)),
    "STL_D1_039": ("HempHawser S3 N5 G19", "F11", (-13500, -19050, 8)),
    "STL_D1_040": ("HerringKelp S6 G4", "N9", (-11600, -19635, 186)),
}
SCENES = {
    "SCN_D1_25": ("CaulkShipRibs F1 A1 N2", "A1", (("T1", -36, 0, 0), ("I1", 7, 8, 12),
                                                  ("O1", 39, -4, -8))),
    "SCN_D1_26": ("HoopCoopersCask F2 A2 F3", "A2", (("O2", -23, 12, -9), ("C2", 24, 9, 0),
                                                      ("I2", 5, -17, 8))),
    "SCN_D1_27": ("ReeveSeine N3 A5 N4", "A5", (("T2", -39, 0, 0), ("I3", 8, 2, 5),
                                               ("C1", 41, -8, 0))),
    "SCN_D1_28": ("SaltKelp G3 A6 N6", "A6", (("G4", -18, -6, 0), ("C1", 23, -13, 5),
                                             ("M1", 25, 10, 0))),
    "SCN_D1_29": ("PortersTea P1 A9 P2", "A9", (("C2", -43, 4, 0), ("M2", 0, -5, -8),
                                                ("G5", 43, 5, 0))),
}


def build_stall_and_scene_specs(layout, terrain_probe=None):
    stalls = {key: dict(recipe=recipe, pitch=pitch, back_stock=stock)
              for key, (recipe, stock, pitch) in STALLS.items()}
    stalls["STL_D1_006"]["place_settings"] = {
        "S6": (("G49", -54, 18, 3), ("O2", -18, -23, -8), ("G31", 5, 13, 0),
               ("G53", 56, -14, 12), ("C1", 55, 24, 0))}
    stalls["STL_D1_040"]["place_settings"] = {
        "S6": (("G53", -55, -18, -8), ("G31", -5, 16, 6), ("G49", 50, -10, 0),
               ("M2", -7, -20, 0), ("C2", 56, 24, 5))}
    scenes = {key: dict(recipe=recipe, place_settings={table: goods})
              for key, (recipe, table, goods) in SCENES.items()}
    scenes["SCN_D1_27"]["back_stock"] = "N13"
    scenes["SCN_D1_28"]["back_stock"] = "N17"
    bearings = {
        "STL_D1_040_Stock": 219.1,
        "SCN_D1_27_Stock": 197.55,
        "SCN_D1_28": (220.625, 219.875, 219.25),
        "SCN_D1_28_Stock": 220.4,
    }
    return dict(stalls=stalls, scenes=scenes, ground_bearings=bearings)


# Frame-relative X, distance beyond the facade, surveyed height, local turn.
# Keep the two work crews off the central loading strip on the cross-lane.
CURB = (
    (54, "Spars", "N7", 235, 76, -3.80, -5),
    (55, "WetCask", "F7", -515, 50, -1.57, 9),
    (55, "Branding", "Hearth", -610, 50, 0.07, -12),
    (55, "Hooped", "F11", -700, 45, 0.88, -4),
    (56, "Hemp", "N16", -217, 76, -2.81, 0),
    (56, "Hawser", "N20", 340, 40, -2.31, 7),
    (57, "Drying", "N13", -251, 86, -1.46, 3),
    (57, "Brine", "F15", -350, 40, -1.90, -4),
    (58, "Fold", "G12", -394, 110, 3.68, 7),
    (58, "Bolts", "G4", 262, 165, 4.72, -4),
    (59, "Tar", "F19", -362, 147, 5.90, 14),
    (59, "LampOil", "G39", -220, 147, 8.61, 0),
    (60, "Broth", "G39", 214, 76, -2.39, 8),
    (60, "Pickles", "F3", -217, 86, -2.09, -4),
    (40, "Twine", "N9", 201, 110, 6.77, -2),
    (48, "Mending", "N1", -227, 110, 6.61, -4),
    (50, "Splice", "N24", 215, 93, 7.12, -8),
    (51, "Sweeps", "N11", -312, 76, .50, 0),
    (42, "Rivets", "G31", -214, 76, 1.31, 12),
    (45, "Drum", "F3", -205, 110, 1.31, 0),
    (13, "Tow", "N20", 222, 93, 6.90, 13),
    (18, "Salt", "F7", 218, 93, 7.15, 9),
    (19, "Packing", "G39", -220, 76, 1.44, 0),
)


def build_site_items(plan):
    """Set the low-side wall on the surveyed 218.9 cm landing."""
    if "Street_D1" in plan.rows and "BLD_D1_068" in plan.rows:
        from . import cargo_sites, garden_sites, loft_sites, shop_sites, stock_sites
        stock_sites.fit(plan)
        garden_sites.fit(plan)
        cargo_sites.fit(plan)
        shop_sites.fit(plan)
        loft_sites.fit(plan)
        stocks = plan.site_items(1, "Slipway", "Street_D1", "Street_D1_Connections")
        stocks("Skiff", "Trade_Freight_44", (-12485, 4045, 222), 81)
        stocks("Sail", "Trade_Freight_45", (-12000, 4078, 225), -92)
    row = plan.rows.get("CONN_D1_039")
    if row:
        row["locationCm"] = [*row["locationCm"][:2], 218.9]
        row["offsetCm"] = [0, 0, -7.1]
        rail = plan.site_items(1, "FreightRail", row["id"], "Conn_MasonryRetain_01")
        rail("West", "Light_InteriorLamp_04", (-186, 65, 127))
        rail("East", "Light_InteriorLamp_01", (186, 65, 127))
    if "CONN_D1_027" in plan.rows:
        sail = plan.site_items(1, "Flax", "CONN_D1_027", "Conn_OverheadSpan_01")
        sail("Port", "Light_StreetLantern_05", (0, -332, 404))
        sail("Starboard", "Light_StreetLantern_01", (0, 332, 404))

    from build_shuangjin_scenes import variant

    for number, label, code, x, setback, z, turn in CURB:
        key = f"BLD_D1_{number:03}"
        if key not in plan.rows:
            continue
        lot = plan.lots[key]
        depth = lot["footprintCm"][2][1]
        place = plan.site_items(1, "Shipyard", key, lot["design"][3:], "Street_D1")
        model = "Light_HearthEmbers_01" if code == "Hearth" else variant(code)[3:]
        place(label, model, (x, -depth-setback, z), turn)
    for number, x, lamp in ((54, 115, "05"), (55, -105, "05"), (57, 110, "05"),
                            (59, -105, "05"), (60, 115, "05"), (45, -105, "05"),
                            (49, 110, "01"), (18, -105, "05"), (21, 105, "01")):
        key = f"BLD_D1_{number:03}_Front"
        if key in plan.rows:
            front = plan.site_items(1, f"Shipyard{number}", key, plan.rows[key]["variant"][3:], dry=True)
            front("Sill", "Light_StreetLantern_"+lamp, (x, 25, 311))

    # The work islands have individual measured bearing planes. Leave the
    # sloping net stretcher and the steaming axle clear of loose stock.
    for frame, label, code, xyz, turn in (
        ("STL_D1_037_Item_0", "PitchPot", "C2", (0, -17, 80.78), -6),
        ("STL_D1_037_Item_0", "Sample", "I1", (1, 14, 80.78), 9),
        ("STL_D1_003_Item_0", "Needles", "I2", (-18, 14, 62.35), 0),
        ("STL_D1_039_Item_0", "Tally", "C1", (20, -16, 62.35), 0),
        ("SCN_D1_27_Item_1", "Shuttle", "I2", (48, 10, 50), -7),
        ("SCN_D1_25_Item_1", "Seal", "C1", (63, 11, 50), 0),
        ("SCN_D1_29_Item_1", "Cup", "C1", (-21, 13, 50), 0),
    ):
        if frame in plan.rows:
            counter = plan.site_items(1, "QuayWork", frame, plan.rows[frame]["variant"][3:])
            counter(label, variant(code)[3:], xyz, turn)
    # Steam follows the poured cup and the kitchen kettle. The two cart
    # sources are already registered against their axles by Plan.outdoor.
    for key in ("SCN_D1_29_Item_2", "BLD_D1_060_Sp_01_Kettle"):
        source = plan.rows.get(key)
        if source and "M11" not in source["motionIds"]:
            source["motionIds"].append("M11")
            source["sourceId"] = key


def get_cycles_cameras():
    def view(role, eye, target, lens=22):
        return dict(role=role, locationCm=eye, targetCm=target, lensMm=lens)

    return {
        "D1_C1_OverviewNW": view("baseline_overview", (-23520, -15751, 6724), (-13080, -5311, 399), 26.686),
        "D1_A_Quay": view("approach", (-14350, -26355, 370), (-15100, -26622, 315)),
        "D1_A_Reverse": view("reverse", (-15250, -26420, 368), (-14280, -26150, 311)),
        "D1_A_Oakum": view("detail_2_3m", (-14785, -26435, 363), (-14760, -26658, 252), 30),
        "D1_A_Sill": view("threshold", (-15060, -26602, 363), (-15018, -27008, 313)),
        "D1_A_Seine": view("mending", (-13731, -19246, 368), (-13805, -19536, 258)),
        "D1_A_Well": view("well", (-14686, -2251, 370), (-14350, -2100, 305), 29),
        "D1_A_Drain": view("retaining", (-9530, -17563, 389), (-9939, -17465, 319)),
        "D1_A_Flax": view("shade", (-15062, 1180, 368), (-14929, 1775, 500)),
        "D1_A_Dusk": view("18:30", (-12150, -26080, 376), (-12180, -26750, 315)),
        "D1_A_Night": view("23:00", (-14600, -26427, 370), (-15100, -26760, 330)),
    }
