"""Wave 2 D2 SubZone_B plugin hook (North Canal Promenade & LM_CanalWarehouse; ARCH-005, ARCH-009).

Owns exclusively:
- Landmarks: SM_Landmark_CanalWarehouse_Ext, SM_Landmark_CanalWarehouse_Int
- Connectives: SM_Conn_Paifang_02, SM_Conn_MarketArcade_02, SM_Conn_CivicFocal_08
- Interiors: LM_CanalWarehouse (4 halls) + BLD_D2_023..045 & BLD_D2_082..087 (58 spaces)
- Stalls (27): STL_D2_002..082 (step 4) + STL_D2_087..091, 107
- Scenes (18): SCN_D2_08..18 + SCN_D2_35..37, 50, 61..63
- Site items: SubZone_B night lanterns, hoist gantry lights, and spice loggia dressing
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Tuple

SUBZONE_ID = "b"
OWNED_CONNECTIVES: Tuple[str, ...] = (
    "SM_Conn_Paifang_02",
    "SM_Conn_MarketArcade_02",
    "SM_Conn_CivicFocal_08",
)
OWNED_LANDMARKS: Tuple[str, ...] = (
    "SM_Landmark_CanalWarehouse_Ext",
    "SM_Landmark_CanalWarehouse_Int",
)

# Seeded baseline recipes (replaced below in Step 3 with full non-modulo SubZone_B compositions).
BASELINE_STALLS: Dict[str, str] = {
    "STL_D2_087": "CooperageRack S15 F6 G19",
    "STL_D2_088": "WarehouseTally S18:O5,G4,I8 F1",
    "STL_D2_089": "BrickTeaSample S22:G1,G2,C3 G9",
    "STL_D2_090": "FodderCart S19 F8 G21",
    "STL_D2_091": "SpiceBooth S26:G49,G51,G53 G11",
}

BASELINE_SCENES: Dict[str, str] = {
    "SCN_D2_35": "StageHoistBales F14 F22 A5:O6,I4",
    "SCN_D2_36": "CaulkCanalRope N14 A6:I9,O8 F9",
    "SCN_D2_37": "ChockFreightCart F32 A9:G26,O11 D12",
}


# ---------------------------------------------------------------------------
# Sculpted Landmark Helpers: SM_Landmark_CanalWarehouse_Ext & _Int (ART-025)
# ---------------------------------------------------------------------------


def _wh_barrel(m: Any, start: Tuple[float, float, float], end: Tuple[float, float, float], r: float = 5.0) -> None:
    """Budget-conscious cylindrical Song barrel-tile rib (6 sides, clean upturned look)."""
    from build_shuangjin_kits import TILE
    dx = end[0] - start[0]
    dy = end[1] - start[1]
    dz = end[2] - start[2]
    length = math.sqrt(dx * dx + dy * dy + dz * dz)
    if length < 1e-4:
        return
    tx, ty, tz = dx / length, dy / length, dz / length
    # Side vector horizontal perpendicular to tangent
    sx, sy = -ty, tx
    slen = math.hypot(sx, sy)
    if slen < 1e-4:
        sx, sy, sz = 1.0, 0.0, 0.0
    else:
        sx, sy, sz = sx / slen, sy / slen, 0.0
    ux = ty * sz - tz * sy
    uy = tz * sx - tx * sz
    uz = tx * sy - ty * sx
    sides = 6
    ring0 = []
    ring1 = []
    for k in range(sides):
        a = 2.0 * math.pi * k / sides
        ca, sa = math.cos(a) * r, math.sin(a) * r
        ox = sx * ca + ux * sa
        oy = sy * ca + uy * sa
        oz = sz * ca + uz * sa
        ring0.append((start[0] + ox, start[1] + oy, start[2] + oz))
        ring1.append((end[0] + ox, end[1] + oy, end[2] + oz))
    pts = ring0 + ring1
    faces = [tuple(reversed(range(sides))), tuple(range(sides, 2 * sides))]
    for k in range(sides):
        kn = (k + 1) % sides
        faces.append((k, kn, sides + kn, sides + k))
    m.solid(TILE, pts, faces)


def _wh_sloped_roof_plane(
    m: Any,
    x0: float,
    x1: float,
    y_ridge: float,
    y_eave: float,
    z_ridge: float,
    z_eave: float,
    *,
    n_ribs: int,
    kick_z: float = 18.0,
    rafter_step: int = 2,
    kick_both_ends: bool = True,
) -> None:
    """Build one concave Song tile roof slope with upturned corners, barrel ribs & rafters."""
    from build_shuangjin_kits import TILE, WOOD

    thick = 7.0
    # Determine whether y_eave is in -Y or +Y relative to y_ridge so top face winds CCW from +Z.
    eave_neg = y_eave < y_ridge

    def pt(t: float, s: float) -> Tuple[float, float, float]:
        # t in [0, 1] along X; s in [0, 1] from ridge (0) to eave (1)
        x = x0 + (x1 - x0) * t
        y = y_ridge + (y_eave - y_ridge) * s
        # Concave sag along slope + upturned corner kick near t=0 and t=1
        sag = -14.0 * math.sin(math.pi * s) * (1.0 - 0.35 * (2.0 * t - 1.0) ** 2)
        if kick_both_ends:
            edge = max(0.0, (abs(2.0 * t - 1.0) - 0.72) / 0.28)
        else:
            edge = max(0.0, (t - 0.74) / 0.26)
        lift = kick_z * (edge ** 2) * (0.25 + 0.75 * s)
        z = z_ridge + (z_eave - z_ridge) * s + sag + lift
        return (x, y, z)

    s_steps = (0.0, 0.35, 0.70, 1.0)
    for k in range(n_ribs):
        t0 = k / n_ribs
        t1 = (k + 1) / n_ribs
        for sa, sb in zip(s_steps, s_steps[1:]):
            p00, p10 = pt(t0, sa), pt(t1, sa)
            p01, p11 = pt(t0, sb), pt(t1, sb)
            if eave_neg:
                # Going from eave (-Y) to ridge (+Y): CCW top ring is p01 -> p11 -> p10 -> p00
                top = [p01, p11, p10, p00]
            else:
                # Going from ridge (-Y) to eave (+Y): CCW top ring is p00 -> p10 -> p11 -> p01
                top = [p00, p10, p11, p01]
            bot = [(u, v, h - thick) for u, v, h in top]
            m.solid(TILE, bot + top)

    for k in range(n_ribs + 1):
        t = k / n_ribs
        for sa, sb in zip(s_steps, s_steps[1:]):
            pa = pt(t, sa)
            pb = pt(t, sb)
            _wh_barrel(m, (pa[0], pa[1], pa[2] + 2.2), (pb[0], pb[1], pb[2] + 2.2), 4.4)
        if k % rafter_step == 0:
            pr = pt(t, 0.05)
            pe = pt(t, 0.96)
            m.beam(WOOD, (pr[0], pr[1], pr[2] - 11.0), (pe[0], pe[1], pe[2] - 10.5), 6.5, 8.0)


def _wh_wing_eaves(m: Any, x: float, y: float, gate: float) -> None:
    """Pitched Song upturned barrel-tile coping roofs on CanalWarehouse court wings."""
    from build_shuangjin_kits import TILE, WOOD

    # 1. Front outer masonry wings (|x| in [gate+6, x+24], y around -y+12)
    for s in (-1, 1):
        xa = gate + 8.0
        xb = x + 24.0
        x0, x1 = (xa, xb) if s > 0 else (-xb, -xa)
        y_ridge = -y + 12.0
        y_front = -y - 52.0
        y_back = -y + 62.0
        m.box(WOOD, s * (xa + xb) / 2.0, y_ridge, 357.0, xb - xa, 34.0, 10.0)
        m.box(TILE, s * (xa + xb) / 2.0, y_ridge, 412.0, xb - xa + 8.0, 18.0, 12.0)
        _wh_sloped_roof_plane(m, x0, x1, y_ridge, y_front, 412.0, 360.0, n_ribs=10, kick_z=14.0, rafter_step=2)
        _wh_sloped_roof_plane(m, x0, x1, y_ridge, y_back, 412.0, 364.0, n_ribs=10, kick_z=8.0, rafter_step=2)
        m.box(WOOD, s * (xb - 10.0), y_ridge, 366.0, 12.0, 54.0, 32.0)

        # 2. Side courtyard colonnade roofs (|x| = x - 8, y in [-y+48, -206])
        x_wall = s * (x - 8.0)
        x_outer = s * (x + 36.0)
        x_inner = s * (x - 142.0)
        y0, y1 = -y + 48.0, -206.0
        n_side = 16
        m.box(TILE, x_wall, (y0 + y1) / 2.0, 398.0, 16.0, y1 - y0 + 12.0, 11.0)
        for k in range(n_side + 1):
            t = k / n_side
            uy = y0 + t * (y1 - y0)
            p_r = (x_wall, uy, 398.0)
            p_o = (x_outer, uy, 358.0)
            p_i = (x_inner, uy, 349.0)
            if k < n_side:
                t2 = (k + 1) / n_side
                uy2 = y0 + t2 * (y1 - y0)
                p_r2 = (x_wall, uy2, 398.0)
                p_o2 = (x_outer, uy2, 358.0)
                p_i2 = (x_inner, uy2, 349.0)
                top_o = [p_r, p_o, p_o2, p_r2] if s > 0 else [p_o, p_r, p_r2, p_o2]
                m.solid(TILE, [(u, v, h - 6.0) for u, v, h in top_o] + top_o)
                top_i = [p_i, p_r, p_r2, p_i2] if s > 0 else [p_r, p_i, p_i2, p_r2]
                m.solid(TILE, [(u, v, h - 6.0) for u, v, h in top_i] + top_i)
            _wh_barrel(m, p_r, p_o, 4.0)
            _wh_barrel(m, p_r, p_i, 4.2)
            if k % 2 == 0:
                m.beam(WOOD, (x_wall, uy, 362.0), (x_outer - s * 4.0, uy, 352.0), 6.0, 7.0)
                m.beam(WOOD, (x_wall, uy, 362.0), (x_inner + s * 6.0, uy, 343.0), 7.0, 8.0)


def _build_canal_warehouse_ext(m: Any, layout: Dict[str, Any]) -> None:
    """Sculpted SM_Landmark_CanalWarehouse_Ext (ART-025).

    Invariants enforced:
    - Exact catalog bounds: X in [-1175, 1175], Y in [-975, 975], Z in [-40, 1300].
    - Lower +Y eave stepped back strictly to local Y <= 910 cm for all Z < 1015 cm
      (world Y <= -8890 cm, >= +12.1 cm clear of BLD_D2_038/039 roofs).
    - Upper +Y hoist gantry & pulley beam project cleanly to local Y = 975 cm strictly
      above local Z >= 1015 cm (world Z >= 1275 cm > BLD_D2_039's 1267 cm ridge).
    - -Y courtyard LoadingPlatform & Door_01 portal open directly onto LNK_D2_WarehouseFreightLane.
    - Sealed >= 24 cm ashlar stone plinth (-40..+24 cm) with zero light leaks.
    - <= 120k Nanite tris, all 6 catalog material slots used cleanly.
    """
    from build_shuangjin_kits import (
        DRY,
        LIME,
        PI,
        ROUGH_HALF,
        ROUGH_HEAD,
        STONE,
        TILE,
        WOOD,
        boards,
        bracket,
        lattice,
        portal,
        post,
        reveals,
        wall,
    )
    from build_shuangjin_landmarks import framed_lantern, teahouse_rail

    lot = next(r for r in layout["Lots"] if r["id"] == "LM_CanalWarehouse")
    door = next(d for d in layout["Doors"] if d["buildingId"] == lot["id"] and d["doorId"].endswith("01"))
    m.entrance = layout["DoorsIndex"]["variants"][door["variant"]]

    x = 1100.0
    y = 900.0
    pitch = 400.0
    gate = 720.0
    z_eave_main = 840.0

    # --- 1. Sealed >= 24 cm Ashlar Perimeter Baseboard Plinth (-40..+24 cm) ---
    m.box(STONE, 0, 0, -40, x * 2, y * 2, 26, hit=True)
    for sign in (-1, 1):
        # Outer side & rear walls seated strictly inside x=+-1100, y=+-900 (lower +Y <= 905!)
        m.box(STONE, sign * (x - 9), 0, -40, 29, y * 2, 64, hit=True)
        m.box(STONE, 0, sign * (y - 9), -40, x * 2, 26, 64 if sign > 0 else 39, hit=True)
        # Raised front apron returns stopping cleanly outside Door_01 sweep (|X| > 179)
        m.box(STONE, sign * (x + 179) / 2, -y + 11, -35, x - 179, 31, 59)
        m.box(STONE, sign * (x + 160) / 2, -y - 24, -40, x - 160, 70, 40, hit=True)
    # Continuous dressed stone sill under Door_01 (flush at Z = 0, down to -40)
    m.box(STONE, 0, -y - 36, -40, 320, 72, 35, hit=True)
    m.box(STONE, 0, -y - 45, -5, 320, 54, 5)

    # --- 2. Monumental -Y Freight Courtyard Gatehouse Portal (Y = -900) ---
    with m.at(0, -y):
        portal(m, ROUGH_HALF, ROUGH_HEAD, 356)
        for u, v, z, w, d, h, mat in reveals({"hingeSign": 1}, m.entrance):
            m.box(mat, u, v, z, w, d, h, hit=True)
        for s in (-1, 1):
            length = x - 176
            with m.at(s * (x - length / 2), 12):
                wall(m, length, 356, round(length / 215), 3, sill=94)
                m.box(WOOD, 0, 0, 350, length + 8, 32, 6, hit=True)
            # Octagonal stone drum shoes + raised gatehouse columns + 2-tier dougong (keeps -Y >= -975!) + braces
            for u in (s * 207, s * (gate - 59)):
                m.turned(STONE, u, -33, 0, [(22, 0), (22, 12), (18, 18), (18, 34), (15, 40)], 12)
                post(m, u, -33, 34, 329, 14)
                bracket(m, u, -33, 361, 2)
                m.beam(WOOD, (u, -33, 294), (u - s * 48, -33, 346), 8, 9)
                # Bracketed timber lantern hanger arms + glowing open-cage Song lanterns
                m.box(WOOD, u, -48, 304, 10, 30, 9)
                m.beam(WOOD, (u, -34, 272), (u, -57, 304), 7, 7)
                m.box(WOOD, u, -57, 294, 4, 4, 12)
                framed_lantern(m, u, -57, 260, 22, 34, WOOD)
            m.box("tenon", s * 207, -49, 305, 21, 3, 29)
        # Main gatehouse lintel beam, carved signboard plaque & exposed rafters
        m.box(WOOD, 0, -27, 346, gate * 2 - 42, 24, 20, hit=True)
        m.box("key", 0, -40, 347, gate * 2 - 68, 4, 15)
        m.box(WOOD, 0, -48, 308, 286, 12, 50)
        m.box(WOOD, 0, -52, 356, 304, 16, 7)
        m.box(WOOD, 0, -52, 304, 304, 16, 7)
        m.box("key", 0, -55, 316, 256, 3, 34)
        for s in (-1, 1):
            m.box(WOOD, s * 148, -49, 306, 10, 16, 54)
            m.box(STONE, s * 178, -24, 0, 30, 26, 42)
        for u in (-120, 0, 120):
            bracket(m, u, -24, 361, 2)
        # Gatehouse upturned concave Song barrel-tile roof: hits exact local Y = -975.0 cm!
        # In this frame (y = -900), -72.8 + barrel rib -> exact local Y = -975.0 cm!
        m.box(WOOD, 0, 86, 368, gate * 2 + 12, 210, 14, hit=True)
        m.box(TILE, 0, 86, 524, gate * 2 + 24, 20, 16)
        for s in (-1, 1):
            m.box(WOOD, s * (gate + 10), 86, 382, 16, 190, 96)
            m.box(LIME, s * (gate + 4), 86, 390, 12, 176, 80)
        _wh_sloped_roof_plane(m, -(gate + 28), gate + 28, 86.0, -72.8, 524.0, 386.0, n_ribs=28, kick_z=22.0, rafter_step=2)
        _wh_sloped_roof_plane(m, -(gate + 28), gate + 28, 86.0, 246.0, 524.0, 386.0, n_ribs=28, kick_z=22.0, rafter_step=2)

    # Courtyard side walls & covered colonnades (|x| = 1092, y in [-900..-200])
    for s in (-1, 1):
        with m.at(s * (x - 8), -(y + 200) / 2, 0, s * PI / 2):
            wall(m, y - 200, 355, round((y - 200) / 198), 3, True)
            for i in range(1, 4):
                a = (y - 200) * (i / 4 - 0.5)
                m.turned(STONE, a, 106, 0, [(18, 0), (18, 12), (15, 18), (15, 30)], 10)
                post(m, a, 106, 28, 318)
                m.beam(WOOD, (a, 106, 294), (a, 32, 344), 8, 9)
                m.beam(WOOD, (a, 0, 354), (a, 118, 346), 16, 13)
            m.box(WOOD, 0, 106, 336, y - 200, 18, 14, hit=True)
    _wh_wing_eaves(m, x, y, gate)

    # --- 3. Main Warehouse Hall Shell (Y = -200..+900, Z = 0..840) ---
    levels = [0.0, pitch]
    for i, z in enumerate(levels):
        height = (pitch if i == 0 else z_eave_main - pitch)
        # Rear (+Y) wall at y = 886 (shutters=False so outer sill stays strictly <= 909 cm < 910 cm!)
        with m.at(0, y - 14, z, PI):
            wall(m, x * 2, height, 9, i + 2, False, shutters=False, fanlight=True)
        # East & West side walls (|x| = 1092, y in [-200..900])
        for sign, xx in ((-1, -x + 8), (1, x - 8)):
            with m.at(xx, (y - 200) / 2, z, sign * PI / 2):
                wall(m, y + 200, height, 5, i + 1, False, fanlight=True)
        # Front (-Y = -200) Floor 1 facade above loading veranda
        if i == 1:
            with m.at(0, -200, z):
                for sign in (-1, 1):
                    width = x - 154
                    with m.at(sign * (154 + width / 2)):
                        wall(m, width, height, 4, 3, fanlight=True)
                    post(m, sign * 144, 0, 0, height, 13)
                m.box(WOOD, 0, 0, height - 56, 314, 23, 56, hit=True)
                m.box(DRY, 0, -0.5, -16, 320, 5, 16, hit=True)
                m.box(WOOD, 0, 0, height - 92, 308, 16, 12)
                lattice(m, 0, height - 80, 288, 24, 1, y=0)
                for s in (-1, 1):
                    m.box(WOOD, s * 158, -14, height - 134, 8, 28, 8)
                    m.beam(WOOD, (s * 158, -4, height - 160), (s * 158, -22, height - 134), 6, 6)
                    framed_lantern(m, s * 158, -22, height - 170, 20, 30, WOOD)

    # Front Veranda Gallery at Z = 400 (Y = -326..-200) with upturned Song intermediate eave!
    for j in (-5, -3, -1, 1, 3, 5):
        u = x * j * 0.17
        m.turned(STONE, u, -300, 0, [(20, 0), (20, 12), (16, 18), (16, 32)], 12)
        post(m, u, -300, 30, pitch - 44, 13)
        bracket(m, u, -300, pitch - 17, 3)
        m.beam(WOOD, (u, -300, pitch - 68), (u, -246, pitch - 18), 8, 9)
    boards(m, -x, x, -326, -203, pitch)
    teahouse_rail(m, 0, -317, pitch, x * 2 - 20, WOOD)
    m.box(WOOD, 0, -323, pitch - 22, x * 2 - 14, 14, 20)
    for u in range(-int(x) + 60, int(x) - 59, 96):
        m.box(WOOD, u, -308, pitch - 28, 10, 42, 10)
    # Intermediate upturned eave canopy along front veranda fascia (Y = -336..-416, Z = 362..398)
    m.box(WOOD, 0, -333, pitch - 12, x * 2 - 16, 6, 12)
    _wh_sloped_roof_plane(m, -(x - 16), x - 16, -336.0, -418.0, pitch - 2.0, pitch - 36.0, n_ribs=34, kick_z=18.0, rafter_step=2)

    # Eave cornice brackets under main roof (front -Y = -205; rear +Y strictly <= 908 cm!)
    for j in range(-4, 5):
        u = x * j * 0.22
        bracket(m, u, -205.0, z_eave_main + 6, 3)
        m.box("tenon", u, -215.0, z_eave_main - 20, 36, 4, 15)
        # Flush stepped rear cornice corbels strictly inside Y <= 906 cm (clear of BLD_D2_038/039!)
        m.box(WOOD, u, 896.0, z_eave_main - 14, 24, 18, 20)
        m.box(WOOD, u, 899.0, z_eave_main - 2, 32, 16, 12)
    # Upper cornice hanging eave lanterns on front -Y facade
    m.box(WOOD, 0, -214, z_eave_main - 12, x * 2 - 12, 14, 16)
    for s in (-1, 1):
        lx = s * (x - 200)
        m.box(WOOD, lx, -250, z_eave_main - 18, 4, 4, 44)
        framed_lantern(m, lx, -250, z_eave_main - 52, 24, 32, WOOD, inset_core=True)

    # Attic deck closing main hall ceiling cleanly (DRY slot)
    m.box(DRY, 0, (y - 200) / 2, z_eave_main, x * 2, y + 200, 22, hit=True)

    # --- 4. Main Hall Roof (Lower +Y Eave Stepped Back to local Y <= 908 cm!) ---
    # Ridge runs along X at Y = 330 cm, Z = 1140 cm; X spans [-1175, +1175] cm exact!
    # Front slope (-Y): Y = 330 -> -290 (Z: 1140 -> 855)
    # Rear slope (+Y): Y = 330 -> +904 (plus 4.4 barrel rib -> max Y = 908.4 <= 910 cm -> >= +12.1 cm clear of BLD_D2_038/039!)
    y_main_ridge = 330.0
    z_main_ridge = 1140.0
    z_main_eave = 858.0
    x_roof_half = 1170.5

    # True triangular gable tympanum walls closing east & west ends cleanly (zero poking corners!)
    for s in (-1, 1):
        gx = s * (x - 8.0)
        g_in = gx - s * 9.0
        g_out = gx + s * 9.0
        # Triangular tympanum tucked strictly beneath the sloped roof soffit (Y in [-220..880], Z in [852..1124])
        z_bot = z_eave_main + 12.0
        z_top = z_main_ridge - 16.0
        # 6-vertex triangular prism (g_in face + g_out face)
        tri_in = [(g_in, -220.0, z_bot), (g_in, 880.0, z_bot), (g_in, y_main_ridge, z_top)]
        tri_out = [(g_out, -220.0, z_bot), (g_out, 880.0, z_bot), (g_out, y_main_ridge, z_top)]
        pts_g = tri_in + tri_out if s > 0 else tri_out + tri_in
        faces_g = [(2, 1, 0), (3, 4, 5), (0, 1, 4, 3), (1, 2, 5, 4), (2, 0, 3, 5)]
        m.solid(LIME, pts_g, faces_g)
        # Exposed timber gable truss king-post, collar beam & verge boards
        m.box(WOOD, gx + s * 8, y_main_ridge, z_bot, 10, 1080, 18)
        m.box(WOOD, gx + s * 8, y_main_ridge, z_bot + 126, 10, 560, 14)
        m.box(WOOD, gx + s * 8, y_main_ridge, z_bot, 16, 22, z_top - z_bot)
        m.beam(WOOD, (gx + s * 10, -280, z_main_eave), (gx + s * 10, y_main_ridge, z_main_ridge), 16, 20)
        m.beam(WOOD, (gx + s * 10, 896, z_main_eave), (gx + s * 10, y_main_ridge, z_main_ridge), 16, 20)

    # Main roof collision plates (strictly inside Y <= 905)
    m.box(WOOD, 0, (y_main_ridge - 270) / 2, z_eave_main + 24, x * 2 + 40, y_main_ridge + 270, 20, hit=True)
    m.box(WOOD, 0, (y_main_ridge + 895) / 2, z_eave_main + 24, x * 2 + 40, 895 - y_main_ridge, 20, hit=True)

    # Concave upturned barrel-tile slopes hitting exact X = +-1175.0 cm and rear Y <= 908.5 cm!
    _wh_sloped_roof_plane(
        m, -x_roof_half, x_roof_half, y_main_ridge, -290.0, z_main_ridge, z_main_eave, n_ribs=44, kick_z=28.0, rafter_step=2
    )
    _wh_sloped_roof_plane(
        m, -x_roof_half, x_roof_half, y_main_ridge, 903.5, z_main_ridge, z_main_eave, n_ribs=44, kick_z=24.0, rafter_step=2
    )
    # Main roof ridge spine & upturned chiwen end-caps
    m.box(TILE, 0, y_main_ridge, z_main_ridge - 6, x_roof_half * 2 - 4, 24, 20)
    for s in (-1, 1):
        m.box(TILE, s * (x_roof_half - 18), y_main_ridge, z_main_ridge + 12, 26, 22, 34)

    # --- 5. Upper Clerestory Monitor & Projecting +Y Canal Hoist Gantry (Z >= 1020..1300, +Y -> 975 cm!) ---
    # Strictly above local Z >= 1020 cm (world Z >= 1280 cm, +13 cm clear above BLD_D2_039's 1267 cm ridge!).
    # Projects cleanly to local +Y = 975.0 cm (matching catalog Y span 1950 cm) & peaks at Z = 1300.0 cm!
    # Centered over the eastern HoistArea bay (X = 520) with a balanced clerestory monitor spanning X in [-620, +780].
    mx0, mx1 = -620.0, 780.0
    mcx = (mx0 + mx1) / 2.0
    mw = mx1 - mx0
    z_mon_base = 1022.0
    z_mon_eave = 1178.0
    z_mon_peak = 1296.0  # ridge spine cap hits exact Z = 1300.0 cm!

    # Monitor timber-framed clerestory walls (strictly Y in [160..840] below roof, Z in [1022..1178])
    m.box(WOOD, mcx, 500.0, z_mon_base, mw, 660.0, 18.0, hit=True)
    for sy in (176.0, 824.0):
        with m.at(mcx, sy, z_mon_base + 16, PI if sy > 500 else 0):
            # Clerestory posts & luminous oiled-paper lattice transoms
            n_bays = 7
            bw = mw / n_bays
            for k in range(n_bays + 1):
                px = -mw / 2 + k * bw
                m.box(WOOD, px, 0, 0, 14, 18, 144)
            for k in range(n_bays):
                bx = -mw / 2 + (k + 0.5) * bw
                m.box(LIME, bx, 0, 0, bw - 14, 14, 42)
                lattice(m, bx, 42, bw - 18, 86, 1, y=0)
                m.box(WOOD, bx, 0, 128, bw - 14, 18, 16)
    for sx in (mx0 + 10, mx1 - 10):
        m.box(LIME, sx, 500.0, z_mon_base + 16, 16, 640.0, 144.0)
        m.box(WOOD, sx, 500.0, z_mon_base + 144, 22, 660.0, 16.0)
        # Carved monitor gable bargeboards & diagonal truss struts (strictly <= 1296 cm < 1300 peak)
        m.beam(WOOD, (sx, 140.0, z_mon_eave), (sx, 500.0, z_mon_peak - 10.0), 14.0, 16.0)
        m.beam(WOOD, (sx, 860.0, z_mon_eave), (sx, 500.0, z_mon_peak - 10.0), 14.0, 16.0)
        m.box(WOOD, sx, 500.0, z_mon_base + 148, 16, 18, 124.0)

    # Upper monitor concave upturned barrel-tile roof (peaking cleanly at Z = 1300.0 cm!)
    _wh_sloped_roof_plane(
        m, mx0 - 48, mx1 + 48, 500.0, 118.0, z_mon_peak - 10.0, z_mon_eave, n_ribs=26, kick_z=14.0, rafter_step=2
    )
    _wh_sloped_roof_plane(
        m, mx0 - 48, mx1 + 48, 500.0, 882.0, z_mon_peak - 10.0, z_mon_eave, n_ribs=26, kick_z=14.0, rafter_step=2
    )
    # Monitor ridge spine & sculpted roof finials hitting exact Z = 1300.0 cm
    m.box(TILE, mcx, 500.0, z_mon_peak - 12.0, mw + 92, 22, 16.0)
    for s in (-1, 1):
        m.box(TILE, mcx + s * (mw / 2 + 32), 500.0, z_mon_peak - 24.0, 22, 20, 24.0)

    # Projecting +Y Canal Hoist Gantry & Cantilevered Pulley Cathead Beam (aligned over X = 520 HoistArea!)
    # Every single vertex of this gantry sits strictly at local Z >= 1020.0 cm (world Z >= 1280 cm > 1267 cm ridge)
    # and reaches exact local +Y = 975.0 cm overlooking North Canal and LNK_D2_WarehouseWaterStair!
    hx = 520.0
    # Heavy cantilevered timber cathead hoist beam (X = 520, Y = 500..975, Z = 1138..1170)
    m.box(WOOD, hx, 737.5, 1138.0, 28.0, 475.0, 32.0, hit=True)
    # Twin flanking cantilevered gantry outriggers (X = 520 +- 118, Y = 640..966, Z = 1126..1152)
    for s in (-1, 1):
        ox = hx + s * 118.0
        m.box(WOOD, ox, 803.0, 1126.0, 20.0, 326.0, 26.0)
        # Diagonal knee struts anchored cleanly at Z = 1026 >= 1015 cm!
        m.beam(WOOD, (ox, 824.0, 1026.0), (ox, 956.0, 1136.0), 14.0, 16.0)
        m.beam(WOOD, (hx + s * 14, 824.0, 1030.0), (hx + s * 14, 962.0, 1144.0), 12.0, 14.0)
    # Transverse gantry head tie-beam, sculpted gable collar beam & forged iron pulley yoke at Y = 958 cm
    m.box(WOOD, hx, 954.0, 1120.0, 268.0, 22.0, 22.0)
    m.box(WOOD, hx, 958.0, 1172.0, 316.0, 18.0, 16.0)
    m.box(WOOD, hx, 966.0, 1110.0, 36.0, 18.0, 16.0)
    # Turned wooden-and-iron exterior canal hoist sheave wheel at Y = 942, Z = 1094 (radius 30 -> bottom Z = 1064 > 1015!)
    m.turned(WOOD, hx, 942.0, 1094.0, [(28, -10), (30, -7), (24, 0), (30, 7), (28, 10)], 16, True)
    m.turned(STONE, hx, 942.0, 1094.0, [(10, -14), (10, 14)], 12, True)
    # Short hanging hoist tackle stub & hook (bottom Z = 1024 > 1015 cm!)
    m.box(WOOD, hx, 942.0, 1030.0, 6.0, 6.0, 64.0)
    m.box(STONE, hx, 942.0, 1022.0, 14.0, 10.0, 14.0)
    # Upturned Song barrel-tile hoist gantry gable hood projecting to local +Y = 975.0 cm (Z = 1174..1286)
    m.box(TILE, hx, 886.0, 1272.0, 24.0, 178.0, 14.0)
    for s in (-1, 1):
        # Twin pitched hood cheeks sloping laterally from X = hx to X = hx +- 168 (Y in [800..975])
        n_h = 8
        for k in range(n_h):
            t0 = k / n_h
            t1 = (k + 1) / n_h
            ya = 800.0 + 175.0 * t0
            yb = 800.0 + 175.0 * t1
            xa = hx + s * 168.0
            lift0 = 10.0 * (t0 ** 3)
            lift1 = 10.0 * (t1 ** 3)
            p_r0 = (hx, ya, 1272.0 + lift0 * 0.4)
            p_r1 = (hx, yb, 1272.0 + lift1 * 0.4)
            p_e0 = (xa, ya, 1178.0 + lift0)
            p_e1 = (xa, yb, 1178.0 + lift1)
            top = [p_r0, p_e0, p_e1, p_r1] if s > 0 else [p_e0, p_r0, p_r1, p_e1]
            m.solid(TILE, [(u, v, h - 6.0) for u, v, h in top] + top)
            if k % 2 == 0:
                _wh_barrel(m, (p_r0[0], p_r0[1], p_r0[2] + 2), (p_e0[0], p_e0[1], p_e0[2] + 2), 3.8)
                m.beam(WOOD, (hx, ya, 1262.0), (xa - s * 8, ya, 1168.0 + lift0), 6.0, 7.0)
    # Final ridge tip hitting exact Y = 975.0 cm and monitor peak hitting exact Z = 1300.0 cm
    m.box(TILE, hx, 968.0, 1274.0, 16.0, 14.0, 26.0)


def _build_canal_warehouse_int(m: Any, layout: Dict[str, Any]) -> None:
    """Sculpted SM_Landmark_CanalWarehouse_Int (ART-025).

    Target: 35k-85k sculpted interior tris (<= 95k cap), replacing 23k skeleton.
    4 crafted interior halls:
    1) LoadingPlatform (Y = -890..-200): covered loading veranda, cargo skids, dual-face Door_02 portal
    2) StorageBays (Y = -200..890, Z = 0..400): octagonal stone-shoed columns, coffered ceiling, 5 deep bonded cargo racks, Song grand stair
    3) HoistArea (X in [295..702], Y in [38..568], Z = 0..760): double-height king-post timber trusses, spoked windlass drum, mid-hoist suspended tea crate in rope bridle, pendant lanterns
    4) UpperStore (Z = 400..760): railed Song loft balustrades, roof tie-beams & purlins, stacked loft silk/tea bales, archive tally shelves
    """
    from build_shuangjin_kits import (
        DRY,
        LIME,
        PI,
        STONE,
        bracket,
        lattice,
        portal,
        wall,
    )
    from build_shuangjin_landmarks import (
        BAMBOO,
        CLOTH,
        PAPER,
        framed_lantern,
        freight,
        teahouse_boards,
        teahouse_grand_stair,
        teahouse_post,
        teahouse_rail,
    )

    _ = layout
    x = 1090.0
    y = 890.0
    pitch = 400.0
    top = 760.0
    void = 295.0
    gap = 702.0
    start = 38.0
    end = y - 232.0  # 658.0
    stop = end - 90.0  # 568.0
    stair_x = -(x - 158.0)  # -932.0 (hand = -1)
    far = (x - 158.0) - 125.0  # 807.0

    # --- 1. Continuous Ground Bed, Thresholds & Tight-Jointed Floorboards ---
    m.box(STONE, 0, 0, -29, 2 * x, 2 * y, 14, hit=True)
    m.box(STONE, 0, -200, -39, 201, 43, 34, hit=True)
    m.box(STONE, 0, -y + 14, -39, 340, 28, 39, hit=True)
    for s in (-1, 1):
        m.box(STONE, s * (x - 14), 0, -40, 28, 2 * y, 11)
        m.box(STONE, s * (x + 160) / 2, -y + 4, -15, x - 160, 8, 15)
        m.box(DRY, s * (x + 87.5) / 2, -200, -15, x - 87.5, 36, 15)
    # LoadingPlatform courtyard dressed stone paving
    m.box(STONE, 0, (-y - 210) / 2, -15, 2 * x, y - 226, 15, hit=True)
    # Main warehouse hall tight-jointed floorboards (<= 0.4 cm seam)
    teahouse_boards(m, -x + 4, x - 4, -182, y - 4, 0, 15)

    # Sealed >= 24 cm continuous perimeter stone plinths & dark-timber baseboards (zero light leaks!)
    for s in (-1, 1):
        m.box(STONE, s * (x - 12), 0, -38, 20, 2 * y - 12, 64)
        m.box(DRY, s * (x - 20), 0, 24, 6, 2 * y - 20, 10)
    m.box(STONE, 0, y - 12, -38, 2 * x - 12, 20, 64)
    m.box(DRY, 0, y - 20, 24, 2 * x - 20, 6, 10)
    for s in (-1, 1):
        seg_w = x - 166
        m.box(STONE, s * (166 + seg_w / 2), -y + 12, -38, seg_w, 22, 64)
        m.box(DRY, s * (166 + seg_w / 2), -y + 21, 24, seg_w - 4, 6, 10)

    # --- 2. Sculpted Dual-Face Door_02 Inner Portal (Y = -200, SlidingLattice clear!) ---
    with m.at(0, -200):
        portal(m, 87.5, 251, pitch - 16, True)
        for side in (-1, 1):
            m.box(DRY, 0, side * 26, 250, 210, 10, 12)
            m.box(DRY, 0, side * 26, 356, 210, 10, 12)
            m.box(PAPER, 0, side * 20.5, 263, 172, 1.6, 92)
            lattice(m, 0, 262, 168, 94, 1, y=side * 24)
            for s in (-1, 1):
                m.box(DRY, s * 98, side * 26, 0, 14, 12, pitch - 16)
                m.box(DRY, s * 184, side * 29.5, 0, 162, 9, 24)
                m.box(DRY, s * 184, side * 30, 88, 162, 9, 10)
                m.box(DRY, s * 184, side * 30, 250, 162, 9, 10)
                m.box(DRY, s * 184, side * 30, 356, 162, 9, 12)
                # Paired open-cage wall sconces flanking Door_02 (strictly outside slide pocket |y|<=16!)
                m.box(DRY, s * 124, side * 38, 226, 10, 28, 9)
                m.beam(DRY, (s * 124, side * 26, 200), (s * 124, side * 48, 226), 7, 7)
                framed_lantern(m, s * 124, side * 48, 196, 19, 26, DRY, PAPER, inset_core=True)
        # Carved Bonded Warehouse inner signboard plaque on LoadingPlatform (-Y) face
        m.box(DRY, 0, -30, 290, 124, 6, 40)
        m.box(DRY, 0, -32.5, 293, 112, 2.5, 34)
        m.box("key", 0, -34, 297, 98, 2.0, 26)
        for s in (-1, 1):
            for side in (-1, 1):
                m.box(LIME, s * 184, side * 21, -16, 162, 14, pitch, hit=True)
                for level in (8, 92, 251):
                    m.box(DRY, s * 184, side * 25, level, 162, 16, 11)
            m.box(DRY, s * 275, 0, -18, 20, 52, pitch + 4, hit=True)
            length = (x - 2) - 284
            with m.at(s * (284 + length / 2), 0):
                wall(m, length, pitch - 16, max(1, round(length / 305)), 2, False, sill=108, fanlight=True)
        m.box(DRY, 0, 0, pitch - 16, 2 * (x - 2), 51, 16, hit=True)

    # --- 3. UpperStore Gallery Decks, Grand Stair, Columns & Balustrades (Z = 400) ---
    gx, gy = x - 3.0, y - 3.0
    teahouse_boards(m, -gx, gx, -198, start, pitch)
    teahouse_boards(m, -gx, gx, end, gy, pitch)
    # West side deck (clear of stair at X = -932, far = 807)
    teahouse_boards(m, -far, -void, start, end, pitch)
    # East side deck framing the double-height HoistArea open well (X in [295..702], Y in [38..568])
    teahouse_boards(m, void, gx, stop, end, pitch)
    teahouse_boards(m, gap, gx, start, stop, pitch)
    # Central bridge spanning between west & east wings (Y in [38..658], X in [-295..295])
    teahouse_boards(m, -void, void, start, end, pitch)

    # Song dark-timber balustrades framing the HoistArea open well (Z = 400)
    for ux in (void - 6, gap + 6):
        with m.at(ux, (start + stop) / 2, pitch, PI / 2):
            teahouse_rail(m, 0, 0, 0, stop - start, DRY, accent=True)
    for vy in (start - 6, stop + 6):
        teahouse_rail(m, (gap + void) / 2, vy, pitch, gap - void, DRY, accent=True)

    # Heavy octagonal stone-shoed warehouse columns (ground floor & upper loft)
    for s in (-1, 1):
        for v in (start + 22, end - 22):
            teahouse_post(m, s * (void + 19), v, 0, pitch - 16, 15, DRY, shoe=True)
            bracket(m, s * (void + 19), v, pitch - 15, 3)
            if s < 0:
                teahouse_post(m, s * (void + 19), v, pitch, top - pitch - 24, 13, DRY, shoe=False)
                bracket(m, s * (void + 19), v, top - 24, 2)
    # Dedicated double-height HoistArea structural well posts (X = 272, 736 at Y = 112, 489)
    for vy in (112.0, 489.0):
        for ux in (272.0, 736.0):
            teahouse_post(m, ux, vy, pitch, top - pitch - 28, 15, DRY, shoe=False)
            bracket(m, ux, vy, top - 30, 3)

    # Grand Song timber warehouse staircase ascending west wing (X = -932, Y = 38..658, Z = 0..400, <= 18 cm rise, width 220)
    with m.at(stair_x, start, 0, PI / 2):
        teahouse_grand_stair(m, end - start, pitch, 220)
    with m.at(-(far - 8), (start + end) / 2, pitch, PI / 2):
        teahouse_rail(m, 0, 0, 0, end - start, DRY, accent=True)

    # Side gallery wall-plate tie timbers at top = 760
    for s in (-1, 1):
        m.box(DRY, s * (x - 20), 20, top - 18, 27, 372, 18, hit=True)

    # --- 4. Coffered StorageBays Ceiling (Z = 360..400) & UpperStore Roof Framing (Z = 720..760) ---
    # Ground-floor transverse girders (strictly >= 354 cm headroom!)
    for vy in (-130.0, -44.0, 38.0):
        m.beam(DRY, (-gx + 8, vy, pitch - 25.0), (gx - 8, vy, pitch - 25.0), 18, 18)
    for vy in (240.0, 440.0):
        m.beam(DRY, (-far + 8, vy, pitch - 25.0), (void - 4, vy, pitch - 25.0), 18, 18)
        m.beam(DRY, (gap + 4, vy, pitch - 25.0), (gx - 8, vy, pitch - 25.0), 18, 18)
    for vy in (636.0, 780.0):
        m.beam(DRY, (-far + 8, vy, pitch - 25.0), (gx - 8, vy, pitch - 25.0), 18, 18)
    # Longitudinal joists mortised into girders below Z = 384
    for ux in (-640, -440, -180, 0, 180, 440, 640, 860):
        for y0, y1 in ((-192, -138), (-122, -52), (-36, 30)):
            m.beam(DRY, (ux, y0, pitch - 20.5), (ux, y1, pitch - 20.5), 10, 10)
    for ux in (-640, -440, -180, 0, 180):
        for y0, y1 in ((46, 232), (248, 432), (448, 628)):
            m.beam(DRY, (ux, y0, pitch - 20.5), (ux, y1, pitch - 20.5), 10, 10)
    for ux in (-640, -440, -180, 0, 180, 440, 640, 860):
        for y0, y1 in ((644, 772), (788, 882)):
            m.beam(DRY, (ux, y0, pitch - 20.5), (ux, y1, pitch - 20.5), 10, 10)

    # Moulded HoistArea open-well rim fascia & corbelled joist tails (Z = 376..398)
    wcx, wcy = (gap + void) / 2.0, (start + stop) / 2.0
    ww, wd = gap - void, stop - start
    for vy in (start - 4, stop + 4):
        m.box(DRY, wcx, vy, pitch - 24, ww + 24, 22, 22)
    for ux in (void - 4, gap + 4):
        m.box(DRY, ux, wcy, pitch - 24, 22, wd + 24, 22)
        for vy in range(int(start + 40), int(stop - 20), 76):
            m.box(DRY, ux, vy, pitch - 32, 32, 10, 10)

    # UpperStore heavy transverse roof tie-beams & longitudinal purlins (Z = 720..758, >= 320 cm headroom!)
    for vy in (-80.0, 112.0, 300.0, 489.0, 690.0):
        m.beam(DRY, (-gx + 8, vy, 736.0), (gx - 8, vy, 736.0), 24, 26)
        if vy in (112.0, 489.0):
            # Heavy king-post scissor truss framing the double-height HoistArea!
            m.box(DRY, 0, vy, 718, 2 * gx - 16, 28, 36, hit=True)
            for ux in (272.0, 736.0):
                dir_x = 152.0 if ux < 500.0 else -152.0
                m.beam(DRY, (ux, vy, 568.0), (ux + dir_x, vy, 728.0), 18, 20)
                m.box("stock", ux, vy, 716.0, 34, 34, 22)
            # Central forged iron collar & truss king-post strut at X = 520
            m.box("stock", 520.0, vy, 715.0, 30, 34, 40)
    for ux in (-860, -600, -340, -80, 180, 520, 840):
        for y0, y1 in ((-192, -92), (-68, 98), (126, 288), (312, 475), (503, 678), (702, 882)):
            m.beam(DRY, (ux, y0, 750.0), (ux, y1, 750.0), 11, 12)

    # --- 5. HoistArea Centerpiece: Overhead Trolley Beam, Windlass Drum & Mid-Hoist Tea Crate ---
    with m.at(520.0, 260.0):
        # Heavy timber hoist carriage beam spanning between Y = 112 & Y = 489 trusses (local Y = -148..+229)
        m.box(DRY, 0, 40, 682, 42, 435, 38, hit=True)
        for vy_b in (-148.0, 229.0):
            # Diagonal scissor braces tying trolley carriage cleanly into the heavy cross trusses
            sgn_y = 1.0 if vy_b < 0 else -1.0
            m.beam(DRY, (0, vy_b, 622.0), (0, vy_b + sgn_y * 74.0, 688.0), 14.0, 16.0)
        for s in (-1, 1):
            m.box("stock", s * 24, 40, 680, 5, 420, 40)
            m.box("stock", s * 24, 0, 562, 9, 24, 128)
            m.box("lotus", s * 24, -14, 626, 12, 4, 16)
        # Coiled hemp shock-buffer landing mat on HoistArea floorboards directly beneath suspended tea crate (Z = 0..6.5)
        m.turned(BAMBOO, 0, 0, 0.0, [(62, 0), (64, 3.2), (61, 6.4)], 20)
        m.turned(DRY, 0, 0, 0.0, [(44, 0), (44, 4.0)], 16)
        # Turned bronze-rimmed spoked hoist sheave & hardwood rope drum (Z = 577)
        m.turned("stock", 0, 0, 577, [(46, -16), (48, -12), (40, 0), (48, 12), (46, 16)], 24, True)
        m.turned(DRY, 0, -16, 577, [(32, 0), (31, 7)], 24, True)
        m.turned("stock", 0, -23, 577, [(13, 0), (11, 8)], 18, True)
        # 6 radial timber spokes inside hoist sheave
        for k in range(6):
            a = k * PI / 3
            m.beam(DRY, (0, -17, 577), (36 * math.cos(a), -17, 577 + 36 * math.sin(a)), 4, 5)
        # Dual braided hemp hoist ropes descending cleanly to suspended tea crate (Z = 107..577)
        for sx in (-39, 39):
            m.box(BAMBOO, sx, 0, 119, 5.5, 5.5, 458)
            # Rope guide knots & iron shackle collar at spreader bar (Z = 254)
            m.turned("stock", sx, 0, 248, [(7, 0), (7, 12)], 10)
        # Iron-strapped timber spreader bar at Z = 250
        m.box(DRY, 0, 0, 248, 96, 12, 12)
        m.box("stock", 0, 0, 247, 22, 15, 14)
        # Suspended mid-hoist banded tea crate on slatted timber cargo pallet & 4-point rope sling!
        m.box(DRY, 0, 0, 107, 148, 106, 12, hit=True)
        for sx in (-56, 0, 56):
            m.box(DRY, sx, 0, 99, 12, 102, 8)
        m.box(BAMBOO, 0, 0, 119, 82, 86, 84, hit=True)
        m.box(CLOTH, 0, 0, 203, 72, 76, 10)
        for side in (-1, 1):
            m.box(DRY, side * 24, 0, 118.5, 6, 90, 86)
            m.box("stock", side * 42, 0, 160, 4, 88, 6)
            m.beam(BAMBOO, (side * 68, -42, 116), (side * 39, 0, 254), 4.5, 4.5)
            m.beam(BAMBOO, (side * 68, 42, 116), (side * 39, 0, 254), 4.5, 4.5)
        # Stenciled bonded customs shipping docket & vermilion seal on -Y face of mid-hoist crate
        m.box(PAPER, 0, -44.5, 142, 24, 2.5, 34)
        m.box("lacquer", 0, -46.0, 164, 16, 2.0, 6)
        m.hull(0, 0, 99, 148, 106, 155)
        m.hull(0, 0, 254, 86, 14, 340)

    # Double-height pendant lanterns illuminating HoistArea & StorageBays (unobstructed C9 hoist sightline!)
    for vy in (112.0, 489.0):
        m.box(DRY, 520.0, vy, 608.0, 4.5, 4.5, 108.0)
        framed_lantern(m, 520.0, vy, 572.0, 26.0, 36.0, DRY, PAPER, inset_core=True)
    for sx, sy in ((-200.0, 38.0), (150.0, -44.0)):
        m.box(DRY, sx, sy, 326.0, 4.0, 4.0, 38.0)
        framed_lantern(m, sx, sy, 294.0, 22.0, 32.0, DRY, PAPER, inset_core=True)
    for sx in (-200.0, 200.0):
        # UpperStore loft lanterns hanging from Z = 736 tie-beams (310 cm headroom above Z = 400!)
        m.box(DRY, sx, 112.0, 694.0, 4.0, 4.0, 36.0)
        framed_lantern(m, sx, 112.0, 662.0, 22.0, 32.0, DRY, PAPER, inset_core=True)

    # --- 6. StorageBays Deep Bonded Cargo Racking (Y = 633..865) & UpperStore Bales (Z = 400) ---
    for idx_r, rx in enumerate((-477, -223, 321, 577, 833)):
        # UpperStore stacked bamboo bales along rear wall (Z = 400)
        freight(m, rx, 788, pitch, 2 + (rx % 3 == 0))
        # Ground-floor 3-tier heavy timber bonded cargo rack
        for u in (-96, 96):
            teahouse_post(m, rx + u, 633, 0, 378, 9.5, DRY, shoe=True)
            m.beam(DRY, (rx + u, 633, 318), (rx + u * 0.45, 633, 370), 7, 8)
        for tier_i, sz in enumerate((43, 162, 281)):
            m.box(DRY, rx, 633, sz, 208, 114, 11, hit=True)
            m.box(BAMBOO, rx, 574, sz + 1, 134, 6, 14)
            for j in (-1, 1):
                cx = rx + j * 45
                if (idx_r + tier_i + (j > 0)) % 3 == 0:
                    # Turned stoneware spice amphorae & lidded lacquer tea caddies on rack shelf
                    for k_jar in (-22, 22):
                        m.turned("lotus", cx + k_jar, 622, sz + 11, [(12, 0), (17, 16), (18, 32), (11, 46), (13, 52)], 16)
                        m.turned("lacquer", cx + k_jar, 622, sz + 63, [(10, 0), (11, 4), (4, 9)], 12)
                else:
                    # Banded bamboo tea bale with forged bronze corner clips & customs docket
                    m.box(BAMBOO, cx, 631, sz + 11, 78, 92, 64)
                    for offset in (-24, 24):
                        m.box(DRY, cx + offset, 631, sz + 11, 5, 96, 66)
                    m.box("stock", cx, 631, sz + 42, 81, 94, 4)
                    m.box(PAPER, cx, 583.5, sz + 34, 16, 2, 22)
                    m.box("lacquer", cx, 582.5, sz + 48, 14, 2, 5)

    # Floor-bolted Song Capstan Hand-Winch & Rope Rigging Frame east of HoistArea (X = 875, Y = 260, clear of clearBox!)
    with m.at(875.0, 260.0, 0.0):
        # Twin heavy timber A-frame trestles on dressed stone plinth shoes
        for sy in (-68.0, 68.0):
            m.box(STONE, 0, sy, 0, 74, 26, 18, hit=True)
            m.box(DRY, 0, sy, 18, 22, 20, 108, hit=True)
            for sx in (-1, 1):
                m.beam(DRY, (sx * 30, sy, 18), (sx * 8, sy, 114), 10, 12)
            m.box("stock", 0, sy, 98, 26, 24, 12)
        # Horizontal ribbed timber windlass drum + 16 rope coils + forged iron ratchet wheel & 4 capstan levers
        m.turned(DRY, 0, 68, 98, [(15, 0), (15, 136)], 18, True)
        for i_c in range(-7, 8):
            m.turned(BAMBOO, 0, i_c * 7.2, 98, [(18.5, -2.8), (19.5, 0), (18.5, 2.8)], 14, True)
        m.turned("stock", 0, -56, 98, [(24, 0), (24, 6)], 20, True)
        for k_bar in range(4):
            ang = k_bar * PI / 2 + 0.35
            m.beam(DRY, (0, -64, 98), (58 * math.cos(ang), -64, 98 + 58 * math.sin(ang)), 6.5, 6.5)
        # Spare coiled hawser stack & iron tackle block beside capstan
        for k_coil in range(4):
            m.turned(BAMBOO, 64, -36, k_coil * 6.5, [(24, 0), (26, 3.2), (24, 6.4)], 18)
        m.hull(0, 0, 0, 118, 162, 152)

    # Interior Perimeter Wall Timber Pilasters, Dado Wainscot Rails & Framed Plaster Bays (Floor 0 & Floor 1)
    for s in (-1, 1):
        wx_side = s * (x - 24.0)
        for vy in (-100, 80, 260, 440, 620, 800):
            # Vertical timber wall pilasters rising Floor 0 + Floor 1 (zero overlap with clearBox!)
            m.box(DRY, wx_side, vy, 24, 14, 16, 356)
            m.box(DRY, wx_side, vy, pitch, 14, 16, 336)
            m.box("tenon", wx_side - s * 7.5, vy, 342, 3, 18, 16)
            m.box("tenon", wx_side - s * 7.5, vy, 704, 3, 18, 16)
        # Horizontal moulded dado & frieze rails along east & west walls
        for rz in (94, 264, 356, pitch + 92, pitch + 260):
            m.box(DRY, wx_side, 345, rz, 10, 1060, 9)

    # UpperStore Loft Bonded Manifest Archive Presses along NW loft wall (X = -860..-560, Y = 740, Z = 400)
    for idx_p, px in enumerate((-820, -610)):
        m.box(DRY, px, 770, pitch, 196, 56, 14, hit=True)
        m.box(DRY, px, 788, pitch + 14, 190, 24, 212, hit=True)
        for sx in (-92, 0, 92):
            m.box(DRY, px + sx, 760, pitch + 14, 10, 44, 212)
        m.box(DRY, px, 768, pitch + 226, 206, 62, 10, hit=True)
        for tier, sz in enumerate((pitch + 14, pitch + 66, pitch + 118, pitch + 170)):
            m.box(DRY, px, 760, sz, 188, 40, 7)
            if tier == 0:
                for side in (-1, 1):
                    m.box(DRY, px + side * 46, 748, sz + 7, 82, 20, 36)
                    m.box("stock", px + side * 46, 737, sz + 24, 16, 3, 6)
            elif tier == 1:
                for side in (-1, 1):
                    for k_f in range(3):
                        m.box(PAPER, px + side * 46 - 20 + k_f * 20, 756, sz + 7, 17, 30, 26 + (k_f + idx_p) % 3 * 5)
                        m.box(CLOTH, px + side * 46 - 20 + k_f * 20, 740, sz + 15, 18, 2.5, 7)
            elif tier == 2:
                for side in (-1, 1):
                    for col in range(3):
                        m.turned(BAMBOO, px + side * 46 - 22 + col * 22, 772, sz + 13, [(6, 0), (6, 30)], 10, True)
                        m.turned("stock", px + side * 46 - 22 + col * 22, 743, sz + 13, [(6.5, 0), (6.5, 2.5)], 10, True)
            else:
                for side in (-1, 1):
                    m.box("lacquer" if side < 0 else CLOTH, px + side * 46, 756, sz + 7, 68, 30, 34)
                    m.box(PAPER, px + side * 46, 740, sz + 16, 12, 2, 14)

    # Chalked warehouse weight-tally noticeboard mounted on solid east StorageBays wall (X = 1070, Y = 340)
    wx = x - 20.0
    m.box(DRY, wx, 340.0, 144.0, 8, 116, 108)
    m.box(DRY, wx - 4, 340.0, 248.0, 12, 126, 8)
    m.box(DRY, wx - 4, 340.0, 140.0, 12, 126, 8)
    m.box(PAPER, wx - 4.5, 340.0, 156.0, 2.5, 96, 84)
    m.box("key", wx - 5.2, 340.0, 232.0, 2.2, 100, 12)
    for dy_r in (-24, 0, 24):
        m.box(DRY, wx - 5.8, 340.0 + dy_r, 160.0, 1.4, 2.2, 68)

    # --- 7. LoadingPlatform Courtyard Veranda Lanterns, Amphorae & Flanking Bonded Cargo Skids ---
    # Strictly outside LoadingPlatform clearBox [-350..350, -830..-450] -> X = +-740, Y = -560 & -740!
    for sign in (-1, 1):
        m.box(DRY, sign * 374, -286, 326, 4, 4, 38)
        framed_lantern(m, sign * 374, -286, 294, 22, 32, DRY, PAPER, inset_core=True)
        # Turned stoneware lamp-oil & brine amphorae clustered beside veranda piers
        for j_amp, (dx_a, dy_a, sc_a) in enumerate(((-86, -155, 1.0), (-42, -172, 0.85), (14, -162, 0.92))):
            ax = sign * (740 + dx_a)
            ay = -560 + dy_a
            m.turned("lotus" if j_amp == 1 else STONE, ax, ay, 0,
                     [(14 * sc_a, 0), (21 * sc_a, 18 * sc_a), (22 * sc_a, 38 * sc_a), (13 * sc_a, 54 * sc_a), (16 * sc_a, 62 * sc_a)], 18)
            m.turned(DRY, ax, ay, 62 * sc_a, [(13 * sc_a, 0), (14 * sc_a, 5 * sc_a), (5 * sc_a, 9 * sc_a)], 14)
        with m.at(sign * 740, -560, 0):
            for sx in (-74, 0, 74):
                m.box(DRY, sx, 0, 0, 14, 96, 12, hit=True)
            m.box(DRY, 0, 0, 12, 174, 100, 6, hit=True)
            m.box(BAMBOO, -40, -6, 18, 66, 66, 54)
            m.box(BAMBOO, 40, 4, 18, 66, 66, 48)
            m.box(CLOTH, -40, -6, 72.5, 58, 58, 22)
            for ux in (-60, -20):
                m.box(DRY, ux, -6, 17.5, 4, 67.5, 55)
            for ux in (20, 60):
                m.box(DRY, ux, 4, 17.5, 4, 67.5, 49)
            m.box(PAPER, -40, -40, 38, 15, 2, 22)
            m.box(PAPER, 40, -30, 36, 15, 2, 22)
            m.box("lacquer", -40, -41.2, 52, 14, 1.5, 5)
            m.hull(0, 0, 0, 174, 100, 95)


# ---------------------------------------------------------------------------
# Sculpted Connective Builders: Paifang_02, MarketArcade_02, CivicFocal_08
# ---------------------------------------------------------------------------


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
    rib_step: float = 28.0,
) -> None:
    """Budget-conscious Song concave upturned clay-tile roof for PortMesh (<= 65k cap!)."""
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


def _build_paifang_02(m: Any) -> None:
    """Sculpted Warehouse Freight Gatehouse Paifang (SM_Conn_Paifang_02 / CONN_D2_002, 061).

    Exact catalog bounds: X in [-132.5, 132.5], Y in [-520, 520], Z in [0, 810].
    Headroom clear: 100% open below Z = 420 cm for |Y| < 100 cm.
    Triangle target: <= 65k Nanite tris; all 4 catalog slots used cleanly.
    """
    from build_shuangjin_connectives import LIME, PLAIN, SCROLL, SIDES, WOOD, bracket, column, series

    d, w, h = m.row["spanCm"]  # 265, 1040, 810
    clear = m.row["headroomClearCm"]  # 420
    inner = w / 2.0 - 161.0  # 359.0
    outer = w / 2.0 - 42.0   # 478.0

    def course(mat: Any, center: Tuple[float, float, float], size: Tuple[float, float, float], bevel: float, solid: bool = False) -> None:
        thick, span, high = size
        if solid:
            m.block(center, size)
        with m.frame(center, 90):
            m.box(mat, (0, 0, 0), (span, thick, high), bevel)

    # 1. Four timber-and-stone freight gate piers on stepped limestone runners & drum buttresses
    for side in SIDES:
        for y_pos, r, top in ((inner, 22.0, 622.0), (outer, 16.0, 540.0)):
            yy = side * y_pos
            column(m, 0, yy, r, top, False)
            # Stone relief collars at clear lintel & pier capital
            for zc in (clear + 26.0, top - 22.0):
                m.box(SCROLL, (0, yy, zc), (2 * r + 8, 2 * r + 8, 18), 1.2)
            # Stepped dressed stone runner hitting exact X = +-132.5 (d = 265)
            m.box(PLAIN, (0, yy, 10), (d, 2 * r + 12, 20), 2.0, solid=True)
            for s in SIDES:
                x = s * r * 2.15
                m.box(PLAIN, (x, yy, 47), (2 * r + 3, 2 * r, 58), 2.6, solid=True)
                m.beam(PLAIN, (x, yy, 65), (0, yy, 137), 2 * r - 3)
                m.tube(SCROLL, [(x, yy + q * (r + 3), 70) for q in SIDES], r * 1.08, 16)
        # Side-bay lintels, lime-plaster spandrels & carved cloud-scroll friezes (between inner & outer piers)
        ym = side * (inner + outer) / 2.0
        span_s = outer - inner
        for z in (clear + 34.0, 526.0):
            course(WOOD, (0, ym, z), (38, span_s + 58, 24), 1.5, solid=True)
            for face in SIDES:
                course(SCROLL, (face * 20.5, ym, z), (3, span_s + 42, 16), 0.5)
        course(LIME, (0, ym, (clear + 46.0 + 514.0) / 2.0), (18, span_s - 22, 514.0 - clear - 46.0), 0.8, solid=True)
        for face in SIDES:
            course(SCROLL, (face * 10.5, ym, (clear + 46.0 + 514.0) / 2.0), (3, span_s - 34, 42), 0.5)
        # Stepped dougong & upturned concave side wing roofs (hits Y = +-520 cleanly!)
        for u in (-26.0, 26.0):
            bracket(m, 0, ym + u, 538.0, 0.74)
        _conn_roof_compact(m, span_s + 76.0, 208.0, 584.0, 686.0, across=True, offset=ym, hip=0.14, rib_step=24.0)

        # Projecting timber lantern hanger arms on BOTH street faces of inner piers (strictly |Y| = 359 > 100!)
        for face in SIDES:
            m.box(WOOD, (face * 56, side * inner, 386), (112, 12, 12), 1.0)
            m.beam(WOOD, (face * 20, side * inner, 334), (face * 74, side * inner, 383), 8.5)
            m.box(SCROLL, (face * 24, side * inner, 382), (10, 28, 28), 1.0)
            m.tube(WOOD, [(face * 98, side * inner, z) for z in (380, 372, 368)], (3, 2, 3), 8)
            m.box(WOOD, (face * 98, side * inner, 366), (40, 10, 5), 0.5)

    # 2. Central Freight Gatehouse Architrave (span = 2*inner = 718 cm, 100% clear below Z = 420 cm!)
    span_c = inner * 2.0
    course(WOOD, (0, 0, 472), (46, span_c + 68, 28), 1.6, solid=True)
    course(WOOD, (0, 0, 608), (50, span_c + 74, 28), 1.6, solid=True)
    for face in SIDES:
        course(SCROLL, (face * 24.5, 0, 472), (3, span_c + 50, 18), 0.5)
        course(SCROLL, (face * 26.5, 0, 608), (3, span_c + 56, 18), 0.5)
    # Stepped carved knee-brackets at inner corners (strictly |Y| >= 220 > 100!)
    for side in SIDES:
        for j, ln in enumerate((122.0, 90.0, 58.0, 30.0)):
            course(WOOD, (0, side * (inner - ln / 2.0), 448.0 - j * 10.0), (32, ln, 11), 1.2)
    # Framed central Bonded Freight signboard plaque + carved timber border + relief inscription bars
    course(WOOD, (0, 0, 540), (32, 244, 114), 1.5, solid=True)
    for face in SIDES:
        course(SCROLL, (face * 17.5, 0, 540), (3.5, 218, 86), 0.6)
        course(PLAIN, (face * 19.5, 0, 540), (2.5, 188, 62), 0.5)
        # Dark-timber inner signboard molding rails & 4 carved vertical inscription relief bars
        for dz_m in (-28.0, 28.0):
            course(WOOD, (face * 21.0, 0, 540 + dz_m), (3.2, 192, 6.0), 0.4)
        for dy_m in (-92.0, 92.0):
            m.box(WOOD, (face * 21.0, dy_m, 540), (3.2, 6.0, 62.0), 0.4)
        for dy_r in (-56.0, -19.0, 19.0, 56.0):
            m.box(WOOD, (face * 21.2, dy_r, 540), (2.2, 16.0, 36.0), 0.35)
    for side in SIDES:
        for k in range(3):
            yc = side * (158.0 + k * 68.0)
            m.box(WOOD, (0, yc + side * 34.0, 540), (20, 10, 108), 0.9, solid=True)
            for s1 in SIDES:
                for s2 in SIDES:
                    m.beam(WOOD, (0, yc + s1 * 26.0, 540), (0, yc, 540 + s2 * 46.0), (10, 8))
            m.box(SCROLL, (0, yc, 540), (16, 20, 20), 1.0)

    # 3. Grand central Song dougong frieze & concave upturned clay-tile crown roof (peak = 810.0 exact!)
    for u in series(-inner + 42.0, inner - 42.0, 5):
        bracket(m, 0, u, 622.0, 0.84)
    m.box(WOOD, (0, 0, 672), (42, span_c + 30, 22), 1.2, solid=True)
    m.box(LIME, (0, 0, 646), (18, span_c - 30, 40), 0.8)
    _conn_roof_compact(m, span_c + 124.0, d - 12.0, 682.0, h - 2.2, across=True, offset=0.0, hip=0.14, rib_step=28.0)
    # Ensure exact Y = +-520.0 bound on outer wing base plinths (without colliding inner walkway)
    for side in SIDES:
        m.box(PLAIN, (0, side * 511.0, 9), (112, 18, 18), 1.5, solid=True)
    m.eye = ((-820, 45, 175), (0, 0, h * 0.43))
    m.inside = ((-205, 0, 175), (0, 45, clear + 125))


def _build_market_arcade_02(m: Any) -> None:
    """Sculpted Cross-Canal Mouth Spice Loggia (SM_Conn_MarketArcade_02 / CONN_D2_020, 062).

    Exact catalog bounds: X in [-420, 420], Y in [-260, 260], Z in [0, 504].
    Headroom clear: 100% open below Z = 360 cm for |Y| < 100 cm (deck strictly Z <= 4.2 cm).
    Triangle target: <= 65k Nanite tris; all 4 catalog slots used cleanly.
    """
    from build_shuangjin_connectives import BED, LIME, PLAIN, SCROLL, SIDES, WOOD, bracket, column, quay_rail, series

    w, d, _ = m.row["spanCm"]  # 840, 520, 504
    h = m.row["boundsCm"][5]   # 504
    eave = 426.0
    posts = (-338.0, -112.7, 112.7, 338.0)
    y_col = 193.0

    # 1. Quarter-sawn oak-plank center promenade threshold (strictly Z <= 4.0 cm < 5 cm lint rule!)
    m.box(WOOD, (0, 0, 1.0), (732, 316, 2.0))
    for j in range(15):
        m.box(WOOD, (0, (j - 7) * 20.5, 2.9), (728, 19.6, 1.8), 0.25)
    for side in SIDES:
        m.box(WOOD, (side * 369, 0, 2.0), (10, 318, 4.0), 0.45)

    # 2. Dressed limestone plinth curbs, octagonal column shoes, tapered columns & dougong brackets
    for s in SIDES:
        y = s * y_col
        # Continuous ashlar flank plinth (strictly |Y| >= 165 > 100!)
        m.box(BED, (0, y, 7.0), (744, 56, 14), 1.2, solid=True)
        for j in range(-4, 5):
            span = 744.0 / 9.0
            m.box(PLAIN, (span * j, y, 16.0), (span - 0.15, 58, 5.0), 0.45)
        m.block((0, y, 16.0), (744, 58, 6.0))
        for px in posts:
            with m.frame((0, 0, 18.0), 0):
                column(m, px, y, 14.0, eave - 66.0)
            bracket(m, px, y, eave - 54.0, 0.80)
            # Curved ear-brackets along the longitudinal arcade plane (strictly |Y| = 193!)
            for hand in SIDES:
                if abs(px + hand * 60.0) > 350.0:
                    continue
                m.beam(WOOD, (px + hand * 10, y, eave - 102.0), (px + hand * 68, y, eave - 58.0), (9.0, 10.0))
        # Longitudinal tie beams & splined Song diamond-lattice transoms (Z >= 364 > 360!)
        for z in (eave - 56.0, eave - 20.0):
            quay_rail(m, (0, y, z), (788, 17, 16), 1.2)
        for a, b in zip(posts, posts[1:]):
            mid = (a + b) / 2.0
            for j in range(-4, 5):
                u = mid + j * 22.0
                m.box(WOOD, (u, y, eave - 38.0), (4.5, 6.5, 24.0))
            for j in range(-2, 3):
                u = mid + j * 42.0
                for hand in SIDES:
                    m.beam(WOOD, (u, y + s * 3.5, eave - 28.0), (u + hand * 16, y + s * 3.5, eave - 38.0), 3.0)
                    m.beam(WOOD, (u, y + s * 3.5, eave - 48.0), (u + hand * 16, y + s * 3.5, eave - 38.0), 3.0)

        # Hanging lantern hanger brackets on inner soffit of outer bays (strictly |Y| = 160 > 100, Z >= 340!)
        for lx in (-225.0, 225.0):
            m.box(WOOD, (lx, s * 160.0, 344.0), (62, 14, 10), 0.7)
            for u in (lx - 24, lx + 24):
                m.box(WOOD, (u, s * 178.0, 354.0), (7, 48, 10), 0.6)
                m.beam(WOOD, (u, s * 184.0, 318.0), (u, s * 160.0, 342.0), 5.5)

    # 3. Built-in Stone-Footed Spice-Display Counter & Merchant Bench (strictly outer flank bays, |Y| >= 158!)
    # North flank (+Y = +193): twin built-in spice-sample tables in outer bays (X = +-225), center bay open!
    for cx in (-225.0, 225.0):
        # Spice display counter (top at Z = 94.0 cm, footprint X in [cx-80..cx+80], Y in [158..228])
        for ex in (-66.0, 66.0):
            m.box(PLAIN, (cx + ex, y_col, 32.0), (16, 48, 30), 1.1, solid=True)
            m.box(WOOD, (cx + ex, y_col, 66.0), (12, 44, 42), 0.8, solid=True)
        quay_rail(m, (cx, y_col, 50.0), (144, 38, 6.0), 0.7)
        quay_rail(m, (cx, y_col, 90.0), (164, 68, 8.0), 1.0)
        m.block((cx, y_col, 47.0), (164, 68, 94.0))
        # Carved scroll front apron on walkway-facing side
        m.box(SCROLL, (cx, y_col - 30.0, 78.0), (132, 4.0, 12.0), 0.4)
        # Opposite flank (-Y = -193): stone-footed timber merchant rest bench in west bay (east bay open for access!)
        if cx < 0:
            for ex in (-66.0, 66.0):
                m.box(PLAIN, (cx + ex, -y_col, 31.0), (16, 38, 28), 1.1, solid=True)
                m.box(SCROLL, (cx + ex, -y_col, 46.0), (20, 42, 6), 0.8)
            quay_rail(m, (cx, -y_col, 52.0), (164, 42, 7.0), 0.9)
            quay_rail(m, (cx, -y_col, 34.0), (136, 9, 9.0), 0.8)
            m.block((cx, -y_col, 28.0), (164, 44, 56.0))

    # 4. Canted Split-Wood Sun-Shades along outer bays (strictly |Y| in [198..244], Z in [284..356]!)
    for s in SIDES:
        for bx in (-225.0, 225.0):
            y_base = s * 195.0
            y_tip = s * 242.0
            drop = 286.0 if s > 0 else 296.0
            m.box(WOOD, (bx, y_base, 354.0), (192, 14, 12), 0.9)
            for hs in SIDES:
                u = bx + hs * 70.0
                m.beam(WOOD, (u, y_base, 350.0), (u, y_tip, drop), 5.5)
                m.beam(WOOD, (u, y_base, 310.0), (u, s * 228.0, drop + 12.0), 4.5)
            steps = 8
            for j in range(steps):
                t = (j + 0.5) / steps
                m.box(WOOD, (bx, y_base + (y_tip - y_base) * t, 348.0 - (348.0 - drop) * t), (182, 2.5, 5.5))
            m.tube(WOOD, [(bx - 94, y_tip, drop), (bx + 94, y_tip, drop)], 3.8, 8)

    # 5. Transverse Tie-Beams, Framed Lime-Plaster Gable Spandrels & Upturned Hipped Barrel-Tile Roof
    for px in posts:
        m.box(WOOD, (px, 0, eave - 44.0), (22, 434, 19), 1.2)
        for sign in SIDES:
            m.beam(WOOD, (px, 0, h - 46.0), (px, sign * 150.0, eave - 28.0), 11.0)
    for side in SIDES:
        gx = side * 350.0
        m.box(LIME, (gx, 0, eave - 12.0), (10, 316, 28), 0.7)
        for vy in (-124, -62, 0, 62, 124):
            m.box(WOOD, (gx, vy, eave - 12.0), (14, 6, 30), 0.5)
        m.box(WOOD, (gx, 0, eave + 4.0), (15, 336, 8), 0.7)
        # Framed Song Spice-Loggia gable signboard plaque & tie-beam valance strictly above 360 cm headroom
        m.box(WOOD, (gx + side * 6.0, 0, 384.0), (8, 184, 28), 0.8)
        m.box(SCROLL, (gx + side * 10.5, 0, 384.0), (3, 158, 18), 0.4)
        m.box(WOOD, (gx, 0, 368.0), (14, 344, 6), 0.5)

    _conn_roof_compact(m, w - 1.0, d - 1.5, eave, h - 2.2, hip=0.08, rib_step=24.0)
    m.eye = ((-710, -167, 175), (40, 0, 228))
    m.inside = ((-316, 0, 175), (172, 114, 352))


def _build_civic_focal_08(m: Any) -> None:
    """Sculpted Song Radial-Stone Courtyard Well with Timber Windlass & Stave Bucket (SM_Conn_CivicFocal_08).

    Exact catalog bounds: X in [-87.5, 87.5], Y in [-87.5, 87.5], Z in [0, 129].
    Slots: ConnectiveStoneClamp, TimberWrap, JoineryClamp.
    Triangle target: 8k-22k tris (<= 25k Part 3 cap).
    """
    from build_shuangjin_connectives import BED, BRASS, PLAIN, SCROLL, SIDES, WOOD, series

    w, d, h = m.row["spanCm"]  # 175, 175, 129

    # 1. Broad Dressed Limestone Apron Plinth with chamfered radial curb slabs (exact +-87.5 cm!)
    # Base slab hitting exact +-87.5 on X and Y (Z = 0..8 cm)
    m.box(BED, (0, 0, 4.0), (w, d, 8.0), 1.4, solid=True)
    # 8 radial dressed stone apron coping stones framing a shallow runoff channel (Z = 8..13 cm)
    for i in range(8):
        a0 = (i + 0.02) * math.tau / 8.0
        a1 = (i + 0.98) * math.tau / 8.0
        r_in, r_out = 72.0, 86.0
        ring_lo = [(r * math.cos(t), r * math.sin(t), 8.0) for r, t in ((r_in, a0), (r_out, a0), (r_out, a1), (r_in, a1))]
        ring_hi = [(r * math.cos(t), r * math.sin(t), 12.5) for r, t in ((r_in + 1, a0), (r_out - 1, a0), (r_out - 1, a1), (r_in + 1, a1))]
        m.loft([ring_lo, ring_hi], PLAIN)

    # 2. Four Staggered Radial-Stone Ashlar Well-Head Courses (16 beveled voussoirs/course, Z = 10..76 cm)
    r_inner = 48.0
    r_outer = 74.0
    course_specs = (
        (10.0, 26.5, PLAIN, 0.0),
        (26.7, 43.2, PLAIN, 0.5),
        (43.4, 59.9, PLAIN, 0.0),
        (60.1, 76.0, SCROLL, 0.5),
    )
    for c_idx, (z0, z1, mat, phase) in enumerate(course_specs):
        for i in range(16):
            a0 = (i + phase + 0.03) * math.tau / 16.0
            a1 = (i + phase + 0.97) * math.tau / 16.0
            ro = r_outer + (2.0 if c_idx == 3 else 0.0)
            ri = r_inner - (1.0 if c_idx == 3 else 0.0)
            # 3-ring chamfered radial block (bottom bevel -> body -> top bevel)
            rings = [
                [(r * math.cos(t), r * math.sin(t), z0) for r, t in ((ri + 0.8, a0), (ro - 0.8, a0), (ro - 0.8, a1), (ri + 0.8, a1))],
                [(r * math.cos(t), r * math.sin(t), z0 + 1.2) for r, t in ((ri, a0), (ro, a0), (ro, a1), (ri, a1))],
                [(r * math.cos(t), r * math.sin(t), z1 - 1.2) for r, t in ((ri, a0), (ro, a0), (ro, a1), (ri, a1))],
                [(r * math.cos(t), r * math.sin(t), z1) for r, t in ((ri + 1.0, a0), (ro - 1.0, a0), (ro - 1.0, a1), (ri + 1.0, a1))],
            ]
            m.loft(rings, mat)
            if c_idx == 0 and i % 2 == 0:
                mid = (a0 + a1) / 2.0
                m.block((61.0 * math.cos(mid), 61.0 * math.sin(mid), 42.0), (26, 26, 68))

    # Recessed dark stone water-shaft lining inside the well curb (Z = 8..44 cm, no floating hole)
    m.tube(BED, [(0, 0, 8.0), (0, 0, 26.0)], (47.5, 47.5), 24, cap=BED)

    # 3. Twin Stepped Timber Windlass Stanchions on Widened Dressed Stone Shoes + Bronze Collar Straps
    sx_post = 77.5  # outer face at 77.5 + 8.5 = 86.0 <= 87.5 cm!
    z_axle = 104.0
    for s in SIDES:
        px = s * sx_post
        # Widened dressed stone post shoe seated cleanly on apron (Z = 8..28 cm, houses knee braces!)
        m.box(PLAIN, (px, 0, 18.0), (20, 38, 20), 1.3, solid=True)
        m.box(SCROLL, (px, 0, 29.0), (19, 34, 5), 0.6)
        # Heavy chamfered timber upright rising to Z = 123 cm
        m.box(WOOD, (px, 0, 76.0), (15, 20, 94), 1.1, solid=True)
        # Mortised side knee braces seated cleanly inside widened stone shoe (Y = +-16)
        for sy in SIDES:
            m.beam(WOOD, (px, sy * 15.0, 26.0), (px, sy * 8.0, 58.0), 7.0)
        # Forged bronze tie-straps & axle journal bearing collar
        for zb in (36.0, 82.0, z_axle):
            m.box(BRASS, (px, 0, zb), (16.4, 21.4, 3.8), 0.35)
        # Decorative corbel cap under cross-tie
        m.box(WOOD, (px, 0, 121.0), (19, 28, 7), 0.8)

    # Top chamfered timber windlass tie-bar & weather ridge peaking at exact Z = 129.0 cm!
    m.box(WOOD, (0, 0, 125.0), (168, 16, 6.0), 0.7, solid=True)
    m.box(WOOD, (0, 0, 128.0), (172, 10, 2.0), 0.35)
    m.box(BRASS, (0, 0, 125.5), (18, 17.5, 7.0), 0.4)

    # 4. Turned Hardwood Windlass Drum, Wound Hemp Rope Coils, Forged Bronze Crank & Hanging Stave Water Bucket
    m.tube(WOOD, [(s * (sx_post + 4), 0, z_axle) for s in SIDES], 5.6, 14)
    # Turned ribbed timber drum (X in [-44..+44], radius 11.5 cm)
    m.tube(WOOD, [(-46, 0, z_axle), (-42, 0, z_axle), (42, 0, z_axle), (46, 0, z_axle)], (13.0, 11.2, 11.2, 13.0), 20)
    for sx in (-44, 44):
        m.tube(BRASS, [(sx - 1.5, 0, z_axle), (sx + 1.5, 0, z_axle)], 13.4, 20)
    # 12 wound hemp rope coils seated snugly around windlass drum
    for i in range(-6, 6):
        rx = i * 4.6 + 2.3
        m.tube(WOOD, [(rx - 1.6, 0, z_axle), (rx + 1.6, 0, z_axle)], 12.6, 16)
    # Hanging draw-rope descending from drum to forged bronze bucket bail hook (Z = 104 -> 84 cm)
    m.tube(WOOD, [(0, -12.0, z_axle), (0, -12.0, 84.0)], 1.7, 8)
    m.tube(BRASS, [(0, -12.0, 85.0), (0, -12.0, 80.0)], (2.6, 1.8), 10)
    # Forged bronze S-crank handle on +X post (strictly inside X <= 87.5, Y <= 44!)
    cx = sx_post + 5.5  # 83.0
    m.tube(BRASS, [(cx, 0, z_axle), (cx, 32, z_axle)], 3.2, 10)
    m.tube(BRASS, [(cx, 32, z_axle), (cx, 32, z_axle - 16)], 2.8, 10)
    m.tube(WOOD, [(cx - 4, 32, z_axle - 16), (cx + 4, 32, z_axle - 16)], 3.8, 10)

    # 5. Stave-Built Wooden Water Bucket with Dual Bronze Hoops Suspended Cleanly Above Well Opening (Z = 52..82, r <= 14 < 47!)
    bx, by, bz = 0.0, -12.0, 52.0
    m.tube(WOOD, [(bx, by, bz), (bx, by, bz + 2.5)], 11.2, 16)
    for i in range(12):
        a = i * math.tau / 12.0
        ca, sa = math.cos(a), math.sin(a)
        m.beam(WOOD, (bx + ca * 11.0, by + sa * 11.0, bz), (bx + ca * 13.2, by + sa * 13.2, bz + 22.0), (5.2, 2.2))
    for hz, hr in ((bz + 5.5, 12.2), (bz + 16.5, 13.4)):
        m.tube(BRASS, [(bx, by, hz - 1.1), (bx, by, hz + 1.1)], hr, 18)
    bail = [(bx + 13.4 * math.cos(t), by, bz + 22.0 + 9.0 * math.sin(t)) for t in series(0, math.pi, 10)]
    m.tube(BRASS, bail, 1.1, 6)

    m.eye = ((w * 0.41, -d / 2 - 265, 175), (0, 0, h * 0.54))
    m.inside = ((-135, 162, 175), (0, 0, h * 0.58))


# ---------------------------------------------------------------------------
# Wave 2 Required Plugin Entry Points
# ---------------------------------------------------------------------------


def build_meshes(ctx: Dict[str, Any]) -> bool:
    """Build SubZone_B owned landmark & connective FBXs; return True when handled."""
    stem = ctx["stem"]
    m = ctx["mesh"]
    layout = ctx["layout"]
    if stem == "SM_Landmark_CanalWarehouse_Ext":
        _build_canal_warehouse_ext(m, layout)
        return True
    if stem == "SM_Landmark_CanalWarehouse_Int":
        _build_canal_warehouse_int(m, layout)
        return True
    if stem == "SM_Conn_Paifang_02":
        _build_paifang_02(m)
        return True
    if stem == "SM_Conn_MarketArcade_02":
        _build_market_arcade_02(m)
        return True
    if stem == "SM_Conn_CivicFocal_08":
        _build_civic_focal_08(m)
        return True
    return False


# ---------------------------------------------------------------------------
# SubZone_B Explicit Non-Modulo Interiors (58 Rooms: 4 Warehouse + 54 Modular)
# ---------------------------------------------------------------------------

# Explicit 3-layer recipes for LM_CanalWarehouse's 4 halls (local space anchor cm).
_WAREHOUSE_HALLS: Dict[str, List[Tuple[Any, ...]]] = {
    "LM_CanalWarehouse_Sp_LoadingPlatform": [
        ("F31", -255, 65, 90, "clerk"),
        ("F32", -165, 51, -90),
        ("F27", 264, 47, 90, "freight"),
        ("D31", 154, 24, 0),
        ("D37", 158, 76, 0),
        ("D25", 160, 122, 0),
    ],
    "LM_CanalWarehouse_Sp_StorageBays": [
        ("F28", -441, 77, 90),
        ("F34", 418, -56, -90),
        ("F27", -214, 194, 90, "freight"),
        ("F29", 198, 190, -90, "stores"),
        ("D31", 368, 72, 0),
        ("D25", 410, 85, 0),
        ("D37", 463, 76, 0),
    ],
    "LM_CanalWarehouse_Sp_HoistArea": [
        ("F28", 170, 65, -90),
        ("F35", -161, 85, 90, "stock"),
        ("D37", 147, -57, 0),
        ("D31", 186, -74, 0),
    ],
    "LM_CanalWarehouse_Sp_UpperStore": [
        ("F34", -422, -26, 90),
        ("F28", 419, -164, -90),
        ("F27", 206, 160, 90, "freight"),
        ("F31", -249, 11, 90, "clerk"),
        ("F32", -153, 39, -90),
        ("D37", 335, -192, 0),
        ("D31", 318, -142, 0),
    ],
}

# Explicit per-building trade profiles for all 29 SubZone_B modular buildings (BLD_D2_023..045, 082..087).
# Fields: (shelf_style, service_key, work_code, tool_code, cup_code, sample_code,
#          upper_table_style, upper_seat_style, upper_cab_style, upper_work_code, upper_use_code, upper_wear_code)
_SUBZONE_B_PROFILES: Dict[str, Tuple[Any, ...]] = {
    "BLD_D2_023": (2, "votive", "M1", "D28", "C1", "M1", 5, 4, 2, "M2", "C17", "W3"),
    "BLD_D2_024": (1, "votive", "M3", "D28", "C9", "M5", 4, 3, 5, "M4", "C18", "W4"),
    "BLD_D2_025": (5, "robes", "P1", "D2", "C17", "M9", 0, 1, 5, "P2", "C19", "W6"),
    "BLD_D2_026": (7, "votive", "M5", "D28", "C25", "M13", 2, 1, 7, "M6", "C20", "W7"),
    "BLD_D2_027": (2, "stores", "C2", "D14", "C1", "M2", 3, 2, 1, "C3", "C21", "W8"),
    "BLD_D2_028": (1, "hospitality", "E3", "D8", "C9", "M6", 2, 1, 2, "E4", "C22", "W9"),
    "BLD_D2_029": (7, "hospitality", "E7", "D8", "C17", "M10", 5, 4, 7, "E8", "C23", "W10"),
    "BLD_D2_030": (2, "votive", "M7", "D28", "C25", "M14", 4, 3, 2, "M8", "C24", "W11"),
    "BLD_D2_031": (1, "hospitality", "E11", "D8", "C1", "M15", 0, 1, 4, "E12", "C25", "W12"),
    "BLD_D2_032": (7, "votive", "M9", "D28", "C9", "M16", 3, 2, 1, "M10", "C26", "W14"),
    "BLD_D2_033": (2, "hospitality", "E17", "D8", "C17", "M3", 2, 1, 2, "E19", "C27", "W16"),
    "BLD_D2_034": (1, "stores", "C4", "D14", "C25", "M4", 2, 1, 1, "C5", "C28", "W17"),
    "BLD_D2_035": (7, "hospitality", "E20", "D8", "C1", "M7", 5, 4, 7, "E2", "C29", "W18"),
    "BLD_D2_036": (5, "robes", "P3", "D2", "C9", "M8", 0, 1, 5, "P4", "C30", "W19"),
    "BLD_D2_037": (2, "votive", "M11", "D28", "C17", "M11", 4, 3, 2, "M12", "C31", "W20"),
    "BLD_D2_038": (1, "stores", "C6", "D14", "C25", "M12", 3, 2, 4, "C7", "C32", "W21"),
    "BLD_D2_039": (7, "hospitality", "E4", "D8", "C1", "M1", 5, 4, 4, "E6", "C18", "W22"),
    "BLD_D2_040": (2, "stores", "C8", "D14", "C9", "M5", 0, 1, 1, "C10", "C19", "W23"),
    "BLD_D2_041": (1, "hospitality", "E8", "D8", "C17", "M9", 2, 1, 2, "E10", "C20", "W24"),
    "BLD_D2_042": (7, "votive", "M13", "D28", "C25", "M13", 4, 3, 7, "M14", "C21", "W25"),
    "BLD_D2_043": (2, "hospitality", "E12", "D8", "C1", "M2", 5, 4, 4, "E14", "C22", "W26"),
    "BLD_D2_044": (1, "stores", "C11", "D14", "C9", "M6", 3, 2, 1, "C12", "C23", "W27"),
    "BLD_D2_045": (5, "robes", "P5", "D2", "C17", "M10", 0, 1, 5, "P6", "C24", "W28"),
    # 6 new additive SubZone_B buildings (BLD_D2_082..087)
    "BLD_D2_082": (4, "stores", "E1", "D37", "C1", "M14", 4, 3, 4, "B7", "C25", "W29"),
    "BLD_D2_083": (4, "scrolls", "B6", "D29", "C9", "M15", 3, 2, 6, "B9", "C26", "W30"),
    "BLD_D2_084": (7, "hospitality", "E13", "D8", "C17", "M16", 5, 4, 7, "E15", "C27", "W31"),
    "BLD_D2_085": (5, "robes", "P7", "D2", "C25", "M3", 0, 1, 5, "P8", "C28", "W32"),
    "BLD_D2_086": (4, "votive", "M15", "D28", "C1", "M7", 4, 3, 4, "M16", "C29", "W3"),
    "BLD_D2_087": (5, "votive", "M16", "D28", "C9", "M11", 2, 1, 5, "M1", "C30", "W4"),
}


def _make_warehouse_hall_recipe(space_id: str, entries: List[Tuple[Any, ...]]):
    def _build(space: Dict[str, Any], lot: Dict[str, Any], catalog: Dict[str, Any]) -> List[Dict[str, Any]]:
        import build_shuangjin_interiors as bi

        _ = (space, lot, catalog)
        objects: List[Dict[str, Any]] = []
        for idx, entry in enumerate(entries):
            code, x, y, yaw, *svc = entry
            layer = {"F": "Primary", "D": "Functional", "T": "Incidental"}[code[0]]
            parent = bi.item(f"Bay{idx}", bi.model(code), (x, y, 0), yaw, layer)
            objects.append(parent)
            if svc:
                parent["topCm"] = bi.sj.OBJECTS["Furniture"][1][(int(code[1:]) - 1) % 6][2]
                for j, (part, u, v) in enumerate(bi.SERVICE[svc[0]]):
                    key = "Tools" if part == "D43" and not any(o["id"] == "Tools" for o in objects) else f"Set{idx}_{j}"
                    part_layer = "Functional" if part.startswith("D") else "Incidental"
                    objects.append(bi.on_top(parent, key, bi.model(part), (u, v), part_layer))
        return objects

    return _build


def _make_modular_room_recipe(profile: Tuple[Any, ...], bld_index: int):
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
            y = front + 31 + (bld_index % 5)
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
            # Closed ground-floor or upper-floor SubZone_B room: distinct 3-layer trade composition
            tbl_style = up_tbl if floor > 0 else (up_tbl + 1) % 7
            if tbl_style == 2:
                tbl_style = 4
            seat_style = up_seat if floor > 0 else (up_seat + 1) % 6
            cab_style = up_cab if floor > 0 else shelf_style
            table_obj = bi.primary(tbl_style, 0, (-188, -110 if floor == 0 else 80), 0)
            table_obj["id"] = "F0"
            seat_obj = bi.primary(seat_style, 1, (-188, -210 if floor == 0 else -20), 0)
            seat_obj["id"] = "F1"
            cab_obj = bi.primary(cab_style, 3, (190, 140) if floor == 0 else (-190, -200), 180)
            cab_obj["id"] = "F3"
            stock_obj = bi.item("Stock", bi.model("D31" if floor == 0 else "D37"), (190, -160 if floor == 0 else 150, 0), 0, "Functional")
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
                # Third-floor archive/ancestral accent screen
                scr = bi.primary(3, 5, (190, 20), 90)
                scr["id"] = "F5"
                result.append(scr)
            wear_obj = bi.item("Contact", bi.model(up_wear), (-188, 170, 0), 0, "Incidental")
            result.append(wear_obj)

        plan_dict = {"items": result, "id": space["id"]}
        berths = bi.fit_bay(plan_dict, space, lot, [], catalog, bld_index * 37 + floor * 13 + 7)
        parents = {obj["id"]: obj for obj in result}
        fitted: List[Dict[str, Any]] = []
        for obj in result:
            parent = parents.get(obj["supportId"], obj)
            px, py, yaw = berths[parent["id"]]
            local = bi.sj.local_cm(obj["offsetCm"], parent["offsetCm"], parent["yawDeg"])
            pos = bi.sj.transform_cm(local, (px, py, 0), yaw)
            fitted.append(dict(obj, offsetCm=list(map(round, pos)), yawDeg=yaw + obj["yawDeg"] - parent["yawDeg"]))
        if space["id"] == "BLD_D2_085_Sp_01":
            # Floor-relative to the reseated silk house. The pair of
            # sample folds stays inside the court, away from the entry.
            rail = bi.primary(5, 4, (376, 92), -90)
            rail["id"] = "SashRail"
            fitted.extend((
                rail,
                bi.on_top(rail, "Indigo", bi.model("T2"), (-19, 0), "Functional"),
                bi.on_top(rail, "Invoice", bi.model("B4"), (34, -6)),
            ))
        return fitted

    return _build


# ---------------------------------------------------------------------------
# SubZone_B Explicit Non-Modulo Stalls & Outdoor Scenes
# ---------------------------------------------------------------------------

_SUBZONE_B_STALLS: Dict[str, Any] = {
    "STL_D2_107": {
        "recipe": "WarehouseGrainMeasure S20 G32 G14",
        "pitch": (1069, -9092, 0),
        "back_stock": "G41",
    },
    "STL_D2_002": {
        "recipe": "CinnamonQuills S2 G2",
        "place_settings": {("STL_D2_002", "S2"): (("G49", -56, -12, -8), ("G51", 4, 10, 5), ("C4", 56, -14, 14), ("O5", 52, 20, -11))},
    },
    "STL_D2_006": {
        "recipe": "StarAniseSieves S6 G6",
        "place_settings": {("STL_D2_006", "S6"): (("G52", -52, 8, 6), ("G53", 12, -16, -9), ("H4", 58, 14, 18), ("C9", 54, -18, -5))},
    },
    "STL_D2_010": {
        "recipe": "RawSilkSwatches S10 G10",
        "place_settings": {("STL_D2_010", "S10"): (("T5", -54, -4, -7), ("T8", 10, 12, 9), ("I7", 58, -12, 12), ("O8", 54, 18, -6))},
    },
    "STL_D2_014": {
        "recipe": "CanalTeaCaddies S14 G14",
        "place_settings": {("STL_D2_014", "S14"): (("G4", -54, 10, 4), ("C4", -2, -16, -12), ("C1", 28, -14, 8), ("G11", 58, 6, -5))},
    },
    "STL_D2_018": {
        "recipe": "CeladonBowls S18 G18",
        "place_settings": {("STL_D2_018", "S18"): (("C3", -56, -8, -10), ("C8", -6, 14, 7), ("C17", 24, -12, 15), ("G13", 56, 8, -4))},
    },
    "STL_D2_022": {
        "recipe": "PressedTeaBricks S22 G22",
        "place_settings": {("STL_D2_022", "S22"): (("G25", -54, 12, 6), ("G49", 8, -10, -8), ("O9", 56, 14, 11), ("C5", 56, -18, -14))},
    },
    "STL_D2_026": {
        "recipe": "DriedPepperTrays S26 G26",
        "place_settings": {("STL_D2_026", "S26"): (("G54", -52, -8, 5), ("G53", 10, 14, -7), ("H5", 58, -12, 16), ("M2", 52, 16, -9))},
    },
    "STL_D2_030": {
        "recipe": "BrocadeTrims S30 G30",
        "place_settings": {("STL_D2_030", "S30"): (("T12", -54, 8, -6), ("T5", 8, -10, 11), ("I8", 58, 12, -8), ("C6", 54, -18, 4))},
    },
    "STL_D2_034": {
        "recipe": "ApothecaryRoots S34 G34",
        "place_settings": {("STL_D2_034", "S34"): (("G55", -54, -10, 8), ("H1", -6, 16, -12), ("H4", 18, 14, 6), ("G11", 56, -6, -9))},
    },
    "STL_D2_038": {
        "recipe": "GingerJarStand S2 G38",
        "place_settings": {("STL_D2_038", "S2"): (("G15", -56, 8, -5), ("G4", 4, -12, 9), ("C8", 56, 14, -14), ("O4", 54, -18, 7))},
    },
    "STL_D2_042": {
        "recipe": "OolongTasting S6 G42",
        "place_settings": {("STL_D2_042", "S6"): (("C4", -60, -14, 11), ("C1", -34, -14, -6), ("G4", 2, 12, 5), ("M4", 60, -14, -8))},
    },
    "STL_D2_046": {
        "recipe": "IndigoDyedSashes S10 G46",
        "place_settings": {("STL_D2_046", "S10"): (("T2", -48, 4, -4), ("T8", 18, -12, 10), ("I4", 60, 14, -11), ("C9", 62, -16, 6))},
    },
    "STL_D2_050": {
        "recipe": "WaxedManifestDesk S14 G2",
        "place_settings": {("STL_D2_050", "S14"): (("O11", -52, -8, -7), ("O6", 4, 16, 8), ("I9", 44, -14, -12), ("C5", 64, 12, 5))},
    },
    "STL_D2_054": {
        "recipe": "GlazedTeaPots S18 G6",
        "place_settings": {("STL_D2_054", "S18"): (("C4", -58, 10, -9), ("C17", -26, -12, 14), ("G13", 14, 8, -5), ("C3", 58, -8, 7))},
    },
    "STL_D2_058": {
        "recipe": "CassiaBarkBaskets S22 G10",
        "place_settings": {("STL_D2_058", "S22"): (("G31", -54, -8, 6), ("G53", 6, 12, -10), ("H5", 54, -16, 13), ("O5", 56, 16, -6))},
    },
    "STL_D2_062": {
        "recipe": "CanalSaltJars S26 G14",
        "place_settings": {("STL_D2_062", "S26"): (("G15", -54, 10, -8), ("G11", 2, -12, 7), ("G1", 52, 8, -5), ("C1", 60, -20, 12))},
    },
    "STL_D2_066": {
        "recipe": "LacquerSpiceBoxes S30 G18",
        "place_settings": {("STL_D2_066", "S30"): (("G6", -54, -10, 5), ("G53", 4, 12, -8), ("I7", 54, -14, 11), ("O1", 56, 16, -9))},
    },
    "STL_D2_070": {
        "recipe": "LinenThreadBolts S34 G22",
        "place_settings": {("STL_D2_070", "S34"): (("T8", -54, 8, -7), ("T12", 8, -10, 9), ("I4", 58, 14, -6), ("I8", 56, -16, 12))},
    },
    "STL_D2_074": {
        "recipe": "CloveAndAnise S2 G26",
        "place_settings": {("STL_D2_074", "S2"): (("G49", -54, 10, 4), ("G55", 6, -10, -7), ("H1", 56, 14, 10), ("C9", 58, -16, -11))},
    },
    "STL_D2_078": {
        "recipe": "PorcelainSampleTray S6 G30",
        "place_settings": {("STL_D2_078", "S6"): (("C3", -58, -10, -6), ("C4", -14, 16, 11), ("C8", 12, -16, -8), ("G4", 56, 12, 5))},
    },
    "STL_D2_082": {
        "recipe": "RiverTeaMeasures S10 G34",
        "place_settings": {("STL_D2_082", "S10"): (("G1", -54, 10, -9), ("G13", 6, -10, 6), ("O8", 54, 16, -12), ("C17", 56, -14, 8))},
    },
    # 5 additive SubZone_B stalls (STL_D2_087..091)
    "STL_D2_087": "CooperageRack S15 F6 G19",
    "STL_D2_088": {
        "recipe": "WarehouseTally S18 F1",
        "pitch": (-1392, -11538, 272),
        "place_settings": {("STL_D2_088", "S18"): (("O5", -54, -10, -8), ("G4", 2, 10, 5), ("I8", 54, -12, 11), ("C1", 56, 16, -6))},
    },
    "STL_D2_089": {
        "recipe": "BrickTeaSample S22 G9",
        "place_settings": {("STL_D2_089", "S22"): (("G1", -54, 8, 6), ("G2", 4, -8, -5), ("C3", 58, 12, 9), ("O4", 56, -18, -11))},
    },
    "STL_D2_090": {
        "recipe": "FodderCart S19 F8 G21",
        "pitch": (3140, -10000, 90),
    },
    "STL_D2_091": {
        "recipe": "SpiceBooth S26 G11",
        "pitch": (-490, -5320, 1),
        "place_settings": {("STL_D2_091", "S26"): (("G49", -54, -10, -7), ("G51", 4, 8, 6), ("G53", 56, -8, -9), ("H4", 58, 20, 14))},
    },
}

_SUBZONE_B_SCENES: Dict[str, Any] = {
    # Keep the tally sheets to the porter's side of the scales.
    "SCN_D2_50": {
        "recipe": "D2UnloadCanalCasks F6 A10 F11",
        "pitch": (-364, -9701, 270),
        "place_settings": {"A10": (("O3", -26, 9, -9), ("G13", 22, -10, 6), ("C9", -15, -17, 0))},
    },
    "SCN_D2_61": {
        "recipe": "D2TallyGrainBales F15 A1 F16",
        "pitch": (-7228, -12283, 174),
        "place_settings": {"A1": (("O7", -49, 3, 8), ("G20", 4, 0, 0), ("I8", 54, -5, -19))},
    },
    "SCN_D2_62": {
        "recipe": "D2PlaneShopShutter F17 A2 D17",
        "pitch": (-4911, -12675, 174),
        "place_settings": {"A2": (("I9", -28, -13, 21), ("O8", -20, 14, -8), ("T8", 21, -3, 6))},
    },
    "SCN_D2_63": {
        "recipe": "D2ArrangePlumCrocks G36 A5 P11",
        "pitch": (4597, -12438, 212),
        "place_settings": {"A5": (("C13", -57, 6, 0), ("G21", -21, 0, 4),
                                  ("M6", 23, -4, 12), ("C4", 55, 7, -11))},
    },
    "SCN_D2_08": "LayOutVotiveSilk S12 R4 G18 F21",
    "SCN_D2_09": "RepairSilkFrame S11 D10 G24 N15",
    "SCN_D2_10": "DecantRice S31 F23 A8 G23 F22",
    "SCN_D2_11": {
        "recipe": "LashGlazeCrates N17 F24 S14",
        "place_settings": {("SCN_D2_11", "S14"): (("C4", -52, -12, -9), ("C5", -14, 14, 7), ("G15", 42, -4, 5))},
    },
    "SCN_D2_12": "SortSealedPots S12 G21 G27 A12",
    "SCN_D2_13": {
        "recipe": "WrapSubscription S18 F25 P3",
        "pitch": (-879, -4444, 181),
        "place_settings": {("SCN_D2_13", "S18"): (("O9", -54, 10, -7), ("G13", 4, -8, 6), ("C6", 54, 14, -11))},
    },
    "SCN_D2_14": "MeasureSashSamples S19 D14 G30 F26",
    "SCN_D2_15": "SteamDyeLengths D15 S16 G36 D5",
    "SCN_D2_16": "SetOutDriedBuds S19 R6 G29 P4",
    "SCN_D2_17": {
        "recipe": "RationTeaBricks S22 G26 F11 P25",
        "place_settings": {("SCN_D2_17", "S22"): (("G20", -48, 8, -5), ("G25", 16, -12, 8), ("O4", 68, 16, -12))},
    },
    "SCN_D2_18": "LoadHandcart F32 G22 G28 G37 D25",
    # 3 additive SubZone_B scenes (SCN_D2_35..37)
    "SCN_D2_35": {
        "recipe": "StageHoistBales F14 F22 A5",
        "pitch": (-2680, -7210, 1),
        "place_settings": {("SCN_D2_35", "A5"): (("O6", -38, 4, -8), ("I4", 26, -5, 11))},
    },
    "SCN_D2_36": {
        "recipe": "CaulkCanalRope N14 A6 F9",
        "pitch": (-6170, -9588, 180),
        "place_settings": {("SCN_D2_36", "A6"): (("I9", -24, 8, -9), ("O8", 22, -9, 7))},
    },
    "SCN_D2_37": {
        "recipe": "ChockFreightCart F32 A9 D12",
        "pitch": (4630, -9740, 270),
        "place_settings": {("SCN_D2_37", "A9"): (("G11", -34, 2, -6), ("O11", 32, -3, 8))},
    },
}


def build_room_specs(layout: Dict[str, Any], bounds_probe: Any = None) -> Dict[str, Any]:
    """Return explicit 3-layer interior recipes for SubZone_B buildings & LM_CanalWarehouse."""
    _ = bounds_probe
    specs: Dict[str, Any] = {}
    for sp_id, entries in _WAREHOUSE_HALLS.items():
        specs[sp_id] = _make_warehouse_hall_recipe(sp_id, entries)
    for space in layout["Spaces"]:
        bid = space["buildingId"]
        if bid in _SUBZONE_B_PROFILES:
            bld_index = int(bid[-3:])
            specs[space["id"]] = _make_modular_room_recipe(_SUBZONE_B_PROFILES[bid], bld_index)
    return specs


_SUBZONE_B_GROUND_BEARINGS: Dict[str, Any] = {
    "SCN_D2_13": (347.0, 347.0, 351.0625),
    "SCN_D2_35": (318.25, 324.5, 324.5),
    "SCN_D2_36": (257.1875, 255.4375, 254.5),
    "SCN_D2_37": (470.25, 471.0625, 471.0625),
    "STL_D2_107": 375,
    "STL_D2_107_Stock": 372,
    "SCN_D2_50": 346,
    "SCN_D2_61": (253.125, 253, 252),
    "SCN_D2_62": 278,
    "SCN_D2_63": 472,
    "STL_D2_082_Stock": 428.0,
    "STL_D2_088": (331.625, 332.0),
    "STL_D2_089": (351.5, 350.25),
    "STL_D2_089_Stock": 351.125,
    "STL_D2_090": (406.5, 406.5, 406.0),
    "STL_D2_090_Stock": 406.125,
    "STL_D2_091": (370.9375, 370.9375),
    "STL_D2_091_Stock": 371.75,
}


def build_stall_and_scene_specs(layout: Dict[str, Any], terrain_probe: Any = None) -> Dict[str, Any]:
    """Return explicit non-modulo stall, scene, and measured ground-bearing recipes for SubZone_B."""
    _ = (layout, terrain_probe)
    return {
        "stalls": dict(_SUBZONE_B_STALLS),
        "scenes": dict(_SUBZONE_B_SCENES),
        "ground_bearings": dict(_SUBZONE_B_GROUND_BEARINGS),
    }


def build_site_items(plan: Any) -> None:
    """Append SubZone_B night lanterns, hoist gantry lights, and spice loggia dressing."""
    # 1. Warehouse Freight Gatehouse (CONN_D2_061) & North Canal Promenade Gate (CONN_D2_002) lantern pairs
    for prefix, conn_id, lamp in (
        ("FreightGate", "CONN_D2_061", "Light_StreetLantern_05"),
        ("PromenadeGate", "CONN_D2_002", "Light_StreetLantern_01"),
    ):
        if conn_id in plan.rows:
            gate = plan.site_items(2, prefix, conn_id, "Conn_Paifang_02")
            for face_tag, fx in (("W", -98.0), ("E", 98.0)):
                for side_tag, fy in (("N", -359.0), ("S", 359.0)):
                    gate(f"Lamp_{face_tag}{side_tag}", lamp, (fx, fy, 363.5))

    # 2. Cross-Canal Mouth Spice Loggia (CONN_D2_062) & North Promenade Arcade (CONN_D2_020) lanterns & spice wares
    for prefix, conn_id, lamp in (
        ("SpiceLoggia", "CONN_D2_062", "Light_StreetLantern_05"),
        ("NorthArcade", "CONN_D2_020", "Light_StreetLantern_01"),
    ):
        if conn_id in plan.rows:
            loggia = plan.site_items(2, prefix, conn_id, "Conn_MarketArcade_02", dry=True)
            loggia("Lamp_NW", lamp, (-225.0, -160.0, 339.0))
            loggia("Lamp_SE", lamp, (225.0, 160.0, 339.0))
            # Built-in spice-display counters at (+-225, +193, top Z = 94.0 cm)
            loggia("SpiceJar", "Trade_Goods_09", (-268.0, 194.0, 94.0), -14)
            loggia("CinnamonTray", "Trade_Goods_04", (-210.0, 192.0, 94.0), 8)
            loggia("SamplePot", "Trace_Ceramic_04", (-168.0, 184.0, 94.0), 19)
            loggia("TastingCup", "Trace_Ceramic_09", (-164.0, 206.0, 94.0), -12)
            loggia("AniseBasket", "Trade_Goods_31", (186.0, 194.0, 94.0), -6)
            loggia("SpiceSieve", "Trade_Goods_04", (242.0, 192.0, 94.0), 11)
            # Folded silk swatch resting on west rest bench (-225, -193, top Z = 55.5 cm)
            loggia("BenchShawl", "Trace_Textile_10", (-225.0, -193.0, 55.5), -5)

    # 3. LM_CanalWarehouse exterior upper +Y hoist gantry beacon lanterns (strictly Z > 1015 cm!)
    if "SM_Landmark_CanalWarehouse_Ext" in plan.rows:
        wh_ext = plan.site_items(2, "WarehouseGantry", "SM_Landmark_CanalWarehouse_Ext", "Landmark_CanalWarehouse_Ext")
        wh_ext("HoistLamp_W", "Light_StreetLantern_05", (402.0, 954.0, 1120.0))
        wh_ext("HoistLamp_E", "Light_StreetLantern_05", (638.0, 954.0, 1120.0))

    # 4. LM_CanalWarehouse interior hall lanterns (StorageBays, HoistArea, UpperStore — Day & Night readable!)
    if "SM_Landmark_CanalWarehouse_Int" in plan.rows:
        wh_int = plan.site_items(2, "WarehouseHall", "SM_Landmark_CanalWarehouse_Int", "Landmark_CanalWarehouse_Int", dry=True)
        wh_int("StorageLamp_N", "Light_StreetLantern_05", (0.0, -44.0, 366.0))
        wh_int("StorageLamp_S", "Light_StreetLantern_05", (0.0, 38.0, 366.0))
        wh_int("HoistWellLamp", "Light_StreetLantern_05", (520.0, 400.0, 682.0))
        wh_int("UpperLoftLamp_N", "Light_StreetLantern_05", (0.0, 112.0, 718.0))
        wh_int("UpperLoftLamp_S", "Light_StreetLantern_05", (0.0, 489.0, 718.0))


def get_cycles_cameras() -> Dict[str, Dict[str, Any]]:
    """Return locked Cycles critique cameras for SubZone_B (synced to v0.2.12 dossier)."""
    return {
        "D2_C4_SubZone_B": {
            "locationCm": (-2000, -5800, 718),
            "targetCm": (-600, -4900, 558),
            "lensMm": 23.46,  # 75 degree horizontal field on a 36 mm sensor
            "time": "11:00",
        },
        "C4_SubZone_B": {
            "locationCm": (-2000.0, -5800.0, 718.0),
            "targetCm": (-600.0, -4900.0, 558.0),
            "lensMm": 24,
        },
        "C8_WarehouseQuay": {
            "locationCm": (-2200.0, -6650.0, 520.0),
            "targetCm": (-2200.0, -9400.0, 740.0),
            "lensMm": 24,
        },
        "C9_WarehouseHoist": {
            "locationCm": (-2155.0, -9897.0, 435.0),
            "targetCm": (-1735.0, -9412.0, 576.0),
            "lensMm": 24,
        },
        "D1_WarehousePortal_Detail": {
            "locationCm": (-2450.0, -11050.0, 435.0),
            "targetCm": (-2200.0, -10620.0, 465.0),
            "lensMm": 32,
        },
        "D2_PaifangGate_Detail": {
            "locationCm": (-4980.0, -9320.0, 460.0),
            "targetCm": (-4500.0, -9350.0, 620.0),
            "lensMm": 28,
        },
        "D3_SpiceLoggia_Threshold": {
            "locationCm": (-1080.0, -5020.0, 515.0),
            "targetCm": (-520.0, -4980.0, 470.0),
            "lensMm": 28,
        },
        "D4_WellWindlass_Detail": {
            "locationCm": (520.0, -5490.0, 515.0),
            "targetCm": (740.0, -5240.0, 430.0),
            "lensMm": 40,
        },
        "P1_SubZoneB_Plan": {
            "locationCm": (-2200.0, -7800.0, 4600.0),
            "targetCm": (-2200.0, -9000.0, 320.0),
            "lensMm": 26,
        },
    }
