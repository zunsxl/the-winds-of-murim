"""D2 Grand Canal Bazaar Square Rim & Timber Footbridge (SJ0214, ARCH-008).

Owns:
- Connective FBXs: SM_Conn_MarketArcade_03.fbx (CONN_D2_021, reused read-only by CONN_D2_067),
  SM_Conn_CivicFocal_02.fbx (CONN_D2_050), SM_Conn_OverheadSpan_13 (nine freestanding shade islands).
- Non-protected stalls (STL_D2_057, 061, 065, 069, 073, 077, 081, 085, 086, 101, 102),
  scenes (SCN_D2_01, 02, 03, 05, 06, 07, 33, 34, 45, 46, 57, 58),
  interiors (BLD_D2_009..015, BLD_D2_088..089),
  and SubZone_A lanterns / steam anchors / Cycles cameras.

Zero-drift preserved (never modified or overridden):
- Protected stalls STL_D2_001..053 (step 4) & their _Stock
- Protected scene SCN_D2_04 & BLD_D2_012 exterior corner
- Frozen FBXs SM_Conn_OverheadSpan_02/08.fbx (CONN_D2_028/034), SM_Port_StoneArch_03.fbx
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Tuple

SUBZONE_ID = "a"
OWNED_CONNECTIVES: Tuple[str, ...] = (
    "SM_Conn_OverheadSpan_13",
    "SM_Conn_MarketArcade_03",
    "SM_Conn_CivicFocal_02",
)
OWNED_LANDMARKS: Tuple[str, ...] = ()

SIDES = (-1, 1)

# Non-protected SubZone_A entity sets (strictly disjoint from protected STL_D2_001..053 step 4 & SCN_D2_04).
SUBZONE_A_STALL_IDS: Tuple[str, ...] = (
    "STL_D2_057",
    "STL_D2_061",
    "STL_D2_065",
    "STL_D2_069",
    "STL_D2_073",
    "STL_D2_077",
    "STL_D2_081",
    "STL_D2_085",
    "STL_D2_086",
    "STL_D2_101",
    "STL_D2_102",
)
SUBZONE_A_SCENE_IDS: Tuple[str, ...] = (
    "SCN_D2_01",
    "SCN_D2_02",
    "SCN_D2_03",
    "SCN_D2_05",
    "SCN_D2_06",
    "SCN_D2_07",
    "SCN_D2_33",
    "SCN_D2_34",
    "SCN_D2_45",
    "SCN_D2_46",
    "SCN_D2_57",
    "SCN_D2_58",
)
SUBZONE_A_BUILDING_IDS: Tuple[str, ...] = (
    "BLD_D2_009",
    "BLD_D2_010",
    "BLD_D2_011",
    "BLD_D2_012",
    "BLD_D2_013",
    "BLD_D2_014",
    "BLD_D2_015",
    "BLD_D2_088",
    "BLD_D2_089",
)


# ---------------------------------------------------------------------------
# 1. Bespoke Song Joinery Connective Mesh Builders
# ---------------------------------------------------------------------------


def _series(start: float, end: float, count: int) -> List[float]:
    return [start + (end - start) * j / count for j in range(count + 1)]


def _align_timber_uvs(m: Any, face_start: int, uv_start: int) -> None:
    """Align TimberWrap V-grain along each face's longest structural axis."""
    wood_idx = m.row["slots"].index("TimberWrap")
    cursor = uv_start
    for f_idx in range(face_start, len(m.faces)):
        ids = m.faces[f_idx]
        n = len(ids)
        if m.indices[f_idx] == wood_idx and n >= 3:
            pts = [m.verts[i] for i in ids]
            normal = (pts[1] - pts[0]).cross(pts[2] - pts[0])
            u_ax, v_ax = ((1, 2), (0, 2), (0, 1))[max(range(3), key=lambda i: abs(normal[i]))]
            du = max(p[u_ax] for p in pts) - min(p[u_ax] for p in pts)
            dv = max(p[v_ax] for p in pts) - min(p[v_ax] for p in pts)
            if du > dv * 1.05:
                for k in range(n):
                    u_val, v_val = m.uvs[cursor + k]
                    m.uvs[cursor + k] = (v_val, u_val)
        cursor += n


def _timber_box(
    m: Any,
    center: Tuple[float, float, float],
    size: Tuple[float, float, float],
    bevel: float = 0.0,
    *,
    solid: bool = False,
    cap: Any = None,
) -> None:
    """Beveled TimberWrap box with UV grain oriented along its structural length."""
    f0, u0 = len(m.faces), len(m.uvs)
    m.box("TimberWrap", center, size, bevel, solid=solid, cap=cap)
    _align_timber_uvs(m, f0, u0)


def _timber_beam(
    m: Any,
    a: Tuple[float, float, float],
    b: Tuple[float, float, float],
    thickness: Any,
    *,
    solid: bool = False,
) -> None:
    """Oriented structural timber beam with UV grain aligned along the beam axis."""
    f0, u0 = len(m.faces), len(m.uvs)
    m.beam("TimberWrap", a, b, thickness, solid=solid)
    _align_timber_uvs(m, f0, u0)


def _peg_pin(
    m: Any,
    mat: Any,
    a: Tuple[float, float, float],
    b: Tuple[float, float, float],
    radius: float = 1.4,
) -> None:
    """Turned wooden or brass mortise-and-tenon drawbore peg."""
    m.tube(mat, [a, b], radius, 8)


def _build_market_arcade_03(m: Any) -> None:
    """Song 3-bay covered Canal-Market timber arcade (SM_Conn_MarketArcade_03).

    Used by CONN_D2_021 (LNK_D2_BazaarWestLoop) and reused read-only by CONN_D2_067
    (LNK_D2_SouthCanalNorthBank). Preserves exact catalog bounds [-420,-260,0]..[420,260,511],
    >= 200 cm clear walk aisle (|y| < 100 cm), >= 360 cm headroom, and 4 slots:
    ConnectiveStoneClamp, WeatheredPlasterClamp, RoofTileWrap, TimberWrap.
    """
    import build_shuangjin_connectives as conn

    wood = conn.WOOD
    plain = conn.PLAIN
    scroll = conn.SCROLL
    bed = conn.BED
    lime = conn.LIME
    coping = conn.COPING

    w, d, _ = m.row["spanCm"]  # 840, 520, 511
    h = m.row["boundsCm"][5]  # 511
    eave = 427.0
    posts = (-336.0, -112.0, 112.0, 336.0)
    col_y = 186.0

    # 1. Stepped coursed limestone foundation curbs (strictly outside |y| < 100 cm).
    # Leave the open middle bay (x in [-86, +86]) stepped down to an 8 cm dressed threshold
    # so pedestrians enter smoothly across the middle bay (< 18 cm step rise, clear 42x192 cm body).
    for s in SIDES:
        cy = s * col_y
        # West & East wing curbs under the four corner/inner column pairs (x in [-373, -86] and [+86, +373])
        for end in SIDES:
            wx = end * 229.5
            m.box(bed, (wx, cy, 5.5), (287.0, 54.0, 11.0), 1.0, solid=True)
            seg = 286.0 / 4.0
            for j in range(4):
                sx = end * (86.5 + (j + 0.5) * seg)
                m.box(plain, (sx, cy, 15.0), (seg - 0.35, 58.0, 8.0), 0.9)
            m.block((wx, cy, 15.0), (286.0, 58.0, 8.0))
        # Open middle-bay flush dressed threshold stone (z = 0..8.0 cm, easy walk-in step)
        m.box(plain, (0.0, cy, 4.0), (171.6, 58.0, 8.0), 0.9, solid=True)
        m.box(plain, (0.0, s * 223.0, 2.5), (176.0, 16.0, 5.0), 0.7, solid=True)

    # 2. Quarter-sawn timber walk deck (z <= 3.8 cm < 5 cm LINT-ART-11 threshold).
    _timber_box(m, (0.0, 0.0, 0.9), (734.0, 316.0, 1.8), 0.2)
    plank_w = 19.4
    scarf_offsets = (-148.0, 52.0, 186.0, -74.0, 118.0)
    for j in range(16):
        py = (j - 7.5) * 19.6
        seam = scarf_offsets[j % len(scarf_offsets)]
        for a_x, b_x in ((-362.0, seam - 0.14), (seam + 0.14, 362.0)):
            _timber_box(m, ((a_x + b_x) / 2.0, py, 2.7), (b_x - a_x, plank_w, 1.8), 0.25)
    for end in SIDES:
        _timber_box(m, (end * 368.0, 0.0, 2.2), (12.0, 322.0, 3.6), 0.45)

    # 3. Eight Song columns on carved stone drum plinths, dougong brackets,
    # housed knee braces (que-ti) with drawbore pegs, and pierced transom lattice.
    col_head = eave - 50.0  # 377.0 (> 360 cm clear headroom)
    for s in SIDES:
        cy = s * col_y
        for px in posts:
            m.box(plain, (px, cy, 24.5), (42.0, 42.0, 13.0), 1.6, solid=True)
            m.box(scroll, (px, cy, 35.5), (36.0, 36.0, 10.0), 1.4)
            m.tube(plain, [(px, cy, z) for z in (40.0, 44.0, 50.0, 54.0)], (17.5, 18.8, 17.8, 15.6), 16)
            m.block((px, cy, 36.0), (42.0, 42.0, 36.0))
            m.tube(
                wood,
                [(px, cy, z) for z in (53.0, 62.0, 210.0, col_head - 20.0, col_head)],
                (14.8, 13.8, 13.2, 12.2, 13.4),
                18,
            )
            m.block((px, cy, (53.0 + col_head) / 2.0), (28.0, 28.0, col_head - 53.0))
            conn.bracket(m, px, cy, eave - 55.0, 0.84)

            for dir_x in SIDES:
                if (px == posts[0] and dir_x < 0) or (px == posts[-1] and dir_x > 0):
                    continue
                bx0 = px + dir_x * 11.0
                bx1 = px + dir_x * 52.0
                _timber_beam(m, (bx0, cy, 326.0), (bx1, cy, 368.0), (9.0, 10.0))
                _timber_box(m, (bx0 + dir_x * 2.5, cy, 325.0), (8.0, 14.0, 14.0), 0.7)
                _peg_pin(m, wood, (bx0 + dir_x * 1.5, cy - 8.5, 325.0), (bx0 + dir_x * 1.5, cy + 8.5, 325.0), 1.4)
                _peg_pin(m, wood, (bx1 - dir_x * 3.0, cy - 8.5, 366.0), (bx1 - dir_x * 3.0, cy + 8.5, 366.0), 1.4)

            _timber_beam(m, (px, cy - s * 11.0, 338.0), (px, cy - s * 52.0, 376.0), (10.0, 9.0))
            _peg_pin(m, wood, (px - 7.5, cy - s * 12.0, 338.0), (px + 7.5, cy - s * 12.0, 338.0), 1.3)

        for bz, bh in ((eave - 56.0, 17.0), (eave - 19.0, 18.0)):
            _timber_box(m, (0.0, cy, bz), (786.0, 17.0, bh), 1.4, solid=True)
        for bx_a, bx_b in zip(posts, posts[1:]):
            for mx in _series(bx_a + 24.0, bx_b - 24.0, 6):
                _timber_box(m, (mx, cy, eave - 37.5), (4.6, 7.0, 26.0), 0.45)
            bay_mid = (bx_a + bx_b) / 2.0
            for j in (-2, -1, 0, 1, 2):
                ux = bay_mid + j * 34.0
                for hand in SIDES:
                    _timber_beam(m, (ux, cy, eave - 27.0), (ux + hand * 16.0, cy, eave - 37.5), (3.4, 5.2))
                    _timber_beam(m, (ux, cy, eave - 48.0), (ux + hand * 16.0, cy, eave - 37.5), (3.4, 5.2))

    # 4. Transverse tie beams, queen-post roof trusses & lime-plaster gable tympana (all z >= 374 cm).
    for px in posts:
        _timber_box(m, (px, 0.0, eave - 43.0), (22.0, 444.0, 19.0), 1.3, solid=True)
        _timber_box(m, (px, 0.0, eave - 27.0), (26.0, 44.0, 13.0), 1.1)
        _timber_box(m, (px, 0.0, (eave - 20.0 + h - 46.0) / 2.0), (16.0, 16.0, h - 46.0 - (eave - 20.0)), 0.9)
        for s in SIDES:
            _timber_beam(m, (px, 0.0, h - 44.0), (px, s * 158.0, eave - 26.0), (12.0, 13.0))
            _timber_box(m, (px, s * 86.0, eave - 8.0), (12.0, 12.0, 46.0), 0.7)

    for end in SIDES:
        gx = end * 338.0
        m.box(lime, (gx, 0.0, 424.0), (10.0, 294.0, 34.0), 0.7)
        m.box(coping, (gx + end * 5.2, 0.0, 408.5), (4.0, 302.0, 6.0), 0.45)
        for gy in (-132.0, -84.0, -38.0, 38.0, 84.0, 132.0):
            _timber_box(m, (gx, gy, 425.0), (14.0, 7.0, 38.0), 0.55)
        _timber_box(m, (gx, 0.0, 443.0), (16.0, 306.0, 9.0), 0.8)
        m.box(lime, (gx, 0.0, 456.0), (9.0, 152.0, 22.0), 0.6)
        for s in SIDES:
            _timber_beam(m, (gx, 0.0, 468.0), (gx, s * 138.0, 442.0), (9.0, 8.0))

    # 5. Asymmetric 3-bay functional market furniture (strictly outside |y| < 100 cm):
    # (a) West bay (x in [-312, -136], y = -170): carved timber merchant display counter (top Z = 99.25 cm).
    cx_w, cy_w = -224.0, -170.0
    _timber_box(m, (cx_w, cy_w, 58.0), (176.0, 64.0, 68.0), 1.0, solid=True)
    _timber_box(m, (cx_w, cy_w, 95.5), (186.0, 74.0, 7.5), 1.2, solid=True)
    for face_s in SIDES:
        fy = cy_w + face_s * 33.0
        _timber_box(m, (cx_w, fy, 29.0), (176.0, 5.5, 9.0), 0.6)
        for ux in (-82.0, -28.0, 28.0, 82.0):
            _timber_box(m, (cx_w + ux, fy, 60.0), (6.0, 5.0, 60.0), 0.6)
        for ux in (-55.0, 0.0, 55.0):
            _timber_box(m, (cx_w + ux, fy, 75.5), (46.0, 3.8, 18.0), 0.55)
            m.tube(wood, [(cx_w + ux, fy, 75.5), (cx_w + ux, fy + face_s * 5.2, 75.5)], (1.8, 3.0), 10)
            for p_idx in (-1, 0, 1):
                _timber_box(m, (cx_w + ux + p_idx * 15.0, fy, 49.0), (13.5, 2.8, 28.0), 0.35)

    # (b) East bay (x in [+136, +312], y = +172): hewn-stone-footed resting bench (seat top Z = 54.6 cm).
    cx_e, cy_e = 224.0, 172.0
    for end in SIDES:
        fx = cx_e + end * 68.0
        m.box(plain, (fx, cy_e, 31.0), (16.0, 38.0, 26.0), 1.2, solid=True)
        m.box(scroll, (fx, cy_e, 44.5), (20.0, 42.0, 6.5), 0.8)
        m.box(plain, (fx, cy_e, 20.5), (22.0, 44.0, 4.5), 0.6)
        _timber_box(m, (fx, cy_e + 19.0, 72.0), (9.0, 7.5, 58.0), 0.7)
    _timber_box(m, (cx_e, cy_e, 34.0), (124.0, 9.0, 9.0), 0.8, solid=True)
    _timber_box(m, (cx_e, cy_e, 45.8), (156.0, 30.0, 4.5), 0.5)
    for plank_s in SIDES:
        _timber_box(m, (cx_e, cy_e + plank_s * 10.5, 51.0), (176.0, 20.2, 7.2), 0.9, solid=True)
        for end in SIDES:
            fx = cx_e + end * 68.0
            _peg_pin(m, wood, (fx, cy_e + plank_s * 11.0, 53.8), (fx, cy_e + plank_s * 11.0, 55.2), 1.3)
    _timber_box(m, (cx_e, cy_e + 19.0, 98.0), (154.0, 7.5, 11.0), 0.85, solid=True)
    _timber_box(m, (cx_e, cy_e + 19.0, 72.0), (144.0, 6.5, 6.0), 0.6)
    for j in range(-5, 6):
        _timber_box(m, (cx_e + j * 12.0, cy_e + 19.0, 84.5), (4.6, 4.6, 20.0), 0.4)

    # (c) Opposing canted split-wood sun blinds over west & east bays (|y| >= 188 cm, z >= 282 cm).
    for side_y, bx, drop_z in ((-1, cx_w, 286.0), (1, cx_e, 294.0)):
        by0 = side_y * 190.0
        by1 = side_y * 234.0
        _timber_box(m, (bx, by0, 352.0), (196.0, 14.0, 12.0), 0.9)
        for end in SIDES:
            ux = bx + end * 72.0
            _timber_box(m, (ux, by0, 330.0), (7.5, 7.0, 34.0), 0.45)
            _timber_beam(m, (ux, by0 + side_y * 4.0, 349.0), (ux, by1, drop_z), (5.5, 5.5))
            _timber_beam(m, (ux, by0 + side_y * 2.0, 308.0), (ux, by1 - side_y * 8.0, drop_z + 11.0), (4.6, 4.6))
        steps = 11
        for j in range(steps):
            t = (j + 0.5) / steps
            ly = by0 + side_y * (10.0 + 34.0 * t)
            lz = 347.0 - (347.0 - drop_z) * t
            _timber_box(m, (bx, ly, lz), (186.0, 2.2, (347.0 - drop_z) / steps - 0.55))
        m.tube(wood, [(bx - 96.0, by1 + side_y * 2.0, drop_z), (bx + 96.0, by1 + side_y * 2.0, drop_z)], 3.6, 10)

    # (d) Paired carved lantern-hanging rails + scroll entry brackets in the open middle bay (z = 342..368, |y| >= 146 cm).
    for s in SIDES:
        ly = s * 156.0
        _timber_box(m, (0.0, ly, 354.0), (76.0, 14.0, 10.0), 0.75)
        for ux in (-28.0, 28.0):
            _timber_box(m, (ux, s * 173.0, 364.0), (8.0, 48.0, 10.0), 0.65)
            _timber_beam(m, (ux, s * 181.0, 330.0), (ux, ly, 353.0), (5.5, 5.5))
        # Carved mid-bay arch-entry lintel apron & stepped scroll pendants flanking open middle bay
        _timber_box(m, (0.0, s * col_y, 364.0), (194.0, 13.0, 7.5), 0.6)
        for end in SIDES:
            _timber_box(m, (end * 78.0, s * col_y, 357.0), (22.0, 11.0, 8.0), 0.6)
            _timber_box(m, (end * 88.0, s * col_y, 349.5), (14.0, 10.0, 7.0), 0.5)
        # Four projecting timber corner rainwater eave-drain lips at x = +/-364, y = +/-206
        for end in SIDES:
            _timber_box(m, (end * 356.0, s * 204.0, eave - 12.0), (30.0, 14.0, 4.5), 0.45)
            for rim_s in SIDES:
                _timber_box(m, (end * 356.0, s * (204.0 + rim_s * 5.8), eave - 8.5), (28.0, 2.4, 4.8), 0.3)

    # 6. Concave Song grey-tile hip-gable roof matching exact catalog bounds [-420,-260,0]..[420,260,511].
    conn.roof(m, w, d, eave, h, hip=0.06)

    m.eye = ((-710, -167, 175), (40, 0, 228))
    m.inside = ((-316, 0, 175), (172, 114, 352))


def _build_civic_focal_02(m: Any) -> None:
    """Song carved timber bazaar notice & tariff pavilion (SM_Conn_CivicFocal_02 / CONN_D2_050).

    Double-sided market proclamation & guild notice stand anchored at the west mouth of
    Grand Canal Bazaar Square. Fits exact catalog bounds [-123,-46,0]..[123,46,285] and
    slots ConnectiveStoneClamp, TimberWrap, JoineryClamp (<= 25,000 tris).
    """
    import build_shuangjin_connectives as conn

    wood = conn.WOOD
    plain = conn.PLAIN
    scroll = conn.SCROLL
    bed = conn.BED
    brass = conn.BRASS

    w, d, h = m.row["spanCm"]  # 246, 92, 285

    # 1. Stepped beveled coursed limestone plinth (z = 0..24 cm) with cloud-scroll dado & corner wheel-guard bolsters.
    m.box(bed, (0.0, 0.0, 5.5), (214.0, 62.0, 11.0), 1.4, solid=True)
    for j in (-1, 0, 1):
        m.box(plain, (j * 68.0, 0.0, 15.0), (67.6, 56.0, 8.0), 1.0)
    m.block((0.0, 0.0, 15.0), (204.0, 56.0, 8.0))
    for s in SIDES:
        m.box(scroll, (0.0, s * 29.2, 14.5), (156.0, 2.2, 6.2), 0.35)
        for end in SIDES:
            # Dressed corner stone wheel-guard bolster protecting plinth & post foot
            m.box(plain, (end * 101.0, s * 22.0, 12.0), (14.0, 16.0, 24.0), 1.4)
            m.box(scroll, (end * 101.0, s * 22.0, 25.5), (12.0, 14.0, 5.0), 0.8)

    # 2. Twin chamfered timber posts seated in carved stone drum shoes & bronze collars.
    post_x = 88.0
    post_top = 248.0
    for s in SIDES:
        px = s * post_x
        m.box(plain, (px, 0.0, 24.0), (34.0, 34.0, 10.0), 1.3, solid=True)
        m.box(scroll, (px, 0.0, 32.5), (29.0, 29.0, 7.0), 1.1)
        m.tube(plain, [(px, 0.0, z) for z in (35.5, 39.5, 43.5)], (14.2, 13.4, 11.4), 16)
        m.box(brass, (px, 0.0, 46.0), (22.0, 22.0, 6.0), 0.6)
        m.tube(wood, [(px, 0.0, z) for z in (48.0, 58.0, 152.0, 232.0, post_top)], (10.6, 9.8, 9.5, 8.9, 9.8), 16)
        m.block((px, 0.0, 148.0), (21.0, 21.0, 200.0))

        _timber_beam(m, (px - s * 8.0, 0.0, 204.0), (px - s * 39.0, 0.0, 234.0), (7.5, 8.0))
        _peg_pin(m, brass, (px - s * 10.0, -6.0, 205.0), (px - s * 10.0, 6.0, 205.0), 1.2)
        _peg_pin(m, brass, (px - s * 36.0, -6.0, 233.0), (px - s * 36.0, 6.0, 233.0), 1.2)
        _timber_box(m, (px, 0.0, 244.0), (20.0, 44.0, 13.0), 1.1)
        for fy in SIDES:
            _timber_beam(m, (px, fy * 8.0, 214.0), (px, fy * 31.0, 242.0), (6.5, 6.5))
            _peg_pin(m, brass, (px - 6.0, fy * 9.0, 215.0), (px + 6.0, fy * 9.0, 215.0), 1.1)

    # 3. Mortised horizontal tie rails & carved Song notice board frame (z = 82..238 cm).
    _timber_box(m, (0.0, 0.0, 236.0), (204.0, 18.0, 13.0), 1.2, solid=True)
    _timber_box(m, (0.0, 0.0, 86.0), (168.0, 15.0, 10.0), 1.0, solid=True)
    _timber_box(m, (0.0, 0.0, 161.0), (164.0, 10.0, 140.0), 0.8, solid=True)
    for sx in (-79.0, 79.0):
        _timber_box(m, (sx, 0.0, 161.0), (9.0, 15.0, 144.0), 0.7)
    for sz in (92.0, 229.0):
        _timber_box(m, (0.0, 0.0, sz), (166.0, 15.0, 9.0), 0.7)
    for fy in SIDES:
        m.box(scroll, (0.0, fy * 9.8, 236.0), (144.0, 2.4, 8.2), 0.4)
        for sx in (-75.0, 75.0):
            for sz in (96.0, 225.0):
                m.box(brass, (sx, fy * 8.0, sz), (11.0, 1.8, 11.0), 0.35)
                _peg_pin(m, brass, (sx, fy * 8.0, sz), (sx, fy * 9.4, sz), 1.1)
    # Carved Song bian-e header signboard plaque tilted slightly outward above front (-Y) proclamation frame
    _timber_box(m, (0.0, -13.2, 236.0), (96.0, 4.2, 16.5), 0.55)
    m.box(plain, (0.0, -15.4, 236.0), (86.0, 1.4, 11.2), 0.25)
    for sx in (-41.0, 41.0):
        for sz in (231.5, 240.5):
            _peg_pin(m, brass, (sx, -14.8, sz), (sx, -16.6, sz), 1.05)

    # 4. Double-sided market proclamations, hung guild notices & bamboo tariff tallies.
    _timber_box(m, (0.0, -8.5, 215.0), (148.0, 4.0, 4.5), 0.4)
    front_boards = (
        (-52.0, 159.0, 31.0, 84.0),
        (-17.0, 162.0, 30.0, 78.0),
        (18.0, 156.0, 31.0, 82.0),
        (53.0, 160.0, 30.0, 74.0),
    )
    # Segmented Song woodblock inscription columns: (top_offset, seg1_len, gap, seg2_len)
    col_strokes_all = (
        ((15.0, 22.0, 5.0, 20.0), (15.0, 16.0, 6.0, 24.0), (15.0, 26.0, 4.0, 14.0), (15.0, 18.0, 5.0, 12.0)),
        ((14.0, 18.0, 5.0, 18.0), (14.0, 24.0, 4.0, 16.0), (14.0, 14.0, 6.0, 20.0), (14.0, 16.0, 5.0, 10.0)),
        ((15.0, 25.0, 5.0, 18.0), (15.0, 15.0, 6.0, 22.0), (15.0, 22.0, 4.0, 16.0), (15.0, 19.0, 5.0, 14.0)),
        ((14.0, 16.0, 5.0, 17.0), (14.0, 20.0, 4.0, 14.0), (14.0, 12.0, 5.0, 18.0), (14.0, 17.0, 5.0, 11.0)),
    )
    for idx, (bx, bz, bw, bh) in enumerate(front_boards):
        _peg_pin(m, brass, (bx, -6.0, 215.0), (bx, -11.8, 215.0), 1.2)
        for cord_s in SIDES:
            m.beam(wood, (bx, -10.8, 215.0), (bx + cord_s * 6.5, -9.2, bz + bh / 2.0 - 2.0), (0.8, 0.8))
        with m.frame((bx, -8.2, bz), 0.0):
            m.box(plain, (0.0, 0.0, 0.0), (bw, 2.6, bh), 0.45)
            _timber_box(m, (0.0, -0.4, bh / 2.0 + 1.2), (bw + 3.2, 3.6, 3.2), 0.4)
            _timber_box(m, (0.0, -0.4, -bh / 2.0 - 1.2), (bw + 3.2, 3.6, 3.2), 0.4)
            # Horizontal title rule & twin brass/stone seal stamps at header and foot
            _timber_box(m, (0.0, -1.45, bh / 2.0 - 10.5), (bw - 5.5, 0.7, 1.1), 0.12)
            m.box(brass, (0.0, -1.6, bh / 2.0 - 5.5), (5.0, 1.0, 5.0), 0.2)
            m.box(brass, (-bw * 0.28, -1.55, -bh / 2.0 + 7.5), (3.8, 0.9, 3.8), 0.18)
            for c_i, (top_off, s1, gap, s2) in enumerate(col_strokes_all[idx]):
                cx = -bw * 0.30 + c_i * (bw * 0.20)
                z_top = bh / 2.0 - top_off
                _timber_box(m, (cx, -1.45, z_top - s1 / 2.0), (1.1, 0.65, s1), 0.1)
                _timber_box(m, (cx, -1.45, z_top - s1 - gap - s2 / 2.0), (1.1, 0.65, s2), 0.1)

    # Sculpted projecting timber lantern bracket arm on west post (-X, -Y) so lantern illuminates without blocking boards
    _timber_box(m, (-101.0, -14.0, 244.0), (24.0, 34.0, 7.5), 0.6)
    _timber_beam(m, (-89.0, -6.0, 218.0), (-106.0, -28.0, 243.0), (5.0, 5.0))
    _peg_pin(m, brass, (-106.0, -29.0, 240.0), (-106.0, -29.0, 235.5), 1.4)

    # Back face (+Y, facing LNK_D2_BazaarWestLoop): 3 hanging wharf-toll boards + 5 bamboo tally slips.
    _timber_box(m, (0.0, 8.5, 215.0), (148.0, 4.0, 4.5), 0.4)
    _timber_box(m, (0.0, 8.5, 134.0), (148.0, 4.0, 4.5), 0.4)
    for bx, bw, bh in ((-46.0, 40.0, 62.0), (0.0, 42.0, 66.0), (46.0, 38.0, 58.0)):
        _peg_pin(m, brass, (bx, 6.0, 215.0), (bx, 11.6, 215.0), 1.2)
        m.box(plain, (bx, 8.0, 174.0), (bw, 2.4, bh), 0.4)
        _timber_box(m, (bx, 8.4, 174.0 + bh / 2.0 + 1.0), (bw + 3.0, 3.4, 3.0), 0.35)
        for row_i, row_inset in enumerate((10.0, 15.0, 9.0, 14.0)):
            _timber_box(m, (bx, 9.4, 192.0 - row_i * 11.5), (bw - row_inset, 0.9, 1.8), 0.15)
    for tx, slip_h in ((-56.0, 28.0), (-28.0, 24.0), (0.0, 31.0), (28.0, 26.0), (56.0, 22.0)):
        _peg_pin(m, brass, (tx, 6.0, 134.0), (tx, 11.2, 134.0), 1.0)
        _timber_box(m, (tx, 8.6, 128.0 - slip_h / 2.0), (11.0, 2.2, slip_h), 0.35)
        m.box(brass, (tx, 9.8, 126.0), (3.4, 0.8, 3.4), 0.15)

    # 5. Cantilevered merchant reading/ledger ledge on housed brackets (-Y bazaar face, z = 82..94 cm).
    for sx in (-52.0, 52.0):
        _timber_beam(m, (sx, -6.0, 56.0), (sx, -29.0, 82.0), (6.0, 6.0))
        _timber_box(m, (sx, -18.5, 81.5), (7.0, 26.0, 6.0), 0.6)
    _timber_box(m, (0.0, -19.5, 86.5), (132.0, 29.0, 5.2), 0.75, solid=True)
    _timber_box(m, (0.0, -32.2, 90.0), (128.0, 2.6, 2.6), 0.3)
    m.tube(wood, [(46.0, -19.0, z) for z in (89.1, 92.0, 102.0, 104.5)], (4.8, 4.2, 4.6, 4.9), 12)
    for dx, dy, bh in ((-1.8, -0.8, 18.0), (0.2, 0.6, 20.5), (2.0, -0.4, 16.5)):
        _timber_beam(m, (46.0 + dx * 0.6, -19.0 + dy * 0.6, 101.0), (46.0 + dx * 2.1, -19.0 + dy * 1.9, 101.0 + bh), (1.1, 1.1))
    m.box(plain, (-22.0, -19.5, 90.1), (36.0, 19.0, 2.0), 0.25)
    m.box(brass, (-10.0, -19.5, 92.0), (3.2, 16.0, 1.8), 0.25)

    # 6. Bracketed Song timber canopy hood reaching exact catalog bounds [-123,-46]..[+123,+46,285].
    _timber_box(m, (0.0, 0.0, 274.0), (234.0, 10.5, 10.5), 0.9)
    for s in SIDES:
        px = s * post_x
        _timber_box(m, (px, 0.0, 259.5), (10.5, 10.5, 23.0), 0.7)
        for fy in SIDES:
            _timber_beam(m, (px, 0.0, 273.5), (px, fy * 39.5, 250.5), (7.0, 6.5))
    for fy in SIDES:
        _timber_box(m, (0.0, fy * 35.0, 251.0), (232.0, 7.5, 7.0), 0.65)
        _timber_beam(m, (0.0, 0.0, 276.0), (0.0, fy * 41.0, 253.5), (w - 6.0, 7.0), solid=True)
        for j in range(-5, 6):
            rx = j * 21.6
            _timber_beam(m, (rx, 0.0, 272.5), (rx, fy * 41.5, 249.5), (4.4, 5.0))
        for j in range(-6, 7):
            sx = j * 18.6
            _timber_beam(m, (sx, fy * 1.5, 278.5), (sx, fy * 43.2, 254.0), (17.6, 2.8))
            m.tube(wood, [(sx + 9.0, fy * 1.5, 279.8), (sx + 9.0, fy * 43.4, 255.4)], 1.45, 8)
            m.tube(wood, [(sx, fy * 41.8, 253.8), (sx, fy * 45.6, 253.8)], 1.9, 8)
        for end in SIDES:
            _timber_beam(m, (end * 119.5, 0.0, 280.0), (end * 119.5, fy * 43.5, 254.5), (4.6, 6.0))

    m.tube(
        wood,
        [(-117.0, 0.0, 282.2), (-105.0, 0.0, 280.4), (0.0, 0.0, 280.4), (105.0, 0.0, 280.4), (117.0, 0.0, 282.2)],
        (3.2, 4.0, 4.0, 4.0, 3.2),
        12,
    )
    for end in SIDES:
        m.tube(
            brass,
            [(end * 118.0, 0.0, 281.5), (end * 121.4, 0.0, 283.6), (end * 122.8, 0.0, 284.6)],
            (2.6, 2.0, 0.9),
            10,
        )

    m.eye = ((w * 0.41, -d / 2 - 265, 175), (0, 0, h * 0.54))
    m.inside = ((-135, 162, 175), (0, 0, h * 0.58))


def _shade_island(m: Any) -> None:
    """Opposing bracketed posts carry the flax rails above the clear bay."""
    from build_shuangjin_connectives import BED, PLAIN, SCROLL, MarketStock, cloth, sample_bag
    from shuangjin_common import SHADE_POSTS

    wood = "TimberWrap"
    # Opposite corners leave both market aisles open. Bury the bed course
    # below the lowest verge and carve the neck above the highest tread.
    for x, y in SHADE_POSTS:
        m.box(BED, (x, y, 4), (32, 32, 56), 1.2, solid=True)
        m.box(SCROLL, (x, y, 36), (28, 28, 8), .6)
        m.box(PLAIN, (x, y, 43), (32, 32, 6), 1)
        _timber_box(m, (x, y, 222), (20, 20, 354), 1)
        m.block((x, y, 215), (20, 20, 366))
        for z in (51, 388):
            _timber_box(m, (x, y, z), (24, 24, 8), .8)
        # Offset the knee from the hanging samples below each rail.
        end = math.copysign(230, x)
        _timber_box(m, (end, 0, 405), (16, 280, 16), 1.2, solid=True)
        _timber_box(m, ((end+x)/2, y, 405), (76, 18, 16), 1.2, solid=True)
        _timber_beam(m, (x, y, 364), (end, 0, 403), (12, 12))
        _timber_beam(m, (x, y, 364), (end, y, 405), (10, 10))
        _peg_pin(m, wood, (x-12, y, 404), (x+12, y, 404), 2)
    for side in SIDES:
        y = side * 71
        _timber_box(m, (0, y, 422), (560, 12, 13), 1.4, solid=True)
        _timber_box(m, (0, y, 414), (541, 9, 4), .7)
        for x in (-260, -98, 0, 92, 260):
            _timber_box(m, (x, y, 427), (24, 20, 9), 1.2)
            _timber_box(m, (x, y, 416), (16, 17, 17), 1)
            _peg_pin(m, wood, (x, y-10, 418), (x, y+10, 418), 2)
            for turn in SIDES:
                _timber_beam(m, (x, y, 410), (x+turn*18, y, 419), (4, 5))
    _timber_box(m, (0, 0, 435), (17, 180, 10), 1.1, solid=True)
    for x in (-260, -98, 92, 260):
        _timber_box(m, (x, 0, 434), (11, 176, 8), 1.2)
        for y in (-71, 71):
            for dx in (-8, 8):
                m.tube(wood, [(x+dx, y-7, 427), (x+dx, y-6, 438),
                              (x+dx, y+6, 438), (x+dx, y+7, 427)], 1.35)

    def panel(left, right, drop, phase, skew):
        # S runs across the street, T between fixed battens. This winding
        # puts the outer face below the +Z return skin of the closed shell.
        def cut(s, t):
            bow = math.sin(math.pi*t)
            pleats = 3*math.cos(18*s+phase) + 1.5*math.sin(32*s+4*t)
            return (left+(right-left)*t + skew*(s-.5),
                    (2*s-1)*(67-6*bow), 429-bow*(drop+pleats-5*(2*s-1)**2))

        cloth(m, cut, phase, False, horizontal=True)
        for edge in (0, 1):
            a, b = cut(0, edge), cut(1, edge)
            m.tube(wood, [a, b], 1.65)
            for x, y, z in (a, b):
                _peg_pin(m, wood, (x, y, z-7), (x, y, z+2), 1.25)

    panel(-253, -110, 28, .15, 9)
    panel(-86, 82, 45, .61, -10)
    panel(105, 251, 33, .36, 13)
    m.block((0, 0, 409), (510, 126, 54))

    def samples(x, y, widths, phase):
        # Two knotted cords hold a display rod. Individual swatches curl
        # freely below the rod and use the unbordered indigo atlas field.
        span = sum(w+5 for w, _ in widths)
        for u in (x-span/2, x+span/2):
            m.tube(wood, [(u, y, 389), (u, y, 402), (u, y, 414)], 1.1)
            for z in (390, 395, 410):
                _peg_pin(m, wood, (u, y, z-1), (u, y, z+1), 2.3)
        _peg_pin(m, wood, (x-span/2-5, y, 392), (x+span/2+5, y, 392), 1.9)
        start = x-span/2+2.5
        for width, drop in widths:
            def drape(s, t):
                fold = math.sin(s*11+phase)+.4*math.sin(s*19+t)
                return (start+width*s+t*t*2, y+t*(3*fold+2*t),
                        392-t*(drop-3*(2*s-1)**2))

            uv_start = len(m.uvs)
            cloth(m, drape, phase, False, along_x=True)
            for i in range(uv_start, len(m.uvs)):
                u, v = m.uvs[i]
                m.uvs[i] = (.16+.65*u, .16+.25*(v-.5))
            start += width+5

    samples(-178, -71, ((23, 28), (31, 37), (19, 24)), .32)
    samples(153, 71, ((35, 32), (21, 26)), .82)
    # Gathered spice samples share the established rack-local atlas chart.
    for x, y, height, radius, dyed in ((116, -71, 389, 12, True), (149, -71, 384, 10, False),
                                       (181, -71, 398, 11, True), (-153, 71, 393, 13, False),
                                       (-190, 71, 388, 9, True)):
        stock = MarketStock(m.row)
        with stock.frame((x, y-237, height-200), 0):
            sample_bag(stock, 0, 237, 200, radius, dyed)
        stock.mount(m)
        for sign in SIDES:
            m.tube(wood, [(x, y+sign*radius*.32, height), (x, y+sign*7, height+8),
                          (x, y+sign*3, 414)], .87)
    m.eye = ((-370, -595, 164), (0, 0, 352))
    m.inside = ((-240, 18, 175), (65, 0, 401))


def build_meshes(ctx: Dict[str, Any]) -> bool:
    """Build SubZone_A owned connective FBXs; return True when handled."""
    stem = ctx.get("stem")
    m = ctx.get("mesh")
    if stem == "SM_Conn_OverheadSpan_13":
        _shade_island(m)
        return True
    if stem == "SM_Conn_MarketArcade_03":
        _build_market_arcade_03(m)
        return True
    if stem == "SM_Conn_CivicFocal_02":
        _build_civic_focal_02(m)
        return True
    return False


# ---------------------------------------------------------------------------
# 2. Explicit 3-Layer Interior Room Compositions (19 rooms across 9 buildings)
# ---------------------------------------------------------------------------


def _room_builder(entries: Tuple[Tuple[Any, ...], ...]):
    """Compile explicit (name, code, x, y, yaw, [on_top_specs]) into validated 3-layer items."""
    def _build(space: Dict[str, Any], lot: Dict[str, Any], catalog: Dict[str, Any]) -> List[Dict[str, Any]]:
        _ = (space, lot, catalog)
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
        return items

    return _build


# Explicit non-modulo 3-layer room layouts (space-local cm, zero corridor [-100,100] intrusion,
# zero stair/door/shell UBX overlap; every GF open-front room preserves 'Counter' and 'Shelves').
ROOM_RECIPES: Dict[str, Tuple[Tuple[Any, ...], ...]] = {
    # BLD_D2_009 (SM_Kit_D2_03, TeaMerchant, box [-240,-370]..[240,370], front excl y<-270 for |x|<120)
    "BLD_D2_009_Sp_01": (
        ("Counter", "F29", 170, -236, 0, (("Kettle", "D13", -42, 0), ("Tea", "D17", 2, 0), ("Cup", "C9", 44, -8), ("Sample", "M1", 44, 9))),
        ("Shelves", "F16", 170, -132, 0, ()),
        ("TastingRail", "F17", 206, 56, -90, (("Tray", "D17", -26, 0), ("Cup2", "C1", 26, -6), ("Caddy", "C4", 26, 9))),
        ("GuestStool", "F8", 136, 56, 90, ()),
        ("WorkBench", "F1", -166, 250, 90, (("Ledger", "B4", -36, 4), ("Tools", "D8", 38, -2), ("Wear", "W3", -36, -24))),
    ),
    "BLD_D2_009_Sp_02": (
        ("TeaDesk", "F25", 172, -160, -90, (("Tools", "D29", 36, -12), ("Scrolls", "B7", -36, -10), ("Cup", "C2", -26, 22), ("Wear", "W5", 26, 22))),
        ("DeskSeat", "F26", 134, -24, 0, ()),
        ("TeaChest", "F28", 171, 286, 0, ()),
        ("TeaCrate", "D31", -170, 266, 0, ()),
    ),
    # BLD_D2_010 (SM_Kit_D2_08, Apothecary, box [-410,-390]..[410,390], stair X<=-203 Y in [-312,248])
    "BLD_D2_010_Sp_01": (
        ("Counter", "F29", 210, -276, 0, (("Kettle", "D13", -40, 0), ("HerbJar", "C12", 4, 0), ("Packet", "M5", 40, -8), ("HerbCup", "C2", 40, 9))),
        ("Shelves", "F10", 214, -148, 0, ()),
        ("Return", "F29", 356, -198, -90, (("Votive", "D43", -30, 0), ("Bowl", "C15", 8, 0), ("Herb", "M12", 34, -4))),
        ("ConsultTable", "F13", 336, 96, -90, (("TeaSet", "D17", 36, 10), ("CupA", "C1", 32, -18), ("Script", "B10", -36, 2))),
        ("Stool0", "F8", 248, 56, 90, ()),
        ("Stool1", "F8", 248, 136, 90, ()),
        ("WorkBench", "F1", -254, 326, 0, (("Scales", "D28", 24, 0), ("Herbs", "M14", -36, 4), ("Wear", "W7", -36, -22))),
    ),
    "BLD_D2_010_Sp_02": (
        ("SleepPlatform", "F3", 316, 290, 0, ()),
        ("BedCabinet", "F6", 176, 355, 0, ()),
        ("StudyDesk", "F1", 312, -24, -90, (("LampTray", "D1", -38, 14), ("Folio", "B11", 18, -4), ("Cup", "C9", 44, 14))),
        ("StudyChair", "F2", 214, -24, 90, ()),
        ("DryingRack", "D2", -280, 310, 0, ()),
    ),
    # BLD_D2_011 (SM_Kit_D2_05, SilkShop, box [-420,-310]..[420,310], stair X<=-213 Y in [-232,168])
    "BLD_D2_011_Sp_01": (
        ("Counter", "F29", 206, -214, 0, (("Kettle", "D13", -39, 0), ("Bolt", "T2", 18, 0))),
        ("Shelves", "F46", 208, -110, 0, ()),
        ("Return", "F29", 360, -138, -90, (("SilkRoll", "T4", 34, 0), ("PinBox", "D2", -22, 0))),
        ("CuttingTable", "F1", 336, 118, -90, (("Shears", "D2", 34, 14), ("Cloth", "T6", -32, 2), ("Thread", "P3", 44, -16), ("Cup", "C1", 10, -16))),
        ("Stool0", "F8", 244, 82, 90, ()),
        ("Stool1", "F8", 244, 154, 90, ()),
        ("WorkBench", "F1", -262, 246, 0, (("LoomTools", "D2", 28, 0), ("Skein", "P11", -38, 2), ("Wear", "W9", -38, -24))),
    ),
    "BLD_D2_011_Sp_02": (
        ("PrepTable", "F7", 318, -84, -90, (("Cleaver", "D7", -44, 14), ("Board", "D8", 14, 14), ("Dish", "E2", -12, -18), ("Bowl", "C2", 42, -16))),
        ("KitchenShelf", "F10", 174, -180, 0, ()),
        ("KitchenSeat", "F8", 220, -84, 90, ()),
        ("SpiceJars", "D31", 340, 248, 0, ()),
        ("DyeBasket", "D37", -260, 248, 0, ()),
    ),
    # BLD_D2_012 (SM_Kit_D2_07, Apothecary, 3 floors, box [-350,-350]..[350,350], stair X<=-143 Y in [-236,208])
    "BLD_D2_012_Sp_01": (
        ("Counter", "F29", 184, -248, 0, (("Kettle", "D13", -40, 0), ("Tea", "D17", 2, 0), ("Cup", "C17", 40, -8), ("HerbRoll", "M8", 40, 9))),
        ("Shelves", "F16", 186, -138, 0, ()),
        ("GuestTable", "F13", 268, 128, -90, (("TeaPot", "D17", 34, 10), ("Cup0", "C6", -34, -16), ("Snack", "E6", -34, 6))),
        ("Stool0", "F8", 178, 90, 90, ()),
        ("Stool1", "F8", 178, 166, 90, ()),
        ("WorkBench", "F1", -218, 286, 0, (("Mortar", "D28", 24, 0), ("Roots", "M16", -36, 4), ("Wear", "W11", -36, -22))),
    ),
    "BLD_D2_012_Sp_02": (
        ("StudyDesk", "F19", 266, -110, -90, (("ScrollCase", "D23", -34, 14), ("FolioA", "B15", 22, -8), ("FolioB", "B14", 22, 18), ("Cup", "C1", -48, -18))),
        ("StudySeat", "F20", 174, -110, 90, ()),
        ("BookCase", "F24", 276, 264, 0, ()),
        ("ScrollStand", "D22", -216, 276, 0, ()),
    ),
    "BLD_D2_012_Sp_03": (
        ("GuestBed", "F3", 252, 180, 0, ()),
        ("BedStand", "F6", 252, 10, 0, ()),
        ("TeaDesk", "F1", 252, -160, -90, (("Lamp", "D1", -44, 16), ("Notes", "B4", 20, -6), ("Cup", "C9", 44, 12), ("Scarf", "T4", 2, 16))),
        ("GuestChair", "F2", 160, -160, 90, ()),
        ("WashStand", "D2", -216, 274, 0, ()),
    ),
    # BLD_D2_013 (SM_Kit_D2_06, SilkShop, box [-440,-320]..[440,320], stair X<=-233 Y in [-242,178])
    "BLD_D2_013_Sp_01": (
        ("Counter", "F29", 214, -182, 0, (("Kettle", "D13", -39, 0), ("Brocade", "T8", 18, 0))),
        ("Shelves", "F10", 218, -76, 0, ()),
        ("Return", "F29", 374, -112, -90, (("SilkRoll", "T4", 30, 0), ("Shears", "D2", -26, 0))),
        ("GuestTable", "F13", 352, 132, -90, (("TeaPot", "D17", 36, 12), ("Cup0", "C2", 32, -24), ("Sweets", "E7", -36, 4))),
        ("Stool0", "F8", 260, 94, 90, ()),
        ("Stool1", "F8", 260, 170, 90, ()),
        ("WorkBench", "F1", -280, 256, 0, (("TailorSet", "D2", 28, 0), ("Sash", "P15", -38, 2), ("Wear", "W13", -38, -24))),
    ),
    "BLD_D2_013_Sp_02": (
        ("ShowTable", "F25", 336, -90, -90, (("Tally", "D29", 34, -18), ("SampleBolt", "T12", -34, -4), ("Abacus", "D30", 32, 22), ("Cup", "C1", -12, 22))),
        ("ShowSeat", "F26", 242, -90, 90, ()),
        ("BoltCabinet", "F28", 326, 246, 0, ()),
        ("CrateStock", "D31", -268, 252, 0, ()),
    ),
    # BLD_D2_014 (SM_Kit_D2_04, CeramicShop, box [-250,-380]..[250,380], front excl y<-280 for |x|<120)
    "BLD_D2_014_Sp_01": (
        ("Counter", "F29", 178, -246, 0, (("Kettle", "D13", -40, 0), ("Tea", "D17", 2, 0), ("Pitcher", "C20", 42, -10), ("Saucer", "C2", 42, 10))),
        ("Shelves", "F46", 180, -142, 0, ()),
        ("DisplayRail", "F17", 214, 52, -90, (("Tray", "D17", -26, 0), ("Vase", "C22", 24, -6), ("Cup", "C4", 24, 10))),
        ("ViewerStool", "F8", 142, 52, 90, ()),
        ("WorkBench", "F1", -174, 258, 90, (("GlazeKit", "D14", 34, 0), ("Bowl", "C24", -36, 2), ("Wear", "W15", -36, -24))),
    ),
    "BLD_D2_014_Sp_02": (
        ("ParlorTable", "F13", 174, -156, -90, (("TeaSet", "D17", 36, 10), ("CupA", "C1", 32, -18), ("CupB", "C9", -34, 18), ("Snack", "E6", -34, -6))),
        ("ParlorSeat", "F14", 174, -24, 0, ()),
        ("DisplayShelf", "F16", 178, 294, 0, ()),
        ("KilnCrates", "D37", -172, 274, 0, ()),
    ),
    # BLD_D2_015 (SM_Kit_D2_06, GrainDealer, box [-440,-320]..[440,320], stair X<=-233 Y in [-242,178])
    "BLD_D2_015_Sp_01": (
        ("Counter", "F29", 214, -182, 0, (("Kettle", "D13", -38, 0), ("Abacus", "D30", 12, 0), ("RiceScoop", "C1", 42, -8), ("GrainSample", "M4", 42, 8))),
        ("Shelves", "F16", 218, -76, 0, ()),
        ("Return", "F29", 374, -112, -90, (("Manifest", "B7", 24, -4), ("WeightBox", "D30", -24, 0))),
        ("BrokerTable", "F25", 352, 132, -90, (("Ledger", "B6", -38, 12), ("Tea", "D17", 32, 10), ("Cup", "C5", 30, -18), ("Dish", "E8", -32, -16))),
        ("Stool0", "F26", 258, 94, 90, ()),
        ("Stool1", "F26", 258, 170, 90, ()),
        ("WorkBench", "F1", -280, 256, 0, (("Measures", "D8", 34, 0), ("RiceSack", "M10", -36, 0), ("Wear", "W17", -36, -24))),
    ),
    "BLD_D2_015_Sp_02": (
        ("PrepTable", "F7", 336, -86, -90, (("Cleaver", "D7", -44, 14), ("Board", "D8", 14, 14), ("Steamer", "E2", -12, -18), ("Bowl", "C6", 42, -16))),
        ("PantryShelf", "F10", 184, -182, 0, ()),
        ("CookStool", "F8", 236, -86, 90, ()),
        ("GrainBins", "D31", 348, 252, 0, ()),
        ("RiceBaskets", "D37", -268, 252, 0, ()),
    ),
    # BLD_D2_088 (NEW North-Bazaar Indigo Dyehouse & Loom-Front, SM_Kit_D2_03, box [-240,-370]..[240,370])
    "BLD_D2_088_Sp_01": (
        ("Counter", "F29", 148, -250, -90, (("Kettle", "D13", -39, 0), ("IndigoBolt", "T5", 16, 0))),
        ("Return", "F17", 212, -252, -90, (("OpenOrder", "B1", -39, 0), ("Remnant", "T8", 7, 0), ("Ink", "C9", 43, 4))),
        ("Shelves", "F40", 170, -149, 0, ()),
        ("GlazeRack", "F16", 174, 328, 0, ()),
        ("SwatchRail", "F17", 206, 52, -90, (("DyeCloth", "T8", -26, 0), ("Bowl", "C12", 18, -7), ("Cup", "C1", 34, 8))),
        ("DyerStool", "F8", 136, 52, 90, ()),
        ("TeaStool", "F14", 137, -23, 90, ()),
        ("FoldingTable", "F13", 186, 211, -90, (("CutSilk", "T5", -40, 4), ("Shears", "D2", 30, -8), ("Receipt", "B1", 34, 25))),
        ("RinseUrn", "D37", -200, 144, 0, ()),
        ("WorkBench", "F1", -166, 250, 90, (("DyeTools", "D2", 28, 0), ("WetCloth", "T14", -36, 14), ("Wear", "W19", -36, -28))),
    ),
    "BLD_D2_088_Sp_02": (
        ("LoomDesk", "F27", 172, -152, -90, (("Tally", "D30", -36, -12), ("DyeBook", "B12", 28, -14), ("Pattern", "T16", 28, 16))),
        ("LoftShelf", "F28", 171, 286, 0, ()),
        ("IndigoCasks", "D37", 174, 14, 0, ()),
        ("BoltCrate", "D31", -168, 266, 0, ()),
    ),
    # BLD_D2_089 (NEW South-Bazaar Bamboo Dumpling & Broth Corner House, SM_Kit_D2_04, box [-250,-380]..[250,380])
    "BLD_D2_089_Sp_01": (
        ("Counter", "F29", 178, -250, 0, (("Kettle", "D13", -42, 0), ("Steamer", "E2", 4, 0), ("BrothBowl", "C5", 44, -8), ("Dumplings", "M3", 44, 9))),
        ("Shelves", "F16", 180, -177, 0, ()),
        ("Return", "F29", 215, -80, -90, (("Meal", "E10", -34, 1), ("Chopsticks", "B1", 5, 0), ("Chili", "C9", 39, -8))),
        ("OrderStool", "F14", 141, -62, 90, ()),
        ("TastingRail", "F17", 214, 56, -90, (("TeaTray", "D17", -26, 0), ("BrothCup", "C3", 24, -7), ("BunPlate", "M1", 24, 9))),
        ("DinerStool", "F8", 142, 56, 90, ()),
        ("WindowTable", "F13", 202, 216, -90, (("TeaService", "D17", 38, 0), ("SpareBowl", "C12", -6, -16), ("BambooTray", "E2", -47, 9))),
        ("WindowStool", "F20", 130, 180, 90, ()),
        ("GuestStool", "F14", 132, 255, 90, ()),
        ("Larder", "F46", 179, 336, 0, ()),
        ("FlourUrn", "D37", -174, 144, 0, ()),
        ("WorkBench", "F1", -174, 258, 90, (("RollingKit", "D8", 34, 0), ("DoughTray", "E10", -36, 2), ("Wear", "W21", -36, -24))),
    ),
    "BLD_D2_089_Sp_02": (
        ("FlourBench", "F27", 176, -158, -90, (("FlourSieve", "D8", -36, -8), ("Account", "B9", 36, -16), ("Cloth", "T4", 24, 18))),
        ("SteamerRack", "F28", 176, 294, 0, ()),
        ("FlourSacks", "D31", 176, 10, 0, ()),
        ("BambooCrates", "D37", -174, 274, 0, ()),
    ),
}


def build_room_specs(layout: Dict[str, Any], bounds_probe: Any = None) -> Dict[str, Any]:
    """Return explicit 3-layer interior recipes for all 19 SubZone_A rooms."""
    _ = (layout, bounds_probe)
    return {space_id: _room_builder(entries) for space_id, entries in ROOM_RECIPES.items()}


# ---------------------------------------------------------------------------
# 3. Non-Modulo 30-Seconds-Ago Stalls & Outdoor Scenes (Zero Protected Drift)
# ---------------------------------------------------------------------------


# Explicit non-modulo stall compositions for the 11 editable SubZone_A stalls.
# Breaks up the two cloned south HUB_D2_01 straight rows into angled market courtyard islands
# and frames BLD_D2_088 (indigo dyehouse) and BLD_D2_089 (dumpling corner) cleanly.
SUBZONE_A_STALL_SPECS: Dict[str, Dict[str, Any]] = {
    # Keep the surveyed paving footprints. S15 has its own raised display,
    # while the flat S18 takes two rows with a gap for the ginger measure.
    "STL_D2_101": {
        "recipe": "PairCeladonNests S15 G31 G12",
        "back_stock": "A2",
        "place_settings": {"A2": (("C4", -33, 8, 12), ("C2", -4, -12, -7), ("C10", 27, 7, 5),
                                  ("C1", -10, 14, -4), ("C9", 31, -18, 14))},
    },
    "STL_D2_102": {
        "recipe": "TrimScallionRoots S18 G2",
        # Move the work apron one metre up the loop. The seeded south
        # feet straddle a 7.96 cm drop off the last course of flags.
        "pitch": (-5952, 2468, 266),
        "back_stock": "A2",
        "place_settings": {
            "S18": (("G49", -58, 13, 8), ("G37", 0, 21, -6), ("G51", 59, -10, 9),
                    ("I2", -60, -22, -12), ("C10", -8, -19, 5), ("C5", 20, -22, 17)),
            "A2": (("G31", -22, 6, -7), ("G37", 23, -8, 0)),
        },
    },
    # South-west island north edge (angled toward west bazaar entry, seated on 285.75 slab)
    "STL_D2_057": {
        "recipe": "Hawker S21 G38",
        "pitch": (-3960, 1170, 175),
        "back_stock": "A2",
        "place_settings": {
            "A2": (("M4", -24, -14, -4), ("C3", 22, -14, 10), ("C9", 34, 14, 0), ("G1", -24, 14, 0)),
        },
        "ground_bearings": (285.75, 285.75),
    },
    # South-west island south edge (facing north into inner bazaar courtyard, seated on 285.75 slab)
    "STL_D2_061": {
        "recipe": "Hawker S25 G44",
        "pitch": (-3950, 2005, 5),
        "back_stock": "G37",
        "ground_bearings": (285.75, 285.75),
    },
    # South-mid island north edge (staggered +60 cm into courtyard, seated on 287.31 slab)
    "STL_D2_065": {
        "recipe": "Hawker S29 G33",
        "pitch": (-3600, 1230, 184),
        "back_stock": "A1",
        "place_settings": {
            "A1": (("G43", -38, 0, 3), ("C2", 4, -5, 0), ("M8", 40, 2, -6)),
        },
        "ground_bearings": (287.31, 287.31),
    },
    # South-mid island south edge (staggered -50 cm into courtyard, seated on 286.53 / 288.09 slabs)
    "STL_D2_069": {
        "recipe": "Hawker S33 G47",
        "pitch": (-3585, 1955, 355),
        "back_stock": "A2",
        "place_settings": {
            "A2": (("G35", -24, 14, -4), ("C6", 18, -14, 24), ("M12", 22, 12, -5), ("C1", -28, -16, 0)),
        },
        "ground_bearings": (286.53, 288.09),
    },
    # South-east island north edge (noodle broth cart angled toward bridge turn, seated on 288.09 slab)
    "STL_D2_073": {
        "recipe": "Hawker S1 G40",
        "pitch": (-3245, 1175, 174),
        "back_stock": "G31",
        "ground_bearings": (288.09, 288.09),
    },
    # South-east island south edge (roasted chestnut & sesame cake cart, seated on 288.09 slab)
    "STL_D2_077": {
        "recipe": "Hawker S5 G42",
        "pitch": (-3225, 2015, 6),
        "back_stock": "G45",
        "ground_bearings": (288.09, 288.09),
    },
    # North-west rim near CONN_D2_050 notice pavilion (warm tea & ginger soup hawker, seated on 287 bed)
    "STL_D2_081": {
        "recipe": "Hawker S9 G41",
        "pitch": (-4900, -1100, 180),
        "back_stock": "G32",
        "ground_bearings": (287.0, 287.0),
    },
    # NEW North-Bazaar Indigo Swatch & Dye-Book Table outside BLD_D2_088 (seated on flat 284.97 HUB slab)
    "STL_D2_085": {
        "recipe": "IndigoSwatch S14 A7",
        "pitch": (-4060, -1730, 174),
        "back_stock": "G12",
        "place_settings": {
            "S14": (
                ("T5", -52, 18, -4),
                ("T8", -2, 18, 4),
                ("I7", 42, 16, 0),
                ("I11", 62, -16, 12),
                ("O6", -36, -20, -6),
                ("G12", 18, -20, 3),
            ),
        },
        "ground_bearings": (284.97, 284.97),
    },
    # NEW South-Bazaar Steaming Bamboo Dumpling & Broth Stand outside BLD_D2_089 (seated on flat 288.09 slab)
    "STL_D2_086": {
        "recipe": "Hawker S13 G34",
        "pitch": (-2890, 2445, 353),
        "back_stock": "A2",
        "place_settings": {
            "A2": (
                ("M3", -26, -14, -6),
                ("C5", 10, -16, 0),
                ("C3", 28, 12, 10),
                ("T4", -22, 10, 0),
            ),
        },
        "ground_bearings": (288.09, 288.09),
    },
}

# Explicit non-modulo 30-seconds-ago scenes for the 8 editable SubZone_A scenes.
# Preserves uniquely-used catalog items F5 (SCN_D2_02), F19 (SCN_D2_03), and P1 (SCN_D2_05).
# Protected SCN_D2_04 is strictly untouched.
SUBZONE_A_SCENE_SPECS: Dict[str, Dict[str, Any]] = {
    "SCN_D2_45": {
        "recipe": "GradeBlueRimBowls G31 A1 P1",
        "place_settings": {"A1": (("C2", -54, -4, 8), ("C9", -22, 9, -8), ("C1", -14, -8, 6),
                                  ("C10", 16, 0, -9), ("O1", 49, 4, 13), ("C5", 62, -13, 0))},
    },
    "SCN_D2_46": {
        "recipe": "PourSecondSteeping P2 A2 G7",
        "place_settings": {"A2": (("C3", -27, -11, -9), ("M1", 21, -14, 12), ("C12", 32, 14, 3),
                                  ("C9", -29, 16, 6), ("C1", 1, 10, -8))},
    },
    "SCN_D2_57": {
        "recipe": "CheckPorcelainPackingSlips F13 A25 F14",
        "place_settings": {"A25": (("C10", -56, -3, 6), ("C2", -23, 4, -8), ("O6", 12, -11, -4),
                                   ("C4", 58, 7, 10), ("O1", 18, 10, 9))},
    },
    "SCN_D2_58": {
        "recipe": "MatchRibbonToOrder G35 A26 D14",
        "place_settings": {"A26": (("T4", -25, 5, -9), ("I6", 20, -18, 13), ("C1", 39, 15, 8),
                                   ("O1", 14, 12, -6))},
    },
    # Outside BLD_D2_009 (TeaMerchant) — tea sample blending & account checking
    "SCN_D2_01": {
        "recipe": "FitSpiceDrawers S6 F16 A7",
        "place_settings": {
            "S6": (("G8", -48, 18, -3), ("G11", 6, 18, 3), ("O5", 52, 16, -6), ("C4", -38, -20, 18), ("C1", 16, -20, 0)),
        },
    },
    # Outside BLD_D2_010 (Apothecary) — weighing star anise & medicinal root crates (keeps F5; fits 284 cm bed)
    "SCN_D2_02": {
        "recipe": "OpenStarAnise A1 F5 G12",
        "place_settings": {
            "A1": (("H4", -44, -4, 6), ("O2", 0, -6, -8), ("C2", 42, 2, 0)),
        },
        "ground_bearings": (284.0, 284.0, 284.0),
    },
    # Outside BLD_D2_011 (SilkShop) — waxed-twine shuttle mid-knot on draped nets (dossier brief; keeps F19)
    "SCN_D2_03": {
        "recipe": "KnotNetShuttle N13 F19 A2",
        "place_settings": {
            "A2": (("I14", -22, -12, 6), ("T4", 18, 10, -4), ("I7", -26, 14, 0), ("C1", 26, -14, 0)),
        },
        "ground_bearings": (280.0, 280.0, 280.0),
    },
    # Outside BLD_D2_013 (SilkShop) — celadon tea beside open brocade folio (keeps P1)
    "SCN_D2_05": {
        "recipe": "TeaBesideFolio S10 P1 G9",
        "place_settings": {
            "S10": (("G4", -50, 16, 4), ("C3", -16, -18, 10), ("O6", 34, -18, -7), ("T12", 28, 18, 3)),
        },
    },
    # Outside BLD_D2_014 (CeramicShop) — grading celadon glaze bowls on kiln account
    "SCN_D2_06": {
        "recipe": "WeighTeaOnAccount S15 F1 A14 F18",
        "place_settings": {
            "A14": (("O7", -22, -14, -5), ("G1", 22, -14, 3), ("C20", -24, 16, 12), ("C22", 22, 16, -8)),
        },
    },
    # Outside BLD_D2_015 (GrainDealer) — open rice sack & wooden abacus tally (dossier brief; fits 264 cm bed)
    "SCN_D2_07": {
        "recipe": "TallyRiceAbacus D11 A5 P2 F20",
        "place_settings": {
            "A5": (("O8", -46, -4, -5), ("I12", -12, -4, 6), ("G4", 36, 0, 0), ("C1", -12, 12, 0)),
        },
    },
    # NEW Outside BLD_D2_088 (North-Bazaar Indigo Dyehouse) — vat paddle & dripping cloth frames (flat HUB north rim)
    "SCN_D2_33": {
        "recipe": "DipIndigoVats D11 D6 A1 G12",
        "pitch": (-3215, -1690, 174),
        "place_settings": {
            "A1": (("T5", -38, 0, -3), ("T8", 12, 0, 3), ("I11", 52, -4, 8)),
        },
        "ground_bearings": (288.09, 288.09, 288.09, 288.09),
    },
    # NEW Outside BLD_D2_089 facing Timber Footbridge — dumpling rolling board, kettle & carrier baskets (exact per-item bearings)
    "SCN_D2_34": {
        "recipe": "BrewBridgeKettle A2 G18 D13",
        "pitch": (-3285, 3420, 352),
        "place_settings": {
            "A2": (("M3", -26, -14, -6), ("C3", 18, -14, 10), ("M1", -24, 14, 5), ("C5", 32, 14, 0), ("C1", 6, 14, 0)),
        },
        "ground_bearings": (285.94, 286.21, 286.72),
    },
}

# Measured stock bearings for SubZone_A back_stock pitches.
SUBZONE_A_STOCK_BEARINGS: Dict[str, float] = {
    "STL_D2_057_Stock": 286.53,
    "STL_D2_061_Stock": 285.75,
    "STL_D2_065_Stock": 287.31,
    "STL_D2_069_Stock": 286.53,
    "STL_D2_073_Stock": 288.09,
    "STL_D2_077_Stock": 288.09,
    "STL_D2_081_Stock": 282.62,
    "STL_D2_085_Stock": 281.84,
    "STL_D2_086_Stock": 288.09,
}


def build_stall_and_scene_specs(layout: Dict[str, Any], terrain_probe: Any = None) -> Dict[str, Any]:
    """Return bespoke non-modulo stall, scene, and measured ground-bearing specs for SubZone_A."""
    _ = (layout, terrain_probe)
    return {
        "stalls": {k: dict(v) for k, v in SUBZONE_A_STALL_SPECS.items()},
        "scenes": {k: dict(v) for k, v in SUBZONE_A_SCENE_SPECS.items()},
        "ground_bearings": dict(SUBZONE_A_STOCK_BEARINGS),
    }


# ---------------------------------------------------------------------------
# 4. SubZone_A Site Items: Lanterns, Steam Anchors & Connective Dressing
# ---------------------------------------------------------------------------


def dress_shop(plan: Any, owner: str) -> None:
    """Suspend a lamp at the kit soffit and pair M11 with the live hearth."""
    import build_shuangjin_interiors as bi

    key = owner + "_Sp_01"
    if key + "_Counter" not in plan.rows:
        return
    lot = plan.lots[owner]
    lamps = []
    bi.trade_lamp(lot, lamps)
    lamp, = lamps
    plan.add(2, key + "_TradeLamp", owner, lamp["variant"], lot["centerCm"], lot["yawDeg"],
             lamp["offsetCm"], layer="Fixture", space=key, dry=True)
    # MerchantShop receives a floor lamp from Plan.dressing, TeaParlor
    # already receives a brazier. Leave the shared fixture cursor alone.
    if owner == "BLD_D2_088":
        hearth = plan.add(2, key + "_DyeHearth", owner, "SM_Light_HearthEmbers_03",
                          lot["centerCm"], lot["yawDeg"], (202, -88, 0), layer="Fixture",
                          space=key, dry=True)
    else:
        hearth = plan.rows.get(key + "_Light")
    if hearth is not None:
        if "M11" not in hearth["motionIds"]:
            hearth["motionIds"].append("M11")
        hearth["sourceId"] = hearth["id"]


def build_site_items(plan: Any) -> None:
    """Fit the bazaar span and dress its lanterns and shop interiors."""
    seat_span(plan, "CONN_D2_093", 279.78, -3)
    dress_shop(plan, "BLD_D2_088")
    dress_shop(plan, "BLD_D2_089")
    # (a) CONN_D2_021 (SM_Conn_MarketArcade_03): warm hanging lanterns & 30-seconds-ago counter/bench props.
    if "CONN_D2_021" in plan.rows:
        arcade = plan.site_items(2, "WestArcade", "CONN_D2_021", "Conn_MarketArcade_03", dry=True)
        # Paired lanterns suspended cleanly from open-middle-bay lantern rails (z = 354 - 5 = 349)
        arcade("LampWest", "Light_StreetLantern_01", (0, -156, 349))
        arcade("LampEast", "Light_StreetLantern_05", (0, 156, 349))
        # West-bay merchant counter props seated flush on measured counter top (z = 99.25 cm),
        # spaced cleanly apart and >= 12 cm clear of flanking columns at x = -336 & -112.
        arcade("SpiceJar", "Trade_Goods_09", (-296, -178, 99.25), -11)
        arcade("Ledger", "Trace_Document_05", (-262, -152, 99.25), -5)
        arcade("TeaPot", "Trace_Ceramic_04", (-234, -180, 99.25), 18)
        arcade("CupA", "Trace_Ceramic_02", (-210, -154, 99.25), -7)
        arcade("CupB", "Trace_Ceramic_09", (-234, -152, 99.25), 12)
        arcade("Scarf", "Trace_Textile_10", (-162, -168, 99.25), 84)
        # East-bay resting bench folded cloth bundle seated flush on measured seat plank (z = 54.6 cm)
        arcade("BenchShawl", "Trace_Textile_12", (246, 170, 54.6), -8)

    # (b) CONN_D2_050 (SM_Conn_CivicFocal_02): warm lantern hung from sculpted west-post bracket arm (unobstructed boards).
    if "CONN_D2_050" in plan.rows:
        board = plan.site_items(2, "BazaarBoard", "CONN_D2_050", "Conn_CivicFocal_02", dry=False)
        board("Lamp", "Light_StreetLantern_03", (-106, -29, 236))

    # (c) New SubZone_A open-front storefronts (BLD_D2_088 indigo dyehouse & BLD_D2_089 dumpling corner):
    # paired warm entrance lanterns (dry=True) inset cleanly inside the folded shutters at x = +/-106 cm.
    for prefix, frame_id in (("DyeFront", "BLD_D2_088_Front"), ("DumpFront", "BLD_D2_089_Front")):
        if frame_id in plan.rows:
            variant = plan.rows[frame_id]["variant"].removeprefix("SM_")
            shop = plan.site_items(2, prefix, frame_id, variant, dry=True)
            shop("EastLamp", "Light_StreetLantern_05", (106, 22, 294))
            shop("WestLamp", "Light_StreetLantern_01", (-106, 22, 294))

    # (d) ART-031 environmental motion anchor: attach M11 steamer steam onto BLD_D2_089 dumpling counter kettle.
    kettle_row = plan.rows.get("BLD_D2_089_Sp_01_Kettle")
    if kettle_row is not None and "M11" not in kettle_row.get("motionIds", ()):
        kettle_row.setdefault("motionIds", []).append("M11")
        kettle_row["sourceId"] = kettle_row["id"]


def seat_span(plan: Any, key: str, surface_z: float, far_turn: float) -> None:
    """Seat the trestles and connect the projecting rail ends to the garland rig."""
    row = plan.rows.get(key)
    if row and row["variant"] == "SM_Conn_OverheadSpan_13":
        import shuangjin_common as sj

        x, y, z = row["locationCm"]
        row["locationCm"] = [x, y, surface_z]
        if "offsetCm" in row:
            u, v, dz = row["offsetCm"]
            row["offsetCm"] = [u, v, round(dz + surface_z - z, 3)]
        # The inner ferrules bite 2 cm into diagonally opposite rail ends.
        # Lanterns start outside the canopy. garland_ties() carries the
        # suspensions to the nearest eave or a free curb mast at assembly.
        hang = plan.site_items(2, key, key, "Conn_OverheadSpan_13")
        for tag, end, turn in (("Near", (-278, -71, 426), 180), ("Far", (278, 71, 426), far_turn)):
            center = sj.transform_cm((260, 0, 0), end, turn)
            hang(tag, "Light_LanternGarland_01", center, turn)


# ---------------------------------------------------------------------------
# 5. Full-neighborhood CPU Cycles cameras (SubZone_A)
# ---------------------------------------------------------------------------


def get_cycles_cameras() -> Dict[str, Dict[str, Any]]:
    """Return locked Cycles critique cameras for SubZone_A (>= 4 critique rounds)."""
    return {
        "D2_C1_OverviewNW": {
            "locationCm": (-10828.3, -10133.3, 6707.1),
            "targetCm": (-643.5, 51.5, 541.6),
            "lensMm": 26.69,
            "role": "baseline_overview",
        },
        "Span": {
            "locationCm": (-5890, -2720, 448),
            "targetCm": (-5590, -2300, 624),
            "lensMm": 24,
            "role": "approach",
        },
        "A088": {
            "locationCm": (-3640, -2170, 450),
            "targetCm": (-3850, -2510, 400),
            "lensMm": 21,
            "role": "threshold",
        },
        "A089": {
            "locationCm": (-3850, 2870, 450),
            "targetCm": (-3550, 3100, 409),
            "lensMm": 22,
            "role": "threshold",
        },
        "A_CeladonRim": {
            "locationCm": (-5288, -1396, 453),
            "targetCm": (-5440, -1420, 368),
            "lensMm": 20,
            "role": "approach",
        },
        "C3_SubZone_A": {
            "locationCm": (-5600.0, -500.0, 669.0),
            "targetCm": (-4200.0, 400.0, 509.0),
            "lensMm": 24,
            "role": "baseline_overview",
        },
        "A_Approach_WestLoop": {
            "locationCm": (-5920.0, -1960.0, 465.0),
            "targetCm": (-5560.0, -760.0, 410.0),
            "lensMm": 28,
            "role": "approach",
        },
        "A_Reverse_TimberBridge": {
            "locationCm": (-2450.0, 2180.0, 485.0),
            "targetCm": (-3680.0, 2820.0, 405.0),
            "lensMm": 24,
            "role": "reverse",
        },
        "A_Detail_Arcade03": {
            "locationCm": (-5380.0, -1340.0, 445.0),
            "targetCm": (-5820.0, -1180.0, 430.0),
            "lensMm": 32,
            "role": "detail_2_3m",
        },
        "A_Detail_Civic02": {
            "locationCm": (-5040.0, -760.0, 445.0),
            "targetCm": (-5380.0, -680.0, 430.0),
            "lensMm": 36,
            "role": "detail_2_3m",
        },
        "A_Threshold_Dyehouse088": {
            "locationCm": (-3680.0, -1620.0, 460.0),
            "targetCm": (-3680.0, -2450.0, 415.0),
            "lensMm": 28,
            "role": "threshold",
        },
        "A_Threshold_Dumpling089": {
            "locationCm": (-3720.0, 2240.0, 460.0),
            "targetCm": (-3720.0, 3050.0, 415.0),
            "lensMm": 28,
            "role": "threshold",
        },
        "A_Plan_SubZoneA": {
            "locationCm": (-4400.0, 500.0, 6200.0),
            "targetCm": (-4400.0, 520.0, 290.0),
            "lensMm": 26,
            "role": "plan",
        },
        "A_Dusk_1830": {
            "locationCm": (-4980.0, -480.0, 535.0),
            "targetCm": (-3660.0, 1520.0, 405.0),
            "lensMm": 26,
            "role": "dusk_1830",
            "timeOfDay": "18:30",
        },
        "A_Night_2300": {
            "locationCm": (-5220.0, -820.0, 515.0),
            "targetCm": (-3720.0, 1280.0, 410.0),
            "lensMm": 26,
            "role": "night_2300",
            "timeOfDay": "23:00",
        },
    }
