"""Wave 2 D5 SubZone_D plugin hook (Southern Orchard Terraces & Harbor-View Crest Overlook; ARCH-007).

Y-band partition: Y in [+6200, +16000] (18 lots including the southern crest tea shop).
Owns exclusively:
- Connective FBX:
  - SM_Conn_MasonryRetain_11.fbx (new SJ0213 ART-033: Southern Panoramic Overlook Balustrade &
    Retaining Wall at CONN_D5_084 [17950, 14590, 1817], yaw=0 deg, 960x140x385 cm, low_z=-240,
    top Z=+145 cm; reuses SM_Conn_Paifang_05, SM_Conn_CourtyardWall_11, and SM_Conn_MarketArcade_10
    strictly read-only)
- Interiors: All 28 rooms across 18 SubZone_D lots (incl. 3-story BLD_D5_108 Southern Clan Weaver
  Hall, BLD_D5_110 Crest Tea-Garden Cottage, and preserved Counter/Shelves on open storefronts
  BLD_D5_106, BLD_D5_107 and BLD_D5_112)
- Stalls: STL_D5_022..024 and orchard/crest pitches 027..028.
- Scenes: SCN_D5_38..44 and 49..50 (incl. connective-anchored SCN_D5_43 -> CONN_D5_083)
- Site items: Overlook newel lanterns, bench tea-steam (M11), dry under-rafter crest-cloister
  smoldering bronze brazier (M13+M12) & straw rain-cape, archway & moon-gate lanterns, and
  open-storefront noodle/tea steam (M11)
- Zero D4/D6 boundary encroachment & zero drift on protected HUB_D5_01 odd stalls.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Tuple

SUBZONE_ID = "d"
Y_BAND_CM: Tuple[int, int] = (6200, 16001)

OWNED_CONNECTIVES: Tuple[str, ...] = ("SM_Conn_MasonryRetain_11",)
OWNED_LANDMARKS: Tuple[str, ...] = ()

BASELINE_STALLS: Dict[str, str] = {
    "STL_D5_022": "OrchardOsmanthusTea S22:G52,G31,G55 G34",
    "STL_D5_023": "OrchardPersimmonDry S23 G45 G36",
    "STL_D5_024": "CrestChestnutKettle S24 G48",
}

BASELINE_SCENES: Dict[str, str] = {
    "SCN_D5_38": "PackOrchardPickleJars D22 A9:G43,C24,M16 P17",
    "SCN_D5_39": "AirClanLoomShuttle D26 A13:T22,I19 D27",
    "SCN_D5_40": "PourMidOrchardTea P24 A17:C25,M18,G44",
    "SCN_D5_41": "PressBambooPaperSheets D28 A21:O21,T16,I20",
    "SCN_D5_42": "MendLanternWoodblocks D14 A25:I21,O22,G27",
    "SCN_D5_43": "OfferCrestCloisterIncense R16 P18 A29:C27,M19",
    "SCN_D5_44": "SteepHarborCrestTea P19 A30:C29,M20,O24 P20",
}


# ---------------------------------------------------------------------------
# Shared Craft Helpers (UV-rotated timber grain & dressed flagstone slabs)
# ---------------------------------------------------------------------------


def _wood_beam_box(
    m: Any,
    center: Tuple[float, float, float],
    size: Tuple[float, float, float],
    bevel: float = 0.7,
    *,
    solid: bool = False,
) -> None:
    """TimberWrap box with grain rotated along its longest horizontal axis."""
    from build_shuangjin_connectives import WOOD

    start = len(m.uvs)
    m.box(WOOD, center, size, bevel, solid=solid)
    if max(size[0], size[1]) > size[2]:
        m.uvs[start:] = [(-v, u) for u, v in m.uvs[start:]]


def _flag_slab(
    m: Any,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    bed: float,
    top: float,
    idx: int,
) -> None:
    """Single dressed Song crest-walk flagstone slab mapped cleanly inside CurvedFlagstoneClamp."""
    from build_shuangjin_connectives import FLAG, PLAIN

    corners = ((-1, -1), (1, -1), (1, 1), (-1, 1))
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    rw, rd = x1 - x0, y1 - y0
    rings = [
        [(cx + i * (rw / 2.0 - cut), cy + k * (rd / 2.0 - cut), hz) for i, k in corners]
        for hz, cut in ((bed, 0.0), (top - 0.9, 0.0), (top, 0.85))
    ]
    u = 0.37 + 0.24 * ((5 * idx + 2) % 11) / 10.0
    uv = [(u + k * (rd / 2.0 - 1.0) * 0.00185, 0.5685 - i * (rw / 2.0 - 1.0) * 0.00185) for i, k in corners]
    m.loft(rings, PLAIN, top=FLAG, top_uv=uv)


# ---------------------------------------------------------------------------
# 1. SM_Conn_MasonryRetain_11 — Southern Panoramic Overlook Balustrade & Retaining Wall
# ---------------------------------------------------------------------------


def _build_masonry_retain_11(m: Any) -> None:
    """Southern Panoramic Overlook Balustrade & Retaining Wall (CONN_D5_084, new SJ0213 ART-033).

    Exact catalog contract:
    - spanCm = [960, 140, 385], boundsCm = [-480, -70, -240 .. 480, 70, 145]
    - pivot = BottomCenter, Foot socket = [0, 0, 0] (crest walkway datum Z = 0)
    - slots = [ConnectiveStoneClamp, CurvedFlagstoneClamp, TimberWrap] (all 3 used)
    - poly budget <= 25,000 tris; UBX collision strictly inside catalog bounds
    - Anatomy:
      * 240 cm dressed Song ashlar retaining face below crest walk datum (Z = -240..0) with
        projecting plinth, battered coursed masonry, pilaster ribs, weep spouts & scroll frieze
      * 50 cm dressed flagstone crest-walk curb apron along -Y walkway side (Y = -70..-20, Z = -8..0)
      * 105 cm pierced Song stone balustrade (Z = 0..105, Y = +18..+52) with 5 open fretwork bays
        (rainwater scuppers, scroll dado, diamond/octagonal pierced lattice + central roundel,
        beveled handrail coping) preserving eye-level harbor vista over D2/D4/D6
      * 6 sculpted newels (x = -465, -279, -93, +93, +279, +465): 4 intermediate lotus-bud newels
        (Z = 136) + 2 corner lantern newels (Z = 145 exact) with sculpted timber lantern cradles
        seating Light_InteriorLamp_04 flush at (+-465, +35, 134.0)
      * Central walk-side Song cypress viewing bench (x in [-86, +86], y in [-54, -14], top Z = 46.0)
    """
    from build_shuangjin_connectives import BED, PLAIN, SCROLL, SIDES, WOOD, series

    w, d, _ = m.row["spanCm"]  # 960, 140, 385
    low_z = float(m.row["boundsCm"][2])  # -240.0
    half_w = w / 2.0  # 480.0
    half_d = d / 2.0  # 70.0
    y_bal = 24.0      # balustrade centerline on south (+Y) crest drop; clear of east bank & open on -Y walk
    newels = (-465.0, -279.0, -93.0, 93.0, 279.0, 465.0)

    # 1. Lower 240 cm Dressed Song Ashlar Retaining Wall (Z = -240.0 .. 0.0)
    # Full-width base plinth hitting exact X = +-480, Y = +-70, Z = -240.0
    m.block((0.0, 0.0, low_z / 2.0), (w, d, -low_z))
    m.box(BED, (0.0, 0.0, low_z + 14.0), (w, d, 28.0), 1.4)
    # Inner solid masonry backing core strictly inset behind battered ashlar veneer (+-50 cm < +-61.5 cm)
    m.box(BED, (0.0, 0.0, -116.0), (w - 32.0, d - 40.0, 192.0))

    # Six battered staggered ashlar stone courses from Z = -212 to Z = -22
    course_specs = (
        (-212.0, -176.0, 69.0, 7, BED),
        (-176.0, -140.0, 67.5, 8, BED),
        (-140.0, -108.0, 66.0, 7, PLAIN),
        (-108.0, -78.0, 64.5, 8, PLAIN),
        (-78.0, -50.0, 63.0, 7, PLAIN),
        (-50.0, -22.0, 61.5, 8, PLAIN),
    )
    for c_idx, (z0, z1, y_out, n_blk, mat) in enumerate(course_specs):
        zc = (z0 + z1) / 2.0
        zh = z1 - z0
        edges = series(-half_w, half_w, n_blk)
        if c_idx % 2 == 1:
            edges = [-half_w, *series(-half_w + 54.0, half_w - 54.0, n_blk - 1), half_w]
        for a, b in zip(edges, edges[1:]):
            # South (+Y) exposed retaining face + North (-Y) hillside-facing masonry face
            m.box(mat, ((a + b) / 2.0, y_out - 7.5, zc), (b - a - 0.5, 15.0, zh - 0.4), 0.9)
            m.box(mat, ((a + b) / 2.0, -(y_out - 7.5), zc), (b - a - 0.5, 15.0, zh - 0.4), 0.9)
        # End-return ashlar quoins at X = +-480
        for sx in SIDES:
            for e0, e1 in zip(series(-y_out + 15.0, y_out - 15.0, 2), series(-y_out + 15.0, y_out - 15.0, 2)[1:]):
                m.box(mat, (sx * (half_w - 7.5), (e0 + e1) / 2.0, zc), (15.0, e1 - e0 - 0.4, zh - 0.4), 0.9)

    # Vertical dressed stone buttress pilasters under every balustrade newel on south (+Y) face
    for nx in newels:
        pw = 30.0 if abs(nx) > 400.0 else 24.0
        m.box(PLAIN, (nx, 62.0, -117.0), (pw, 14.0, 190.0), 1.0)
        m.box(SCROLL, (nx, 63.0, -32.0), (pw + 2.0, 13.5, 12.0), 0.6)

    # Three carved limestone weep-hole drainage spouts along lower retaining face (Z = -158)
    for wx in (-279.0, 0.0, 279.0):
        m.box(SCROLL, (wx, 66.5, -158.0), (16.0, 7.0, 14.0), 0.6)
        m.box(PLAIN, (wx, 67.5, -161.5), (10.0, 5.0, 4.0), 0.4)

    # Continuous cloud-scroll belt course (Z = -22..-10) & beveled retaining cornice (Z = -10..0)
    m.box(SCROLL, (0.0, 0.0, -16.0), (w - 1.0, 130.0, 12.0), 0.9)
    m.box(PLAIN, (0.0, 25.0, -5.0), (w, 90.0, 10.0), 1.0)
    # North (-Y) lower retaining curb course directly beneath the crest flagstone apron (zero dark seam!)
    m.box(PLAIN, (0.0, -45.0, -8.5), (w - 1.0, 50.0, 5.0), 0.6)

    # 2. Crest-Walk Flagstone Curb Apron (CurvedFlagstoneClamp, Y in [-70, -18], Z = -8..0)
    m.box(BED, (0.0, -44.0, -6.5), (w - 2.0, 52.0, 5.0))
    flag_edges = series(-half_w + 1.0, half_w - 1.0, 10)
    for idx, (a, b) in enumerate(zip(flag_edges, flag_edges[1:])):
        _flag_slab(m, a + 0.2, b - 0.2, -half_d + 0.4, -18.5, -6.5, 0.0, idx)
    # Recessed mortar strip separating flagstone apron from balustrade curb
    m.box(BED, (0.0, -18.0, -1.5), (w - 4.0, 1.2, 3.0))

    # 3. Upper 105 cm Pierced Song Stone Balustrade (5 open bays between 6 sculpted newels)
    # Bays 0..2 sit level at Z = 0..105 along the open harbor overlook; eastern bays 3..4 step
    # smoothly upward (+14 / +28 cm, strictly <= 145 cm catalog top) to meet the climbing crest stair.
    bay_steps = (0.0, 0.0, 0.0, 14.0, 28.0)
    for b_idx, (x0, x1) in enumerate(zip(newels, newels[1:])):
        pad0 = 15.0 if abs(x0) > 400.0 or x0 == 93.0 else 12.0
        pad1 = 15.0 if abs(x1) > 400.0 or x1 == 93.0 else 12.0
        xa, xb = x0 + pad0, x1 - pad1
        cx = (xa + xb) / 2.0
        span = xb - xa  # ~156..162 cm clear bay width
        dz = bay_steps[b_idx]

        # Solid collision plate across the bay up to Z = 105 + dz
        m.block((cx, y_bal, (105.0 + dz) / 2.0), (span + 4.0, 32.0, 105.0 + dz))
        if dz > 0.0:
            m.box(BED, (cx, y_bal, dz / 2.0), (span + 2.0, 34.0, dz), 0.7)

        # Base stone curb (Z = dz..dz+18 cm) interrupted by two rainwater drainage scuppers per bay
        sc_a, sc_b = cx - 42.0, cx + 42.0
        for s0, s1 in ((xa, sc_a - 7.0), (sc_a + 7.0, sc_b - 7.0), (sc_b + 7.0, xb)):
            m.box(BED, ((s0 + s1) / 2.0, y_bal, dz + 5.0), (s1 - s0, 32.0, 10.0), 0.7)
        m.box(PLAIN, (cx, y_bal, dz + 14.0), (span, 34.0, 8.0), 0.9)

        # Lower carved cloud-scroll dado rail (Z = dz+18..dz+32 cm)
        m.box(PLAIN, (cx, y_bal, dz + 25.0), (span, 24.0, 14.0), 0.8)
        for face in SIDES:
            m.box(SCROLL, (cx, y_bal + face * 12.2, dz + 25.0), (span - 8.0, 2.2, 9.5), 0.35)

        # Open Pierced Fretwork Gallery (Z = dz+32..dz+92 cm, >= 55% open vista!)
        m.box(PLAIN, (cx, y_bal, dz + 35.0), (span, 18.0, 6.0), 0.55)
        m.box(PLAIN, (cx, y_bal, dz + 89.0), (span, 18.0, 6.0), 0.55)

        # Flanking chamfered vertical mullions + open Song yazi geometric side lights (zero dark pinholes!)
        for sx in SIDES:
            mx = cx + sx * 44.0
            m.box(PLAIN, (mx, y_bal, dz + 62.0), (7.5, 13.0, 50.0), 0.6)
            mid_side = (mx + (xb if sx > 0 else xa)) / 2.0
            span_side = abs((xb if sx > 0 else xa) - mx) - 5.0
            # Open vertical center baluster + paired cloud-scroll transoms leaving generous sunlit apertures
            m.box(PLAIN, (mid_side, y_bal, dz + 62.0), (5.5, 10.0, 48.0), 0.45)
            for tz in (dz + 48.0, dz + 76.0):
                m.box(SCROLL, (mid_side, y_bal, tz), (span_side, 9.0, 4.8), 0.4)
            m.box(SCROLL, (mid_side, y_bal, dz + 62.0), (10.0, 11.0, 10.0), 0.6)

        # Central pierced Song 16-segment lotus/cloud roundel (generous open vista ring!)
        r_in, r_out = 17.5, 23.2
        n_seg = 16
        for k in range(n_seg):
            t0 = k * math.tau / n_seg
            t1 = (k + 1) * math.tau / n_seg
            m.loft(
                [
                    [
                        (cx + r * math.cos(t), y_bal + yy, dz + 62.0 + r * math.sin(t))
                        for t, r in ((t0, r_in), (t1, r_in), (t1, r_out), (t0, r_out))
                    ]
                    for yy in (-5.5, 5.5)
                ],
                SCROLL if k % 2 == 0 else PLAIN,
            )
        for sx in SIDES:
            m.box(PLAIN, (cx + sx * 33.5, y_bal, dz + 62.0), (19.0, 9.5, 5.2), 0.4)
        for sz in SIDES:
            m.box(PLAIN, (cx, y_bal, dz + 62.0 + sz * 24.0), (6.0, 9.5, 5.5), 0.4)

        # Double-beveled moulded stone handrail coping (Z = dz+92..dz+105 cm) + inset timber inlay
        m.box(PLAIN, (cx, y_bal, dz + 95.5), (span + 2.0, 26.0, 7.0), 0.8)
        m.box(PLAIN, (cx, y_bal, dz + 101.8), (span + 2.0, 30.0, 6.4), 0.9)
        _wood_beam_box(m, (cx, y_bal - 10.5, dz + 104.2), (span - 6.0, 4.5, 1.6), 0.25)

    # 4. Six Sculpted Song Newel Piers:
    #    - 3 lantern newels (west corner x=-465 y=24, stair-foot overlook x=+93 y=24, east crest corner
    #      return x=+465 y=+2 clear of the eastern stone bank) peaking at exact Z = 145.0 cm
    #    - 3 intermediate carved lotus-bud newels (x=-279, -93, +279) peaking at Z = 136..142 cm
    for nx in newels:
        is_lantern = nx in (-465.0, 93.0, 465.0)
        ny = 2.0 if nx == 465.0 else y_bal
        if is_lantern:
            # Corner / Terrace Lantern Newel (outer cap hits exact X = +-480.0; peak exact Z = 145.0!)
            m.block((nx, ny, 72.5), (30.0, 34.0, 145.0))
            m.box(BED, (nx, ny, 10.0), (30.0, 34.0, 20.0), 1.0)
            m.box(PLAIN, (nx, ny, 66.0), (26.0, 30.0, 92.0), 1.1)
            m.box(SCROLL, (nx, ny, 116.0), (28.5, 32.5, 9.0), 0.7)
            m.box(PLAIN, (nx, ny, 125.0), (30.0, 34.0, 10.0), 1.0)
            # East return bridge tying x=+465 y=+2 pier cleanly back into the balustrade line y=+24
            if nx == 465.0:
                m.box(PLAIN, (nx, 15.0, 66.0), (24.0, 24.0, 130.0), 0.9)
            # Sculpted dark-timber lantern cradle seated on stone pedestal (Z = 130..145.0 exact!)
            # Clear flat inner seat at Z = 134.0 cm ready for Light_InteriorLamp_04 (26x26x46 cm)
            _wood_beam_box(m, (nx, ny, 132.0), (30.0, 32.0, 4.0), 0.5)
            for sx in SIDES:
                for sy in SIDES:
                    m.box(WOOD, (nx + sx * 13.0, ny + sy * 13.5, 139.0), (3.6, 3.6, 12.0), 0.35)
                _wood_beam_box(m, (nx, ny + sx * 13.5, 141.0), (28.0, 2.8, 3.0), 0.25)
                _wood_beam_box(m, (nx + sx * 13.0, ny, 141.0), (2.8, 29.0, 3.0), 0.25)
            _wood_beam_box(m, (nx, ny, 129.4), (31.0, 33.0, 2.2), 0.3)
        else:
            # Intermediate Carved Lotus-Bud Newel (steps cleanly at x=+279 to Z = 142 cm <= 145)
            nz_off = 6.0 if nx == 279.0 else 0.0
            m.block((nx, ny, (136.0 + nz_off) / 2.0), (26.0, 30.0, 136.0 + nz_off))
            m.box(BED, (nx, ny, 10.0), (26.0, 30.0, 20.0), 0.9)
            m.box(PLAIN, (nx, ny, 61.0 + nz_off / 2.0), (22.0, 26.0, 82.0 + nz_off), 1.0)
            m.box(SCROLL, (nx, ny, 106.0 + nz_off), (24.5, 28.5, 8.0), 0.6)
            m.box(PLAIN, (nx, ny, 114.0 + nz_off), (26.0, 30.0, 8.0), 0.9)
            m.tube(
                PLAIN,
                [(nx, ny, z + nz_off) for z in (118.0, 121.0, 126.0, 131.0, 134.5, 136.0)],
                (8.5, 10.2, 9.6, 6.4, 2.8, 0.9),
                14,
            )

    # 5. Central Walk-Side Song Cypress Viewing Bench (X in [-86, +86], Y in [-54, -18], top Z = 46.0)
    m.block((0.0, -36.0, 23.0), (172.0, 36.0, 46.0))
    for bx in (-66.0, 0.0, 66.0):
        m.box(BED, (bx, -36.0, 5.0), (15.0, 36.0, 10.0), 0.8)
        m.box(PLAIN, (bx, -36.0, 25.0), (12.0, 32.0, 30.0), 0.9)
    # Stretcher mortised strictly between inner faces of outer stone legs (+-59.0 < +-60.0 -> zero poke-through!)
    _wood_beam_box(m, (0.0, -36.0, 16.0), (118.0, 6.5, 6.2), 0.4)
    for k in range(4):
        py = -49.5 + k * 9.0
        _wood_beam_box(m, (0.0, py, 43.0), (172.0, 8.6, 6.0), 0.55)
    for sx in SIDES:
        _wood_beam_box(m, (sx * 82.5, -36.0, 49.0), (7.0, 36.0, 6.0), 0.6)
    # Low open meirenkao cypress back-rail along south edge of bench (y = -20.5, Z = 46..74 cm)
    _wood_beam_box(m, (0.0, -20.5, 72.0), (170.0, 5.0, 4.6), 0.45)
    for bx_s in (-78.0, -26.0, 26.0, 78.0):
        m.box(WOOD, (bx_s, -20.5, 58.0), (4.2, 4.2, 24.0), 0.35)

    m.eye = ((-520, -360, 165), (0, 25, 45))
    m.inside = ((420, 380, 120), (0, 15, -45))


# ---------------------------------------------------------------------------
# Wave 2 Required Entry Point 1: build_meshes(ctx)
# ---------------------------------------------------------------------------


def build_meshes(ctx: Dict[str, Any]) -> bool:
    """Build SubZone_D owned connective FBX (SM_Conn_MasonryRetain_11); return True when handled."""
    if ctx["stem"] == "SM_Conn_MasonryRetain_11":
        _build_masonry_retain_11(ctx["mesh"])
        return True
    return False


# ---------------------------------------------------------------------------
# Wave 2 Required Entry Point 2: build_room_specs(layout, bounds_probe)
# ---------------------------------------------------------------------------
# Explicit non-modulo Song residential, orchard & craft trade profiles for all 17 SubZone_D lots
# (Y in [+6200, +16000]: 12 existing + BLD_D5_106..110 -> 27 furnished rooms, 2 open storefronts,
#  1 three-story clan weaver hall BLD_D5_108, 1 southern crest tea-garden cottage BLD_D5_110).
# Tuple: (shelf_style, service_key, work_code, tool_code, cup_code, sample_code,
#         up_tbl, up_seat, up_cab, up_work, up_use, up_wear)
_SUBZONE_D_PROFILES: Dict[str, Tuple[Any, ...]] = {
    # Lower Hutong (4 existing + 2 new open-front shops BLD_D5_106, BLD_D5_107)
    "BLD_D5_028": (5, "sewing", "P1", "D2", "C1", "M1", 0, 1, 5, "P2", "C17", "W3"),
    "BLD_D5_029": (2, "votive", "M11", "D17", "C9", "M3", 4, 3, 2, "M14", "C18", "W4"),
    "BLD_D5_030": (4, "prep", "E2", "D13", "C17", "M4", 3, 2, 4, "E6", "C19", "W6"),
    "BLD_D5_031": (1, "scrolls", "B5", "D29", "C25", "M2", 5, 4, 1, "B9", "C20", "W7"),
    # BLD_D5_106: Orchard-Lane Noodle, Pickling & Vinegar Shop (OpenStorefront ArcadeBay_01, 2 fl)
    "BLD_D5_106": (1, "hospitality", "E11", "D13", "C1", "M7", 3, 2, 1, "E15", "C21", "W8"),
    # BLD_D5_107: South-Lane Lantern-Wick & Woodblock Mender (OpenStorefront FoldedShutter_01, 1 fl)
    "BLD_D5_107": (4, "scrolls", "B8", "D29", "C9", "M5", 5, 4, 4, "B10", "C22", "W9"),
    # Mid-Terrace Hutong (4 existing incl. reseated BLD_D5_059, 061 & tea cottage BLD_D5_060)
    "BLD_D5_059": (5, "robes", "P3", "D2", "C17", "M8", 0, 1, 5, "P4", "C23", "W10"),
    "BLD_D5_060": (7, "tea", "E7", "D8", "C25", "M9", 2, 1, 7, "E10", "C24", "W11"),
    "BLD_D5_061": (2, "sutra", "B3", "D28", "C1", "M10", 4, 3, 2, "B7", "C25", "W12"),
    "BLD_D5_062": (7, "scrolls", "B11", "D29", "C9", "M11", 5, 4, 7, "B14", "C26", "W14"),
    # Upper-Ridge Hutong & South Terrace Crest (4 existing + BLD_D5_108..110)
    "BLD_D5_089": (4, "guest", "P5", "D14", "C17", "M12", 3, 2, 4, "P6", "C27", "W16"),
    "BLD_D5_090": (1, "stores", "P7", "D14", "C25", "M13", 2, 1, 1, "P8", "C28", "W17"),
    "BLD_D5_091": (2, "prayer", "M7", "D28", "C1", "M14", 4, 3, 2, "M8", "C29", "W18"),
    "BLD_D5_092": (7, "tea", "E18", "D8", "C9", "M15", 5, 4, 7, "E19", "C30", "W19"),
    # BLD_D5_108: Three-Story Southern Clan Weaver Hall (3 floors, SM_Kit_D5_07, folding screen on floor 2)
    "BLD_D5_108": (5, "robes", "P9", "D2", "C17", "M16", 0, 1, 5, "P12", "C31", "W20"),
    # BLD_D5_109: Upper-Ridge Bamboo-Paper & Brush Workshop (2 floors, SM_Kit_D5_08)
    "BLD_D5_109": (1, "scrolls", "B12", "D29", "C25", "M6", 3, 2, 6, "B15", "C32", "W21"),
    # BLD_D5_110: Harbor-View Southern Crest Tea-Garden Cottage (V4, 1 floor, SM_Kit_D5_01)
    "BLD_D5_110": (7, "tea", "E3", "D8", "C1", "M4", 2, 1, 7, "E8", "C18", "W22"),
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
            y = front + 31 + (bld_index % 4)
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
            stock_obj = bi.item(
                "Stock",
                bi.model("D31" if floor == 0 else ("D37" if floor == 1 else "D28")),
                (190, -160 if floor == 0 else 150, 0),
                0,
                "Functional",
            )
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
                # Third-story Clan Weaver Hall (BLD_D5_108_Sp_03) folding brocade screen
                scr = bi.primary(3, 5, (190, 20), 90)
                scr["id"] = "F5"
                result.append(scr)
            result.append(bi.item("Contact", bi.model(up_wear), (-188, 170, 0), 0, "Incidental"))
            # A mender leaves a pin case out, a host a tasting cup, and a
            # reader a folded note. Keep the centre strip between the tools.
            keepsake = {
                "robes": "P3", "tea": "C1", "sutra": "B4", "scrolls": "P7",
                "guest": "C9", "stores": "M3", "prayer": "C5",
            }.get(service_key)
            if keepsake:
                result.append(bi.on_top(table_obj, "Keepsake", bi.model(keepsake), (-6, 18)))

        plan_dict = {"items": result, "id": space["id"]}
        berths = bi.fit_bay(plan_dict, space, lot, [], catalog, bld_index * 47 + floor * 19 + 13)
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


def _crest_tea_shop(space, lot, catalog):
    """Two work bays and a tasting table flank the clear central walk."""
    import build_shuangjin_interiors as bi

    items = []

    def furnish(name, style, form, xy, yaw=0):
        obj = bi.primary(style, form, xy, yaw)
        obj["id"] = name
        items.append(obj)
        return obj

    def stock(parent, name, code, xy):
        layer = "Functional" if code.startswith("D") else "Incidental"
        items.append(bi.on_top(parent, name, bi.model(code), xy, layer))

    counter = furnish("Counter", 4, 4, (-193, -148))
    stock(counter, "Kettle", "D13", (39, 0))
    stock(counter, "Tea", "D17", (-5, 0))
    stock(counter, "Cup", "C1", (-44, -10))
    stock(counter, "Persimmon", "E7", (-44, 8))
    side = furnish("Return", 3, 4, (-257, -51), 90)
    stock(side, "LeafTray", "D8", (-23, 0))
    stock(side, "Sample", "E5", (28, -5))
    stock(side, "Scoop", "C6", (32, 12))
    furnish("Shelves", 2, 3, (-202, 59))
    bench = furnish("WorkBench", 0, 0, (-200, 169))
    for i, (code, x, y) in enumerate(bi.SERVICE["prep"]):
        stock(bench, f"Sorting{i}", code, (x, y))
    table = furnish("Tasting", 2, 0, (234, -73), -90)
    for i, (code, x, y) in enumerate(bi.SERVICE["tea"]):
        stock(table, f"Dining{i}", code, (x, y))
    furnish("Stool", 1, 1, (152, -40), 90)
    bi.trade_lamp(lot, items)
    return items


def build_room_specs(layout: Dict[str, Any], bounds_probe: Any = None) -> Dict[str, Any]:
    """Return the three furnishing layers for the orchard and crest rooms."""
    _ = bounds_probe
    specs: Dict[str, Any] = {}
    for space in layout["Spaces"]:
        bid = space["buildingId"]
        if bid == "BLD_D5_112":
            specs[space["id"]] = _crest_tea_shop
        elif bid in _SUBZONE_D_PROFILES:
            bld_index = int(bid[-3:])
            specs[space["id"]] = _make_d5_room_recipe(_SUBZONE_D_PROFILES[bid], bld_index)
    return specs


# ---------------------------------------------------------------------------
# Wave 2 Required Entry Point 3: build_stall_and_scene_specs(layout, terrain_probe)
# ---------------------------------------------------------------------------
# The cart and flat counter have different footprints and serving heights.

_SUBZONE_D_STALLS: Dict[str, Any] = {
    "STL_D5_027": {
        "recipe": "SortOrchardPersimmons S34 G18",
        "pitch": (17403, 8051, 177),
        "place_settings": {"S34": (
            ("G50", -48, 2, -6), ("G31", 31, -23, 8),
            ("G52", 43, 17, -4), ("M7", 1, 18, 12),
        )},
        "back_stock": "P13",
    },
    "STL_D5_028": {
        "recipe": "SteamCrestChrysanthemum S5 G37",
        "pitch": (19495, 14617, 1),
        "back_stock": "A2:C4,M7,C9",
    },
    # Persimmon-cake & osmanthus-tea stand outside BLD_D5_106 (V11, steam=True)
    "STL_D5_022": {
        "recipe": "OrchardOsmanthusTea S22 G34",
        "pitch": (17058, 8128, 182),
        "place_settings": {
            ("STL_D5_022", "S22"): (
                ("G52", -52, 8, -8),
                ("C24", 0, -18, 11),
                ("G31", 6, 18, 7),
                ("M16", 58, -4, -6),
            )
        },
        "stock": "A2:G55,C9",
    },
    # Orchard persimmon & radish drying rack along LNK_D5_SouthOrchardCross
    "STL_D5_023": {
        "recipe": "OrchardPersimmonDry S23 G45 G36",
        "pitch": (19670, 8771, 274),
        "stock": "A2:G52,M18",
    },
    # Roasted-chestnut kettle along LNK_D5_SouthTerraceCrest (steam=True, h=218)
    "STL_D5_024": {
        "recipe": "CrestChestnutKettle S24 G48",
        "pitch": (22057, 14659, 0),
        "stock": "A2:G44,C29",
    },
}

_SUBZONE_D_SCENES: Dict[str, Any] = {
    "SCN_D5_49": {
        "recipe": "FoldOrchardDyedRobes D21 A14 D22",
        "pitch": (19011, 7919, 352),
        "place_settings": {"A14": (
            ("T10", -13, 8, -2), ("I12", 35, -18, 9), ("C5", 36, 15, -7),
        )},
    },
    "SCN_D5_50": {
        "recipe": "LeaveCrestTeaOffering R3 A17 R4",
        "pitch": (19380, 13874, 97),
        "place_settings": {"A17": (
            ("C17", -51, -6, -7), ("O11", -13, 2, 9),
            ("H5", 22, -9, 13), ("M9", 49, 4, -12),
        )},
    },
    # Glazed earthen pickle crocks, sun-dried radish & noodle trestle outside BLD_D5_106 (V11)
    "SCN_D5_38": {
        "recipe": "PackOrchardPickleJars D22 A9 P17",
        "pitch": (16092, 8030, 88),
        "place_settings": {("SCN_D5_38", "A9"): (("G43", -34, 0, -5), ("C24", 10, 4, 12), ("M16", 42, -2, -7))},
    },
    # Brocade-bolt airing racks & loom shuttle table outside 3-story BLD_D5_108 Clan Weaver Hall
    "SCN_D5_39": {
        "recipe": "AirClanLoomShuttle D26 A13 D27",
        "place_settings": {("SCN_D5_39", "A13"): (("T12", -28, 0, -6), ("I19", 36, -3, 14))},
    },
    # Evening clay soup pot & osmanthus tea service outside Mid-South BLD_D5_060
    "SCN_D5_40": {
        "recipe": "PourMidOrchardTea P24 A17",
        "pitch": (19569, 9472, 93),
        "place_settings": {("SCN_D5_40", "A17"): (("C25", -44, 4, -11), ("M18", -8, -3, 8), ("G31", 36, 0, -6))},
    },
    # Mulberry-pulp bamboo-paper drying screens & brush press outside BLD_D5_109
    "SCN_D5_41": {
        "recipe": "PressBambooPaperSheets D28 A21",
        "pitch": (21742, 12134, 182),
        "place_settings": {("SCN_D5_41", "A21"): (("O21", -42, -2, -8), ("T16", 2, 1, 5), ("I20", 46, -3, 13))},
    },
    # Oiled-paper lantern ribs, woodblocks & glue pot outside BLD_D5_107 (V7)
    "SCN_D5_42": {
        "recipe": "MendLanternWoodblocks D14 A25",
        "place_settings": {("SCN_D5_42", "A25"): (("I21", -44, 3, -10), ("O22", -4, -4, 9), ("G27", 42, 0, -6))},
    },
    # Connective-anchored crest cloister votive offering (SCN_D5_43 -> CONN_D5_083)
    "SCN_D5_43": {
        # The old apron is occupied by CONN_D5_119. Turn up the bank
        # beyond the tea cart, retaining the supplier and its approach.
        "recipe": "OfferCrestCloisterIncense R16 A29",
        "pitch": (19637, 14842, 83),
        "place_settings": {("SCN_D5_43", "A29"): (("C27", -26, -3, -9), ("M19", 26, 4, 11))},
    },
    # Stone tea table framing the harbor panorama outside BLD_D5_110 (V4)
    "SCN_D5_44": {
        "recipe": "SteepHarborCrestTea P19 A30 P20",
        "pitch": (22460, 13952, 0),
        "place_settings": {("SCN_D5_44", "A30"): (("C29", -32, 10, -7), ("M20", 22, -6, 10), ("O24", -22, -16, -13))},
    },
}

# Exact per-item ground bearings (cm) calibrated against reloaded SM_Street_D5_Connections + dual-diagonal H16.
_SUBZONE_D_GROUND_BEARINGS: Dict[str, Any] = {
    "STL_D5_022": (1679.69, 1679.027),
    "STL_D5_022_Stock": 1678.465,
    "STL_D5_023": (2042.238, 2041.029, 2040.185),
    "STL_D5_023_Stock": 2043.593,
    "STL_D5_024": (2548.63, 2548.438),
    "STL_D5_024_Stock": 2548.438,
    "SCN_D5_38": (1676.362, 1677.046, 1678.303),
    "SCN_D5_39": (2438.75, 2439.0625, 2439.0625),
    "SCN_D5_40": (2049.896, 2051.864),
    "SCN_D5_41": (2508.935, 2508.142),
    "SCN_D5_42": (1721.41, 1723.015),
    "SCN_D5_43": (2123.016, 2121.932),
    "STL_D5_027": (1678.9375, 1678.5625),
    "STL_D5_027_Stock": 1678.125,
    "STL_D5_028": (2121.3125, 2123.6875),
    "STL_D5_028_Stock": 2120.625,
    "SCN_D5_49": (2028.75, 2030.125, 2030.1875),
    "SCN_D5_50": (2107, 2108.3125, 2109.9375),
    "SCN_D5_44": (2542.249, 2544.792, 2545.312),
}


def build_stall_and_scene_specs(layout: Dict[str, Any], terrain_probe: Any = None) -> Dict[str, Dict[str, Any]]:
    """Return explicit non-modulo recipes and exact ground bearings for SubZone_D stalls & scenes."""
    _ = (layout, terrain_probe)
    return {
        "stalls": dict(_SUBZONE_D_STALLS),
        "scenes": dict(_SUBZONE_D_SCENES),
        "ground_bearings": dict(_SUBZONE_D_GROUND_BEARINGS),
    }


# ---------------------------------------------------------------------------
# Wave 2 Required Entry Point 4: build_site_items(plan)
# ---------------------------------------------------------------------------


def build_site_items(plan: Any) -> None:
    """Place SubZone_D overlook newel lanterns, tea steam (M11), dry crest-cloister brazier (M13+M12) & straw cape."""
    # Independent kerb bearings keep offerings clear of the 188 cm shrine
    # plinths and out of the ascending street. The planter and flask sit
    # midway between the orchard tread's visible and collision surfaces.
    if "CONN_D5_118" in plan.rows:
        orchard = plan.site_items(5, "OrchardShrine", "CONN_D5_118", "Conn_CivicFocal_13", "Street_D5")
        orchard("Planter", "Trade_Garden_05", (-128, 83, -49.65625), 11)
        orchard("Flask", "Trace_Ceramic_05", (-118, 116, -49.65625), -13)
    if "CONN_D5_119" in plan.rows:
        crest = plan.site_items(5, "CrestShrine", "CONN_D5_119", "Conn_CivicFocal_13", "Street_D5")
        crest("Lamp", "Light_InteriorLamp_04", (80, -155, 0.16))
        offering = crest("Incense", "Trade_Ritual_03", (0, -155, 0.22))
        offering["motionIds"].append("M12")
        offering["sourceId"] = offering["id"]

    # 1. CONN_D5_084 (SM_Conn_MasonryRetain_11) — Three overlook newel lanterns + viewing-bench tea ewer (M11)
    if "CONN_D5_084" in plan.rows:
        overlook = plan.site_items(5, "SouthOverlook", "CONN_D5_084", "Conn_MasonryRetain_11")
        # Seated flush at Z = 134.0 cm inside sculpted dark-timber newel cradles (zero stone-bank clipping!)
        overlook("NewelLamp_W", "Light_InteriorLamp_04", (-465.0, 24.0, 134.0), 0)
        overlook("NewelLamp_Mid", "Light_InteriorLamp_04", (93.0, 24.0, 134.0), 0)
        overlook("NewelLamp_E", "Light_InteriorLamp_04", (465.0, 2.0, 134.0), 0)
        # Resting Song celadon tea ewer (M11 tea steam) & delicate cup seated flush at Z = 46.0 on bench
        tea_pot = overlook("BenchTeapot", "Trace_Ceramic_04", (-24.0, -37.0, 46.0), 16)
        if "motionIds" in tea_pot:
            if "M11" not in tea_pot["motionIds"]:
                tea_pot["motionIds"].append("M11")
            tea_pot["sourceId"] = tea_pot["id"]
            tea_pot["steamSourceCm"] = [round(v) for v in tea_pot["locationCm"]]
        overlook("BenchTeaCup", "Trace_Ceramic_01", (8.0, -34.0, 46.0), -18)

    # 2. CONN_D5_083 (SM_Conn_MarketArcade_10, dry=True) — Sheltered under-rafter smoldering bronze brazier
    #    (M13 ember + M12 incense), folded straw rain-cape, tea flask, and hanging cloister rafter lanterns.
    #    Floor props sit dead flush on the measured flat SM_Street_D5_Connections landing (local Z = +117.0,
    #    world Z = 2280.0 cm) strictly outside |Y| < 100 central travel lane & clear of outer posts (|Y| >= 176).
    if "CONN_D5_083" in plan.rows:
        cloister = plan.site_items(5, "CrestCloister", "CONN_D5_083", "Conn_MarketArcade_10", dry=True)
        cloister("Lamp_W", "Light_StreetLantern_01", (-224.0, -152.0, 362.0))
        cloister("Lamp_E", "Light_StreetLantern_01", (224.0, -152.0, 362.0))
        cloister("Lamp_S", "Light_StreetLantern_05", (0.0, 152.0, 362.0))
        brazier = cloister("BronzeBrazier", "Light_HearthEmbers_03", (-24.0, -132.0, 117.0), 15)
        if "motionIds" in brazier:
            for mid in ("M13", "M12"):
                if mid not in brazier["motionIds"]:
                    brazier["motionIds"].append(mid)
            brazier["sourceId"] = brazier["id"]
        cloister("StrawRainCape", "Trace_Textile_04", (-82.0, 126.0, 117.0), -17)
        cloister("CloisterTeaFlask", "Trace_Ceramic_05", (-46.0, 124.0, 117.0), 21)

    # 3. CONN_D5_081 (SM_Conn_Paifang_05, read-only reused) — 4 warm alley lanterns on inner pier hanger arms
    if "CONN_D5_081" in plan.rows:
        gate = plan.site_items(5, "SouthGate", "CONN_D5_081", "Conn_Paifang_05")
        for face_tag, fx in (("N", -100.0), ("S", 100.0)):
            for side_tag, fy in (("E", -259.0), ("W", 259.0)):
                lamp = "Light_StreetLantern_02" if face_tag == "N" else "Light_StreetLantern_05"
                gate(f"Lamp_{face_tag}{side_tag}", lamp, (fx, fy, 363.5))

    # 4. CONN_D5_082 (SM_Conn_CourtyardWall_11, read-only reused) — Flanking moon-gate lanterns on eaves
    if "CONN_D5_082" in plan.rows:
        orchard_gate = plan.site_items(5, "OrchardMoonGate", "CONN_D5_082", "Conn_CourtyardWall_11")
        orchard_gate("Lamp_W", "Light_StreetLantern_01", (-210.0, -56.0, 344.0))
        orchard_gate("Lamp_E", "Light_StreetLantern_02", (210.0, -56.0, 344.0))

    # 5. Open-front commercial shops (BLD_D5_106_Front, BLD_D5_107_Front & BLD_D5_112_Front, dry=True)
    if "BLD_D5_106_Front" in plan.rows:
        noodle_bay = plan.site_items(5, "OrchardNoodle", "BLD_D5_106_Front", "Storefront_ArcadeBay_01", dry=True)
        noodle_bay("Lamp_L", "Light_StreetLantern_02", (-128.0, 14.0, 311.0))
        noodle_bay("Lamp_R", "Light_StreetLantern_02", (128.0, 14.0, 311.0))
        broth_pot = noodle_bay("BrothCauldron", "Trace_Ceramic_19", (-116.0, 22.0, 100.0), -14)
        if "motionIds" in broth_pot:
            if "M11" not in broth_pot["motionIds"]:
                broth_pot["motionIds"].append("M11")
            broth_pot["sourceId"] = broth_pot["id"]
            broth_pot["steamSourceCm"] = [round(v) for v in broth_pot["locationCm"]]

    if "BLD_D5_107_Front" in plan.rows:
        lantern_bay = plan.site_items(5, "LanternMender", "BLD_D5_107_Front", "Storefront_FoldedShutter_01", dry=True)
        lantern_bay("Lamp_L", "Light_StreetLantern_05", (-108.0, 18.0, 311.0))
        lantern_bay("Lamp_R", "Light_StreetLantern_05", (108.0, 18.0, 311.0))

    if "BLD_D5_112_Front" in plan.rows:
        crest_tea_bay = plan.site_items(5, "CrestTeaShop", "BLD_D5_112_Front", "Storefront_FoldedShutter_01", dry=True)
        crest_tea_bay("Lamp_L", "Light_StreetLantern_02", (-108.0, 18.0, 311.0))
        crest_tea_bay("Lamp_R", "Light_StreetLantern_02", (108.0, 18.0, 311.0))


# ---------------------------------------------------------------------------
# Wave 2 Required Entry Point 5: get_cycles_cameras()
# ---------------------------------------------------------------------------


def get_cycles_cameras() -> Dict[str, Dict[str, Any]]:
    """Return locked Cycles critique cameras for SubZone_D anchored on C8 & C9."""
    return {
        "Orchard": {
            "locationCm": (17450, 8320, 1848),
            "targetCm": (17428, 8050, 1750),
            "lensMm": 28,
            "time": "11:00",
        },
        "CrestCart_Dusk": {
            "locationCm": (19575, 14280, 2295),
            "targetCm": (19440, 14617, 2240),
            "lensMm": 25,
            "time": "18:30",
        },
        "CrestTea_Night": {
            "locationCm": (20020, 13150, 2343),
            "targetCm": (19920, 13350, 2290),
            "lensMm": 24,
            "time": "23:00",
        },
        "CrestTea_Threshold": {
            "locationCm": (20013, 13010, 2342),
            "targetCm": (19968, 13372, 2280),
            "lensMm": 18,
            "time": "11:00",
        },
        "D5D_CrestTea_Exterior": {
            "locationCm": (19930, 12650, 2345),
            "targetCm": (20010, 13260, 2335),
            "lensMm": 24,
            "time": "18:30",
        },
        "D5D_OrchardShrine": {
            "locationCm": (17740, 8450, 1925),
            "targetCm": (18100, 8180, 1840),
            "lensMm": 28,
            "time": "11:00",
        },
        "D5D_CrestOffering": {
            "locationCm": (19670, 13960, 2270),
            "targetCm": (19340, 13870, 2175),
            "lensMm": 28,
            "time": "11:00",
        },
        "C8_SubZone_D_Orchard": {
            "locationCm": (19300.0, 7950.0, 2230.0),
            "targetCm": (21150.0, 8450.0, 2480.0),
            "lensMm": 24,
        },
        "C9_SubZone_D_Crest": {
            "locationCm": (19650.0, 14300.0, 2340.0),
            "targetCm": (21400.0, 14350.0, 2560.0),
            "lensMm": 24,
        },
        "D1_OverlookBalustrade_Eye": {
            "locationCm": (17220.0, 14180.0, 1985.0),
            "targetCm": (18050.0, 14610.0, 1895.0),
            "lensMm": 26,
        },
        "D2_OverlookBalustrade_Detail": {
            "locationCm": (17580.0, 14330.0, 1930.0),
            "targetCm": (17950.0, 14605.0, 1885.0),
            "lensMm": 34,
        },
        "D3_OverlookRetain_Reverse": {
            "locationCm": (18720.0, 14150.0, 2145.0),
            "targetCm": (17880.0, 14580.0, 1895.0),
            "lensMm": 24,
        },
        "D4_CrestCloister_SCN43": {
            "locationCm": (19680.0, 13840.0, 2320.0),
            "targetCm": (20580.0, 14320.0, 2245.0),
            "lensMm": 26,
        },
        "D5_NoodleShop106_Threshold": {
            "locationCm": (16420.0, 7960.0, 1845.0),
            "targetCm": (15840.0, 7480.0, 1805.0),
            "lensMm": 26,
        },
        "D6_LanternMender107_Paifang081": {
            "locationCm": (16460.0, 12650.0, 1905.0),
            "targetCm": (15860.0, 12150.0, 1855.0),
            "lensMm": 26,
        },
        "D7_ClanHall108_CrestTea110": {
            "locationCm": (21940.0, 13640.0, 2715.0),
            "targetCm": (22520.0, 14580.0, 2655.0),
            "lensMm": 26,
        },
        "D8_SubZoneD_Plan": {
            "locationCm": (19200.0, 11200.0, 7200.0),
            "targetCm": (19200.0, 11200.0, 2000.0),
            "lensMm": 22,
        },
    }
