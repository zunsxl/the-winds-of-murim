"""Build /Game/Maps/L_ShuangjinCrossings from the placement tables. Run through run.py. Every run starts from empty.

The input check rejects broken tables, absent referenced meshes and an incomplete survey before replacing the map.
"""
from __future__ import annotations

import json
import math
import random
import struct
import zlib
from collections import Counter, defaultdict
from contextlib import contextmanager
from pathlib import Path

import unreal as ue

import particles
import sky_material
import tables
from import_assets import nanite, slot_material
from tools.shuangjin.common.frame import load_city, ue as plan_to_ue
from ue_util import DETAIL_MAP, MAP, MATERIALS, MESHES, ROOT, exists, load, log, props, retired_meshes

DATA = ROOT / "Content/Data/Crossings"
STAGE_DIR = ROOT / "Staging/Crossings"
LEGACY_LIGHTING = "/Game/Environment/Lighting"
LOCAL_VFX = "/Game/Environment/Shuangjin/Motion/NS_SJ_"
SECTOR_CM = 9000.0  # Legacy cell unit kept for effect_cells and runoff spacing.
NANITE_SECTOR_CM = 27000.0  # Nanite culls per cluster on GPU, so wider sectors cut component count safely.
HISM_SECTOR_CM = 18000.0  # Non-Nanite HISMs keep spatial culling per tree node within a 2x2 block sector.
VISTA_SECTOR_CM = 90000.0
COMPONENTS_PER_OWNER_MAIN = 10  # Keeps persistent container actor count > 100 (T_ENG_34) while cutting actors ~60x.
COMPONENTS_PER_OWNER_DETAIL = 16
DETAIL_CULL_MARGIN_CM = 200.0  # 2 m safety margin beyond GPU EndCullDistance across the Title camera drift segment.
DEFAULT_TITLE_SEGMENT = ((-25500.0, 4700.0, 650.0), (-23300.0, 8100.0, 900.0))
DEFAULT_TITLE_TARGET = (-7500.0, 4300.0, 1300.0)
MAX_SUPPORTED_ASPECT = 2.45  # Matches UMurimUserSettings::IsSupportedDesktopAspect upper bound (21:9 ultrawide).
MIN_SUPPORTED_ASPECT = 1.55  # Matches UMurimUserSettings::IsSupportedDesktopAspect lower bound (16:10).
TITLE_CAMERA_BASE_FOV_DEG = 75.0
# Derive conservative Title FOVs across all supported aspects [1.55, 2.45]:
# - Under UE's default MaintainYFOV (BaseEngine.ini), 75 deg at 16:9 widens to 93.2 deg HFOV at 2.45 -> use 96 deg.
# - Under MaintainXFOV at 1.55 aspect, 75 deg HFOV opens to 52.9 deg VFOV -> use 54 deg.
TITLE_FRUSTUM_HFOV_DEG = 96.0
TITLE_FRUSTUM_VFOV_DEG = 54.0
TITLE_FRUSTUM_MARGIN_CM = 300.0  # 3 m bounding-sphere safety margin outside the frustum.
TITLE_SUN_DIR = (0.5566, 0.6167, 0.5566)  # 09:00 AM Spring Day 1 sun direction (toward sun) from MurimWeatherSeasonModel.
TITLE_SHADOW_REACH_CM = 40000.0  # Directional shadow projection reach for frustum shadow retention.
OCCLUDER_GRID_W, OCCLUDER_GRID_H = 600, 324
OCCLUDER_TERRAIN_CELL_M = 4.0
OCCLUDER_CANDIDATE_XY_CM = 100.0
OCCLUDER_CANDIDATE_Z_CM = 80.0
DOOR_FACING_DOT_MIN = 0.05
NEVER_OCCLUDE_GROUPS = frozenset(("Water", "Bridges", "Vista", "Landmarks"))
INDOOR_ROOM_GROUPS = frozenset(("Furniture", "Trade", "Street"))
INDOOR_DEFER_PREFIXES = ("SM_Rug_", "SM_Ladder")
LANDMARK_INTERIOR_SUFFIXES = ("_Interior", "_Fixtures")
SOLID_COAST_PREFIXES = ("SM_CliffFace_", "SM_Quay_", "SM_BankFooting_")
MIN_INDIRECT_SIZE = {"Plants": 3.0, "Furniture": 2.0, "Trade": 2.0, "Street": 2.0}  # metres. Smaller pieces stay out of the distance field scene.
GROUNDCOVER_CULL_CAP = (
    ("SM_Grass_Patch", 7500),
    ("SM_Grass_Tall", 5000),
    ("SM_Grass_Turf", 5000),
    ("SM_Grass_Mid", 4500),
    ("SM_Grass_Short", 3500),
    ("SM_Fern", 5000),
    ("SM_Litter", 2500),
    ("SM_Shrub", 16000),
)
GROUNDCOVER_FADE_CM = 800
NO_SHADOW_PLANT_PREFIXES = (
    "SM_Grass_", "SM_Fern_", "SM_Reed_", "SM_Rush_", "SM_Weed_", "SM_Moss_", "SM_Litter_", "SM_Joint_",
)
# Built city houses/streets footprint (cm) + 60 m buffer: distant hillside SM_Forest_* beyond this skip VSM shadows.
FOREST_SHADOW_BOX_CM = (-17670.0, 20220.0, -24490.0, 21240.0)
FOREST_SHADOW_PAD_CM = 6000.0
EFFECT_BOUNDS_PAD_CM = {
    "Chimney": (500.0, 500.0, 900.0),
    "Cooking": (250.0, 250.0, 400.0),
    "Incense": (150.0, 150.0, 250.0),
    "Dust": (200.0, 200.0, 200.0),
    "Drip": (200.0, 200.0, 600.0),
    "Drain": (300.0, 300.0, 400.0),
    "Splash": (200.0, 200.0, 200.0),
    "Floaters": (400.0, 400.0, 100.0),
}
WINDBLOWN = ("Leaf_", "Grass_", "Reed", "Bark", "Cloth_", "Rope", "Straw")
PLANT_WINDBLOWN = ("Leaf_", "Grass_", "Reed", "Bark")
SWAY_PROP_GROUPS = frozenset(("Street", "Works", "Trade"))
SWAY_PROP_PREFIXES = (
    "SM_Noren_", "SM_Laundry_Line", "SM_Banner_Pole_", "SM_Stall_", "SM_Leanto_",
    "SM_Span_", "SM_Sail_Stand", "SM_Awning_", "SM_AwningFrame_", "SM_Sign_",
    "SM_Net_Stand", "SM_Blind_Bamboo", "SM_Sling_Empty", "SM_Spread_Ochre",
    "SM_Dye_Rack", "SM_Parasol_Open",
)
MAX_SHADOW_LIGHTS, MAX_FILL_LIGHTS = 32, 24
LAMP_SCALE = 0.24  # one calibration for every owner. Tables only say which lamp matters more.
MIN_KELVIN = 2950.0  # redder than this turns timber and plaster into one orange
PAPER_COVERS = ("SM_Awning_Paper",)
# Lamps that would light the blank wall of D4-35 without being in sight from the lane: owner, kind, plan spot, reach in cm.
# The room lamp stands right behind that wall and its bounce came through. The entry lamp hangs across the lane.
SHORT_LAMPS = (("D4-35", "Room", (342.66, 297.09), 250.0), ("D4-34", "Threshold", (351.24, 306.70), 520.0))
MIN_PLACEMENTS = 50000  # a table set smaller than this is a half-written one
MAX_EFFECT_SITES = 64  # per GPU batch
SHADOW_ORDER = ("Beacon", "Threshold", "Room", "Hearth", "Street")
VOLUMETRIC_LIGHT_KINDS = frozenset(("Threshold", "Street", "Beacon"))
LIGHT_DRAW_CM = {"Beacon": 60000, "Threshold": 11000, "Street": 11000, "Hearth": 3500, "Room": 4000, "Fill": 3500,
                 "Window": 4000}
LIGHT_FADE_CM = {"Hearth": 1000.0, "Fill": 1000.0}
# Meshes without a row value: small wares drop out early, structures never.
CULL_BY_GROUP = {"Furniture": 4500, "Trade": 7000, "Street": 14000}
WATER_SETTING = {0: 3, 1: 1, 2: 0}  # berth row: sheltered inlet, harbour, open estuary
# Mist pockets on real water, plan metres and radius in metres. Uniform scale only: the renderer takes the largest axis.
POCKETS = (
    ("Inlet", 271.0, 249.0, 13.0), ("SouthArch", 168.6, 344.9, 24.0), ("SouthReach", 205.0, 322.0, 22.0),
    ("EastReach", 230.0, 262.0, 20.0), ("NorthCrossing", 140.4, 158.8, 26.0), ("NorthReach", 196.0, 172.0, 22.0),
    ("WestQuay", 34.0, 262.0, 38.0), ("Estuary", -20.0, 330.0, 40.0),
)
POCKET_SCALE_HEIGHT_M = 1.3


def actors():
    return ue.get_editor_subsystem(ue.EditorActorSubsystem).get_all_level_actors()


def world():
    return ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()


def spawn(cls, label, xyz=(0, 0, 0), yaw=0.0, folder="City", tags=()):
    actor = ue.get_editor_subsystem(ue.EditorActorSubsystem).spawn_actor_from_class(
        cls, ue.Vector(*xyz), ue.Rotator(yaw=yaw))
    if actor is None:
        raise RuntimeError(f"Could not spawn {label}")
    actor.set_actor_label(label)
    actor.set_folder_path(folder)
    actor.tags = list(tags)
    return actor


def fresh_map():
    changed = []
    for pkg, rel in ((MAP, "Content/Maps/L_ShuangjinCrossings.umap"),
                     (DETAIL_MAP, "Content/Maps/L_ShuangjinCrossings_Detail.umap")):
        disk = ROOT / rel
        if disk.is_file():
            keep = ROOT / "Saved/Crossings/replaced" / disk.name
            keep.parent.mkdir(parents=True, exist_ok=True)
            disk.replace(keep)
            changed.append(pkg)
    if changed:
        ue.AssetRegistryHelpers.get_asset_registry().scan_modified_asset_files(changed)
    if not ue.get_editor_subsystem(ue.LevelEditorSubsystem).new_level(MAP, False):
        raise RuntimeError("Could not create the map")


@contextmanager
def _in_detail_sublevel():
    """Ensure L_ShuangjinCrossings_Detail is active for spawning, then always restore Persistent."""
    detail_name = DETAIL_MAP.rsplit("/", 1)[-1]
    level_editor = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
    if not level_editor.set_current_level_by_name(detail_name):
        if not ue.MurimCityAssemblyLibrary.create_streaming_sublevel(world(), DETAIL_MAP):
            raise RuntimeError(f"Could not create streaming sublevel {DETAIL_MAP}")
    try:
        yield
    finally:
        ue.MurimCityAssemblyLibrary.set_current_level_to_persistent(world())


# -- title visibility & conservative occlusion -------------------------------------------------------------------------
def title_camera_config():
    """World-space endpoints and look target of the Title Screen ghost camera drift from GhostCameraConfig.json."""
    cfg_path = DATA / "GhostCameraConfig.json"
    if cfg_path.is_file():
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        start = cfg.get("titleDriftStartPosCm")
        end = cfg.get("titleDriftEndPosCm")
        target = cfg.get("titleDriftLookTargetCm")
        ok_seg = isinstance(start, list) and isinstance(end, list) and len(start) == 3 and len(end) == 3
        if ok_seg:
            tgt = (tuple(float(v) for v in target)
                   if isinstance(target, list) and len(target) == 3 else DEFAULT_TITLE_TARGET)
            return tuple(float(v) for v in start), tuple(float(v) for v in end), tgt
    return DEFAULT_TITLE_SEGMENT[0], DEFAULT_TITLE_SEGMENT[1], DEFAULT_TITLE_TARGET


def title_camera_segment():
    """World-space endpoints of the Title Screen ghost camera drift from GhostCameraConfig.json."""
    start, end, _ = title_camera_config()
    return start, end


def _make_camera(pos, target, hfov_deg=TITLE_FRUSTUM_HFOV_DEG, vfov_deg=TITLE_FRUSTUM_VFOV_DEG):
    dx, dy, dz = target[0] - pos[0], target[1] - pos[1], target[2] - pos[2]
    length = max(1e-6, math.sqrt(dx * dx + dy * dy + dz * dz))
    fwd = (dx / length, dy / length, dz / length)
    rlen = max(1e-6, math.hypot(-fwd[1], fwd[0]))
    right = (-fwd[1] / rlen, fwd[0] / rlen, 0.0)
    up = (
        fwd[1] * right[2] - fwd[2] * right[1],
        fwd[2] * right[0] - fwd[0] * right[2],
        fwd[0] * right[1] - fwd[1] * right[0],
    )
    tan_h = math.tan(math.radians(hfov_deg * 0.5))
    tan_v = math.tan(math.radians(vfov_deg * 0.5))
    return {
        "pos": pos, "fwd": fwd, "right": right, "up": up,
        "tan_h": tan_h, "tan_v": tan_v,
        "inv_cos_h": math.sqrt(1.0 + tan_h * tan_h),
        "inv_cos_v": math.sqrt(1.0 + tan_v * tan_v),
    }


def title_cameras(segment=None, target=None, samples=5,
                  hfov_deg=TITLE_FRUSTUM_HFOV_DEG, vfov_deg=TITLE_FRUSTUM_VFOV_DEG):
    """Build evenly spaced conservative Title camera frames along the drift segment."""
    if segment is None or target is None:
        d_start, d_end, d_target = title_camera_config()
        segment = segment or (d_start, d_end)
        target = target or d_target
    start, end = segment
    denom = max(1, samples - 1)
    return [
        _make_camera(
            tuple(start[k] + (i / denom) * (end[k] - start[k]) for k in range(3)),
            target, hfov_deg, vfov_deg,
        )
        for i in range(samples)
    ]


def point_segment_distance(point, start, end):
    ab = (end[0] - start[0], end[1] - start[1], end[2] - start[2])
    ab2 = ab[0] * ab[0] + ab[1] * ab[1] + ab[2] * ab[2]
    if ab2 <= 1e-6:
        return math.dist(point, start)
    t = max(0.0, min(1.0, ((point[0] - start[0]) * ab[0] + (point[1] - start[1]) * ab[1]
                           + (point[2] - start[2]) * ab[2]) / ab2))
    closest = (start[0] + t * ab[0], start[1] + t * ab[1], start[2] + t * ab[2])
    return math.dist(point, closest)


def _quat_rotate_bounds(xs, ys, zs, row):
    roll = math.radians(row.get("roll", 0.0)) * 0.5
    pitch = math.radians(row.get("pitch", 0.0)) * 0.5
    yaw = math.radians(row.get("yaw", 0.0)) * 0.5
    sr, cr, sp, cp, sy, cy = (math.sin(roll), math.cos(roll), math.sin(pitch),
                              math.cos(pitch), math.sin(yaw), math.cos(yaw))
    qx, qy = cr * sp * sy - sr * cp * cy, -cr * sp * cy - sr * cp * sy
    qz, qw = cr * cp * sy - sr * sp * cy, cr * cp * cy + sr * sp * sy
    ax, ay, az = row["at"]
    lo, hi = [math.inf, math.inf, math.inf], [-math.inf, -math.inf, -math.inf]
    for x in xs:
        for y in ys:
            for z in zs:
                tx, ty, tz = 2.0 * (qy * z - qz * y), 2.0 * (qz * x - qx * z), 2.0 * (qx * y - qy * x)
                pt = (x + qw * tx + qy * tz - qz * ty + ax,
                      y + qw * ty + qz * tx - qx * tz + ay,
                      z + qw * tz + qx * ty - qy * tx + az)
                for k in range(3):
                    lo[k], hi[k] = min(lo[k], pt[k]), max(hi[k], pt[k])
    return tuple(lo), tuple(hi)


def _world_aabb(row, info):
    """World-space AABB (lo, hi) in cm. Blender (x, y, z) m maps to UE (x, -y, z) cm."""
    scale = row.get("scale", 1)
    sx, sy, sz = scale if isinstance(scale, list) else (float(scale),) * 3
    xs = (info["min"][0] * 100.0 * sx, info["max"][0] * 100.0 * sx)
    ys = (-info["max"][1] * 100.0 * sy, -info["min"][1] * 100.0 * sy)
    zs = (info["min"][2] * 100.0 * sz, info["max"][2] * 100.0 * sz)
    if abs(row.get("roll", 0.0)) > 1e-6 or abs(row.get("pitch", 0.0)) > 1e-6:
        return _quat_rotate_bounds(xs, ys, zs, row)
    ax, ay, az = row["at"]
    yaw = math.radians(row.get("yaw", 0.0))
    if abs(yaw) < 1e-6:
        return (ax + xs[0], ay + ys[0], az + zs[0]), (ax + xs[1], ay + ys[1], az + zs[1])
    c, s = math.cos(yaw), math.sin(yaw)
    rx, ry = (xs[0] * c, xs[1] * c), (ys[0] * s, ys[1] * s)
    sx_v, cy_v = (xs[0] * s, xs[1] * s), (ys[0] * c, ys[1] * c)
    return (
        (ax + min(rx) - max(ry), ay + min(sx_v) + min(cy_v), az + zs[0]),
        (ax + max(rx) - min(ry), ay + max(sx_v) + max(cy_v), az + zs[1]),
    )


def _sphere_in_frustum(center, radius, cam):
    px, py, pz = center[0] - cam["pos"][0], center[1] - cam["pos"][1], center[2] - cam["pos"][2]
    fwd, right, up = cam["fwd"], cam["right"], cam["up"]
    z = px * fwd[0] + py * fwd[1] + pz * fwd[2]
    if z + radius < 0.0:
        return False
    x = px * right[0] + py * right[1] + pz * right[2]
    if abs(x) - radius * cam["inv_cos_h"] > z * cam["tan_h"]:
        return False
    y = px * up[0] + py * up[1] + pz * up[2]
    return abs(y) - radius * cam["inv_cos_v"] <= z * cam["tan_v"]


def _in_title_frustum_direct(lo, hi, cams, margin_cm=TITLE_FRUSTUM_MARGIN_CM):
    cx, cy, cz = 0.5 * (lo[0] + hi[0]), 0.5 * (lo[1] + hi[1]), 0.5 * (lo[2] + hi[2])
    radius = 0.5 * math.dist(lo, hi) + margin_cm
    return any(_sphere_in_frustum((cx, cy, cz), radius, cam) for cam in cams)


def _shadow_in_title_frustum(lo, hi, cams, margin_cm=TITLE_FRUSTUM_MARGIN_CM):
    if hi[2] <= 100.0:
        return False
    cx, cy, cz = 0.5 * (lo[0] + hi[0]), 0.5 * (lo[1] + hi[1]), 0.5 * (lo[2] + hi[2])
    radius = 0.5 * math.dist(lo, hi) + margin_cm
    t_max = min(TITLE_SHADOW_REACH_CM, hi[2] / TITLE_SUN_DIR[2])
    sx = cx - t_max * TITLE_SUN_DIR[0]
    sy = cy - t_max * TITLE_SUN_DIR[1]
    sz = max(0.0, cz - t_max * TITLE_SUN_DIR[2])
    mid = (0.5 * (cx + sx), 0.5 * (cy + sy), 0.5 * (cz + sz))
    return any(_sphere_in_frustum(mid, radius + 0.5 * t_max, cam) for cam in cams)


def in_title_frustum(lo, hi, cams, margin_cm=TITLE_FRUSTUM_MARGIN_CM, cast_shadow=True):
    """True if expanded bounding sphere or its 09:00 AM ground shadow intersects any Title frustum."""
    if _in_title_frustum_direct(lo, hi, cams, margin_cm=margin_cm):
        return True
    return bool(cast_shadow and _shadow_in_title_frustum(lo, hi, cams, margin_cm=margin_cm))


def _unpack_fbx_array(data, ppos, allowed):
    tc = chr(data[ppos])
    if tc not in allowed:
        return None
    arr_len, enc, comp_len = struct.unpack_from("<III", data, ppos + 1)
    raw = data[ppos + 13:ppos + 13 + comp_len]
    if enc == 1:
        raw = zlib.decompress(raw)
    return struct.unpack(f"<{arr_len}{tc}", raw)


def _fan_triangulate(raw_indices, base, out_tris):
    poly = []
    for idx in raw_indices:
        if idx < 0:
            poly.append(base + (~idx))
            for k in range(1, len(poly) - 1):
                out_tris.append((poly[0], poly[k], poly[k + 1]))
            poly = []
        else:
            poly.append(base + idx)


def _read_fbx_geometry(fbx_path, want_tris=False, max_items=0):
    """Pure-Python binary FBX vertex/triangle reader in Blender metres (zero third-party dependencies)."""
    raw_bytes = Path(fbx_path).read_bytes()
    if raw_bytes[:20] != b"Kaydara FBX Binary  ":
        return ([], []) if want_tris else []
    is64 = struct.unpack_from("<I", raw_bytes, 23)[0] >= 7500
    hdr_fmt, hdr_sz = ("<QQQB", 25) if is64 else ("<IIIB", 13)
    verts, tris = [], []

    def walk(pos, end):
        cur_v, cur_p = None, None
        while pos + hdr_sz <= end:
            end_off, num_props, prop_len, name_len = struct.unpack_from(hdr_fmt, raw_bytes, pos)
            if end_off == 0:
                break
            ns = pos + hdr_sz
            name, ppos = raw_bytes[ns:ns + name_len], ns + name_len
            if name == b"Vertices" and num_props >= 1:
                cur_v = _unpack_fbx_array(raw_bytes, ppos, ("d", "f"))
            elif want_tris and name == b"PolygonVertexIndex" and num_props >= 1:
                cur_p = _unpack_fbx_array(raw_bytes, ppos, ("i",))
            elif name in (b"Objects", b"Geometry"):
                walk(ppos + prop_len, end_off)
            pos = end_off
        if cur_v is None:
            return
        base = len(verts)
        step = 3 if (want_tris or max_items <= 0) else 3 * max(1, (len(cur_v) // 3) // max_items)
        for i in range(0, len(cur_v), step):
            verts.append((cur_v[i], cur_v[i + 1], cur_v[i + 2]))
        if want_tris and cur_p is not None:
            _fan_triangulate(cur_p, base, tris)

    walk(27, len(raw_bytes))
    if want_tris:
        if max_items > 0 and len(tris) > max_items:
            tris = tris[::len(tris) // max_items]
        return verts, tris
    return verts


class _DepthBuffer:
    """Conservative pure-Python perspective depth grid for one Title camera pose."""

    def __init__(self, cam, width=OCCLUDER_GRID_W, height=OCCLUDER_GRID_H):
        self.cam = cam
        self.w = width
        self.h = height
        self.z = [math.inf] * (width * height)

    def _proj(self, x, y, z):
        cam = self.cam
        px, py, pz = x - cam["pos"][0], y - cam["pos"][1], z - cam["pos"][2]
        fwd, right, up = cam["fwd"], cam["right"], cam["up"]
        depth = px * fwd[0] + py * fwd[1] + pz * fwd[2]
        if depth <= 100.0:
            return None
        uu = (0.5 + 0.5 * (px * right[0] + py * right[1] + pz * right[2]) / (depth * cam["tan_h"])) * self.w
        vv = (0.5 + 0.5 * (px * up[0] + py * up[1] + pz * up[2]) / (depth * cam["tan_v"])) * self.h
        return uu, vv, depth

    def rasterize_tri(self, p0, p1, p2, depth_pad=40.0):
        a, b, c = self._proj(*p0), self._proj(*p1), self._proj(*p2)
        if a is None or b is None or c is None:
            return
        a, b, c = sorted((a, b, c), key=lambda pt: pt[1])
        v0, v1 = max(0, math.ceil(a[1])), min(self.h - 1, math.floor(c[1]))
        dac_v = c[1] - a[1]
        if v0 > v1 or dac_v < 1e-4:
            return
        z_far = max(a[2], b[2], c[2]) + depth_pad
        dab_v, dbc_v = b[1] - a[1], c[1] - b[1]
        zbuf, w = self.z, self.w
        for v in range(v0, v1 + 1):
            yf = v + 0.5
            u_ac = a[0] + (yf - a[1]) / dac_v * (c[0] - a[0])
            if yf <= b[1]:
                u_ab = a[0] if dab_v < 1e-4 else a[0] + (yf - a[1]) / dab_v * (b[0] - a[0])
            else:
                u_ab = c[0] if dbc_v < 1e-4 else b[0] + (yf - b[1]) / dbc_v * (c[0] - b[0])
            iu0 = max(0, math.ceil(min(u_ac, u_ab)))
            iu1 = min(w - 1, math.floor(max(u_ac, u_ab)))
            off = v * w
            for u in range(iu0, iu1 + 1):
                if z_far < zbuf[off + u]:
                    zbuf[off + u] = z_far

    def rasterize_quad(self, p0, p1, z_bot, z_top, depth_pad=40.0):
        if z_top <= z_bot + 10.0:
            return
        b0, b1 = self._proj(p0[0], p0[1], z_bot), self._proj(p1[0], p1[1], z_bot)
        t0, t1 = self._proj(p0[0], p0[1], z_top), self._proj(p1[0], p1[1], z_top)
        if b0 is None or b1 is None or t0 is None or t1 is None:
            return
        if b0[0] > b1[0]:
            b0, b1, t0, t1 = b1, b0, t1, t0
        u0, u1 = max(0, math.ceil(max(b0[0], t0[0]))), min(self.w - 1, math.floor(min(b1[0], t1[0])))
        dub, dut = b1[0] - b0[0], t1[0] - t0[0]
        if u0 > u1 or dub <= 1e-3 or dut <= 1e-3:
            return
        zbuf, w, h = self.z, self.w, self.h
        for u in range(u0, u1 + 1):
            tb, tt = (u + 0.5 - b0[0]) / dub, (u + 0.5 - t0[0]) / dut
            v0 = max(0, math.ceil(b0[1] + tb * (b1[1] - b0[1])))
            v1 = min(h - 1, math.floor(t0[1] + tt * (t1[1] - t0[1])))
            z_far = max(b0[2] + tb * (b1[2] - b0[2]), t0[2] + tt * (t1[2] - t0[2])) + depth_pad
            for v in range(v0, v1 + 1):
                idx = v * w + u
                if z_far < zbuf[idx]:
                    zbuf[idx] = z_far

    def rasterize_terrain_edge(self, p0, p1, z0, z1):
        t0, t1 = self._proj(p0[0], p0[1], z0), self._proj(p1[0], p1[1], z1)
        if t0 is None or t1 is None:
            return
        if t0[0] > t1[0]:
            t0, t1 = t1, t0
        u0, u1 = max(0, math.floor(t0[0])), min(self.w - 1, math.ceil(t1[0]))
        if u0 > u1:
            return
        dut, zbuf, w, h = t1[0] - t0[0], self.z, self.w, self.h
        for u in range(u0, u1 + 1):
            tt = 0.5 if dut <= 1e-3 else max(0.0, min(1.0, (u + 0.5 - t0[0]) / dut))
            v1 = min(h - 1, math.floor(t0[1] + tt * (t1[1] - t0[1])))
            z_far = t0[2] + tt * (t1[2] - t0[2]) + 100.0
            for v in range(0, v1 + 1):
                idx = v * w + u
                if z_far < zbuf[idx]:
                    zbuf[idx] = z_far

    def rasterize_house(self, cx, cy, hx, hy, yaw_deg, z_bot, z_eave, z_ridge, ridge_x):
        if hx <= 10.0 or hy <= 10.0:
            return
        rad = math.radians(yaw_deg)
        c, s = math.cos(rad), math.sin(rad)
        pts = [(cx + a * c - b * s, cy + a * s + b * c)
               for a, b in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))]
        for i0, i1 in ((0, 1), (1, 2), (2, 3), (3, 0), (0, 2), (1, 3)):
            self.rasterize_quad(pts[i0], pts[i1], z_bot, z_eave)
        if z_ridge <= z_eave + 30.0:
            return
        c3 = [(p[0], p[1], z_eave) for p in pts]
        if ridge_x:
            rx = max(20.0, hx - 50.0)
            r0, r1 = (cx - rx * c, cy - rx * s, z_ridge), (cx + rx * c, cy + rx * s, z_ridge)
            faces = ((c3[0], c3[1], r1), (c3[0], r1, r0), (c3[2], c3[3], r0),
                     (c3[2], r0, r1), (c3[3], c3[0], r0), (c3[1], c3[2], r1))
        else:
            ry = max(20.0, hy - 50.0)
            r0, r1 = (cx + ry * s, cy - ry * c, z_ridge), (cx - ry * s, cy + ry * c, z_ridge)
            faces = ((c3[1], c3[2], r1), (c3[1], r1, r0), (c3[3], c3[0], r0),
                     (c3[3], r0, r1), (c3[0], c3[1], r0), (c3[2], c3[3], r1))
        for tri in faces:
            self.rasterize_tri(*tri)

    def aabb_occluded(self, lo, hi, margin_xy=OCCLUDER_CANDIDATE_XY_CM,
                      margin_z=OCCLUDER_CANDIDATE_Z_CM, depth_margin=80.0):
        x0, y0, z0 = lo[0] - margin_xy, lo[1] - margin_xy, lo[2] - margin_z
        x1, y1, z1 = hi[0] + margin_xy, hi[1] + margin_xy, hi[2] + margin_z
        u0 = v0 = z_near = math.inf
        u1 = v1 = -math.inf
        for x in (x0, x1):
            for y in (y0, y1):
                for z in (z0, z1):
                    p = self._proj(x, y, z)
                    if p is None:
                        return False
                    u0, u1 = min(u0, p[0]), max(u1, p[0])
                    v0, v1 = min(v0, p[1]), max(v1, p[1])
                    z_near = min(z_near, p[2])
        z_test = z_near - depth_margin
        if z_test <= 0.0:
            return False
        iu0, iu1 = max(0, math.floor(u0)), min(self.w - 1, math.ceil(u1))
        iv0, iv1 = max(0, math.floor(v0)), min(self.h - 1, math.ceil(v1))
        if iu0 > iu1 or iv0 > iv1:
            return True
        zbuf, w = self.z, self.w
        return all(zbuf[v * w + u] < z_test for v in range(iv0, iv1 + 1) for u in range(iu0, iu1 + 1))

    def points_occluded(self, world_pts, depth_margin=140.0):
        zbuf, w, h, cam = self.z, self.w, self.h, self.cam
        cx, cy, cz = cam["pos"]
        fx, fy, fz = cam["fwd"]
        rx, ry, rz = cam["right"]
        ux, uy, uz = cam["up"]
        inv_th, inv_tv = 0.5 * w / cam["tan_h"], 0.5 * h / cam["tan_v"]
        hw, hh = 0.5 * w, 0.5 * h
        for x, y, z in world_pts:
            px, py, pz = x - cx, y - cy, z - cz
            depth = px * fx + py * fy + pz * fz
            if depth <= 100.0:
                return False
            inv_d = 1.0 / depth
            iu = int(hw + (px * rx + py * ry + pz * rz) * inv_d * inv_th)
            iv = int(hh + (px * ux + py * uy + pz * uz) * inv_d * inv_tv)
            if 0 <= iu < w and 0 <= iv < h and zbuf[iv * w + iu] >= depth - depth_margin:
                return False
        return True

    def tris_occluded(self, wverts, tris, z_lift=20.0, depth_margin=80.0):
        cx, cy, cz = self.cam["pos"]
        pts = []
        for i0, i1, i2 in tris:
            a, b, c = wverts[i0], wverts[i1], wverts[i2]
            u_x, u_y, u_z = c[0] - a[0], c[1] - a[1], c[2] - a[2]
            v_x, v_y, v_z = b[0] - a[0], b[1] - a[1], b[2] - a[2]
            nx, ny, nz = u_y * v_z - u_z * v_y, u_z * v_x - u_x * v_z, u_x * v_y - u_y * v_x
            mx, my, mz = (a[0] + b[0] + c[0]) / 3.0, (a[1] + b[1] + c[1]) / 3.0, (a[2] + b[2] + c[2]) / 3.0
            dx, dy, dz = cx - mx, cy - my, cz - mz
            n2, d2 = nx * nx + ny * ny + nz * nz, dx * dx + dy * dy + dz * dz
            if n2 > 1e-6 and d2 > 1.0 and (nx * dx + ny * dy + nz * dz) < -0.05 * math.sqrt(n2 * d2):
                continue
            pts.extend(((a[0], a[1], a[2] + z_lift), (b[0], b[1], b[2] + z_lift),
                        (c[0], c[1], c[2] + z_lift), (mx, my, mz + z_lift)))
        return self.points_occluded(pts, depth_margin=depth_margin)


def _rasterize_terrain_occluders(buffers, stock, fbx_root):
    inv = 1.0 / OCCLUDER_TERRAIN_CELL_M
    cell_cm = OCCLUDER_TERRAIN_CELL_M * 100.0
    grid = {}
    for name, info in stock.items():
        grp = info.get("group", "")
        is_terrain = grp == "Terrain"
        is_coast = grp in ("Rocks", "Quays") and name.startswith(SOLID_COAST_PREFIXES)
        if not (is_terrain or is_coast) or info["max"][2] <= 0.3:
            continue
        fbx = fbx_root / info.get("file", "")
        if not fbx.is_file():
            continue
        for vx, vy, vz in _read_fbx_geometry(fbx, want_tris=False):
            key = (int(math.floor(vx * inv)), int(math.floor((-vy) * inv)))
            uz = vz * 100.0
            cur = grid.get(key)
            if cur is None or (uz < cur if is_terrain else uz > cur):
                grid[key] = uz
    for (ix, iy), z0 in grid.items():
        if z0 <= 30.0:
            continue
        p0, za = ((ix + 0.5) * cell_cm, (iy + 0.5) * cell_cm), z0 - 30.0
        for dx, dy in ((1, 0), (0, 1)):
            zn = grid.get((ix + dx, iy + dy))
            if zn is not None and zn > 30.0:
                pn = ((ix + dx + 0.5) * cell_cm, (iy + dy + 0.5) * cell_cm)
                for buf in buffers:
                    buf.rasterize_terrain_edge(p0, pn, za, zn - 30.0)


def _rasterize_house_occluders(buffers, rows, stock, lot_by_id, clot_by_id):
    for row in rows:
        grp, name = row["group"], row.get("mesh", "")
        info = stock.get(name)
        if info is None:
            continue
        if grp == "Houses":
            owner = row.get("owner")
            lot, clot = lot_by_id.get(owner), clot_by_id.get(owner)
            if lot and lot.get("kind") == "OpenAir":
                continue
            if clot:
                hx, hy = clot["w"] * 50.0 - 25.0, clot["d"] * 50.0 - 25.0
                z_bot = clot["gradeMin"] * 100.0 - 150.0
                z_top = row["at"][2] + info["max"][2] * 100.0
                z_eave = min(z_top - 120.0, clot["floor"] * 100.0 + (360.0 if clot["storeys"] == 1 else 720.0))
                z_ridge, ridge_x = z_top - 50.0, clot["roof"].get("ridge", "w") == "w"
            else:
                hx = 0.5 * (info["max"][0] - info["min"][0]) * 100.0 - 120.0
                hy = 0.5 * (info["max"][1] - info["min"][1]) * 100.0 - 120.0
                z_bot = row["at"][2] + info["min"][2] * 100.0
                z_eave = z_ridge = row["at"][2] + info["max"][2] * 100.0 - 150.0
                ridge_x = True
            for buf in buffers:
                buf.rasterize_house(row["at"][0], row["at"][1], hx, hy,
                                    row.get("yaw", 0.0), z_bot, z_eave, z_ridge, ridge_x)
        elif grp == "Landmarks" and name.endswith("_Shell"):
            hx = 0.5 * (info["max"][0] - info["min"][0]) * 100.0 - 120.0
            hy = 0.5 * (info["max"][1] - info["min"][1]) * 100.0 - 120.0
            z_bot = row["at"][2] + info["min"][2] * 100.0
            z_top = row["at"][2] + info["max"][2] * 100.0 - 150.0
            for buf in buffers:
                buf.rasterize_house(row["at"][0], row["at"][1], hx, hy,
                                    row.get("yaw", 0.0), z_bot, z_top, z_top, True)


def _rasterize_wall_occluders(buffers, rows, stock, city):
    if city:
        for wall_list in (city.get("walls", ()), city.get("retaining", ())):
            for wall in wall_list:
                if "Slip screen" in wall.get("id", ""):
                    continue
                pts = wall["line"]
                for i in range(len(pts) - 1):
                    e0, s0, top0, bot0 = pts[i]
                    e1, s1, top1, bot1 = pts[i + 1]
                    p0, p1 = plan_to_ue(e0, s0, 0.0), plan_to_ue(e1, s1, 0.0)
                    z_top, z_bot = min(top0, top1) * 100.0 - 25.0, min(bot0, bot1) * 100.0 - 200.0
                    if z_top > z_bot + 20.0:
                        for buf in buffers:
                            buf.rasterize_quad(p0, p1, z_bot, z_top)
        return
    for row in rows:
        if row["group"] != "Walls":
            continue
        info = stock.get(row.get("mesh", ""))
        if info is None:
            continue
        hx = 0.5 * (info["max"][0] - info["min"][0]) * 100.0 - 120.0
        hy = 0.5 * (info["max"][1] - info["min"][1]) * 100.0 - 120.0
        z_bot, z_top = row["at"][2] + info["min"][2] * 100.0, row["at"][2] + info["max"][2] * 100.0 - 150.0
        for buf in buffers:
            buf.rasterize_house(row["at"][0], row["at"][1], hx, hy, row.get("yaw", 0.0), z_bot, z_top, z_top, True)


class TitleVisibility:
    """Deterministic, pure-Python Title Screen frustum + conservative occlusion classifier."""

    def __init__(self, segment, cams, buffers, fbx_root=None):
        self.segment = segment
        self.cams = cams
        self.buffers = buffers
        self.fbx_root = Path(fbx_root) if fbx_root is not None else STAGE_DIR
        self._tri_cache = {}
        self._vert_cache = {}

    def _fbx_tris(self, name, info):
        cached = self._tri_cache.get(name)
        if cached is None:
            fbx = self.fbx_root / info.get("file", "")
            cached = _read_fbx_geometry(fbx, want_tris=True, max_items=400) if fbx.is_file() else ([], [])
            self._tri_cache[name] = cached
        return cached

    def _fbx_verts(self, name, info):
        cached = self._vert_cache.get(name)
        if cached is None:
            fbx = self.fbx_root / info.get("file", "")
            cached = _read_fbx_geometry(fbx, want_tris=False, max_items=280) if fbx.is_file() else []
            self._vert_cache[name] = cached
        return cached

    def is_placement_occluded(self, row, info, lo, hi):
        grp, name = row["group"], row.get("mesh", "")
        if grp in NEVER_OCCLUDE_GROUPS or not self.buffers:
            return False
        if abs(float(row.get("roll", 0.0))) > 1e-6 or abs(float(row.get("pitch", 0.0))) > 1e-6:
            return all(buf.aabb_occluded(lo, hi) for buf in self.buffers)
        scale = row.get("scale", 1)
        sx, sy, sz = scale if isinstance(scale, list) else (float(scale),) * 3
        ax, ay, az = row["at"]
        yaw = math.radians(row.get("yaw", 0.0))
        cy, sy_r = math.cos(yaw), math.sin(yaw)
        if grp in ("Streets", "Walls", "Terrain", "Quays"):
            verts, tris = self._fbx_tris(name, info)
            if tris:
                wverts = [(vx * 100.0 * sx * cy + vy * 100.0 * sy * sy_r + ax,
                           vx * 100.0 * sx * sy_r - vy * 100.0 * sy * cy + ay,
                           vz * 100.0 * sz + az) for vx, vy, vz in verts]
                z_lift, d_margin = (30.0, 100.0) if grp == "Quays" else (10.0, 30.0)
                return all(buf.tris_occluded(wverts, tris, z_lift=z_lift, depth_margin=d_margin) for buf in self.buffers)
        elif grp in ("Houses", "Rocks"):
            pts_local = self._fbx_verts(name, info)
            if pts_local:
                wpts = [(vx * 100.0 * sx * cy + vy * 100.0 * sy * sy_r + ax,
                         vx * 100.0 * sx * sy_r - vy * 100.0 * sy * cy + ay,
                         vz * 100.0 * sz + az + 40.0) for vx, vy, vz in pts_local]
                return all(buf.points_occluded(wpts, depth_margin=60.0) for buf in self.buffers)
        return all(buf.aabb_occluded(lo, hi) for buf in self.buffers)

    def is_door_detail(self, row):
        """True when a door is outside Title frustum, back-facing, or occluded behind waterfront geometry."""
        at = row["at"]
        half = max(150.0, float(row.get("width", 180.0)))
        lo = (at[0] - half, at[1] - half, at[2])
        hi = (at[0] + half, at[1] + half, at[2] + 260.0)
        if not in_title_frustum(lo, hi, self.cams, margin_cm=500.0, cast_shadow=False):
            return True
        nx, ny = math.cos(math.radians(row["yaw"])), math.sin(math.radians(row["yaw"]))
        max_dot = max(
            (nx * (cam["pos"][0] - at[0]) + ny * (cam["pos"][1] - at[1]))
            / max(1e-6, math.hypot(cam["pos"][0] - at[0], cam["pos"][1] - at[1]))
            for cam in self.cams
        )
        if max_dot <= DOOR_FACING_DOT_MIN:
            return True
        if not self.buffers:
            return False
        return all(buf.aabb_occluded(lo, hi, margin_xy=100.0, margin_z=100.0, depth_margin=150.0)
                   for buf in self.buffers)


def build_title_visibility(rows, stock, lots=None, city=None, segment=None, target=None, fbx_root=None):
    """Build deterministic 5-sample Title frustums and conservative depth occluders from solid city cores."""
    d_start, d_end, d_target = title_camera_config()
    seg = segment if segment is not None else (d_start, d_end)
    tgt = target if target is not None else d_target
    cams = title_cameras(seg, tgt, samples=5)
    buffers = [_DepthBuffer(cam) for cam in cams]
    root = Path(fbx_root) if fbx_root is not None else STAGE_DIR
    lot_by_id = {lot["id"]: lot for lot in (lots or ())}
    clot_by_id = {lot["id"]: lot for lot in (city or {}).get("lots", ())}
    _rasterize_terrain_occluders(buffers, stock, root)
    _rasterize_house_occluders(buffers, rows, stock, lot_by_id, clot_by_id)
    _rasterize_wall_occluders(buffers, rows, stock, city)
    return TitleVisibility(seg, cams, buffers, fbx_root=root)


# -- meshes ------------------------------------------------------------------------------------------------------------
def is_detail_placement(row, info, segment, title_view=None):
    """True when a placement is invisible on the Title Screen and safe to defer into L_ShuangjinCrossings_Detail."""
    grp, name = row["group"], row.get("mesh", "")
    if grp == "Landmarks" and name.endswith(LANDMARK_INTERIOR_SUFFIXES):
        return True
    if name.startswith(INDOOR_DEFER_PREFIXES):
        return True
    if grp in INDOOR_ROOM_GROUPS and str(row.get("table", "")).startswith("rooms_"):
        return True
    cull = mesh_cull_cm(row)
    if cull > 0:
        scale = row.get("scale", 1)
        max_scale = max(scale) if isinstance(scale, list) else float(scale)
        radius_cm = 50.0 * max_scale * math.dist(info["min"], info["max"])
        if (point_segment_distance(row["at"], segment[0], segment[1]) - radius_cm) > (cull + DETAIL_CULL_MARGIN_CM):
            return True
    if title_view is None:
        return False
    lo, hi = _world_aabb(row, info)
    cast_shadow = batch_casts_shadow(row)
    if not _in_title_frustum_direct(lo, hi, title_view.cams):
        # Retain off-screen shadow casters without screen-space occlusion testing (their AABB is offscreen by definition).
        return not (cast_shadow and _shadow_in_title_frustum(lo, hi, title_view.cams))
    return title_view.is_placement_occluded(row, info, lo, hi)


def batch_sector(row, info, size):
    if size > 60:
        return (0, 0)
    if row["group"] == "Vista":
        step = VISTA_SECTOR_CM
    elif nanite(info):
        step = NANITE_SECTOR_CM
    else:
        step = HISM_SECTOR_CM
    return tuple(math.floor(v / step) for v in row["at"][:2])


def transform(row):
    scale = row.get("scale", 1)
    scale = (scale,) * 3 if isinstance(scale, (int, float)) else scale
    return ue.Transform(location=ue.Vector(*row["at"]),
                        rotation=ue.Rotator(roll=row.get("roll", 0), pitch=row.get("pitch", 0), yaw=row.get("yaw", 0)),
                        scale=ue.Vector(*scale))


def batch_casts_shadow(row):
    """True when an instanced placement should cast dynamic shadows (drops groundcover and distant hillside forest)."""
    if not bool(row.get("shadow", True)):
        return False
    grp, name = row["group"], row.get("mesh", "")
    if grp == "Vista" and name.startswith("SM_FarTree_") and math.hypot(row["at"][0], row["at"][1]) > 20000:
        return False
    if grp == "Plants":
        if name.startswith(NO_SHADOW_PLANT_PREFIXES):
            return False
        if name.startswith("SM_Forest_"):
            x0, x1, y0, y1 = FOREST_SHADOW_BOX_CM
            dx = max(x0 - row["at"][0], 0.0, row["at"][0] - x1)
            dy = max(y0 - row["at"][1], 0.0, row["at"][1] - y1)
            if math.hypot(dx, dy) > FOREST_SHADOW_PAD_CM:
                return False
    return True


def wind_distance(info, dry=False, group="", name=""):
    """Hero trees sway to 65 m, forest to 45 m, shrubs/hanging cloth to 30 m, grass/low groundcover to 22 m; ivy still."""
    if dry or group == "Vista" or name.startswith(("SM_Litter_", "SM_Ivy_")):
        return 0
    slots = info["slots"]
    if group == "Plants":
        if name.startswith("SM_Shrub_"):
            return 3000
        if name.startswith("SM_Forest_"):
            return 4500
        if name.startswith("SM_Grass_") or set(slots) == {"Grass_Blade"}:
            return 2200
        if any(s.startswith("Leaf_") or s == "Bark" for s in slots) and info["max"][2] - info["min"][2] > 2.5:
            return 6500
        return 2200 if any(s.startswith(PLANT_WINDBLOWN) for s in slots) else 0
    if group in SWAY_PROP_GROUPS and name.startswith(SWAY_PROP_PREFIXES):
        return 3000 if any(s.startswith(WINDBLOWN) for s in slots) else 0
    return 0


def mesh_cull_cm(row):
    cull = int(row.get("cull", CULL_BY_GROUP.get(row["group"], 0)))
    name = row.get("mesh", "")
    for prefix, cap in GROUNDCOVER_CULL_CAP:
        if name.startswith(prefix):
            return cap if cull == 0 or cull > cap else cull
    return cull


def start_cull_cm(name, cull):
    """Smooth 8 m fade-out for capped groundcover; zero lets C++ apply the default 85% fade start."""
    if cull <= 0:
        return 0
    for prefix, _ in GROUNDCOVER_CULL_CAP:
        if name.startswith(prefix):
            return max(0, cull - GROUNDCOVER_FADE_CM)
    return 0


def _spawn_packed_batches(batches, stock, per_owner, prefix, folder="City"):
    grouped = defaultdict(list)
    for key, items in sorted(batches.items()):
        group, name, fair, dark, dry, shadow, solid, cull, sector = key
        grouped[(group, fair)].append((key, items))
    actors_made = components_made = instances_made = 0
    for (group, fair), group_batches in sorted(grouped.items()):
        for chunk_idx, start in enumerate(range(0, len(group_batches), per_owner)):
            chunk = group_batches[start:start + per_owner]
            entries = []
            for local_idx, (key, items) in enumerate(chunk):
                _, name, _, dark, dry, shadow, solid, cull, sector = key
                size = items[0][1]
                options = ue.MurimBatchOptions()
                affect_indirect = group != "Vista" and size > MIN_INDIRECT_SIZE.get(group, 0.7)
                props(options, collision_profile="BlockAll" if solid else "NoCollision", cast_shadow=shadow,
                      dry=dry, dark_windows=dark, wind_distance_cm=wind_distance(stock[name], dry=dry, group=group, name=name),
                      cull_distance_cm=cull, start_cull_distance_cm=start_cull_cm(name, cull),
                      affect_indirect=affect_indirect)
                custom = []
                for row, _ in items:
                    rng = random.Random(f"{name}/{row['at']}")
                    custom += [rng.random(), rng.uniform(.3, .7), rng.random()]
                entry = ue.MurimBatchEntry()
                comp_name = (f"{name}_{sector[0]}_{sector[1]}"
                             + ("_dry" if dry else "") + ("_dark" if dark else "")
                             + ("_fair" if fair else "") + f"_{local_idx}")
                props(entry, component_name=comp_name, mesh=load(f"{MESHES}/{group}/{name}"),
                      transforms=[transform(r) for r, _ in items], custom_data=custom, options=options)
                entries.append(entry)
                instances_made += len(items)
            label = f"{prefix}_{group}" + ("_Fair" if fair else "") + f"_{chunk_idx:03d}"
            container = ue.MurimCityAssemblyLibrary.spawn_instance_container(
                world(), label, f"{folder}/{group}", entries)
            if container is None:
                raise RuntimeError(f"Could not build container {label}")
            container.tags = [group, "MurimFairWeather"] if fair else [group]
            actors_made += 1
            components_made += len(entries)
    return actors_made, components_made, instances_made


def meshes(rows, stock, occupied, title_view=None):
    segment = title_view.segment if title_view is not None else title_camera_segment()
    main_batches, detail_batches, missing = defaultdict(list), defaultdict(list), Counter()
    fixtures = defaultdict(list)
    for row in rows:
        if not exists(f"{MESHES}/{row['group']}/{row['mesh']}"):
            missing[row["mesh"]] += 1
            continue
        info = stock[row["mesh"]]
        cull = mesh_cull_cm(row)
        solid = bool(row.get("solid", True)) and info["collision"] != "none"
        size = max(b - a for a, b in zip(info["min"], info["max"]))
        sector = batch_sector(row, info, size)
        # Only homes and shops carry window paper. A lot nobody sleeps or works in after dark keeps its panes black.
        dark = occupied is not None and row["group"] in ("Houses", "Landmarks") and row.get("owner") not in occupied
        fair = bool(row.get("fair", False))
        shadow = batch_casts_shadow(row)
        key = (row["group"], row["mesh"], fair, dark, bool(row.get("dry", False)), shadow, solid, cull, sector)
        if row.get("table") == "rooms_lanterns":
            # Keep the fixtures with their lights so relight can replace both in one pass.
            fixtures[key].append((row, size))
            continue
        target = detail_batches if is_detail_placement(row, info, segment, title_view) else main_batches
        target[key].append((row, size))

    main_actors, main_comps, main_inst = _spawn_packed_batches(
        main_batches, stock, COMPONENTS_PER_OWNER_MAIN, "City")
    det_actors = det_comps = det_inst = 0
    if detail_batches or fixtures:
        with _in_detail_sublevel():
            det_actors, det_comps, det_inst = _spawn_packed_batches(
                detail_batches, stock, COMPONENTS_PER_OWNER_DETAIL, "Detail")
            if fixtures:
                a, c, n = _spawn_packed_batches(fixtures, stock, COMPONENTS_PER_OWNER_DETAIL, "Fixtures", "Lights")
                det_actors += a
                det_comps += c
                det_inst += n
    log(f"meshes: {main_inst} persistent ({main_comps} comps in {main_actors} containers), "
        f"{det_inst} detail ({det_comps} comps in {det_actors} containers)")
    return missing


# -- doors, berths, shelter --------------------------------------------------------------------------------------------
def _spawn_door(row, leaf_path):
    variant, width = tables.VARIANTS[row["variant"]], float(row["width"])
    sliding, paired = variant == "SlidingLattice", variant in ("DoubleHinged", "CourtyardGate")
    # The actor's +Y is the outside. Hinged leaves start at the jamb on local x = 0 and swing toward -Y, inwards.
    yaw = row["yaw"] - 90.0
    along = ue.Vector(math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), 0)
    origin = ue.Vector(*row["at"]) - along * (0.0 if sliding else width / 2)
    actor = spawn(ue.MurimDoorActor, row["id"], (origin.x, origin.y, origin.z), yaw, "Doors", (variant, row["id"]))
    props(actor, door_id=row["id"], building_id=row["lot"], clear_opening_cm=width,
          hinge_sign=int(row.get("slide", 1)) if sliding else int(row.get("hinge", -1)))
    parts = {c.get_name(): c for c in actor.get_components_by_class(ue.SceneComponent)}
    leaf_mesh = load(leaf_path)
    for side in ("Primary", "Secondary"):
        parts[side + "LeafCollisionBox"].set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
        if side == "Secondary":
            parts["SecondaryLeafPivot"].set_visibility(paired, True)
            if not paired:
                continue
            props(parts["SecondaryLeafPivot"], relative_location=ue.Vector(width, 0, 0),
                  relative_rotation=ue.Rotator(yaw=180))
        leaf = parts[side + "LeafMesh"]
        leaf.set_static_mesh(leaf_mesh)
        leaf.set_visibility(True)
        leaf.set_collision_profile_name("MurimDoorLeaf")
        leaf.set_collision_enabled(ue.CollisionEnabled.QUERY_AND_PHYSICS)


def doors(rows, stock, title_view=None):
    main_rows, detail_rows, missing = [], [], Counter()
    for row in rows:
        leaf_path = f"{MESHES}/{stock[row['leaf']]['group']}/{row['leaf']}"
        if not exists(leaf_path):
            missing[row["leaf"]] += 1
            continue
        bucket = detail_rows if (title_view is not None and title_view.is_door_detail(row)) else main_rows
        bucket.append((row, leaf_path))
    for row, leaf_path in main_rows:
        _spawn_door(row, leaf_path)
    if detail_rows:
        with _in_detail_sublevel():
            for row, leaf_path in detail_rows:
                _spawn_door(row, leaf_path)
    log(f"doors: {len(main_rows)} persistent, {len(detail_rows)} detail")
    return missing


def berths(rows, stock):
    made, missing = 0, Counter()
    for row in rows:
        info = stock[row["mesh"]]
        path = f"{MESHES}/{info['group']}/{row['mesh']}"
        if not exists(path):
            missing[row["mesh"]] += 1
            continue
        size = [(b - a) * 100 for a, b in zip(info["min"], info["max"])]
        actor = spawn(ue.MurimBerthActor, row["id"], row["at"], row.get("yaw", 0), "Berths", ("MurimBerth", row["id"]))
        actor.assign_hull_mesh(load(path))
        ends = [ue.Vector(*row[key]) if key in row else ue.Vector(side * size[0] * .45, 0, info["max"][2] * 60)
                for key, side in (("lineA", -1), ("lineB", 1))]
        actor.set_explicit_socket_overrides(ends[0], ends[1], ue.Vector(0, 0, info["max"][2] * 100))
        place = actor.get_actor_transform()
        shore = [ue.Vector(*row[key]) if key in row else place.transform_location(end * 1.6)
                 for key, end in (("shoreA", ends[0]), ("shoreB", ends[1]))]
        actor.configure_berth(row["id"], WATER_SETTING.get(row.get("water", 1), 1), size[0] / 2, size[1] / 2,
                              max(80.0, size[2]), *shore)
        # The runtime's disc round the hull has no water material. City water draws its own foam.
        actor.get_editor_property("water_disturbance_collar").set_visibility(False)
        for side in ("a", "b"):
            actor.get_editor_property(f"mooring_line_{side}_mesh").set_material(0, load(slot_material("Rope")))
        made += 1
    log(f"berths: {made}")
    return missing


def page_rows(kind):
    """Rows of one kind from the runtime pages, or nothing when the survey has not written them."""
    root = DATA / "ShuangjinBuildings.json"
    if not root.is_file():
        ue.log_warning("[SJX] MISSING Content/Data/Crossings/ShuangjinBuildings.json, so no shelter volumes")
        return []
    out = []
    for part in json.loads(root.read_text(encoding="utf-8"))["parts"]:
        if part["kind"] == kind:
            page = DATA / f"SJ_{kind}_D{part['district']}_{part['page']:02d}.json"
            out += json.loads(page.read_text(encoding="utf-8"))["rows"]
    return out


def shelter(rows, lots):
    """One turned volume per building in Detail, plus cooked cover fallback in Persistent for boot shelter readiness."""
    boxes = []
    if lots:
        with _in_detail_sublevel():
            for lot in lots:
                x, y, z = lot["centerCm"]
                (hx, hy), height = lot["footprintCm"][2], lot["storeys"] * 200.0
                volume = spawn(ue.MurimInteriorShelterVolume, "Dry_" + lot["id"],
                               (x, y, z + height), lot["yawDeg"], "Shelter")
                props(volume, building_id=lot["id"], fog_suppression_alpha=1.0)
                volume.get_component_by_class(ue.BoxComponent).set_box_extent(ue.Vector(hx, hy, height))
    for row in rows:
        lo, hi = ue.Vector(*row["boxCm"][:3]), ue.Vector(*row["boxCm"][3:])
        box = ue.MurimCookedCoverBoxRecord()
        props(box, id=row["id"], min_cm=lo, max_cm=hi)
        boxes.append(box)
    if boxes:
        editor = ue.get_editor_subsystem(ue.EditorActorSubsystem)
        editor.convert_actors([spawn(ue.Actor, "CoverFallback")], ue.MurimCityFallbackDataActor, "")
        keeper = next(a for a in actors() if isinstance(a, ue.MurimCityFallbackDataActor))
        revision = json.loads((DATA / "ShuangjinBuildings.json").read_text(encoding="utf-8"))["revision"]
        props(keeper, data_revision=revision, fallback_cover_boxes=boxes)
    log(f"shelter: {len(lots)} detail building volumes, {len(boxes)} persistent grid boxes")


# -- light, effects, air -----------------------------------------------------------------------------------------------
def paper_lets_light_through():
    """Lumen takes a paper awning for a solid lid. Below it only lamp bounce is left, which stains the wall orange."""
    count = 0
    for actor in actors():
        for comp in actor.get_components_by_class(ue.InstancedStaticMeshComponent):
            mesh = comp.get_editor_property("static_mesh")
            if mesh and mesh.get_name() in PAPER_COVERS:
                props(comp, affect_distance_field_lighting=False, affect_dynamic_indirect_lighting=False)
                count += 1
    log(f"paper covers: {count} batches let the sky through")


def _spawn_point_light(index, row, fill, casts_shadow):
    name = f"{row['kind']}_{row.get('owner', 'City')}_{index}"
    cone = row.get("cone")
    tag = "MurimLowTierInteriorFill" if fill else "MurimUrbanLight"
    if row["kind"] == "Window":
        tag = "MurimWindowLight"
    actor = spawn(ue.SpotLight if cone else ue.PointLight, name, row["at"], 0, f"Lights/{row['kind']}", (tag,))
    comp = actor.light_component
    comp.set_mobility(ue.ComponentMobility.MOVABLE)
    comp.set_cast_shadows(casts_shadow)
    if cone:
        yaw, pitch, outer = cone
        actor.set_actor_rotation(ue.Rotator(yaw=yaw, pitch=pitch), False)
        props(comp, inner_cone_angle=outer * .25, outer_cone_angle=outer, specular_scale=.12)
    reach = min([float(row["radius"])] + [limit for owner, kind, (e, s), limit in SHORT_LAMPS if (
        row.get("owner"), row["kind"]) == (owner, kind) and math.dist(plan_to_ue(e, s, 0)[:2], row["at"][:2]) < 30])
    affect_gi = not fill and row["kind"] != "Hearth"
    affect_refl = not fill and (row["kind"] != "Room" or casts_shadow)
    volumetric = .25 if (casts_shadow and row["kind"] in VOLUMETRIC_LIGHT_KINDS) else 0.0
    props(comp, intensity_units=ue.LightUnits.LUMENS, use_temperature=True,
          temperature=max(MIN_KELVIN, float(row["kelvin"])),
          attenuation_radius=reach, source_radius=max(12.0, float(row.get("sourceRadius", 12))),
          max_draw_distance=float(LIGHT_DRAW_CM[row["kind"]]),
          max_distance_fade_range=LIGHT_FADE_CM.get(row["kind"], 1500.0),
          indirect_lighting_intensity=1.0 if affect_gi else 0.0,
          volumetric_scattering_intensity=volumetric)
    comp.set_affect_global_illumination(affect_gi)
    comp.set_affect_reflection(affect_refl)
    comp.set_light_color(ue.LinearColor(1, 1, 1, 1))
    if "diffuse" in row:
        props(comp, intensity_units=ue.LightUnits.UNITLESS, use_inverse_squared_falloff=False,
              inner_cone_angle=cone[2] * .5, light_falloff_exponent=1.0, specular_scale=0.0)
        comp.set_intensity(row["diffuse"])
    else:
        comp.set_intensity(float(row["lumens"]) * (1.0 if fill else LAMP_SCALE))
    comp.set_visibility(False)  # The clock turns practical lights on.


def lights(rows):
    """Only the 32 strongest nominated lights keep shadows; all practical lights live in Detail (OFF on Title)."""
    ranked = sorted((r for r in rows if r.get("shadow") and r["kind"] in SHADOW_ORDER),
                    key=lambda r: (SHADOW_ORDER.index(r["kind"]), -r["lumens"]))
    shadowed = {id(r) for r in ranked[:MAX_SHADOW_LIGHTS]}
    fills = made = 0
    with _in_detail_sublevel():
        for index, row in enumerate(rows):
            fill = row["kind"] == "Fill"
            if fill and row.get("owner", "City") == "City":
                continue  # An unshadowed lamp in the open street washes whole walls on Low. Its sky light is enough there.
            fills += fill
            if fill and fills > MAX_FILL_LIGHTS:
                continue
            _spawn_point_light(index, row, fill, id(row) in shadowed)
            made += 1
    log(f"lights (detail): {made}, {len(shadowed)} with shadows of {len(ranked)} nominated, "
        f"{min(fills, MAX_FILL_LIGHTS)} Low fills")


def _spawn_effect_batch(kind, cell, start, part, systems):
    arrays = ue.NiagaraDataInterfaceArrayFunctionLibrary
    half = [r.get("extent", (30, 30, 30)) for r in part]
    lo = [min(r["at"][i] - h[i] for r, h in zip(part, half)) for i in range(3)]
    hi = [max(r["at"][i] + h[i] for r, h in zip(part, half)) for i in range(3)]
    centre = [(a + b) / 2 for a, b in zip(lo, hi)]
    actor = spawn(ue.NiagaraActor, f"SJ_{kind}_{cell[0]}_{cell[1]}_{start}", centre, 0, "Effects", ("SJ_" + kind,))
    comp = actor.niagara_component
    props(comp, auto_activate=False)
    comp.set_asset(systems.get(kind) or load(LOCAL_VFX + kind))
    arrays.set_niagara_array_position(comp, "User.SourceLocations", [ue.Vector(*r["at"]) for r in part])
    arrays.set_niagara_array_vector(comp, "User.SourceExtents", [ue.Vector(*h) for h in half])
    comp.set_variable_float("User.SimulationSpeed", 1.0)
    comp.set_variable_float("User.SpawnRateScale", 1.0)
    # Persistent bounds live on the NS_City* system (MurimVfxBuilderLibrary); runtime BindWorldActor tightens per actor.
    comp.set_cull_distance((14000 if kind == "Chimney" else 4500) + math.dist(centre, hi))
    comp.modify()


def effects(rows, systems):
    flames = count = 0
    batches = particles.effect_cells(rows, 2 * SECTOR_CM)
    with _in_detail_sublevel():
        for index, row in enumerate(rows):
            if row["kind"] in ("Hearth", "Beacon"):
                system = "/Game/VFX/NS_" + ("HearthFlame" if row["kind"] == "Hearth" else "BeaconFlame")
                tag = "MurimHearthFlameVfx" if row["kind"] == "Hearth" else "MurimBeaconFlameVfx"
                actor = spawn(ue.NiagaraActor, f"Flame_{index}", row["at"], 0, "Effects", (tag,))
                actor.niagara_component.set_asset(load(system))
                props(actor.niagara_component, auto_activate=False, bounds_scale=2.0)
                actor.niagara_component.set_cull_distance(60000 if row["kind"] == "Beacon" else 6000)
                flames += 1
        for (kind, cell), sites in sorted(batches.items()):
            for start in range(0, len(sites), MAX_EFFECT_SITES):
                _spawn_effect_batch(kind, cell, start, sites[start:start + MAX_EFFECT_SITES], systems)
                count += 1
    log(f"effects (detail): {flames} flames, {sum(map(len, batches.values()))} sites in {count} batches")


def weather(systems):
    """Camera-tracked precipitation and seasonal systems, spawned in Detail (inactive on Title)."""
    with _in_detail_sublevel():
        for name, tag, at in (
                ("ValleyMist", "MurimValleyMist", (-3400, 4700, 80)),
                ("RainPrecipitation", "MurimRainVfx", (0, 0, 2400)),
                ("SnowPrecipitation", "MurimSnowVfx", (0, 0, 1900)),
                ("AutumnLeaves", "MurimAutumnLeavesVfx", (0, 0, 1900)),
                ("SpringBlossomPetals", "MurimBlossomPetalsVfx", (15900, -9500, 3200)),
                ("SunlitMotes", "MurimSunlitMotesVfx", (18000, -17000, 3400)),
                ("Fireflies", "MurimFirefliesVfx", (4600, -3000, 250)),
                ):  # No wind streaks: white lines across the lanes. Cloth, leaves and rain slant show the wind here.
            actor = spawn(ue.NiagaraActor, "NS_" + name, at, 0, "Weather", (tag,))
            actor.niagara_component.set_asset(systems.get(name) or load("/Game/VFX/NS_" + name))
            props(actor.niagara_component, auto_activate=False, bounds_scale=8.0)


def sky(clouds):
    """Authoring values only. The runtime profile in Content/Data/Crossings/Atmosphere.json drives them every tick."""
    for tag, pitch, yaw in (("MurimSun", -35, 158), ("MurimMoon", -30, -40)):
        sun = tag == "MurimSun"
        actor = spawn(ue.DirectionalLight, tag, (0, 0, 9000), 0, "Sky", (tag,))
        comp = actor.light_component
        comp.set_mobility(ue.ComponentMobility.MOVABLE)
        actor.set_actor_rotation(ue.Rotator(pitch=pitch, yaw=yaw), False)
        comp.set_intensity(9.4 if sun else 0.0)
        props(comp, atmosphere_sun_light=sun, atmosphere_sun_light_index=0 if sun else 1, cast_shadows=sun,
              cast_cloud_shadows=False, contact_shadow_length=.02, light_source_angle=.6 if sun else 1.8,
              enable_light_shaft_bloom=False, enable_light_shaft_occlusion=False, shadow_bias=.3, shadow_slope_bias=.4,
              dynamic_shadow_distance_movable_light=40000, dynamic_shadow_cascades=3)
    spawn(ue.SkyAtmosphere, "CitySky", folder="Sky")
    fill = spawn(ue.SkyLight, "CitySkyLight", (0, 0, 6000), folder="Sky").light_component
    fill.set_mobility(ue.ComponentMobility.MOVABLE)
    props(fill, real_time_capture=True, lower_hemisphere_is_black=True, sky_distance_threshold=60000.0,
          indirect_lighting_intensity=1.0, cast_shadows=True, cloud_ambient_occlusion=False,
          occlusion_max_distance=1600.0, contrast=.15, min_occlusion=.04)
    fill.set_intensity(1.0)
    sphere = load("/Engine/EngineSky/SM_SkySphere")
    for mode, radius in (("Visible", 4500000), ("SkyCapture", 4300000)):
        dome = spawn(ue.StaticMeshActor, "NightDome_" + mode, folder="Sky")
        comp = dome.static_mesh_component
        comp.set_static_mesh(sphere)
        comp.set_material(0, load(f"{LEGACY_LIGHTING}/MI_NightSkyDome_{mode}"))
        comp.set_collision_profile_name("NoCollision")
        scale = radius / sphere.get_bounds().box_extent.x
        dome.set_actor_scale3d(ue.Vector(scale, scale, scale))
        props(comp, cast_shadow=False, affect_distance_field_lighting=False, render_in_main_pass=mode == "Visible",
              visible_in_real_time_sky_captures=mode != "Visible")
    cloud = spawn(ue.VolumetricCloud, "CityClouds", folder="Sky").get_component_by_class(ue.VolumetricCloudComponent)
    props(cloud, material=clouds, layer_bottom_altitude=7.0, layer_height=0.7,
          view_sample_count_scale=1.0, reflection_view_sample_count_scale_value=.3)
    fog = spawn(ue.ExponentialHeightFog, "CityHaze", (0, 0, 0), folder="Sky", tags=("MurimHeightFog",)).component
    props(fog, fog_density=.006, fog_height_falloff=.03, start_distance=9000.0, enable_volumetric_fog=True,
          volumetric_fog_distance=20000.0)
    for name, e, s, radius in POCKETS:
        pocket = spawn(ue.LocalFogVolume, "Mist_" + name, plan_to_ue(e, s, .15), folder="Sky", tags=("MurimLocalFog",))
        scale = radius * 100 / 500.0  # The engine sphere has a 500 cm radius at scale 1.
        pocket.set_actor_scale3d(ue.Vector(scale, scale, scale))
        props(pocket.get_component_by_class(ue.LocalFogVolumeComponent), radial_fog_extinction=0.0,
              height_fog_extinction=0.0, height_fog_falloff=100.0 * radius / POCKET_SCALE_HEIGHT_M, fog_phase_g=.35)
    fill.recapture_sky()


def exposure():
    """Constant camera and grade settings. Exposure limits, toe and local contrast belong to the runtime profile."""
    post = spawn(ue.PostProcessVolume, "CityGrade", folder="Sky")
    settings = post.get_editor_property("settings")
    for key, value in dict(
            auto_exposure_method=ue.AutoExposureMethod.AEM_HISTOGRAM, auto_exposure_speed_up=3.0,
            auto_exposure_speed_down=1.2, auto_exposure_low_percent=10.0, auto_exposure_high_percent=90.0,
            indirect_lighting_intensity=1.0, lumen_diffuse_color_boost=1.0, lumen_skylight_leaking=0.0,
            lumen_scene_detail=1.0, lumen_scene_lighting_quality=1.0, lumen_final_gather_quality=1.0,
            local_exposure_detail_strength=1.0, bloom_threshold=-1.0, vignette_intensity=.12,
            motion_blur_amount=.25, motion_blur_max=2.0).items():
        settings.set_editor_property("override_" + key, True)
        settings.set_editor_property(key, value)
    props(post, unbound=True, enabled=True, settings=settings)


def water():
    path = MESHES + "/Engine/SM_CityWater"
    actor = spawn(ue.StaticMeshActor, "CityWater", folder="City", tags=("CityWater",))
    comp = actor.static_mesh_component
    comp.set_static_mesh(load(path))
    if exists(MATERIALS + "/MI_Water"):
        comp.set_material(0, load(MATERIALS + "/MI_Water"))
    comp.set_collision_profile_name("NoCollision")
    props(comp, cast_shadow=False, affect_distance_field_lighting=False)


def views():
    from views import HOME  # The same pose the runtime camera returns to.
    x, y, z, yaw, _ = HOME
    spawn(ue.PlayerStart, "CityStart", (x, y, z), yaw, "Cameras")


def weather_assets(rows):
    """The map and the in-place refresh must build the same weather systems."""
    particles.bank_runoff(rows, 2 * SECTOR_CM, MAX_EFFECT_SITES)
    return sky_material.build(), particles.build_all()


def main():
    for name, enabled in (("MurimCityAssemblyLibrary", hasattr(ue, "MurimCityAssemblyLibrary")),):
        if not enabled:
            raise RuntimeError(f"{name} is not compiled. Run engine/build_cpp.py first.")
    # Everything that can be wrong with the inputs is found before the old map is touched.
    data, problems = tables.read()
    stock, cover, lots, occupied = tables.manifest_rows(), page_rows("Cover"), page_rows("Lots"), tables.occupied_lots()
    city = load_city()
    if len(data["mesh"]) < MIN_PLACEMENTS or not cover or len(lots) != 213:
        raise RuntimeError(f"Refusing to assemble: {len(data['mesh'])} placements, {len(cover)} cover rows, {len(lots)} lots")
    for line in tables.summary(problems):
        ue.log_warning("[SJX] TABLE " + line)
    used = {(r["group"], r["mesh"]) for r in data["mesh"]} | {
        (stock[n]["group"], n) for n in [r["leaf"] for r in data["doors"]] + [r["mesh"] for r in data["berths"]]}
    absent = sorted(name for group, name in used if not exists(f"{MESHES}/{group}/{name}"))
    if problems or absent:
        raise RuntimeError(f"Refusing to assemble: {len(problems)} table faults, {len(absent)} meshes not imported {absent[:12]}")
    clouds, systems = weather_assets(data["effects"])
    title_view = build_title_visibility(data["mesh"], stock, lots=lots, city=city)
    fresh_map()
    sky(clouds)
    exposure()
    water()
    views()
    weather(systems)
    missing = Counter()
    missing += meshes(data["mesh"], stock, occupied, title_view=title_view)
    missing += doors(data["doors"], stock, title_view=title_view)
    missing += berths(data["berths"], stock)
    shelter(cover, lots)
    lights(data["lights"])
    paper_lets_light_through()
    effects(data["effects"], systems)
    ue.SystemLibrary.execute_console_command(world(), "Editor.AsyncAssetCompilationFinishAll")
    ue.MurimCityAssemblyLibrary.set_current_level_to_persistent(world())
    if not ue.MurimCityAssemblyLibrary.save_streaming_sublevels(world()):
        raise RuntimeError("Sublevel save failed")
    if not ue.get_editor_subsystem(ue.LevelEditorSubsystem).save_current_level():
        raise RuntimeError("Map save failed")
    retired = retired_meshes(stock)
    for path in retired:  # Only now, because the map saved before this one still used them.
        ue.EditorAssetLibrary.delete_asset(path)
    if retired:
        log(f"removed {len(retired)} meshes without a manifest row: {', '.join(p.rpartition('/')[2] for p in retired[:20])}")
    particles.cleanup_retired()
    for name, count in missing.most_common(60):
        ue.log_warning(f"[SJX] NOT IMPORTED {name} x{count}")
    log(f"saved {MAP} with {len(actors())} actors")
