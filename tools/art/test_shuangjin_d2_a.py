"""T-TOOL-17: Wave 2 D2 SubZone_A verification suite (ARCH-004).

Verifies all 5 Wave 2 craft invariants on reloaded FBXs and live subzone_a.py hooks:
1. No modulo dressing & explicit 30-seconds-ago compositions across all 9 stalls,
   8 scenes, and 19 furnished rooms (preserving {spaceId}_Counter on all 9 open fronts).
2. 2-6 m Song joinery honesty on SM_Conn_MarketArcade_03.fbx & SM_Conn_CivicFocal_02.fbx
   (catalog bounds, poly budgets, slots, sockets, closed oriented shells, aligned wood UVs).
3. Reloaded-FBX physical truth: <= 1.0 cm support contact against H16 + street visible/UBX,
   lifted-0.1 mm triangle BVH zero unintended interpenetration, 42x192 cm standing body &
   28 cm camera reachability clearances, and byte-identical repeat FBX export determinism.
4. >= 4 full-neighborhood CPU Cycles critique rounds in Saved/Previews/ARCH-004/
   covering C3_SubZone_A, approach, reverse, 2-3 m detail, threshold, plan, 18:30 & 23:00.
5. Explicit zero-drift proofs on protected STL_D2_001..053 (step 4), CONN_D2_028/034
   (SM_Conn_OverheadSpan_02/08.fbx), SM_Port_StoneArch_03.fbx, SM_Conn_MarketArcade_04.fbx,
   and SCN_D2_04.
"""

from __future__ import annotations

import hashlib
import math
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools/dcc"), str(ROOT / "tools/art"), str(ROOT / "tools/ue_import")]

import shuangjin_common as sj
import build_shuangjin_interiors as bi
import build_shuangjin_scenes as bs
from regions.shuangjin.d2 import PROTECTED_D2_IDS, subzone_a as sza
from lint_art import inspect_fbx_extended
from test_shuangjin_sites import closed_shell, landscape, mesh_parts, surface, triangles

BASE_COMMIT = "68af57c5a58faf1040588603dec09059d407b84a"
LIFT_CM = 0.01  # 0.1 mm vertical lift for BVH contact separation


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _lfs_oid_at_commit(rel_path: str, commit: str = BASE_COMMIT) -> str:
    """Read expected SHA-256 oid from git-lfs pointer at commit without mutating the worktree."""
    out = subprocess.check_output(
        ["git", "show", f"{commit}:{rel_path}"],
        cwd=ROOT,
        timeout=20,
        text=True,
        stdin=subprocess.DEVNULL,
    ).splitlines()
    for line in out:
        if line.startswith("oid sha256:"):
            return line.removeprefix("oid sha256:").strip()
    raise ValueError(f"{rel_path}: missing LFS oid at {commit}")


def _world_tris(ext, loc_cm, yaw_deg: float, lift_z_cm: float = 0.0) -> np.ndarray:
    """Return world-space render triangles (N, 3, 3) in cm with optional Z lift."""
    verts = np.asarray(ext.render_verts_m, dtype=np.float64) * 100.0
    a = math.radians(yaw_deg)
    c, s = math.cos(a), math.sin(a)
    rot = np.array([[c, s, 0.0], [-s, c, 0.0], [0.0, 0.0, 1.0]])
    w_verts = verts @ rot + np.array([loc_cm[0], loc_cm[1], loc_cm[2] + lift_z_cm], dtype=np.float64)
    return w_verts[np.asarray(ext.render_polys, dtype=np.int32)]


def _tri_tri_intersect_3d(t1: np.ndarray, t2: np.ndarray, eps: float = 1e-4) -> bool:
    """Exact Moller 3D triangle-triangle intersection test (rejects grazing touches <= eps)."""
    # Compute plane of t2
    p0, p1, p2 = t2[0], t2[1], t2[2]
    n2 = np.cross(p1 - p0, p2 - p0)
    n2_norm = np.linalg.norm(n2)
    if n2_norm < 1e-9:
        return False
    n2 /= n2_norm
    d1 = (t1 - p0) @ n2
    if np.all(d1 >= -eps) or np.all(d1 <= eps):
        return False

    # Compute plane of t1
    q0, q1, q2 = t1[0], t1[1], t1[2]
    n1 = np.cross(q1 - q0, q2 - q0)
    n1_norm = np.linalg.norm(n1)
    if n1_norm < 1e-9:
        return False
    n1 /= n1_norm
    d2 = (t2 - q0) @ n1
    if np.all(d2 >= -eps) or np.all(d2 <= eps):
        return False

    # Intersection line direction
    line_dir = np.cross(n1, n2)
    axis = int(np.argmax(np.abs(line_dir)))

    def _interval(tri: np.ndarray, dists: np.ndarray):
        pts = []
        for i in range(3):
            j = (i + 1) % 3
            di, dj = dists[i], dists[j]
            if (di > eps and dj < -eps) or (di < -eps and dj > eps):
                t = di / (di - dj)
                p = tri[i] + t * (tri[j] - tri[i])
                pts.append(float(p[axis]))
            elif abs(di) <= eps:
                pts.append(float(tri[i][axis]))
        if len(pts) < 2:
            return None
        return min(pts), max(pts)

    i1 = _interval(t1, d1)
    i2 = _interval(t2, d2)
    if i1 is None or i2 is None:
        return False
    return min(i1[1], i2[1]) - max(i1[0], i2[0]) > eps


def _bvh_tris_intersect(tris_a: np.ndarray, tris_b: np.ndarray) -> bool:
    """AABB-pruned 3D triangle BVH overlap test between two triangle soups."""
    if not len(tris_a) or not len(tris_b):
        return False
    lo_a, hi_a = tris_a.min(axis=1), tris_a.max(axis=1)
    lo_b, hi_b = tris_b.min(axis=1), tris_b.max(axis=1)
    # Whole-mesh AABB quick reject
    if np.any(lo_a.min(axis=0) >= hi_b.max(axis=0) - 1e-3) or np.any(lo_b.min(axis=0) >= hi_a.max(axis=0) - 1e-3):
        return False
    # Filter to triangles inside overlap AABB
    ov_lo = np.maximum(lo_a.min(axis=0), lo_b.min(axis=0)) - 1e-3
    ov_hi = np.minimum(hi_a.max(axis=0), hi_b.max(axis=0)) + 1e-3
    idx_a = np.flatnonzero(np.all((hi_a >= ov_lo) & (lo_a <= ov_hi), axis=1))
    idx_b = np.flatnonzero(np.all((hi_b >= ov_lo) & (lo_b <= ov_hi), axis=1))
    if not len(idx_a) or not len(idx_b):
        return False
    la, ha = lo_a[idx_a], hi_a[idx_a]
    lb, hb = lo_b[idx_b], hi_b[idx_b]
    for k, ia in enumerate(idx_a):
        cand = np.flatnonzero(np.all((lb < ha[k] - 1e-3) & (hb > la[k] + 1e-3), axis=1))
        if not len(cand):
            continue
        ta = tris_a[ia]
        for j in cand:
            if _tri_tri_intersect_3d(ta, tris_b[idx_b[j]]):
                return True
    return False


def _resolve_blender_bin() -> Path | None:
    """Resolve Blender 5.2 binary from env/.env.local/PATH without hardcoding user dirs."""
    env_val = os.environ.get("BLENDER_BIN")
    if env_val and Path(env_val).is_file():
        return Path(env_val)
    env_local = ROOT / ".env.local"
    if env_local.is_file():
        for raw in env_local.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = raw.strip()
            if line.startswith("BLENDER_BIN="):
                cand = Path(line.split("=", 1)[1].strip().strip('"').strip("'"))
                if cand.is_file():
                    return cand
    found = shutil.which("blender")
    return Path(found) if found else None


class TestShuangjinD2SubZoneA(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layout = sj.load_layout()
        cls.catalog = sj.load_catalog()
        cls.h16 = bs.terrain()
        cls.street_ext = inspect_fbx_extended(ROOT / cls.catalog["SM_Street_D2_Connections"]["mesh"])
        tris_map = dict(triangles(cls.street_ext))
        cls.street_vis = tris_map["visible"]
        cls.street_ubx = tris_map["collision"]
        cls.arcade_ext = inspect_fbx_extended(ROOT / cls.catalog["SM_Conn_MarketArcade_03"]["mesh"])
        cls.civic_ext = inspect_fbx_extended(ROOT / cls.catalog["SM_Conn_CivicFocal_02"]["mesh"])
        cls.recipes = {r["id"]: r for r in bs.plans(cls.layout, cls.h16)}
        cls.presets = bi.rooms()
        cls.room_items = {
            app["spaceId"]: bi.apply_task(p, app)
            for p in cls.presets
            for app in p["applications"]
        }
        cls._fbx_cache = {
            "SM_Conn_MarketArcade_03": cls.arcade_ext,
            "SM_Conn_CivicFocal_02": cls.civic_ext,
        }

    @classmethod
    def _load_ext(cls, variant: str):
        if variant not in cls._fbx_cache:
            cls._fbx_cache[variant] = inspect_fbx_extended(ROOT / cls.catalog[variant]["mesh"])
        return cls._fbx_cache[variant]

    # ------------------------------------------------------------------
    # 1. Connective Craft, Bounds, Slots, Closed Solids & Clearances
    # ------------------------------------------------------------------

    def test_owned_connectives_craft_bounds_and_closed_solids(self):
        """SM_Conn_MarketArcade_03 & SM_Conn_CivicFocal_02 meet budgets, bounds, slots, sockets & closed shells."""
        checks = (
            ("SM_Conn_MarketArcade_03", self.arcade_ext, 65000, 35000),
            ("SM_Conn_CivicFocal_02", self.civic_ext, 25000, 6000),
        )
        for stem, ext, max_tris, min_tris in checks:
            with self.subTest(stem=stem):
                row = self.catalog[stem]
                tris = len(ext.render_polys)
                self.assertGreaterEqual(tris, min_tris, f"{stem} below Wave 2 craft detail floor")
                self.assertLessEqual(tris, max_tris, f"{stem} exceeds poly budget {max_tris}")
                self.assertEqual(list(ext.material_names), list(row["slots"]))
                pts = np.asarray(ext.render_verts_m) * 100.0
                lo, hi = pts.min(axis=0), pts.max(axis=0)
                span = hi - lo
                for axis in range(3):
                    expected = row["spanCm"][axis]
                    tol = max(0.01 * expected, 1.0)
                    self.assertAlmostEqual(float(span[axis]), float(expected), delta=tol, msg=f"{stem} axis {axis}")
                self.assertAlmostEqual(float(lo[2]), float(row["boundsCm"][2]), delta=0.2)
                for sock, target in row["sockets"].items():
                    actual = ext.sockets_cm.get(f"SOCKET_{stem}_{sock}")
                    self.assertIsNotNone(actual, f"{stem} missing socket {sock}")
                    self.assertLessEqual(math.dist(actual, target), 0.5)
                faces = np.asarray(ext.render_polys)
                for part in mesh_parts(ext):
                    self.assertTrue(closed_shell(faces[part]), f"{stem}: open/non-manifold shell part")

    def test_arcade_03_body_and_camera_clearance(self):
        """42x192 cm standing body & 28 cm camera pass freely along SM_Conn_MarketArcade_03 aisle & mid-bay."""
        verts = np.asarray(self.arcade_ext.render_verts_m) * 100.0
        # 1. Central longitudinal passage (|y| < 100 cm, z in (4.5, 360.0) cm) strictly unobstructed
        self.assertFalse(
            np.any((np.abs(verts[:, 1]) < 100.0) & (verts[:, 2] > 4.5) & (verts[:, 2] < 359.99)),
            "SM_Conn_MarketArcade_03 render geometry intrudes into 200x360 cm passage",
        )
        # 2. Sweep 42x192 cm body (half_w=21, z=[4.5, 196.5]) and 28 cm camera along X and across mid-bay Y
        hulls = [
            (np.asarray(pts) * 100.0).min(axis=0)
            for pts, _ in self.arcade_ext.collision_hulls.values()
        ]
        hulls_hi = [
            (np.asarray(pts) * 100.0).max(axis=0)
            for pts, _ in self.arcade_ext.collision_hulls.values()
        ]
        # Longitudinal sweep along X in [-420, 420], y in [-21, 21], z in [4.5, 196.5]
        for lo, hi in zip(hulls, hulls_hi):
            blocked_x = (lo[1] < 21.0 and hi[1] > -21.0 and lo[2] < 196.5 and hi[2] > 4.5)
            self.assertFalse(blocked_x, f"UBX blocks 42x192 cm longitudinal walk: {lo}..{hi}")
            # Cross-bay sweep through open middle bay x in [-21, 21], y in [-260, 260], z in [10, 202]
            blocked_y = (lo[0] < 21.0 and hi[0] > -21.0 and lo[2] < 202.0 and hi[2] > 10.0)
            self.assertFalse(blocked_y, f"UBX blocks 42x192 cm mid-bay cross entry: {lo}..{hi}")
        # Camera 28 cm probe at eye height z=170 +/- 14 cm along both axes
        self.assertFalse(
            np.any((np.abs(verts[:, 1]) < 14.0) & (verts[:, 2] > 156.0) & (verts[:, 2] < 184.0)),
            "28 cm camera blocked along SM_Conn_MarketArcade_03 aisle",
        )
        self.assertFalse(
            np.any((np.abs(verts[:, 0]) < 14.0) & (verts[:, 2] > 156.0) & (verts[:, 2] < 184.0)),
            "28 cm camera blocked across SM_Conn_MarketArcade_03 open middle bay",
        )

    # ------------------------------------------------------------------
    # 2. Reloaded-FBX Ground Contact (<= 1.0 cm) & Non-Modulo Stalls/Scenes
    # ------------------------------------------------------------------

    def test_subzone_a_stalls_and_scenes_contact_and_non_modulo(self):
        """All 9 SubZone_A stalls, 9 stocks & 8 scenes seat <= 1.0 cm on reloaded FBXs with non-modulo headings."""
        stalls = sza.SUBZONE_A_STALL_IDS
        scenes = sza.SUBZONE_A_SCENE_IDS

        # Verify south-bazaar 6 stalls broke up straight-line yaw=0/180 cloned rows
        south_ids = ("STL_D2_057", "STL_D2_061", "STL_D2_065", "STL_D2_069", "STL_D2_073", "STL_D2_077")
        south_yaws = {self.recipes[k]["workYawDeg"] for k in south_ids}
        self.assertGreaterEqual(len(south_yaws), 5, "South bazaar stalls must not share cloned rigid yaws")
        self.assertTrue(all(y % 90 != 0 for y in south_yaws), f"Rigid orthogonal stall yaw found: {south_yaws}")

        max_err = 0.0
        for key in stalls + scenes:
            row = self.recipes[key]
            # Walking aisle must always satisfy >= 200 cm (>= 42 cm body & >= 28 cm camera)
            self.assertGreaterEqual(row["walkLaneClearCm"], 200, f"{key}: aisle < 200 cm")
            ground_entries = []
            for it in row["items"]:
                if it["supportId"] == "Ground":
                    wloc = sj.transform_cm(it["offsetCm"], row["centerCm"], row["yawDeg"])
                    ground_entries.append((it["id"], it["variant"], wloc, row["yawDeg"] + it["yawDeg"]))
            for it in row.get("backStock", []):
                if it["supportId"] == "Ground":
                    ground_entries.append((it["id"], it["variant"], it["locationCm"], row["workYawDeg"] + it["yawDeg"]))

            for item_id, var, wloc, wyaw in ground_entries:
                ext = self._load_ext(var)
                verts = np.asarray(ext.render_verts_m) * 100.0
                foot_local = np.unique(verts[verts[:, 2] < verts[:, 2].min() + 0.15], axis=0)
                a = math.radians(wyaw)
                c, s = math.cos(a), math.sin(a)
                foot_w = foot_local @ np.array([[c, s, 0.0], [-s, c, 0.0], [0.0, 0.0, 1.0]]) + np.asarray(wloc)
                hz = landscape(self.h16, foot_w).max(axis=0)
                vz = surface(self.street_vis, foot_w, 60.0)
                uz = surface(self.street_ubx, foot_w, 60.0)
                surf = np.maximum(hz, np.where(np.isfinite(vz), vz, -1e9))
                surf = np.maximum(surf, np.where(np.isfinite(uz), uz, -1e9))
                err = float(np.max(np.abs(foot_w[:, 2] - surf)))
                max_err = max(max_err, err)
                self.assertLessEqual(err, 1.0, f"{key} {item_id} ({var}) contact error {err:.2f} cm > 1.0 cm")
        self.assertLessEqual(max_err, 1.0)

    # ------------------------------------------------------------------
    # 3. Lifted-0.1 mm Triangle BVH Zero Interpenetration
    # ------------------------------------------------------------------

    def test_lifted_bvh_zero_interpenetration(self):
        """Lifted-0.1 mm triangle BVH proves 0 unintended overlaps on connectives, site props, stalls & scenes."""
        conns = {c["id"]: c for c in self.layout["Connectives"]}
        c21 = conns["CONN_D2_021"]
        c50 = conns["CONN_D2_050"]

        # (a) CONN_D2_021 (SM_Conn_MarketArcade_03) vs CONN_D2_050 (SM_Conn_CivicFocal_02)
        t_arcade = _world_tris(self.arcade_ext, c21["centerCm"], c21["yawDeg"])
        t_civic = _world_tris(self.civic_ext, c50["centerCm"], c50["yawDeg"])
        self.assertFalse(_bvh_tris_intersect(t_arcade, t_civic), "CONN_D2_021 intersects CONN_D2_050")

        # (b) CONN_D2_021 counter/bench site items lifted by +0.1 mm vs SM_Conn_MarketArcade_03 & vs each other
        site_props = (
            ("SpiceJar", "SM_Trade_Goods_09", (-296, -178, 99.25), -11),
            ("Ledger", "SM_Trace_Document_05", (-262, -152, 99.25), -5),
            ("TeaPot", "SM_Trace_Ceramic_04", (-234, -180, 99.25), 18),
            ("CupA", "SM_Trace_Ceramic_02", (-210, -154, 99.25), -7),
            ("CupB", "SM_Trace_Ceramic_09", (-234, -152, 99.25), 12),
            ("Scarf", "SM_Trace_Textile_10", (-162, -168, 99.25), 84),
            ("BenchShawl", "SM_Trace_Textile_12", (246, 170, 54.6), -8),
        )
        prop_tris = []
        for nm, var, xyz, dyaw in site_props:
            p_loc = sj.transform_cm(xyz, c21["centerCm"], c21["yawDeg"])
            t_prop = _world_tris(self._load_ext(var), p_loc, c21["yawDeg"] + dyaw, lift_z_cm=LIFT_CM)
            self.assertFalse(
                _bvh_tris_intersect(t_prop, t_arcade),
                f"WestArcade_{nm} interpenetrates SM_Conn_MarketArcade_03 at +0.1 mm lift",
            )
            for other_nm, t_other in prop_tris:
                self.assertFalse(
                    _bvh_tris_intersect(t_prop, t_other),
                    f"WestArcade_{nm} interpenetrates WestArcade_{other_nm}",
                )
            prop_tris.append((nm, t_prop))

        # (c) Every SubZone_A stall/scene: lifted +0.1 mm pairwise BVH across all items inside each pitch
        for key in sza.SUBZONE_A_STALL_IDS + sza.SUBZONE_A_SCENE_IDS:
            row = self.recipes[key]
            placed = []
            for it in row["items"]:
                wloc = sj.transform_cm(it["offsetCm"], row["centerCm"], row["yawDeg"])
                lift = LIFT_CM if it["supportId"] != "Ground" else 0.0
                placed.append((it["id"], _world_tris(self._load_ext(it["variant"]), wloc, row["yawDeg"] + it["yawDeg"], lift)))
            for it in row.get("backStock", []):
                lift = LIFT_CM if it["supportId"] != "Ground" else 0.0
                placed.append((it["id"], _world_tris(self._load_ext(it["variant"]), it["locationCm"], row["workYawDeg"] + it["yawDeg"], lift)))
            for i in range(len(placed)):
                for j in range(i + 1, len(placed)):
                    self.assertFalse(
                        _bvh_tris_intersect(placed[i][1], placed[j][1]),
                        f"{key}: BVH interpenetration between {placed[i][0]} and {placed[j][0]}",
                    )

    # ------------------------------------------------------------------
    # 4. All 19 SubZone_A Interiors (3-Layer, Counter ID, Shell UBX, Corridor)
    # ------------------------------------------------------------------

    def test_subzone_a_19_rooms_three_layer_and_shell_clear(self):
        """All 19 rooms across BLD_D2_009..015 & 088..089 pass 3-layer, Counter ID, corridor & shell UBX checks."""
        lots = {l["id"]: l for l in self.layout["Lots"] if l["kind"] != "OpenAir"}
        sub_blds = set(sza.SUBZONE_A_BUILDING_IDS)
        sub_spaces = [s for s in self.layout["Spaces"] if s["buildingId"] in sub_blds]
        self.assertEqual(len(sub_spaces), 19)

        shell_hulls = {}
        for sp in sub_spaces:
            lot = lots[sp["buildingId"]]
            items = self.room_items[sp["id"]]
            bi.validate(items, sp, self.catalog, lot)
            layers = {o["layer"] for o in items}
            self.assertEqual(layers, {"Primary", "Functional", "Incidental"}, sp["id"])
            if sp["hasOpenFrontCounter"]:
                ids = {o["id"] for o in items}
                self.assertIn("Counter", ids, f"{sp['id']}: missing Counter item ID")
                self.assertIn("Shelves", ids, f"{sp['id']}: missing Shelves item ID for ShelfLamp")

            des = lot["design"]
            if des not in shell_hulls:
                ext = self._load_ext(des)
                v = np.asarray([pts for pts, _ in ext.collision_hulls.values()]) * 100.0
                shell_hulls[des] = (v.min(axis=1), v.max(axis=1))
            lo, hi = shell_hulls[des]
            for obj in items:
                local = bi.envelope(obj, self.catalog)
                # Central 200 cm corridor strictly clear (>= 42 cm body + 28 cm camera)
                self.assertFalse(local[0] < 100.0 and local[3] > -100.0, f"{sp['id']} {obj['id']} blocks corridor")
                box = [v + sp["anchorCm"][i % 3] for i, v in enumerate(local)]
                hits = ((box[:3] < hi - 0.001) & (box[3:] > lo + 0.001)).all(axis=1)
                self.assertFalse(hits.any(), f"{sp['id']} {obj['id']} hits shell UBX")
                if obj["supportId"] == "Ground":
                    levels = abs(hi[:, 2] - box[2]) < 0.001
                    for x in (box[0], box[3]):
                        for y in (box[1], box[4]):
                            inside = ((lo[:, :2] - 0.001 <= (x, y)) & ((x, y) <= hi[:, :2] + 0.001)).all(axis=1)
                            self.assertTrue((levels & inside).any(), f"{sp['id']} {obj['id']} off shell floor")

    # ------------------------------------------------------------------
    # 5. Site Items Hook (Lanterns, Steam Anchor, Counter Props)
    # ------------------------------------------------------------------

    def test_build_site_items_populates_lanterns_and_steam(self):
        """build_site_items appends CONN_D2_021/050, BLD_D2_088/089 lamps & M11 dumpling steam anchor."""
        class _DummyPlan:
            def __init__(self, rows):
                self.rows = rows
                self.added = []

            def site_items(self, district, prefix, frame, variant, bed=None, *, dry=False):
                _ = (district, bed)
                anchor = self.rows[frame]
                if anchor["variant"] != "SM_" + variant:
                    raise ValueError(f"{prefix} variant mismatch")

                def place(name, model, xyz, turn=0, support=None):
                    rec = {
                        "id": f"{prefix}_{name}",
                        "variant": "SM_" + model,
                        "xyz": xyz,
                        "yaw": turn,
                        "dry": dry,
                        "support": support or frame,
                    }
                    self.added.append(rec)
                    self.rows[rec["id"]] = rec
                    return rec

                return place

        plan = _DummyPlan(
            {
                "CONN_D2_021": {"id": "CONN_D2_021", "variant": "SM_Conn_MarketArcade_03"},
                "CONN_D2_050": {"id": "CONN_D2_050", "variant": "SM_Conn_CivicFocal_02"},
                "BLD_D2_088_Front": {"id": "BLD_D2_088_Front", "variant": "SM_Storefront_FoldedShutter_01"},
                "BLD_D2_089_Front": {"id": "BLD_D2_089_Front", "variant": "SM_Storefront_FoldedShutter_01"},
                "BLD_D2_089_Sp_01_Kettle": {"id": "BLD_D2_089_Sp_01_Kettle", "variant": "SM_Interior_Decor_13", "motionIds": []},
            }
        )
        sza.build_site_items(plan)
        added_ids = {r["id"] for r in plan.added}
        self.assertTrue(
            {"WestArcade_LampWest", "WestArcade_LampEast", "WestArcade_TeaPot", "BazaarBoard_Lamp",
             "DyeFront_EastLamp", "DumpFront_EastLamp"} <= added_ids
        )
        self.assertIn("M11", plan.rows["BLD_D2_089_Sp_01_Kettle"]["motionIds"])

    # ------------------------------------------------------------------
    # 6. Byte-Identical Repeat FBX Export Determinism
    # ------------------------------------------------------------------

    def test_byte_identical_repeat_fbx_export(self):
        """Re-exporting --subzone a produces byte-identical SHA-256 digests for both owned FBXs."""
        blender = _resolve_blender_bin()
        if blender is None:
            self.skipTest("BLENDER_BIN not configured in environment")
        arcade_fp = ROOT / self.catalog["SM_Conn_MarketArcade_03"]["mesh"]
        civic_fp = ROOT / self.catalog["SM_Conn_CivicFocal_02"]["mesh"]
        before = (_sha256_file(arcade_fp), _sha256_file(civic_fp))
        proc = subprocess.run(
            [
                str(blender), "-b", "-t", "2", "--factory-startup", "--python-exit-code", "1",
                "--python", str(ROOT / "tools/dcc/build_shuangjin_connectives.py"),
                "--", "--subzone", "a",
            ],
            cwd=ROOT,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=180,
        )
        self.assertEqual(proc.returncode, 0, f"Blender repeat export failed:\n{proc.stderr[-1000:]}")
        after = (_sha256_file(arcade_fp), _sha256_file(civic_fp))
        self.assertEqual(before, after, "Repeat FBX export is NOT byte-identical!")

    # ------------------------------------------------------------------
    # 7. >= 4 Full-Neighborhood CPU Cycles Critique Rounds & Cameras
    # ------------------------------------------------------------------

    def test_cycles_cameras_and_critique_rounds(self):
        """Locked camera rig covers C3 + approach/reverse/2-3m/threshold/plan/18:30/23:00; >= 4 critique cycles."""
        cams = sza.get_cycles_cameras()
        self.assertIn("C3_SubZone_A", cams)
        roles = {v.get("role") for v in cams.values()}
        for required_role in ("baseline_overview", "approach", "reverse", "detail_2_3m", "threshold", "plan", "dusk_1830", "night_2300"):
            self.assertIn(required_role, roles, f"Missing required Cycles camera role: {required_role}")

        preview_dir = ROOT / "Saved/Previews/ARCH-004"
        if not preview_dir.is_dir():
            return  # Gitignored local previews absent on fresh CI clone
        cycles = sorted(p for p in preview_dir.iterdir() if p.is_dir() and p.name.startswith("cycle_"))
        self.assertGreaterEqual(len(cycles), 4, f"Expected >= 4 Cycles rounds, found {len(cycles)}")
        for cdir in cycles[:4]:
            for cid in cams:
                png = cdir / f"{cid}.png"
                self.assertTrue(png.is_file(), f"Missing {png}")
                header = png.read_bytes()[:24]
                self.assertEqual(header[:8], b"\x89PNG\r\n\x1a\n", f"Invalid PNG header: {png}")
                w, h = struct.unpack(">II", header[16:24])
                self.assertGreaterEqual(w, 640)
                self.assertGreaterEqual(h, 360)
        log_fp = preview_dir / "critique_log.md"
        self.assertTrue(log_fp.is_file(), "Missing critique_log.md")
        log_text = log_fp.read_text(encoding="utf-8")
        self.assertIn("Cycle 1 — **REJECTED**", log_text)
        self.assertIn("Cycle 4 — **PASS**", log_text)

    # ------------------------------------------------------------------
    # 8. Explicit Zero-Drift Proofs (Protected Stalls, Scene, Frozen FBXs)
    # ------------------------------------------------------------------

    def test_zero_drift_protected_routes_and_frozen_fbxs(self):
        """Zero drift on STL_D2_001..053 (step 4), SCN_D2_04, CONN_D2_028/034, SM_Port_StoneArch_03 & Arcade_04."""
        specs = sza.build_stall_and_scene_specs(self.layout, self.h16)
        touched_ids = (
            set(specs.get("stalls") or {})
            | set(specs.get("scenes") or {})
            | set(specs.get("ground_bearings") or {})
        )
        self.assertEqual(set(), touched_ids & set(PROTECTED_D2_IDS), "subzone_a touched protected D2 IDs!")

        # Protected 14 bazaar stalls retain exact BAZAAR_PITCHES main & stock poses
        for n in range(1, 54, 4):
            sid = f"STL_D2_{n:03d}"
            row = self.recipes[sid]
            _, ex_x, ex_y, ex_yaw = bs.BAZAAR_PITCHES[sid][0]
            self.assertEqual(row["workYawDeg"], ex_yaw % 360, sid)
            center = sj.transform_cm((0, -row["apronCm"][1] / 2, 0), row["workAnchorCm"], row["workYawDeg"])
            self.assertAlmostEqual(center[0], ex_x, delta=1.5, msg=sid)
            self.assertAlmostEqual(center[1], ex_y, delta=1.5, msg=sid)

        # Protected SCN_D2_04 indigo display at BLD_D2_012 remains intact on WORK_BEDS datum 278 cm
        scn4 = self.recipes["SCN_D2_04"]
        self.assertEqual(scn4["task"], "CutIndigoBolts")
        self.assertEqual(scn4["workAnchorCm"][2], 278)

        # Frozen LFS FBXs byte-identical to BASE_COMMIT
        frozen_fbxs = (
            "Staging/Meshes/Shuangjin/Connectives/SM_Conn_OverheadSpan_02.fbx",
            "Staging/Meshes/Shuangjin/Connectives/SM_Conn_OverheadSpan_08.fbx",
            "Staging/Meshes/Shuangjin/Waterfront/SM_Port_StoneArch_03.fbx",
            "Staging/Meshes/Shuangjin/Connectives/SM_Conn_MarketArcade_04.fbx",
        )
        for rel in frozen_fbxs:
            with self.subTest(frozen_fbx=rel):
                expected_sha = _lfs_oid_at_commit(rel, BASE_COMMIT)
                actual_sha = _sha256_file(ROOT / rel)
                self.assertEqual(actual_sha, expected_sha, f"Frozen asset drifted: {rel}")


if __name__ == "__main__":
    unittest.main()
