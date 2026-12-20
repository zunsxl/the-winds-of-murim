"""Wave 2 D5 SubZone_A plugin hook (North Crest Lanes & Northern Moon-Gate Courtyard; ARCH-016).

Y-band partition: Y in [-28000, -15200) (51 lots including the foothill cottage; 96 rooms).
Owns connective FBX: SM_Conn_MasonryRetain_05.fbx (CONN_D5_043, CONN_D5_072; read-only reused by CONN_D5_074/075).
Strictly frozen read-only: SM_Conn_CourtyardWall_05.fbx (CONN_D5_011/071), SM_Conn_OverheadSpan_05.fbx (CONN_D5_031/073).
Zero drift on protected HUB_D5_01 odd stalls STL_D5_001..013.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Tuple

SUBZONE_ID = "a"
Y_BAND_CM: Tuple[int, int] = (-28000, -15200)

OWNED_CONNECTIVES: Tuple[str, ...] = ("SM_Conn_MasonryRetain_05",)
OWNED_LANDMARKS: Tuple[str, ...] = ()

SIDES = (-1, 1)

# SubZone_A entity manifests (strictly disjoint from protected STL_D5_001..013 odd stalls).
SUBZONE_A_STALL_IDS: Tuple[str, ...] = (
    "STL_D5_025",
    "STL_D5_015",
    "STL_D5_016",
)

RETHEMED_SCENE_IDS: Tuple[str, ...] = (
    "SCN_D5_01",
    "SCN_D5_02",
    "SCN_D5_05",
    "SCN_D5_09",
    "SCN_D5_10",
    "SCN_D5_13",
    "SCN_D5_17",
    "SCN_D5_18",
)

NEW_SCENE_IDS: Tuple[str, ...] = (
    "SCN_D5_45",
    "SCN_D5_46",
    "SCN_D5_25",
    "SCN_D5_26",
    "SCN_D5_27",
)

SUBZONE_A_SCENE_IDS: Tuple[str, ...] = (
    "SCN_D5_45",
    "SCN_D5_46",
    "SCN_D5_01",
    "SCN_D5_02",
    "SCN_D5_03",
    "SCN_D5_04",
    "SCN_D5_05",
    "SCN_D5_06",
    "SCN_D5_07",
    "SCN_D5_08",
    "SCN_D5_09",
    "SCN_D5_10",
    "SCN_D5_11",
    "SCN_D5_12",
    "SCN_D5_13",
    "SCN_D5_14",
    "SCN_D5_15",
    "SCN_D5_16",
    "SCN_D5_17",
    "SCN_D5_18",
    "SCN_D5_19",
    "SCN_D5_25",
    "SCN_D5_26",
    "SCN_D5_27",
)

SUBZONE_A_OPEN_FRONT_SPACES: Tuple[str, ...] = (
    "BLD_D5_002_Sp_01",
    "BLD_D5_003_Sp_01",
    "BLD_D5_005_Sp_01",
    "BLD_D5_006_Sp_01",
    "BLD_D5_093_Sp_01",
    "BLD_D5_094_Sp_01",
)

# Measured newel top Z (cm) on SM_Conn_MasonryRetain_05 for site lanterns / garden pots.
RETAIN05_WEST_NEWEL_TOP_Z = 9.0
RETAIN05_EAST_NEWEL_TOP_Z = 27.0
RETAIN05_LANDING_NEWEL_TOP_Z = 91.0
RETAIN05_LANDING_Z = 81.0


# ---------------------------------------------------------------------------
# 1. Bespoke Song Dressed-Stone Retaining Stair Flight (SM_Conn_MasonryRetain_05)
# ---------------------------------------------------------------------------


def _series(start: float, end: float, count: int) -> List[float]:
    return [start + (end - start) * j / count for j in range(count + 1)]


def _build_masonry_retain_05(m: Any) -> None:
    """Song dressed-stone hillside retaining stair flight (SM_Conn_MasonryRetain_05).

    Placed at CONN_D5_043 (LNK_D5_MidTerraceHutong), CONN_D5_072 (LNK_D5_NorthCrestCross),
    and reused read-only at CONN_D5_074 (LNK_D5_WellSquareClimb) & CONN_D5_075
    (LNK_D5_CentralLoomSteps).

    Preserves exact catalog contract:
    - Bounds: [-365.0, -145.0, -48.0] .. [365.0, 145.0, 91.0] (span 730 x 290 x 139 cm)
    - Slots:  ConnectiveStoneClamp, CurvedFlagstoneClamp
    - Socket: SOCKET_SM_Conn_MasonryRetain_05_Foot at (0, 0, 0)
    - 15 stepped levels from sj.STAIR_LEVELS[5] (<= 15 cm rise, 252 cm walkable width,
      >= 200 cm clear corridor for 42x192 cm standing body & 28 cm camera).
    """
    import shuangjin_common as sj
    import build_shuangjin_connectives as conn

    plain = conn.PLAIN
    scroll = conn.SCROLL
    bed = conn.BED
    flag = conn.FLAG

    w, d, _ = m.row["spanCm"]  # 730, 290, 139
    bottom = float(m.row["boundsCm"][2])  # -48.0
    levels = sj.STAIR_LEVELS[5]  # (-9, 6, 21, 36, 51, 66, 81, 81, 81, 81, 66, 51, 36, 21, 9)
    n_steps = len(levels)  # 15
    run = w / n_steps  # 48.6667 cm

    half_w = w / 2.0  # 365.0
    half_d = d / 2.0  # 145.0
    curb_inner_y = 126.0  # 252 cm clear walkable lane between cheek walls
    tread_half_y = 119.0  # 238 cm dressed flagstone tread width; 7 cm rainwater runnel each side

    # 1. Stepped dressed-stone core, crosswise LD1 flagstone treads with bullnose nosings,
    #    recessed risers, and flanking rainwater runnel channels.
    for j, z in enumerate(levels):
        zf = float(z)
        x0 = -half_w + j * run
        x1 = x0 + run
        xc = (x0 + x1) / 2.0
        is_landing = (6 <= j <= 9)

        # (a) Solid ashlar foundation core down to -48 cm (seats deep into hillside scarp)
        core_top = zf - 10.5
        core_h = core_top - bottom
        m.box(bed, (xc, 0.0, bottom + core_h / 2.0), (run - 0.12, curb_inner_y * 2.0, core_h))

        # Walkable UBX collision slab for this step (exact tread top Z, clear between cheek walls)
        m.block((xc, 0.0, (bottom + zf) / 2.0), (run, curb_inner_y * 2.0, zf - bottom))

        # (b) Recessed dressed-stone riser plinth under step nosing (shadow line at 2-6 m)
        riser_h = 8.0
        m.box(plain, (xc, 0.0, zf - 10.5 + riser_h / 2.0), (run - 1.6, tread_half_y * 2.0, riser_h), 0.6)

        # (c) Flanking side rainwater runnels (|y| in [119.0, 126.0], recessed 1.8 cm below tread)
        runnel_z = zf - 1.8
        runnel_h = runnel_z - core_top
        for s in SIDES:
            ry = s * (tread_half_y + 3.5)
            m.box(bed, (xc, ry, core_top + runnel_h / 2.0), (run - 0.25, 6.8, runnel_h))
            # Small dressed stone water-check baffle every 3rd step to channel runoff
            if not is_landing and j in (1, 4, 10, 13):
                m.box(plain, (xc, ry, runnel_z + 0.5), (4.2, 6.2, 1.4), 0.35)

        # (d) Crosswise LD1 dressed flagstone treads (5 staggered courses across Y on steps,
        #     framed courtyard flagstones + scroll centerpiece border on the 4-tread landing).
        if not is_landing:
            # Determine approach direction so bullnose coping faces the lower riser
            nose_dir = -1.0 if j < 6 else 1.0
            nose_w = 11.5
            nose_x = xc + nose_dir * (run / 2.0 - nose_w / 2.0)
            body_w = run - nose_w - 0.28
            body_x = xc - nose_dir * (nose_w / 2.0 + 0.14)

            # Staggered crosswise cut joints (3 wide Song cut-granite slabs per tread)
            cuts_body = _series(-tread_half_y, tread_half_y, 3)
            stagger = 16.0 if (j % 2 == 0) else -15.0
            cuts_body[1] += stagger * 0.65
            cuts_body[2] -= stagger * 0.55

            for a_y, b_y in zip(cuts_body, cuts_body[1:]):
                m.box(flag, (body_x, (a_y + b_y) / 2.0, zf - 4.2), (body_w, b_y - a_y - 0.32, 8.4), 0.95)

            # Separate crosswise bullnose nosing blocks along the riser lip (LD1 crosswise sills)
            cuts_nose = _series(-tread_half_y, tread_half_y, 2)
            cuts_nose[1] -= stagger * 0.5
            for a_y, b_y in zip(cuts_nose, cuts_nose[1:]):
                m.box(plain, (nose_x, (a_y + b_y) / 2.0, zf - 4.2), (nose_w - 0.2, b_y - a_y - 0.28, 8.4), 1.35)
        else:
            # Central 4-tread elevated landing (j = 6..9, z = 81.0 cm):
            # Bordered Song courtyard pavement: outer header stones + inner staggered flagstones
            header_w = 24.0
            inner_y = tread_half_y - header_w
            for s in SIDES:
                hy = s * (tread_half_y - header_w / 2.0)
                m.box(plain, (xc, hy, zf - 4.2), (run - 0.3, header_w - 0.3, 8.4), 1.0)
            # Inner flagstones in 3 staggered bays
            cuts_l = _series(-inner_y, inner_y, 3)
            shift = 11.0 if (j in (6, 8)) else -11.0
            cuts_l[1] += shift
            cuts_l[2] -= shift * 0.7
            for idx_slab, (a_y, b_y) in enumerate(zip(cuts_l, cuts_l[1:])):
                # Subtle carved scroll inlay stone at the center of the landing (flush z=81.0 cm)
                use_mat = scroll if (j in (7, 8) and idx_slab == 1) else flag
                bevel_l = 1.15 if use_mat == scroll else 0.95
                m.box(use_mat, (xc, (a_y + b_y) / 2.0, zf - 4.2), (run - 0.32, b_y - a_y - 0.32, 8.4), bevel_l)

    # 2. Battered coursed ashlar retaining flank walls & stepped Song cheek-wall parapets
    #    (strictly in |y| in [126.0, 145.0] cm, leaving 252 cm walkable width completely open).
    #    Max parapet coping reaches zf + 10.0 cm = 91.0 cm on central landing (exact boundsCm[5]).
    for s in SIDES:
        for j, z in enumerate(levels):
            zf = float(z)
            x0 = -half_w + j * run
            x1 = x0 + run
            xc = (x0 + x1) / 2.0
            is_landing = (6 <= j <= 9)

            curb_top = zf + 10.0  # 91.0 at landing, 1.0 at j=0, 19.0 at j=14
            # Solid UBX curb collision hull
            m.block((xc, s * 135.5, (bottom + curb_top) / 2.0), (run, 19.0, curb_top - bottom))

            # (a) Battered lower ashlar foundation courses from bottom (-48) up to zf - 8
            #     Split into 2-3 coursed ashlar lifts with staggered running-bond joints
            ashlar_top = zf - 8.0
            ashlar_h = ashlar_top - bottom
            n_courses = max(2, min(3, int(round(ashlar_h / 42.0))))
            ch = ashlar_h / n_courses
            for c_idx in range(n_courses):
                cz0 = bottom + c_idx * ch
                cz1 = cz0 + ch
                t_frac = c_idx / max(1, n_courses - 1) if n_courses > 1 else 1.0
                outer_y = half_d - 2.6 * t_frac
                wall_t = outer_y - curb_inner_y
                wy = s * (curb_inner_y + wall_t / 2.0)
                mat_course = bed if c_idx == 0 else plain
                if c_idx == n_courses - 1 and is_landing:
                    # Break upper landing retaining flank into 2 staggered ashlar blocks
                    split = 0.40 if ((j + c_idx) % 2 == 0) else 0.60
                    xm = x0 + run * split
                    for xa, xb in ((x0, xm), (xm, x1)):
                        m.box(
                            mat_course,
                            ((xa + xb) / 2.0, wy, (cz0 + cz1) / 2.0),
                            (xb - xa - 0.35, wall_t, ch - 0.35),
                            1.1,
                        )
                else:
                    m.box(
                        mat_course,
                        (xc, wy, (cz0 + cz1) / 2.0),
                        (run - 0.35, wall_t, ch - 0.35),
                        1.1 if c_idx > 0 else 0.0,
                    )

            # (b) Projecting horizontal water-drip stringcourse moulding at tread level (zf - 8..zf - 2)
            m.box(plain, (xc, s * 135.2, zf - 5.0), (run - 0.25, 18.4, 6.0), 1.0)

            # (c) Upper cheek-wall body & carved scroll relief band (zf - 2 .. zf + 5.0)
            #     with recessed 0.8 cm shadow reveal beneath the overhanging beveled coping
            band_mat = scroll if is_landing else plain
            m.box(band_mat, (xc, s * 134.8, zf + 1.5), (run - 0.3, 16.0, 7.0), 0.9)
            m.box(bed, (xc, s * 134.8, zf + 5.25), (run - 0.35, 14.6, 0.9))
            # Inner stair-throat carved scroll relief inlay on central landing cheek walls
            # (strictly at |y| = 126.4 cm, well outside the 200 cm central walking corridor)
            if is_landing:
                m.box(scroll, (xc, s * 126.6, zf + 2.8), (run - 6.0, 1.8, 5.2), 0.45)

            # (d) Overhanging beveled Song stone coping cap (zf + 5.6 .. zf + 10.0, top = 91.0 at landing)
            m.box(plain, (xc, s * 135.4, zf + 7.8), (run - 0.22, 18.8, 4.4), 1.25)

        # (e) Recessed stone drainage scupper spouts & corner ashlar quoins along outer retaining flank,
        #     plus chamfered Song entry-throat curb bolsters at both approaches (outside |y| < 118 cm)
        for sx in (-48.0, 24.0, 96.0):
            # Projecting carved stone waterspout lip within y <= 145.0
            m.box(plain, (sx, s * 142.2, 54.0), (14.0, 5.4, 8.0), 0.9)
            m.box(bed, (sx, s * 143.6, 54.8), (6.4, 2.6, 3.6), 0.35)
        for qx in (-73.0, 121.6):
            for qz in (-16.0, 14.0, 44.0):
                m.box(plain, (qx, s * 142.6, qz), (24.0, 4.6, 22.0), 0.9)
        for bx, bz in ((-352.0, -9.0), (352.0, 9.0)):
            m.box(plain, (bx, s * 122.8, bz + 3.2), (16.0, 6.2, 6.4), 1.1)

        # (f) Sculpted Song dwarf stone newel piers at approaches and central landing transitions.
        #     Landing piers widen to 27x27 cm (centered at y = +/-131, inner face 117.5 > 100 cm
        #     corridor, outer face 144.5 <= 145.0 cm, top Z = 91.0 cm) to seat standing pedestal lamps.
        newel_specs = (
            (-352.0, -9.0, 18.0, 135.0, 20.0),   # West approach pier (top Z = 9.0)
            (-73.0, 66.0, 25.0, 131.0, 27.0),    # Landing west lantern pier (top Z = 91.0)
            (121.6, 66.0, 25.0, 131.0, 27.0),    # Landing east lantern pier (top Z = 91.0)
            (352.0, 9.0, 18.0, 135.0, 20.0),     # East approach pier (top Z = 27.0)
        )
        for nx, base_z, pier_h, ny_abs, nw in newel_specs:
            ny = s * ny_abs
            top_z = base_z + pier_h
            # Square chamfered plinth base
            m.box(plain, (nx, ny, base_z + 3.0), (nw, nw, 6.0), 1.0)
            # Carved scroll-band necking shaft with recessed lotus collar
            shaft_h = pier_h - 11.0
            if shaft_h > 2.0:
                m.box(scroll, (nx, ny, base_z + 6.0 + shaft_h / 2.0), (nw - 3.6, nw - 3.6, shaft_h), 0.9)
            # Two-tier beveled lotus cap table (flat top at exact top_z <= 91.0 for pedestal lamp)
            m.box(plain, (nx, ny, top_z - 3.5), (nw - 0.4, nw - 0.4, 3.0), 0.9)
            m.box(plain, (nx, ny, top_z - 1.0), (nw - 1.4, nw - 1.4, 2.0), 0.65)

    m.eye = ((-w / 2.0 - 315.0, 28.0, 175.0), (0.0, 0.0, 54.0))
    m.inside = ((0.44 * w, d / 2.0 + 265.0, 175.0), (0.0, 0.0, 56.0))


def build_meshes(ctx: Dict[str, Any]) -> bool:
    """Build owned SubZone_A connective FBX (SM_Conn_MasonryRetain_05)."""
    if ctx.get("family") != "Connectives":
        return False
    stem = ctx.get("stem")
    if stem == "SM_Conn_MasonryRetain_05":
        _build_masonry_retain_05(ctx["mesh"])
        return True
    return False


# ---------------------------------------------------------------------------
# 2. Bespoke 3-Layer Interiors for All 50 SubZone_A Lots (95 Rooms)
#    (Populated in next incremental edit — verified against bi.validate + shell UBX)
# ---------------------------------------------------------------------------


ROOM_RECIPES: Dict[str, Tuple[Tuple[Any, ...], ...]] = {
    # V1 caretaker's cottage. A cutting bench faces the wash rack across
    # the threshold. A folded coverlet and a half-finished meal share the bay.
    "BLD_D5_111_Sp_01": (
        ("CuttingBench", "F31", 176, 75, -90, (
            ("Tools", "D8", -39, 13), ("Twine", "P10", -47, -21),
            ("CutList", "B9", 19, -18), ("Ink", "C13", 44, -18),
            ("Roll", "T4", 36, 15))),
        ("Seat", "F32", 166, 193, 0, ()),
        ("Cot", "F3", -189, 122, 90, ()),
        ("Supper", "F11", -180, -19, 0, (
            ("TeaPot", "D17", -26, 0), ("Bowl", "C2", 18, -4),
            ("Cup", "C9", 42, 9))),
        ("Bale", "D2", 153, -26, 0, ()),
    ),
    "BLD_D5_001_Sp_01": (
        ('F0', 'F37', 144, 35, -90, (('TeaPot', 'D17', 40, 14), ('BowlA', 'C5', -42, -18), ('Dish', 'E2', -40, 14), ('Cup', 'C1', 40, -20))),
        ('F1', 'F8', 219, 123, 0, ()),
        ('F3', 'F10', 181, 194, 0, ()),
        ('F5', 'F12', 239, 21, -90, ()),
        ('Stock', 'D8', 157, 133, 0, ()),
    ),
    "BLD_D5_002_Sp_01": (
        ('Counter', 'F29', 182, -310, 0, (('Kettle', 'D13', -38, 0), ('SilkBolt', 'T2', 18, 0))),
        ('Shelves', 'F16', 168, -251, 0, ()),
        ('F4', 'F17', 226, -164, -90, (('Tray', 'D17', -26, 0), ('TeaCup', 'C1', 26, -8), ('Thread', 'P3', 26, 9))),
        ('F1', 'F8', 166, -191, -90, ()),
        ('WorkBench', 'F1', -206, 191, 90, (('TailorLedger', 'B4', -36, 10), ('Tools', 'D8', 38, -2), ('Wear', 'W3', -36, -24))),
    ),
    "BLD_D5_002_Sp_02": (
        ('F0', 'F37', 200, -51, -90, (('Tally', 'D30', -40, -16), ('DyeBook', 'B12', 42, -18), ('Pattern', 'T16', 38, 16))),
        ('F1', 'F38', 168, 230, 90, ()),
        ('F2', 'F39', 150, -226, -90, ()),
        ('F5', 'F42', 219, 269, -90, ()),
        ('Stock', 'D37', 209, 70, 0, ()),
    ),
    "BLD_D5_003_Sp_01": (
        ('Counter', 'F29', 182, -275, 0, (('Kettle', 'D13', -38, 0), ('IndigoRoll', 'T5', 18, 0))),
        ('Shelves', 'F16', 168, -221, 0, ()),
        ('Return', 'F29', -262, -275, 180, (('Roll', 'T4', 26, 0), ('Tool', 'D2', -24, 0))),
        ('F0', 'F13', 290, -221, -90, (('LoomTray', 'D17', 36, 12), ('CupA', 'C6', -38, -16), ('SpoolBox', 'P11', -38, 12))),
        ('Stool0', 'F8', 199, -161, -90, ()),
        ('Stool1', 'F8', 139, -161, -90, ()),
        ('WorkBench', 'F1', -273, 250, 0, (('WarpBoard', 'D2', 34, 0), ('Brocade', 'T8', -40, 12), ('Wear', 'W7', -40, -24))),
    ),
    "BLD_D5_003_Sp_02": (
        ('F0', 'F19', 261, 292, 0, (('Tally', 'D29', 40, 14), ('Ledger', 'B6', -42, 16), ('Abacus', 'D30', 40, -18), ('Cup', 'C5', -44, -20))),
        ('F1', 'F20', 150, 292, 180, ()),
        ('F3', 'F22', 316, -20, -90, ()),
        ('F4', 'F23', 215, -42, -90, ()),
        ('Stock', 'D24', 304, 72, 0, ()),
    ),
    "BLD_D5_003_Sp_03": (
        ('F0', 'F1', 217, 54, -90, (('Lamp', 'D1', -48, 16), ('Notes', 'B4', -42, -20), ('Cup', 'C9', 46, -20), ('Scarf', 'T4', 36, 14))),
        ('F1', 'F2', 144, 54, 0, ()),
        ('F2', 'F3', 304, 23, -90, ()),
        ('F5', 'F6', 261, 292, 0, ()),
        ('Stock', 'D2', 308, 181, 0, ()),
    ),
    "BLD_D5_004_Sp_01": (
        ('F0', 'F25', 201, 197, 0, (('Measures', 'D8', 36, 14), ('HerbSack', 'M10', -42, 14), ('Tally', 'D30', 40, -18), ('Cup', 'C2', -44, -20))),
        ('F1', 'F26', 201, 124, 180, ()),
        ('F3', 'F28', 256, 9, -90, ()),
        ('F4', 'F29', 155, 2, -90, ()),
        ('Stock', 'D31', 254, 92, 0, ()),
    ),
    "BLD_D5_005_Sp_01": (
        ('Counter', 'F29', 182, -202, 0, (('Kettle', 'D13', -40, 0), ('Cup', 'C4', 2, -6), ('HerbRoll', 'M4', 36, 0))),
        ('Shelves', 'F46', 171, -150, 0, ()),
        ('Return', 'F29', -209, -164, 90, (('Roll', 'T4', 26, 0), ('Tool', 'D2', -24, 0))),
        ('F0', 'F13', 380, -148, -90, (('TeaSet', 'D17', 36, 12), ('Ledger', 'B7', -38, 8), ('TeaCup', 'C2', 36, -20))),
        ('Stool0', 'F8', 289, -192, -90, ()),
        ('Stool1', 'F8', 289, -127, -90, ()),
        ('WorkBench', 'F1', -191, -5, 90, (('CarveTools', 'D8', 36, 0), ('CaneBundle', 'M10', -40, 10), ('Wear', 'W11', -40, -24))),
    ),
    "BLD_D5_005_Sp_02": (
        ('F0', 'F31', 352, -68, 180, (('Tools', 'D8', 36, 14), ('Cloth', 'T6', -36, 12), ('Thread', 'P3', 44, -20), ('Cup', 'C1', -44, -22))),
        ('F1', 'F32', 352, -141, 0, ()),
        ('F2', 'F33', 315, 243, 0, ()),
        ('F3', 'F34', 370, 57, 0, ()),
        ('Stock', 'D32', 188, 283, 0, ()),
    ),
    "BLD_D5_006_Sp_01": (
        ('Counter', 'F29', 182, -240, 0, (('Kettle', 'D13', -38, 0), ('SashBolt', 'T4', 18, 0))),
        ('Shelves', 'F16', 310, -235, 0, ()),
        ('Return', 'F29', -189, -202, 90, (('Roll', 'T4', 26, 0), ('Tool', 'D2', -24, 0))),
        ('F0', 'F13', 360, -132, -90, (('TeaSet', 'D17', 36, 12), ('Cup0', 'C9', 36, -20), ('Pattern', 'B10', -38, 4))),
        ('Stool0', 'F8', 269, -176, -90, ()),
        ('Stool1', 'F8', 269, -111, -90, ()),
        ('WorkBench', 'F1', -171, 17, 90, (('PressBoard', 'D2', 34, 0), ('Thread', 'P15', -40, 10), ('Wear', 'W13', -40, -24))),
    ),
    "BLD_D5_006_Sp_02": (
        ('F0', 'F37', 370, -41, -90, (('FlourSieve', 'D8', -36, 14), ('Account', 'B9', 42, -18), ('Cloth', 'T4', 38, 16))),
        ('F1', 'F38', 296, -41, 90, ()),
        ('F2', 'F39', 293, 244, 0, ()),
        ('F5', 'F42', 345, 65, 0, ()),
        ('Stock', 'D37', 308, 30, 0, ()),
    ),
    "BLD_D5_007_Sp_01": (
        ('F0', 'F31', 190, -49, -90, (('LoomTools', 'D2', 36, 14), ('Skein', 'P11', -42, 16), ('Ledger', 'B4', -42, -20), ('Cup', 'C4', 44, -20))),
        ('F1', 'F32', 190, 64, 90, ()),
        ('F2', 'F33', 149, 217, -90, ()),
        ('F5', 'F12', 215, 234, -90, ()),
        ('Stock', 'D32', 217, 130, -90, ()),
    ),
    "BLD_D5_007_Sp_02": (
        ('F0', 'F19', 151, 291, -90, (('Account', 'B9', -42, 16), ('SealTray', 'D30', 40, -18), ('Scroll', 'B7', 42, 18), ('Cup', 'C1', -44, -20))),
        ('F1', 'F20', 145, 54, 0, ()),
        ('F3', 'F22', 206, -21, -90, ()),
        ('F4', 'F23', 124, -44, -90, ()),
        ('Stock', 'D24', 199, 72, 0, ()),
    ),
    "BLD_D5_008_Sp_01": (
        ('F0', 'F31', 201, 197, 0, (('GlazeKit', 'D14', 36, 14), ('Bowl', 'C24', -42, 16), ('Thread', 'P3', 44, -20), ('Cup', 'C2', -42, -20))),
        ('F1', 'F32', 201, 124, 180, ()),
        ('F3', 'F34', 256, 10, -90, ()),
        ('F4', 'F35', 155, 2, -90, ()),
        ('Stock', 'D32', 256, 110, -90, ()),
    ),
    "BLD_D5_009_Sp_01": (
        ('F0', 'F31', 287, 61, -90, (('Mortar', 'D28', 34, 16), ('Herbs', 'M14', -42, 14), ('Bottle', 'C12', 44, -20), ('Cup', 'C3', -42, -20))),
        ('F1', 'F32', 210, 61, 0, ()),
        ('F3', 'F34', 331, 337, 0, ()),
        ('F5', 'F12', 389, 37, -90, ()),
        ('Stock', 'D32', 378, 207, 0, ()),
    ),
    "BLD_D5_009_Sp_02": (
        ('F0', 'F43', 332, -85, 180, (('Censer', 'D43', -42, 14), ('ClanScroll', 'B15', 42, -18), ('VotiveBowl', 'C15', 40, 16), ('Cup', 'C17', -44, -20))),
        ('F1', 'F44', 332, -159, 0, ()),
        ('F2', 'F45', 295, 292, -90, ()),
        ('F3', 'F46', 383, 265, -90, ()),
        ('Stock', 'D44', 378, 353, 0, ()),
    ),
    "BLD_D5_010_Sp_01": (
        ('F0', 'F31', 162, -81, -90, (('Tools', 'D8', 36, 14), ('Cloth', 'T6', -36, 12), ('Thread', 'P3', 44, -20), ('Cup', 'C1', -44, -22))),
        ('F1', 'F32', 162, 29, 0, ()),
        ('F2', 'F33', 149, 218, -90, ()),
        ('F3', 'F34', 180, 94, 0, ()),
        ('Stock', 'D32', 208, 336, 0, ()),
    ),
    "BLD_D5_010_Sp_02": (
        ('F0', 'F37', 200, -51, -90, (('Inventory', 'B7', -42, -18), ('SealBox', 'D30', 40, -16), ('TeaCup', 'C9', 44, 18))),
        ('F1', 'F38', 168, 230, 90, ()),
        ('F2', 'F39', 150, -226, -90, ()),
        ('F5', 'F42', 219, 269, -90, ()),
        ('Stock', 'D37', 209, 70, 0, ()),
    ),
    "BLD_D5_011_Sp_01": (
        ('F0', 'F37', 220, 30, -90, (('Tally', 'D30', -40, -16), ('DyeBook', 'B12', 42, -18), ('Pattern', 'T16', 38, 16))),
        ('F1', 'F38', 146, 30, 90, ()),
        ('F2', 'F39', -150, 135, 90, ()),
        ('F5', 'F42', 158, 146, -90, ()),
        ('Stock', 'D37', 229, 124, 0, ()),
    ),
    "BLD_D5_012_Sp_01": (
        ('F0', 'F37', 351, 267, 0, (('FlourSieve', 'D8', -36, 14), ('Account', 'B9', 42, -18), ('Cloth', 'T4', 38, 16))),
        ('F1', 'F38', 351, 193, 180, ()),
        ('F3', 'F40', 406, -18, -90, ()),
        ('F4', 'F41', 305, -38, -90, ()),
        ('Stock', 'D37', 394, 106, 0, ()),
    ),
    "BLD_D5_012_Sp_02": (
        ('F0', 'F37', 307, 6, -90, (('ScrollCase', 'D23', -40, 14), ('FolioA', 'B14', 42, -18), ('Tally', 'D29', 40, 16), ('Cup', 'C4', -44, -20))),
        ('F1', 'F38', 229, 6, 0, ()),
        ('F3', 'F40', 351, 270, 0, ()),
        ('F5', 'F42', 409, 11, -90, ()),
        ('Stock', 'D42', 398, 209, 0, ()),
    ),
    "BLD_D5_013_Sp_01": (
        ('F0', 'F37', 287, 48, -90, (('Inventory', 'B7', -42, -18), ('SealBox', 'D30', 40, -16), ('TeaCup', 'C9', 44, 18))),
        ('F1', 'F38', 209, 48, 0, ()),
        ('F3', 'F40', 331, 261, 0, ()),
        ('F5', 'F42', 389, 29, -90, ()),
        ('Stock', 'D37', 378, 160, 0, ()),
    ),
    "BLD_D5_013_Sp_02": (
        ('F0', 'F43', 332, -66, 180, (('Votive', 'D43', -42, 14), ('Genealogy', 'B14', 42, -18), ('Dish', 'E6', -42, -20), ('Cup', 'C9', 44, 18))),
        ('F1', 'F44', 332, -140, 0, ()),
        ('F2', 'F45', 295, 244, 0, ()),
        ('F3', 'F46', 349, 56, 0, ()),
        ('Stock', 'D44', 166, 274, 0, ()),
    ),
    "BLD_D5_014_Sp_01": (
        ('F0', 'F37', 162, -81, -90, (('Tally', 'D30', -40, -16), ('DyeBook', 'B12', 42, -18), ('Pattern', 'T16', 38, 16))),
        ('F1', 'F38', 162, 30, 0, ()),
        ('F2', 'F39', 150, 218, -90, ()),
        ('F3', 'F40', 180, 93, 0, ()),
        ('Stock', 'D37', 208, 336, 0, ()),
    ),
    "BLD_D5_014_Sp_02": (
        ('F0', 'F43', 200, -51, -90, (('Votive', 'D43', -42, 14), ('OfferingBowl', 'C15', 40, 16), ('Script', 'B15', 42, -18), ('Cup', 'C17', -44, -20))),
        ('F1', 'F44', 168, 231, 90, ()),
        ('F2', 'F45', 150, -227, -90, ()),
        ('F5', 'F48', 219, 270, -90, ()),
        ('Stock', 'D43', 209, 70, 0, ()),
    ),
    "BLD_D5_015_Sp_01": (
        ('F0', 'F31', 360, -52, -90, (('TailorKit', 'D2', 36, 14), ('LinenRoll', 'T21', -40, 14), ('Thread', 'P15', 44, -20), ('Cup', 'C1', -44, -20))),
        ('F1', 'F32', 287, -52, 90, ()),
        ('F2', 'F33', 283, 229, -90, ()),
        ('F5', 'F12', 379, 247, -90, ()),
        ('Stock', 'D31', 369, 98, 0, ()),
    ),
    "BLD_D5_015_Sp_02": (
        ('F0', 'F19', 321, 325, 0, (('TaxBook', 'B12', -42, 16), ('TallySet', 'D29', 40, -16), ('Lamp', 'D1', 44, 18), ('Cup', 'C3', -42, -20))),
        ('F1', 'F20', 321, 253, 180, ()),
        ('F3', 'F22', 376, -22, -90, ()),
        ('F4', 'F23', 275, -47, -90, ()),
        ('Stock', 'D24', 364, 72, 0, ()),
    ),
    "BLD_D5_016_Sp_01": (
        ('F0', 'F31', 351, 267, 0, (('WeaveTools', 'D8', 36, 14), ('HerbBundle', 'M12', -42, 14), ('Ledger', 'B10', 42, -20), ('Cup', 'C5', -44, -20))),
        ('F1', 'F32', 351, 194, 180, ()),
        ('F3', 'F34', 406, -18, -90, ()),
        ('F4', 'F35', 305, -38, -90, ()),
        ('Stock', 'D31', 394, 106, 0, ()),
    ),
    "BLD_D5_016_Sp_02": (
        ('F0', 'F37', 307, 6, -90, (('Records', 'B15', -42, 16), ('SealBox', 'D30', 40, -18), ('Lamp', 'D1', 44, 18), ('Cup', 'C2', -44, -20))),
        ('F1', 'F38', 229, 6, 0, ()),
        ('F3', 'F40', 351, 270, 0, ()),
        ('F5', 'F42', 409, 11, -90, ()),
        ('Stock', 'D42', 398, 209, 0, ()),
    ),
    "BLD_D5_032_Sp_01": (
        ('F0', 'F43', 151, 289, -90, (('Censer', 'D43', -42, 14), ('Sutra', 'B14', 42, -18), ('TeaCup', 'C9', 44, 18), ('Bowl', 'C15', -42, -20))),
        ('F1', 'F44', 151, 178, 0, ()),
        ('F3', 'F46', 206, -21, -90, ()),
        ('F4', 'F47', 125, -44, -90, ()),
        ('Stock', 'D43', 194, 122, 0, ()),
    ),
    "BLD_D5_032_Sp_02": (
        ('F0', 'F1', 142, 9, -90, (('TeaSet', 'D17', 40, 14), ('CupA', 'C1', 42, -20), ('Scroll', 'B4', -42, 14), ('CupB', 'C9', -42, -20))),
        ('F1', 'F14', 142, -98, 0, ()),
        ('F3', 'F16', 168, 312, 0, ()),
        ('F5', 'F18', 209, 13, -90, ()),
        ('Stock', 'D14', 198, 215, 0, ()),
    ),
    "BLD_D5_033_Sp_01": (
        ('F0', 'F43', 307, 49, -90, (('Votive', 'D43', -42, 14), ('OfferingBowl', 'C15', 40, 16), ('Script', 'B15', 42, -18), ('Cup', 'C17', -44, -20))),
        ('F1', 'F44', 229, 49, 0, ()),
        ('F3', 'F46', 351, 270, 0, ()),
        ('F5', 'F48', 409, 30, -90, ()),
        ('Stock', 'D43', 398, 165, 0, ()),
    ),
    "BLD_D5_033_Sp_02": (
        ('F0', 'F19', 352, -68, 180, (('ScrollCase', 'D23', -40, 14), ('FolioA', 'B15', 42, -18), ('FolioB', 'B14', 42, 18), ('Cup', 'C1', -46, -20))),
        ('F1', 'F20', 352, -140, 0, ()),
        ('F2', 'F21', 315, 243, 0, ()),
        ('F3', 'F22', 371, 57, 0, ()),
        ('Stock', 'D20', 190, 283, 0, ()),
    ),
    "BLD_D5_034_Sp_01": (
        ('F0', 'F43', 332, -85, 180, (('Censer', 'D43', -42, 14), ('Sutra', 'B14', 42, -18), ('TeaCup', 'C9', 44, 18), ('Bowl', 'C15', -42, -20))),
        ('F1', 'F44', 332, -159, 0, ()),
        ('F2', 'F45', 295, 229, -90, ()),
        ('F3', 'F46', 383, 209, -90, ()),
        ('Stock', 'D43', 378, 353, 0, ()),
    ),
    "BLD_D5_034_Sp_02": (
        ('F0', 'F25', 370, -53, -90, (('Tally', 'D29', 40, 14), ('SampleBolt', 'T12', -40, 14), ('Abacus', 'D30', 40, -18), ('Cup', 'C1', -44, -20))),
        ('F1', 'F26', 297, -53, 90, ()),
        ('F2', 'F27', 293, 290, -90, ()),
        ('F5', 'F30', 389, 268, -90, ()),
        ('Stock', 'D25', 379, 70, 0, ()),
    ),
    "BLD_D5_035_Sp_01": (
        ('F0', 'F1', 200, -51, -90, (('OilLamp', 'D1', -48, 16), ('CombBox', 'D2', 34, 14), ('TeaCup', 'C1', 46, -20), ('Book', 'B11', -42, -20))),
        ('F1', 'F2', 131, -51, 90, ()),
        ('F2', 'F3', 148, 223, -90, ()),
        ('F5', 'F6', 219, 241, -90, ()),
        ('Stock', 'D2', 209, 95, 0, ()),
    ),
    "BLD_D5_035_Sp_02": (
        ('F0', 'F7', 161, 302, -90, (('Cleaver', 'D7', -46, 16), ('Board', 'D8', 34, 14), ('Dish', 'E2', -36, -20), ('Bowl', 'C2', 42, -20))),
        ('F1', 'F8', 156, 55, 0, ()),
        ('F3', 'F10', 216, -22, -90, ()),
        ('F4', 'F11', 123, -46, -90, ()),
        ('Stock', 'D7', 204, 71, 0, ()),
    ),
    "BLD_D5_036_Sp_01": (
        ('F0', 'F1', 321, 325, 0, (('NightLamp', 'D1', -48, 16), ('Scroll', 'B14', -42, -20), ('Sash', 'T8', 36, 14), ('Cup', 'C3', 42, -20))),
        ('F1', 'F2', 321, 254, 180, ()),
        ('F2', 'F3', 356, -26, -90, ()),
        ('F4', 'F5', 275, -47, -90, ()),
        ('Stock', 'D2', 364, 129, 0, ()),
    ),
    "BLD_D5_036_Sp_02": (
        ('F0', 'F1', 277, 9, -90, (('LampTray', 'D1', -46, 16), ('TeaPot', 'D17', 40, 14), ('Folio', 'B7', -42, -20), ('Cup', 'C3', 40, -20))),
        ('F1', 'F14', 203, 9, 0, ()),
        ('F3', 'F16', 321, 329, 0, ()),
        ('F5', 'F18', 379, 13, -90, ()),
        ('Stock', 'D14', 368, 215, 0, ()),
    ),
    "BLD_D5_037_Sp_01": (
        ('F0', 'F1', 217, 54, -90, (('Lamp', 'D1', -48, 16), ('Notes', 'B4', -42, -20), ('Cup', 'C9', 46, -20), ('Scarf', 'T4', 36, 14))),
        ('F1', 'F2', 144, 54, 0, ()),
        ('F2', 'F3', 304, 23, -90, ()),
        ('F5', 'F6', 261, 292, 0, ()),
        ('Stock', 'D2', 308, 181, 0, ()),
    ),
    "BLD_D5_037_Sp_02": (
        ('F0', 'F19', 262, -75, 180, (('InkTray', 'D29', -40, 14), ('PoetryBook', 'B11', 42, -18), ('BrushCup', 'C10', 42, 18), ('Lamp', 'D1', -46, -18))),
        ('F1', 'F20', 262, -147, 0, ()),
        ('F2', 'F21', 225, 243, 0, ()),
        ('F3', 'F22', 281, 57, 0, ()),
        ('Stock', 'D20', 308, 309, 0, ()),
    ),
    "BLD_D5_037_Sp_03": (
        ('F0', 'F1', 300, -47, -90, (('Lamp', 'D1', -48, 16), ('TeaSet', 'D17', 40, 14), ('TravelNotes', 'B6', -42, -20), ('Cup', 'C2', 42, -20))),
        ('F1', 'F2', 229, -47, 90, ()),
        ('F2', 'F3', 223, 205, -90, ()),
        ('F5', 'F6', 319, 222, -90, ()),
        ('Stock', 'D6', 309, 88, 0, ()),
    ),
    "BLD_D5_038_Sp_01": (
        ('F0', 'F1', 332, -88, 180, (('OilLamp', 'D1', -48, 16), ('CombBox', 'D2', 34, 14), ('TeaCup', 'C1', 46, -20), ('Book', 'B11', -42, -20))),
        ('F1', 'F2', 332, -17, 0, ()),
        ('F2', 'F3', 295, 178, -90, ()),
        ('F3', 'F4', 383, 162, -90, ()),
        ('Stock', 'D2', 378, 274, 0, ()),
    ),
    "BLD_D5_038_Sp_02": (
        ('F0', 'F25', 370, -41, -90, (('Kettle', 'D13', -46, 14), ('ScaleBox', 'D28', 34, 16), ('Ledger', 'B4', -42, -20), ('Cup', 'C9', 44, -20))),
        ('F1', 'F26', 297, -41, 90, ()),
        ('F2', 'F27', 293, 243, 0, ()),
        ('F5', 'F30', 346, 66, 0, ()),
        ('Stock', 'D25', 309, 32, 0, ()),
    ),
    "BLD_D5_039_Sp_01": (
        ('F0', 'F7', 200, -51, -90, (('Steamer', 'E10', -44, 16), ('PrepBoard', 'D8', 34, 14), ('SpiceCup', 'C12', 42, -20), ('Bowl', 'C5', -42, -20))),
        ('F1', 'F8', 131, -51, 90, ()),
        ('F2', 'F9', 148, 223, -90, ()),
        ('F5', 'F12', 219, 241, -90, ()),
        ('Stock', 'D7', 209, 95, 0, ()),
    ),
    "BLD_D5_039_Sp_02": (
        ('F0', 'F1', 161, 303, -90, (('OilLamp', 'D1', -48, 16), ('Tray', 'D17', 40, 14), ('Sash', 'T12', -40, -20), ('Cup', 'C6', 42, -20))),
        ('F1', 'F2', -133, 303, 0, ()),
        ('F2', 'F3', 196, -25, -90, ()),
        ('F4', 'F5', 123, -46, -90, ()),
        ('Stock', 'D6', 204, 207, 0, ()),
    ),
    "BLD_D5_040_Sp_01": (
        ('F0', 'F7', 181, 188, 0, (('Kettle', 'D13', -46, 14), ('CutBoard', 'D8', 34, 14), ('Jar', 'C15', 42, -20), ('Snack', 'E6', -38, -20))),
        ('F1', 'F8', 181, 117, 180, ()),
        ('F3', 'F10', 236, 18, -90, ()),
        ('F4', 'F11', 135, 10, -90, ()),
        ('Stock', 'D7', 231, 98, 0, ()),
    ),
    "BLD_D5_041_Sp_01": (
        ('F0', 'F7', 307, 49, -90, (('Cleaver', 'D7', -46, 16), ('Board', 'D8', 34, 14), ('Dish', 'E2', -36, -20), ('Bowl', 'C2', 42, -20))),
        ('F1', 'F8', 233, 49, 0, ()),
        ('F3', 'F10', 351, 270, 0, ()),
        ('F5', 'F12', 409, 30, -90, ()),
        ('Stock', 'D7', 398, 165, 0, ()),
    ),
    "BLD_D5_041_Sp_02": (
        ('F0', 'F19', 352, -68, 180, (('ScrollBox', 'D23', -40, 14), ('Ledger', 'B12', 42, 18), ('TeaCup', 'C9', 44, -20), ('SealBox', 'D30', -40, -18))),
        ('F1', 'F20', 352, -140, 0, ()),
        ('F2', 'F21', 315, 243, 0, ()),
        ('F3', 'F22', 371, 57, 0, ()),
        ('Stock', 'D20', 190, 283, 0, ()),
    ),
    "BLD_D5_042_Sp_01": (
        ('F0', 'F7', 242, -31, 180, (('Steamer', 'E10', -44, 16), ('PrepBoard', 'D8', 34, 14), ('SpiceCup', 'C12', 42, -20), ('Bowl', 'C5', -42, -20))),
        ('F1', 'F8', 242, 40, 0, ()),
        ('F2', 'F9', 205, 178, -90, ()),
        ('F3', 'F10', 293, 162, -90, ()),
        ('Stock', 'D7', 288, 274, 0, ()),
    ),
    "BLD_D5_042_Sp_02": (
        ('F0', 'F25', 280, -13, -90, (('TeaSet', 'D17', 40, 14), ('SilkSample', 'T4', -40, 14), ('Account', 'B7', 42, -20), ('Cup', 'C6', -42, -20))),
        ('F1', 'F26', 169, -13, 90, ()),
        ('F2', 'F27', 203, 243, 0, ()),
        ('F5', 'F30', 219, 12, -90, ()),
        ('Stock', 'D25', 181, 70, 0, ()),
    ),
    "BLD_D5_043_Sp_01": (
        ('F0', 'F1', 190, -49, -90, (('IncenseTray', 'D43', -44, 14), ('TeaSet', 'D17', 40, 14), ('Snack', 'E7', -42, -20), ('Cup', 'C2', 42, -20))),
        ('F1', 'F14', 190, -156, 90, ()),
        ('F2', 'F15', 149, 217, -90, ()),
        ('F5', 'F18', 215, 234, -90, ()),
        ('Stock', 'D14', 199, 92, 0, ()),
    ),
    "BLD_D5_043_Sp_02": (
        ('F0', 'F1', 151, 293, -90, (('Lamp', 'D1', -48, 16), ('TeaSet', 'D17', 40, 14), ('TravelNotes', 'B6', -42, -20), ('Cup', 'C2', 42, -20))),
        ('F1', 'F2', -133, 293, 0, ()),
        ('F2', 'F3', 186, -25, -90, ()),
        ('F4', 'F5', 123, -177, -90, ()),
        ('Stock', 'D6', 194, 205, 0, ()),
    ),
    "BLD_D5_044_Sp_01": (
        ('F0', 'F1', 181, 188, 0, (('NeedleBox', 'D2', -38, 16), ('TeaTray', 'D17', 40, 14), ('Cloth', 'T4', -40, -22), ('Cup', 'C4', 42, -20))),
        ('F1', 'F14', 181, 116, 180, ()),
        ('F3', 'F16', 236, 18, -90, ()),
        ('F4', 'F17', 135, 11, -90, ()),
        ('Stock', 'D14', 234, 115, -90, ()),
    ),
    "BLD_D5_045_Sp_01": (
        ('F0', 'F1', 287, 61, -90, (('TeaSet', 'D17', 40, 14), ('CupA', 'C1', 42, -20), ('Scroll', 'B4', -42, 14), ('CupB', 'C9', -42, -20))),
        ('F1', 'F14', 213, 61, 0, ()),
        ('F3', 'F16', 331, 337, 0, ()),
        ('F5', 'F18', 389, 37, -90, ()),
        ('Stock', 'D14', 378, 207, 0, ()),
    ),
    "BLD_D5_045_Sp_02": (
        ('F0', 'F19', 332, -85, 180, (('ScrollCase', 'D23', -40, 14), ('FolioA', 'B15', 42, -18), ('FolioB', 'B14', 42, 18), ('Cup', 'C1', -46, -20))),
        ('F1', 'F20', 332, -157, 0, ()),
        ('F2', 'F21', 295, 290, -90, ()),
        ('F3', 'F22', 383, 263, -90, ()),
        ('Stock', 'D20', 378, 353, 0, ()),
    ),
    "BLD_D5_046_Sp_01": (
        ('F0', 'F1', 242, -31, 180, (('LampTray', 'D1', -46, 16), ('TeaPot', 'D17', 40, 14), ('Folio', 'B7', -42, -20), ('Cup', 'C3', 40, -20))),
        ('F1', 'F14', 242, 41, 0, ()),
        ('F2', 'F15', 205, 178, -90, ()),
        ('F3', 'F16', 293, 162, -90, ()),
        ('Stock', 'D14', 288, 274, 0, ()),
    ),
    "BLD_D5_046_Sp_02": (
        ('F0', 'F25', 280, -13, -90, (('Tally', 'D29', 40, 14), ('SampleBolt', 'T12', -40, 14), ('Abacus', 'D30', 40, -18), ('Cup', 'C1', -44, -20))),
        ('F1', 'F26', 169, -13, 90, ()),
        ('F2', 'F27', 203, 243, 0, ()),
        ('F5', 'F30', 219, 12, -90, ()),
        ('Stock', 'D25', 181, 70, 0, ()),
    ),
    "BLD_D5_063_Sp_01": (
        ('F0', 'F37', 190, -49, -90, (('Steamer', 'E6', -42, 16), ('TeaTray', 'D17', 40, 14), ('CupA', 'C3', 40, -20), ('BowlB', 'C2', -42, -18))),
        ('F1', 'F8', 190, 63, 90, ()),
        ('F2', 'F9', 148, 217, -90, ()),
        ('F5', 'F12', 213, 234, -90, ()),
        ('Stock', 'D8', 131, 92, 0, ()),
    ),
    "BLD_D5_063_Sp_02": (
        ('F0', 'F31', 151, 290, -90, (('TailorKit', 'D2', 36, 14), ('LinenRoll', 'T8', -40, 14), ('Thread', 'P15', 44, -20), ('Cup', 'C1', -44, -20))),
        ('F1', 'F32', 143, 54, 0, ()),
        ('F3', 'F34', 206, -21, -90, ()),
        ('F4', 'F35', 124, -44, -90, ()),
        ('Stock', 'D31', 197, 70, 0, ()),
    ),
    "BLD_D5_064_Sp_01": (
        ('F0', 'F37', 351, 267, 0, (('NoodleBowl', 'C6', -42, -18), ('Kettle', 'D13', 42, 14), ('Snack', 'M1', 40, -20), ('Cup', 'C9', -42, 18))),
        ('F1', 'F8', 351, 194, 180, ()),
        ('F3', 'F10', 406, -18, -90, ()),
        ('F4', 'F11', 305, -38, -90, ()),
        ('Stock', 'D8', 394, 106, 0, ()),
    ),
    "BLD_D5_064_Sp_02": (
        ('F0', 'F19', 307, 7, -90, (('Tally', 'D29', 40, 14), ('Ledger', 'B6', -42, 16), ('Abacus', 'D30', 40, -18), ('Cup', 'C5', -44, -20))),
        ('F1', 'F20', 232, 7, 0, ()),
        ('F3', 'F22', 351, 270, 0, ()),
        ('F5', 'F24', 409, 12, -90, ()),
        ('Stock', 'D24', 398, 208, 0, ()),
    ),
    "BLD_D5_065_Sp_01": (
        ('F0', 'F37', 144, 30, -90, (('BrothSet', 'D17', 40, 14), ('BunPlate', 'M3', -42, -18), ('CupA', 'C4', -42, 18), ('Dish', 'E7', 40, -20))),
        ('F1', 'F8', 144, 137, 0, ()),
        ('F3', 'F10', 181, 194, 0, ()),
        ('F5', 'F12', 239, 21, -90, ()),
        ('Stock', 'D8', 228, 119, 0, ()),
    ),
    "BLD_D5_066_Sp_01": (
        ('F0', 'F37', 162, -81, -90, (('TeaPot', 'D17', 40, 14), ('BowlA', 'C5', -42, -18), ('Dish', 'E2', -40, 14), ('Cup', 'C1', 40, -20))),
        ('F1', 'F8', 162, 28, 0, ()),
        ('F2', 'F9', 148, 218, -90, ()),
        ('F3', 'F10', 222, 199, -90, ()),
        ('Stock', 'D8', 208, 336, 0, ()),
    ),
    "BLD_D5_066_Sp_02": (
        ('F0', 'F31', 200, -51, -90, (('LoomTools', 'D2', 36, 14), ('Skein', 'P11', -42, 16), ('Ledger', 'B4', -42, -20), ('Cup', 'C4', 44, -20))),
        ('F1', 'F32', 170, 230, 90, ()),
        ('F2', 'F33', 149, -225, -90, ()),
        ('F5', 'F12', 219, 267, -90, ()),
        ('Stock', 'D32', 209, 65, 0, ()),
    ),
    "BLD_D5_067_Sp_01": (
        ('F0', 'F25', 280, 6, -90, (('Scales', 'D28', 34, 16), ('ClothPack', 'T4', -40, 14), ('Ledger', 'B6', 42, -20), ('Cup', 'C1', -44, -20))),
        ('F1', 'F26', 207, 6, 90, ()),
        ('F2', 'F27', 203, 182, -90, ()),
        ('F3', 'F28', 299, 196, -90, ()),
        ('Stock', 'D31', 289, 99, 0, ()),
    ),
    "BLD_D5_067_Sp_02": (
        ('F0', 'F31', 241, 267, 0, (('WeaveTools', 'D8', 36, 14), ('HerbBundle', 'M12', -42, 14), ('Ledger', 'B10', 42, -20), ('Cup', 'C5', -44, -20))),
        ('F1', 'F32', 132, 267, 90, ()),
        ('F3', 'F34', 296, -18, -90, ()),
        ('F4', 'F35', 195, -30, -90, ()),
        ('Stock', 'D31', 284, 70, 0, ()),
    ),
    "BLD_D5_068_Sp_01": (
        ('F0', 'F25', 261, 292, 0, (('TallySet', 'D29', 40, 14), ('RootPack', 'M8', -42, 14), ('Abacus', 'D30', 40, -18), ('Cup', 'C4', -44, -20))),
        ('F1', 'F26', 261, 219, 180, ()),
        ('F3', 'F28', 316, -20, -90, ()),
        ('F4', 'F29', 215, -42, -90, ()),
        ('Stock', 'D31', 304, 116, 0, ()),
    ),
    "BLD_D5_068_Sp_02": (
        ('F0', 'F19', 217, 7, -90, (('Account', 'B9', -42, 16), ('SealTray', 'D30', 40, -18), ('Scroll', 'B7', 42, 18), ('Cup', 'C1', -44, -20))),
        ('F1', 'F20', 142, 7, 0, ()),
        ('F3', 'F22', 261, 295, 0, ()),
        ('F5', 'F24', 319, 12, -90, ()),
        ('Stock', 'D24', 308, 208, 0, ()),
    ),
    "BLD_D5_068_Sp_03": (
        ('F0', 'F1', 262, -75, 180, (('NightLamp', 'D1', -48, 16), ('Scroll', 'B14', -42, -20), ('Sash', 'T8', 36, 14), ('Cup', 'C3', 42, -20))),
        ('F1', 'F2', 262, -146, 0, ()),
        ('F2', 'F3', 225, 201, -90, ()),
        ('F3', 'F4', 313, 183, -90, ()),
        ('Stock', 'D2', 308, 309, 0, ()),
    ),
    "BLD_D5_069_Sp_01": (
        ('F0', 'F25', 287, 48, -90, (('Measures', 'D8', 36, 14), ('HerbSack', 'M10', -42, 14), ('Tally', 'D30', 40, -18), ('Cup', 'C2', -44, -20))),
        ('F1', 'F26', 211, 48, 0, ()),
        ('F3', 'F28', 331, 261, 0, ()),
        ('F5', 'F30', 389, 29, -90, ()),
        ('Stock', 'D31', 378, 160, 0, ()),
    ),
    "BLD_D5_069_Sp_02": (
        ('F0', 'F37', 332, -66, 180, (('ScrollCase', 'D23', -40, 14), ('FolioA', 'B14', 42, -18), ('Tally', 'D29', 40, 16), ('Cup', 'C4', -44, -20))),
        ('F1', 'F38', 332, -140, 0, ()),
        ('F2', 'F39', 295, 244, 0, ()),
        ('F3', 'F40', 350, 56, 0, ()),
        ('Stock', 'D42', 405, 274, -90, ()),
    ),
    "BLD_D5_070_Sp_01": (
        ('F0', 'F25', 322, -83, 180, (('Scales', 'D28', 34, 16), ('ClothPack', 'T4', -40, 14), ('Ledger', 'B6', 42, -20), ('Cup', 'C1', -44, -20))),
        ('F1', 'F26', 322, -156, 0, ()),
        ('F2', 'F27', 285, 224, -90, ()),
        ('F3', 'F28', 373, 204, -90, ()),
        ('Stock', 'D31', 368, 344, 0, ()),
    ),
    "BLD_D5_070_Sp_02": (
        ('F0', 'F31', 360, -34, -90, (('GlazeKit', 'D14', 36, 14), ('Bowl', 'C24', -42, 16), ('Thread', 'P3', 44, -20), ('Cup', 'C2', -42, -20))),
        ('F1', 'F32', 287, -34, 90, ()),
        ('F2', 'F33', 283, 291, -90, ()),
        ('F5', 'F12', 379, 267, -90, ()),
        ('Stock', 'D32', 369, 65, 0, ()),
    ),
    "BLD_D5_071_Sp_01": (
        ('F0', 'F31', 190, -49, -90, (('Mortar', 'D28', 34, 16), ('Herbs', 'M14', -42, 14), ('Bottle', 'C12', 44, -20), ('Cup', 'C3', -42, -20))),
        ('F1', 'F32', 190, 64, 90, ()),
        ('F2', 'F33', 149, 217, -90, ()),
        ('F5', 'F12', 215, 234, -90, ()),
        ('Stock', 'D32', 217, 130, -90, ()),
    ),
    "BLD_D5_071_Sp_02": (
        ('F0', 'F31', 151, 290, -90, (('TailorKit', 'D2', 36, 14), ('LinenRoll', 'T8', -40, 14), ('Thread', 'P15', 44, -20), ('Cup', 'C1', -44, -20))),
        ('F1', 'F32', 143, 54, 0, ()),
        ('F3', 'F34', 206, -21, -90, ()),
        ('F4', 'F35', 124, -44, -90, ()),
        ('Stock', 'D31', 197, 70, 0, ()),
    ),
    "BLD_D5_072_Sp_01": (
        ('F0', 'F31', 351, 267, 0, (('Tools', 'D8', 36, 14), ('Cloth', 'T6', -36, 12), ('Thread', 'P3', 44, -20), ('Cup', 'C1', -44, -22))),
        ('F1', 'F32', 351, 194, 180, ()),
        ('F3', 'F34', 406, -18, -90, ()),
        ('F4', 'F35', 305, -38, -90, ()),
        ('Stock', 'D32', 394, 106, 0, ()),
    ),
    "BLD_D5_072_Sp_02": (
        ('F0', 'F19', 307, 7, -90, (('TaxBook', 'B12', -42, 16), ('TallySet', 'D29', 40, -16), ('Lamp', 'D1', 44, 18), ('Cup', 'C3', -42, -20))),
        ('F1', 'F20', 232, 7, 0, ()),
        ('F3', 'F22', 351, 270, 0, ()),
        ('F5', 'F24', 409, 12, -90, ()),
        ('Stock', 'D24', 398, 208, 0, ()),
    ),
    "BLD_D5_073_Sp_01": (
        ('F0', 'F31', 157, 37, -90, (('LoomTools', 'D2', 36, 14), ('Skein', 'P11', -42, 16), ('Ledger', 'B4', -42, -20), ('Cup', 'C4', 44, -20))),
        ('F1', 'F32', 234, 125, 0, ()),
        ('F3', 'F34', 201, 202, 0, ()),
        ('F5', 'F12', 259, 22, -90, ()),
        ('Stock', 'D32', 168, 136, 0, ()),
    ),
    "BLD_D5_074_Sp_01": (
        ('F0', 'F31', 262, -75, 180, (('GlazeKit', 'D14', 36, 14), ('Bowl', 'C24', -42, 16), ('Thread', 'P3', 44, -20), ('Cup', 'C2', -42, -20))),
        ('F1', 'F32', 262, -2, 0, ()),
        ('F2', 'F33', 225, 201, -90, ()),
        ('F3', 'F34', 313, 183, -90, ()),
        ('Stock', 'D32', 308, 309, 0, ()),
    ),
    "BLD_D5_074_Sp_02": (
        ('F0', 'F43', 300, -47, -90, (('Censer', 'D43', -42, 14), ('ClanScroll', 'B15', 42, -18), ('VotiveBowl', 'C15', 40, 16), ('Cup', 'C17', -44, -20))),
        ('F1', 'F44', 226, -47, 90, ()),
        ('F2', 'F45', 223, 244, 0, ()),
        ('F5', 'F48', 274, 312, 0, ()),
        ('Stock', 'D44', 309, 64, 0, ()),
    ),
    "BLD_D5_074_Sp_03": (
        ('F0', 'F19', 261, 292, 0, (('InkTray', 'D29', -40, 14), ('PoetryBook', 'B11', 42, -18), ('BrushCup', 'C10', 42, 18), ('Lamp', 'D1', -46, -18))),
        ('F1', 'F20', 261, 220, 180, ()),
        ('F3', 'F22', 316, -20, -90, ()),
        ('F4', 'F23', 215, -42, -90, ()),
        ('Stock', 'D20', 304, 116, 0, ()),
    ),
    "BLD_D5_075_Sp_01": (
        ('F0', 'F37', 390, -43, -90, (('FlourSieve', 'D8', -36, 14), ('Account', 'B9', 42, -18), ('Cloth', 'T4', 38, 16))),
        ('F1', 'F38', 316, -43, 90, ()),
        ('F2', 'F39', 313, 188, -90, ()),
        ('F5', 'F42', 409, 203, -90, ()),
        ('Stock', 'D37', 399, 80, 0, ()),
    ),
    "BLD_D5_075_Sp_02": (
        ('F0', 'F31', 351, 267, 0, (('WeaveTools', 'D8', 36, 14), ('HerbBundle', 'M12', -42, 14), ('Ledger', 'B10', 42, -20), ('Cup', 'C5', -44, -20))),
        ('F1', 'F32', 238, 267, 180, ()),
        ('F3', 'F34', 406, -18, -90, ()),
        ('F4', 'F35', 305, -38, -90, ()),
        ('Stock', 'D31', 394, 70, 0, ()),
    ),
    "BLD_D5_076_Sp_01": (
        ('F0', 'F37', 151, 290, -90, (('Inventory', 'B7', -42, -18), ('SealBox', 'D30', 40, -16), ('TeaCup', 'C9', 44, 18))),
        ('F1', 'F38', 151, 179, 0, ()),
        ('F3', 'F40', 206, -21, -90, ()),
        ('F4', 'F41', 125, -44, -90, ()),
        ('Stock', 'D37', 194, 122, 0, ()),
    ),
    "BLD_D5_076_Sp_02": (
        ('F0', 'F19', 143, 7, -90, (('Tally', 'D29', 40, 14), ('Ledger', 'B6', -42, 16), ('Abacus', 'D30', 40, -18), ('Cup', 'C5', -44, -20))),
        ('F1', 'F20', 143, -101, 0, ()),
        ('F3', 'F22', 169, 312, 0, ()),
        ('F5', 'F24', 209, 12, -90, ()),
        ('Stock', 'D24', 198, 208, 0, ()),
    ),
    "BLD_D5_077_Sp_01": (
        ('F0', 'F37', 277, 60, -90, (('Tally', 'D30', -40, -16), ('DyeBook', 'B12', 42, -18), ('Pattern', 'T16', 38, 16))),
        ('F1', 'F38', 199, 60, 0, ()),
        ('F3', 'F40', 321, 329, 0, ()),
        ('F5', 'F42', 379, 36, -90, ()),
        ('Stock', 'D37', 368, 202, 0, ()),
    ),
    "BLD_D5_077_Sp_02": (
        ('F0', 'F37', 322, -70, 180, (('Records', 'B15', -42, 16), ('SealBox', 'D30', 40, -18), ('Lamp', 'D1', 44, 18), ('Cup', 'C2', -44, -20))),
        ('F1', 'F38', 322, 4, 0, ()),
        ('F2', 'F39', 285, 291, -90, ()),
        ('F3', 'F40', 373, 264, -90, ()),
        ('Stock', 'D42', 368, 347, 0, ()),
    ),
    "BLD_D5_093_Sp_01": (
        ('Counter', 'F29', 182, -151, 0, (('Kettle', 'D13', -40, 0), ('HerbJar', 'C12', 4, 0), ('Poultice', 'M5', 40, -8), ('Cup', 'C3', 40, 8))),
        ('Shelves', 'F10', 168, -101, 0, ()),
        ('F4', 'F17', 266, -114, -90, (('HerbTray', 'D17', -26, 0), ('MortarCup', 'C15', 24, -6), ('RootPack', 'M12', 24, 9))),
        ('F1', 'F8', 206, -41, -90, ()),
        ('WorkBench', 'F1', -246, 63, 90, (('HerbScales', 'D28', 28, 0), ('DriedRoots', 'M14', -36, 10), ('Wear', 'W15', -36, -24))),
    ),
    "BLD_D5_094_Sp_01": (
        ('Counter', 'F29', 182, -240, 0, (('Kettle', 'D13', -38, 0), ('SilkSkein', 'T12', 18, 0))),
        ('Shelves', 'F46', 312, -234, 0, ()),
        ('Return', 'F29', -189, -202, 90, (('Roll', 'T4', 26, 0), ('Tool', 'D2', -24, 0))),
        ('F0', 'F13', 360, -128, -90, (('SwatchTray', 'D17', 36, 12), ('Cup0', 'C1', 36, -20), ('DyeBook', 'B12', -38, 4))),
        ('Stool0', 'F8', 269, -173, -90, ()),
        ('Stool1', 'F8', 269, -109, -90, ()),
        ('WorkBench', 'F1', -171, 5, 90, (('SpoolTools', 'D2', 34, 0), ('DyedCloth', 'T16', -36, 10), ('Wear', 'W19', -36, -24))),
    ),
    "BLD_D5_094_Sp_02": (
        ('F0', 'F19', 332, -66, 180, (('Account', 'B9', -42, 16), ('SealTray', 'D30', 40, -18), ('Scroll', 'B7', 42, 18), ('Cup', 'C1', -44, -20))),
        ('F1', 'F20', 332, -138, 0, ()),
        ('F2', 'F39', 294, 244, 0, ()),
        ('F3', 'F22', 351, 57, 0, ()),
        ('Stock', 'D24', 403, 274, -90, ()),
    ),
    "BLD_D5_095_Sp_01": (
        ('F0', 'F37', 322, -83, 180, (('Steamer', 'E6', -42, 16), ('TeaTray', 'D17', 40, 14), ('CupA', 'C3', 40, -20), ('BowlB', 'C2', -42, -18))),
        ('F1', 'F8', 322, -156, 0, ()),
        ('F2', 'F9', 285, 224, -90, ()),
        ('F3', 'F10', 373, 204, -90, ()),
        ('Stock', 'D8', 368, 344, 0, ()),
    ),
    "BLD_D5_095_Sp_02": (
        ('F0', 'F25', 360, -35, -90, (('TallySet', 'D29', 40, 14), ('RootPack', 'M8', -42, 14), ('Abacus', 'D30', 40, -18), ('Cup', 'C4', -44, -20))),
        ('F1', 'F26', 287, -35, 90, ()),
        ('F2', 'F27', 283, 290, -90, ()),
        ('F3', 'F28', 379, 263, -90, ()),
        ('Stock', 'D31', 369, 70, 0, ()),
    ),
    "BLD_D5_096_Sp_01": (
        ('F0', 'F25', 190, -49, -90, (('Measures', 'D8', 36, 14), ('HerbSack', 'M10', -42, 14), ('Tally', 'D30', 40, -18), ('Cup', 'C2', -44, -20))),
        ('F1', 'F26', 190, 63, 90, ()),
        ('F2', 'F27', 149, 217, -90, ()),
        ('F3', 'F28', 171, 340, 0, ()),
        ('Stock', 'D31', 216, 112, 0, ()),
    ),
    "BLD_D5_096_Sp_02": (
        ('F0', 'F37', 151, 290, -90, (('FlourSieve', 'D8', -36, 14), ('Account', 'B9', 42, -18), ('Cloth', 'T4', 38, 16))),
        ('F1', 'F38', 142, 53, 0, ()),
        ('F3', 'F40', 206, -21, -90, ()),
        ('F4', 'F41', 125, -44, -90, ()),
        ('Stock', 'D37', 197, 70, 0, ()),
    ),
}


# Keep the edges of each working surface free for the existing tools.
# These pairs occupy the gap between the left and right place settings.
_AT_HAND = {
    "Dining": (("E3", 1, -19), ("C13", -1, 13)),
    "Warehouse": (("B4", 0, -19), ("P3", -3, 12)),
    "StorageLoft": (("P5", 0, -18), ("C8", 0, 12)),
    "Workshop": (("P2", -9, -20), ("P11", 17, -23)),
    "DockWorkroom": (("P4", 0, -20), ("C5", -3, 15)),
    "AdminOffice": (("B8", 1, -19), ("C13", -2, 10)),
    "Archive": (("P7", 1, -15), ("C21", 1, 17)),
    "AncestralHall": (("E7", 1, -15), ("C17", -1, 14)),
    "ShrineChamber": (("C10", 2, -16), ("C25", -6, 15)),
    "PrivateStudy": (("B12", 0, -21), ("C5", -6, 12)),
    "Bedroom": (("P9", -4, -15), ("C1", -7, 14)),
    "FamilyLiving": (("E11", 2, -18), ("C8", 0, 12)),
    "Kitchen": (("E15", -3, -16), ("C13", -5, 12)),
    "InnGuestroom": (("P13", 0, -18), ("C17", 0, 11)),
    "MerchantShop": (("P6", 0, -19), ("C5", -6, 13)),
}


def finish_table(space, items, catalog):
    """Dress the household table or the workshop bench in its local frame."""
    import build_shuangjin_interiors as bi

    if int(space["buildingId"][-3:]) > 52:
        return items
    name = "WorkBench" if space["hasOpenFrontCounter"] else "F0"
    table = next(obj for obj in items if obj["id"] == name)
    parent = dict(table, topCm=catalog[table["variant"]]["spanCm"][2])
    setting = _AT_HAND[space["purpose"]]
    if space["hasOpenFrontCounter"]:
        setting = (("B4", 22, -28), ("P3", -6, 12))
    if space["id"] == "BLD_D5_002_Sp_01":
        setting = (("P2", 26, -29), ("C13", -6, 14))
    if space["id"] == "BLD_D5_009_Sp_01":
        setting = (("P2", -9, -20), ("C13", -14, 18))
    for label, (code, x, y) in zip(("LastTask", "Keepsake"), setting, strict=True):
        items.append(bi.on_top(parent, label, bi.model(code), (x, y)))
    return items


def _room_builder(entries: Tuple[Tuple[Any, ...], ...]):
    """Compile explicit (name, code, x, y, yaw, [on_top_specs]) into validated 3-layer items."""
    def _build(space: Dict[str, Any], lot: Dict[str, Any], catalog: Dict[str, Any]) -> List[Dict[str, Any]]:
        import build_shuangjin_interiors as bi

        items: List[Dict[str, Any]] = []
        for entry in entries:
            name, code, x, y, yaw, children = entry
            variant = bi.model(code)
            layer = "Functional" if code.startswith("D") else "Primary"
            parent = bi.item(name, variant, (x, y, 0), yaw, layer)
            parent["topCm"] = catalog[variant]["spanCm"][2]
            items.append(parent)
            for child_name, child_code, dx, dy in children:
                c_layer = "Functional" if child_code.startswith("D") else "Incidental"
                items.append(bi.on_top(parent, child_name, bi.model(child_code), (dx, dy), c_layer))
            parent.pop("topCm", None)
        return finish_table(space, items, catalog)

    return _build


def build_room_specs(layout: Dict[str, Any], bounds_probe: Any = None) -> Dict[str, Any]:
    """Return bespoke three-layer interiors including the V1 foothill cottage."""
    _ = (layout, bounds_probe)
    return {space_id: _room_builder(entries) for space_id, entries in ROOM_RECIPES.items()}


# ---------------------------------------------------------------------------
# 3. Non-Modulo 30-Seconds-Ago Stalls & Outdoor Scenes (Zero Dockyard Leftovers)
# ---------------------------------------------------------------------------


SUBZONE_A_STALL_SPECS: Dict[str, Dict[str, Any]] = {
    "STL_D5_025": {
        "recipe": "NorthCrestHoneyPear S1 G35",
        "pitch": (21820, -26140, 4),
        "ground_bearings": (1994.578, 1995.548),
        "back_stock": "A2",
        "place_settings": {"A2": (("C12", -29, 9, -6), ("M3", -9, -13, 6),
                                  ("C1", 3, 15, 0), ("M9", 28, -3, -8))},
    },
    # North-Crest steaming congee & sesame-cake breakfast cart (steam=True; flat paved terrace)
    "STL_D5_015": {
        "recipe": "NorthCrestBreakfast S15 G35",
        "pitch": (16380, -26620, 180),
        "back_stock": "G31",
        "ground_bearings": (1295.31, 1295.31),
    },
    # North-Crest dried mountain-herb & ginger-root stall (tall canopy h=218; flat upper crest)
    "STL_D5_016": {
        "recipe": "NorthCrestHerbSack S16 G41 G14",
        "pitch": (22180, -26640, 184),
        "back_stock": "A2",
        "place_settings": {
            "A2": (("H4", -22, -14, 5), ("O5", 20, -14, -6), ("C12", 24, 14, 0), ("M1", -22, 14, 4)),
        },
        "ground_bearings": (1995.31, 1995.31, 1995.31),
    },
}

# Re-themed 8 northern dock/customs scenes + 3 new north-crest/upper-north scenes + 11 existing
# SubZone_A scenes with authentic residential crafts & preserved unique catalog variants:
# O18, I13, T10, T21, T24, P10, P12, P14, P15, P16.
SUBZONE_A_SCENE_SPECS: Dict[str, Dict[str, Any]] = {
    "SCN_D5_45": {
        "recipe": "RinseIndigoSashes D19 A6 D20",
        "pitch": (22080, -26840, 4),
        "ground_bearings": (1998.14, 1998.697, 1999.29),
        "place_settings": {"A6": (("T8", -23, 1, -5), ("I10", 18, -12, 9),
                                  ("C8", 32, 12, 0), ("I3", 9, 14, -3))},
    },
    "SCN_D5_46": {
        "recipe": "LowerGatePearTea P13 A9 G9",
        "pitch": (16830, -16260, 275),
        "ground_bearings": (1379.565, 1378.147, 1377.344),
        "place_settings": {"A9": (("C4", -50, 3, 8), ("C9", -28, -8, 0),
                                  ("M7", -6, 6, -8), ("C5", 18, -9, 0),
                                  ("O2", 45, 6, -9))},
    },
    # RE-THEMED (was FreightUnloading) — BLD_D5_002 Lower-Lane Tailor Swatch & Bolt Exchange (keeps P10)
    "SCN_D5_01": {
        "recipe": "SortTailorSwatches P10 A1 G14",
        "place_settings": {
            "A1": (("T2", -34, 0, 0), ("O6", 18, -4, 4), ("C1", 52, 8, 0), ("I7", 52, -8, -4)),
        },
        "ground_bearings": (1298.44, 1298.44, 1298.16),
    },
    # RE-THEMED (was NetRepair) — BLD_D5_003 Three-Story Weaver Indigo-Skein Rinse & Drying
    "SCN_D5_02": {
        "recipe": "RinseWeaverSkeins D11 A2 P11",
        "pitch": (16700, -24750, 86),
        "place_settings": {
            "A2": (("T8", -18, -10, 0), ("C2", 26, -12, 0), ("I7", -22, 16, 4), ("C1", 24, 14, 0)),
        },
        "ground_bearings": (1298.18, 1299.4, 1300.59),
    },
    # Existing BLD_D5_005 — Artisan Cane & Sewing Bench
    "SCN_D5_03": {
        "recipe": "SetOutSewing A1 G12 P13",
        "place_settings": {
            "A1": (("T6", -34, 0, 0), ("I11", 18, -6, -4), ("C4", 48, 4, 0)),
        },
        "ground_bearings": (1312.0, 1312.0, 1312.0),
    },
    # Existing BLD_D5_006 — Tailor Courtyard Morning Tea (keeps P12)
    "SCN_D5_04": {
        "recipe": "SetGardenTea P12 A2 P11",
        "pitch": (16260, -22235, 86),
        "place_settings": {
            "A2": (("C9", -24, -14, 10), ("C3", 18, -14, -4), ("M1", -22, 14, 6), ("C1", 26, 14, 0)),
        },
        "ground_bearings": (1300.12, 1301.406, 1303.373),
    },
    # RE-THEMED (was CustomsInspection) — BLD_D5_032 Elder Tea & Mountain-Herb Sorting (keeps P14, O18)
    "SCN_D5_05": {
        "recipe": "SteepElderTea P14 A2 P13",
        "pitch": (18990, -25555, 93),
        "place_settings": {
            "A2": (("O18", -20, -14, -4), ("H4", 24, -14, 7), ("C11", -22, 14, 0), ("C2", 24, 14, 12)),
        },
        "ground_bearings": (1616.69, 1617.69, 1618.28),
    },
    # Existing BLD_D5_033 — Scholar Courtyard Apron Rinse (keeps P15)
    "SCN_D5_06": {
        "recipe": "RinseGardenAprons D12 P15 A1",
        "place_settings": {
            "A1": (("T12", -36, 0, 0), ("I9", 12, -2, 6), ("C5", 48, 0, 0)),
        },
        "ground_bearings": (1619.19, 1619.53, 1619.92),
    },
    # Existing BLD_D5_034 — Weaver Family Courtyard Offering (keeps P16)
    "SCN_D5_07": {
        "recipe": "FamilyOffering R6 A2 P16",
        "place_settings": {
            "A2": (("C15", -22, -14, 0), ("M6", 20, -14, -5), ("C6", 22, 14, 6), ("O7", -20, 14, 4)),
        },
        "ground_bearings": (1646.0, 1646.0, 1646.0),
    },
    # Existing BLD_D5_035 — Elder Court Loom-Frame Carpentry
    "SCN_D5_08": {
        "recipe": "PatchLoomFrame A5 G18 P13",
        "place_settings": {
            "A5": (("I12", -48, -2, -5), ("T14", 6, 0, 0), ("C1", 56, 2, 0)),
        },
        "ground_bearings": (1674.0, 1674.0, 1674.0),
    },
    # RE-THEMED (was FreightUnloading) — BLD_D5_036 Window-Lattice Mortise Joinery Bench
    "SCN_D5_09": {
        "recipe": "PlaneLatticeJoinery A5 G14 D19",
        "place_settings": {
            "A5": (("I14", -44, -2, 4), ("O8", 2, -4, -6), ("C4", 46, 2, 0)),
        },
        "ground_bearings": (1622.72, 1622.74, 1622.6),
    },
    # RE-THEMED (was NetRepair) — BLD_D5_037 Starched-Linen & Embroidery Airing Frame (keeps T21)
    "SCN_D5_10": {
        "recipe": "AirStarchedLinen D12 A1 P11",
        "place_settings": {
            "A1": (("T21", -34, 0, 0), ("I7", 18, -6, 6), ("C3", 48, 2, 0)),
        },
        "ground_bearings": (1620.26, 1619.58, 1619.62),
    },
    # Existing BLD_D5_038 — Mid-Lane Scroll & Paper Peddler
    "SCN_D5_11": {
        "recipe": "ReceiveScrollSeller G11 P13 G12",
        "pitch": (18820, -22060, 93),
        "ground_bearings": (1617.06, 1617.46, 1616.71),
    },
    # Existing BLD_D5_039 — Mid-Terrace Neighbor Tea Visit
    "SCN_D5_12": {
        "recipe": "VisitElders G14 G35 P11",
        "pitch": (18740, -20900, 273),
        "ground_bearings": (1636.72, 1636.63, 1635.26),
    },
    # RE-THEMED (was CustomsInspection) — BLD_D5_040 Doorstep Ancestral Incense & Altar Cloth (keeps T24)
    "SCN_D5_13": {
        "recipe": "BurnDoorstepIncense R4 A1 P13",
        "place_settings": {
            "A1": (("T24", -44, 0, 0), ("C15", 6, -4, 0), ("M6", 44, 0, 4)),
        },
        "ground_bearings": (1635.84, 1634.72, 1634.38),
    },
    # Existing BLD_D5_041 — Mid-Lane Rinsed Silk Airing
    "SCN_D5_14": {
        "recipe": "HangRinsedCloth D11 D19 A1",
        "place_settings": {
            "A1": (("T8", -40, 0, 0), ("T12", 12, 0, 0), ("C1", 54, -2, 0)),
        },
        "ground_bearings": (1638.99, 1639.29, 1639.31),
    },
    # Existing BLD_D5_042 — Scholar Courtyard Household Altar
    "SCN_D5_15": {
        "recipe": "RenewHomeAltar R8 A2 P11",
        "place_settings": {
            "A2": (("C17", -24, -14, 0), ("M1", 20, -14, 6), ("O5", -22, 14, -4), ("C3", 22, 14, 8)),
        },
        "ground_bearings": (1680.0, 1680.0, 1680.0),
    },
    # Existing BLD_D5_043 — Elder Court Garden-Bench Joinery (keeps I13)
    "SCN_D5_16": {
        "recipe": "RepairGardenBench A2 G18 P13",
        "pitch": (19273, -16917, 265),
        "place_settings": {
            "A2": (("I13", -22, -14, -5), ("I12", 22, -14, 6), ("C2", 24, 14, 0), ("O8", -22, 14, 4)),
        },
        "ground_bearings": (1675.613, 1674.321, 1673.327),
    },
    # RE-THEMED (was FreightUnloading) — BLD_D5_044 Bamboo Basket & Pickle-Crock Peddler
    "SCN_D5_17": {
        "recipe": "PackPickleCrocks A1 G35 G14",
        "place_settings": {
            "A1": (("M8", -42, 0, -4), ("C12", 8, -2, 8), ("O6", 46, 2, -5)),
        },
        "ground_bearings": (1686.11, 1684.69, 1683.79),
    },
    # RE-THEMED (was NetRepair) — BLD_D5_045 Re-Graded Moon-Gate Courtyard Linen & Thread Drying (keeps T10)
    "SCN_D5_18": {
        "recipe": "DryMoonGateLinen D12 A1 P11",
        "pitch": (20020, -16770, 268),
        "place_settings": {
            "A1": (("T10", -34, 0, 0), ("T16", 24, 0, 0), ("C4", 58, -4, 0)),
        },
        "ground_bearings": (1758.825, 1759.37, 1759.5),
    },
    # Existing BLD_D5_046 — Garden-House Well-Water Basin & Potted Herbs (keeps P12)
    "SCN_D5_19": {
        "recipe": "FetchWellWater D19 P12 A2",
        "pitch": (19440, -15500, 265),
        "place_settings": {
            "A2": (("C5", -24, -14, 0), ("T4", 18, -10, 0), ("C2", -22, 14, 12), ("I7", 24, 14, -4)),
        },
        "ground_bearings": (1696.696, 1695.076, 1693.113),
    },
    # NEW (V2) — BLD_D5_093 North-Crest Herb & Poultice Cottage Morning Tea & Root-Steeping (keeps P14, P15)
    "SCN_D5_25": {
        "recipe": "BrewNorthCrestTea P14 A2 P15",
        "place_settings": {
            "A2": (("C11", -22, -14, 0), ("H3", 22, -14, -5), ("M6", -20, 14, 6), ("C3", 22, 14, 8)),
        },
        "ground_bearings": (1295.31, 1295.31, 1295.31),
    },
    # NEW (V3) — BLD_D5_094 North-Crest Silk-Spooling House Dyed-Skein & Bobbin Yard (keeps P16)
    "SCN_D5_26": {
        "recipe": "ReelNorthSilkSkeins D12 D19 P16",
        "pitch": (18380, -26720, 180),
        "ground_bearings": (1436.72, 1436.72, 1436.72),
    },
    # NEW (V10) — BLD_D5_096 Upper-North Calligraphy & Inkstone Courtyard Study Table (keeps O18)
    "SCN_D5_27": {
        "recipe": "GrindUpperInkstone P18 A6 P19",
        "place_settings": {
            "A6": (("O18", -20, -14, -4), ("C10", 22, -12, 8), ("I4", -22, 14, -4), ("C1", 24, 14, 0)),
        },
        "ground_bearings": (1998.73, 1999.21, 2000.05),
    },
}

SUBZONE_A_STOCK_BEARINGS: Dict[str, float] = {
    "STL_D5_025_Stock": 1995.0,
    "STL_D5_015_Stock": 1295.31,
    "STL_D5_016_Stock": 1997.082,
}


def build_stall_and_scene_specs(layout: Dict[str, Any], terrain_probe: Any = None) -> Dict[str, Dict[str, Any]]:
    """Return bespoke non-modulo stall, scene, and measured ground-bearing specs for SubZone_A."""
    _ = (layout, terrain_probe)
    return {
        "stalls": {k: dict(v) for k, v in SUBZONE_A_STALL_SPECS.items()},
        "scenes": {k: dict(v) for k, v in SUBZONE_A_SCENE_SPECS.items()},
        "ground_bearings": dict(SUBZONE_A_STOCK_BEARINGS),
    }


# ---------------------------------------------------------------------------
# 4. SubZone_A Site Items: Lanterns, Breakfast Steam, Incense & Laundry Sway
# ---------------------------------------------------------------------------


# Lot-local offsets measured on the finished street and H16 contact rims.
# The domestic cane frames carry angled fabric drops as stoop blinds.
NORTH_STOOPS = (
    (111, "Blind", "D3", (248, -361.5, -3.603), -6),
    (111, "Bamboo", "P7", (-214, -356, -2.094), 3),
    (111, "Pickles", "G15", (-268, -348, -2.094), 9),
    (1, "Bench", "A5", (-235.5, -358, 8.374), -1),
    (1, "Bamboo", "P5", (183.5, -347, 5.495), -4),
    (4, "Pickles", "G3", (227, -371, 22.523), -6),
    (4, "Bamboo", "P5", (183.5, -357, 22.244), -4),
    (7, "Blind", "D11", (-241, -502, 21.331), 4),
    (9, "Bench", "A5", (-235.5, -528, 9.388), -1),
    (9, "Pickles", "G3", (227, -531, 12.545), -6),
    (11, "Blind", "D3", (248, -343.5, 6.245), -6),
    (13, "Bench", "A5", (-235.5, -438, 4.956), -1),
    (14, "Bamboo", "P5", (183.5, -497, -.345), -4),
    (14, "Pickles", "G3", (227, -511, -.859), -6),
    (16, "Bench", "A5", (-235.5, -448, .198), -1),
    (33, "Blind", "D11", (-241, -452, 10.556), 4),
    (33, "Bench", "A13", (251.5, -448.5, 7.954), -3),
    (35, "Bamboo", "P7", (-207.5, -506, 13.914), 3),
    (35, "Pickles", "G15", (-263, -511.5, 13.658), 9),
    (38, "Bench", "A5", (-235.5, -438, 16.256), -1),
    (40, "Pickles", "G3", (237, -345, 13.882), -6),
    (41, "Bench", "A13", (251.5, -448.5, 16.71), -3),
    (41, "Bamboo", "P7", (-207.5, -446, 14.647), 3),
    (46, "Bench", "A5", (-255.5, -438, -1.237), -1),
)


def dress_stoops(plan, settings):
    from build_shuangjin_scenes import variant

    for number, label, token, offset, turn in settings:
        key = f"BLD_D5_{number:03}"
        if key in plan.rows:
            shell = plan.rows[key]["variant"].removeprefix("SM_")
            place = plan.site_items(5, f"Hutong_{number:03}", key, shell, "Street_D5")
            place(label, variant(token).removeprefix("SM_"), offset, turn)


def build_site_items(plan: Any) -> None:
    """Place SubZone_A lanterns, breakfast/herb steam, incense & laundry sway anchors."""
    dress_stoops(plan, NORTH_STOOPS)
    # (a) CONN_D5_072 (SM_Conn_MasonryRetain_05 on LNK_D5_NorthCrestCross):
    #     standing bottom-pivot Song pedestal lamps (Light_InteriorLamp_04, 26x26 cm) seated flush on
    #     27x27 cm landing newel caps (z = 91.0 cm) + glazed ceramic vessels on approach newel caps.
    if "CONN_D5_072" in plan.rows:
        stair = plan.site_items(5, "NorthCrestStair", "CONN_D5_072", "Conn_MasonryRetain_05", dry=False)
        stair("LampWest", "Light_InteriorLamp_04", (-73, -131, RETAIN05_LANDING_NEWEL_TOP_Z))
        stair("LampEast", "Light_InteriorLamp_04", (121.6, 131, RETAIN05_LANDING_NEWEL_TOP_Z))
        stair("JarWest", "Trace_Ceramic_04", (-352, -135, RETAIN05_WEST_NEWEL_TOP_Z), -14)
        stair("JarEast", "Trace_Ceramic_12", (352, 135, RETAIN05_EAST_NEWEL_TOP_Z), 22)

    # (b) CONN_D5_043 (SM_Conn_MasonryRetain_05 on LNK_D5_MidTerraceHutong):
    #     standing pedestal lamps on landing newels guiding the mid-terrace turn toward CONN_D5_011.
    if "CONN_D5_043" in plan.rows:
        mid_stair = plan.site_items(5, "MidLaneStair", "CONN_D5_043", "Conn_MasonryRetain_05", dry=False)
        mid_stair("LampNorth", "Light_InteriorLamp_04", (-73, 131, RETAIN05_LANDING_NEWEL_TOP_Z))
        mid_stair("LampSouth", "Light_InteriorLamp_01", (121.6, -131, RETAIN05_LANDING_NEWEL_TOP_Z))

    # (c) CONN_D5_071 (frozen read-only SM_Conn_CourtyardWall_05 at North Crest):
    #     grounded standing pedestal lamps flanking the moon-gate threshold (zero floating hangers).
    if "CONN_D5_071" in plan.rows:
        gate = plan.site_items(5, "NorthMoonGate", "CONN_D5_071", "Conn_CourtyardWall_05", dry=False)
        gate("EastLamp", "Light_InteriorLamp_03", (186, -42, 0))
        gate("WestLamp", "Light_InteriorLamp_03", (-186, -42, 0))

    # (d) CONN_D5_073 (frozen read-only SM_Conn_OverheadSpan_05 shifted +110 cm east on LowerHutong):
    #     ensure warm crossing lantern & M15 laundry sway motion tag.
    if "CONN_D5_073" in plan.rows:
        span_row = plan.rows["CONN_D5_073"]
        if isinstance(span_row.get("motionIds"), list) and "M15" not in span_row["motionIds"]:
            span_row["motionIds"].append("M15")
            span_row["sourceId"] = span_row["id"]
        span = plan.site_items(5, "LowerNorthSpan", "CONN_D5_073", "Conn_OverheadSpan_05", dry=False)
        span("WestLamp", "Light_StreetLantern_01", (0, -184, 344))
        span("EastLamp", "Light_StreetLantern_05", (0, 184, 344))

    # (e) New SubZone_A open storefronts (BLD_D5_093 herb cottage & BLD_D5_094 silk-spooling house):
    #     paired warm dry entrance lanterns inside the storefront eaves.
    for prefix, frame_id in (("HerbCrestFront", "BLD_D5_093_Front"), ("SilkCrestFront", "BLD_D5_094_Front")):
        if frame_id in plan.rows:
            variant = plan.rows[frame_id]["variant"].removeprefix("SM_")
            shop = plan.site_items(5, prefix, frame_id, variant, dry=True)
            shop("EastLamp", "Light_StreetLantern_05", (106, 22, 294))
            shop("WestLamp", "Light_StreetLantern_01", (-106, 22, 294))

    # (f) ART-031 environmental motion anchors:
    #     - M11 breakfast/herb steam on STL_D5_015 breakfast cart & BLD_D5_093_Sp_01 herb kettle
    #     - M12 doorstep incense on SCN_D5_13 ancestral altar censer
    #     - M15 laundry sway preserved on CONN_D5_031
    for steam_key in ("STL_D5_015", "BLD_D5_093_Sp_01_Kettle"):
        row = plan.rows.get(steam_key)
        if isinstance(row, dict) and isinstance(row.get("motionIds"), list) and "M11" not in row["motionIds"]:
            row["motionIds"].append("M11")
            row["sourceId"] = row["id"]

    for incense_key in ("SCN_D5_13", "SCN_D5_13_Item_01"):
        row = plan.rows.get(incense_key)
        if isinstance(row, dict) and isinstance(row.get("motionIds"), list) and "M12" not in row["motionIds"]:
            row["motionIds"].append("M12")
            row["sourceId"] = row["id"]

    span31 = plan.rows.get("CONN_D5_031")
    if isinstance(span31, dict) and isinstance(span31.get("motionIds"), list) and "M15" not in span31["motionIds"]:
        span31["motionIds"].append("M15")
        span31["sourceId"] = span31["id"]


# ---------------------------------------------------------------------------
# 5. Locked Full-Neighborhood CPU Cycles Critique Cameras (SubZone_A)
# ---------------------------------------------------------------------------


def get_cycles_cameras() -> Dict[str, Dict[str, Any]]:
    """Return locked Cycles critique cameras for SubZone_A (>= 4 critique rounds)."""
    # PT-30 exact 3A anchor vector: yaw = -53.7283 deg, pitch = +1.6612 deg from [18840, -17270, 1845].
    pt30_eye = (18840.0, -17270.0, 1845.0)
    pt30_dist = 800.0
    yaw_r = math.radians(-53.7283)
    pitch_r = math.radians(1.6612)
    pt30_tgt = (
        round(pt30_eye[0] + pt30_dist * math.cos(pitch_r) * math.cos(yaw_r), 2),
        round(pt30_eye[1] + pt30_dist * math.cos(pitch_r) * math.sin(yaw_r), 2),
        round(pt30_eye[2] + pt30_dist * math.sin(pitch_r), 2),
    )
    return {
        "D5_C1_OverviewNW": {
            "locationCm": (8778.5, -16590.0, 8342.4),
            "targetCm": (19218.5, -6150.0, 2017.4),
            "lensMm": 18 / math.tan(math.radians(34)),
            "role": "baseline_overview",
        },
        "A_CaretakerThreshold": {
            "locationCm": (22816, -26600, 2170),
            "targetCm": (22800, -27100, 2110),
            "lensMm": 26,
            "role": "threshold",
        },
        "C3_SubZone_A_3A": {
            "locationCm": (18840.0, -17270.0, 1845.0),
            "targetCm": (19280.0, -17550.0, 1855.0),
            "lensMm": 23,
            "role": "baseline_overview",
        },
        "C3_SubZone_A_3A_PT30": {
            "locationCm": pt30_eye,
            "targetCm": pt30_tgt,
            "lensMm": 24,
            "role": "pt30_anchor",
        },
        "C7_SubZone_A_North": {
            "locationCm": (18850.0, -26420.0, 1860.0),
            "targetCm": (21200.0, -26450.0, 2120.0),
            "lensMm": 24,
            "role": "baseline_north",
        },
        "A_Approach_LowerNorth": {
            "locationCm": (16520.0, -25080.0, 1475.0),
            "targetCm": (16580.0, -23650.0, 1495.0),
            "lensMm": 28,
            "role": "approach",
        },
        "A_Reverse_NorthCrest": {
            "locationCm": (21920.0, -26420.0, 2175.0),
            "targetCm": (19550.0, -26480.0, 1790.0),
            "lensMm": 24,
            "role": "reverse",
        },
        "A_Detail_Retain05": {
            "locationCm": (18980.0, -17120.0, 1855.0),
            "targetCm": (18620.0, -16900.0, 1740.0),
            "lensMm": 28,
            "role": "detail_2_3m",
        },
        "A_Detail_MoonGate45": {
            "locationCm": (19520.0, -17220.0, 1895.0),
            "targetCm": (20230.0, -16480.0, 1840.0),
            "lensMm": 30,
            "role": "detail_2_3m",
        },
        "A_Threshold_NorthStorefronts": {
            "locationCm": (18050.0, -26420.0, 1595.0),
            "targetCm": (18050.0, -27120.0, 1540.0),
            "lensMm": 28,
            "role": "threshold",
        },
        "D5_A_Plan_SubZoneA": {
            "locationCm": (19050.0, -21800.0, 8200.0),
            "targetCm": (19050.0, -21750.0, 1650.0),
            "lensMm": 24,
            "role": "plan",
        },
        "D5_A_Dusk_1830": {
            "locationCm": (18850.0, -26420.0, 1860.0),
            "targetCm": (21200.0, -26450.0, 2120.0),
            "lensMm": 24,
            "role": "dusk_1830",
            "timeOfDay": "18:30",
        },
        "D5_A_Night_2300": {
            "locationCm": (18840.0, -17270.0, 1845.0),
            "targetCm": (19280.0, -17550.0, 1855.0),
            "lensMm": 24,
            "role": "night_2300",
            "timeOfDay": "23:00",
        },
    }
