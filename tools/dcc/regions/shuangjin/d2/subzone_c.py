"""Wave 2 D2 SubZone_C plugin hook (Cross-Canal Tea & Porcelain Arcade & East Terrace Artisan Alley; ARCH-006).

Owns exclusively:
- Connectives: SM_Conn_MasonryRetain_02 (CONN_D2_040, CONN_D2_065), SM_Conn_CourtyardWall_02 (CONN_D2_008, CONN_D2_066)
- Strict read-only reuse of frozen SM_Conn_OverheadSpan_02/08.fbx (CONN_D2_063, CONN_D2_064) — never modified
- Interiors (40 rooms across 19 buildings): BLD_D2_001..008, BLD_D2_016..022, BLD_D2_090..093
- Stalls (29): STL_D2_003..083 (step 4), STL_D2_092..095, STL_D2_103..106
- Scenes (10): SCN_D2_30..32, SCN_D2_38..40, SCN_D2_47..49, SCN_D2_60
- Site items: SubZone_C crossing lantern garlands, overhead span lanterns, celadon steam anchors & terrace dressing
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Tuple

SUBZONE_ID = "c"
OWNED_CONNECTIVES: Tuple[str, ...] = (
    "SM_Conn_MasonryRetain_02",
    "SM_Conn_CourtyardWall_02",
)
OWNED_LANDMARKS: Tuple[str, ...] = ()

# Frozen baseline SHA-256 hashes for read-only OverheadSpan_02/08 (reused by CONN_D2_063/064).
FROZEN_OVERHEAD_SPAN_SHA256: Dict[str, str] = {
    "SM_Conn_OverheadSpan_02": "a8b2af3cb75e20e9ce88355972947e8cb7b00e1a65b7aa2849305082fc55752b",
    "SM_Conn_OverheadSpan_08": "1f5f9425745d5aff0885b911025d730ceb429d51ddd285679b92e3b6ee0beaf6",
}

# Seeded baseline recipes (superseded below by full non-modulo SubZone_C compositions).
BASELINE_STALLS: Dict[str, str] = {
    "STL_D2_092": "CeladonTasting S6:C2,C4,M4 G33",
    "STL_D2_093": "PorcelainGrading S27 F16 G15",
    "STL_D2_094": "OolongRoast S30:G3,G5,C5 G20",
    "STL_D2_095": "BrocadeTrim S34:T3,T6,I4 G24",
}

BASELINE_SCENES: Dict[str, str] = {
    "SCN_D2_38": "SimmerCeladonTea A10:C10,C11,M6 P5",
    "SCN_D2_39": "PaintCobaltGlaze A13:C14,C15,I11 D16",
    "SCN_D2_40": "StretchBrocadeSieve D18 A14:T1,H3 P11",
}


# ---------------------------------------------------------------------------
# Sculpted Connective Helpers: SM_Conn_MasonryRetain_02 & SM_Conn_CourtyardWall_02
# ---------------------------------------------------------------------------


def _flag_slab(
    m: Any,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    bed: float,
    top: float,
    idx: int,
    *,
    bevel: float = 0.85,
) -> None:
    """Beveled Song dressed flagstone slab with crosswise grain UV (LD1)."""
    from build_shuangjin_connectives import FLAG, PLAIN

    corners = ((-1, -1), (1, -1), (1, 1), (-1, 1))
    cx, cy = (x0 + x1) * 0.5, (y0 + y1) * 0.5
    rw, rd = x1 - x0, y1 - y0
    rings = [
        [(cx + i * (rw * 0.5 - cut), cy + k * (rd * 0.5 - cut), h) for i, k in corners]
        for h, cut in ((bed, 0.0), (top - bevel, 0.0), (top, bevel))
    ]
    u = 0.37 + 0.26 * ((5 * idx + 3) % 11) / 10.0
    uv = [(u + k * (rd * 0.5 - 1.0) * 0.0018, 0.5685 - i * (rw * 0.5 - 1.0) * 0.0018) for i, k in corners]
    m.loft(rings, PLAIN, top=FLAG, top_uv=uv)


def _build_masonry_retain_02(m: Any) -> None:
    """Sculpted Song East-Terrace Retaining Wall & Moon-Gate Landing (SM_Conn_MasonryRetain_02).

    Used at CONN_D2_040 (BazaarEastAvenue, yaw 104) and CONN_D2_065 (EastTerraceLane, yaw 90).
    In both placements local -Y faces uphill east toward D4 and local +Y faces downhill west
    toward the street/alley.

    Exact catalog bounds: X in [-290, 290], Y in [-112, 112], Z in [0, 235].
    Slots: ConnectiveStoneClamp, CurvedFlagstoneClamp.
    Triangle target: 10k-22k tris (<= 25k Part 3 cap).
    """
    from build_shuangjin_connectives import BED, FLAG, PLAIN, SCROLL, SIDES, series

    w, d, h = m.row["spanCm"]  # 580, 224, 235
    hw, hd = w * 0.5, d * 0.5  # 290, 112

    # --- 1. Continuous Grounded Ashlar Foundation Plinth (exact [-290, -112, 0]..[290, 112, 10]) ---
    m.box(BED, (0, 0, 5.0), (w, d, 10.0), 0.9)
    # Recessed dark mortar backing core strictly behind the narrowest top course (Y in [-110, +21.0] < 24.0)
    m.box(BED, (0, -44.5, 99.0), (w - 4.0, 131.0, 178.0))

    # --- 2. Six-Course Battered Running-Bond Limestone Retaining Wall (Z = 10..192 cm) ---
    # Uphill back stays anchored at Y = -112; downhill +Y face batters cleanly from +42 -> +24 cm.
    course_zs = (10.0, 41.0, 72.0, 103.0, 134.0, 163.0, 192.0)
    # Split courses horizontally around the 4 pilasters (at X = -274, -104, +104, +274)
    for c_idx, (z0, z1) in enumerate(zip(course_zs, course_zs[1:])):
        frac = c_idx / 5.0
        y_front = 42.0 - 18.0 * frac
        depth_c = y_front - (-hd)
        cy = (-hd + y_front) * 0.5
        dz = z1 - z0
        zc = (z0 + z1) * 0.5
        # Staggered running-bond block lengths across the 580 cm frontage
        if c_idx % 2 == 0:
            xs = (-290.0, -218.0, -145.0, -72.0, 0.0, 72.0, 145.0, 218.0, 290.0)
        else:
            xs = (-290.0, -252.0, -180.0, -108.0, -36.0, 36.0, 108.0, 180.0, 252.0, 290.0)
        for a, b in zip(xs, xs[1:]):
            mat = SCROLL if c_idx == 4 else PLAIN
            m.box(mat, ((a + b) * 0.5, cy, zc), (b - a - 0.55, depth_c, dz - 0.5), 1.35)

    # Proud carved cloud-scroll belt string-course at Z = 134..152 wrapping front (+Y) & ends (+-X)
    m.box(SCROLL, (0, 31.0, 143.0), (w - 1.0, 6.0, 14.0), 0.7)
    for s in SIDES:
        m.box(SCROLL, (s * (hw - 1.5), -38.0, 143.0), (3.0, 142.0, 14.0), 0.5)

    # --- 3. Four Sculpted Batter Buttress Pilasters & Recessed Moon-Gate Scholar Bench ---
    pilaster_xs = (-274.0, -104.0, 104.0, 274.0)
    for px in pilaster_xs:
        # Chamfered stone shoe seated on lower curb apron (Z = 10..44 cm)
        m.box(BED, (px, 36.0, 27.0), (30.0, 34.0, 34.0), 1.3)
        m.box(PLAIN, (px, 35.0, 46.5), (31.5, 36.0, 7.0), 0.9)
        # Tapered battered limestone buttress shaft (Z = 50..192 cm, 3 stepped segments) + recessed vertical flutes
        for seg, (sz0, sz1, sy_f, sw) in enumerate(
            ((50.0, 96.0, 47.0, 26.0), (96.0, 144.0, 42.0, 24.5), (144.0, 192.0, 38.0, 23.0))
        ):
            m.box(PLAIN, (px, sy_f - 14.0, (sz0 + sz1) * 0.5), (sw, 28.0, sz1 - sz0 - 0.3), 1.1)
            # Proud chamfered pilaster corner beads framing a recessed stone flute panel on the +Y face
            for side in SIDES:
                m.box(PLAIN, (px + side * (sw * 0.36), sy_f + 0.6, (sz0 + sz1) * 0.5), (3.4, 2.2, sz1 - sz0 - 4.0), 0.35)
        # Carved scroll collar & moulded capital supporting parapet newel
        m.box(SCROLL, (px, 26.0, 184.0), (26.0, 30.0, 10.0), 0.6)
        m.box(PLAIN, (px, 25.0, 195.0), (29.0, 33.0, 10.0), 0.9)

    # Central recessed moon-gate landing stone bench between inner pilasters (X in [-86, +86], top Z = 48.0 cm!)
    # Three carved stone corbel brackets supporting a thick chamfered limestone seat slab
    for bx in (-66.0, 0.0, 66.0):
        m.box(PLAIN, (bx, 48.0, 26.0), (14.0, 32.0, 32.0), 1.1)
        m.box(SCROLL, (bx, 60.0, 36.0), (16.0, 12.0, 14.0), 0.7)
    m.box(PLAIN, (0, 50.0, 45.0), (176.0, 38.0, 6.0), 1.0, solid=True)
    # Recessed decorative cloud-scroll backrest panel above the bench (Z = 60..124 cm)
    m.box(PLAIN, (0, 35.5, 92.0), (164.0, 5.0, 64.0), 0.8)
    m.box(SCROLL, (0, 38.5, 92.0), (146.0, 4.0, 46.0), 0.5)
    # Carved stone drip-hood & lotus bosses framing the bench niche
    m.box(PLAIN, (0, 39.0, 127.0), (172.0, 10.0, 7.0), 0.8)

    # Three stone drainage weep-spouts in outer bays + bench flanks (X = -190, +190, Z = 54 cm)
    for wx in (-225.0, -155.0, 155.0, 225.0):
        m.box(BED, (wx, 40.0, 54.0), (14.0, 16.0, 12.0), 0.6)
        m.box(PLAIN, (wx, 48.0, 51.0), (16.0, 14.0, 5.0), 0.5)
        m.box(SCROLL, (wx, 46.0, 60.0), (18.0, 10.0, 6.0), 0.4)

    # --- 4. Downhill (+Y) Dressed Stone Runnel, Cross-Flagstone Grates & Central 2-Step Landing ---
    # Inner curb & outer street curb flanking the sunken runnel (Y in [42..112], Z = 10..24)
    for lx0, lx1 in ((-290.0, -96.0), (96.0, 290.0)):
        cx, rw = (lx0 + lx1) * 0.5, lx1 - lx0
        # Outer street curb stones (hitting exact Y = +112.0!)
        for k in range(3):
            a = lx0 + k * rw / 3.0
            b = lx0 + (k + 1) * rw / 3.0
            m.box(PLAIN, ((a + b) * 0.5, 105.0, 16.0), (b - a - 0.5, 14.0, 12.0), 0.9)
        # Inner toe curb stones
        m.box(PLAIN, (cx, 48.0, 16.0), (rw - 0.5, 14.0, 12.0), 0.9)
        # Runnel channel cobble floor (Z = 10..13)
        m.box(BED, (cx, 76.5, 11.5), (rw, 44.0, 3.0))
        # Five crosswise flagstone bridge-slats across each side runnel
        for j, fx in enumerate(series(lx0 + 24.0, lx1 - 24.0, 4)):
            _flag_slab(m, fx - 7.5, fx + 7.5, 55.0, 98.0, 13.0, 20.5, j + (0 if lx0 < 0 else 5), bevel=0.6)

    # Central stepped moon-gate approach landing (X in [-96, +96], Y in [46, 112], Z = 10..24)
    # Step 1 (outer Y = 80..112, Z = 10..17) and Step 2 (inner Y = 46..80, Z = 10..24) + scrolled stone cheek wings
    for k, (sx0, sx1) in enumerate(((-96.0, -32.0), (-32.0, 32.0), (32.0, 96.0))):
        _flag_slab(m, sx0 + 0.3, sx1 - 0.3, 80.5, 112.0, 10.0, 17.0, k * 2)
        _flag_slab(m, sx0 + 0.3, sx1 - 0.3, 46.0, 80.5, 10.0, 24.0, k * 2 + 1)
    for s in SIDES:
        # Stepped stone cheek curb framing the central landing steps cleanly into the side runnels
        m.box(PLAIN, (s * 96.0, 64.0, 19.0), (10.0, 36.0, 18.0), 0.9)
        m.box(SCROLL, (s * 96.0, 96.0, 15.5), (10.0, 30.0, 11.0), 0.7)

    # --- 5. Upper Terrace Flagstone Landing Walk (Y in [-112, +18], Z = 192..204 cm) ---
    # 8 staggered beveled flagstone slabs forming a walkable East-Terrace upper deck
    deck_xs = (-290.0, -218.0, -145.0, -72.0, 0.0, 72.0, 145.0, 218.0, 290.0)
    for idx, (ax, bx) in enumerate(zip(deck_xs, deck_xs[1:])):
        y_split = -44.0 if idx % 2 == 0 else -52.0
        _flag_slab(m, ax + 0.3, bx - 0.3, -112.0, y_split - 0.2, 192.0, 204.0, idx * 2)
        _flag_slab(m, ax + 0.3, bx - 0.3, y_split + 0.2, 18.0, 192.0, 204.0, idx * 2 + 1)

    # --- 6. Sculpted Song Parapet Balustrade & Turned Lotus-Bud Newel Piers (Z = 200..235.0 cm!) ---
    for px0, px1 in ((-260.0, -118.0), (-90.0, 90.0), (118.0, 260.0)):
        cx, rw = (px0 + px1) * 0.5, px1 - px0
        # Parapet dado rail & carved scroll relief panels on both faces
        m.box(BED, (cx, 24.0, 209.0), (rw - 0.4, 15.0, 14.0), 0.7)
        for face in SIDES:
            m.box(SCROLL, (cx, 24.0 + face * 7.8, 209.0), (rw - 12.0, 1.4, 9.5), 0.3)
        # Moulded beveled coping stone rail (top Z = 221 cm)
        m.box(PLAIN, (cx, 24.0, 218.5), (rw, 19.0, 5.5), 0.8)

    # Four square sculpted newel piers with lotus-bud finials hitting exact Z = 235.0 cm!
    for px in pilaster_xs:
        m.box(PLAIN, (px, 24.0, 211.0), (24.0, 22.0, 20.0), 1.0)
        m.box(SCROLL, (px, 24.0, 216.0), (25.2, 23.2, 5.5), 0.4)
        m.box(PLAIN, (px, 24.0, 222.5), (27.0, 25.0, 4.0), 0.7)
        # Turned lotus bud finial peaking at exact Z = 235.0 cm
        m.tube(
            PLAIN,
            [(px, 24.0, 224.5 + 10.5 * t) for t in (0.0, 0.28, 0.58, 0.84, 1.0)],
            (6.4, 7.2, 5.6, 3.0, 1.2),
            12,
        )

    # --- 7. Clean UBX Collision Hulls ---
    m.block((0, -35.0, 102.0), (w, 154.0, 204.0))       # Main retaining wall + upper terrace deck
    m.block((0, 24.0, 219.5), (w, 26.0, 31.0))          # Parapet balustrade & newels
    m.block((0, 77.0, 11.0), (w, 70.0, 22.0))           # Downhill runnel curb & 2-step landing
    m.block((0, 50.0, 24.0), (176.0, 38.0, 48.0))       # Central stone bench

    m.eye = ((-w * 0.34, d * 0.5 + 315.0, 175.0), (0, 0, 118.0))
    m.inside = ((w * 0.42, -d * 0.5 - 265.0, 245.0), (0, 0, 160.0))


def _build_courtyard_wall_02(m: Any) -> None:
    """Sculpted Song Brocade-Drying Courtyard Wall & Moon Gate (SM_Conn_CourtyardWall_02).

    Used at CONN_D2_066 (EastTerraceLane, V1 brocade weaver courtyard) and CONN_D2_008
    (NorthMarketAlley), plus LanternFork_Screen (D4).

    Exact catalog bounds: X in [-255, 255], Y in [-53, 53], Z in [0, 364].
    Clear circular moon-gate opening: center Z = 152, R_inner = 150 -> crown clear Z = 302 cm
    (>= 300 cm Clearance socket & >= 260 cm AC-003), walk-through foot width 135+ cm.
    Slots: ConnectiveStoneClamp, WeatheredPlasterClamp, RoofTileWrap, TimberWrap.
    Triangle target: 14k-22k tris (<= 25k Part 3 cap).
    """
    from build_shuangjin_connectives import (
        BED,
        COPING,
        LIME,
        PLAIN,
        SCROLL,
        SIDES,
        TILE,
        WOOD,
        section,
        series,
    )

    w, d, h = m.row["spanCm"]  # 510, 106, 364
    hw = w * 0.5               # 255
    depth = 52.0               # Wall core Y in [-26, +26]
    center_z = 152.0
    r_inner = 150.0            # Crown clear Z = 302.0 cm >= 300 cm!
    r_outer = 162.0
    sill_z = 14.0              # Grounded dressed limestone step threshold

    def crest(x: float) -> float:
        # Sweeping Song wave-crest wall top: high over moon-gate crown, dipping gently over flanks
        t = x / hw
        return 334.0 - 20.0 * (math.sin(t * math.pi * 0.82) ** 2)

    # --- 1. Continuous UV-Registered Limewash Plaster Wall Core with Circular Moon-Gate Cutout ---
    uv: Dict[int, Tuple[float, float]] = {}

    def dressed_strip(a: float, b: float, z_lo: Tuple[float, float], z_hi: Tuple[float, float]) -> None:
        ids = m.loft(
            [section(x, 0, depth, za, zb) for x, za, zb in ((a, z_lo[0], z_hi[0]), (b, z_lo[1], z_hi[1]))],
            LIME,
        )
        for ring in (ids[0], ids[1]):
            for idx in ring:
                uv[idx] = (
                    0.5 + 0.978 * m.verts[idx].x / w,
                    0.009 + 0.854 * m.verts[idx].z / 335.0,
                )

    x_sill = math.sqrt(max(0.0, r_outer * r_outer - (center_z - sill_z) ** 2))
    xs_flank = series(-hw, hw, 44)
    xs_ring = series(-r_outer, r_outer, 28)
    xs = sorted({x for x in xs_flank if abs(x) > r_outer} | set(xs_ring) | {-x_sill, x_sill})
    for a, b in zip(xs, xs[1:]):
        mid = (a + b) * 0.5
        if abs(mid) > r_outer:
            # Solid flank wall above ashlar dado (Z = 44..crest)
            dressed_strip(a, b, (44.0, 44.0), (crest(a), crest(b)))
        else:
            da = math.sqrt(max(0.0, r_outer * r_outer - a * a))
            db = math.sqrt(max(0.0, r_outer * r_outer - b * b))
            # Upper spandrel above circular moon-gate arch
            dressed_strip(a, b, (center_z + da, center_z + db), (crest(a), crest(b)))
            # Lower spandrel corners strictly outside threshold span (zero coplanar overlap on sill!)
            if abs(mid) > x_sill + 0.5:
                la = max(sill_z + 1.0, center_z - da)
                lb = max(sill_z + 1.0, center_z - db)
                dressed_strip(a, b, (0.0, 0.0), (la, lb))

    # Apply continuous plaster UVs including clean end returns at x = +-hw
    cursor = 0
    for ids in m.faces:
        if ids[0] in uv:
            x0 = m.verts[ids[0]].x
            if abs(abs(x0) - hw) < 0.05 and all(abs(m.verts[i].x - x0) < 0.05 for i in ids):
                inner = 1.0 if x0 < 0 else -1.0
                m.uvs[cursor : cursor + len(ids)] = [
                    (
                        max(0.004, min(0.996, uv[i][0] + inner * (m.verts[i].y + depth * 0.5) / w)),
                        max(0.004, min(0.996, uv[i][1])),
                    )
                    for i in ids
                ]
            else:
                m.uvs[cursor : cursor + len(ids)] = [
                    (max(0.004, min(0.996, uv[i][0])), max(0.004, min(0.996, uv[i][1])))
                    for i in ids
                ]
        cursor += len(ids)

    # --- 2. Grounded Ashlar Dado Plinth, End Quoins & Dressed Moon-Gate Threshold Sill ---
    # Continuous grounded limestone threshold sill across full moon-gate foot (Z = 0..14.5 cm, clean dressed top)
    m.box(BED, (0, 0, 4.5), (w, depth + 14.0, 9.0), 1.0)
    m.box(PLAIN, (0, 0, 11.75), (r_outer * 2.0 + 4.0, depth + 16.0, 5.5), 0.9)
    # Flanking coursed ashlar dado plinths (Z = 9..48 cm) + end-pier stone quoins
    for s in SIDES:
        span_f = hw - r_outer
        fx = s * (r_outer + span_f * 0.5)
        m.box(BED, (fx, 0, 18.0), (span_f, depth + 10.0, 18.0), 1.1)
        m.box(PLAIN, (fx, 0, 35.0), (span_f, depth + 11.0, 16.0), 1.0)
        m.box(SCROLL, (fx, 0, 45.5), (span_f + 1.0, depth + 13.0, 5.5), 0.6)
        # End pier quoins alternating courses up to eave
        for k in range(7):
            qz = 68.0 + k * 34.0
            qw = 14.0 if k % 2 == 0 else 10.0
            m.box(PLAIN, (s * (hw - qw * 0.5), 0, qz), (qw, depth + 5.0, 32.5), 0.85)
        # Proud stone pier cap under eave
        m.box(PLAIN, (s * (hw - 8.0), 0, 306.0), (18.0, depth + 10.0, 8.0), 0.8)

    # --- 3. Sculpted 36-Voussoir Circular Limestone Moon Gate Surround (3A · Round openings) ---
    start_ang = math.asin((sill_z - center_z) / r_inner)
    angles = series(start_ang, math.pi - start_ang, 36)
    for i, (a, b) in enumerate(zip(angles, angles[1:])):
        joint = 0.0022
        is_keystone = i in (17, 18)
        is_springer = i in (0, 35)
        y_half = depth * 0.5 + (6.2 if is_keystone else 4.8)

        def _arch_stone(r0: float, r1: float, y0: float, y1: float, mat: Any) -> None:
            m.loft(
                [
                    [
                        (r * math.cos(t), y, center_z + r * math.sin(t))
                        for t, r in ((a + joint, r0), (b - joint, r0), (b - joint, r1), (a + joint, r1))
                    ]
                    for y in (y0, y1)
                ],
                mat,
            )

        _arch_stone(r_inner, r_outer + (1.5 if is_keystone else 0.3), -y_half, y_half, SCROLL if is_keystone else PLAIN)
        for side in SIDES:
            yf = side * y_half
            _arch_stone(r_inner + 1.5, r_outer + 0.6, yf - 1.3, yf + 1.3, SCROLL if (is_keystone or is_springer) else PLAIN)
            _arch_stone(r_outer - 1.5, r_outer + 2.2, yf - 1.8, yf + 1.8, BED)

    # Carved cloud-scroll crown plaque centered cleanly above moon-gate keystone + twin lotus bosses
    m.box(PLAIN, (0, 0, 320.0), (112.0, depth + 12.0, 14.0), 1.1)
    for side in SIDES:
        m.box(SCROLL, (0, side * (depth * 0.5 + 6.5), 320.0), (94.0, 3.0, 9.0), 0.4)
        for bx in (-66.0, 66.0):
            m.tube(SCROLL, [(bx, side * (depth * 0.5 + 2.0), 318.0), (bx, side * (depth * 0.5 + 8.5), 318.0)], (7.0, 5.2), 12)

    # --- 4. Brocade-Drying Timber Brackets, Housed Knee Braces, Turned Drying Poles & Lattice Frames ---
    for s in SIDES:
        fx = s * 208.0  # Flank bay center (X in [164..252])
        # Recessed Song diamond-lattice courtyard window frame on both faces (Z = 118..172 cm) + stone drip-hood
        for side in SIDES:
            wy = side * (depth * 0.5 + 1.5)
            wz = 145.0
            # Stone outer surround, sill & carved drip-cap hood
            m.box(PLAIN, (fx, wy, wz), (52.0, 5.0, 54.0), 0.8)
            m.box(PLAIN, (fx, wy + side * 2.5, wz + 29.5), (60.0, 9.0, 6.0), 0.7)
            m.box(SCROLL, (fx, wy + side * 2.0, wz - 29.5), (56.0, 8.0, 5.5), 0.6)
            m.box(WOOD, (fx, wy + side * 1.2, wz), (42.0, 3.5, 44.0), 0.4)
            # Crossed Song wooden lattice muntins
            for dm in (-13.0, 0.0, 13.0):
                m.box(WOOD, (fx + dm, wy + side * 3.0, wz), (3.0, 2.2, 40.0))
                m.box(WOOD, (fx, wy + side * 3.0, wz + dm), (38.0, 2.2, 3.0))
            for diag in SIDES:
                m.beam(
                    WOOD,
                    (fx - 17.0, wy + side * 3.2, wz - diag * 17.0),
                    (fx + 17.0, wy + side * 3.2, wz + diag * 17.0),
                    2.5,
                )

            # Mortised cantilevered timber brocade-drying rack on upper flank (Z = 256 cm, Y out to +-44 cm!)
            # Brackets shifted cleanly outward from moon-gate shoulder lantern at X = +-158
            y_wall = side * (depth * 0.5)
            y_tip = side * 43.0
            for bx in (fx - s * 16.0, fx + s * 32.0):
                # Wall ledger post + cantilevered horizontal arm + housed diagonal knee brace + end peg
                m.box(WOOD, (bx, y_wall + side * 2.5, 240.0), (7.0, 5.0, 38.0), 0.4)
                m.box(WOOD, (bx, (y_wall + y_tip) * 0.5, 256.0), (6.5, abs(y_tip - y_wall) + 4.0, 7.0), 0.4)
                m.beam(WOOD, (bx, y_wall + side * 2.0, 226.0), (bx, y_tip - side * 4.0, 253.0), 5.0)
                m.box(WOOD, (bx, y_tip + side * 1.5, 259.5), (5.0, 4.0, 7.0), 0.3)
            # Turned hardwood brocade-drying pole + carved wooden weight-bar cleat suspended underneath
            pole_a = min(fx - s * 22.0, fx + s * 38.0)
            pole_b = max(fx - s * 22.0, fx + s * 38.0)
            m.tube(WOOD, [(pole_a, y_tip - side * 2.0, 261.0), (pole_b, y_tip - side * 2.0, 261.0)], 2.6, 10)
            m.box(WOOD, ((pole_a + pole_b) * 0.5, y_wall + side * 5.0, 252.0), (48.0, 4.0, 6.0), 0.35)
            # Dedicated high timber lamp hanger arm on moon-gate shoulder (X = +-158, Z = 296 cm, crisp negative space!)
            hx = s * 158.0
            m.box(WOOD, (hx, (y_wall + y_tip) * 0.5, 296.0), (7.0, abs(y_tip - y_wall) + 3.0, 6.5), 0.4)
            m.beam(WOOD, (hx, y_wall + side * 1.5, 278.0), (hx, y_tip - side * 4.0, 294.0), 4.2)
            # Lower timber tie-cleat rail for weighting wet brocade hems (Z = 82 cm)
            m.box(WOOD, (fx, y_wall + side * 3.5, 82.0), (66.0, 7.0, 6.5), 0.4)
            for peg_x in (fx - 26.0, fx, fx + 26.0):
                m.tube(WOOD, [(peg_x, y_wall + side * 5.0, 82.0), (peg_x, y_wall + side * 13.0, 85.0)], 1.6, 8)

    # --- 5. Timber Eave Purlins, Rafter Tails & Sweeping Song Wave-Crest Barrel-Tile Coping Roof ---
    # Exact outer reach: X in [-255, +255], Y in [-53.0, +53.0], peak Z = 364.0 cm!
    roof_xs = series(-hw + 1.0, hw - 1.0, 34)
    for s in SIDES:
        # Dressed coping cornice beneath tile bed
        m.loft([section(x, s * 18.0, 36.0, crest(x) - 3.0, crest(x) + 4.0) for x in roof_xs], COPING)
        # Exposed longitudinal timber eave purlin tucked under overhanging tile drip
        m.tube(WOOD, [(x, s * 36.0, crest(x) - 5.5) for x in roof_xs], 4.2, 8)
        # Individual timber rafter tails & concave Song barrel-tile ribs reaching exact Y = +-53.0 cm!
        for j, x in enumerate(series(-hw + 7.0, hw - 7.0, 32)):
            cz = crest(x)
            if j % 2 == 0:
                m.beam(WOOD, (x, s * 16.0, cz + 4.0), (x, s * 47.0, cz - 4.0), 4.6)
            m.tube(
                TILE,
                [(x, s * yv, cz + 21.0 * (1.0 - yv / 52.0) ** 1.85 + 3.0) for yv in (0.0, 17.0, 34.0, 48.0)],
                5.4,
                9,
            )
            # Turned eave drip-end tile cap hitting exact Y = +-53.0 cm!
            m.tube(TILE, [(x, s * 45.0, cz + 3.2), (x, s * 52.6, cz + 2.8)], 6.0, 10)
    # Central concave ridge roll peaking at exact Z = 364.0 cm!
    m.tube(
        TILE,
        [(x, 0.0, crest(x) + 23.0 + (7.0 if abs(x) > 235.0 else 0.0)) for x in roof_xs],
        7.0,
        10,
    )

    # --- 6. Walk-Through UBX Collision Hulls (full clear circular moon gate!) ---
    m.block((0, 0, sill_z * 0.5), (r_outer * 2.0, depth + 16.0, sill_z))
    for s in SIDES:
        span_f = hw - r_outer
        m.block((s * (r_outer + span_f * 0.5), 0, 152.0), (span_f, depth + 12.0, 304.0))
        # Stepped arch cheek blocks strictly outside R_inner = 150 cm
        stops = (14.0, 36.0, 62.0, 92.0, 122.0, 152.0, 182.0, 212.0, 242.0, 270.0, 290.0, 302.0)
        for lo, hi in zip(stops, stops[1:]):
            t = max(abs(lo - center_z), abs(hi - center_z))
            x_in = math.sqrt(max(0.0, r_inner * r_inner - t * t))
            if r_outer - x_in > 2.0:
                m.block((s * (x_in + r_outer) * 0.5, 0, (lo + hi) * 0.5), (r_outer - x_in, depth + 10.0, hi - lo))
    # Top arch lintel & barrel-tile roof cap strictly above clear Z = 302 cm
    m.block((0, 0, 333.0), (w, 100.0, 62.0))

    m.eye = ((-hw * 0.32, -w * 0.78, 175.0), (0, 0, 168.0))
    m.inside = ((hw * 0.32, w * 0.78, 175.0), (0, 0, 168.0))


# ---------------------------------------------------------------------------
# Wave 2 Required Plugin Entry Points
# ---------------------------------------------------------------------------


def build_meshes(ctx: Dict[str, Any]) -> bool:
    """Build SubZone_C owned connective FBXs; never touches frozen OverheadSpan_02/08."""
    stem = ctx["stem"]
    m = ctx["mesh"]
    if stem == "SM_Conn_MasonryRetain_02":
        _build_masonry_retain_02(m)
        return True
    if stem == "SM_Conn_CourtyardWall_02":
        _build_courtyard_wall_02(m)
        return True
    return False


# ---------------------------------------------------------------------------
# SubZone_C Explicit Non-Modulo Interiors (40 Rooms across 19 Buildings)
# ---------------------------------------------------------------------------

# Explicit per-building trade profiles for all 19 SubZone_C modular buildings:
# BLD_D2_001..008 (East Avenue), BLD_D2_016..022 (Cross-Canal Tea & Porcelain Row),
# and new BLD_D2_090..093 (East Terrace Artisan Alley, incl. 3-story weaver BLD_D2_092).
# Fields: (shelf_style, service_key, work_code, tool_code, cup_code, sample_code,
#          upper_table_style, upper_seat_style, upper_cab_style, upper_work_code, upper_use_code, upper_wear_code)
_SUBZONE_C_PROFILES: Dict[str, Tuple[Any, ...]] = {
    # East Avenue Guildhouses & Porcelain/Tea Brokers (BLD_D2_001..008)
    "BLD_D2_001": (4, "scrolls", "B1", "D29", "C1", "M1", 3, 2, 4, "B2", "C17", "W3"),
    "BLD_D2_002": (2, "scrolls", "B3", "D29", "C9", "M3", 4, 3, 6, "B4", "C18", "W4"),
    "BLD_D2_003": (1, "stores", "E2", "D14", "C17", "M5", 0, 1, 2, "E5", "C19", "W6"),
    "BLD_D2_004": (7, "hospitality", "E6", "D8", "C25", "M6", 5, 4, 7, "B5", "C20", "W7"),
    "BLD_D2_005": (5, "votive", "M4", "D28", "C1", "M8", 2, 1, 5, "M7", "C21", "W8"),
    "BLD_D2_006": (2, "hospitality", "C3", "D8", "C9", "M9", 4, 3, 2, "C6", "C22", "W9"),
    "BLD_D2_007": (1, "hospitality", "E9", "D14", "C17", "M11", 3, 2, 1, "E11", "C23", "W10"),
    "BLD_D2_008": (7, "votive", "M8", "D28", "C25", "M12", 5, 4, 7, "B8", "C24", "W11"),
    # Cross-Canal Tea & Porcelain Arcade Row (BLD_D2_016..022)
    "BLD_D2_016": (1, "hospitality", "E10", "D8", "C1", "M2", 3, 2, 1, "B10", "C25", "W12"),
    "BLD_D2_017": (2, "stores", "E12", "D14", "C9", "M4", 4, 3, 4, "C7", "C26", "W14"),
    "BLD_D2_018": (7, "hospitality", "E14", "D8", "C17", "M6", 5, 4, 7, "E16", "C27", "W16"),
    "BLD_D2_019": (2, "hospitality", "E15", "D8", "C25", "M7", 0, 1, 2, "C9", "C28", "W17"),
    "BLD_D2_020": (4, "scrolls", "B11", "D29", "C1", "M10", 3, 2, 6, "B12", "C29", "W18"),
    "BLD_D2_021": (5, "robes", "P2", "D2", "C9", "M13", 4, 3, 5, "P4", "C30", "W19"),
    "BLD_D2_022": (1, "hospitality", "E18", "D8", "C17", "M14", 5, 4, 1, "E19", "C31", "W20"),
    # New East Terrace Artisan Alley Workshops (BLD_D2_090..093)
    "BLD_D2_090": (7, "hospitality", "E13", "D8", "C1", "M4", 3, 2, 7, "E17", "C32", "W21"),
    "BLD_D2_091": (2, "votive", "C8", "D28", "C9", "M15", 4, 3, 2, "C12", "C18", "W22"),
    "BLD_D2_092": (5, "robes", "P6", "D2", "C17", "M16", 0, 1, 5, "P8", "C19", "W23"),
    "BLD_D2_093": (1, "stores", "C10", "D14", "C25", "M5", 3, 2, 1, "C11", "C20", "W24"),
}


def _make_subzone_c_room_recipe(profile: Tuple[Any, ...], bld_index: int):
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
            y = front + 32 + (bld_index % 4)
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
            tbl_style = up_tbl if floor > 0 else (up_tbl + 1) % 7
            if tbl_style == 2:
                tbl_style = 4
            seat_style = up_seat if floor > 0 else (up_seat + 1) % 6
            cab_style = up_cab if floor > 0 else shelf_style
            table_obj = bi.primary(tbl_style, 0, (-188, -110 if floor == 0 else 80), 0)
            table_obj["id"] = "F0"
            seat_obj = bi.primary(seat_style, 1, (-188, -210 if floor == 0 else -20), 0)
            seat_obj["id"] = "F1"
            cab_obj = bi.primary(cab_style, 3, (190, 140 if floor == 0 else -120), 180)
            cab_obj["id"] = "F3"
            stock_model = "D31" if floor == 0 else ("D37" if floor == 1 else "D2")
            stock_obj = bi.item("Stock", bi.model(stock_model), (190, -160 if floor == 0 else 150, 0), 0, "Functional")
            work_pick = work_code if floor == 0 else up_work
            use_pick = cup_code if floor == 0 else up_use
            result = [
                table_obj,
                seat_obj,
                cab_obj,
                stock_obj,
                bi.on_top(table_obj, "Tools", bi.model(tool_code), (38, 16), "Functional"),
                bi.on_top(table_obj, "AtHand", bi.model(sample_code), (-48, 22)),
                bi.on_top(table_obj, "Work", bi.model(work_pick), (-34, -4)),
                bi.on_top(table_obj, "Use", bi.model(use_pick), (38, -18)),
            ]
            if floor == 2:
                # Third-floor weaving / panoramic tea screen
                scr = bi.primary(5 if bld_index == 92 else 3, 5, (190, 20), 90)
                scr["id"] = "F5"
                result.append(scr)
            wear_obj = bi.item("Contact", bi.model(up_wear), (-188, 170, 0), 0, "Incidental")
            result.append(wear_obj)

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
        return fitted

    return _build


# ---------------------------------------------------------------------------
# SubZone_C Explicit Non-Modulo Stalls (25) & Outdoor Scenes (6)
# Completely replaces all 21 cloned straight-line scale tables (STL_D2_003..083 step 4)
# plus adds bespoke STL_D2_092..095 & SCN_D2_30..32, 38..40.
# ---------------------------------------------------------------------------

_SUBZONE_C_STALLS: Dict[str, Any] = {
    # Cross-Canal Tea & Porcelain Arcade stalls (transforming all 21 straight-line scale tables STL_D2_003..083 step 4)
    "STL_D2_003": {
        "recipe": "CeladonCupboard S3 A2",
        "place_settings": {("STL_D2_003", "A2"): (("C4", -28, -10, -14), ("C1", -4, 12, 7), ("C9", 14, -12, -9), ("O4", 32, 8, 12))},
    },
    "STL_D2_007": {
        "recipe": "PorcelainKilnSamples S7 A6",
        "place_settings": {("STL_D2_007", "A6"): (("C3", -26, 8, 11), ("C10", 8, -10, -8), ("C5", 34, 12, -15))},
    },
    "STL_D2_011": {
        "recipe": "OolongTastingTray S11 A10",
        "place_settings": {("STL_D2_011", "A10"): (("C4", -32, -10, -7), ("C2", -4, 14, 16), ("M4", 26, -13, -11))},
    },
    "STL_D2_015": {
        "recipe": "CobaltGlazeBowls S15 A14",
        "place_settings": {("STL_D2_015", "A14"): (("C10", -28, 8, -12), ("C15", 8, -10, 9), ("I11", 34, 10, -6))},
    },
    "STL_D2_019": {
        "recipe": "TeaCakePressStand S19 A18",
        "place_settings": {("STL_D2_019", "A18"): (("G1", -24, -8, 8), ("O5", 16, 10, -10), ("C8", 36, -14, 15))},
    },
    "STL_D2_023": {
        "recipe": "PaddedKilnWare S23 A22",
        "pitch": (-541, 3339, 95),
        "place_settings": {("STL_D2_023", "A22"): (("T1", -22, 4, -6), ("C2", 22, -10, 13), ("I4", 32, 14, -9))},
    },
    "STL_D2_027": {
        "recipe": "JasmineBudCaddies S27 A26",
        "place_settings": {("STL_D2_027", "A26"): (("G5", -28, -10, 7), ("G11", 6, 10, -11), ("C1", 32, -14, 14), ("H4", 38, 12, -8))},
    },
    "STL_D2_031": {
        "recipe": "GreenTeaScoopBench S31 A30",
        "place_settings": {("STL_D2_031", "A30"): (("G4", -21, 8, -9), ("C17", 18, -12, 8), ("M2", 30, 12, -13))},
    },
    "STL_D2_035": {
        "recipe": "BrocadeTrimCounter S35 A2",
        "place_settings": {("STL_D2_035", "A2"): (("T8", -22, -6, 9), ("I7", 16, 10, -7), ("O8", 32, -12, 15))},
    },
    "STL_D2_039": {
        "recipe": "CeladonTeaService S3 A6",
        "place_settings": {("STL_D2_039", "A6"): (("C4", -28, 10, -11), ("C22", 2, -12, 18), ("C9", 28, 12, -6))},
    },
    # Perimeter & Cross-District Link Stalls (STL_D2_043..083 step 4)
    "STL_D2_043": {
        "recipe": "CanalTeaMeasure S7 A10",
        "place_settings": {("STL_D2_043", "A10"): (("G1", -24, -8, 6), ("O1", 16, 10, -13), ("C5", 34, -14, 9))},
    },
    "STL_D2_047": {
        "recipe": "KilnLedgerCounter S11 A14",
        "pitch": (4051, -7478, 185),
        "place_settings": {("STL_D2_047", "A14"): (("O3", -24, 8, -8), ("I9", 18, -12, 12), ("C8", 34, 12, -11))},
    },
    "STL_D2_051": {
        "recipe": "GlazedTeaJarTable S15 A18",
        "pitch": (4602, -6602, 5),
        "back_stock": "G37",
        "place_settings": {("STL_D2_051", "A18"): (("G5", -28, -8, 10), ("G11", 4, 10, -6), ("C2", 32, -10, 14))},
    },
    "STL_D2_055": {
        "recipe": "SilkRibbonSamples S19 A22",
        "place_settings": {("STL_D2_055", "A22"): (("T12", -24, 6, -9), ("I8", 16, -12, 7), ("I4", 34, 12, -13))},
    },
    "STL_D2_059": {
        "recipe": "RoastedLeafSieves S23 A26",
        "pitch": (-6184, -2027, 99),
        "place_settings": {("STL_D2_059", "A26"): (("G4", -24, -8, 5), ("M6", 20, 10, -8), ("C9", 36, -14, 11))},
    },
    "STL_D2_063": {
        "recipe": "HerbSachetCounter S27 A30",
        "place_settings": {("STL_D2_063", "A30"): (("H3", -28, 10, -10), ("H1", -4, -12, 14), ("G11", 20, 10, -7), ("O4", 34, -14, 9))},
    },
    "STL_D2_067": {
        "recipe": "TeapotInspection S31 A2",
        "place_settings": {("STL_D2_067", "A2"): (("C20", -28, -8, 13), ("C3", 6, 8, -6), ("C6", 28, -14, 16))},
    },
    "STL_D2_071": {
        "recipe": "BrocadeBoltTable S35 A6",
        "pitch": (-5750, 2901, 282),
        "place_settings": {("STL_D2_071", "A6"): (("T8", -22, 4, -5), ("I11", 18, -10, 9), ("O8", 32, 12, -11))},
    },
    "STL_D2_075": {
        "recipe": "EastAveTeaTasting S3 A10",
        "pitch": (2198, -3208, 81),
        "place_settings": {("STL_D2_075", "A10"): (("C4", -28, -10, -12), ("C1", -4, 10, 8), ("M8", 24, -8, -7))},
    },
    "STL_D2_079": {
        "recipe": "EastAvePorcelain S7 A14",
        "pitch": (1140, -345, 96),
        "place_settings": {("STL_D2_079", "A14"): (("C10", -28, 8, 9), ("C14", 4, -14, -15), ("O5", 30, 10, 7))},
    },
    "STL_D2_083": {
        "recipe": "TerraceTeaCaddies S11 A18",
        "pitch": (2845, 175, 104),
        "place_settings": {("STL_D2_083", "A18"): (("G1", -24, -8, -6), ("C24", 16, 10, 10), ("H5", 36, -12, -12))},
    },
    # 4 new additive SubZone_C stalls (STL_D2_092..095)
    "STL_D2_092": {
        "recipe": "CeladonTasting S6 G33",
        "pitch": (-740, -160, 82),
        "place_settings": {("STL_D2_092", "S6"): (("C4", -58, -10, -14), ("C2", -18, 12, 8), ("C1", 12, -14, -6), ("M4", 54, 8, 11))},
    },
    "STL_D2_093": {
        "recipe": "PorcelainGrading S27 A22 F16",
        "place_settings": {("STL_D2_093", "A22"): (("C10", -28, 8, -9), ("O9", 10, -10, 12), ("I7", 34, 12, -7))},
    },
    "STL_D2_094": {
        "recipe": "OolongRoast S30 G20",
        "place_settings": {("STL_D2_094", "S30"): (("G4", -52, -8, 7), ("G5", 4, 12, -11), ("C5", 38, -14, 13), ("G11", 60, 12, -6))},
    },
    "STL_D2_095": {
        "recipe": "BrocadeTrim S34 G24",
        "pitch": (4702, 4310, 270),
        "place_settings": {("STL_D2_095", "S34"): (("T6", -48, 4, -5), ("T8", 18, -10, 9), ("I4", 58, 14, -12), ("H3", 60, -16, 8))},
    },
}

_SUBZONE_C_SCENES: Dict[str, Any] = {
    # 3 upgraded existing East Avenue SubZone_C scenes (SCN_D2_30..32)
    "SCN_D2_30": {
        "recipe": "UnpackKilnCrates A14 F16 G33",
        "place_settings": {("SCN_D2_30", "A14"): (("C2", -28, -8, -12), ("C4", 4, 10, 15), ("O4", 30, -12, -8))},
    },
    "SCN_D2_31": {
        "recipe": "GradeCeladonLots A18 F13 P30",
        "place_settings": {("SCN_D2_31", "A18"): (("C10", -28, 8, 9), ("C8", 6, -12, -14), ("O5", 30, 10, 7))},
    },
    "SCN_D2_32": {
        "recipe": "InspectBrocadeBolts S18 D3",
        "place_settings": {("SCN_D2_32", "S18"): (("T5", -52, -8, -7), ("T12", 8, 10, 11), ("I4", 56, -12, -9), ("I7", 60, 16, 6))},
    },
    # 3 new additive SubZone_C scenes (SCN_D2_38..40)
    "SCN_D2_38": {
        "recipe": "SimmerCeladonTea A10 P5",
        "pitch": (-612, 913, 82),
        "place_settings": {("SCN_D2_38", "A10"): (("C10", -26, -6, -10), ("C11", 10, 10, 8), ("M6", 26, -14, -7))},
    },
    "SCN_D2_39": {
        "recipe": "PaintCobaltGlaze A13 D16",
        "place_settings": {("SCN_D2_39", "A13"): (("C14", -48, 6, -11), ("C15", -4, -6, 8), ("I11", 44, 6, -9))},
    },
    "SCN_D2_40": {
        "recipe": "StretchBrocadeSieve D18 A14 P11",
        "pitch": (4690, 4030, 90),
        "place_settings": {("SCN_D2_40", "A14"): (("T1", -18, 4, -6), ("H3", 28, -10, 13))},
    },
}

# Measured per-pitch ground Z bearings against reloaded SM_Street_D2_Connections.fbx & dual-diagonal H16.
_SUBZONE_C_GROUND_BEARINGS: Dict[str, Any] = {
    "SCN_D2_38": (346.6875, 346.6875),
    "SCN_D2_40": (450.375, 450.25, 450.0),
    "STL_D2_023": (354.0, 353.5),
    "STL_D2_047": (435.25, 436.0),
    "STL_D2_051": (462.0, 461.1875),
    "STL_D2_051_Stock": 457.9375,
    "STL_D2_059": (268.0, 267.0),
    "STL_D2_059_Stock": 266.6875,
    "STL_D2_071": (273.0, 272.8125),
    "STL_D2_071_Stock": 268.6875,
    "STL_D2_075": (388.8125, 389.75),
    "STL_D2_079": (357.625, 357.625),
    "STL_D2_083": (412.0, 411.1875),
    "STL_D2_083_Stock": 407.875,
    "STL_D2_092": (365.4375, 362.0),
    "STL_D2_095": (450.0, 450.0),
}


# Keep the recessed door court of 091 clear. Its tasting bench starts behind
# the return wall. In 092 the bolt display faces the street through the shutters.
TERRACE_SHOPS = {
    "BLD_D2_091_Sp_01": (
        ("Counter", "F29", 158, 3, -90, (("Kettle", "D13", 36, 0), ("Wafers", "E2", -9, 5), ("TeaCup", "C9", -41, -7))),
        ("Return", "F17", 237, 8, -90, (("Sweets", "E10", 34, 2), ("TeaTray", "D17", -19, 0))),
        ("Shelves", "F16", 296, 1, -90, ()),
        ("TeaTable", "F13", 265, 159, -90, (("TeaSet", "D17", -38, 0), ("Pot", "C12", 35, -13),
                                            ("Cup", "C1", 24, 18), ("Bun", "E2", 53, 19))),
        ("WindowStool", "F8", 183, 120, 90, ()),
        ("GuestStool", "F14", 177, 199, 90, ()),
        ("TeaChest", "F28", 245, 273, 0, ()),
        ("OrderDesk", "F29", -230, 269, 0, (("Invoice", "B1", -36, 3), ("TeaCaddy", "D13", 30, 0))),
    ),
    "BLD_D2_092_Sp_01": (
        ("Counter", "F29", -230, -265, 0, (("Kettle", "D13", 37, 0), ("CutSilk", "T1", -20, 0))),
        ("Return", "F29", 148, -198, -90, (("Trim", "T8", 27, 1), ("Order", "B1", -18, -6), ("Ink", "C1", -45, 9))),
        ("Shelves", "F40", 263, -240, 0, ()),
        ("CuttingTable", "F1", 281, -103, -90, (("Shears", "D2", -34, 0), ("Bolt", "T5", 36, -9), ("Pattern", "B1", 30, 24))),
        ("DiningRail", "F17", 298, 78, -90, (("Tray", "D17", -24, 0), ("Bowl", "C12", 30, -10), ("Cup", "C9", 34, 11))),
        ("WeaverStool", "F8", 208, 34, 90, ()),
        ("GuestStool", "F20", 213, 123, 90, ()),
        ("CeladonRack", "F16", 254, 296, 0, ()),
        ("PackingBench", "F1", -248, 284, 0, (("Silk", "T8", -40, -2), ("Swatches", "T1", 26, 8), ("Bill", "B1", 42, -25))),
    ),
}


def build_room_specs(layout: Dict[str, Any], bounds_probe: Any = None) -> Dict[str, Any]:
    """Return explicit 3-layer interior recipes for all 40 SubZone_C rooms (19 buildings)."""
    from .subzone_a import _room_builder

    specs: Dict[str, Any] = {}
    for space in layout["Spaces"]:
        bid = space["buildingId"]
        if space["id"] in TERRACE_SHOPS:
            specs[space["id"]] = _room_builder(TERRACE_SHOPS[space["id"]])
        elif bid in _SUBZONE_C_PROFILES:
            bld_index = int(bid[-3:])
            specs[space["id"]] = _make_subzone_c_room_recipe(_SUBZONE_C_PROFILES[bid], bld_index)
    return specs


# Preserve the measured aprons and backing strips of the new terrace beds.
# The cart, canopy and raised stalls carry integral stock. The open S22
# counter and break-bulk tables receive individually turned place settings.
TERRACE_STALLS = {
    "STL_D2_103": {"recipe": "UnrollSashEnds S16 G33 G9", "back_stock": "G37"},
    "STL_D2_104": {"recipe": "BlanchWontons S13 G35", "back_stock": "G41"},
    "STL_D2_105": {
        "recipe": "MatchCeladonVases S22 G5",
        "back_stock": "A2",
        "place_settings": {
            "S22": (("G50", -45, 12, -8), ("G31", 24, 19, 8), ("C4", 65, 20, -8),
                    ("C1", -62, -29, 4), ("O6", -22, -23, 6), ("G54", 40, -21, 4)),
            "A2": (("C10", -29, 12, 13), ("C4", -2, -10, -5), ("C2", 27, 11, 6),
                   ("C1", -30, -17, 9), ("C9", 29, -19, 0)),
        },
    },
    "STL_D2_106": {"recipe": "ScoopStarAnise S23 G41 G8", "back_stock": "G37"},
}

TERRACE_SCENES = {
    "SCN_D2_47": {
        "recipe": "AirHalfCutBrocade D1 A5 D7 P3",
        "place_settings": {"A5": (("T1", -38, 0, -4), ("I2", 12, 9, 7), ("O2", 43, -8, -12),
                                  ("C5", 59, 12, 4))},
    },
    "SCN_D2_48": {
        "recipe": "BalanceSpiceParcel G32 A6 F4",
        "place_settings": {"A6": (("O1", -26, -15, -11), ("G11", 23, 12, 8), ("H2", -28, 15, -7),
                                  ("I1", 6, -18, 14), ("C1", 33, -19, -10))},
    },
    "SCN_D2_49": {
        "recipe": "FitShutterTenons F5 A9 D8",
        "place_settings": {"A9": (("I3", -53, 9, -13), ("O2", -22, -10, 7), ("T4", 38, 0, -7),
                                  ("I1", -14, 10, 8))},
    },
    "SCN_D2_60": {
        "recipe": "PegWetIndigoSashes D15 A30 D16 P10",
        "place_settings": {"A30": (("T6", -14, 0, 5), ("I7", 38, -16, -12), ("C4", 37, 13, 6))},
    },
}


def build_stall_and_scene_specs(layout: Dict[str, Any], terrain_probe: Any = None) -> Dict[str, Any]:
    """Return explicit non-modulo stall, scene, and measured ground-bearing recipes for SubZone_C."""
    _ = (layout, terrain_probe)
    return {
        "stalls": {**_SUBZONE_C_STALLS, **TERRACE_STALLS},
        "scenes": {**_SUBZONE_C_SCENES, **TERRACE_SCENES},
        "ground_bearings": dict(_SUBZONE_C_GROUND_BEARINGS),
    }


def dress_trade_ledges(plan: Any) -> None:
    """Serve between the baskets on stepped counters, below the canopy AABB."""
    for key, stall, settings in (
        ("STL_D2_103", "Trade_Stall_16", (
            ("SashTie", "Trace_Personal_02", (0, -28, 80.78), -6),
        )),
        ("STL_D2_104", "Trade_Stall_13", (
            ("BrothBowl", "Trace_Ceramic_02", (-16, 10, 88), 8),
            ("VinegarCup", "Trace_Ceramic_09", (4, 17, 88), 4),
        )),
        ("STL_D2_106", "Trade_Stall_23", (
            ("SpiceMeasure", "Trace_Ceramic_09", (0, -30, 69.45), 0),
        )),
    ):
        frame = key + "_Item_0"
        if frame in plan.rows:
            place = plan.site_items(2, key, frame, stall)
            for setting in settings:
                place(*setting)


def build_site_items(plan: Any) -> None:
    """Append SubZone_C crossing garlands, overhead-span lanterns, celadon steam anchors & terrace dressing."""
    from .subzone_a import dress_shop, seat_span

    seat_span(plan, "CONN_D2_094", 434.29, 16)
    dress_trade_ledges(plan)
    dress_shop(plan, "BLD_D2_091")
    dress_shop(plan, "BLD_D2_092")
    # 1. Read-only frozen OverheadSpan_02 (CONN_D2_063) & OverheadSpan_08 (CONN_D2_064) header lanterns
    #    Suspended flush against the frozen outer header beam undersides (Z = 389 cm on _02, Z = 419 cm on _08),
    #    positioned clear of the diagonal knee braces and cable collars (|X| = 116 on _02, |X| = 132 on _08).
    if "CONN_D2_063" in plan.rows:
        span_n = plan.site_items(2, "TeaArcadeN", "CONN_D2_063", "Conn_OverheadSpan_02")
        for x_tag, lx in (("W", -116.0), ("E", 116.0)):
            for y_tag, ly in (("N", -266.0), ("S", 266.0)):
                span_n(f"Lamp_{x_tag}{y_tag}", "Light_StreetLantern_05", (lx, ly, 389.0))

    if "CONN_D2_064" in plan.rows:
        span_s = plan.site_items(2, "TeaArcadeS", "CONN_D2_064", "Conn_OverheadSpan_08")
        for x_tag, lx in (("W", -132.0), ("E", 132.0)):
            for y_tag, ly in (("N", -266.0), ("S", 266.0)):
                span_s(f"Lamp_{x_tag}{y_tag}", "Light_StreetLantern_06", (lx, ly, 419.0))

    # Open-air crossing lantern garlands spanning LNK_D2_CrossCanalEast cleanly BETWEEN CONN_D2_063 & CONN_D2_064
    # (zero cloth canopy intersection; Z = 760 cm -> lowest lantern >= 664 cm, > 315 cm clear above quay!).
    for idx, (gx, gy, gz) in enumerate(((-390.0, 180.0, 755.0), (-275.0, 1550.0, 760.0))):
        plan.add(
            2,
            f"CrossCanal_Garland_{idx + 1:02d}",
            "LNK_D2_CrossCanalEast",
            "SM_Light_LanternGarland_01",
            (gx, gy, gz),
            172,
            layer="Fixture",
            connectors=("Left", "Right", "LNK_D2_CrossCanalEast"),
        )

    # 2. East-Terrace Retaining Wall (CONN_D2_065 & CONN_D2_040) scholar bench tea wares & terrace planters
    #    Bench seat top is exact Z = 48.0 cm; upper terrace flagstone walk is exact Z = 204.0 cm!
    for prefix, conn_id in (("EastTerraceWall", "CONN_D2_065"), ("EastAveWall", "CONN_D2_040")):
        if conn_id in plan.rows:
            wall = plan.site_items(2, prefix, conn_id, "Conn_MasonryRetain_02")
            # Seated on recessed scholar bench (local Y = 50, Z = 48.0 cm)
            wall("BenchTeapot", "Trace_Ceramic_04", (-42.0, 50.0, 48.0), -14)
            wall("BenchCupA", "Trace_Ceramic_01", (-18.0, 46.0, 48.0), 8)
            wall("BenchCupB", "Trace_Ceramic_09", (-12.0, 58.0, 48.0), -11)
            wall("BenchTray", "Trace_Ceramic_03", (28.0, 50.0, 48.0), 6)
            # Seated on upper terrace flagstone walk (local Y = -76, Z = 204.0 cm, strictly X < 6600 cm!)
            wall("TerraceJar_N", "Trade_Goods_09", (-185.0, -76.0, 204.0), -12)
            wall("TerracePlanter_S", "Trade_Garden_05", (185.0, -76.0, 204.0), 14)

    # 3. Brocade-Drying Courtyard Wall & Moon Gate (CONN_D2_066 & CONN_D2_008) shoulder lanterns
    for prefix, conn_id, lamp in (
        ("BrocadeCourt", "CONN_D2_066", "Light_StreetLantern_05"),
        ("NorthCourtWall", "CONN_D2_008", "Light_StreetLantern_05"),
    ):
        if conn_id in plan.rows:
            court = plan.site_items(2, prefix, conn_id, "Conn_CourtyardWall_02")
            # Hanging warm lanterns from dedicated shoulder hanger arms (X = +-158, Y = +41, Z = 292.75)
            court("Lamp_L", lamp, (-158.0, 41.0, 292.75))
            court("Lamp_R", lamp, (158.0, 41.0, 292.75))

    # 4. East Terrace Artisan Alley Crossing Lantern Garlands (spanning LNK_D2_EastTerraceLane, X = 4450)
    #    Clear headroom: garland Z = 900 -> lowest lantern >= 804 cm (well above 475 cm lane + 280 cm clear!)
    for idx, (gy, gz) in enumerate(((150.0, 915.0), (2150.0, 912.0), (4050.0, 910.0))):
        plan.add(
            2,
            f"EastTerrace_Garland_{idx + 1:02d}",
            "LNK_D2_EastTerraceLane",
            "SM_Light_LanternGarland_01",
            (4450.0, gy, gz),
            0,
            layer="Fixture",
            connectors=("Left", "Right", "LNK_D2_EastTerraceLane"),
        )

    # 5. Celadon Tea Brazier & Roasted Oolong Steam/Ember Motion Anchors (ART-031 M11/M13)
    #    Seated flush on measured street/terrace grades with >= 20 cm clearance from tables & OverheadSpan posts.
    for anchor_id, owner_id, xyz, yaw in (
        ("SubZoneC_CeladonSteam_01", "STL_D2_092", (-715.0, -265.0, 365.44), 270),
        ("SubZoneC_CeladonSteam_02", "SCN_D2_38", (-480.0, 865.0, 355.56), 270),
        ("SubZoneC_OolongSteam_03", "BLD_D2_090", (4680.0, 325.0, 450.0), 270),
    ):
        rec = plan.add(
            2,
            anchor_id,
            owner_id,
            "SM_Light_HearthEmbers_03",
            xyz,
            yaw,
            layer="Fixture",
            connectors=("LNK_D2_CrossCanalEast" if "Celadon" in anchor_id else "LNK_D2_EastTerraceLane",),
        )
        if isinstance(rec, dict) and isinstance(rec.get("motionIds"), list) and "M11" not in rec["motionIds"]:
            rec["motionIds"].append("M11")


def get_cycles_cameras() -> Dict[str, Dict[str, Any]]:
    """Return locked Cycles critique cameras for SubZone_C (synced to v0.2.12 dossier)."""
    return {
        "C_WontonPlaza": {
            "locationCm": (2920, 670, 592),
            "targetCm": (2557, 1011, 556),
            "lensMm": 24,
            "role": "approach",
        },
        "C_TeaParlor091": {
            "locationCm": (5160, 866, 641),
            "targetCm": (5290, 603, 585),
            "lensMm": 22,
            "role": "threshold",
        },
        "C_Weaver092": {
            "locationCm": (4800, 3470, 640),
            "targetCm": (5220, 3280, 583),
            "lensMm": 22,
            "role": "threshold",
        },
        "C5_SubZone_C": {
            "locationCm": (-1800.0, 300.0, 721.0),
            "targetCm": (-400.0, 1200.0, 561.0),
            "lensMm": 24,
        },
        "C7_LargestVoid": {
            "locationCm": (4600.0, 2900.0, 1403.1),
            "targetCm": (5800.0, 4100.0, 653.1),
            "lensMm": 24,
        },
        "D1_CrossCanalTea_Detail": {
            "locationCm": (-855.0, 585.0, 480.0),
            "targetCm": (-555.0, 865.0, 412.0),
            "lensMm": 30,
        },
        "D2_MasonryRetain_Detail": {
            "locationCm": (5510.0, 110.0, 650.0),
            "targetCm": (5835.0, 650.0, 635.0),
            "lensMm": 24,
        },
        "D3_CourtyardMoonGate_Detail": {
            "locationCm": (5180.0, 4080.0, 650.0),
            "targetCm": (5800.0, 4050.0, 675.0),
            "lensMm": 26,
        },
        "D4_EastTerrace_Threshold": {
            "locationCm": (4280.0, 3450.0, 645.0),
            "targetCm": (5150.0, 3450.0, 625.0),
            "lensMm": 24,
        },
        "P1_SubZoneC_Plan": {
            "locationCm": (2400.0, 1800.0, 6800.0),
            "targetCm": (2400.0, 1800.0, 420.0),
            "lensMm": 24,
        },
    }
