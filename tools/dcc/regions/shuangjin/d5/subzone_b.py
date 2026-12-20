"""Wave 2 D5 SubZone_B plugin hook (Lower Alley Well Square & Central Cross-Terrace Steps; ARCH-005 / ARCH-016).

Y-band partition: Y in [-15200, -3200) (22 lots: 18 existing + BLD_D5_097..100, 38 furnished rooms).
Owns exclusively:
- Connective FBXs:
  - SM_Conn_Paifang_05.fbx (CONN_D5_005; read-only reused by CONN_D5_081)
  - SM_Conn_OverheadSpan_11.fbx (CONN_D5_037, 076; read-only reused by CONN_D5_078)
  - SM_Conn_CivicFocal_11.fbx (CONN_D5_059, 077)
- Interiors: All 38 rooms across 22 SubZone_B lots (preserving Counter on BLD_D5_097_Sp_01 & BLD_D5_098_Sp_01)
- Stalls: STL_D5_017..019 and Central Loom Steps STL_D5_026
- Scenes: SCN_D5_20..24, SCN_D5_28..31 and SCN_D5_47
- Site items: SubZone_B night lanterns, open-shop tofu steam (M11), and cistern incense (M12) anchors
- Protected zero-drift: STL_D5_001, 003, 005, 007, 009, 011, 013 (+ their _Stock keys) are NEVER touched.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Tuple

SUBZONE_ID = "b"
Y_BAND_CM: Tuple[int, int] = (-15200, -3200)

OWNED_CONNECTIVES: Tuple[str, ...] = (
    "SM_Conn_Paifang_05",
    "SM_Conn_OverheadSpan_11",
    "SM_Conn_CivicFocal_11",
)
OWNED_LANDMARKS: Tuple[str, ...] = ()

BASELINE_STALLS: Dict[str, str] = {
    "STL_D5_017": "MidTerraceTeaLeaf S17 G36 G18",
    "STL_D5_018": "LoomStepsTofuSteam S18:G50,G37,G53 G22",
    "STL_D5_019": "UpperHerbBundles S19 G42 G26",
}

BASELINE_SCENES: Dict[str, str] = {
    "SCN_D5_28": "SortMidTerraceLeaves P21 A10:G38,H6 D15",
    "SCN_D5_29": "LightWellCisternIncense R10 P22 A14:C16,I11",
    "SCN_D5_30": "PressMorningSoyCurd D16 A18:M13,C19 D4",
    "SCN_D5_31": "AirUpperHerbBundles D24 A21:H8,T16,I14 P25",
}


# ---------------------------------------------------------------------------
# Shared Craft Helpers (UV-rotated grain, compact Song roofs, LD2 cloth)
# ---------------------------------------------------------------------------


def _rot_grain(m: Any, start: int, run: float = 1.0, rise: float = 0.0) -> None:
    """Rotate TimberWrap UVs from vertical V along a horizontal or diagonal structural axis."""
    length = math.hypot(run, rise)
    if length < 1e-6:
        return
    c, s = run / length, rise / length
    m.uvs[start:] = [(s * u - c * v, c * u + s * v) for u, v in m.uvs[start:]]


def _wood_beam_box(
    m: Any,
    center: Tuple[float, float, float],
    size: Tuple[float, float, float],
    bevel: float = 1.0,
    *,
    solid: bool = False,
) -> None:
    """Box in TimberWrap with grain turned along the longest horizontal axis."""
    from build_shuangjin_connectives import WOOD

    start = len(m.uvs)
    m.box(WOOD, center, size, bevel, solid=solid)
    if max(size[0], size[1]) > size[2]:
        m.uvs[start:] = [(-v, u) for u, v in m.uvs[start:]]


def _conn_roof_compact(
    m: Any,
    width: float,
    depth: float,
    eave: float,
    peak: float,
    *,
    offset: float = 0.0,
    across: bool = False,
    hip: float = 0.14,
    rib_step: float = 26.0,
) -> None:
    """Budget-conscious Song concave upturned clay-tile roof for PortMesh (<= 65k cap)."""
    from build_shuangjin_connectives import SIDES, TILE, WOOD, series

    half = width / 2.0
    rise = peak - eave - 24.0

    def point(u: float, v: float, dz: float = 0.0) -> Tuple[float, float, float]:
        x = u * half * (1.0 - hip * (1.0 - abs(v)))
        y = v * (depth / 2.0)
        z = eave + rise * (1.0 - abs(v)) ** 1.65 + (11.0 + rise * 0.24 * abs(v)) * (u ** 6) + dz
        return (-y, x + offset, z) if across else (x, y, z)

    for side in SIDES:
        vs = series(0.0, side, 4)
        for v, w in zip(vs, vs[1:]):
            a, b = sorted((v, w))
            m.loft([[point(u, t, dz) for t, dz in ((a, -8), (b, -8), (b, 0), (a, 0))] for u in series(-1, 1, 14)], TILE)
        n_ribs = max(6, math.ceil(width / rib_step))
        for j, u in enumerate(series(-0.976, 0.976, n_ribs)):
            m.tube(TILE, [point(u, v * 0.978) for v in vs], 4.2, 6)
            m.tube(TILE, [point(u, v) for v in (side * 0.94, side * 0.985)], 5.0, 8)
            if j % 2 == 0:
                m.tube(WOOD, [point(u, v * 0.974, -12.5) for v in vs], 6.0, 6)
        m.tube(WOOD, [point(u, side * 0.91, -12.5) for u in series(-0.988, 0.988, 14)], 6.8, 6)
        m.tube(TILE, [point(side * 0.972, v, 3.0) for v in series(-0.97, 0.97, 14)], 5.8, 6)
    m.tube(TILE, [point(u, 0.0, -2.0) for u in series(-0.98, 0.98, 18)], 8.0, 8)
    for side in SIDES:
        m.tube(
            TILE,
            [point(side * u, 0.0, dz) for u, dz in ((0.84, 0), (0.93, 3), (0.97, 8), (0.985, 14))],
            (8.5, 8.5, 6.0, 3.2),
            8,
        )
    for a, b in zip(series(-1, 1, 6), series(-1, 1, 6)[1:]):
        m.beam(WOOD, point(0, a, -11), point(0, b, -11), (width * 0.78, 9), solid=True)


# ---------------------------------------------------------------------------
# 1. SM_Conn_Paifang_05 — Song Residential Hillside Archway (CONN_D5_005, 081)
# ---------------------------------------------------------------------------


def _build_paifang_05(m: Any) -> None:
    """Song residential timber-and-stone hillside archway (SM_Conn_Paifang_05).

    Exact catalog contract:
    - spanCm = [310, 840, 915], boundsCm = [-155, -420, 0 .. 155, 420, 915]
    - headroomClearCm = 420 (100% unobstructed render & UBX for |Y| < 100, Z < 420)
    - Slots: ConnectiveStoneClamp, WeatheredPlasterClamp, RoofTileWrap, TimberWrap (all 4 used)
    - Poly count: <= 65,000 Nanite tris (replaces 67,064-tri vanilla stub)
    """
    from build_shuangjin_connectives import BED, LIME, PLAIN, SCROLL, SIDES, WOOD, bracket, column, series

    d, w, h = m.row["spanCm"]  # 310, 840, 915
    clear = m.row["headroomClearCm"]  # 420
    inner = w / 2.0 - 161.0  # 259.0
    outer = w / 2.0 - 42.0   # 378.0

    def course(
        mat: Any,
        center: Tuple[float, float, float],
        size: Tuple[float, float, float],
        bevel: float,
        *,
        solid: bool = False,
        rotate_wood: bool = False,
    ) -> None:
        thick, span, high = size
        if solid:
            m.block(center, size)
        start = len(m.uvs)
        with m.frame(center, 90):
            m.box(mat, (0, 0, 0), (span, thick, high), bevel)
        if rotate_wood and mat == WOOD:
            m.uvs[start:] = [(-v, u) for u, v in m.uvs[start:]]

    # 1. Four timber residential gate piers on coursed limestone runners & carved drum buttresses
    for side in SIDES:
        for y_pos, r, top in ((inner, 22.0, 720.0), (outer, 16.0, 626.0)):
            yy = side * y_pos
            column(m, 0, yy, r, top, False)
            # Carved limestone relief collars at lintel springline & capital
            for zc in (clear + 26.0, top - 24.0):
                m.box(SCROLL, (0, yy, zc), (2 * r + 8, 2 * r + 8, 18), 1.2)
            # Coursed limestone runner hitting exact X = +-155.0 on inner piers
            run_len = d if y_pos == inner else d * 0.78
            m.box(BED, (0, yy, 6.0), (run_len, 2 * r + 14, 12.0), 1.6, solid=True)
            m.box(PLAIN, (0, yy, 16.0), (run_len - 4.0, 2 * r + 10, 8.0), 1.3)
            for s in SIDES:
                x = s * r * 2.15
                m.box(PLAIN, (x, yy, 47.0), (2 * r + 3, 2 * r, 58.0), 2.5, solid=True)
                m.beam(PLAIN, (x, yy, 65.0), (0, yy, 137.0), 2 * r - 3)
                m.tube(SCROLL, [(x, yy + q * (r + 3), 70.0) for q in SIDES], r * 1.08, 16)

        # Side-bay lintels, weathered lime-plaster spandrels & carved cloud-scroll friezes
        ym = side * (inner + outer) / 2.0
        span_s = outer - inner  # 119.0
        for z in (clear + 36.0, 610.0):
            course(WOOD, (0, ym, z), (38, span_s + 54, 24), 1.4, solid=True, rotate_wood=True)
            for face in SIDES:
                course(SCROLL, (face * 20.5, ym, z), (3, span_s + 38, 16), 0.5)
        mid_z_s = (clear + 48.0 + 598.0) / 2.0
        course(LIME, (0, ym, mid_z_s), (18, span_s - 20, 598.0 - clear - 48.0), 0.8, solid=True)
        for face in SIDES:
            course(SCROLL, (face * 10.5, ym, mid_z_s), (3, span_s - 30, 48), 0.5)
            # Subtle dark-timber mullion framing around plaster spandrel
            for dy_m in (-28.0, 28.0):
                m.box(WOOD, (face * 10.0, ym + dy_m, mid_z_s), (4, 6, 126), 0.4)
        # Side-bay dougong & concave upturned Song barrel-tile wing roofs (reaches Y = +-420 cleanly)
        for u in (-24.0, 24.0):
            bracket(m, 0, ym + u, 622.0, 0.74)
        _conn_roof_compact(m, span_s + 76.0, 224.0, 668.0, 778.0, across=True, offset=ym, hip=0.14, rib_step=24.0)

        # Projecting carved timber lantern hanger arms on BOTH street faces of inner piers (|Y| = 259 > 100!)
        for face in SIDES:
            _wood_beam_box(m, (face * 58.0, side * inner, 386.0), (118.0, 12.0, 12.0), 1.0)
            m.beam(WOOD, (face * 20.0, side * inner, 334.0), (face * 76.0, side * inner, 383.0), 8.5)
            m.box(SCROLL, (face * 24.0, side * inner, 382.0), (10, 28, 28), 1.0)
            # Carved upward-curled finial nose at outer arm tip + turned suspension pin
            m.box(WOOD, (face * 116.0, side * inner, 390.0), (8.0, 10.0, 16.0), 0.7)
            m.tube(WOOD, [(face * 100.0, side * inner, z) for z in (380.0, 372.0, 366.0)], (3.2, 2.2, 2.8), 8)
            _wood_beam_box(m, (face * 100.0, side * inner, 365.5), (38.0, 10.0, 4.5), 0.5)

    # 2. Central Residential Architrave (span = 518 cm; 100% open below Z = 420 for |Y| < 100!)
    span_c = inner * 2.0  # 518.0
    course(WOOD, (0, 0, 478.0), (46, span_c + 64, 28), 1.6, solid=True, rotate_wood=True)
    course(WOOD, (0, 0, 656.0), (50, span_c + 70, 28), 1.6, solid=True, rotate_wood=True)
    for face in SIDES:
        course(SCROLL, (face * 24.5, 0, 478.0), (3, span_c + 46, 18), 0.5)
        course(SCROLL, (face * 26.5, 0, 656.0), (3, span_c + 52, 18), 0.5)
    # Stepped carved cloud-bracket knees at inner corners (strictly |Y| >= 153 > 100!)
    for side in SIDES:
        for j, ln in enumerate((106.0, 80.0, 54.0, 28.0)):
            course(WOOD, (0, side * (inner - ln / 2.0), 454.0 - j * 10.0), (32, ln, 11), 1.2, rotate_wood=True)
    # Framed central residential lane plaque seated between architraves (Z = 567)
    course(WOOD, (0, 0, 567.0), (32, 224, 146), 1.5, solid=True)
    for face in SIDES:
        course(SCROLL, (face * 17.5, 0, 567.0), (3.5, 200, 118), 0.6)
        course(PLAIN, (face * 19.5, 0, 567.0), (2.5, 174, 92), 0.5)
        # Stepped double-bordered mitred dark-timber tablet + corner scroll bosses + central medallion & side scrolls
        for dz_m in (-42.0, 42.0):
            course(WOOD, (face * 21.0, 0, 567.0 + dz_m), (3.6, 180, 6.5), 0.45, rotate_wood=True)
        for dy_m in (-87.0, 87.0):
            m.box(WOOD, (face * 21.0, dy_m, 567.0), (3.6, 6.5, 90.0), 0.45)
        for dz_i in (-32.0, 32.0):
            course(WOOD, (face * 21.1, 0, 567.0 + dz_i), (2.2, 162, 3.6), 0.3, rotate_wood=True)
        for sy_c in SIDES:
            for sz_c in SIDES:
                m.box(SCROLL, (face * 21.5, sy_c * 72.0, 567.0 + sz_c * 30.0), (2.6, 16.0, 14.0), 0.35)
        course(LIME, (face * 20.6, 0, 567.0), (1.8, 154, 62), 0.3)
        # Central raised octagonal Song crest medallion + flanking paired carved scroll cartouches
        m.box(WOOD, (face * 21.7, 0, 567.0), (2.8, 52.0, 50.0), 1.4)
        m.box(SCROLL, (face * 22.9, 0, 567.0), (2.0, 40.0, 38.0), 0.9)
        for sy_f in SIDES:
            m.box(WOOD, (face * 21.4, sy_f * 50.0, 567.0), (2.2, 36.0, 36.0), 0.6)
            course(SCROLL, (face * 22.4, sy_f * 50.0, 567.0), (1.8, 28.0, 26.0), 0.4)
    # Open pierced timber diamond-fretwork side lights between plaque (|Y|=112) & inner pier (|Y|=237)
    for side in SIDES:
        for k in range(2):
            yc = side * (146.0 + k * 62.0)
            m.box(WOOD, (0, yc + side * 31.0, 567.0), (20, 10, 142), 0.9, solid=True)
            for s1 in SIDES:
                for s2 in SIDES:
                    m.beam(WOOD, (0, yc + s1 * 24.0, 567.0), (0, yc, 567.0 + s2 * 60.0), (10, 8))
            m.box(SCROLL, (0, yc, 567.0), (16, 20, 22), 1.0)

    # 3. Grand Central 3-Tier Song Dougong & Concave Upturned Clay-Tile Crown Roof (peak = 915.0 exact!)
    for u in series(-inner + 36.0, inner - 36.0, 5):
        bracket(m, 0, u, 672.0, 0.88)
    course(WOOD, (0, 0, 728.0), (44, span_c + 30, 22), 1.2, solid=True, rotate_wood=True)
    course(LIME, (0, 0, 700.0), (18, span_c - 30, 44), 0.8)
    _conn_roof_compact(m, span_c + 124.0, d - 12.0, 740.0, h - 2.0, across=True, offset=0.0, hip=0.14, rib_step=26.0)
    # Outer limestone plinth stops hitting exact Y = +-420.0 catalog span
    for side in SIDES:
        m.box(PLAIN, (0, side * 411.0, 9.0), (116.0, 18.0, 18.0), 1.5, solid=True)

    m.eye = ((-820, 45, 175), (0, 0, h * 0.43))
    m.inside = ((-205, 0, 175), (0, 45, clear + 125))


# ---------------------------------------------------------------------------
# 2. SM_Conn_OverheadSpan_11 — Taut Linen & Indigo Laundry Span (037, 076, 078)
# ---------------------------------------------------------------------------


def _ld2_laundry_panel(
    m: Any,
    fn: Any,
    phase: float,
    indigo: bool,
    *,
    max_weight: float = 0.88,
) -> None:
    """Doubled closed-shell pleated laundry garment mapped to LD2 plain working cloth fields.

    Strict WindWeights (LINT-ART-07):
    - Top row (j = 0, pinned to drying line/bamboo rod): R = 0.0 strictly.
    - Smooth ramp toward free bottom hem: R = max_weight * (t ** 1.25).
    - Rigid timber/rope vertices keep default (0, 0, 0, 1).
    """
    from build_shuangjin_connectives import CLOTH, series

    rows = []
    n_v = 10
    n_u = 14
    for j, t in enumerate(series(0.0, 1.0, n_v)):
        row = m.points(fn(s, t) for s in series(0.0, 1.0, n_u))
        w_r = 0.0 if j == 0 else max_weight * (t ** 1.25)
        for p in row:
            m.wind[p] = (w_r, phase, 0.72, 0.86 + 0.14 * t)
        rows.append(row)

    back = {}
    for row in rows:
        for p in row:
            vx, vy, vz = m.verts[p]
            q = m.points([(vx + 0.32, vy, vz)])[0]
            back[p] = q
            m.wind[q] = m.wind[p]

    # LD2 plain working cloth fields in T_SJ_BazaarCloth_D.png:
    # - Undyed stitched flax: image y in [42..950]/2048 -> UV v in [0.536..0.979]
    # - Plain indigo field (strictly above decorative wave border): image y in [1072..1776]/2048 -> UV v in [0.133..0.476]
    v_top = 0.476 if indigo else 0.979
    v_bot = 0.133 if indigo else 0.536

    def uv(i: int, j: int) -> Tuple[float, float]:
        return (0.02 + 0.96 * i / n_u, v_top - (v_top - v_bot) * j / n_v)

    for j, (a, b) in enumerate(zip(rows, rows[1:])):
        for i in range(n_u):
            ids = [a[i], a[i + 1], b[i + 1], b[i]]
            coords = [uv(i, j), uv(i + 1, j), uv(i + 1, j + 1), uv(i, j + 1)]
            m.face(ids, CLOTH, coords)
            m.face([back[k] for k in reversed(ids)], CLOTH, coords[::-1])

    hem = rows[0] + [r[-1] for r in rows[1:]] + rows[-1][-2::-1] + [r[0] for r in rows[-2::-1]]
    hem_band = (CLOTH, (0.04, 0.56, 0.96, 0.66)) if indigo else (CLOTH, (0.04, 0.14, 0.96, 0.24))
    for a, b in zip(hem, hem[1:]):
        m.face([b, a, back[a], back[b]], hem_band)


def _build_overhead_span_11(m: Any) -> None:
    """Taut Song hillside linen & indigo laundry span (SM_Conn_OverheadSpan_11).

    Exact catalog contract:
    - spanCm = [215, 580, 436], boundsCm = [-107.5, -290, 0 .. 107.5, 290, 436]
    - headroomClearCm = 285 (all cloth hems >= 292 cm > 285 cm; 100% open below 285 for |Y| < 100)
    - Slots: TimberWrap, BazaarClothClamp (both used)
    - Strict pinned R = 0 cloth wind weights along drying lines; R = 0 on all rigid wood/rope
    - Poly count: <= 25,000 tris
    """
    from build_shuangjin_connectives import CLOTH, SIDES, WOOD, section, series

    d, w, h = m.row["spanCm"]  # 215, 580, 436
    clear = m.row["headroomClearCm"]  # 285
    cable = 78.0  # dual taut lines at x = +-78 cm
    flax = (CLOTH, (0.08, 0.14, 0.91, 0.41))

    def ring_oct(y_c: float, z: float, a: float, b: float, r: float) -> List[Tuple[float, float, float]]:
        return [
            (x, y_c + v, z)
            for x, v in (
                (r - a, -b), (a - r, -b), (a, r - b), (a, b - r),
                (a - r, b), (r - a, b), (-a, b - r), (-a, r - b),
            )
        ]

    # 1. Twin chamfered octagonal timber masts, stepped foot shoes, curved knee braces & cleats
    for sign in SIDES:
        y = sign * (w / 2.0 - 14.0)  # +-276.0 (shoe reaches +-290.0 exact!)
        m.block((0, y, h / 2.0), (16, 19, h))
        m.block((0, y, 17.0), (29, 28, 34))
        m.block((0, y, h - 6.0), (d, 28, 12))

        # Stepped chamfered timber mast shoe (exact outer face at y = +-290.0!)
        m.loft(
            [
                ring_oct(y, z, a, b, 1.8)
                for z, a, b in (
                    (0, 14.5, 14.0), (3, 14.5, 14.0), (8, 13.5, 13.0),
                    (24, 11.5, 11.5), (27, 13.0, 13.0), (31, 13.0, 13.0), (34, 10.0, 10.0),
                )
            ],
            WOOD,
        )
        # Tapered octagonal mast shaft
        m.loft(
            [
                ring_oct(y, z, a, b, 1.2)
                for z, a, b in ((33, 8.2, 9.5), (64, 8.0, 9.2), (h - 84, 7.2, 8.4), (h - 12, 7.2, 8.4))
            ],
            WOOD,
        )
        # Cross-bar header (exact X = +-107.5, Z = 436.0!) with UV-rotated grain along X
        hdr_start = len(m.uvs)
        m.box(WOOD, (0, y, h - 20.0), (46.0, 24.0, 16.0), 1.4)
        m.box(WOOD, (0, y, h - 6.0), (d, 28.0, 12.0), 1.2)
        _rot_grain(m, hdr_start)
        m.box(WOOD, (0, y, h - 78.0), (21.0, 22.0, 13.0), 1.2)

        # Curved mortised knee braces + dowel tenons + rope belaying pins
        for side in SIDES:
            ribs = []
            for t in (0.0, 0.16, 0.36, 0.58, 0.80, 1.0):
                z = h - 68.0 + 58.0 * t
                depth = 11.0 + 13.0 * (2.0 * t - 1.0) ** 2
                rib = section(side * (6.0 + (cable - 12.0) * t), y, 10.5, z - depth, z)
                ribs.append(rib if side == 1 else rib[::-1])
            knee_start = len(m.uvs)
            m.loft(ribs, WOOD)
            _rot_grain(m, knee_start, side * (cable - 12.0), 58.0)
            end = side * (cable - 10.0)
            foot_start = len(m.uvs)
            m.box(WOOD, (end, y, h - 15.0), (28.0, 16.0, 8.0), 1.1)
            _rot_grain(m, foot_start)
            for px, pz in ((side * 13.0, h - 20.0), (end, h - 6.0)):
                m.tube(WOOD, [(px, y + v, pz) for v in (-14, -11, 11, 14)], (1.5, 2.3, 2.3, 1.5), 8)
            # Inboard rope cleat + turns around cable anchor
            cx = side * cable
            inner_y = y - math.copysign(14.0, y)
            m.tube(WOOD, [(cx, inner_y - math.copysign(v, y), h - 8.0) for v in (-2, 5, 6, 8)], (2.4, 2.4, 3.4, 2.8), 8)
            for v in (1.4, 3.8):
                m.tube(
                    flax,
                    [(cx + 3.4 * math.cos(a), inner_y - math.copysign(v, y), h - 8.0 + 3.4 * math.sin(a)) for a in series(0, math.tau, 10)],
                    1.2,
                    6,
                )

        # Spare coiled line hank on inboard face of -Y mast (strictly |Y| >= 258 > 100!)
        if sign < 0:
            m.tube(WOOD, [(0, y + v, 166.0) for v in (8, 16, 17, 18)], (2.0, 2.0, 3.2, 2.8), 8)
            for j in range(3):
                m.tube(
                    flax,
                    [((7 + j - 2 * math.cos(a)) * math.sin(a), y + 11.5 + 1.9 * j, 145.0 + (23 - j) * math.cos(a)) for a in series(0, math.tau, 20)],
                    1.05,
                    6,
                )

        # Short inboard lantern hanger bracket on each mast at |Y| = 242, Z = 354 (26 cm shaft clear, >= 24 cm laundry clear!)
        inward = -sign
        m.box(WOOD, (0, y + inward * 21.0, 356.0), (11.0, 42.0, 10.0), 0.9)
        m.beam(WOOD, (0, y + inward * 6.0, 322.0), (0, y + inward * 33.0, 354.0), 6.5)
        m.tube(WOOD, [(0, y + inward * 34.0, z) for z in (352.0, 348.0)], (2.2, 2.6), 8)

    # 2. Dual Taut Hemp Drying Lines + Non-Modulo Varied Song Household Laundry Silhouettes
    def line_pt(x_c: float, y_v: float) -> Tuple[float, float, float]:
        sag = 18.0 * (1.0 - (y_v / (w / 2.0 - 14.0)) ** 2)
        return (x_c, y_v, h - 8.0 - sag)

    # Explicit non-modulo garment specifications:
    # (y_center, width_cm, drop_cm, is_indigo, phase, tilt_x, silhouette_kind)
    # Shifted cleanly inside |Y| <= 215 to keep >= 24 cm breathing space around hanging mast lanterns (|Y|=242)!
    laundry_lines: Tuple[Tuple[float, Tuple[Tuple[float, float, float, bool, float, float, str], ...]], ...] = (
        (
            -cable,
            (
                (-182.0, 68.0, 94.0, True, 0.08, 3.8, "tunic"),
                (-102.0, 82.0, 76.0, False, 0.24, -2.6, "wide_sheet"),
                (-32.0, 32.0, 114.0, True, 0.42, 4.5, "sash"),
                (34.0, 76.0, 102.0, False, 0.59, -3.2, "tunic"),
                (114.0, 42.0, 66.0, False, 0.76, 2.9, "towel"),
                (180.0, 62.0, 86.0, True, 0.91, -4.1, "drape"),
            ),
        ),
        (
            cable,
            (
                (-172.0, 80.0, 80.0, False, 0.15, -3.3, "wide_sheet"),
                (-82.0, 72.0, 104.0, True, 0.33, 4.0, "tunic"),
                (-4.0, 36.0, 112.0, False, 0.52, -2.5, "sash"),
                (76.0, 68.0, 98.0, True, 0.71, 4.4, "tunic"),
                (166.0, 48.0, 70.0, False, 0.86, -3.0, "towel"),
            ),
        ),
    )

    for x_line, garments in laundry_lines:
        m.tube(flax, [line_pt(x_line, yv) for yv in series(-w / 2.0 + 14.0, w / 2.0 - 14.0, 32)], 1.7, 7)
        m.block((x_line, 0.0, h - 22.0), (6.0, w - 34.0, 34.0))
        for g_idx, (yc, gw, gdrop, is_indigo, phase, tilt_x, kind) in enumerate(garments):
            top_mid_z = line_pt(x_line, yc)[2]
            eff_drop = min(gdrop, top_mid_z - (clear + 8.0))
            # Projecting bamboo cross-stick through Song tunic sleeves (authentic drying-pole detail at 2-3 m!)
            stick_ext = 0.59 if kind == "tunic" else 0.53
            rod_y0, rod_y1 = yc - gw * stick_ext, yc + gw * stick_ext
            p0, p1 = line_pt(x_line, rod_y0), line_pt(x_line, rod_y1)
            m.tube(WOOD, [(p0[0], p0[1], p0[2] - 1.5), (p1[0], p1[1], p1[2] - 1.5)], 1.55 if kind == "tunic" else 1.35, 6)
            for clip_y in (yc - gw * 0.42, yc + gw * 0.42):
                cx_p, cy_p, cz_p = line_pt(x_line, clip_y)
                m.box(WOOD, (cx_p, cy_p, cz_p + 1.2), (3.4, 2.2, 5.2), 0.3)

            def garment_fn(
                s: float,
                t: float,
                *,
                _xl: float = x_line,
                _yc: float = yc,
                _gw: float = gw,
                _ed: float = eff_drop,
                _tx: float = tilt_x,
                _gi: int = g_idx,
                _kind: str = kind,
            ) -> Tuple[float, float, float]:
                if _kind == "tunic":
                    # Authentic Song tunic: wide sleeve span at top (t < 0.34), stepped inward to robe skirt below!
                    sleeve_taper = 1.0 if t < 0.26 else (1.0 - 0.34 * min(1.0, (t - 0.26) / 0.16))
                    local_w = _gw * sleeve_taper
                elif _kind == "sash":
                    local_w = _gw * (1.0 - 0.12 * math.sin(math.pi * t))
                elif _kind == "wide_sheet":
                    local_w = _gw * (1.0 + 0.04 * math.sin(math.pi * t))
                else:
                    local_w = _gw * (1.0 - 0.06 * t)
                vy = _yc + (s - 0.5) * local_w
                lz = line_pt(_xl, vy)[2]
                pleat_amp = 4.2 if _kind in ("wide_sheet", "drape") else 3.2
                pleat = (pleat_amp * math.sin(s * 16.0 + _gi * 1.9) + 1.8 * math.cos(s * 28.0 - _gi)) * (t ** 0.85)
                billow = _tx * (t ** 1.25) + 3.6 * math.sin(math.pi * s) * (t ** 1.15)
                hem_wave = (3.4 * math.sin(s * 9.0 + _gi) + (2.0 * abs(s - 0.5) if _kind == "tunic" else 0.0)) * t
                return (_xl + billow + pleat, vy, lz - _ed * t + hem_wave)

            _ld2_laundry_panel(m, garment_fn, phase, is_indigo, max_weight=0.88)

    m.eye = ((-475, 37, 175), (0, 0, h * 0.69))
    m.inside = ((-165, 45, 175), (0, 0, h - 25))


# ---------------------------------------------------------------------------
# 3. SM_Conn_CivicFocal_11 — Carved Stone Cistern & Spirit-Screen (059, 077)
# ---------------------------------------------------------------------------


def _build_civic_focal_11(m: Any) -> None:
    """Carved Song stone water cistern & courtyard spirit-screen (SM_Conn_CivicFocal_11).

    Replaces the unrelated guardian lion stub at CONN_D5_059 (HUB_D5_01) & CONN_D5_077
    (LNK_D5_WellSquareClimb crest with SCN_D5_29).
    Exact catalog contract:
    - spanCm = [95, 108, 153], boundsCm = [-47.5, -54, 0 .. 47.5, 54, 153]
    - Slots: ConnectiveStoneClamp, TimberWrap, JoineryClamp (all 3 used)
    - Poly count: <= 25,000 tris
    """
    from build_shuangjin_connectives import BED, BRASS, PLAIN, SCROLL, SIDES, WOOD, cell, series

    w, d, h = m.row["spanCm"]  # 95, 108, 153
    BRONZE = cell("JoineryClamp", 1, 1)
    PEG = cell("JoineryClamp", 1, 0)
    LOTUS_MED = cell("JoineryClamp", 3, 1)

    # 1. Stepped Beveled Limestone Drainage Apron (exact X = +-47.5, Y = +-54.0, Z = 0..12 cm)
    # Street-facing front is +Y (WEST at yaw=90..94 deg toward HUB_D5_01 & LNK_D5_WellSquareClimb!).
    m.box(BED, (0.0, 0.0, 4.0), (w, d, 8.0), 1.2, solid=True)
    m.box(PLAIN, (0.0, 0.0, 10.0), (w - 4.0, d - 4.0, 4.0), 0.8)
    # Recessed drainage border curbs along street-facing front (+Y) & sides (+-X)
    for sx in SIDES:
        m.box(PLAIN, (sx * 43.0, 18.0, 13.0), (5.0, 62.0, 3.0), 0.4)
    m.box(PLAIN, (0.0, 49.0, 13.0), (90.0, 5.0, 3.0), 0.4)

    # 2. Carved Monolithic Song Water Cistern Trough (street-facing +Y half: Y in [-14, +44], Z = 12..70 cm)
    y_cis = 15.0
    cw, cd = 80.0, 58.0
    m.box(PLAIN, (0.0, y_cis, 16.0), (cw + 4.0, cd + 4.0, 8.0), 1.1, solid=True)
    m.box(PLAIN, (0.0, y_cis, 36.0), (cw, cd, 32.0), 1.2, solid=True)
    # Hollow rim walls from Z = 52 to 68 cm around recessed dark wet-stone water basin (water surface Z = 58.5 cm)
    wall_t = 9.0
    m.box(BED, (0.0, y_cis, 55.5), (cw - 2 * wall_t + 1.0, cd - 2 * wall_t + 1.0, 6.0))
    m.box(PLAIN, (0.0, y_cis, 58.8), (cw - 2 * wall_t - 4.0, cd - 2 * wall_t - 4.0, 0.8), 0.2)
    for sx in SIDES:
        m.box(PLAIN, (sx * (cw / 2.0 - wall_t / 2.0), y_cis, 60.0), (wall_t, cd, 16.0), 0.8, solid=True)
        m.box(SCROLL, (sx * (cw / 2.0 + 0.8), y_cis, 38.0), (2.4, cd - 16.0, 22.0), 0.4)
    for sy in SIDES:
        m.box(PLAIN, (0.0, y_cis + sy * (cd / 2.0 - wall_t / 2.0), 60.0), (cw - 2 * wall_t + 2.0, wall_t, 16.0), 0.8, solid=True)
    # Front (+Y) carved cloud-scroll relief panel & projecting chamfered cistern coping lip (Z = 67..71)
    y_front = y_cis + cd / 2.0  # +44.0
    m.box(SCROLL, (0.0, y_front + 0.8, 38.0), (cw - 16.0, 2.4, 22.0), 0.4)
    for sx in SIDES:
        m.box(PLAIN, (sx * (cw / 2.0 - 4.0), y_cis, 69.0), (11.0, cd + 3.0, 4.0), 0.7)
    for sy in SIDES:
        m.box(PLAIN, (0.0, y_cis + sy * (cd / 2.0 - 4.0), 69.0), (cw + 3.0, 11.0, 4.0), 0.7)
    # Forged aged-bronze cistern overflow water spout & collar on +Y street-facing front
    m.tube(BRONZE, [(0.0, y_front - 2.0, 56.0), (0.0, y_front + 3.5, 56.0)], (5.8, 4.6), 14)
    m.tube(BRONZE, [(0.0, y_front + 2.0, 56.0), (0.0, y_front + 6.5, 55.2), (0.0, y_front + 8.5, 52.0)], (2.6, 2.4, 2.1), 10)
    # Bronze corner strap clamps at top rim corners
    for sx in SIDES:
        for sy in SIDES:
            m.box(BRONZE, (sx * (cw / 2.0 + 0.6), y_cis + sy * (cd / 2.0 + 0.6), 64.0), (5.0, 5.0, 4.0), 0.3)

    # Turned wooden water-dipper ladle resting diagonally across the -X cistern rim (Z = 71..80 cm)
    m.tube(WOOD, [(-20.0, 24.0, 71.0), (-20.0, 24.0, 73.0), (-20.0, 24.0, 79.5)], (6.5, 7.6, 8.2), 14)
    m.tube(BRONZE, [(-20.0, 24.0, 76.0), (-20.0, 24.0, 77.2)], 8.3, 14)
    m.beam(WOOD, (-20.0, 24.0, 76.0), (-39.0, 4.0, 72.5), (3.0, 2.4))

    # 3. Carved Song Courtyard Spirit-Screen / Water-Guardian Stele (hillside-backed -Y half: Y in [-48..-16], Z = 12..153 cm)
    y_scr = -32.0
    m.box(BED, (0.0, y_scr, 28.0), (88.0, 30.0, 32.0), 1.2, solid=True)
    m.box(SCROLL, (0.0, y_scr, 47.0), (90.0, 32.0, 8.0), 0.9)
    m.box(PLAIN, (0.0, y_scr, 53.0), (92.0, 33.0, 5.0), 0.7)
    m.box(PLAIN, (0.0, y_scr, 56.2), (82.0, 22.0, 2.2), 0.4)

    # Twin mortised dark-timber frame posts with pegged joints & bronze tie-collars (Z = 54..136)
    for sx in SIDES:
        px = sx * 39.0
        m.box(WOOD, (px, y_scr, 95.0), (11.0, 14.0, 82.0), 0.9, solid=True)
        m.box(PEG, (px, y_scr + 7.2, 62.0), (6.0, 1.0, 6.0), 0.2)
        m.box(PEG, (px, y_scr + 7.2, 128.0), (6.0, 1.0, 6.0), 0.2)
        for zb in (74.0, 118.0):
            m.box(BRONZE, (px, y_scr, zb), (12.0, 15.0, 3.6), 0.3)

    # Central dressed limestone spirit-screen tablet + stepped carved stone ring & bronze lotus medallion
    m.box(PLAIN, (0.0, y_scr, 95.0), (68.0, 12.0, 80.0), 0.9, solid=True)
    for face in SIDES:
        m.box(SCROLL, (0.0, y_scr + face * 6.5, 128.0), (62.0, 2.2, 10.0), 0.35)
        m.box(SCROLL, (0.0, y_scr + face * 6.5, 62.0), (62.0, 2.2, 10.0), 0.35)
        for sx in SIDES:
            m.box(SCROLL, (sx * 28.0, y_scr + face * 6.5, 95.0), (7.0, 2.2, 58.0), 0.35)
        # Stepped carved pale-stone surround collar framing the raised bronze lotus medallion (Z = 105, clear of incense shelf!)
        m.tube(SCROLL, [(0.0, y_scr + face * 6.0, 105.0), (0.0, y_scr + face * 8.0, 105.0)], (18.2, 17.0), 20)
        m.tube(BRONZE, [(0.0, y_scr + face * 7.6, 105.0), (0.0, y_scr + face * 9.0, 105.0)], (14.6, 13.8), 20)
        m.tube(LOTUS_MED, [(0.0, y_scr + face * 8.6, 105.0), (0.0, y_scr + face * 9.6, 105.0)], (12.2, 11.4), 20)

    # Cantilevered incense-bowl ledge on street-facing (+Y) front of spirit-screen (Z = 69.5 cm, Y = -20 cm, clear of medallion!)
    _wood_beam_box(m, (0.0, -20.0, 69.5), (30.0, 16.0, 4.5), 0.5)
    for sx in SIDES:
        m.beam(WOOD, (sx * 11.0, -26.0, 58.0), (sx * 11.0, -15.0, 68.5), 3.6)
    # Low bronze incense dish base ring seated flush on the ledge (Z = 71.75 cm) for Trace_Ceramic_16 offering bowl
    m.tube(BRONZE, [(0.0, -18.0, 71.75), (0.0, -18.0, 73.2)], (8.2, 7.6), 16)

    # Stepped timber lintel & carved limestone gabled rain-cap hood peaking at exact Z = 153.0 cm!
    _wood_beam_box(m, (0.0, y_scr, 136.5), (92.0, 20.0, 7.0), 0.8, solid=True)
    for sx in SIDES:
        m.box(WOOD, (sx * 39.0, y_scr, 131.5), (15.0, 24.0, 5.0), 0.6)
    for sy in SIDES:
        m.beam(PLAIN, (0.0, y_scr, 149.5), (0.0, y_scr + sy * 20.0, 140.5), (94.0, 5.2), solid=True)
    m.box(SCROLL, (0.0, y_scr, 150.5), (95.0, 8.0, 5.0), 0.7)
    for sx in SIDES:
        m.box(PLAIN, (sx * 44.5, y_scr, 151.0), (6.0, 9.0, 4.0), 0.5)

    m.eye = ((w * 0.45, d / 2 + 220, 155), (0, 0, h * 0.52))
    m.inside = ((-135, -162, 165), (0, 0, h * 0.56))


# ---------------------------------------------------------------------------
# Wave 2 Required Entry Point 1: build_meshes(ctx)
# ---------------------------------------------------------------------------


def build_meshes(ctx: Dict[str, Any]) -> bool:
    """Build SubZone_B owned connective FBXs; return True when handled."""
    stem = ctx["stem"]
    m = ctx["mesh"]
    if stem == "SM_Conn_Paifang_05":
        _build_paifang_05(m)
        return True
    if stem == "SM_Conn_OverheadSpan_11":
        _build_overhead_span_11(m)
        return True
    if stem == "SM_Conn_CivicFocal_11":
        _build_civic_focal_11(m)
        return True
    return False


# ---------------------------------------------------------------------------
# Wave 2 Required Entry Point 2: build_room_specs(layout, bounds_probe)
# ---------------------------------------------------------------------------
# Explicit non-modulo Song residential & craft trade profiles for all 22 SubZone_B lots
# (Y in [-15200, -3200): 18 existing + BLD_D5_097..100 -> 38 furnished rooms, 2 open storefronts).
# Tuple: (shelf_style, service_key, work_code, tool_code, cup_code, sample_code,
#         up_tbl, up_seat, up_cab, up_work, up_use, up_wear)
_SUBZONE_B_PROFILES: Dict[str, Tuple[Any, ...]] = {
    # Lower Hutong (6 existing + BLD_D5_098 open-front tofu & soy-milk workshop)
    "BLD_D5_017": (5, "sewing", "P1", "D2", "C1", "M1", 0, 1, 5, "P2", "C17", "W3"),
    "BLD_D5_018": (2, "sutra", "B3", "D29", "C9", "M3", 4, 3, 2, "B7", "C18", "W4"),
    "BLD_D5_019": (4, "prep", "E2", "D13", "C17", "M4", 3, 2, 4, "E6", "C19", "W6"),
    "BLD_D5_020": (1, "scrolls", "B5", "D29", "C25", "M2", 5, 4, 1, "B9", "C20", "W7"),
    "BLD_D5_021": (7, "tea", "E7", "D8", "C1", "M5", 2, 1, 7, "E10", "C21", "W8"),
    "BLD_D5_022": (2, "prayer", "M3", "D28", "C9", "M6", 4, 3, 2, "M4", "C22", "W9"),
    "BLD_D5_098": (1, "hospitality", "E11", "D13", "C1", "M7", 3, 2, 1, "E12", "C23", "W10"),
    # Mid-Terrace Hutong (6 existing incl. flush BLD_D5_049 + reseated 048/050/052 + BLD_D5_097/100)
    "BLD_D5_047": (5, "sewing", "P3", "D2", "C17", "M8", 0, 1, 5, "P4", "C24", "W11"),
    "BLD_D5_048": (7, "tea", "E3", "D8", "C25", "M9", 5, 4, 7, "E8", "C25", "W12"),
    "BLD_D5_049": (4, "scrolls", "B8", "D29", "C1", "M10", 3, 2, 4, "B10", "C26", "W14"),
    "BLD_D5_050": (2, "votive", "M7", "D28", "C9", "M11", 4, 3, 2, "M8", "C27", "W16"),
    "BLD_D5_051": (1, "stores", "P5", "D14", "C17", "M12", 2, 1, 1, "P6", "C28", "W17"),
    "BLD_D5_052": (7, "supper", "E15", "D8", "C25", "M13", 5, 4, 7, "E18", "C29", "W18"),
    "BLD_D5_097": (2, "tea", "M11", "D17", "C9", "M14", 4, 3, 2, "M14", "C30", "W19"),
    "BLD_D5_100": (5, "robes", "P7", "D2", "C1", "M15", 0, 1, 5, "P8", "C31", "W20"),
    # Upper-Ridge Hutong (6 existing incl. reseated 079/081 + BLD_D5_099 medicinal herb house)
    "BLD_D5_078": (1, "stores", "P9", "D14", "C17", "M16", 3, 2, 1, "P10", "C32", "W21"),
    "BLD_D5_079": (4, "guest", "P11", "D2", "C25", "M1", 5, 4, 4, "P12", "C18", "W22"),
    "BLD_D5_080": (2, "scrolls", "B11", "D29", "C1", "M2", 3, 2, 6, "B14", "C19", "W23"),
    "BLD_D5_081": (7, "tea", "E19", "D8", "C9", "M3", 2, 1, 7, "E4", "C20", "W24"),
    "BLD_D5_082": (5, "sewing", "P13", "D2", "C17", "M4", 0, 1, 5, "P14", "C21", "W25"),
    "BLD_D5_083": (4, "guest", "P15", "D29", "C25", "M5", 4, 3, 4, "P16", "C22", "W26"),
    "BLD_D5_099": (2, "votive", "M15", "D28", "C1", "M16", 3, 2, 2, "M18", "C23", "W27"),
}


def _make_d5_room_recipe(profile: Tuple[Any, ...], bld_index: int):
    (
        shelf_style,
        service_key,
        work_code,
        tool_code,
        cup_code,
        sample_code,
        up_tbl,
        up_seat,
        up_cab,
        up_work,
        up_use,
        up_wear,
    ) = profile

    def _build(space: Dict[str, Any], lot: Dict[str, Any], catalog: Dict[str, Any]) -> List[Dict[str, Any]]:
        import build_shuangjin_interiors as bi

        _, front, _, w, _, _ = space["clearBoxCm"]
        floor = space["floor"]
        if space["hasOpenFrontCounter"]:
            serving = catalog[lot["storefrontFrame"]]["sockets"]["Serving"][0]
            x = max(60 - w, min(-180, int(serving) - 20))
            y = front + {97: 32, 98: 33}[bld_index]
            server = bi.primary(4, 4, (x, y), 0)
            server["id"] = "Counter"
            shelf = bi.primary(shelf_style, 3, (max(-w + 69, x - 18), front + 168), 0)
            shelf["id"] = "Shelves"
            result: List[Dict[str, Any]] = [
                server,
                shelf,
                bi.on_top(server, "Kettle", bi.model("D13"), (40, 0), "Functional"),
                bi.on_top(server, "Tea", bi.model("D17"), (-5, 0), "Functional"),
                bi.on_top(server, "Cup", bi.model(cup_code), (-44, -10)),
                bi.on_top(server, "Sample", bi.model(sample_code), (-44, 8)),
            ]
            if w >= 320:
                side = bi.primary(4, 4, (x - 82, front + 66), 90)
                side["id"] = "Return"
                result.append(side)
                for i, (code, u, v) in enumerate(bi.SERVICE[service_key]):
                    result.append(
                        bi.on_top(
                            side,
                            f"Wares{i}",
                            bi.model(code),
                            (u, v),
                            "Functional" if code.startswith("D") else "Incidental",
                        )
                    )
                tbl = bi.primary(2, 0, (w - 60, front + 100), -90)
                result.append(tbl)
                for i, delta in enumerate((-39, 40)):
                    st = bi.primary(1, 1, (w - 151, tbl["offsetCm"][1] + delta), 90)
                    st["id"] = f"Stool{i}"
                    result.append(st)
                for i, (code, u, v) in enumerate(bi.SERVICE["tea"]):
                    result.append(
                        bi.on_top(
                            tbl,
                            f"Dining{i}",
                            bi.model(code),
                            (u, v),
                            "Functional" if code.startswith("D") else "Incidental",
                        )
                    )
            else:
                rail_obj = bi.primary(2, 4, (w - 24, front + 84), -90)
                result.extend(
                    (
                        rail_obj,
                        bi.primary(1, 1, (w - 84, front + 138), 90),
                        bi.on_top(rail_obj, "Tray", bi.model("D17"), (-25, 0), "Functional"),
                        bi.on_top(rail_obj, "Bowl", bi.model(cup_code), (25, 1)),
                    )
                )
            bench = bi.primary(0, 0, (-w + 44, front + 296), 90)
            bench["id"] = "WorkBench"
            result.extend(
                (
                    bench,
                    bi.on_top(bench, "Work", bi.model(work_code), (-38, 0)),
                    bi.on_top(bench, "TradeTools", bi.model(tool_code), (36, 0), "Functional"),
                    bi.on_top(bench, "Wear", bi.model("W2"), (-38, -27)),
                )
            )
        else:
            # Pair each upstairs suite with its working ground-floor set.
            # The split tea pair has no continuous centre for the task items.
            ground_table = {0: 1, 2: 3, 3: 4, 4: 5, 5: 6}
            tbl_style = (4 if up_tbl == 2 else up_tbl) if floor else ground_table[up_tbl]
            seat_style = up_seat if floor else up_seat + 1
            cab_style = up_cab if floor > 0 else shelf_style
            table_obj = bi.primary(tbl_style, 0, (-188, -110 if floor == 0 else 80), 0)
            table_obj["id"] = "F0"
            seat_obj = bi.primary(seat_style, 1, (-188, -210 if floor == 0 else -20), 0)
            seat_obj["id"] = "F1"
            cab_obj = bi.primary(cab_style, 3, (190, 140 if floor == 0 else -120), 180)
            cab_obj["id"] = "F3"
            stock_obj = bi.item("Stock", bi.model("D31" if floor == 0 else "D37"), (190, -160 if floor == 0 else 150, 0), 0, "Functional")
            work_pick = work_code if floor == 0 else up_work
            use_pick = cup_code if floor == 0 else up_use
            result = [
                table_obj,
                seat_obj,
                cab_obj,
                stock_obj,
                bi.on_top(table_obj, "Tools", bi.model(tool_code), (38, 17), "Functional"),
                bi.on_top(table_obj, "AtHand", bi.model(sample_code), (-46, 18)),
                bi.on_top(table_obj, "Work", bi.model(work_pick), (-34, -12)),
                bi.on_top(table_obj, "Use", bi.model(use_pick), (38, -21)),
            ]
            if floor == 2:
                scr = bi.primary(3, 5, (190, 20), 90)
                scr["id"] = "F5"
                result.append(scr)
            result.append(bi.item("Contact", bi.model(up_wear), (-188, 170, 0), 0, "Incidental"))

        plan_dict = {"items": result, "id": space["id"]}
        berths = bi.fit_bay(plan_dict, space, lot, [], catalog, bld_index * 41 + floor * 17 + 11)
        parents = {obj["id"]: obj for obj in result}
        fitted: List[Dict[str, Any]] = []
        for obj in result:
            parent = parents.get(obj["supportId"], obj)
            px, py, yaw = berths[parent["id"]]
            local = bi.sj.local_cm(obj["offsetCm"], parent["offsetCm"], parent["yawDeg"])
            pos = bi.sj.transform_cm(local, (px, py, 0), yaw)
            fitted.append(dict(obj, offsetCm=list(map(round, pos)), yawDeg=yaw + obj["yawDeg"] - parent["yawDeg"]))
        from .subzone_a import finish_table

        return finish_table(space, fitted, catalog)

    return _build


def build_room_specs(layout: Dict[str, Any], bounds_probe: Any = None) -> Dict[str, Any]:
    """Return bespoke 3-layer interior recipes for all 38 rooms across all 22 SubZone_B lots."""
    _ = bounds_probe
    specs: Dict[str, Any] = {}
    for space in layout["Spaces"]:
        bid = space["buildingId"]
        if bid in _SUBZONE_B_PROFILES:
            bld_index = int(bid[-3:])
            specs[space["id"]] = _make_d5_room_recipe(_SUBZONE_B_PROFILES[bid], bld_index)
    return specs


# ---------------------------------------------------------------------------
# Wave 2 Required Entry Point 3: build_stall_and_scene_specs(layout, terrain_probe)
# ---------------------------------------------------------------------------
# Strict zero-drift: ZERO protected HUB_D5_01 odd stalls (STL_D5_001..013 odd) appear here.

_SUBZONE_B_STALLS: Dict[str, Any] = {
    "STL_D5_026": {
        "recipe": "LoomShuttleAndThread S9 G41",
        "pitch": (17460, -5790, 7),
        "ground_bearings": (1522.234, 1521.795),
        "back_stock": "A6",
        "place_settings": {"A6": (("T12", -22, 6, 4), ("I14", 18, -14, -7),
                                  ("O5", 26, 10, 6))},
    },
    "STL_D5_017": {
        "recipe": "MidTerraceTeaLeaf S17 G36 G18",
        "pitch": (20069, -9803, 274),
        "stock": "A2:G38,C4",
    },
    "STL_D5_018": {
        "recipe": "LoomStepsTofuSteam S18 G22",
        "place_settings": {
            ("STL_D5_018", "S18"): (
                ("G50", -42, 8, -7),
                ("M13", 18, -16, 9),
                ("C19", 56, 10, -11),
                ("M4", 20, 18, 6),
            )
        },
    },
    "STL_D5_019": {
        "recipe": "UpperHerbBundles S19 G42 G26",
        "pitch": (22368, -6137, 273),
        "stock": "A2:H6,H8",
    },
}

_SUBZONE_B_SCENES: Dict[str, Any] = {
    "SCN_D5_47": {
        "recipe": "PlaneLoomShuttles D18 A10 G3",
        "pitch": (18800, -6720, 179),
        "ground_bearings": (1817.188, 1817.237, 1817.188),
        "place_settings": {"A10": (("I11", -35, 9, -8), ("O9", -12, -14, 6),
                                   ("I2", -6, 14, 3), ("T4", 26, 0, -4))},
    },
    # Existing SubZone_B scenes upgraded to non-modulo angled 30-seconds-ago craft beats
    "SCN_D5_20": {
        "recipe": "FrameEmbroidery D14 A29 P24",
        "pitch": (19530, -14240, 85),
        "place_settings": {("SCN_D5_20", "A29"): (("T8", -28, 0, -5), ("I12", 34, -4, 11))},
    },
    # Re-themed SCN_D5_21 (last misplaced customs/freight scene at reseated BLD_D5_048, Z=1729!)
    "SCN_D5_21": {
        "recipe": "BrewMidTerraceTea D20 A25 P18",
        "pitch": (19092, -13413, 85),
        "place_settings": {("SCN_D5_21", "A25"): (("C4", -34, -4, -9), ("C9", 4, 6, 6), ("M3", 36, -6, 13))},
    },
    "SCN_D5_22": {
        "recipe": "PairPlanterStands P20 P25 D2 A17",
        "pitch": (19821, -10988, 265),
        "place_settings": {("SCN_D5_22", "A17"): (("T8", -28, 0, -5), ("I6", 32, -4, 9))},
    },
    "SCN_D5_23": {
        "recipe": "TieBamboo P3 D10 A1 D8",
        "place_settings": {("SCN_D5_23", "A1"): (("T8", -26, 0, -5), ("G6", 28, -2, 8))},
    },
    "SCN_D5_24": {
        "recipe": "DressCourtyard P30 R21 D13 P23",
    },
    # 4 new SubZone_B scenes (SCN_D5_28..31 incl. connective-anchored SCN_D5_29 -> CONN_D5_077)
    "SCN_D5_28": {
        "recipe": "SortMidTerraceLeaves P21 A10 D15",
        "pitch": (19100, -12048, 175),
        "place_settings": {("SCN_D5_28", "A10"): (("G38", -10, -4, -5), ("H6", 36, 10, 11))},
    },
    "SCN_D5_29": {
        "recipe": "LightWellCisternIncense R10 P22 A14",
        "pitch": (20345, -9849, 0),
        "place_settings": {("SCN_D5_29", "A14"): (("C16", -24, 5, -9), ("I11", 22, -5, 12))},
    },
    "SCN_D5_30": {
        "recipe": "PressMorningSoyCurd D16 A18 D4",
        "place_settings": {("SCN_D5_30", "A18"): (("M13", -22, -6, -7), ("C19", 20, 6, 10))},
    },
    "SCN_D5_31": {
        "recipe": "AirUpperHerbBundles D24 A21 P25",
        "pitch": (22315, -3670, 273),
        "place_settings": {("SCN_D5_31", "A21"): (("H8", -44, 5, -10), ("T16", 0, 0, 4), ("I14", 44, -4, -8))},
    },
}

# Measured per-item ground bearings (cm) synced to reloaded SM_Street_D5_Connections + dual-diagonal H16.
_SUBZONE_B_GROUND_BEARINGS: Dict[str, Any] = {
    "SCN_D5_20": (1711.033, 1712.866, 1714.82),
    "SCN_D5_21": (1722.097, 1723.967, 1725.79),
    "SCN_D5_22": (1762.143, 1760.461, 1759.253, 1757.743),
    "SCN_D5_23": (1785.9375, 1786.25, 1786.625, 1787.3125),
    "SCN_D5_24": (1817.192, 1816.078, 1814.573, 1813.352),
    "SCN_D5_28": (1743.403, 1743.217, 1742.498),
    "SCN_D5_29": (1789.032, 1789.721, 1791.021),
    "SCN_D5_30": (1522.125, 1523.0625, 1523.9375),
    "SCN_D5_31": (2259.344, 2258.995, 2259.366),
    "STL_D5_017": (1787.978, 1787.866, 1787.945),
    "STL_D5_017_Stock": 1789.062,
    "STL_D5_018": (1520.5625, 1521.375),
    "STL_D5_018_Stock": 1520.875,
    "STL_D5_026_Stock": 1521.094,
    "STL_D5_019": (2209.906, 2209.047, 2207.997),
    "STL_D5_019_Stock": 2206.765,
}


def build_stall_and_scene_specs(layout: Dict[str, Any], terrain_probe: Any = None) -> Dict[str, Dict[str, Any]]:
    """Return explicit non-modulo recipes and exact ground bearings for SubZone_B stalls & scenes."""
    _ = (layout, terrain_probe)
    return {
        "stalls": dict(_SUBZONE_B_STALLS),
        "scenes": dict(_SUBZONE_B_SCENES),
        "ground_bearings": dict(_SUBZONE_B_GROUND_BEARINGS),
    }


# ---------------------------------------------------------------------------
# Wave 2 Required Entry Point 4: build_site_items(plan)
# ---------------------------------------------------------------------------


MID_STOOPS = (
    (20, "Blind", "D11", (-241, -362, 6.428), 4),
    (20, "Pickles", "G3", (192, -361, 2.812), -6),
    (21, "Bench", "A13", (251.5, -368.5, 5.46), -3),
    (21, "Bamboo", "P7", (-207.5, -366, -.213), 3),
    (21, "Pickles", "G15", (-263, -371.5, -.919), 9),
    (22, "Blind", "D11", (-241, -502, 7.096), 4),
    (47, "Bamboo", "P7", (-214, -526, -1.209), 3),
    (47, "Pickles", "G15", (-268, -531.5, -2.002), 9),
    (48, "Bamboo", "P5", (198.5, -347, 1.215), -4),
    (49, "Pickles", "G3", (242, -371, 5.479), -6),
    (49, "Bamboo", "P7", (-207.5, -366, -1.022), 3),
    (50, "Bamboo", "P5", (183.5, -487, -.744), -4),
    (50, "Pickles", "G3", (227, -501, -1.333), -6),
    (51, "Bamboo", "P7", (-207.5, -506, .976), 3),
    (52, "Pickles", "G15", (-263, -441.5, 5.941), 9),
)

# Lower Hutong continues across the C/D registry boundary. Add the last
# place setting to each existing table without registering a second room.
_LOWER_TABLES = {
    23: (("B4", -48, 4), ("E3", 41, 9)),
    24: (("C5", 54, 5), ("E7", -37, 23)),
    25: (("P5", 33, -17), ("C17", 6, -16)),
    26: (("P7", -40, -22), ("C9", 55, 9), ("E3", -38, -25)),
    27: (("C13", -33, -24), ("C5", 54, 4)),
    28: (("C9", -8, 14), ("E3", -2, -18)),
    29: (("C13", -9, 15), ("P3", -6, 11)),
    30: (("C17", -6, 12),),
    31: (("C5", -8, 18),),
}


def _lower_tables(plan):
    import build_shuangjin_interiors as bi

    for number, settings in _LOWER_TABLES.items():
        for index, (code, x, y) in enumerate(settings, 1):
            space = f"BLD_D5_{number:03}_Sp_{index:02}"
            key = space + ("_MainTable" if number <= 27 else "_F0")
            if key in plan.rows:
                table = plan.rows[key]
                top = plan.catalog[table["variant"]]["spanCm"][2]
                plan.add(5, space + "_LastTask", table["ownerId"], bi.model(code),
                         table["locationCm"], table["yawDeg"], (x, y, top),
                         support=key, layer="Incidental", space=space, dry=True,
                         connectors=table["connectorIds"])


def build_site_items(plan: Any) -> None:
    """Place SubZone_B night lanterns, morning tofu steam (M11), and cistern incense (M12) anchors."""
    from .subzone_a import dress_stoops

    dress_stoops(plan, MID_STOOPS)
    _lower_tables(plan)
    if "Hutong_021_Bench" in plan.rows:
        # Keep one end of the low weaving bench free for the seated maker.
        bench = plan.site_items(5, "Hutong_021", "Hutong_021_Bench", "Trade_Amenity_13")
        bench("SplitCane", "Trade_Goods_37", (42, 0, 50), 6)
    if "CONN_D5_117" in plan.rows:
        # West landing staggered shrine cluster, clear of the 188 cm shrine square and 200 cm stair lane.
        shrine = plan.site_items(5, "LoomSteps", "CONN_D5_117", "Conn_CivicFocal_13", "Street_D5")
        censer = shrine("Censer", "Trade_Ritual_03", (-126.0, 34.0, -34.094), 12)
        if "M12" not in censer["motionIds"]:
            censer["motionIds"].append("M12")
        censer["sourceId"] = censer["id"]
        shrine("Lamp", "Light_InteriorLamp_04", (-168.0, 62.0, -35.219), -14)
        shrine("Bamboo", "Trade_Garden_01", (-210.0, 36.0, -37.890), 22)
        shrine("CaneBasket", "Trade_Domestic_08", (-134.0, 82.0, -34.094), -24)
    # 1. CONN_D5_005 (SM_Conn_Paifang_05) — 4 hanging alley lanterns on inner pier hanger arms
    if "CONN_D5_005" in plan.rows:
        gate = plan.site_items(5, "WellGate", "CONN_D5_005", "Conn_Paifang_05")
        for face_tag, fx in (("N", -100.0), ("S", 100.0)):
            for side_tag, fy in (("E", -259.0), ("W", 259.0)):
                lamp = "Light_StreetLantern_02" if face_tag == "N" else "Light_StreetLantern_05"
                gate(f"Lamp_{face_tag}{side_tag}", lamp, (fx, fy, 363.5))

    # 2. CONN_D5_037 & CONN_D5_076 (SM_Conn_OverheadSpan_11) — warm evening mast hanger lanterns (|Y|=242, Z=349.5)
    for prefix, conn_id, lamp in (
        ("LowerLaundry", "CONN_D5_037", "Light_StreetLantern_01"),
        ("MidLaundry", "CONN_D5_076", "Light_StreetLantern_05"),
    ):
        if conn_id in plan.rows:
            span = plan.site_items(5, prefix, conn_id, "Conn_OverheadSpan_11")
            span("Lamp_E", lamp, (0.0, -242.0, 349.5))
            span("Lamp_W", lamp, (0.0, 242.0, 349.5))

    # 3. Open-front commercial workshop lanterns & morning tofu steam (M11) on BLD_D5_097 & BLD_D5_098
    if "BLD_D5_097_Front" in plan.rows:
        tea_bay = plan.site_items(5, "MidTeaShop", "BLD_D5_097_Front", "Storefront_FoldedShutter_01", dry=True)
        tea_bay("Lamp_L", "Light_StreetLantern_02", (-108.0, 18.0, 311.0))
        tea_bay("Lamp_R", "Light_StreetLantern_02", (108.0, 18.0, 311.0))

    if "BLD_D5_098_Front" in plan.rows:
        tofu_bay = plan.site_items(5, "TofuShop", "BLD_D5_098_Front", "Storefront_ArcadeBay_01", dry=True)
        tofu_bay("Lamp_L", "Light_StreetLantern_05", (-128.0, 14.0, 311.0))
        tofu_bay("Lamp_R", "Light_StreetLantern_05", (128.0, 14.0, 311.0))
        # Morning soy-milk & tofu cauldron steam anchor (M11) right inside the open serving bay
        steam_pot = tofu_bay("TofuCauldron", "Trace_Ceramic_19", (-118.0, 22.0, 100.0), 12)
        if "motionIds" in steam_pot:
            if "M11" not in steam_pot["motionIds"]:
                steam_pot["motionIds"].append("M11")
            steam_pot["sourceId"] = steam_pot["id"]
            steam_pot["steamSourceCm"] = [round(v) for v in steam_pot["locationCm"]]

    # 4. CONN_D5_059 & CONN_D5_077 (SM_Conn_CivicFocal_11) — low censer bowl (M12, zero medallion occlusion) & exact paving-seated shrine lamps
    for prefix, conn_id, lamp_xyz in (
        ("WellCistern", "CONN_D5_059", (-66.0, 28.0, 7.53)),
        ("ClimbCistern", "CONN_D5_077", (-62.0, 0.0, -7.0)),
    ):
        if conn_id in plan.rows:
            cistern = plan.site_items(5, prefix, conn_id, "Conn_CivicFocal_11")
            incense = cistern("IncenseOffer", "Trace_Ceramic_16", (0.0, -18.0, 72.5), 14)
            if "motionIds" in incense:
                if "M12" not in incense["motionIds"]:
                    incense["motionIds"].append("M12")
                incense["sourceId"] = incense["id"]
            cistern("DipperBowl", "Trace_Ceramic_09", (35.5, 22.0, 71.0), -18)
            cistern("ShrineLamp", "Light_InteriorLamp_04", lamp_xyz, 12)


# ---------------------------------------------------------------------------
# Wave 2 Required Entry Point 5: get_cycles_cameras()
# ---------------------------------------------------------------------------


def get_cycles_cameras() -> Dict[str, Dict[str, Any]]:
    """Return locked Cycles critique cameras for SubZone_B anchored on C4_SubZone_B_Well."""
    return {
        "B_LoomShuttles": {
            "locationCm": (18805, -6410, 1985),
            "targetCm": (18800, -6720, 1895),
            "lensMm": 27,
            "role": "detail_2_3m",
        },
        "C4_SubZone_B_Well": {
            "locationCm": (16320.0, -12150.0, 1615.0),
            "targetCm": (16600.0, -10700.0, 1590.0),
            "lensMm": 24,
        },
        "B1_WellSquare_Reverse": {
            "locationCm": (16520.0, -9850.0, 1645.0),
            "targetCm": (16320.0, -12200.0, 1605.0),
            "lensMm": 24,
        },
        "B2_Paifang05_Detail": {
            "locationCm": (16240.0, -12980.0, 1620.0),
            "targetCm": (16379.0, -14227.0, 1850.0),
            "lensMm": 22,
        },
        "B3_LaundrySpan11_Detail": {
            "locationCm": (19360.0, -8920.0, 1985.0),
            "targetCm": (19380.0, -8200.0, 2145.0),
            "lensMm": 28,
        },
        "B4_Cistern059_Detail": {
            "locationCm": (16680.0, -10890.0, 1605.0),
            "targetCm": (17020.0, -10680.0, 1535.0),
            "lensMm": 34,
        },
        "B5_ClimbCistern077_Scene29": {
            "locationCm": (21260.0, -10760.0, 2320.0),
            "targetCm": (21880.0, -10460.0, 2195.0),
            "lensMm": 26,
        },
        "B6_TofuShop098_Threshold": {
            "locationCm": (16480.0, -5280.0, 1690.0),
            "targetCm": (15860.0, -4750.0, 1655.0),
            "lensMm": 26,
        },
        "B7_MidTerraceTea097_Bld049": {
            "locationCm": (19320.0, -12880.0, 1915.0),
            "targetCm": (18720.0, -12250.0, 1875.0),
            "lensMm": 24,
        },
        "B8_SubZoneB_Plan": {
            "locationCm": (19000.0, -9200.0, 6200.0),
            "targetCm": (19000.0, -9200.0, 1800.0),
            "lensMm": 22,
        },
    }
