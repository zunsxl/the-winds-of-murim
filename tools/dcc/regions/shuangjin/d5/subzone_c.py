"""Wave 2 D5 SubZone_C plugin hook (Terraced Weaver & Scholar Garden Court & Second Moon Gate; ARCH-006).

Y-band partition: Y in [-3200, +6200) (21 lots: 16 existing incl. relocated west-facing BLD_D5_057 + BLD_D5_101..105).
Owns exclusively:
- Connective FBXs:
  * SM_Conn_MarketArcade_10.fbx (NEW SJ0213 ART-033 Hillside Scholar & Weaver Cloister Pavilion at CONN_D5_079,
    read-only reused at CONN_D5_083)
  * SM_Conn_CivicFocal_05.fbx (rebuilt sculpted octagonal scholar stone well, lotus basin & arched timber windlass
    at CONN_D5_053 replacing the 708-tri stub)
  * SM_Conn_CourtyardWall_11.fbx (upgraded whitewashed circular moon-gate courtyard wall at CONN_D5_017 & CONN_D5_080,
    read-only reused at CONN_D5_082)
- Explicit 3-layer interior recipes for all 46 rooms across 21 SubZone_C buildings (preserving Counter/Shelves on all 4
  open storefronts BLD_D5_101..104_Sp_01)
- Explicit non-modulo stall & scene compositions for all 7 relocated HUB_D5_02 even stalls (STL_D5_002..014) + 2 new
  stalls (STL_D5_020..021) and scenes SCN_D5_32..37, SCN_D5_48
- SubZone_C site items (CloisterCourt_* dry under-rafter weiqi & celadon tea vignette, lanterns, ScholarWell_* wash
  station, SouthMoonGate_* incense M12 anchor & lanterns, ClimbMoonGate_* lanterns)
- Locked Cycles critique cameras anchored on C5_SubZone_C_Court & C6_SubZone_C_Gate2 + detail/reverse/plan/18:30/23:00
"""

from __future__ import annotations

import math
from typing import Any, Dict, Tuple

SUBZONE_ID = "c"
Y_BAND_CM: Tuple[int, int] = (-3200, 6200)

OWNED_CONNECTIVES: Tuple[str, ...] = (
    "SM_Conn_MarketArcade_10",
    "SM_Conn_CivicFocal_05",
    "SM_Conn_CourtyardWall_11",
)
OWNED_LANDMARKS: Tuple[str, ...] = ()

SIDES = (-1, 1)
WOOD = "TimberWrap"
STONE = "ConnectiveStoneClamp"
PLASTER = "WeatheredPlasterClamp"
TILE = "RoofTileWrap"
PLAIN = (STONE, (0.01, 0.259, 0.99, 0.491))
SCROLL = (STONE, (0.01, 0.009, 0.99, 0.241))
BED = (STONE, (0.01, 0.509, 0.99, 0.99))
LIME = (PLASTER, (0.01, 0.134, 0.99, 0.991))
COPING = (PLASTER, (0.01, 0.009, 0.99, 0.115))


def _series(start: float, end: float, count: int):
    return [start + (end - start) * j / count for j in range(count + 1)]


def _section(x: float, y: float, width: float, bottom: float, top: float):
    return [
        (x, y - width / 2.0, bottom),
        (x, y + width / 2.0, bottom),
        (x, y + width / 2.0, top),
        (x, y - width / 2.0, top),
    ]


def _grain_box(
    m: Any,
    center: Tuple[float, float, float],
    size: Tuple[float, float, float],
    bevel: float = 0.8,
    *,
    solid: bool = False,
) -> None:
    """Timber member with UV grain turned along its longest horizontal axis."""
    start = len(m.uvs)
    m.box(WOOD, center, size, bevel, solid=solid)
    if size[0] > max(size[1], size[2]) or size[1] > max(size[0], size[2]):
        m.uvs[start:] = [(-v, u) for u, v in m.uvs[start:]]


def _oct_column(m: Any, x: float, y: float, r: float, base_z: float, top_z: float) -> None:
    """Sculpted Song lotus-drum limestone plinth + tapered 16-sided timber shaft."""
    m.box(BED, (x, y, base_z + 5.0), (2.0 * r * 1.62, 2.0 * r * 1.62, 10.0), 1.4, solid=True)
    m.box(PLAIN, (x, y, base_z + 15.0), (2.0 * r * 1.42, 2.0 * r * 1.42, 10.0), 1.5, solid=True)
    m.box(SCROLL, (x, y, base_z + 25.0), (2.0 * r * 1.24, 2.0 * r * 1.24, 10.0), 1.3, solid=True)
    m.box(PLAIN, (x, y, base_z + 34.0), (2.0 * r * 1.32, 2.0 * r * 1.32, 8.0), 1.2, solid=True)
    shaft_z0 = base_z + 38.0
    m.tube(
        WOOD,
        [(x, y, z) for z in (shaft_z0, shaft_z0 + 8.0, shaft_z0 + 26.0, top_z - 22.0, top_z)],
        [r * 1.12, r * 1.14, r * 1.0, r * 0.90, r * 0.98],
        16,
    )
    m.block((x, y, (base_z + top_z) / 2.0), (r * 2.1, r * 2.1, top_z - base_z))


def _dougong(m: Any, x: float, y: float, z: float, scale: float = 0.84) -> None:
    """Three-tier Song dougong bracket cluster (bearing cap, cross arms, seated blocks)."""
    for level in range(3):
        arm = (44.0 + level * 26.0) * scale
        base = z + level * 15.0 * scale
        for a, b in ((arm, 14.0 * scale), (14.0 * scale, arm)):
            _grain_box(m, (x, y, base + 5.5 * scale), (a, b, 11.0 * scale), 1.1)
            for side in SIDES:
                dx = side * (a - b if a > b else 0.0) * 0.43
                dy = side * (b - a if b > a else 0.0) * 0.43
                m.box(
                    WOOD,
                    (x + dx, y + dy, base + 13.0 * scale),
                    (16.0 * scale, 16.0 * scale, 8.0 * scale),
                    0.9,
                )


def _curved_knee_brace(m: Any, x_post: float, y: float, head_z: float, hand: int) -> None:
    """Housed Song queti (sparrow knee brace) strictly in the column plane y."""
    ribs = []
    for t in _series(0.0, 1.0, 7):
        z = head_z - 56.0 + 48.0 * t
        depth = 10.0 + 18.0 * (1.0 - t) ** 2.4
        cheek = _section(x_post + hand * (12.0 + 62.0 * t), y, 10.5, z - depth, z + 2.0)
        ribs.append(cheek if hand > 0 else cheek[::-1])
    start = len(m.uvs)
    m.loft(ribs, WOOD)
    m.uvs[start:] = [(-v, u) for u, v in m.uvs[start:]]
    m.tube(
        WOOD,
        [(x_post + hand * 54.0, y - 6.5, head_z - 22.0), (x_post + hand * 54.0, y + 6.5, head_z - 22.0)],
        1.8,
        8,
    )


def _cloister_roof(m: Any, width: float, depth: float, eave: float, peak: float, hip: float = 0.24) -> None:
    """Concave Song xieshan hip-and-gable clay-tile roof with flying corners and ridge finials."""
    half = width / 2.0
    rise = peak - eave - 24.0

    def point(u: float, v: float, dz: float = 0.0) -> Tuple[float, float, float]:
        x = u * half * (1.0 - hip * (1.0 - abs(v)))
        y = v * (depth / 2.0)
        z = eave + rise * (1.0 - abs(v)) ** 1.68 + (13.0 + rise * 0.28 * abs(v)) * (u ** 6) + dz
        return (x, y, z)

    for side in SIDES:
        vs = _series(0.0, float(side), 6)
        for v0, v1 in zip(vs, vs[1:]):
            a, b = sorted((v0, v1))
            m.loft(
                [
                    [point(u, t, dz) for t, dz in ((a, -7.5), (b, -7.5), (b, 0.0), (a, 0.0))]
                    for u in _series(-1.0, 1.0, 18)
                ],
                TILE,
            )
        tile_cols = math.ceil(width / 18.0)
        for j, u in enumerate(_series(-0.975, 0.975, tile_cols)):
            m.tube(TILE, [point(u, v * 0.978) for v in vs], 4.0, 8)
            m.tube(TILE, [point(u, v) for v in (side * 0.935, side * 0.986)], 4.9, 10)
            if j % 2 == 0:
                m.tube(WOOD, [point(u, v * 0.97, -12.5) for v in vs], 5.6, 8)
        m.tube(WOOD, [point(u, side * 0.90, -12.5) for u in _series(-0.99, 0.99, 20)], 6.8, 8)
        m.tube(TILE, [point(side * 0.974, v, 3.0) for v in _series(-0.97, 0.97, 18)], 5.8, 8)

    m.tube(TILE, [point(u, 0.0, 2.0) for u in _series(-0.975, 0.975, 24)], 7.6, 10)
    for side in SIDES:
        m.tube(
            TILE,
            [
                point(side * 0.84, 0.0, 2.0),
                point(side * 0.92, 0.0, 4.5),
                point(side * 0.96, 0.0, 7.5),
                (point(side * 0.975, 0.0, 0.0)[0], 0.0, peak - 4.0),
            ],
            (7.5, 7.0, 5.2, 3.6),
            10,
        )
    for a, b in zip(_series(-1.0, 1.0, 6), _series(-1.0, 1.0, 6)[1:]):
        m.beam(WOOD, point(0.0, a, -11.0), point(0.0, b, -11.0), (width * 0.78, 9.0), solid=True)


def _build_cloister_pavilion(m: Any) -> None:
    """SM_Conn_MarketArcade_10 (CONN_D5_079, read-only reused CONN_D5_083): Hillside Scholar & Weaver Cloister Pavilion.

    Bounds contract: [-420, -260, -48] to [420, 260, 553] cm; headroomClearCm = 360.
    LINT-ART-11 guard: ZERO render vertices or UBX hulls inside |y| < 100 and 5 < z < 360 cm.
    Retaining plinth skirt strictly z <= 0 inside |y| < 100 cm; raised Song cloister benches and
    pierced scholar railings strictly outside |y| >= 100 cm (-Y uphill full 3-bay cloister bench,
    +Y plaza/vista overlook open central bay with flanking outer-bay weaver/scholar benches).
    """
    w, d, _ = m.row["spanCm"]  # 840, 520, 601
    low_z = float(m.row["boundsCm"][2])  # -48.0
    high_z = float(m.row["boundsCm"][5])  # 553.0
    eave = 436.0
    posts = (-336.0, -112.0, 112.0, 336.0)
    y_col = 184.0

    # 1. Multi-course dressed Song limestone retaining plinth strictly at z <= -2.0 cm so
    #    HUB_D5_02's gently sloping flagstones run continuously through the central walk aisle
    #    with zero timber-vs-flagstone diagonal wedge clipping (LINT-ART-11 |y| < 100 clear!).
    foot_z = low_z - 4.5  # -52.5 cm
    m.block((0.0, 0.0, (foot_z - 2.0) / 2.0), (792.0, 456.0, -(foot_z + 2.0)))
    courses = (
        (foot_z, -30.0, 796.0, 464.0, BED, 6),
        (-30.0, -14.0, 786.0, 452.0, PLAIN, 7),
        (-14.0, -7.0, 794.0, 460.0, SCROLL, 6),
        (-7.0, -2.0, 804.0, 468.0, PLAIN, 8),
    )
    for c_idx, (z0, z1, cw, cd, mat, count) in enumerate(courses):
        zc = (z0 + z1) / 2.0
        zh = z1 - z0
        m.box(BED, (0.0, 0.0, zc), (cw - 16.0, cd - 16.0, zh - 0.2))
        edges = _series(-cw / 2.0, cw / 2.0, count)
        if c_idx % 2:
            edges = [-cw / 2.0, *_series(-cw / 2.0 + 48.0, cw / 2.0 - 48.0, count - 1), cw / 2.0]
        for a, b in zip(edges, edges[1:]):
            for s in SIDES:
                m.box(mat, ((a + b) / 2.0, s * (cd / 2.0 - 9.0), zc), (b - a - 0.4, 18.0, zh - 0.25), 0.9)
        for s in SIDES:
            for e0, e1 in zip(
                _series(-cd / 2.0 + 18.0, cd / 2.0 - 18.0, 4),
                _series(-cd / 2.0 + 18.0, cd / 2.0 - 18.0, 4)[1:],
            ):
                m.box(mat, (s * (cw / 2.0 - 9.0), (e0 + e1) / 2.0, zc), (18.0, e1 - e0 - 0.4, zh - 0.25), 0.9)

    # 2. Carved Song entry drum-bollard cheek curbs strictly outside |y| >= 154 cm (central aisle stays
    #    open to HUB_D5_02's dressed stone paving with zero wedge clipping!).
    for s in SIDES:
        for side_y in SIDES:
            m.box(BED, (s * 374.0, side_y * 184.0, 10.0), (28.0, 62.0, 20.0), 1.2, solid=True)
            m.box(SCROLL, (s * 374.0, side_y * 184.0, 22.0), (24.0, 56.0, 5.0), 0.8)

    # 3. Colonnade curbs, lotus-drum columns, 3-tier dougong, queti braces & coffered beams (strictly |y| >= 148 cm!).
    for s in SIDES:
        y = s * y_col
        m.box(BED, (0.0, s * 184.0, 6.0), (752.0, 72.0, 12.0), 1.2, solid=True)
        for j in range(-4, 5):
            span_s = 752.0 / 9.0
            m.box(PLAIN, (j * span_s, s * 184.0, 14.0), (span_s - 0.3, 74.0, 4.0), 0.5)
        m.block((0.0, s * 184.0, 14.0), (752.0, 74.0, 4.0))

        for x in posts:
            _oct_column(m, x, y, 13.5, 16.0, eave - 48.0)
            _dougong(m, x, y, eave - 54.0, 0.84)
            for hand in SIDES:
                if abs(x + hand * 68.0) <= 355.0:
                    _curved_knee_brace(m, x, y, eave - 50.0, hand)

        for z in (eave - 55.0, eave - 19.0):
            _grain_box(m, (0.0, y, z), (786.0, 17.0, 17.0), 1.3)
        for x in _series(-332.0, 332.0, 27):
            m.box(WOOD, (x, y, eave - 37.0), (5.0, 7.0, 27.0), 0.55)

        # Lantern hanger rails at y = +/-152, z = 366 (underside z = 362.0 > 360.0 cm!).
        for lx in (-224.0, 0.0, 224.0):
            _grain_box(m, (lx, s * 152.0, 366.0), (72.0, 12.0, 8.0), 0.6)
            for dx in (-26.0, 26.0):
                m.box(WOOD, (lx + dx, s * 168.0, 376.0), (7.0, 44.0, 10.0), 0.5)
                m.beam(WOOD, (lx + dx, s * 152.0, 368.0), (lx + dx, s * 184.0, 384.0), 5.0)

    # 4. Uphill (-Y) full 3-bay Song scholar cloister bench + pierced lattice backrest (top Z = 56.0 cm exact!).
    # Strictly at y in [-224, -142] (inner face |y| = 142 > 100!).
    for bay_a, bay_b in zip(posts, posts[1:]):
        cx = (bay_a + bay_b) / 2.0
        span = bay_b - bay_a - 44.0  # 180 cm per bay
        m.box(PLAIN, (cx, -206.0, 34.0), (span + 10.0, 28.0, 36.0), 1.1, solid=True)
        m.box(PLAIN, (cx, -206.0, 54.0), (span + 14.0, 31.0, 6.0), 0.8, solid=True)
        m.box(SCROLL, (cx, -191.5, 34.0), (span - 8.0, 3.0, 22.0), 0.4)
        for end in SIDES:
            m.box(PLAIN, (cx + end * (span / 2.0 - 16.0), -168.0, 32.0), (16.0, 48.0, 32.0), 1.1, solid=True)
            m.box(SCROLL, (cx + end * (span / 2.0 - 16.0), -168.0, 45.0), (20.0, 52.0, 5.0), 0.6)
        # Sculpted under-seat carved stone apron & timber stretcher rail eliminating hollow shadow gap.
        m.box(BED, (cx, -168.0, 24.0), (span - 44.0, 36.0, 16.0), 0.9)
        _grain_box(m, (cx, -152.0, 41.0), (span - 36.0, 7.0, 7.0), 0.5)
        for kx in _series(cx - span / 2.0 + 36.0, cx + span / 2.0 - 36.0, 4):
            m.box(WOOD, (kx, -152.0, 35.0), (4.5, 5.0, 10.0), 0.35)
        # Continuous flat cypress bench top at exact Z = 56.0 cm for CloisterCourt_* weiqi & tea vignette.
        _grain_box(m, (cx, -166.0, 52.0), (span, 48.0, 8.0), 0.5, solid=True)
        for py in (-142.8, -189.2):
            _grain_box(m, (cx, py, 51.2), (span, 2.0, 6.4), 0.3)
        for end in SIDES:
            bx = cx + end * (span / 2.0 - 7.0)
            m.box(WOOD, (bx, -166.0, 63.0), (10.0, 44.0, 14.0), 1.2)
            _grain_box(m, (bx, -166.0, 71.0), (12.0, 46.0, 4.0), 0.8)
        # Pierced Song scholar-cloister diamond-and-bar timber backrest mortised solidly into stone dado (z = 36..116).
        _grain_box(m, (cx, -206.0, 111.0), (span + 8.0, 9.0, 10.0), 0.7, solid=True)
        _grain_box(m, (cx, -206.0, 72.0), (span + 4.0, 7.0, 6.0), 0.5)
        for kx in _series(cx - span / 2.0 + 16.0, cx + span / 2.0 - 16.0, 8):
            m.box(WOOD, (kx, -206.0, 91.5), (4.5, 5.5, 33.0), 0.4)
        # Central scholar diamond brace inside backrest frame.
        for dx in (-26.0, 26.0):
            m.beam(WOOD, (cx + dx, -206.0, 91.5), (cx, -206.0, 108.0), (3.4, 5.0))
            m.beam(WOOD, (cx + dx, -206.0, 91.5), (cx, -206.0, 75.0), (3.4, 5.0))
        for end in SIDES:
            m.box(WOOD, (cx + end * (span / 2.0 - 6.0), -206.0, 76.0), (8.5, 8.5, 80.0), 0.6)

    # 5. Plaza/Overlook (+Y) outer-bay Song weaver/scholar benches with low waist-rail returns (central bay open!).
    # Strictly at y in [154, 212] (inner face y = 154 > 100!).
    for bay_a, bay_b in (posts[:2], posts[2:]):
        cx = (bay_a + bay_b) / 2.0
        span = bay_b - bay_a - 44.0  # 180 cm
        for end in SIDES:
            m.box(PLAIN, (cx + end * (span / 2.0 - 16.0), 178.0, 32.0), (16.0, 48.0, 32.0), 1.1, solid=True)
            m.box(SCROLL, (cx + end * (span / 2.0 - 16.0), 178.0, 45.0), (20.0, 52.0, 6.0), 0.7)
        _grain_box(m, (cx, 178.0, 52.0), (span, 48.0, 8.0), 0.5, solid=True)
        for py in (154.8, 201.2):
            _grain_box(m, (cx, py, 51.2), (span, 2.0, 6.4), 0.3)
        for end in SIDES:
            bx = cx + end * (span / 2.0 - 7.0)
            m.box(WOOD, (bx, 178.0, 63.0), (10.0, 44.0, 14.0), 1.2)
            _grain_box(m, (bx, 178.0, 71.0), (12.0, 46.0, 4.0), 0.8)
        _grain_box(m, (cx, 178.0, 34.0), (span - 24.0, 8.0, 8.0), 0.6)
        # Matching under-seat carved stone apron & timber bracket rail unifying +Y and -Y cloister bays.
        m.box(BED, (cx, 178.0, 22.0), (span - 48.0, 34.0, 14.0), 0.8)
        for kx in _series(cx - span / 2.0 + 36.0, cx + span / 2.0 - 36.0, 4):
            m.box(WOOD, (kx, 162.0, 41.0), (4.5, 5.0, 11.0), 0.35)
        # Low pierced Song cloister elbow-rail along outer overlook edge (y = 204, z = 56..96).
        _grain_box(m, (cx, 204.0, 94.0), (span + 4.0, 8.0, 7.0), 0.6, solid=True)
        for kx in _series(cx - span / 2.0 + 18.0, cx + span / 2.0 - 18.0, 6):
            m.box(WOOD, (kx, 204.0, 74.0), (4.2, 5.0, 34.0), 0.35)

    # 6. Overhead coffered transverse Song tie beams, king-post trusses & carved cloister gable plaques (z >= 372 > 360!).
    for x in posts:
        _grain_box(m, (x, 0.0, 384.0), (22.0, 434.0, 20.0), 1.3)
        m.box(WOOD, (x, 0.0, 444.0), (16.0, 16.0, 96.0), 1.0)
        for sign in SIDES:
            m.beam(WOOD, (x, 0.0, high_z - 52.0), (x, sign * 156.0, 396.0), 11.0)
    # Central coffered ceiling purlins between tie beams (z = 398 > 360).
    for cy in (-92.0, 0.0, 92.0):
        _grain_box(m, (0.0, cy, 398.0), (696.0, 11.0, 11.0), 0.7)
    for side in SIDES:
        gx = side * 344.0
        m.box(WOOD, (gx, 0.0, 412.0), (18.0, 386.0, 16.0), 1.1)
        m.box(LIME, (gx, 0.0, 434.0), (10.0, 306.0, 28.0), 0.7)
        for gy in range(-136, 137, 34):
            m.box(WOOD, (gx, gy, 434.0), (13.0, 6.0, 30.0), 0.5)
        m.box(WOOD, (gx, 0.0, 450.0), (15.0, 326.0, 8.0), 0.7)
        # Carved scholar-cloister wooden header plaque with beveled timber molding & corner ear-brackets.
        m.box(WOOD, (gx + side * 9.0, 0.0, 404.0), (6.0, 130.0, 40.0), 0.7)
        m.box(SCROLL, (gx + side * 12.2, 0.0, 404.0), (3.0, 110.0, 26.0), 0.4)
        for pz in (388.0, 420.0):
            _grain_box(m, (gx + side * 13.0, 0.0, pz), (3.6, 126.0, 4.0), 0.3)
        for py in (-61.0, 61.0):
            m.box(WOOD, (gx + side * 13.0, py, 404.0), (3.6, 4.2, 36.0), 0.3)
            m.box(WOOD, (gx + side * 10.5, py * 1.12, 404.0), (4.5, 10.0, 16.0), 0.4)

    # 7. Concave Song xieshan barrel-tile roof hitting exact [-420..420, -260..260, ..553.0].
    _cloister_roof(m, w, d, eave, high_z, hip=0.24)
    m.eye = ((-740, -180, 175), (40, 20, 220))
    m.inside = ((-260, 0, 175), (180, -95, 290))


def _build_scholar_lotus_well(m: Any) -> None:
    """SM_Conn_CivicFocal_05 (CONN_D5_053 in HUB_D5_02): Sculpted Octagonal Scholar Stone Well, Lotus Basin & Windlass.

    Replaces the 708-tri primitive stub with bespoke Song craft.
    Bounds contract: [-94, -94, 0] to [94, 94, 142] cm; slots: ConnectiveStoneClamp, TimberWrap, JoineryClamp.
    Triangle target: 10k-22k tris (<= 25k Part 3 cap).
    """
    from build_shuangjin_connectives import BRASS

    w, d, h = m.row["spanCm"]  # 188, 188, 142

    # 1. Broad Stepped Dressed Limestone Apron Plinth (exact +-94 cm on X/Y, Z = 0..11 cm)
    m.box(BED, (0.0, 0.0, 3.5), (w, d, 7.0), 1.3, solid=True)
    # Four carved corner spandrel paving pads + 8-sided radial stepped curb apron framing drainage gutter.
    for sx in SIDES:
        for sy in SIDES:
            m.box(PLAIN, (sx * 76.0, sy * 76.0, 8.2), (32.0, 32.0, 3.0), 0.7)
            m.box(SCROLL, (sx * 76.0, sy * 76.0, 10.2), (20.0, 20.0, 1.4), 0.35)
    for i in range(8):
        a0 = (i + 0.025) * math.tau / 8.0 + math.pi / 8.0
        a1 = (i + 0.975) * math.tau / 8.0 + math.pi / 8.0
        r_in, r_out = 68.0, 89.0
        ring_lo = [(r * math.cos(t), r * math.sin(t), 7.0) for r, t in ((r_in, a0), (r_out, a0), (r_out, a1), (r_in, a1))]
        ring_hi = [(r * math.cos(t), r * math.sin(t), 11.2) for r, t in ((r_in + 1.0, a0), (r_out - 1.0, a0), (r_out - 1.0, a1), (r_in + 1.0, a1))]
        m.loft([ring_lo, ring_hi], PLAIN)

    # 2. Sculpted Octagonal Scholar Stone Well-Head (3 staggered ashlar courses + carved cloud-scroll panels)
    #    Crowned by a 16-petal flared carved lotus basin rim (Z = 11..78 cm).
    r_inner = 46.0
    r_outer = 71.0
    oct_offset = math.pi / 8.0
    course_specs = (
        (11.0, 27.5, BED, 0.0),
        (27.7, 45.2, PLAIN, 0.0),
        (45.4, 62.5, PLAIN, 0.0),
    )
    for c_idx, (z0, z1, mat, phase) in enumerate(course_specs):
        for i in range(8):
            a0 = (i + phase + 0.022) * math.tau / 8.0 + oct_offset
            a1 = (i + phase + 0.978) * math.tau / 8.0 + oct_offset
            ro = r_outer + (1.6 if c_idx == 0 else 0.0)
            ri = r_inner
            rings = [
                [(r * math.cos(t), r * math.sin(t), z0) for r, t in ((ri + 0.8, a0), (ro - 0.8, a0), (ro - 0.8, a1), (ri + 0.8, a1))],
                [(r * math.cos(t), r * math.sin(t), z0 + 1.2) for r, t in ((ri, a0), (ro, a0), (ro, a1), (ri, a1))],
                [(r * math.cos(t), r * math.sin(t), z1 - 1.2) for r, t in ((ri, a0), (ro, a0), (ro, a1), (ri, a1))],
                [(r * math.cos(t), r * math.sin(t), z1) for r, t in ((ri + 0.9, a0), (ro - 0.9, a0), (ro - 0.9, a1), (ri + 0.9, a1))],
            ]
            m.loft(rings, mat)
            mid = (a0 + a1) / 2.0
            if c_idx == 0:
                m.block((58.5 * math.cos(mid), 58.5 * math.sin(mid), 44.0), (26.0, 26.0, 68.0))
            if c_idx in (1, 2):
                # Proud carved cloud-scroll relief panel centered on each octagonal face.
                pa0 = a0 + 0.11
                pa1 = a1 - 0.11
                p_rings = [
                    [(r * math.cos(t), r * math.sin(t), z0 + 3.0) for r, t in ((ro - 0.5, pa0), (ro + 1.6, pa0), (ro + 1.6, pa1), (ro - 0.5, pa1))],
                    [(r * math.cos(t), r * math.sin(t), z1 - 3.0) for r, t in ((ro - 0.5, pa0), (ro + 1.6, pa0), (ro + 1.6, pa1), (ro - 0.5, pa1))],
                ]
                m.loft(p_rings, SCROLL)

    # Flared 16-petal double-tier sculpted lotus-basin coping rim (Z = 62.6..78.5 cm).
    for i in range(16):
        a0 = (i + 0.028) * math.tau / 16.0
        a1 = (i + 0.972) * math.tau / 16.0
        am = (a0 + a1) / 2.0
        ri = r_inner - 1.0
        rings = [
            [(r * math.cos(t), r * math.sin(t), 62.6) for r, t in ((ri + 0.8, a0), (70.5, a0), (70.5, a1), (ri + 0.8, a1))],
            [(r * math.cos(t), r * math.sin(t), 66.8) for r, t in ((ri, a0), (76.2, a0), (76.2, a1), (ri, a1))],
            [(r * math.cos(t), r * math.sin(t), 73.6) for r, t in ((ri, a0), (78.0, a0), (78.0, a1), (ri, a1))],
            [(r * math.cos(t), r * math.sin(t), 78.2) for r, t in ((ri + 1.4, a0), (73.5, a0), (73.5, a1), (ri + 1.4, a1))],
        ]
        m.loft(rings, SCROLL if i % 2 == 0 else PLAIN)
        # Sculpted lotus-petal rib boss centered on each outer petal lobe.
        p0, p1 = am - 0.065, am + 0.065
        m.loft(
            [
                [(r * math.cos(t), r * math.sin(t), 65.5) for r, t in ((74.0, p0), (77.4, p0), (77.4, p1), (74.0, p1))],
                [(r * math.cos(t), r * math.sin(t), 72.5) for r, t in ((75.5, p0), (79.2, p0), (79.2, p1), (75.5, p1))],
                [(r * math.cos(t), r * math.sin(t), 76.0) for r, t in ((74.5, p0 + 0.02), (76.8, p0 + 0.02), (76.8, p1 - 0.02), (74.5, p1 - 0.02))],
            ],
            SCROLL,
        )

    # Recessed dark stone water-shaft lining & recessed water level disk inside well (Z = 7..34 cm).
    m.tube(BED, [(0.0, 0.0, 7.0), (0.0, 0.0, 32.0)], (45.5, 45.5), 24, cap=BED)

    # Carved Song lotus catch-basin trough tucked neatly inside the -Y apron (y in [-91, -67], Z = 11..35 cm)
    # with carved drainage spout channel & molded lotus corner lips projecting from the well-head.
    m.box(PLAIN, (0.0, -79.0, 16.5), (54.0, 24.0, 11.0), 1.1, solid=True)
    for sx in SIDES:
        m.box(SCROLL, (sx * 24.0, -79.0, 27.5), (6.0, 24.0, 12.0), 0.7)
        for sy_c in (-9.5, 9.5):
            m.box(PLAIN, (sx * 24.5, -79.0 + sy_c, 34.2), (7.5, 6.5, 2.4), 0.45)
    for sy_off in (-10.0, 10.0):
        m.box(SCROLL, (0.0, -79.0 + sy_off, 27.5), (46.0, 5.0, 12.0), 0.6)
        m.box(PLAIN, (0.0, -79.0 + sy_off, 34.2), (48.0, 6.2, 2.2), 0.4)
    m.box(BED, (0.0, -79.0, 23.5), (42.0, 14.0, 2.4), 0.25)
    # Carved stone lotus-lip overflow spout bridging well curb to catch-basin trough.
    m.box(PLAIN, (0.0, -68.5, 39.0), (14.0, 16.0, 4.5), 0.5)
    m.box(SCROLL, (0.0, -75.5, 38.2), (16.0, 4.0, 5.5), 0.45)
    for sx in SIDES:
        m.box(PLAIN, (sx * 5.5, -68.5, 42.2), (3.0, 16.0, 3.2), 0.35)

    # 3. Twin Chamfered Timber Windlass Stanchions on Carved Stone Shoes + Arched Timber Yoke (Z = 11..142.0 cm)
    sx_post = 82.0  # outer shoe face 82 + 10.5 = 92.5 <= 94.0 cm!
    z_axle = 104.0
    for s in SIDES:
        px = s * sx_post
        m.box(PLAIN, (px, 0.0, 21.0), (21.0, 40.0, 20.0), 1.3, solid=True)
        m.box(SCROLL, (px, 0.0, 32.5), (20.0, 36.0, 5.0), 0.6)
        # Heavy chamfered timber upright rising to Z = 126 cm.
        m.box(WOOD, (px, 0.0, 79.0), (15.5, 20.5, 94.0), 1.1, solid=True)
        # Mortised timber side knee braces seated solidly inside widened stone shoe.
        for sy in SIDES:
            m.beam(WOOD, (px, sy * 15.5, 30.0), (px, sy * 8.0, 62.0), 7.0)
        # Forged bronze tie-straps & axle journal bearing collar.
        for zb in (40.0, 84.0, z_axle):
            m.box(BRASS, (px, 0.0, zb), (17.0, 22.0, 3.8), 0.35)
        # Carved corbel bracket cap + curved Song queti knee brace supporting the arched cross-yoke.
        m.box(WOOD, (px, 0.0, 124.5), (20.0, 30.0, 7.0), 0.8)
        m.beam(WOOD, (px - s * 7.5, 0.0, 110.0), (px - s * 28.0, 0.0, 127.0), (6.5, 9.0))
        m.tube(BRASS, [(px - s * 16.0, -5.5, 118.0), (px - s * 16.0, 5.5, 118.0)], 1.4, 8)

    # Arched Song rainbow cross-yoke (yueliang) + miniature pitched timber rain-hood eaves peaking at exact 142.0 cm!
    arch_xs = _series(-86.0, 86.0, 14)
    arch_ribs = []
    for ax in arch_xs:
        camber = 7.5 * (1.0 - (ax / 86.0) ** 2)
        arch_ribs.append(_section(ax, 0.0, 16.0, 124.5 + camber * 0.6, 131.5 + camber))
    start = len(m.uvs)
    m.loft(arch_ribs, WOOD)
    m.uvs[start:] = [(-v, u) for u, v in m.uvs[start:]]
    m.block((0.0, 0.0, 131.0), (176.0, 18.0, 14.0))
    # Miniature pitched carved timber weather-hood with gable verge boards & lotus-bud bronze finial (Z = 132..142.0 cm).
    for sy in SIDES:
        m.beam(WOOD, (0.0, 0.0, 139.2), (0.0, sy * 20.0, 133.0), (178.0, 3.8))
        for rx in _series(-82.0, 82.0, 10):
            m.beam(WOOD, (rx, 0.0, 137.4), (rx, sy * 18.5, 131.4), (4.2, 3.4))
        # Gable verge trim boards (bofengban) closing both ends of the pitched windlass hood cleanly.
        for sx in SIDES:
            m.beam(WOOD, (sx * 87.0, 0.0, 139.6), (sx * 87.0, sy * 20.5, 132.4), (3.2, 5.2))
    m.box(BRASS, (0.0, 0.0, 134.5), (18.0, 18.0, 9.0), 0.45)
    m.tube(WOOD, [(-89.0, 0.0, 140.4), (-84.0, 0.0, 139.8), (84.0, 0.0, 139.8), (89.0, 0.0, 140.4)], (2.6, 3.2, 3.2, 2.6), 10)
    # Two-tier sculpted bronze lotus-bud ridge finial peaking at exact Z = 142.0 cm.
    m.tube(BRASS, [(0.0, 0.0, 138.8), (0.0, 0.0, 140.2), (0.0, 0.0, 141.1), (0.0, 0.0, 142.0)], (6.4, 4.6, 3.6, 1.8), 14, cap=BRASS)

    # 4. Turned Hardwood Windlass Drum, Wooden Spoke Wheel, Hemp Rope Coils, Bronze Crank & Stave Bucket
    m.tube(WOOD, [(s * (sx_post + 4.0), 0.0, z_axle) for s in SIDES], 5.6, 14)
    m.tube(WOOD, [(-46.0, 0.0, z_axle), (-42.0, 0.0, z_axle), (42.0, 0.0, z_axle), (46.0, 0.0, z_axle)], (13.0, 11.2, 11.2, 13.0), 20)
    for sx in (-44.0, 44.0):
        m.tube(BRASS, [(sx - 1.5, 0.0, z_axle), (sx + 1.5, 0.0, z_axle)], 13.4, 20)
    # 6-spoke wooden ratchet wheel on -X end of windlass drum for crisp Song craftsmanship at 2-3 m.
    wx_wheel = -58.0
    m.tube(WOOD, [(wx_wheel - 2.0, 0.0, z_axle), (wx_wheel + 2.0, 0.0, z_axle)], 7.2, 14)
    for i in range(6):
        a = i * math.tau / 6.0
        m.beam(WOOD, (wx_wheel, 0.0, z_axle), (wx_wheel, 19.0 * math.cos(a), z_axle + 19.0 * math.sin(a)), (3.4, 3.4))
    for i in range(12):
        a0 = i * math.tau / 12.0
        a1 = (i + 1) * math.tau / 12.0
        m.beam(WOOD, (wx_wheel, 18.5 * math.cos(a0), z_axle + 18.5 * math.sin(a0)),
               (wx_wheel, 18.5 * math.cos(a1), z_axle + 18.5 * math.sin(a1)), (4.0, 3.8))
    for i in range(-6, 6):
        rx = i * 4.6 + 2.3
        m.tube(WOOD, [(rx - 1.6, 0.0, z_axle), (rx + 1.6, 0.0, z_axle)], 12.6, 16)
    # Hanging draw-rope + forged bronze bail hook descending over octagonal shaft.
    m.tube(WOOD, [(0.0, -10.0, z_axle), (0.0, -10.0, 84.0)], 1.7, 8)
    m.tube(BRASS, [(0.0, -10.0, 85.0), (0.0, -10.0, 80.0)], (2.6, 1.8), 10)
    # Forged bronze S-crank handle on +X post (strictly inside X <= 94.0 cm!).
    cx = sx_post + 5.5  # 87.5 cm
    m.tube(BRASS, [(cx, 0.0, z_axle), (cx, 32.0, z_axle)], 3.2, 10)
    m.tube(BRASS, [(cx, 32.0, z_axle), (cx, 32.0, z_axle - 16.0)], 2.8, 10)
    m.tube(WOOD, [(cx - 4.0, 32.0, z_axle - 16.0), (cx + 4.0, 32.0, z_axle - 16.0)], 3.8, 10)

    # 5. Stave-Built Wooden Water Bucket with Dual Bronze Hoops Suspended Cleanly Above Well Opening (Z = 52..82 cm).
    bx, by, bz = 0.0, -10.0, 52.0
    m.tube(WOOD, [(bx, by, bz), (bx, by, bz + 2.5)], 11.2, 16)
    for i in range(12):
        a = i * math.tau / 12.0
        ca, sa = math.cos(a), math.sin(a)
        m.beam(WOOD, (bx + ca * 11.0, by + sa * 11.0, bz), (bx + ca * 13.2, by + sa * 13.2, bz + 22.0), (5.2, 2.2))
    for hz, hr in ((bz + 5.5, 12.2), (bz + 16.5, 13.4)):
        m.tube(BRASS, [(bx, by, hz - 1.1), (bx, by, hz + 1.1)], hr, 18)
    bail = [(bx + 13.4 * math.cos(t), by, bz + 22.0 + 9.0 * math.sin(t)) for t in _series(0.0, math.pi, 10)]
    m.tube(BRASS, bail, 1.1, 6)

    m.eye = ((w * 0.45, -d / 2.0 - 270.0, 175.0), (0.0, 0.0, h * 0.54))
    m.inside = ((-145.0, 175.0, 175.0), (0.0, 0.0, h * 0.58))


def _build_moon_gate_wall_11(m: Any) -> None:
    """SM_Conn_CourtyardWall_11 (CONN_D5_017 & CONN_D5_080, read-only reused CONN_D5_082): Whitewashed Circular Moon Gate.

    Bounds contract: [-390, -75.5, 0] to [390, 75.5, 418] cm; headroomClearCm = 300.
    Features a dressed circular limestone-voussoir moon gate (r_in = 174 cm, center_z = 138 cm ->
    crown 312 cm >= 300 cm, foot width at z=4 sill = 222 cm >= 200 cm), flanking whitewashed wings
    with pierced Song octagonal-diamond timber huachuang lattice windows, mortised lantern hanger
    brackets (bottom z = 286.0 cm) on both faces, terminal stone pilasters, and undulating clay-tile crest.
    """
    w, d, h = m.row["spanCm"]  # 780, 151, 418
    depth = 74.0  # core whitewashed plaster wall thickness
    center_z = 138.0
    r_in = 174.0  # crown = 312 cm >= 300 cm; foot width at z=4 is 222.0 cm >= 200 cm
    r_out = 190.0

    def crest(x: float) -> float:
        t = 2.0 * x / w  # -1..1
        return 394.0 - 26.0 * math.sin(t * math.pi * 0.88) ** 2

    # 1. Whitewashed limewash body with open circular moon gate AND open pierced flanking huachuang windows.
    uv_map: Dict[int, Tuple[float, float]] = {}

    def plaster_seg(x0: float, x1: float, z0_a: float, z0_b: float, z1_a: float, z1_b: float) -> None:
        if z1_a <= z0_a + 0.5 or z1_b <= z0_b + 0.5:
            return
        ids = m.loft([_section(x0, 0.0, depth, z0_a, z1_a), _section(x1, 0.0, depth, z0_b, z1_b)], LIME)
        for ring in (ids[0], ids[1]):
            for idx in ring:
                vx = m.verts[idx].x
                vz = m.verts[idx].z
                uv_map[idx] = (0.5 + 0.96 * vx / w, 0.01 + 0.84 * vz / 398.0)

    win_x0, win_x1 = 250.0, 318.0
    win_z0, win_z1 = 146.0, 222.0
    xs = sorted(
        set(_series(-w / 2.0 + 12.0, w / 2.0 - 12.0, 48))
        | set(_series(-r_out, r_out, 28))
        | {-win_x1, -win_x0, win_x0, win_x1, -r_out, r_out}
    )
    for a, b in zip(xs, xs[1:]):
        xm = (a + b) / 2.0
        if abs(xm) < r_out:
            r_spandrel = r_out - 3.5
            ra = math.sqrt(max(0.0, r_spandrel * r_spandrel - a * a)) if abs(a) < r_spandrel else 0.0
            rb = math.sqrt(max(0.0, r_spandrel * r_spandrel - b * b)) if abs(b) < r_spandrel else 0.0
            plaster_seg(a, b, center_z + ra, center_z + rb, crest(a), crest(b))
            ra_out = math.sqrt(max(0.0, r_out * r_out - a * a))
            rb_out = math.sqrt(max(0.0, r_out * r_out - b * b))
            low_a = max(4.0, center_z - ra_out)
            low_b = max(4.0, center_z - rb_out)
            if low_a > 6.0 or low_b > 6.0:
                plaster_seg(a, b, 0.0, 0.0, low_a, low_b)
        elif win_x0 < abs(xm) < win_x1:
            plaster_seg(a, b, 0.0, 0.0, win_z0, win_z0)
            plaster_seg(a, b, win_z1, win_z1, crest(a), crest(b))
        else:
            plaster_seg(a, b, 0.0, 0.0, crest(a), crest(b))

    cursor = 0
    for ids in m.faces:
        if ids[0] in uv_map:
            m.uvs[cursor:cursor + len(ids)] = [uv_map[i] for i in ids]
        cursor += len(ids)

    # 2. Dressed circular limestone moon-gate arch (36 radial voussoirs, keystone medallion & flush 4 cm sill).
    sill_z = 4.0
    start_ang = math.asin((sill_z - center_z) / r_in)
    n_voussoirs = 36
    angles = _series(start_ang, math.pi - start_ang, n_voussoirs)
    for i, (ang0, ang1) in enumerate(zip(angles, angles[1:])):
        joint = 0.0025
        is_key = i in (n_voussoirs // 2 - 1, n_voussoirs // 2)

        def arch_stone(r0: float, r1: float, y0: float, y1: float, mat: Any) -> None:
            m.loft(
                [
                    [
                        (r * math.cos(t), yy, max(0.0, center_z + r * math.sin(t)))
                        for t, r in ((ang0 + joint, r0), (ang1 - joint, r0), (ang1 - joint, r1), (ang0 + joint, r1))
                    ]
                    for yy in (y0, y1)
                ],
                mat,
            )

        arch_stone(r_in, r_out + 1.0, -depth / 2.0 - 4.0, depth / 2.0 + 4.0, PLAIN)
        for s in SIDES:
            yy = s * (depth / 2.0 + 4.0)
            arch_stone(r_in + 2.0, r_out, yy - 1.6, yy + 1.6, SCROLL if is_key else PLAIN)
            arch_stone(r_out - 2.0, r_out + 2.5, yy - 2.0, yy + 2.0, BED)

    m.box(PLAIN, (0.0, 0.0, center_z + r_out - 2.0), (62.0, depth + 14.0, 26.0), 1.5)
    m.box(SCROLL, (0.0, 0.0, center_z + r_out - 2.0), (46.0, depth + 17.0, 18.0), 0.9)
    # Crosswise segmented Song granite threshold sill blocks (LD1) + sculpted arch-springer plinth shoes!
    for j in range(-2, 3):
        m.box(PLAIN, (j * 44.0, 0.0, sill_z / 2.0), (43.4, depth + 12.0, sill_z), 0.65, solid=True)
    for s in SIDES:
        m.box(BED, (s * 124.0, 0.0, 9.0), (22.0, depth + 16.0, 18.0), 1.2)
        m.box(SCROLL, (s * 124.0, 0.0, 19.5), (18.0, depth + 18.0, 4.0), 0.5)
        # Molded limestone springer plinth bridging circular arch base cleanly into flanking stone dado.
        m.box(BED, (s * 164.0, 0.0, 14.0), (54.0, depth + 12.0, 28.0), 1.2)
        m.box(PLAIN, (s * 164.0, 0.0, 30.0), (50.0, depth + 14.0, 5.0), 0.6)

    # Stepped circular reveal UBX collision strictly outside r_in = 174 cm (crown clear to 300+ cm!).
    stops = (4.0, 28.0, 56.0, 88.0, 124.0, 160.0, 198.0, 234.0, 268.0, 294.0, 304.0)
    m.block((0.0, 0.0, 354.0), (2.0 * r_out, depth + 6.0, 60.0))
    for s in SIDES:
        for lo_z, hi_z in zip(stops, stops[1:]):
            dz = max(abs(lo_z - center_z), abs(hi_z - center_z))
            x_edge = math.sqrt(max(0.0, r_in * r_in - dz * dz))
            if r_out - x_edge > 4.0:
                m.block(
                    (s * (x_edge + r_out) / 2.0, 0.0, (lo_z + hi_z) / 2.0),
                    (r_out - x_edge, depth + 10.0, hi_z - lo_z),
                )

    # 3. Flanking whitewashed wings: damp-course stone dado, pierced huachuang windows, terminal pilasters & lantern arms.
    for s in SIDES:
        wing_a = r_out
        wing_b = w / 2.0
        wing_span = wing_b - wing_a
        wing_cx = s * (wing_a + wing_span / 2.0)
        m.block((wing_cx, 0.0, 185.0), (wing_span, depth + 4.0, 370.0))
        m.box(BED, (wing_cx, 0.0, 22.0), (wing_span - 12.0, depth + 8.0, 44.0), 1.4)
        m.box(PLAIN, (wing_cx, 0.0, 47.0), (wing_span - 8.0, depth + 12.0, 7.0), 0.9)
        for face in SIDES:
            m.box(SCROLL, (s * 284.0, face * (depth / 2.0 + 5.6), 51.6), (144.0, 2.2, 3.2), 0.35)

        # Terminal dressed limestone pilaster at x = +/-378 hitting exact +/-390.0 X.
        px = s * (w / 2.0 - 12.0)
        m.box(BED, (px, 0.0, 25.0), (24.0, depth + 16.0, 50.0), 1.3)
        m.box(PLAIN, (px, 0.0, 206.0), (22.0, depth + 12.0, 312.0), 1.2)
        m.box(SCROLL, (px, 0.0, 362.0), (24.0, depth + 16.0, 14.0), 0.9)

        # Pierced Song bamboo-garden octagonal-diamond timber lattice window (huachuang) at x = +/-284, z = 146..222.
        wx = s * 284.0
        wz = (win_z0 + win_z1) / 2.0  # 184.0
        # Carved stone surround frame (4 edges framing open daylight aperture) + timber lintel corbels.
        m.box(PLAIN, (wx, 0.0, win_z0 - 3.5), (80.0, depth + 10.0, 8.0), 0.8)
        m.box(PLAIN, (wx, 0.0, win_z1 + 3.5), (80.0, depth + 10.0, 8.0), 0.8)
        for face in SIDES:
            for side_w in SIDES:
                m.box(WOOD, (wx + side_w * 34.0, face * (depth / 2.0 + 4.5), win_z1 + 4.0), (8.0, 7.0, 11.0), 0.45)
        for side_w in SIDES:
            m.box(PLAIN, (wx + side_w * 36.0, 0.0, wz), (8.0, depth + 8.0, 76.0), 0.7)
        _grain_box(m, (wx, 0.0, win_z0 + 2.0), (66.0, 14.0, 4.0), 0.35)
        _grain_box(m, (wx, 0.0, win_z1 - 2.0), (66.0, 14.0, 4.0), 0.35)
        for side_w in SIDES:
            m.box(WOOD, (wx + side_w * 31.0, 0.0, wz), (4.0, 14.0, 70.0), 0.35)
        for dx in (-28.0, 28.0):
            m.beam(WOOD, (wx + dx, 0.0, wz), (wx, 0.0, wz + 33.0), (3.4, 7.0))
            m.beam(WOOD, (wx + dx, 0.0, wz), (wx, 0.0, wz - 33.0), (3.4, 7.0))
        _grain_box(m, (wx, 0.0, wz), (60.0, 6.0, 3.2), 0.3)
        m.box(WOOD, (wx, 0.0, wz), (3.2, 6.0, 66.0), 0.3)
        for s1 in SIDES:
            for s2 in SIDES:
                m.beam(WOOD, (wx + s1 * 15.0, 0.0, wz), (wx, 0.0, wz + s2 * 18.0), (2.8, 6.0))
                m.tube(WOOD, [(wx + s1 * 31.0, -8.2, wz + s2 * 33.0), (wx + s1 * 31.0, 8.2, wz + s2 * 33.0)], 1.2, 6)

        # Mortised Song timber lantern hanger brackets on both wall faces beside moon gate (x=+/-214, y=+/-50, bottom z=286.0).
        lx = s * 214.0
        for face in SIDES:
            m.box(WOOD, (lx, face * (depth / 2.0 + 13.0), 296.0), (11.0, 30.0, 8.0), 0.5)
            m.beam(WOOD, (lx, face * (depth / 2.0), 270.0), (lx, face * (depth / 2.0 + 9.0), 294.0), 5.5)
            m.box(SCROLL, (lx, face * (depth / 2.0 + 2.0), 294.0), (18.0, 5.0, 16.0), 0.4)
            m.tube(WOOD, [(lx, face * 50.0, z) for z in (294.0, 289.0)], (2.6, 2.6), 8)
            _grain_box(m, (lx, face * 50.0, 289.0), (48.0, 12.0, 6.0), 0.4)

    # 4. Undulating Song wave-crest clay-tile wall cap (exact Y = +/-75.5, peak Z = 418.0 cm).
    cap_xs = _series(-w / 2.0, w / 2.0, 40)
    for s in SIDES:
        m.loft([_section(x, s * d * 0.21, d * 0.40, crest(x) - 4.0, crest(x) + 5.0) for x in cap_xs], COPING)
        m.tube(TILE, [(x, s * d * 0.37, crest(x) + 1.0) for x in cap_xs], 3.8, 8)
        for x in _series(-w / 2.0 + 9.0, w / 2.0 - 9.0, 38):
            m.tube(TILE, [(x, s * d * v, crest(x) + 16.0 * (1.0 - 2.0 * v) ** 2 + 4.0) for v in (0.0, 0.20, 0.36, 0.46)], 5.2, 8)
            m.tube(TILE, [(x, s * yy, crest(x) + 4.0) for yy in (0.41 * d, 0.50 * d)], 5.8, 8)
    # Central ridge roll peaking at exact Z = 418.0 over x = 0 (394 + 17.5 + 6.5 = 418.0).
    m.tube(TILE, [(x, 0.0, crest(x) + 17.5) for x in cap_xs], 6.5, 10)
    for s in SIDES:
        x_end = s * (w / 2.0 - 4.0)
        z_end = crest(x_end) + 17.5
        m.tube(
            TILE,
            [
                (s * (w / 2.0 - 18.0), 0.0, crest(s * (w / 2.0 - 18.0)) + 17.5),
                (x_end, 0.0, z_end + 8.0),
            ],
            (6.5, 4.0),
            8,
        )

    m.eye = ((-190, -520, 175), (0, 0, 178))
    m.inside = ((-130, 390, 175), (20, 0, 190))


def build_meshes(ctx: Dict[str, Any]) -> bool:
    """Build SubZone_C owned connective meshes; return True when handled."""
    stem = ctx["stem"]
    m = ctx["mesh"]
    if stem == "SM_Conn_MarketArcade_10":
        _build_cloister_pavilion(m)
        return True
    if stem == "SM_Conn_CivicFocal_05":
        _build_scholar_lotus_well(m)
        return True
    if stem == "SM_Conn_CourtyardWall_11":
        _build_moon_gate_wall_11(m)
        return True
    return False


# Explicit non-modulo Wave 2 SubZone_C stall & scene compositions (ARCH-006).
# Preserves exact canopy/steam flags: S4/S8/S12/S20/S21 tall canopies (h > 200 cm),
# S2/S6/S10/S14 low counter tables (h = 96 cm), 0 steam sources in SubZone_C.
SUBZONE_C_STALLS: Dict[str, Dict[str, Any]] = {
    "STL_D5_002": {
        "recipe": "WeaverSpoolCounter S2 G34",
        "pitch": (19560, -400, 266),
        "place_settings": {
            "S2": (
                ("T10", -44, 7, -11),
                ("C11", 18, -15, 19),
                ("O12", 52, 9, -21),
                ("I10", 12, 22, 8),
                ("C5", 60, -20, -6),
            ),
        },
        "back_stock": "P2",
        "ground_bearings": (1921.75, 1921.75),
    },
    "STL_D5_004": {
        "recipe": "IndigoLinenCanopy S4 A14",
        "pitch": (18900, 640, 266),
        "place_settings": {"A14": (
            ("T8", -24, 4, -9), ("I12", 17, -16, 12),
            ("C4", 32, 12, -8), ("C9", 6, 15, 16),
        )},
        "back_stock": "D6",
        "ground_bearings": (1935.0, 1935.0),
    },
    "STL_D5_006": {
        "recipe": "ScholarBrushTable S6 G41",
        "pitch": (18480, 680, 86),
        "place_settings": {
            "S6": (
                ("O15", -44, -6, 12),
                ("C15", 8, 9, -18),
                ("I11", 49, -7, 23),
                ("O2", -32, 23, -9),
                ("C1", 29, -23, 7),
            ),
        },
        "back_stock": "P4",
        "ground_bearings": (1935.0, 1935.0),
    },
    "STL_D5_008": {
        "recipe": "MountainTeaCanopy S8 G43 G16",
        "pitch": (19560, 1780, 266),
        "back_stock": "P5",
        "ground_bearings": (1948.0, 1948.0, 1948.0),
    },
    "STL_D5_010": {
        "recipe": "WickerBasketCounter S10 G45",
        "pitch": (18901, 1765, 86),
        "place_settings": {
            "S10": (
                ("T14", -43, 4, 9),
                ("I13", 14, -16, -12),
                ("C19", 49, 8, -24),
                ("C5", 9, 23, -7),
                ("I4", 57, -24, 6),
            ),
        },
        "back_stock": "D8",
        "ground_bearings": (1948.0, 1948.0),
    },
    "STL_D5_012": {
        "recipe": "CeladonBowlCanopy S12 A14",
        "pitch": (19620, 2320, 266),
        "place_settings": {
            "A14": (
                ("C14", -31, 6, -11),
                ("C19", 2, -14, 15),
                ("C21", 34, 6, -8),
                ("C4", 12, 16, 12),
            ),
        },
        "back_stock": "P7",
        "ground_bearings": (1957.0, 1952.5),
    },
    "STL_D5_014": {
        "recipe": "PersimmonOsmanthusCakeTable S14 G48",
        "pitch": (19080, 2760, 86),
        "place_settings": {
            "S14": (
                ("M11", -45, -8, -16),
                ("C21", 6, 7, 14),
                ("M13", 47, -5, 22),
                ("G31", -36, 19, -6),
                ("C9", 12, -21, 13),
                ("M7", 48, 24, -8),
            ),
        },
        "back_stock": "P9",
        "ground_bearings": (1961.25, 1961.25),
    },
    "STL_D5_020": {
        "recipe": "LowerBasketryStall S20 G44 G29",
        "pitch": (16162, 347, 86),
        "back_stock": "P3",
        "ground_bearings": (1586.0, 1587.75, 1588.75),
    },
    "STL_D5_021": {
        "recipe": "UpperScholarBonsai S21 G46 G32",
        "pitch": (22325, 1100, 88),
        "back_stock": "D1",
        "ground_bearings": (2329.75, 2332.0, 2333.0),
    },
}

SUBZONE_C_SCENES: Dict[str, Dict[str, Any]] = {
    "SCN_D5_48": {
        "recipe": "PourGardenManuscriptTea P15 A13 P16",
        "pitch": (20065, 1792, 266),
        "place_settings": {"A13": (
            ("C4", -51, 2, -12), ("C16", -24, -6, 17),
            ("M8", 7, 4, -8), ("O10", 49, -5, 11),
        )},
        "ground_bearings": (1952.5, 1948.1, 1948.1),
    },
    "SCN_D5_32": {
        "recipe": "WeaveReedBaskets D18 A22 P26",
        "pitch": (16264, -734, 94),
        "place_settings": {
            "A22": (
                ("T20", -20, 4, -14),
                ("I15", 24, -8, 18),
            ),
        },
        "ground_bearings": (1571.75, 1572.5, 1572.5),
    },
    "SCN_D5_33": {
        "recipe": "SetCloisterWeiqiTea P27 A25",
        "pitch": (18775, 331, 86),
        "place_settings": {
            "A25": (
                ("C20", -44, 6, 17),
                ("M14", -4, -3, -11),
                ("O19", 40, 2, -12),
            ),
        },
        "ground_bearings": (1930.5, 1930.5),
    },
    "SCN_D5_34": {
        "recipe": "RinseCourtWellLinen D23 P28 A26",
        "pitch": (19048, 2192, 86),
        "place_settings": {
            "A26": (
                ("T16", -20, 4, 12),
                ("I16", 24, -8, -19),
            ),
        },
        "ground_bearings": (1952.5, 1952.5, 1957.0),
    },
    "SCN_D5_35": {
        "recipe": "HangIndigoSkeins D25 A29 D21 P29",
        "pitch": (16020, 3080, 94),
        "place_settings": {
            "A29": (
                ("T12", -42, 1, -8),
                ("I17", 6, -7, 21),
                ("C18", 42, 3, -15),
            ),
        },
        "ground_bearings": (1620.0, 1620.0, 1620.25, 1620.25),
    },
    "SCN_D5_36": {
        "recipe": "TendSouthMoonAltar R14 P30 A1",
        "pitch": (20022, 4110, 270),
        "place_settings": {
            "A1": (
                ("C22", -36, 7, 14),
                ("M15", 2, -6, -16),
                ("O14", 36, 6, 19),
            ),
        },
        "ground_bearings": (1985.25, 1985.25, 1985.25),
    },
    "SCN_D5_37": {
        "recipe": "TrimUpperStoneBonsai P13 A5 D17",
        "pitch": (21863, 3043, 87),
        "place_settings": {
            "A5": (
                ("I18", -38, 6, -18),
                ("C16", 6, -7, 15),
                ("O17", 40, 2, -14),
            ),
        },
        "ground_bearings": (2360.75, 2360.75, 2360.5),
    },
}

# Explicit non-modulo SubZone_C 3-layer interior recipes for all 46 rooms
# across all 21 SubZone_C buildings (BLD_D5_023..027, 053..058, 084..088, 101..105).
# Columns: (main_or_counter_var, seat_var, shelf_var, work_var,
#           func_a, func_b, inc_a, inc_b, inc_c, inc_yaws)
_ROOM_RECIPES: Dict[str, Tuple[Any, ...]] = {
    # New SubZone_C buildings (BLD_D5_101..104 open storefronts + BLD_D5_105 stone-carver cottage)
    "BLD_D5_101_Sp_01": ("SM_Int_Furniture_11", "SM_Int_Furniture_14", "SM_Int_Furniture_16", "SM_Int_Furniture_19",
                         "SM_Int_Decor_08", "SM_Int_Decor_11", "SM_Trace_Textile_04", "SM_Trace_Personal_12",
                         "SM_Trace_Wear_03", (-15, 19, -11)),
    "BLD_D5_101_Sp_02": ("SM_Int_Furniture_07", "SM_Int_Furniture_08", "SM_Int_Furniture_10", "SM_Int_Furniture_05",
                         "SM_Int_Decor_02", "SM_Int_Decor_05", "SM_Trace_Textile_08", "SM_Trace_Document_08",
                         "SM_Trace_Wear_06", (17, -13, 22)),
    "BLD_D5_102_Sp_01": ("SM_Int_Furniture_17", "SM_Int_Furniture_20", "SM_Int_Furniture_22", "SM_Int_Furniture_19",
                         "SM_Int_Decor_09", "SM_Int_Decor_14", "SM_Trace_Textile_01", "SM_Trace_Ceramic_04",
                         "SM_Trace_Wear_08", (-19, 14, -16)),
    "BLD_D5_102_Sp_02": ("SM_Int_Furniture_01", "SM_Int_Furniture_02", "SM_Int_Furniture_04", "SM_Int_Furniture_05",
                         "SM_Int_Decor_04", "SM_Int_Decor_07", "SM_Trace_Document_03", "SM_Trace_Document_11",
                         "SM_Trace_Personal_04", (14, -21, 12)),
    "BLD_D5_103_Sp_01": ("SM_Int_Furniture_23", "SM_Int_Furniture_26", "SM_Int_Furniture_28", "SM_Int_Furniture_25",
                         "SM_Int_Decor_15", "SM_Int_Decor_18", "SM_Trace_Textile_05", "SM_Trace_Textile_09",
                         "SM_Trace_Personal_07", (-13, 21, -9)),
    "BLD_D5_103_Sp_02": ("SM_Int_Furniture_31", "SM_Int_Furniture_32", "SM_Int_Furniture_34", "SM_Int_Furniture_35",
                         "SM_Int_Decor_19", "SM_Int_Decor_21", "SM_Trace_Document_05", "SM_Trace_Document_09",
                         "SM_Trace_Ceramic_07", (21, -12, 15)),
    "BLD_D5_103_Sp_03": ("SM_Int_Furniture_19", "SM_Int_Furniture_14", "SM_Int_Furniture_16", "SM_Int_Furniture_17",
                         "SM_Int_Decor_11", "SM_Int_Decor_16", "SM_Trace_Meal_02", "SM_Trace_Ceramic_03",
                         "SM_Trace_Wear_04", (-17, 13, -19)),
    "BLD_D5_104_Sp_01": ("SM_Int_Furniture_05", "SM_Int_Furniture_08", "SM_Int_Furniture_10", "SM_Int_Furniture_01",
                         "SM_Int_Decor_06", "SM_Int_Decor_12", "SM_Trace_Document_02", "SM_Trace_Ceramic_01",
                         "SM_Trace_Personal_03", (16, -18, 11)),
    "BLD_D5_104_Sp_02": ("SM_Int_Furniture_37", "SM_Int_Furniture_38", "SM_Int_Furniture_40", "SM_Int_Furniture_41",
                         "SM_Int_Decor_22", "SM_Int_Decor_25", "SM_Trace_Ceramic_12", "SM_Trace_Document_10",
                         "SM_Trace_Wear_09", (-14, 17, -23)),
    "BLD_D5_105_Sp_01": ("SM_Int_Furniture_19", "SM_Int_Furniture_14", "SM_Int_Furniture_22", "SM_Int_Furniture_23",
                         "SM_Int_Decor_10", "SM_Int_Decor_14", "SM_Trace_Ceramic_08", "SM_Trace_Personal_05",
                         "SM_Trace_Wear_11", (19, -15, 13)),
    # Lower Hutong existing residences (BLD_D5_023..027)
    "BLD_D5_023_Sp_01": ("SM_Int_Furniture_01", "SM_Int_Furniture_02", "SM_Int_Furniture_04", "SM_Int_Furniture_05",
                         "SM_Int_Decor_03", "SM_Int_Decor_06", "SM_Trace_Document_01", "SM_Trace_Ceramic_02",
                         "SM_Trace_Wear_02", (-16, 14, -22)),
    "BLD_D5_023_Sp_02": ("SM_Int_Furniture_07", "SM_Int_Furniture_08", "SM_Int_Furniture_10", "SM_Int_Furniture_11",
                         "SM_Int_Decor_07", "SM_Int_Decor_10", "SM_Trace_Meal_01", "SM_Trace_Ceramic_05",
                         "SM_Trace_Wear_05", (18, -11, 14)),
    "BLD_D5_024_Sp_01": ("SM_Int_Furniture_07", "SM_Int_Furniture_20", "SM_Int_Furniture_16", "SM_Int_Furniture_17",
                         "SM_Int_Decor_12", "SM_Int_Decor_15", "SM_Trace_Document_04", "SM_Trace_Personal_02",
                         "SM_Trace_Wear_07", (-21, 12, -15)),
    "BLD_D5_024_Sp_02": ("SM_Int_Furniture_19", "SM_Int_Furniture_26", "SM_Int_Furniture_22", "SM_Int_Furniture_23",
                         "SM_Int_Decor_16", "SM_Int_Decor_19", "SM_Trace_Meal_03", "SM_Trace_Ceramic_10",
                         "SM_Trace_Personal_06", (12, -19, 17)),
    "BLD_D5_025_Sp_01": ("SM_Int_Furniture_25", "SM_Int_Furniture_32", "SM_Int_Furniture_28", "SM_Int_Furniture_29",
                         "SM_Int_Decor_20", "SM_Int_Decor_23", "SM_Trace_Document_06", "SM_Trace_Ceramic_11",
                         "SM_Trace_Wear_10", (-15, 22, -13)),
    "BLD_D5_025_Sp_02": ("SM_Int_Furniture_31", "SM_Int_Furniture_38", "SM_Int_Furniture_34", "SM_Int_Furniture_35",
                         "SM_Int_Decor_24", "SM_Int_Decor_27", "SM_Trace_Ceramic_14", "SM_Trace_Document_07",
                         "SM_Trace_Personal_08", (15, -17, 21)),
    "BLD_D5_026_Sp_01": ("SM_Int_Furniture_37", "SM_Int_Furniture_44", "SM_Int_Furniture_40", "SM_Int_Furniture_41",
                         "SM_Int_Decor_28", "SM_Int_Decor_31", "SM_Trace_Textile_02", "SM_Trace_Document_12",
                         "SM_Trace_Wear_12", (-18, 11, -16)),
    "BLD_D5_026_Sp_02": ("SM_Int_Furniture_43", "SM_Int_Furniture_02", "SM_Int_Furniture_46", "SM_Int_Furniture_47",
                         "SM_Int_Decor_32", "SM_Int_Decor_35", "SM_Trace_Ceramic_15", "SM_Trace_Personal_09",
                         "SM_Trace_Wear_13", (13, -18, 24)),
    "BLD_D5_026_Sp_03": ("SM_Int_Furniture_01", "SM_Int_Furniture_14", "SM_Int_Furniture_04", "SM_Int_Furniture_05",
                         "SM_Int_Decor_36", "SM_Int_Decor_39", "SM_Trace_Meal_04", "SM_Trace_Ceramic_16",
                         "SM_Trace_Wear_14", (-22, 14, -10)),
    "BLD_D5_027_Sp_01": ("SM_Int_Furniture_07", "SM_Int_Furniture_20", "SM_Int_Furniture_10", "SM_Int_Furniture_11",
                         "SM_Int_Decor_40", "SM_Int_Decor_43", "SM_Trace_Ceramic_17", "SM_Trace_Document_13",
                         "SM_Trace_Personal_10", (17, -14, 19)),
    "BLD_D5_027_Sp_02": ("SM_Int_Furniture_19", "SM_Int_Furniture_26", "SM_Int_Furniture_16", "SM_Int_Furniture_17",
                         "SM_Int_Decor_44", "SM_Int_Decor_47", "SM_Trace_Meal_05", "SM_Trace_Ceramic_18",
                         "SM_Trace_Wear_15", (-12, 19, -18)),
    # Mid-Terrace & HUB_D5_02 residences (BLD_D5_053..058 incl. relocated west-facing BLD_D5_057!)
    "BLD_D5_053_Sp_01": ("SM_Int_Furniture_19", "SM_Int_Furniture_32", "SM_Int_Furniture_22", "SM_Int_Furniture_23",
                         "SM_Int_Decor_01", "SM_Int_Decor_05", "SM_Trace_Textile_06", "SM_Trace_Document_14",
                         "SM_Trace_Wear_16", (15, -21, 12)),
    "BLD_D5_053_Sp_02": ("SM_Int_Furniture_25", "SM_Int_Furniture_38", "SM_Int_Furniture_28", "SM_Int_Furniture_29",
                         "SM_Int_Decor_08", "SM_Int_Decor_11", "SM_Trace_Textile_07", "SM_Trace_Personal_11",
                         "SM_Trace_Wear_17", (-19, 14, -15)),
    "BLD_D5_054_Sp_01": ("SM_Int_Furniture_31", "SM_Int_Furniture_44", "SM_Int_Furniture_34", "SM_Int_Furniture_35",
                         "SM_Int_Decor_13", "SM_Int_Decor_17", "SM_Trace_Textile_11", "SM_Trace_Ceramic_19",
                         "SM_Trace_Wear_18", (18, -11, 23)),
    "BLD_D5_054_Sp_02": ("SM_Int_Furniture_37", "SM_Int_Furniture_02", "SM_Int_Furniture_40", "SM_Int_Furniture_41",
                         "SM_Int_Decor_21", "SM_Int_Decor_25", "SM_Trace_Textile_13", "SM_Trace_Personal_13",
                         "SM_Trace_Wear_19", (-14, 22, -13)),
    "BLD_D5_054_Sp_03": ("SM_Int_Furniture_43", "SM_Int_Furniture_08", "SM_Int_Furniture_46", "SM_Int_Furniture_47",
                         "SM_Int_Decor_29", "SM_Int_Decor_33", "SM_Trace_Ceramic_20", "SM_Trace_Document_15",
                         "SM_Trace_Personal_15", (12, -17, 16)),
    "BLD_D5_055_Sp_01": ("SM_Int_Furniture_01", "SM_Int_Furniture_14", "SM_Int_Furniture_04", "SM_Int_Furniture_05",
                         "SM_Int_Decor_37", "SM_Int_Decor_41", "SM_Trace_Ceramic_22", "SM_Trace_Meal_06",
                         "SM_Trace_Wear_20", (-21, 15, -14)),
    "BLD_D5_055_Sp_02": ("SM_Int_Furniture_07", "SM_Int_Furniture_20", "SM_Int_Furniture_10", "SM_Int_Furniture_11",
                         "SM_Int_Decor_42", "SM_Int_Decor_46", "SM_Trace_Personal_16", "SM_Trace_Textile_14",
                         "SM_Trace_Ceramic_23", (16, -14, 18)),
    "BLD_D5_056_Sp_01": ("SM_Int_Furniture_07", "SM_Int_Furniture_26", "SM_Int_Furniture_16", "SM_Int_Furniture_17",
                         "SM_Int_Decor_02", "SM_Int_Decor_06", "SM_Trace_Ceramic_24", "SM_Trace_Meal_07",
                         "SM_Trace_Wear_21", (-17, 13, -21)),
    "BLD_D5_056_Sp_02": ("SM_Int_Furniture_19", "SM_Int_Furniture_32", "SM_Int_Furniture_22", "SM_Int_Furniture_23",
                         "SM_Int_Decor_09", "SM_Int_Decor_13", "SM_Trace_Meal_08", "SM_Trace_Ceramic_25",
                         "SM_Trace_Wear_22", (14, -22, 11)),
    "BLD_D5_056_Sp_03": ("SM_Int_Furniture_25", "SM_Int_Furniture_38", "SM_Int_Furniture_28", "SM_Int_Furniture_29",
                         "SM_Int_Decor_16", "SM_Int_Decor_20", "SM_Trace_Document_17", "SM_Trace_Personal_17",
                         "SM_Trace_Wear_23", (-15, 19, -12)),
    "BLD_D5_057_Sp_01": ("SM_Int_Furniture_31", "SM_Int_Furniture_44", "SM_Int_Furniture_34", "SM_Int_Furniture_35",
                         "SM_Int_Decor_23", "SM_Int_Decor_27", "SM_Trace_Ceramic_26", "SM_Trace_Meal_09",
                         "SM_Trace_Document_18", (19, -13, 15)),
    "BLD_D5_057_Sp_02": ("SM_Int_Furniture_37", "SM_Int_Furniture_02", "SM_Int_Furniture_40", "SM_Int_Furniture_41",
                         "SM_Int_Decor_30", "SM_Int_Decor_34", "SM_Trace_Textile_15", "SM_Trace_Personal_18",
                         "SM_Trace_Wear_24", (-13, 18, -16)),
    "BLD_D5_058_Sp_01": ("SM_Int_Furniture_43", "SM_Int_Furniture_08", "SM_Int_Furniture_46", "SM_Int_Furniture_47",
                         "SM_Int_Decor_38", "SM_Int_Decor_42", "SM_Trace_Ceramic_27", "SM_Trace_Meal_10",
                         "SM_Trace_Wear_25", (16, -15, 22)),
    "BLD_D5_058_Sp_02": ("SM_Int_Furniture_01", "SM_Int_Furniture_14", "SM_Int_Furniture_04", "SM_Int_Furniture_05",
                         "SM_Int_Decor_45", "SM_Int_Decor_48", "SM_Trace_Textile_16", "SM_Trace_Personal_19",
                         "SM_Trace_Wear_26", (-18, 12, -14)),
    # Upper Ridge residences (BLD_D5_084..088)
    "BLD_D5_084_Sp_01": ("SM_Int_Furniture_07", "SM_Int_Furniture_20", "SM_Int_Furniture_10", "SM_Int_Furniture_11",
                         "SM_Int_Decor_03", "SM_Int_Decor_07", "SM_Trace_Document_20", "SM_Trace_Personal_20",
                         "SM_Trace_Wear_27", (13, -16, 19)),
    "BLD_D5_084_Sp_02": ("SM_Int_Furniture_19", "SM_Int_Furniture_26", "SM_Int_Furniture_16", "SM_Int_Furniture_17",
                         "SM_Int_Decor_10", "SM_Int_Decor_14", "SM_Trace_Meal_11", "SM_Trace_Ceramic_28",
                         "SM_Trace_Wear_28", (-16, 17, -11)),
    "BLD_D5_085_Sp_01": ("SM_Int_Furniture_19", "SM_Int_Furniture_32", "SM_Int_Furniture_22", "SM_Int_Furniture_23",
                         "SM_Int_Decor_17", "SM_Int_Decor_21", "SM_Trace_Document_21", "SM_Trace_Medicine_02",
                         "SM_Trace_Wear_29", (21, -12, 14)),
    "BLD_D5_085_Sp_02": ("SM_Int_Furniture_25", "SM_Int_Furniture_38", "SM_Int_Furniture_28", "SM_Int_Furniture_29",
                         "SM_Int_Decor_24", "SM_Int_Decor_28", "SM_Trace_Document_22", "SM_Trace_Ceramic_29",
                         "SM_Trace_Personal_21", (-14, 21, -17)),
    "BLD_D5_086_Sp_01": ("SM_Int_Furniture_31", "SM_Int_Furniture_44", "SM_Int_Furniture_34", "SM_Int_Furniture_35",
                         "SM_Int_Decor_31", "SM_Int_Decor_35", "SM_Trace_Document_23", "SM_Trace_Personal_22",
                         "SM_Trace_Wear_30", (17, -13, 21)),
    "BLD_D5_086_Sp_02": ("SM_Int_Furniture_37", "SM_Int_Furniture_02", "SM_Int_Furniture_40", "SM_Int_Furniture_41",
                         "SM_Int_Decor_39", "SM_Int_Decor_43", "SM_Trace_Ceramic_30", "SM_Trace_Medicine_04",
                         "SM_Trace_Wear_31", (-19, 15, -12)),
    "BLD_D5_087_Sp_01": ("SM_Int_Furniture_43", "SM_Int_Furniture_08", "SM_Int_Furniture_46", "SM_Int_Furniture_47",
                         "SM_Int_Decor_44", "SM_Int_Decor_47", "SM_Trace_Document_24", "SM_Trace_Personal_23",
                         "SM_Trace_Wear_32", (15, -18, 12)),
    "BLD_D5_087_Sp_02": ("SM_Int_Furniture_01", "SM_Int_Furniture_14", "SM_Int_Furniture_04", "SM_Int_Furniture_05",
                         "SM_Int_Decor_04", "SM_Int_Decor_08", "SM_Trace_Personal_24", "SM_Trace_Ceramic_31",
                         "SM_Trace_Medicine_06", (-12, 16, -21)),
    "BLD_D5_087_Sp_03": ("SM_Int_Furniture_07", "SM_Int_Furniture_20", "SM_Int_Furniture_10", "SM_Int_Furniture_11",
                         "SM_Int_Decor_12", "SM_Int_Decor_16", "SM_Trace_Document_16", "SM_Trace_Ceramic_32",
                         "SM_Trace_Medicine_08", (18, -14, 16)),
    "BLD_D5_088_Sp_01": ("SM_Int_Furniture_31", "SM_Int_Furniture_26", "SM_Int_Furniture_16", "SM_Int_Furniture_17",
                         "SM_Int_Decor_18", "SM_Int_Decor_22", "SM_Trace_Document_19", "SM_Trace_Medicine_03",
                         "SM_Trace_Wear_09", (-15, 22, -13)),
    "BLD_D5_088_Sp_02": ("SM_Int_Furniture_19", "SM_Int_Furniture_32", "SM_Int_Furniture_22", "SM_Int_Furniture_23",
                         "SM_Int_Decor_26", "SM_Int_Decor_30", "SM_Trace_Meal_12", "SM_Trace_Ceramic_09",
                         "SM_Trace_Wear_05", (14, -19, 17)),
}


def _env(variant: str, offset: Tuple[float, float, float], yaw: int, catalog: Dict[str, Any]) -> Tuple[float, ...]:
    x, y, z = offset
    w, d, h = catalog[variant]["spanCm"]
    if yaw % 180:
        w, d = d, w
    return (x - w / 2.0, y - d / 2.0, z, x + w / 2.0, y + d / 2.0, z + h)


def _overlaps_box(a: Tuple[float, ...], b: Tuple[float, ...]) -> bool:
    return all(max(a[i], b[i]) < min(a[i + 3], b[i + 3]) - 0.001 for i in range(3))


def _place_in_room(
    variant: str,
    yaws: Tuple[int, ...],
    room_box: Tuple[float, ...],
    blocked: list,
    catalog: Dict[str, Any],
    *,
    prefer_front: bool = False,
    prefer_west: bool = False,
    reserve_fixture_pad: bool = False,
) -> Tuple[Tuple[float, float, float], int] | None:
    """Deterministic greedy placement inside room clearBox respecting corridor & exclusions."""
    x0, y0, _, x1, y1, _ = room_box
    ys_front = list(range(int(y0) + 28, int(y1) - 24, 12))
    ys = ys_front if prefer_front else list(reversed(ys_front))
    xs_east = list(range(int(x1) - 24, 108, -12))
    xs_west = list(range(int(x0) + 24, -108, 12))
    xs = (xs_west + xs_east) if prefer_west else (xs_east + xs_west)
    extra = list(blocked)
    if reserve_fixture_pad:
        extra.append((x0, y0, 0, x0 + 96, y0 + 180, 340))
    for yaw in yaws:
        w, d, _ = catalog[variant]["spanCm"]
        if yaw % 180:
            w, d = d, w
        for y in ys:
            if y - d / 2.0 < y0 + 2.0 or y + d / 2.0 > y1 - 2.0:
                continue
            for x in xs:
                if x - w / 2.0 < x0 + 2.0 or x + w / 2.0 > x1 - 2.0:
                    continue
                if x - w / 2.0 < 100.0 and x + w / 2.0 > -100.0:
                    continue
                env = _env(variant, (float(x), float(y), 0.0), yaw, catalog)
                if not any(_overlaps_box(env, other) for other in extra):
                    return (float(x), float(y), 0.0), yaw
    return None


def _compose_subzone_c_room(
    space: Dict[str, Any],
    lot: Dict[str, Any],
    catalog: Dict[str, Any],
    bounds_probe: Any = None,
) -> list:
    """Build explicit 3-layer room furnishings for one SubZone_C room."""
    import build_shuangjin_interiors as bi

    spec = _ROOM_RECIPES[space["id"]]
    main_var, seat_var, shelf_var, work_var, func_a, func_b, inc_a, inc_b, inc_c, inc_yaws = spec
    room_box = tuple(v - space["anchorCm"][i % 3] for i, v in enumerate(space["clearBoxCm"]))
    excl = list(bi.exclusion_boxes(space, lot))
    blocked = list(excl)
    if space["id"] == "BLD_D5_055_Sp_01":
        # Reserve the front scholar-well courtyard bay so SideStation stays in the main hall
        # and floor_fixture clears ScholarWell_BrushTable & ScholarWell_Bonsai.
        blocked.append((140.0, -400.0, 0.0, 420.0, -140.0, 340.0))
    items = []
    placed_env: Dict[str, Tuple[float, ...]] = {}

    def top_z(variant: str) -> float:
        if callable(bounds_probe):
            val = bounds_probe(variant)
            if val is not None:
                return float(val)
        return float(catalog[variant]["spanCm"][2])

    def add_ground(
        item_id: str,
        variant: str,
        yaws: Tuple[int, ...],
        *,
        prefer_front: bool = False,
        prefer_west: bool = False,
        reserve_pad: bool = False,
    ) -> Dict[str, Any] | None:
        hit = _place_in_room(
            variant,
            yaws,
            room_box,
            blocked,
            catalog,
            prefer_front=prefer_front,
            prefer_west=prefer_west,
            reserve_fixture_pad=reserve_pad,
        )
        if hit is None and reserve_pad:
            hit = _place_in_room(
                variant,
                yaws,
                room_box,
                blocked,
                catalog,
                prefer_front=prefer_front,
                prefer_west=prefer_west,
                reserve_fixture_pad=False,
            )
        if hit is None:
            return None
        pos, yaw = hit
        obj = {
            "id": item_id,
            "variant": variant,
            "offsetCm": [int(round(pos[0])), int(round(pos[1])), 0],
            "yawDeg": yaw,
            "supportId": "Ground",
            "layer": "Primary",
        }
        env = _env(variant, pos, yaw, catalog)
        blocked.append(env)
        placed_env[item_id] = env
        items.append(obj)
        return obj

    def add_on_top(
        parent: Dict[str, Any],
        item_id: str,
        variant: str,
        dx: float,
        dy: float,
        layer: str,
        rel_yaw: int = 0,
    ) -> Dict[str, Any] | None:
        p_env = placed_env[parent["id"]]
        cw, cd, ch = catalog[variant]["spanCm"]
        final_yaw = (parent["yawDeg"] + rel_yaw) % 360
        rad = math.radians(final_yaw)
        cos_a, sin_a = abs(math.cos(rad)), abs(math.sin(rad))
        bi_w, bi_d = (cd, cw) if final_yaw % 180 else (cw, cd)
        ew = max(cw * cos_a + cd * sin_a, bi_w)
        ed = max(cw * sin_a + cd * cos_a, bi_d)
        cx = float(round(max(p_env[0] + ew / 2.0 + 4.5, min(p_env[3] - ew / 2.0 - 4.5, parent["offsetCm"][0] + dx))))
        cy = float(round(max(p_env[1] + ed / 2.0 + 4.5, min(p_env[4] - ed / 2.0 - 4.5, parent["offsetCm"][1] + dy))))
        tz = top_z(parent["variant"])
        env = (cx - ew / 2.0, cy - ed / 2.0, tz, cx + ew / 2.0, cy + ed / 2.0, tz + ch)
        if env[0] < p_env[0] + 3.5 or env[3] > p_env[3] - 3.5 or env[1] < p_env[1] + 3.5 or env[4] > p_env[4] - 3.5:
            return None
        if env[5] > room_box[5]:
            return None
        if any(_overlaps_box((env[0] - 1.0, env[1] - 1.0, env[2], env[3] + 1.0, env[4] + 1.0, env[5]), prev) for prev in placed_env.values()):
            return None
        obj = {
            "id": item_id,
            "variant": variant,
            "offsetCm": [int(cx), int(cy), tz],
            "yawDeg": final_yaw,
            "supportId": parent["id"],
            "layer": layer,
        }
        placed_env[item_id] = env
        items.append(obj)
        return obj

    is_gf = space["floor"] == 0
    if space["hasOpenFrontCounter"]:
        counter = add_ground("Counter", main_var, (0, 90, 180, -90), prefer_front=True, reserve_pad=is_gf)
        if counter is None:
            counter = add_ground("Counter", "SM_Int_Furniture_05", (0, 90, 180, -90), prefer_front=True)
        add_ground("Shelves", shelf_var, (90, -90, 0, 180), prefer_front=False, prefer_west=False, reserve_pad=is_gf)
        bench = add_ground("WorkBench", work_var, (90, -90, 0, 180), prefer_front=False, prefer_west=True, reserve_pad=is_gf)
        add_ground("Seat", seat_var, (0, 90, 180, -90), prefer_front=True, prefer_west=False, reserve_pad=is_gf)
        if counter is not None:
            add_on_top(counter, "TradeWares", func_a, -22, 0, "Functional", 0)
            add_on_top(counter, "FrontSample", inc_a, 24, 4, "Incidental", inc_yaws[0])
        if bench is not None:
            add_on_top(bench, "WorkTools", func_b, -28, 0, "Functional", 0)
            add_on_top(bench, "WorkDetail", inc_b, 26, 6, "Incidental", inc_yaws[1])
            add_on_top(bench, "WorkNote", inc_c, 26, -18, "Incidental", inc_yaws[2])
        elif counter is not None:
            add_on_top(counter, "FrontDetail", inc_b, 2, -6, "Incidental", inc_yaws[1])
    else:
        table = add_ground("MainTable", main_var, (0, 90, 180, -90), prefer_front=False, prefer_west=False, reserve_pad=is_gf)
        if table is None:
            table = add_ground("MainTable", "SM_Int_Furniture_05", (0, 90, 180, -90), prefer_front=False)
        add_ground("Seat", seat_var, (0, 90, 180, -90), prefer_front=False, prefer_west=False, reserve_pad=is_gf)
        add_ground("Shelves", shelf_var, (90, -90, 0, 180), prefer_front=False, prefer_west=True, reserve_pad=is_gf)
        secondary = add_ground("SideStation", work_var, (90, -90, 0, 180), prefer_front=True, prefer_west=False, reserve_pad=is_gf)
        if table is not None:
            add_on_top(table, "StationTools", func_a, -36, 0, "Functional", 0)
            add_on_top(table, "ActivityA", inc_a, 28, 12, "Incidental", inc_yaws[0])
            add_on_top(table, "ActivityB", inc_b, 32, -16, "Incidental", inc_yaws[1])
        if secondary is not None:
            add_on_top(secondary, "SideTools", func_b, -24, 0, "Functional", 0)
            add_on_top(secondary, "SideTrace", inc_c, 26, 4, "Incidental", inc_yaws[2])
        elif table is not None:
            add_on_top(table, "ActivityC", inc_c, 0, -18, "Incidental", inc_yaws[2])

        # Keep a cup and the household's unfinished work within reach. Use
        # the same occupied envelopes as the original setting on narrow desks.
        if table is not None and "BLD_D5_053" <= space["buildingId"] <= "BLD_D5_092":
            for dx, dy in ((0, -25), (6, 25), (-55, 26), (56, -24)):
                if add_on_top(table, "LastSip", "SM_Trace_Ceramic_09", dx, dy, "Incidental"):
                    break
            for dx, dy in ((-4, 24), (34, -22), (-39, 20), (56, 19)):
                if add_on_top(table, "Unfinished", inc_c, dx, dy, "Incidental", inc_yaws[2]):
                    break

    return items


def build_room_specs(layout: Dict[str, Any], bounds_probe: Any = None) -> Dict[str, Any]:
    """Return explicit 3-layer interior recipes for all 46 SubZone_C rooms."""
    specs: Dict[str, Any] = {}
    for space in layout["Spaces"]:
        sid = space["id"]
        if sid not in _ROOM_RECIPES:
            continue
        specs[sid] = (
            lambda sp, lt, cat, _probe=bounds_probe: _compose_subzone_c_room(sp, lt, cat, _probe)
        )
    return specs


def build_stall_and_scene_specs(layout: Dict[str, Any], terrain_probe: Any = None) -> Dict[str, Dict[str, Any]]:
    """Return explicit non-modulo stall, scene, and measured ground-bearing recipes for SubZone_C."""
    _ = (layout, terrain_probe)
    bearings: Dict[str, Any] = {
        "STL_D5_002_Stock": 1921.75,
        "STL_D5_008_Stock": 1948.0,
        "STL_D5_010_Stock": 1948.0,
        "STL_D5_012_Stock": 1957.0,
        "STL_D5_014_Stock": 1961.25,
        "STL_D5_020_Stock": 1584.5,
        "STL_D5_021_Stock": 2334.25,
    }
    for group in (SUBZONE_C_STALLS, SUBZONE_C_SCENES):
        for item_id, spec in group.items():
            if "ground_bearings" in spec:
                bearings[item_id] = spec["ground_bearings"]
    return {
        "stalls": {k: dict(v) for k, v in SUBZONE_C_STALLS.items()},
        "scenes": {k: dict(v) for k, v in SUBZONE_C_SCENES.items()},
        "ground_bearings": bearings,
    }


def build_site_items(plan: Any) -> None:
    """Place SubZone_C CloisterCourt_* dry under-rafter props, cloister/moon-gate lanterns & bamboo-garden incense."""
    # 1. Hillside Scholar & Weaver Cloister Pavilion (CONN_D5_079, SM_Conn_MarketArcade_10, dry=True):
    #    Warm hanging lanterns seated flush against hanger rails (z = 362.0) and dry under-rafter
    #    weiqi table / celadon tea cups / folded fan & scholar scrolls on z = 56.0 cm cypress cloister benches.
    if "CONN_D5_079" in plan.rows:
        pav = plan.site_items(5, "CloisterCourt", "CONN_D5_079", "Conn_MarketArcade_10", dry=True)
        pav("NorthLantern", "Light_StreetLantern_01", (-224, 152, 362.0))
        pav("SouthLantern", "Light_StreetLantern_05", (224, 152, 362.0))
        pav("UphillLantern", "Light_StreetLantern_01", (0, -152, 362.0))
        # Dry under-rafter weiqi / tea / weaver vignette on uphill (-Y) central & outer benches (top Z = 56.0 cm).
        pav("FoldedFan", "Trace_Personal_04", (-56, -158, 56.0), 28)
        pav("WeiqiFolio", "Trace_Document_05", (-16, -168, 56.0), -12)
        pav("CeladonTeapot", "Trace_Ceramic_04", (22, -162, 56.0), 19)
        pav("CeladonCupA", "Trace_Ceramic_09", (50, -170, 56.0), -18)
        pav("CeladonCupB", "Trace_Ceramic_02", (-218, -166, 56.0), 23)
        pav("SouthBenchScroll", "Trace_Document_08", (214, -166, 56.0), -15)
        pav("SilkSwatch", "Trace_Textile_04", (-232, 178, 56.0), -12)
        pav("TeaFlask", "Trace_Ceramic_05", (220, 176, 56.0), 16)

    # DEC-144 keeps the survey at Z 1941. The courtyard kit replaces the
    # street here. Its collision and visible timber floor both top at 1939.
    if "CONN_D5_053" in plan.rows:
        anchor = plan.rows["CONN_D5_053"]
        court = plan.rows["BLD_D5_055"]
        floor = court["locationCm"][2]
        anchor["offsetCm"][2] += floor - anchor["locationCm"][2]
        anchor["locationCm"][2] = floor
        well = plan.site_items(5, "ScholarWell", "CONN_D5_053", "Conn_CivicFocal_05")
        well("WellCup", "Trace_Ceramic_02", (-76, -76, 10.9), 22)
        well("WellRope", "Trace_Personal_07", (76, -76, 10.9), -18)
        # The writing ledge faces the court, clear of the gate, stair path,
        # room SideStation, and east-wall floor lamp.
        on_floor = plan.site_items(5, "ScholarWell", "CONN_D5_053", "Conn_CivicFocal_05", court["id"])
        on_floor("Bonsai", "Trade_Garden_05", (-150, -15, 0), 14)
        desk = on_floor("BrushTable", "Trade_Amenity_02", (-248, -50, 0))
        well("OpenLeaf", "Trace_Document_03", (-20, 6, 88), -8, support=desk)
        well("Brush", "Trace_Personal_10", (-15, -19, 88), 11, support=desk)
        well("InkCup", "Trace_Ceramic_02", (24, 3, 88), 18, support=desk)

    # 2. Second Moon Gate & Bamboo Court (CONN_D5_017, SM_Conn_CourtyardWall_11):
    #    Flanking street & courtyard lanterns (z = 286.0) + bamboo-garden incense brazier (M12 motion anchor!)
    #    welcoming players up LNK_D5_SouthMoonGateSteps toward west-facing BLD_D5_057.
    if "CONN_D5_017" in plan.rows:
        gate = plan.site_items(5, "SouthMoonGate", "CONN_D5_017", "Conn_CourtyardWall_11")
        gate("NorthLantern", "Light_StreetLantern_01", (-214, -50, 286.0))
        gate("SouthLantern", "Light_StreetLantern_05", (214, -50, 286.0))
        gate("CourtLanternN", "Light_StreetLantern_05", (-214, 50, 286.0))
        gate("CourtLanternS", "Light_StreetLantern_01", (214, 50, 286.0))
        # Bamboo-garden incense anchor on the courtyard-side flagstone ledge beside CONN_D5_017.
        court = plan.site_items(5, "SouthMoonGate", "CONN_D5_017", "Conn_CourtyardWall_11", "Street_D5")
        brazier = court("IncenseBrazier", "Trade_Ritual_03", (228, 108, -0.34), -17)
        if "M12" not in brazier["motionIds"]:
            brazier["motionIds"].append("M12")
        brazier["sourceId"] = brazier["id"]
        court("CourtBroom", "Trade_Domestic_04", (-224, 96, 6.2), 26)

    # 3. Scholar Court Climb Moon Gate (CONN_D5_080, SM_Conn_CourtyardWall_11):
    #    Warm pair of lanterns illuminating LNK_D5_ScholarCourtClimb approach at dusk & night.
    if "CONN_D5_080" in plan.rows:
        climb_gate = plan.site_items(5, "ClimbMoonGate", "CONN_D5_080", "Conn_CourtyardWall_11")
        climb_gate("WestLantern", "Light_StreetLantern_01", (-214, -50, 286.0))
        climb_gate("EastLantern", "Light_StreetLantern_05", (214, -50, 286.0))


def get_cycles_cameras() -> Dict[str, Dict[str, Any]]:
    """Return locked Cycles critique cameras for SubZone_C (C5/C6, reverse, 2-3 m detail, threshold, plan, 18:30, 23:00)."""
    return {
        "C5_SubZone_C_Court": {
            "locationCm": (19150, -650, 2145),
            "targetCm": (19320, 950, 2085),
            "lensMm": 24,
            "time": "11:00",
        },
        "C5_SubZone_C_Court_Reverse": {
            "locationCm": (19180, 2050, 2165),
            "targetCm": (19260, 250, 2095),
            "lensMm": 26,
            "time": "11:00",
        },
        "C5_Cloister_Detail": {
            "locationCm": (19210, -140, 2105),
            "targetCm": (19485, 220, 2015),
            "lensMm": 35,
            "time": "11:00",
        },
        "D5_C4_SubZone_B": {
            "locationCm": (18100, 300, 2320),
            "targetCm": (19500, 1200, 2160),
            "lensMm": 23.46,
            "time": "11:00",
        },
        "C5_ScholarWell_Detail": {
            "locationCm": (19845, 1230, 2109),
            "targetCm": (19628, 1000, 1995),
            "lensMm": 23,
            "time": "11:00",
        },
        "D5C_TeaCanopy_008": {
            "locationCm": (19180, 1760, 2110),
            "targetCm": (19625, 1775, 2040),
            "lensMm": 28,
            "time": "11:00",
        },
        "C6_SubZone_C_Gate2": {
            "locationCm": (18780, 4620, 2170),
            "targetCm": (19850, 4450, 2150),
            "lensMm": 23,
            "time": "11:00",
        },
        "C6_Gate2_Threshold": {
            "locationCm": (20180, 4430, 2155),
            "targetCm": (19420, 4450, 2165),
            "lensMm": 24,
            "time": "11:00",
        },
        "SubZone_C_Plan": {
            "locationCm": (17250, 1400, 5650),
            "targetCm": (19550, 1600, 1980),
            "lensMm": 28,
            "time": "11:00",
        },
        "C5_SubZone_C_Court_Dusk": {
            "locationCm": (19150, -650, 2145),
            "targetCm": (19320, 950, 2085),
            "lensMm": 24,
            "time": "18:30",
        },
        "C5_SubZone_C_Court_Night": {
            "locationCm": (19150, -650, 2145),
            "targetCm": (19320, 950, 2085),
            "lensMm": 24,
            "time": "23:00",
        },
    }
