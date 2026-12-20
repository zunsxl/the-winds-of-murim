"""Wave 2 D2 SubZone_E plugin hook (North Border Cartway & Shrine-Foot Terraces; ARCH-010).

Owns exclusively:
- Connective FBXs:
  * SM_Conn_MasonryRetain_12 (South Hillside & East Terrace, shared with D1/D3/D4/D6)
  * SM_Conn_MarketArcade_09 (CONN_D2_069 Shrine-Foot Rest Pavilion & retaining plinth, ART-033)
  * SM_Conn_MasonryRetain_08 (CONN_D2_046 & SouthCanal_Pit carved Song curbed tree pit)
  * SM_Conn_CourtyardWall_08 (CONN_D2_014 & CONN_D2_070 West Moon-Gate Terrace Pocket Garden)
- 3-layer interior recipes for BLD_D2_046..057, 070..081, 096..097, 099..101 (51 rooms)
- Non-modulo compositions for STL_D2_099..100, 111..112 and SCN_D2_43..44, 55..56
- SubZone_E site items, hanging lanterns & Shrine-Foot incense anchor (M12)
- Locked Cycles critique cameras anchored on C10_ShrineFoot, V10/V6, V4 & 18:30/23:00 lighting
"""

from __future__ import annotations

import math
from typing import Any, Dict, Tuple

SUBZONE_ID = "e"
OWNED_CONNECTIVES: Tuple[str, ...] = (
    "SM_Conn_MasonryRetain_12",
    "SM_Conn_MarketArcade_09",
    "SM_Conn_MasonryRetain_08",
    "SM_Conn_CourtyardWall_08",
)
OWNED_LANDMARKS: Tuple[str, ...] = ()

SIDES = (-1, 1)
WOOD = "TimberWrap"
STONE = "ConnectiveStoneClamp"
PLASTER = "WeatheredPlasterClamp"
TILE = "RoofTileWrap"
SOIL = "SoilWrap"
PLAIN = (STONE, (0.01, 0.259, 0.99, 0.491))
SCROLL = (STONE, (0.01, 0.009, 0.99, 0.241))
BED = (STONE, (0.01, 0.509, 0.99, 0.99))
LIME = (PLASTER, (0.01, 0.134, 0.99, 0.991))
COPING = (PLASTER, (0.01, 0.009, 0.99, 0.115))
FLAG = ("CurvedFlagstoneClamp", (0.197, 0.39, 0.803, 0.473))


def _series(start: float, end: float, count: int):
    return [start + (end - start) * j / count for j in range(count + 1)]


def _section(x: float, y: float, width: float, bottom: float, top: float):
    return [
        (x, y - width / 2, bottom),
        (x, y + width / 2, bottom),
        (x, y + width / 2, top),
        (x, y - width / 2, top),
    ]


def _grain_box(m: Any, center: Tuple[float, float, float], size: Tuple[float, float, float],
               bevel: float = 0.8, *, solid: bool = False) -> None:
    """Timber member with UV grain turned along its longest horizontal axis."""
    start = len(m.uvs)
    m.box(WOOD, center, size, bevel, solid=solid)
    if size[0] > max(size[1], size[2]) or size[1] > max(size[0], size[2]):
        m.uvs[start:] = [(-v, u) for u, v in m.uvs[start:]]


def _oct_column(m: Any, x: float, y: float, r: float, base_z: float, top_z: float) -> None:
    """Sculpted Song lotus-drum limestone plinth + tapered octagonal timber shaft."""
    # Stepped carved stone shoe (square footing -> scroll drum -> molded collar).
    m.box(BED, (x, y, base_z + 5.0), (2 * r * 1.62, 2 * r * 1.62, 10.0), 1.4, solid=True)
    m.box(PLAIN, (x, y, base_z + 15.0), (2 * r * 1.42, 2 * r * 1.42, 10.0), 1.5, solid=True)
    m.box(SCROLL, (x, y, base_z + 25.0), (2 * r * 1.24, 2 * r * 1.24, 10.0), 1.3, solid=True)
    m.box(PLAIN, (x, y, base_z + 34.0), (2 * r * 1.32, 2 * r * 1.32, 8.0), 1.2, solid=True)
    # Tapered 16-sided Song timber column with entasis collar.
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
                m.box(WOOD, (x + dx, y + dy, base + 13.0 * scale), (16.0 * scale, 16.0 * scale, 8.0 * scale), 0.9)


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
    # Mortise peg locking the brace into the post cheek.
    m.tube(WOOD, [(x_post + hand * 54.0, y - 6.5, head_z - 22.0), (x_post + hand * 54.0, y + 6.5, head_z - 22.0)], 1.8, 8)


def _pavilion_roof(m: Any, width: float, depth: float, eave: float, peak: float, hip: float = 0.24) -> None:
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
                [[point(u, t, dz) for t, dz in ((a, -7.5), (b, -7.5), (b, 0.0), (a, 0.0))]
                 for u in _series(-1.0, 1.0, 18)],
                TILE,
            )
        # Concave pan-and-cover tile rolls + drip-edge eaves tiles + exposed rafters.
        tile_cols = math.ceil(width / 18.0)
        for j, u in enumerate(_series(-0.975, 0.975, tile_cols)):
            m.tube(TILE, [point(u, v * 0.978) for v in vs], 4.0, 8)
            m.tube(TILE, [point(u, v) for v in (side * 0.935, side * 0.986)], 4.9, 10)
            if j % 2 == 0:
                m.tube(WOOD, [point(u, v * 0.97, -12.5) for v in vs], 5.6, 8)
        # Eaves fascia purlin & hip verge roll.
        m.tube(WOOD, [point(u, side * 0.90, -12.5) for u in _series(-0.99, 0.99, 20)], 6.8, 8)
        m.tube(TILE, [point(side * 0.974, v, 3.0) for v in _series(-0.97, 0.97, 18)], 5.8, 8)

    # Central ridge roll + sculpted chiwen upturned ridge finials hitting exact peak Z.
    m.tube(TILE, [point(u, 0.0, 2.0) for u in _series(-0.975, 0.975, 24)], 7.6, 10)
    for side in SIDES:
        # Crown ridge finial reaches exact peak (553.0 cm).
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
    # True oriented roof collision plates strictly above eave (never spanning walk void).
    for a, b in zip(_series(-1.0, 1.0, 6), _series(-1.0, 1.0, 6)[1:]):
        m.beam(WOOD, point(0.0, a, -11.0), point(0.0, b, -11.0), (width * 0.78, 9.0), solid=True)


def _build_shrine_foot_pavilion(m: Any) -> None:
    """SM_Conn_MarketArcade_09 (CONN_D2_069): Shrine-Foot Rest Pavilion & Dressed Retaining Terrace.

    Bounds contract: [-420, -260, -48] to [420, 260, 553] cm; headroomClearCm = 360.
    LINT-ART-11 guard: ZERO render vertices or UBX hulls inside |y| < 100 and 5 < z < 360 cm.
    """
    w, d, _ = m.row["spanCm"]  # 840, 520, 601
    low_z = float(m.row["boundsCm"][2])  # -48.0
    high_z = float(m.row["boundsCm"][5])  # 553.0
    eave = 436.0
    posts = (-336.0, -112.0, 112.0, 336.0)
    y_col = 184.0

    # 1. Multi-course dressed Song limestone retaining plinth strictly at z <= 0.
    # Extend footing 5.2 cm below nominal low_z=-48 (strictly inside 6.01 cm catalog tolerance)
    # so even the downhill SE corner seats cleanly into the sloped terrace H16.
    foot_z = low_z - 5.2  # -53.2 cm
    m.block((0.0, 0.0, foot_z / 2.0), (792.0, 456.0, -foot_z))
    courses = (
        (foot_z, -30.0, 796.0, 464.0, BED, 6),
        (-30.0, -14.0, 786.0, 452.0, PLAIN, 7),
        (-14.0, -6.0, 794.0, 460.0, SCROLL, 6),
        (-6.0, 0.0, 804.0, 468.0, PLAIN, 8),
    )
    for c_idx, (z0, z1, cw, cd, mat, count) in enumerate(courses):
        zc = (z0 + z1) / 2.0
        zh = z1 - z0
        # Core bed + staggered ashlar facade blocks along both long faces (|y| >= cd/2 - 18).
        m.box(BED, (0.0, 0.0, zc), (cw - 16.0, cd - 16.0, zh - 0.2))
        edges = _series(-cw / 2.0, cw / 2.0, count)
        if c_idx % 2:
            edges = [-cw / 2.0, *_series(-cw / 2.0 + 48.0, cw / 2.0 - 48.0, count - 1), cw / 2.0]
        for a, b in zip(edges, edges[1:]):
            for s in SIDES:
                m.box(mat, ((a + b) / 2.0, s * (cd / 2.0 - 9.0), zc), (b - a - 0.4, 18.0, zh - 0.25), 0.9)
        for s in SIDES:
            for e0, e1 in zip(_series(-cd / 2.0 + 18.0, cd / 2.0 - 18.0, 4),
                              _series(-cd / 2.0 + 18.0, cd / 2.0 - 18.0, 4)[1:]):
                m.box(mat, (s * (cw / 2.0 - 9.0), (e0 + e1) / 2.0, zc), (18.0, e1 - e0 - 0.4, zh - 0.25), 0.9)

    # 2. Walkable quarter-sawn veranda deck inside central corridor (z <= 3.6 cm < 5 cm!).
    m.box(WOOD, (0.0, 0.0, 1.0), (756.0, 296.0, 2.0))
    for j in range(15):
        y_board = (j - 7) * 19.5
        seam = (-148.0, 64.0, -44.0, 162.0)[j % 4]
        for a, b in ((-374.0, seam), (seam, 374.0)):
            _grain_box(m, ((a + b) / 2.0, y_board, 2.8), (b - a - 0.2, 19.1, 1.8), 0.25)
    # Flush crosswise threshold curbs at east/west mouths (z = 0..3.6 cm)
    # plus carved Song entry drum-bollard cheek curbs (strictly |y| in [154, 214] > 100!).
    for s in SIDES:
        m.box(PLAIN, (s * 384.0, 0.0, 1.8), (22.0, 304.0, 3.6), 0.45)
        for side_y in SIDES:
            m.box(BED, (s * 374.0, side_y * 184.0, 10.0), (28.0, 62.0, 20.0), 1.2, solid=True)
            m.box(SCROLL, (s * 374.0, side_y * 184.0, 22.0), (24.0, 56.0, 5.0), 0.8)

    # 3. Outer retaining cheek plinths, columns, dougong & pilgrim rest benches (strictly |y| >= 132 cm!).
    for s in SIDES:
        y = s * y_col
        # Continuous stone foundation curb along each colonnade (|y| in [148, 220]).
        m.box(BED, (0.0, s * 184.0, 6.0), (752.0, 72.0, 12.0), 1.2, solid=True)
        for j in range(-4, 5):
            span_s = 752.0 / 9.0
            m.box(PLAIN, (j * span_s, s * 184.0, 14.0), (span_s - 0.3, 74.0, 4.0), 0.5)
        m.block((0.0, s * 184.0, 14.0), (752.0, 74.0, 4.0))

        # Four Song timber columns on carved lotus-drum stone shoes + dougong brackets.
        for x in posts:
            _oct_column(m, x, y, 13.5, 16.0, eave - 48.0)
            _dougong(m, x, y, eave - 54.0, 0.84)
            # Housed queti knee braces strictly along the colonnade plane (|y| >= 178).
            for hand in SIDES:
                if abs(x + hand * 68.0) <= 355.0:
                    _curved_knee_brace(m, x, y, eave - 50.0, hand)

        # Longitudinal tie beams & carved timber frieze rails (z = 381..418 > 360).
        for z in (eave - 55.0, eave - 19.0):
            _grain_box(m, (0.0, y, z), (786.0, 17.0, 17.0), 1.3)
        for x in _series(-332.0, 332.0, 27):
            m.box(WOOD, (x, y, eave - 37.0), (5.0, 7.0, 27.0), 0.55)

        # Lantern hanger rail suspended from colonnade at y = +/-152, z = 366 (bottom = 362.0 > 360!).
        # Tie diagonal stays cleanly into the upper tie beam (z = 366 -> 384) with zero dangling ends.
        for lx in (-224.0, 0.0, 224.0):
            _grain_box(m, (lx, s * 152.0, 366.0), (72.0, 12.0, 8.0), 0.6)
            for dx in (-26.0, 26.0):
                m.box(WOOD, (lx + dx, s * 168.0, 376.0), (7.0, 44.0, 10.0), 0.5)
                m.beam(WOOD, (lx + dx, s * 152.0, 368.0), (lx + dx, s * 184.0, 384.0), 5.0)

    # 4. Hillside (+Y) continuous retaining cheek wall + pilgrim rest bench (top Z = 56.0 cm exact!).
    # Strictly at y in [142, 224] (inner face y = 142 > 100!).
    for bay_a, bay_b in zip(posts, posts[1:]):
        cx = (bay_a + bay_b) / 2.0
        span = bay_b - bay_a - 44.0  # 180 cm per bay
        # Carved stone bench legs + rear retaining dado + beveled dado cap + cypress seat slab (top = 56.0).
        m.box(PLAIN, (cx, 206.0, 34.0), (span + 10.0, 28.0, 36.0), 1.1, solid=True)
        m.box(PLAIN, (cx, 206.0, 54.0), (span + 14.0, 31.0, 6.0), 0.8, solid=True)
        m.box(SCROLL, (cx, 191.5, 34.0), (span - 8.0, 3.0, 22.0), 0.4)
        for end in SIDES:
            m.box(PLAIN, (cx + end * (span / 2.0 - 16.0), 168.0, 32.0), (16.0, 48.0, 32.0), 1.1, solid=True)
        # Single continuous cypress seat slab (bevel 0.5 -> full flat bearing top at exact Z = 56.0)
        # with decorative dressed front/rear trim nosing strips and sculpted timber end bolsters.
        _grain_box(m, (cx, 166.0, 52.0), (span, 48.0, 8.0), 0.5, solid=True)
        for py in (142.8, 189.2):
            _grain_box(m, (cx, py, 51.2), (span, 2.0, 6.4), 0.3)
        for end in SIDES:
            bx = cx + end * (span / 2.0 - 7.0)
            m.box(WOOD, (bx, 166.0, 63.0), (10.0, 44.0, 14.0), 1.2)
            _grain_box(m, (bx, 166.0, 71.0), (12.0, 46.0, 4.0), 0.8)
        # Rear timber lattice backrest mortised solidly into the stone retaining dado (z = 36..114, zero gap!).
        _grain_box(m, (cx, 206.0, 108.0), (span + 8.0, 9.0, 10.0), 0.7, solid=True)
        _grain_box(m, (cx, 206.0, 72.0), (span + 4.0, 7.0, 6.0), 0.5)
        for kx in _series(cx - span / 2.0 + 16.0, cx + span / 2.0 - 16.0, 8):
            m.box(WOOD, (kx, 206.0, 90.0), (4.5, 5.5, 30.0), 0.4)
        for end in SIDES:
            m.box(WOOD, (cx + end * (span / 2.0 - 6.0), 206.0, 75.0), (8.5, 8.5, 78.0), 0.6)

    # 5. Canal-overlook (-Y) outer-bay pilgrim rest benches (central bay stays open for overlook!).
    for bay_a, bay_b in (posts[:2], posts[2:]):
        cx = (bay_a + bay_b) / 2.0
        span = bay_b - bay_a - 44.0  # 180 cm
        for end in SIDES:
            m.box(PLAIN, (cx + end * (span / 2.0 - 16.0), -178.0, 32.0), (16.0, 48.0, 32.0), 1.1, solid=True)
            m.box(SCROLL, (cx + end * (span / 2.0 - 16.0), -178.0, 45.0), (20.0, 52.0, 6.0), 0.7)
        _grain_box(m, (cx, -178.0, 52.0), (span, 48.0, 8.0), 0.5, solid=True)
        for py in (-154.8, -201.2):
            _grain_box(m, (cx, py, 51.2), (span, 2.0, 6.4), 0.3)
        for end in SIDES:
            bx = cx + end * (span / 2.0 - 7.0)
            m.box(WOOD, (bx, -178.0, 63.0), (10.0, 44.0, 14.0), 1.2)
            _grain_box(m, (bx, -178.0, 71.0), (12.0, 46.0, 4.0), 0.8)
        _grain_box(m, (cx, -178.0, 34.0), (span - 24.0, 8.0, 8.0), 0.6)

    # 6. Overhead transverse Song tie beams, king-post trusses & lime-plaster gable tympanums (z >= 372 > 360!).
    for x in posts:
        _grain_box(m, (x, 0.0, 384.0), (22.0, 434.0, 20.0), 1.3)
        # Central king post & angled roof struts above tie beam.
        m.box(WOOD, (x, 0.0, 444.0), (16.0, 16.0, 96.0), 1.0)
        for sign in SIDES:
            m.beam(WOOD, (x, 0.0, high_z - 52.0), (x, sign * 156.0, 396.0), 11.0)
    for side in SIDES:
        gx = side * 344.0
        m.box(WOOD, (gx, 0.0, 412.0), (18.0, 386.0, 16.0), 1.1)
        m.box(LIME, (gx, 0.0, 434.0), (10.0, 306.0, 28.0), 0.7)
        for gy in range(-136, 137, 34):
            m.box(WOOD, (gx, gy, 434.0), (13.0, 6.0, 30.0), 0.5)
        m.box(WOOD, (gx, 0.0, 450.0), (15.0, 326.0, 8.0), 0.7)
        # Carved stone shrine-foot waymarker plaque facing the western C10 approach.
        if side < 0:
            m.box(WOOD, (gx - 9.0, 0.0, 404.0), (6.0, 118.0, 38.0), 0.7)
            m.box(SCROLL, (gx - 12.5, 0.0, 404.0), (3.0, 102.0, 26.0), 0.4)

    # 7. Concave Song xieshan clay-tile roof hitting exact [-420..420, -260..260, ..553.0].
    _pavilion_roof(m, w, d, eave, high_z, hip=0.24)
    m.eye = ((-740, -180, 175), (40, 20, 220))
    m.inside = ((-260, 0, 175), (180, 95, 290))


def _build_tree_pit_curb(m: Any) -> None:
    """SM_Conn_MasonryRetain_08 (CONN_D2_046 & SouthCanal_Pit): Carved Song curbed tree pit.

    Preserves exact 280 x 280 x 53 cm footprint, open unbridged center for planted trees,
    and recessed SoilWrap planting bed below the 53 cm carved coping rim.
    """
    # 1. Gently contoured recessed SoilWrap bed (open to sky, top 37..40.5 cm < 53 cm coping).
    soil_rings = [
        [(-120.0, -120.0, 0.0), (120.0, -120.0, 0.0), (120.0, 120.0, 0.0), (-120.0, 120.0, 0.0)],
        [(-120.0, -120.0, 36.5), (120.0, -120.0, 36.5), (120.0, 120.0, 36.5), (-120.0, 120.0, 36.5)],
        [(-84.0, -84.0, 39.2), (84.0, -84.0, 39.2), (84.0, 84.0, 39.2), (-84.0, 84.0, 39.2)],
        [(-42.0, -42.0, 40.5), (42.0, -42.0, 40.5), (42.0, 42.0, 40.5), (-42.0, 42.0, 40.5)],
    ]
    m.loft(soil_rings, SOIL)

    # 2. Inner masonry liner lip framing the soil bed cleanly (zero gap between soil & curb).
    for s in SIDES:
        m.box(BED, (0.0, s * 119.5, 38.0), (236.0, 5.0, 14.0), 0.5)
        m.box(BED, (s * 119.5, 0.0, 38.0), (5.0, 236.0, 14.0), 0.5)

    # 3. Four mitered corner pilasters with sculpted beveled caps (zero coplanar faces; exact +/-140, Z=53).
    for sx in SIDES:
        for sy in SIDES:
            cx, cy = sx * 127.0, sy * 127.0
            m.box(BED, (cx, cy, 5.0), (26.0, 26.0, 10.0), 1.2, solid=True)
            m.box(PLAIN, (cx, cy, 26.0), (24.0, 24.0, 32.0), 1.4, solid=True)
            m.box(SCROLL, (cx, cy, 43.0), (25.2, 25.2, 6.0), 0.8)
            m.box(PLAIN, (cx, cy, 48.2), (26.0, 26.0, 6.4), 1.0, solid=True)
            # Proud stepped lotus-cap cornerstone sitting cleanly above PLAIN (z = 51.4..53.0, zero Z-fighting!).
            m.box(PLAIN, (cx, cy, 52.2), (20.0, 20.0, 1.6), 0.55)

    # 4. Four perimeter stone curb runs between corner pilasters (strictly open center!).
    for s in SIDES:
        for axis in (0, 1):
            # Stepped base plinth with centered drainage weep-channel notch.
            for half_s in SIDES:
                t = half_s * 60.0
                pos = (s * 128.0, t, 5.0) if axis else (t, s * 128.0, 5.0)
                sz = (22.0, 106.0, 10.0) if axis else (106.0, 22.0, 10.0)
                m.box(BED, pos, sz, 1.0, solid=True)
            # Small recessed stone sill under the weep channel.
            wpos = (s * 128.0, 0.0, 2.0) if axis else (0.0, s * 128.0, 2.0)
            wsz = (21.0, 14.0, 4.0) if axis else (14.0, 21.0, 4.0)
            m.box(BED, wpos, wsz, 0.5)

            # Three coursed ashlar dado blocks per side + proud carved cloud-scroll relief panels.
            for j in range(3):
                t = (j - 1) * 76.0
                dpos = (s * 128.5, t, 26.0) if axis else (t, s * 128.5, 26.0)
                dsz = (19.0, 75.2, 32.0) if axis else (75.2, 19.0, 32.0)
                m.box(PLAIN, dpos, dsz, 1.1, solid=True)
                # Proud scroll-relief panel on the outer face of each block.
                rpos = (s * 138.6, t, 26.0) if axis else (t, s * 138.6, 26.0)
                rsz = (1.6, 60.0, 19.0) if axis else (60.0, 1.6, 19.0)
                m.box(SCROLL, rpos, rsz, 0.35)

            # Four beveled bullnose coping stones + proud CurvedFlagstoneClamp cap strip (zero coplanar faces!).
            for j in range(4):
                t = (j - 1.5) * 57.0
                pos_c = (s * 128.5, t, 46.5) if axis else (t, s * 128.5, 46.5)
                sz_c = (22.4, 56.5, 10.6) if axis else (56.5, 22.4, 10.6)
                m.box(PLAIN, pos_c, sz_c, 1.1, solid=True)
                fpos = (s * 128.5, t, 52.4) if axis else (t, s * 128.5, 52.4)
                fsz = (17.0, 52.0, 1.2) if axis else (52.0, 17.0, 1.2)
                m.box(FLAG, fpos, fsz, 0.3)

    m.eye = ((-220, -290, 145), (0, 0, 28))
    m.inside = ((220, 260, 165), (0, 0, 30))


def _build_moon_gate_wall(m: Any) -> None:
    """SM_Conn_CourtyardWall_08 (CONN_D2_014 & CONN_D2_070): Song Moon-Gate Garden Wall (3A).

    Bounds contract: [-345, -68, 0] to [345, 68, 400] cm; headroomClearCm = 300.
    Features a circular limestone-voussoir moon gate (R=146 cm, crown 312 cm >= 300 cm,
    flush beveled sill), flanking pierced Song timber lattice windows (huachuang),
    lantern hanger brackets, terminal piers, and undulating clay-tile wave crest.
    """
    w, d, h = m.row["spanCm"]  # 690, 136, 400
    depth = 70.0  # core limewash wall thickness
    center_z = 136.0
    r_in = 172.0  # crown = 308 cm >= 300 cm headroomClearCm; foot width at z=4 is 220.6 cm >= 200 cm!
    r_out = 188.0  # outer dressed stone ring

    def crest(x: float) -> float:
        t = 2.0 * x / w  # -1..1
        # Arch gently over the central moon gate, dip over wings, kick slightly at piers.
        return 376.0 - 24.0 * math.sin(t * math.pi * 0.88) ** 2

    # 1. Limewash plaster body with real open moon-gate arch AND real pierced flanking window bays!
    uv_map: Dict[int, Tuple[float, float]] = {}

    def plaster_seg(x0: float, x1: float, z0_a: float, z0_b: float, z1_a: float, z1_b: float) -> None:
        if z1_a <= z0_a + 0.5 or z1_b <= z0_b + 0.5:
            return
        ids = m.loft([_section(x0, 0.0, depth, z0_a, z1_a), _section(x1, 0.0, depth, z0_b, z1_b)], LIME)
        for ring in (ids[0], ids[1]):
            for idx in ring:
                vx = m.verts[idx].x
                vz = m.verts[idx].z
                uv_map[idx] = (0.5 + 0.96 * vx / w, 0.01 + 0.84 * vz / 380.0)

    # Window bays on flanking wings: x in [-294, -234] and [234, 294], z in [142, 214].
    win_x0, win_x1 = 234.0, 294.0
    win_z0, win_z1 = 142.0, 214.0
    xs = sorted(
        set(_series(-w / 2.0 + 12.0, w / 2.0 - 12.0, 44))
        | set(_series(-r_out, r_out, 28))
        | {-win_x1, -win_x0, win_x0, win_x1, -r_out, r_out}
    )
    for a, b in zip(xs, xs[1:]):
        xm = (a + b) / 2.0
        if abs(xm) < r_out:
            # Upper spandrel overlaps 3 cm behind the outer voussoir ring so zero crown slit appears!
            r_spandrel = r_out - 3.5
            ra = math.sqrt(max(0.0, r_spandrel * r_spandrel - a * a)) if abs(a) < r_spandrel else 0.0
            rb = math.sqrt(max(0.0, r_spandrel * r_spandrel - b * b)) if abs(b) < r_spandrel else 0.0
            plaster_seg(a, b, center_z + ra, center_z + rb, crest(a), crest(b))
            # Lower spandrel corners between springer and r_out.
            ra_out = math.sqrt(max(0.0, r_out * r_out - a * a))
            rb_out = math.sqrt(max(0.0, r_out * r_out - b * b))
            low_a = max(4.0, center_z - ra_out)
            low_b = max(4.0, center_z - rb_out)
            if low_a > 6.0 or low_b > 6.0:
                plaster_seg(a, b, 0.0, 0.0, low_a, low_b)
        elif win_x0 < abs(xm) < win_x1:
            # Open pierced garden lattice window: plaster below sill and above lintel only!
            plaster_seg(a, b, 0.0, 0.0, win_z0, win_z0)
            plaster_seg(a, b, win_z1, win_z1, crest(a), crest(b))
        else:
            plaster_seg(a, b, 0.0, 0.0, crest(a), crest(b))

    # Apply continuous damp-toe plaster UVs.
    cursor = 0
    for ids in m.faces:
        if ids[0] in uv_map:
            m.uvs[cursor:cursor + len(ids)] = [uv_map[i] for i in ids]
        cursor += len(ids)

    # 2. Dressed circular limestone moon-gate arch (3A: radial voussoirs, keystone & flush sill).
    sill_z = 4.0
    start_ang = math.asin((sill_z - center_z) / r_in)  # below horizontal -> smooth springers
    n_voussoirs = 36
    angles = _series(start_ang, math.pi - start_ang, n_voussoirs)
    for i, (ang0, ang1) in enumerate(zip(angles, angles[1:])):
        joint = 0.0025
        is_key = i in (n_voussoirs // 2 - 1, n_voussoirs // 2)

        def arch_stone(r0: float, r1: float, y0: float, y1: float, mat: Any) -> None:
            m.loft(
                [[(r * math.cos(t), yy, max(0.0, center_z + r * math.sin(t)))
                  for t, r in ((ang0 + joint, r0), (ang1 - joint, r0), (ang1 - joint, r1), (ang0 + joint, r1))]
                 for yy in (y0, y1)],
                mat,
            )

        arch_stone(r_in, r_out + 1.0, -depth / 2.0 - 4.0, depth / 2.0 + 4.0, PLAIN)
        for s in SIDES:
            yy = s * (depth / 2.0 + 4.0)
            arch_stone(r_in + 2.0, r_out, yy - 1.6, yy + 1.6, SCROLL if is_key else PLAIN)
            arch_stone(r_out - 2.0, r_out + 2.5, yy - 2.0, yy + 2.0, BED)

    # Proud sculpted Song keystone medallion cleanly crowning the arch (zero coplanar slit!).
    m.box(PLAIN, (0.0, 0.0, center_z + r_out - 2.0), (58.0, depth + 14.0, 26.0), 1.5)
    m.box(SCROLL, (0.0, 0.0, center_z + r_out - 2.0), (42.0, depth + 17.0, 18.0), 0.9)
    m.box(PLAIN, (0.0, 0.0, sill_z / 2.0), (260.0, depth + 14.0, sill_z), 0.7, solid=True)
    # Stepped circular reveal UBX collision strictly outside r_in = 172 cm (crown clear to 300+ cm)!
    stops = (4.0, 28.0, 56.0, 88.0, 124.0, 160.0, 198.0, 234.0, 266.0, 290.0, 300.0)
    m.block((0.0, 0.0, 338.0), (2.0 * r_out, depth + 6.0, 56.0))
    for s in SIDES:
        for lo_z, hi_z in zip(stops, stops[1:]):
            dz = max(abs(lo_z - center_z), abs(hi_z - center_z))
            x_edge = math.sqrt(max(0.0, r_in * r_in - dz * dz))
            if r_out - x_edge > 4.0:
                m.block((s * (x_edge + r_out) / 2.0, 0.0, (lo_z + hi_z) / 2.0),
                        (r_out - x_edge, depth + 10.0, hi_z - lo_z))

    # 3. Flanking wings: damp-course stone dado, pierced Song huachuang windows, piers & lantern arms.
    for s in SIDES:
        wing_a = r_out
        wing_b = w / 2.0
        wing_span = wing_b - wing_a
        wing_cx = s * (wing_a + wing_span / 2.0)
        # Wing collision blocks (keep window area solid in UBX so players don't clip through wall).
        m.block((wing_cx, 0.0, 175.0), (wing_span, depth + 4.0, 350.0))
        # Coursed stone damp dado + beveled water-table ledge + proud scroll drip-bead clear of terminal pilaster.
        m.box(BED, (wing_cx, 0.0, 21.0), (wing_span - 12.0, depth + 8.0, 42.0), 1.4)
        m.box(PLAIN, (wing_cx, 0.0, 45.0), (wing_span - 8.0, depth + 12.0, 7.0), 0.9)
        for face in SIDES:
            m.box(SCROLL, (s * 254.0, face * (depth / 2.0 + 5.6), 49.6), (118.0, 2.2, 3.2), 0.35)

        # Terminal stone pilaster at x = +/-333 hitting exact +/-345.0 X!
        px = s * (w / 2.0 - 12.0)
        m.box(BED, (px, 0.0, 24.0), (24.0, depth + 16.0, 48.0), 1.3)
        m.box(PLAIN, (px, 0.0, 196.0), (22.0, depth + 12.0, 296.0), 1.2)
        m.box(SCROLL, (px, 0.0, 344.0), (24.0, depth + 16.0, 14.0), 0.9)

        # Pierced Song timber lattice window (huachuang) at x = +/-264, z = 142..214.
        wx = s * 264.0
        wz = (win_z0 + win_z1) / 2.0  # 178.0
        # Carved stone surround frame (4 edges framing open daylight aperture).
        m.box(PLAIN, (wx, 0.0, win_z0 - 3.5), (72.0, depth + 10.0, 8.0), 0.8)
        m.box(PLAIN, (wx, 0.0, win_z1 + 3.5), (72.0, depth + 10.0, 8.0), 0.8)
        for side_w in SIDES:
            m.box(PLAIN, (wx + side_w * 32.0, 0.0, wz), (8.0, depth + 8.0, 72.0), 0.7)
        # Inner dark timber window casing & geometric diamond/octagonal muntin lattice.
        _grain_box(m, (wx, 0.0, win_z0 + 2.0), (58.0, 14.0, 4.0), 0.35)
        _grain_box(m, (wx, 0.0, win_z1 - 2.0), (58.0, 14.0, 4.0), 0.35)
        for side_w in SIDES:
            m.box(WOOD, (wx + side_w * 27.0, 0.0, wz), (4.0, 14.0, 66.0), 0.35)
        # Diamond & cross lattice muntins inside the pierced opening.
        for dx, dz in ((-24.0, 0.0), (24.0, 0.0)):
            m.beam(WOOD, (wx + dx, 0.0, wz), (wx, 0.0, wz + 31.0), (3.4, 7.0))
            m.beam(WOOD, (wx + dx, 0.0, wz), (wx, 0.0, wz - 31.0), (3.4, 7.0))
        _grain_box(m, (wx, 0.0, wz), (52.0, 6.0, 3.2), 0.3)
        m.box(WOOD, (wx, 0.0, wz), (3.2, 6.0, 62.0), 0.3)
        # Inner octagon diamond ring + mortised timber corner pegs on window frame.
        for s1 in SIDES:
            for s2 in SIDES:
                m.beam(WOOD, (wx + s1 * 13.0, 0.0, wz), (wx, 0.0, wz + s2 * 16.0), (2.8, 6.0))
                m.tube(WOOD, [(wx + s1 * 27.0, -8.2, wz + s2 * 31.0), (wx + s1 * 27.0, 8.2, wz + s2 * 31.0)], 1.2, 6)

        # Mortised timber lantern hanger brackets on both wall faces beside moon gate (x=+/-206, y=+/-48, bottom z=286).
        lx = s * 206.0
        for face in SIDES:
            m.box(WOOD, (lx, face * (depth / 2.0 + 13.0), 296.0), (11.0, 30.0, 8.0), 0.5)
            m.beam(WOOD, (lx, face * (depth / 2.0), 270.0), (lx, face * (depth / 2.0 + 8.5), 294.0), 5.5)
            m.box(SCROLL, (lx, face * (depth / 2.0 + 2.0), 294.0), (18.0, 5.0, 16.0), 0.4)
            # Song crosswise suspension bar (48 x 12 x 6 cm, bottom at z=286.0) seating StreetLantern_01..06 flush.
            m.tube(WOOD, [(lx, face * 48.0, z) for z in (294.0, 289.0)], (2.6, 2.6), 8)
            _grain_box(m, (lx, face * 48.0, 289.0), (48.0, 12.0, 6.0), 0.4)

    # 4. Undulating Song wave-crest clay-tile wall cap (hitting exact Y = +/-68, top Z = 400.0).
    cap_xs = _series(-w / 2.0, w / 2.0, 38)
    for s in SIDES:
        m.loft([_section(x, s * d * 0.21, d * 0.40, crest(x) - 4.0, crest(x) + 5.0) for x in cap_xs], COPING)
        m.tube(TILE, [(x, s * d * 0.37, crest(x) + 1.0) for x in cap_xs], 3.8, 8)
        for x in _series(-w / 2.0 + 9.0, w / 2.0 - 9.0, 34):
            m.tube(TILE, [(x, s * d * v, crest(x) + 16.0 * (1.0 - 2.0 * v) ** 2 + 4.0) for v in (0.0, 0.20, 0.36, 0.46)], 5.2, 8)
            m.tube(TILE, [(x, s * yy, crest(x) + 4.0) for yy in (0.41 * d, 0.50 * d)], 5.8, 8)
    # Central ridge roll peaking at exact Z = 400.0 over x = 0.
    m.tube(TILE, [(x, 0.0, crest(x) + 17.5) for x in cap_xs], 6.5, 10)
    for s in SIDES:
        x_end = s * (w / 2.0 - 4.0)
        z_end = crest(x_end) + 17.5
        m.tube(TILE, [(s * (w / 2.0 - 18.0), 0.0, crest(s * (w / 2.0 - 18.0)) + 17.5),
                      (x_end, 0.0, z_end + 8.0)], (6.5, 4.0), 8)

    m.eye = ((-180, -490, 175), (0, 0, 172))
    m.inside = ((-120, 360, 175), (20, 0, 185))


def _retaining_wall(m: Any) -> None:
    """Double-faced running bond, stepped water table and six pierced bays."""
    # Continuous mortar core behind the recessed joints. Alternate full and
    # half headers, tapering the face back from the wet toe on both sides.
    m.box(BED, (0, 0, -129), (958, 105, 220), solid=True)
    m.block((0, 0, -10), (960, 140, 20))
    for i, (z0, z1, depth, shift) in enumerate((
        (-240, -204, 140, 0), (-204, -173, 132, 49), (-173, -142, 128, 0),
        (-142, -112, 124, 58), (-112, -82, 121, 0), (-82, -51, 118, 43),
        (-51, -20, 115, 0),
    )):
        cuts = [-480] + list(range(-480 + (shift or 106), 449, 106)) + [480]
        for j, (left, right) in enumerate(zip(cuts, cuts[1:])):
            # Sample neighbouring strips of the stone atlas so the long
            # faces do not repeat one central patch across a whole course.
            u = .24 * math.sin(7 * i + 4 * j)
            v = .15 * math.cos(3 * i + 5 * j)
            stone = (STONE, (.25 + u, .67 + v, .75 + u, .83 + v))
            m.box(stone, ((left + right) / 2, 0, (z0 + z1) / 2),
                  (right - left - .35, depth, z1 - z0), 1.25)
    # Drip moulding, jointed sloping-edge flags and raised carved sill.
    m.box(SCROLL, (0, 0, -16), (960, 128, 9), 1)
    for x in range(-440, 480, 80):
        m.box(PLAIN, (x, 0, -6), (79.8, 140, 12), 1.4, cap=FLAG)
    # On the south bank the H16 surface is up to 82 cm above the centre
    # datum. Carry the rail on the downhill lip so its piercings stay open.
    with m.frame((0, -50, 0), 0):
        _pierced_rail(m)
    m.eye = ((377, -690, 158), (0, 0, -30))
    m.inside = ((-340, 355, 162), (0, 0, 62))


def _pierced_rail(m: Any) -> None:
    m.block((0, 0, 52.5), (946, 25, 105))
    for x in range(-462, 463, 154):
        m.box(BED, (x, 0, 8), (36, 39, 16), 2)
        m.box(SCROLL, (x, 0, 19), (31, 33, 7), 1)
        m.box(PLAIN, (x, 0, 65), (23, 25, 86), 2)
        for side in SIDES:
            m.box(SCROLL, (x, side * 12.5, 65), (14, 2, 66), .6)
        m.box(BED, (x, 0, 109), (30, 32, 8), 1.4)
        # Lotus bud rising from the carved stone cap.
        m.tube(PLAIN, [(x, 0, z) for z in (113, 117, 120, 125, 132, 140, 145)],
               (15, 12, 8, 12, 12.5, 7, 2), 12, cap=SCROLL)
        m.block((x, 0, 121), (23, 25, 32))
    for x in range(-385, 386, 154):
        m.box(BED, (x, 0, 8), (119, 28, 16), 1.5)
        m.box(SCROLL, (x, 0, 25), (131, 16, 18), 1)
        m.box(PLAIN, (x, 0, 36), (131, 21, 6), 1)
        m.box(PLAIN, (x, 0, 91), (131, 18, 9), 1.3)
        _grain_box(m, (x, 0, 100), (131, 22, 10), 1.5)
        # Openwork lozenge flanked by mirrored key frets. The openings
        # pass right through, including the smaller diamond at the heart.
        for hand in SIDES:
            m.box(SCROLL, (x + hand * 22, 0, 63), (14, 8, 5), .6)
            for scale, width in ((1, 6), (.56, 4)):
                for up in SIDES:
                    m.beam(PLAIN, (x + hand * 29 * scale, 0, 63),
                           (x, 0, 63 + up * 24 * scale), (width, 10))
            m.box(PLAIN, (x + hand * 31, 0, 63), (6, 11, 49), .7)
            for up in SIDES:
                m.box(PLAIN, (x + hand * 49, 0, 63 + up * 11), (33, 10, 5), .6)
                m.box(PLAIN, (x + hand * 50, 0, 63 + up * 18), (5, 10, 12), .6)


def build_meshes(ctx: Dict[str, Any]) -> bool:
    """Build SubZone_E owned connective meshes; return True when handled."""
    stem = ctx["stem"]
    m = ctx["mesh"]
    if stem == "SM_Conn_MasonryRetain_12":
        _retaining_wall(m)
        return True
    if stem == "SM_Conn_MarketArcade_09":
        _build_shrine_foot_pavilion(m)
        return True
    if stem == "SM_Conn_MasonryRetain_08":
        _build_tree_pit_curb(m)
        return True
    if stem == "SM_Conn_CourtyardWall_08":
        _build_moon_gate_wall(m)
        return True
    return False


# Explicit non-modulo Wave 2 SubZone_E stall & scene compositions.
# Every pitch and per-ground-item bearing is measured against reloaded SM_Street_D2_Connections.fbx
# and dual-diagonal H16 to guarantee <= 1.0 cm foot contact and >= 200 cm clear lanes.
SUBZONE_E_STALLS: Dict[str, Dict[str, Any]] = {
    "STL_D2_111": {
        "recipe": "PilgrimSandalStaffBooth S24 G38 G19",
        "pitch": (597, 14362, 178),
        "ground_bearings": (394, 394, 394),
        "back_stock": "R3",
    },
    "STL_D2_112": {
        "recipe": "TerraceGingerTeaStall S21 G40",
        "pitch": (3609, 14325, 184),
        "ground_bearings": (473, 473),
        "back_stock": "G37",
    },
    "STL_D2_099": {
        "recipe": "CourierProvisions S31 G44 D4",
        "pitch": (1620, -12960, 0),
        "back_stock": "G37",
        "ground_bearings": (377.25, 377.25, 377.25),
    },
    "STL_D2_100": {
        "recipe": "ShrineIncense S35 R3 G14",
        "pitch": (3080, 13830, 180),
        "back_stock": "R3",
        "ground_bearings": (422.84, 422.5, 422.6),
    },
}

SUBZONE_E_SCENES: Dict[str, Dict[str, Any]] = {
    "SCN_D2_55": {
        "recipe": "D2RestHillsideTea P6 A21 P7",
        "pitch": (1549, 14402, 180),
        "place_settings": {
            "A21": (("C7", -54, 5, -13), ("M4", -16, -3, 8),
                    ("C1", 12, 10, -19), ("G17", 47, -4, 11)),
        },
        "ground_bearings": (467, 467, 467),
    },
    "SCN_D2_56": {
        "recipe": "D2OfferTerraceIncense R1 A22 R2",
        "pitch": (-1986, 14402, 180),
        "place_settings": {
            "A22": (("C8", -33, -12, 23), ("O5", 0, 9, -11),
                    ("H3", 31, -9, 16), ("C1", 34, 17, 6)),
        },
        "ground_bearings": (370, 370, 370),
    },
    "SCN_D2_43": {
        "recipe": "SealCourierCart F32 A18 F28",
        "pitch": (-355, -12450, 322),
        "place_settings": {
            "A18": (
                ("O16", -31, 11, -17),
                ("O19", -1, -11, 13),
                ("I14", 32, 13, -24),
            ),
        },
        "ground_bearings": (333.0, 334.5, 336.0),
    },
    "SCN_D2_44": {
        "recipe": "RestPilgrimBrazier R6 A22",
        "pitch": (2720, 13680, 0),
        "place_settings": {
            "A22": (
                ("C21", -34, 14, 19),
                ("M14", -10, -14, -14),
                ("T4", 25, 10, 11),
            ),
        },
        "ground_bearings": (422.5, 422.25),
    },
}

# Legacy room archetypes for BLD_D2_046..057, BLD_D2_070..081 and BLD_D2_097.
# Columns: (table_or_counter_var, seat_var, shelf_var, bench_or_work_var,
#           func_a, func_b, inc_a, inc_b, inc_c, inc_yaws)
_ROOM_RECIPES: Dict[str, Tuple[Any, ...]] = {
    # North-Border bamboo basketry shop
    "BLD_D2_097_Sp_01": ("SM_Int_Furniture_11", "SM_Int_Furniture_14", "SM_Int_Furniture_16", "SM_Int_Furniture_13",
                         "SM_Int_Decor_08", "SM_Int_Decor_11", "SM_Trace_Ceramic_02", "SM_Trace_Textile_04",
                         "SM_Trace_Personal_12", (-13, 21, -9)),
    # Southern Shrine-Foot & NorthMarketAlley row (BLD_D2_046..057)
    "BLD_D2_046_Sp_01": ("SM_Int_Furniture_13", "SM_Int_Furniture_14", "SM_Int_Furniture_16", "SM_Int_Furniture_17",
                         "SM_Int_Decor_03", "SM_Int_Decor_09", "SM_Trace_Medicine_02", "SM_Trace_Ceramic_04",
                         "SM_Trace_Wear_05", (14, -18, 9)),
    "BLD_D2_046_Sp_02": ("SM_Int_Furniture_19", "SM_Int_Furniture_20", "SM_Int_Furniture_22", "SM_Int_Furniture_23",
                         "SM_Int_Decor_10", "SM_Int_Decor_14", "SM_Trace_Medicine_06", "SM_Trace_Document_04",
                         "SM_Trace_Wear_08", (-21, 12, -15)),
    "BLD_D2_047_Sp_01": ("SM_Int_Furniture_05", "SM_Int_Furniture_02", "SM_Int_Furniture_04", "SM_Int_Furniture_01",
                         "SM_Int_Decor_06", "SM_Int_Decor_12", "SM_Trace_Medicine_01", "SM_Trace_Ceramic_01",
                         "SM_Trace_Document_02", (17, -14, 23)),
    "BLD_D2_047_Sp_02": ("SM_Int_Furniture_25", "SM_Int_Furniture_26", "SM_Int_Furniture_28", "SM_Int_Furniture_29",
                         "SM_Int_Decor_15", "SM_Int_Decor_18", "SM_Trace_Medicine_09", "SM_Trace_Personal_03",
                         "SM_Trace_Wear_11", (-12, 19, -8)),
    "BLD_D2_048_Sp_01": ("SM_Int_Furniture_01", "SM_Int_Furniture_08", "SM_Int_Furniture_10", "SM_Int_Furniture_11",
                         "SM_Int_Decor_05", "SM_Int_Decor_07", "SM_Trace_Textile_01", "SM_Trace_Personal_02",
                         "SM_Trace_Wear_02", (22, -15, 11)),
    "BLD_D2_049_Sp_01": ("SM_Int_Furniture_07", "SM_Int_Furniture_14", "SM_Int_Furniture_16", "SM_Int_Furniture_17",
                         "SM_Int_Decor_08", "SM_Int_Decor_13", "SM_Trace_Meal_02", "SM_Trace_Ceramic_03",
                         "SM_Trace_Wear_04", (-17, 13, -19)),
    "BLD_D2_049_Sp_02": ("SM_Int_Furniture_31", "SM_Int_Furniture_32", "SM_Int_Furniture_34", "SM_Int_Furniture_35",
                         "SM_Int_Decor_19", "SM_Int_Decor_21", "SM_Trace_Ceramic_07", "SM_Trace_Document_05",
                         "SM_Trace_Personal_09", (11, -24, 16)),
    "BLD_D2_050_Sp_01": ("SM_Int_Furniture_13", "SM_Int_Furniture_20", "SM_Int_Furniture_22", "SM_Int_Furniture_23",
                         "SM_Int_Decor_11", "SM_Int_Decor_16", "SM_Trace_Meal_05", "SM_Trace_Document_06",
                         "SM_Trace_Wear_06", (-14, 18, -11)),
    "BLD_D2_051_Sp_01": ("SM_Int_Furniture_19", "SM_Int_Furniture_26", "SM_Int_Furniture_28", "SM_Int_Furniture_29",
                         "SM_Int_Decor_17", "SM_Int_Decor_20", "SM_Trace_Meal_07", "SM_Trace_Ceramic_08",
                         "SM_Trace_Wear_07", (18, -13, 21)),
    "BLD_D2_052_Sp_01": ("SM_Int_Furniture_17", "SM_Int_Furniture_08", "SM_Int_Furniture_10", "SM_Int_Furniture_07",
                         "SM_Int_Decor_09", "SM_Int_Decor_14", "SM_Trace_Ceramic_05", "SM_Trace_Ceramic_10",
                         "SM_Trace_Document_09", (-19, 15, -12)),
    "BLD_D2_052_Sp_02": ("SM_Int_Furniture_37", "SM_Int_Furniture_38", "SM_Int_Furniture_40", "SM_Int_Furniture_41",
                         "SM_Int_Decor_22", "SM_Int_Decor_25", "SM_Trace_Document_10", "SM_Trace_Ceramic_12",
                         "SM_Trace_Wear_09", (13, -17, 24)),
    "BLD_D2_052_Sp_03": ("SM_Int_Furniture_43", "SM_Int_Furniture_44", "SM_Int_Furniture_46", "SM_Int_Furniture_03",
                         "SM_Int_Decor_26", "SM_Int_Decor_29", "SM_Trace_Textile_05", "SM_Trace_Ceramic_14",
                         "SM_Trace_Personal_11", (-15, 22, -13)),
    "BLD_D2_053_Sp_01": ("SM_Int_Furniture_25", "SM_Int_Furniture_32", "SM_Int_Furniture_34", "SM_Int_Furniture_35",
                         "SM_Int_Decor_23", "SM_Int_Decor_27", "SM_Trace_Textile_02", "SM_Trace_Personal_05",
                         "SM_Trace_Wear_10", (16, -21, 8)),
    "BLD_D2_054_Sp_01": ("SM_Int_Furniture_23", "SM_Int_Furniture_14", "SM_Int_Furniture_22", "SM_Int_Furniture_19",
                         "SM_Int_Decor_15", "SM_Int_Decor_24", "SM_Trace_Medicine_04", "SM_Trace_Ceramic_11",
                         "SM_Trace_Document_07", (-11, 16, -23)),
    "BLD_D2_054_Sp_02": ("SM_Int_Furniture_31", "SM_Int_Furniture_38", "SM_Int_Furniture_40", "SM_Int_Furniture_41",
                         "SM_Int_Decor_28", "SM_Int_Decor_31", "SM_Trace_Ceramic_15", "SM_Trace_Medicine_07",
                         "SM_Trace_Personal_13", (21, -12, 14)),
    "BLD_D2_055_Sp_01": ("SM_Int_Furniture_29", "SM_Int_Furniture_20", "SM_Int_Furniture_28", "SM_Int_Furniture_25",
                         "SM_Int_Decor_18", "SM_Int_Decor_30", "SM_Trace_Textile_06", "SM_Trace_Personal_06",
                         "SM_Trace_Document_12", (-18, 11, -16)),
    "BLD_D2_055_Sp_02": ("SM_Int_Furniture_37", "SM_Int_Furniture_44", "SM_Int_Furniture_46", "SM_Int_Furniture_47",
                         "SM_Int_Decor_32", "SM_Int_Decor_35", "SM_Trace_Textile_07", "SM_Trace_Document_13",
                         "SM_Trace_Wear_12", (15, -19, 12)),
    "BLD_D2_056_Sp_01": ("SM_Int_Furniture_01", "SM_Int_Furniture_02", "SM_Int_Furniture_04", "SM_Int_Furniture_05",
                         "SM_Int_Decor_33", "SM_Int_Decor_36", "SM_Trace_Textile_08", "SM_Trace_Personal_08",
                         "SM_Trace_Wear_13", (-23, 14, -10)),
    "BLD_D2_056_Sp_02": ("SM_Int_Furniture_07", "SM_Int_Furniture_08", "SM_Int_Furniture_10", "SM_Int_Furniture_11",
                         "SM_Int_Decor_34", "SM_Int_Decor_37", "SM_Trace_Document_14", "SM_Trace_Personal_10",
                         "SM_Trace_Wear_14", (12, -16, 19)),
    "BLD_D2_057_Sp_01": ("SM_Int_Furniture_13", "SM_Int_Furniture_14", "SM_Int_Furniture_16", "SM_Int_Furniture_17",
                         "SM_Int_Decor_38", "SM_Int_Decor_41", "SM_Trace_Textile_09", "SM_Trace_Ceramic_16",
                         "SM_Trace_Wear_15", (-14, 23, -17)),
    "BLD_D2_057_Sp_02": ("SM_Int_Furniture_19", "SM_Int_Furniture_20", "SM_Int_Furniture_22", "SM_Int_Furniture_23",
                         "SM_Int_Decor_39", "SM_Int_Decor_42", "SM_Trace_Ceramic_17", "SM_Trace_Document_15",
                         "SM_Trace_Personal_15", (19, -11, 13)),
    # Northern Customs-Border & SouthMarketAlley row (BLD_D2_070..081)
    "BLD_D2_070_Sp_01": ("SM_Int_Furniture_25", "SM_Int_Furniture_26", "SM_Int_Furniture_28", "SM_Int_Furniture_29",
                         "SM_Int_Decor_40", "SM_Int_Decor_43", "SM_Trace_Document_01", "SM_Trace_Ceramic_18",
                         "SM_Trace_Wear_16", (-16, 17, -14)),
    "BLD_D2_071_Sp_01": ("SM_Int_Furniture_31", "SM_Int_Furniture_32", "SM_Int_Furniture_34", "SM_Int_Furniture_35",
                         "SM_Int_Decor_44", "SM_Int_Decor_45", "SM_Trace_Medicine_20", "SM_Trace_Ceramic_19",
                         "SM_Trace_Wear_17", (14, -22, 11)),
    "BLD_D2_071_Sp_02": ("SM_Int_Furniture_37", "SM_Int_Furniture_38", "SM_Int_Furniture_40", "SM_Int_Furniture_09",
                         "SM_Int_Decor_46", "SM_Int_Decor_47", "SM_Trace_Textile_11", "SM_Trace_Personal_16",
                         "SM_Trace_Wear_18", (-19, 13, -21)),
    "BLD_D2_072_Sp_01": ("SM_Int_Furniture_43", "SM_Int_Furniture_44", "SM_Int_Furniture_46", "SM_Int_Furniture_47",
                         "SM_Int_Decor_48", "SM_Int_Decor_02", "SM_Trace_Ceramic_20", "SM_Trace_Meal_01",
                         "SM_Trace_Wear_19", (17, -14, 22)),
    "BLD_D2_073_Sp_01": ("SM_Int_Furniture_01", "SM_Int_Furniture_08", "SM_Int_Furniture_04", "SM_Int_Furniture_05",
                         "SM_Int_Decor_03", "SM_Int_Decor_06", "SM_Trace_Ceramic_22", "SM_Trace_Meal_03",
                         "SM_Trace_Wear_20", (-13, 21, -9)),
    "BLD_D2_073_Sp_02": ("SM_Int_Furniture_07", "SM_Int_Furniture_14", "SM_Int_Furniture_10", "SM_Int_Furniture_11",
                         "SM_Int_Decor_07", "SM_Int_Decor_10", "SM_Trace_Document_17", "SM_Trace_Personal_17",
                         "SM_Trace_Wear_21", (21, -12, 15)),
    "BLD_D2_074_Sp_01": ("SM_Int_Furniture_13", "SM_Int_Furniture_20", "SM_Int_Furniture_16", "SM_Int_Furniture_17",
                         "SM_Int_Decor_12", "SM_Int_Decor_15", "SM_Trace_Ceramic_23", "SM_Trace_Meal_04",
                         "SM_Trace_Wear_22", (-18, 16, -12)),
    "BLD_D2_074_Sp_02": ("SM_Int_Furniture_19", "SM_Int_Furniture_26", "SM_Int_Furniture_22", "SM_Int_Furniture_23",
                         "SM_Int_Decor_16", "SM_Int_Decor_19", "SM_Trace_Meal_06", "SM_Trace_Document_18",
                         "SM_Trace_Wear_23", (11, -19, 17)),
    "BLD_D2_075_Sp_01": ("SM_Int_Furniture_25", "SM_Int_Furniture_32", "SM_Int_Furniture_28", "SM_Int_Furniture_29",
                         "SM_Int_Decor_20", "SM_Int_Decor_23", "SM_Trace_Ceramic_24", "SM_Trace_Ceramic_25",
                         "SM_Trace_Wear_24", (-15, 14, -22)),
    "BLD_D2_076_Sp_01": ("SM_Int_Furniture_31", "SM_Int_Furniture_38", "SM_Int_Furniture_34", "SM_Int_Furniture_15",
                         "SM_Int_Decor_24", "SM_Int_Decor_27", "SM_Trace_Ceramic_26", "SM_Trace_Meal_08",
                         "SM_Trace_Wear_25", (16, -15, 19)),
    "BLD_D2_076_Sp_02": ("SM_Int_Furniture_37", "SM_Int_Furniture_44", "SM_Int_Furniture_40", "SM_Int_Furniture_41",
                         "SM_Int_Decor_28", "SM_Int_Decor_31", "SM_Trace_Ceramic_27", "SM_Trace_Meal_09",
                         "SM_Trace_Personal_18", (-22, 12, -16)),
    "BLD_D2_077_Sp_01": ("SM_Int_Furniture_43", "SM_Int_Furniture_02", "SM_Int_Furniture_46", "SM_Int_Furniture_21",
                         "SM_Int_Decor_32", "SM_Int_Decor_35", "SM_Trace_Document_20", "SM_Trace_Personal_19",
                         "SM_Trace_Wear_26", (13, -18, 21)),
    "BLD_D2_077_Sp_02": ("SM_Int_Furniture_01", "SM_Int_Furniture_14", "SM_Int_Furniture_04", "SM_Int_Furniture_05",
                         "SM_Int_Decor_36", "SM_Int_Decor_39", "SM_Trace_Document_21", "SM_Trace_Personal_20",
                         "SM_Trace_Wear_27", (-17, 19, -11)),
    "BLD_D2_078_Sp_01": ("SM_Int_Furniture_07", "SM_Int_Furniture_20", "SM_Int_Furniture_10", "SM_Int_Furniture_27",
                         "SM_Int_Decor_40", "SM_Int_Decor_43", "SM_Trace_Medicine_19", "SM_Trace_Textile_13",
                         "SM_Trace_Wear_28", (19, -13, 14)),
    "BLD_D2_078_Sp_02": ("SM_Int_Furniture_13", "SM_Int_Furniture_26", "SM_Int_Furniture_16", "SM_Int_Furniture_17",
                         "SM_Int_Decor_44", "SM_Int_Decor_47", "SM_Trace_Medicine_08", "SM_Trace_Document_22",
                         "SM_Trace_Wear_29", (-12, 17, -18)),
    "BLD_D2_079_Sp_01": ("SM_Int_Furniture_19", "SM_Int_Furniture_32", "SM_Int_Furniture_22", "SM_Int_Furniture_33",
                         "SM_Int_Decor_01", "SM_Int_Decor_05", "SM_Trace_Textile_14", "SM_Trace_Personal_21",
                         "SM_Trace_Wear_30", (15, -21, 12)),
    "BLD_D2_079_Sp_02": ("SM_Int_Furniture_25", "SM_Int_Furniture_38", "SM_Int_Furniture_28", "SM_Int_Furniture_29",
                         "SM_Int_Decor_08", "SM_Int_Decor_11", "SM_Trace_Ceramic_28", "SM_Trace_Meal_10",
                         "SM_Trace_Textile_15", (-19, 14, -15)),
    "BLD_D2_080_Sp_01": ("SM_Int_Furniture_31", "SM_Int_Furniture_44", "SM_Int_Furniture_34", "SM_Int_Furniture_35",
                         "SM_Int_Decor_13", "SM_Int_Decor_17", "SM_Trace_Meal_11", "SM_Trace_Ceramic_29",
                         "SM_Trace_Wear_31", (18, -11, 23)),
    "BLD_D2_080_Sp_02": ("SM_Int_Furniture_37", "SM_Int_Furniture_02", "SM_Int_Furniture_40", "SM_Int_Furniture_39",
                         "SM_Int_Decor_21", "SM_Int_Decor_25", "SM_Trace_Medicine_10", "SM_Trace_Ceramic_30",
                         "SM_Trace_Personal_22", (-14, 22, -13)),
    "BLD_D2_080_Sp_03": ("SM_Int_Furniture_43", "SM_Int_Furniture_08", "SM_Int_Furniture_46", "SM_Int_Furniture_47",
                         "SM_Int_Decor_29", "SM_Int_Decor_33", "SM_Trace_Document_23", "SM_Trace_Personal_23",
                         "SM_Trace_Wear_32", (12, -17, 16)),
    "BLD_D2_081_Sp_01": ("SM_Int_Furniture_01", "SM_Int_Furniture_14", "SM_Int_Furniture_04", "SM_Int_Furniture_05",
                         "SM_Int_Decor_37", "SM_Int_Decor_41", "SM_Trace_Meal_12", "SM_Trace_Ceramic_31",
                         "SM_Trace_Textile_16", (-21, 15, -14)),
    "BLD_D2_081_Sp_02": ("SM_Int_Furniture_07", "SM_Int_Furniture_20", "SM_Int_Furniture_10", "SM_Int_Furniture_45",
                         "SM_Int_Decor_42", "SM_Int_Decor_46", "SM_Trace_Document_24", "SM_Trace_Personal_24",
                         "SM_Trace_Ceramic_32", (16, -14, 18)),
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
    # Leave a clean front-side bay for Plan.floor_fixture() on ground floor rooms.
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


def _compose_subzone_e_room(space: Dict[str, Any], lot: Dict[str, Any], catalog: Dict[str, Any],
                            bounds_probe: Any = None) -> list:
    """Build explicit 3-layer room furnishings for one SubZone_E room."""
    import build_shuangjin_interiors as bi

    spec = _ROOM_RECIPES[space["id"]]
    main_var, seat_var, shelf_var, work_var, func_a, func_b, inc_a, inc_b, inc_c, inc_yaws = spec
    room_box = tuple(v - space["anchorCm"][i % 3] for i, v in enumerate(space["clearBoxCm"]))
    excl = list(bi.exclusion_boxes(space, lot))
    blocked = list(excl)
    items = []
    placed_env: Dict[str, Tuple[float, ...]] = {}

    def top_z(variant: str) -> float:
        if callable(bounds_probe):
            val = bounds_probe(variant)
            if val is not None:
                return float(val)
        return float(catalog[variant]["spanCm"][2])

    def add_ground(item_id: str, variant: str, yaws: Tuple[int, ...], *,
                   prefer_front: bool = False, prefer_west: bool = False,
                   reserve_pad: bool = False) -> Dict[str, Any] | None:
        hit = _place_in_room(
            variant, yaws, room_box, blocked, catalog,
            prefer_front=prefer_front, prefer_west=prefer_west, reserve_fixture_pad=reserve_pad,
        )
        if hit is None and reserve_pad:
            hit = _place_in_room(
                variant, yaws, room_box, blocked, catalog,
                prefer_front=prefer_front, prefer_west=prefer_west, reserve_fixture_pad=False,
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

    def add_on_top(parent: Dict[str, Any], item_id: str, variant: str, dx: float, dy: float,
                   layer: str, rel_yaw: int = 0) -> Dict[str, Any] | None:
        p_env = placed_env[parent["id"]]
        pw, pd, _ = catalog[parent["variant"]]["spanCm"]
        if parent["yawDeg"] % 180:
            pw, pd = pd, pw
        cw, cd, ch = catalog[variant]["spanCm"]
        # Use orthogonal rotation matching validate() envelope rules (0 or 90) when near edge,
        # or explicit intentional yaw when it fits cleanly inside parent top - 2 cm!
        final_yaw = (parent["yawDeg"] + rel_yaw) % 360
        ew, ed = (cd, cw) if final_yaw % 180 else (cw, cd)
        # Clamp (cx, cy) strictly inside parent top with >= 2 cm margin.
        cx = max(p_env[0] + ew / 2.0 + 2.0, min(p_env[3] - ew / 2.0 - 2.0, parent["offsetCm"][0] + dx))
        cy = max(p_env[1] + ed / 2.0 + 2.0, min(p_env[4] - ed / 2.0 - 2.0, parent["offsetCm"][1] + dy))
        tz = top_z(parent["variant"])
        env = (cx - ew / 2.0, cy - ed / 2.0, tz, cx + ew / 2.0, cy + ed / 2.0, tz + ch)
        if env[0] < p_env[0] + 1.0 or env[3] > p_env[3] - 1.0 or env[1] < p_env[1] + 1.0 or env[4] > p_env[4] - 1.0:
            return None
        if env[5] > room_box[5]:
            return None
        if any(_overlaps_box(env, prev) for prev in placed_env.values()):
            return None
        obj = {
            "id": item_id,
            "variant": variant,
            "offsetCm": [round(cx), round(cy), tz],
            "yawDeg": final_yaw,
            "supportId": parent["id"],
            "layer": layer,
        }
        placed_env[item_id] = env
        items.append(obj)
        return obj

    is_gf = space["floor"] == 0
    if space["hasOpenFrontCounter"]:
        # Preserve Counter & Shelves item IDs required by assemble_shuangjin.py:1310 & ShelfLamp!
        counter = add_ground("Counter", main_var, (0, 90, 180, -90), prefer_front=True, reserve_pad=is_gf)
        if counter is None:
            counter = add_ground("Counter", "SM_Int_Furniture_05", (0, 90, 180, -90), prefer_front=True)
        shelves = add_ground("Shelves", shelf_var, (90, -90, 0, 180), prefer_front=False, prefer_west=False, reserve_pad=is_gf)
        bench = add_ground("WorkBench", work_var, (90, -90, 0, 180), prefer_front=False, prefer_west=True, reserve_pad=is_gf)
        add_ground("Seat", seat_var, (0, 90, 180, -90), prefer_front=True, prefer_west=False, reserve_pad=is_gf)
        # Dress Counter (street-visible 3-layer wares) and WorkBench with non-overlapping props.
        surface_primary = counter
        if surface_primary is not None:
            add_on_top(surface_primary, "TradeWares", func_a, -22, 0, "Functional", 0)
            add_on_top(surface_primary, "FrontSample", inc_a, 24, 4, "Incidental", inc_yaws[0])
        if bench is not None:
            add_on_top(bench, "WorkTools", func_b, -28, 0, "Functional", 0)
            add_on_top(bench, "WorkDetail", inc_b, 26, 6, "Incidental", inc_yaws[1])
            add_on_top(bench, "WorkNote", inc_c, 26, -18, "Incidental", inc_yaws[2])
        elif surface_primary is not None:
            add_on_top(surface_primary, "FrontDetail", inc_b, 2, -6, "Incidental", inc_yaws[1])
        _ = shelves
    else:
        table = add_ground("MainTable", main_var, (0, 90, 180, -90), prefer_front=False, prefer_west=False, reserve_pad=is_gf)
        if table is None:
            table = add_ground("MainTable", "SM_Int_Furniture_05", (0, 90, 180, -90), prefer_front=False)
        add_ground("Seat", seat_var, (0, 90, 180, -90), prefer_front=False, prefer_west=False, reserve_pad=is_gf)
        add_ground("Shelves", shelf_var, (90, -90, 0, 180), prefer_front=False, prefer_west=True, reserve_pad=is_gf)
        secondary = add_ground("SideStation", work_var, (90, -90, 0, 180), prefer_front=True, prefer_west=False, reserve_pad=is_gf)
        if table is not None:
            # Layer 2 Functional + Layer 3 Incidental seated flush on measured table top Z.
            add_on_top(table, "StationTools", func_a, -36, 0, "Functional", 0)
            add_on_top(table, "ActivityA", inc_a, 28, 12, "Incidental", inc_yaws[0])
            add_on_top(table, "ActivityB", inc_b, 32, -16, "Incidental", inc_yaws[1])
        if secondary is not None:
            add_on_top(secondary, "SideTools", func_b, -24, 0, "Functional", 0)
            add_on_top(secondary, "SideTrace", inc_c, 26, 4, "Incidental", inc_yaws[2])
        elif table is not None:
            add_on_top(table, "ActivityC", inc_c, 0, -18, "Incidental", inc_yaws[2])

    return items


# Station name, furniture, local x/y, yaw, tabletop service. Keep hanging
# lamps and all stock to the sides of the continuous two-metre walk.
_SHOPS = {
    "BLD_D2_096_Sp_01": (
        ("Counter", "F29", 243, -183, 0, "scrolls"),
        ("Return", "F23", 327, -141, 90, "kettle"),
        ("Shelves", "F16", 382, 9, -90, None),
        ("WorkBench", "F31", 285, 209, 0, "council"),
        ("Seat", "F8", 277, 295, 180, None),
        ("Press", "F5", -160, 48, 90, "lamp"),
        ("Ledger", "F19", -263, 331, 0, "clerk"),
        ("Stool", "F2", 179, 87, -90, None),
    ),
    "BLD_D2_096_Sp_02": (
        ("MainTable", "F7", 310, -276, 0, "tally"),
        ("Seat", "F14", 328, -173, 180, None),
        ("Shelves", "F28", -250, 349, 0, None),
        ("Drying", "F17", 221, 297, 90, "scrolls"),
    ),
    "BLD_D2_099_Sp_01": (
        ("Counter", "F29", 172, -241, 90, "celadon"),
        ("Shelves", "F16", 206, -79, -90, None),
        ("Return", "F11", 206, 77, 90, "kettle"),
        ("WorkBench", "F1", -184, 244, 90, "tea"),
        ("Seat", "F8", 168, 204, -90, None),
    ),
    "BLD_D2_099_Sp_02": (
        ("MainTable", "F25", 182, -193, -90, "freight"),
        ("Shelves", "F10", -170, 309, 0, None),
        ("Seat", "F20", 169, -27, 180, None),
        ("SideStation", "F17", 178, 265, 90, "stores"),
    ),
    "BLD_D2_100_Sp_01": (
        ("Counter", "F29", -192, -148, 0, "kettle"),
        ("Shelves", "F16", -232, -18, 90, None),
        ("WorkBench", "F19", -190, 161, 0, "weigh"),
        ("Tasting", "F5", 229, -89, 90, "hospitality"),
        ("Seat", "F8", 148, -74, 90, None),
        ("TeaChest", "F23", 187, 135, 0, "stock"),
    ),
    "BLD_D2_101_Sp_01": (
        ("Counter", "F17", 191, -132, 90, "robes"),
        ("Shelves", "F16", 204, 35, -90, None),
        ("WorkBench", "F7", -175, 245, 90, "sewing"),
        ("Seat", "F2", 143, 184, -90, None),
        ("PatternBook", "F5", 181, 309, 0, "lamp"),
    ),
    "BLD_D2_101_Sp_02": (
        ("MainTable", "F25", 182, -226, 90, "prep"),
        ("Seat", "F32", 181, -87, 0, None),
        ("Shelves", "F22", 171, 330, 0, None),
        ("SideStation", "F29", -181, 271, 0, "hospitality"),
    ),
}


def _shop(space, lot, catalog):
    import build_shuangjin_interiors as bi

    services = {
        "kettle": (("D13", 37, 0), ("D17", -7, 0), ("C1", -44, -9), ("C9", -43, 8)),
        "celadon": (("D37", 34, 0), ("C4", 1, -5), ("C2", -29, 4), ("C9", -48, -8)),
    }
    items = []
    for key, code, x, y, yaw, service in _SHOPS[space["id"]]:
        model = bi.model(code)
        table = bi.item(key, model, (x, y, 0), yaw, "Primary")
        table["topCm"] = catalog[model]["spanCm"][2]
        items.append(table)
        if service:
            stock = services[service] if service in services else bi.SERVICE[service]
            for i, (prop, u, v) in enumerate(stock):
                name = "Kettle" if prop == "D13" else f"{key}Stock{i}"
                layer = "Functional" if prop.startswith("D") else "Incidental"
                items.append(bi.on_top(table, name, bi.model(prop), (u, v), layer))
    if space["floor"] == 0:
        bi.trade_lamp(lot, items)
    return items


def build_room_specs(layout: Dict[str, Any], bounds_probe: Any = None) -> Dict[str, Any]:
    """Return explicit 3-layer interior recipes for all 51 SubZone_E rooms."""
    specs: Dict[str, Any] = {}
    for space in layout["Spaces"]:
        sid = space["id"]
        if sid in _SHOPS:
            specs[sid] = _shop
        elif sid in _ROOM_RECIPES:
            specs[sid] = lambda sp, lt, cat: _compose_subzone_e_room(sp, lt, cat, bounds_probe)
    return specs


def build_stall_and_scene_specs(layout: Dict[str, Any], terrain_probe: Any = None) -> Dict[str, Any]:
    """Return explicit non-modulo stall, scene, and measured ground-bearing recipes for SubZone_E."""
    _ = (layout, terrain_probe)
    bearings: Dict[str, Any] = {
        "STL_D2_099_Stock": 377.25,
        "STL_D2_100_Stock": 422.75,
        "STL_D2_112_Stock": 455,
    }
    for group in (SUBZONE_E_STALLS, SUBZONE_E_SCENES):
        for item_id, spec in group.items():
            if "ground_bearings" in spec:
                bearings[item_id] = spec["ground_bearings"]
    return {
        "stalls": {k: dict(v) for k, v in SUBZONE_E_STALLS.items()},
        "scenes": {k: dict(v) for k, v in SUBZONE_E_SCENES.items()},
        "ground_bearings": bearings,
    }


def build_site_items(plan: Any) -> None:
    """Append SubZone_E lanterns, Shrine-Foot incense anchor (M12), and pocket-garden dressing."""
    if "BLD_D2_096" in plan.rows:
        binder = plan.site_items(2, "Bookbinder", "BLD_D2_096", "Kit_D2_09", dry=True)
        binder("Brazier", "Light_HearthEmbers_01", (236, -34, 0), 0)
    # The placement pass has already fitted each pot in its parent's frame.
    # Reuse its actual world-space lid for the district cooking batch.
    for key in ("BLD_D2_096_Sp_01_Kettle", "BLD_D2_100_Sp_01_Kettle"):
        kettle = plan.rows.get(key)
        if kettle and "M11" not in kettle["motionIds"]:
            kettle["motionIds"].append("M11")
            kettle["sourceId"] = key
    # 1. Shrine-Foot Rest Pavilion (CONN_D2_069, SM_Conn_MarketArcade_09, dry=True):
    #    Hanging lanterns seated flush against pavilion lantern hanger rail underside (z = 362.0)
    #    and pilgrim rest bench vignette on z = 56.0 cm cypress seat planks.
    if "CONN_D2_069" in plan.rows:
        pav = plan.site_items(2, "ShrineFoot", "CONN_D2_069", "Conn_MarketArcade_09", dry=True)
        pav("WestLantern", "Light_StreetLantern_01", (-224, -152, 362.0))
        pav("EastLantern", "Light_StreetLantern_01", (224, -152, 362.0))
        pav("RearLantern", "Light_StreetLantern_05", (0, 152, 362.0))
        # Smoldering bronze incense brazier (ART-031 M12 motion anchor) + gourd dipper & straw capes.
        brazier = pav("IncenseBrazier", "Trace_Ceramic_04", (-42, 166, 56.0), 18)
        if "M12" not in brazier["motionIds"]:
            brazier["motionIds"].append("M12")
        brazier["sourceId"] = brazier["id"]
        pav("GourdDipper", "Trace_Ceramic_02", (-6, 163, 56.0), -14)
        pav("TeaCup", "Trace_Ceramic_09", (18, 171, 56.0), 22)
        pav("StrawCapeA", "Trace_Textile_04", (50, 166, 56.0), -11)
        pav("StrawCapeB", "Trace_Textile_01", (-248, -178, 56.0), 9)
        pav("WaterFlask", "Trace_Ceramic_05", (-192, -174, 56.0), -19)

    # 2. West Moon-Gate Terrace Pocket Garden (CONN_D2_070, SM_Conn_CourtyardWall_08):
    #    Hanging lanterns on pier brackets (z = 286.0) + terracotta camellias & bamboo broom on flat 567 cm flagging.
    if "CONN_D2_070" in plan.rows:
        gate_hang = plan.site_items(2, "WestGarden", "CONN_D2_070", "Conn_CourtyardWall_08")
        gate_hang("WestLantern", "Light_StreetLantern_01", (-206, -48, 286.0))
        gate_hang("EastLantern", "Light_StreetLantern_05", (206, -48, 286.0))
        garden = plan.site_items(2, "WestGarden", "CONN_D2_070", "Conn_CourtyardWall_08", "Street_D2")
        garden("CamelliaEast", "Trade_Garden_01", (232, 92, 7.0), 17)
        garden("CamelliaFront", "Trade_Garden_05", (238, -96, 7.0), -23)
        garden("CamelliaInner", "Trade_Garden_01", (156, 88, 7.0), -28)
        garden("BambooBroom", "Trade_Domestic_04", (162, -78, 7.0), 34)

    # 3. North-Border SouthMarketAlley Moon Gate (CONN_D2_014, SM_Conn_CourtyardWall_08):
    #    Warm pair of flanking lanterns illuminating V10/V6 approach at dusk/night.
    if "CONN_D2_014" in plan.rows:
        north_gate = plan.site_items(2, "NorthGate", "CONN_D2_014", "Conn_CourtyardWall_08")
        north_gate("WestLantern", "Light_StreetLantern_01", (-206, -48, 286.0))
        north_gate("EastLantern", "Light_StreetLantern_05", (206, -48, 286.0))

    # 4. Customs-Lane Bamboo Basketry Shop (BLD_D2_097): soaking bamboo tub clear of corner post.
    if "BLD_D2_097" in plan.rows:
        lot97 = plan.rows["BLD_D2_097"]
        plan.add(
            2, "Basketry_SoakTub", "BLD_D2_097", "SM_Trade_Domestic_09",
            lot97["locationCm"], lot97["yawDeg"], (-260, -310, -2.83), -15,
            support="Ground", layer="Functional", connectors=("LNK_D2_NorthBorderCartway",),
        )


def get_cycles_cameras() -> Dict[str, Dict[str, Any]]:
    """Return locked Cycles critique cameras for SubZone_E (day, detail, reverse, plan, 18:30, 23:00)."""
    return {
        "Terrace_Walk": dict(locationCm=(-3420, 14610, 728), targetCm=(260, 14500, 645),
                             lensMm=32, time="11:00"),
        "Terrace_Rail": dict(locationCm=(3020, 14655, 783), targetCm=(3260, 15050, 684),
                             lensMm=36, time="11:00"),
        "Terrace_Tea": dict(locationCm=(3410, 14475, 634), targetCm=(3640, 14326, 575),
                            lensMm=27, time="18:30"),
        "Pilgrim_Stand": dict(locationCm=(888, 14475, 560), targetCm=(662, 14361, 493),
                              lensMm=26, time="18:30"),
        "Binder_Threshold": dict(locationCm=(-323, -13365, 508), targetCm=(-550, -13570, 459),
                                 lensMm=23, time="11:00"),
        "Binder_Return": dict(locationCm=(-324, -13610, 506), targetCm=(-540, -13420, 448),
                              lensMm=26, time="23:00"),
        "Celadon_Threshold": dict(locationCm=(-2780, 13499, 470), targetCm=(-2640, 13767, 428),
                                  lensMm=23, time="11:00"),
        "Tea_Threshold": dict(locationCm=(-210, 13925, 541), targetCm=(-345, 14155, 487),
                              lensMm=24, time="18:30"),
        "Tailor_Return": dict(locationCm=(5250, 14050, 640), targetCm=(5400, 13700, 579),
                              lensMm=25, time="11:00"),
        "C10_ShrineFoot": {
            "locationCm": (1350, 13650, 690),
            "targetCm": (2150, 14650, 720),
            "lensMm": 28,
            "time": "11:00",
        },
        "C10_ShrineFoot_Reverse": {
            "locationCm": (2920, 14560, 790),
            "targetCm": (2150, 14650, 745),
            "lensMm": 28,
            "time": "11:00",
        },
        "C10_ShrineFoot_Detail": {
            "locationCm": (2010, 14610, 755),
            "targetCm": (2165, 14815, 685),
            "lensMm": 35,
            "time": "11:00",
        },
        "C10_ShrineFoot_Night": {
            "locationCm": (1350, 13650, 690),
            "targetCm": (2150, 14650, 720),
            "lensMm": 28,
            "time": "23:00",
        },
        "V10_NorthCartway_Dusk": {
            "locationCm": (-860, -11980, 535),
            "targetCm": (-250, -13250, 485),
            "lensMm": 26,
            "time": "18:30",
        },
        "V6_BasketryCartway": {
            "locationCm": (2750, -12480, 585),
            "targetCm": (3400, -13450, 565),
            "lensMm": 28,
            "time": "11:00",
        },
        "V4_WestMoonGarden": {
            "locationCm": (-6680, 14120, 735),
            "targetCm": (-7150, 14550, 725),
            "lensMm": 28,
            "time": "11:00",
        },
        "TreePit_CONN_D2_046": {
            "locationCm": (220, 12030, 515),
            "targetCm": (545, 12355, 392),
            "lensMm": 35,
            "time": "11:00",
        },
    }
