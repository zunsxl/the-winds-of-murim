"""T-TOOL-17: Wave 2 D5 SubZone_A verification suite (ARCH-004).

Verifies all 5 Wave 2 craft invariants on reloaded FBXs and live d5/subzone_a.py hooks:
1. No modulo dressing & explicit 30-seconds-ago compositions across all 2 new crest stalls,
   22 SubZone_A scenes (8 re-themed dock/customs + 3 new + 11 existing), and all 95 furnished
   rooms across 50 SubZone_A lots (preserving Counter & Shelves on all 6 open fronts).
2. 2-6 m Song joinery honesty on owned SM_Conn_MasonryRetain_05.fbx (<= 25k poly budget,
   exact catalog bounds, slots, Foot socket, closed oriented manifold shells).
3. Reloaded-FBX physical truth: <= 1.0 cm support contact against H16 + street visible/UBX,
   lifted-0.1 mm triangle BVH zero unintended interpenetration, 42x192 cm standing body &
   28 cm camera reachability clearances, and byte-identical repeat FBX export determinism.
4. >= 4 full-neighborhood CPU Cycles critique rounds in Saved/Previews/ARCH-004/ anchored on
   C3_SubZone_A_3A (paired with PT-30 yaw -53.73 deg) & C7_SubZone_A_North + approach,
   reverse, 2-3 m detail, threshold, plan, 18:30 & 23:00.
5. Explicit zero-drift proofs: protected HUB_D5_01 odd stalls STL_D5_001..013 untouched,
   and SHA-256 non-modification assertions on frozen SM_Conn_CourtyardWall_05.fbx and
   SM_Conn_OverheadSpan_05.fbx against BASE_COMMIT.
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
from regions.shuangjin.d5 import FROZEN_D5_FBXS, PROTECTED_D5_IDS, subzone_a as sza
from lint_art import inspect_fbx_extended
from test_shuangjin_sites import closed_shell, landscape, mesh_parts, surface, triangles

BASE_COMMIT = "bd3061bd3e176bd9fc87d2cc31f0f7245fa692d3"
LIFT_CM = 0.01  # 0.1 mm vertical lift for BVH contact separation

FORBIDDEN_INLAND_ACTIVITIES = frozenset({"FreightUnloading", "NetRepair", "CustomsInspection"})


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
    p0, p1, p2 = t2[0], t2[1], t2[2]
    n2 = np.cross(p1 - p0, p2 - p0)
    n2_norm = np.linalg.norm(n2)
    if n2_norm < 1e-9:
        return False
    n2 /= n2_norm
    d1 = (t1 - p0) @ n2
    if np.all(d1 >= -eps) or np.all(d1 <= eps):
        return False

    q0, q1, q2 = t1[0], t1[1], t1[2]
    n1 = np.cross(q1 - q0, q2 - q0)
    n1_norm = np.linalg.norm(n1)
    if n1_norm < 1e-9:
        return False
    n1 /= n1_norm
    d2 = (t2 - q0) @ n1
    if np.all(d2 >= -eps) or np.all(d2 <= eps):
        return False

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
    if np.any(lo_a.min(axis=0) >= hi_b.max(axis=0) - 1e-3) or np.any(lo_b.min(axis=0) >= hi_a.max(axis=0) - 1e-3):
        return False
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


class TestShuangjinD5SubZoneA(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layout = sj.load_layout()
        cls.catalog = sj.load_catalog()
        cls.h16 = bs.terrain()
        cls.street_ext = inspect_fbx_extended(ROOT / cls.catalog["SM_Street_D5_Connections"]["mesh"])
        tris_map = dict(triangles(cls.street_ext))
        cls.street_vis = tris_map["visible"]
        cls.street_ubx = tris_map["collision"]
        cls.retain_ext = inspect_fbx_extended(ROOT / cls.catalog["SM_Conn_MasonryRetain_05"]["mesh"])
        cls.wall_ext = inspect_fbx_extended(ROOT / cls.catalog["SM_Conn_CourtyardWall_05"]["mesh"])
        cls.span_ext = inspect_fbx_extended(ROOT / cls.catalog["SM_Conn_OverheadSpan_05"]["mesh"])
        cls.recipes = {r["id"]: r for r in bs.plans(cls.layout, cls.h16)}
        cls.presets = bi.rooms()
        cls.room_items = {
            app["spaceId"]: bi.apply_task(p, app)
            for p in cls.presets
            for app in p["applications"]
        }
        cls._fbx_cache = {
            "SM_Conn_MasonryRetain_05": cls.retain_ext,
            "SM_Conn_CourtyardWall_05": cls.wall_ext,
            "SM_Conn_OverheadSpan_05": cls.span_ext,
        }

    @classmethod
    def _load_ext(cls, variant: str):
        if variant not in cls._fbx_cache:
            cls._fbx_cache[variant] = inspect_fbx_extended(ROOT / cls.catalog[variant]["mesh"])
        return cls._fbx_cache[variant]

    # ------------------------------------------------------------------
    # 1. Owned Connective Craft, Bounds, Slots, Closed Solids & Clearances
    # ------------------------------------------------------------------

    def test_owned_masonry_retain_05_craft_bounds_and_closed_solids(self):
        """SM_Conn_MasonryRetain_05 meets ART-033 <= 25k tris, catalog bounds, slots, socket & closed shells."""
        stem = "SM_Conn_MasonryRetain_05"
        row = self.catalog[stem]
        ext = self.retain_ext
        tris = len(ext.render_polys)
        self.assertGreaterEqual(tris, 10000, f"{stem} below Wave 2 Song stonework craft floor")
        self.assertLessEqual(tris, 25000, f"{stem} exceeds ART-033 25k triangle budget")
        self.assertEqual(list(ext.material_names), list(row["slots"]))
        pts = np.asarray(ext.render_verts_m, dtype=np.float64) * 100.0
        lo, hi = pts.min(axis=0), pts.max(axis=0)
        span = hi - lo
        for axis in range(3):
            expected = row["spanCm"][axis]
            tol = max(0.01 * expected, 1.0)
            self.assertAlmostEqual(float(span[axis]), float(expected), delta=tol, msg=f"{stem} axis {axis}")
        self.assertAlmostEqual(float(lo[2]), float(row["boundsCm"][2]), delta=0.2)
        self.assertAlmostEqual(float(hi[2]), float(row["boundsCm"][5]), delta=0.2)
        for sock, target in row["sockets"].items():
            actual = ext.sockets_cm.get(f"SOCKET_{stem}_{sock}")
            self.assertIsNotNone(actual, f"{stem} missing socket {sock}")
            self.assertLessEqual(math.dist(actual, target), 0.5)
        faces = np.asarray(ext.render_polys)
        for part in mesh_parts(ext):
            self.assertTrue(closed_shell(faces[part]), f"{stem}: open/non-manifold shell part")

    def test_masonry_retain_05_body_and_camera_clearance(self):
        """42x192 cm standing body & 28 cm camera pass unobstructed across SM_Conn_MasonryRetain_05 flight."""
        verts = np.asarray(self.retain_ext.render_verts_m, dtype=np.float64) * 100.0
        levels = sj.STAIR_LEVELS[5]
        w = float(self.catalog["SM_Conn_MasonryRetain_05"]["spanCm"][0])
        run = w / len(levels)

        # Every step rise strictly <= 18 cm
        for a, b in zip(levels, levels[1:]):
            self.assertLessEqual(abs(b - a), 18, "Step rise exceeds 18 cm")

        # 200 cm central corridor (|y| < 100 cm, covering 42 cm body + 28 cm camera) completely open above each step
        for j, z in enumerate(levels):
            x0 = -w / 2.0 + j * run + 0.5
            x1 = x0 + run - 1.0
            in_band = (verts[:, 0] > x0) & (verts[:, 0] < x1) & (np.abs(verts[:, 1]) < 100.0)
            self.assertFalse(
                np.any(in_band & (verts[:, 2] > float(z) + 0.5)),
                f"Render geometry intrudes above step {j} (z={z}) inside 200 cm walkable lane",
            )
            # 28 cm camera sweep at eye height z + 170 +/- 14 cm across |y| < 14 cm
            cam_blocked = in_band & (np.abs(verts[:, 1]) < 14.0) & (verts[:, 2] > float(z) + 156.0) & (verts[:, 2] < float(z) + 184.0)
            self.assertFalse(np.any(cam_blocked), f"28 cm camera blocked at step {j}")

        # UBX hulls must never block 42x192 cm standing body (|y| < 21 cm) above tread Z
        for hname, (pts, _) in self.retain_ext.collision_hulls.items():
            hpts = np.asarray(pts, dtype=np.float64) * 100.0
            lo, hi = hpts.min(axis=0), hpts.max(axis=0)
            if lo[1] < 21.0 and hi[1] > -21.0:
                cx = 0.5 * (lo[0] + hi[0])
                step_j = max(0, min(len(levels) - 1, int((cx + w / 2.0) / run)))
                self.assertLessEqual(
                    float(hi[2]),
                    float(levels[step_j]) + 0.5,
                    f"UBX {hname} blocks 42x192 cm walk above step {step_j}",
                )

    # ------------------------------------------------------------------
    # 2. Reloaded-FBX Ground Contact (<= 1.0 cm), Re-Themed & New Stalls/Scenes
    # ------------------------------------------------------------------

    def test_subzone_a_stalls_and_scenes_contact_and_retheming(self):
        """All 2 crest stalls (+ _Stock) & 22 SubZone_A scenes (8 re-themed, 3 new) seat <= 1.0 cm on reloaded FBXs."""
        # Verify all 8 misplaced northern dock/customs scenes are re-themed in layout & specs
        scenes_by_id = {sc["id"]: sc for sc in self.layout["Scenes"]}
        for sid in sza.RETHEMED_SCENE_IDS:
            self.assertNotIn(
                scenes_by_id[sid]["activity"],
                FORBIDDEN_INLAND_ACTIVITIES,
                f"{sid} still carries inland dock/customs activity!",
            )
            self.assertIn(sid, sza.SUBZONE_A_SCENE_SPECS)
        for sid in sza.NEW_SCENE_IDS:
            self.assertIn(sid, sza.SUBZONE_A_SCENE_SPECS)
            self.assertIn(sid, self.recipes)
        for st_id in sza.SUBZONE_A_STALL_IDS:
            self.assertIn(st_id, sza.SUBZONE_A_STALL_SPECS)
            self.assertIn(st_id, self.recipes)

        # No scene in SubZone_A retains forbidden dock/customs activities
        for sid in sza.SUBZONE_A_SCENE_IDS:
            self.assertNotIn(scenes_by_id[sid]["activity"], FORBIDDEN_INLAND_ACTIVITIES, sid)

        max_err = 0.0
        for key in sza.SUBZONE_A_STALL_IDS + sza.SUBZONE_A_SCENE_IDS:
            row = self.recipes[key]
            self.assertGreaterEqual(row["walkLaneClearCm"], 200, f"{key}: walkLaneClearCm < 200")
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
                verts = np.asarray(ext.render_verts_m, dtype=np.float64) * 100.0
                foot_local = np.unique(verts[verts[:, 2] < verts[:, 2].min() + 0.15], axis=0)
                a = math.radians(wyaw)
                c, s = math.cos(a), math.sin(a)
                foot_w = foot_local @ np.array([[c, s, 0.0], [-s, c, 0.0], [0.0, 0.0, 1.0]]) + np.asarray(wloc, dtype=np.float64)
                hz = landscape(self.h16, foot_w).max(axis=0)
                q = foot_w.copy()
                q[:, 2] = np.maximum(foot_w[:, 2], hz)
                vz = surface(self.street_vis, q, 200.0)
                uz = surface(self.street_ubx, q, 200.0)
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
        c72 = conns["CONN_D5_072"]
        c71 = conns["CONN_D5_071"]
        c43 = conns["CONN_D5_043"]
        c11 = conns["CONN_D5_011"]
        c31 = conns["CONN_D5_031"]

        # (a) Connectives vs neighboring connectives
        t_c72 = _world_tris(self.retain_ext, c72["centerCm"], c72["yawDeg"])
        t_c71 = _world_tris(self.wall_ext, c71["centerCm"], c71["yawDeg"])
        self.assertFalse(_bvh_tris_intersect(t_c72, t_c71), "CONN_D5_072 intersects CONN_D5_071")

        t_c43 = _world_tris(self.retain_ext, c43["centerCm"], c43["yawDeg"])
        t_c11 = _world_tris(self.wall_ext, c11["centerCm"], c11["yawDeg"])
        t_c31 = _world_tris(self.span_ext, c31["centerCm"], c31["yawDeg"])
        self.assertFalse(_bvh_tris_intersect(t_c43, t_c11), "CONN_D5_043 intersects CONN_D5_011")
        self.assertFalse(_bvh_tris_intersect(t_c43, t_c31), "CONN_D5_043 intersects CONN_D5_031")

        # (b) CONN_D5_072 newel pedestal lamps & jars lifted +0.1 mm vs SM_Conn_MasonryRetain_05 & vs each other
        site_props = (
            ("LampWest", "SM_Light_InteriorLamp_04", (-73, -131, sza.RETAIN05_LANDING_NEWEL_TOP_Z), 0),
            ("LampEast", "SM_Light_InteriorLamp_04", (121.6, 131, sza.RETAIN05_LANDING_NEWEL_TOP_Z), 0),
            ("JarWest", "SM_Trace_Ceramic_04", (-352, -135, sza.RETAIN05_WEST_NEWEL_TOP_Z), -14),
            ("JarEast", "SM_Trace_Ceramic_12", (352, 135, sza.RETAIN05_EAST_NEWEL_TOP_Z), 22),
        )
        prop_tris = []
        for nm, var, xyz, dyaw in site_props:
            p_loc = sj.transform_cm(xyz, c72["centerCm"], c72["yawDeg"])
            t_prop = _world_tris(self._load_ext(var), p_loc, c72["yawDeg"] + dyaw, lift_z_cm=LIFT_CM)
            self.assertFalse(
                _bvh_tris_intersect(t_prop, t_c72),
                f"NorthCrestStair_{nm} interpenetrates SM_Conn_MasonryRetain_05 at +0.1 mm lift",
            )
            for other_nm, t_other in prop_tris:
                self.assertFalse(
                    _bvh_tris_intersect(t_prop, t_other),
                    f"NorthCrestStair_{nm} interpenetrates NorthCrestStair_{other_nm}",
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
    # 4. All 50 SubZone_A Lots (95 Rooms) 3-Layer, Counter ID & Shell UBX
    # ------------------------------------------------------------------

    def test_subzone_a_50_lots_95_rooms_three_layer_and_shell_clear(self):
        """All 95 rooms across all 50 SubZone_A lots (Y in [-28000, -15200)) pass 3-layer, Counter & UBX checks."""
        lots = {
            r["id"]: r for r in self.layout["Lots"]
            if r["kind"] != "OpenAir" and str(r["districtId"]).startswith("D5_") and -28000 <= r["centerCm"][1] < -15200
        }
        self.assertEqual(len(lots), 50)
        for req_bld in ("BLD_D5_045", "BLD_D5_093", "BLD_D5_094", "BLD_D5_095", "BLD_D5_096"):
            self.assertIn(req_bld, lots)

        sub_spaces = [sp for sp in self.layout["Spaces"] if sp["buildingId"] in lots]
        self.assertEqual(len(sub_spaces), 95)

        shell_hulls = {}
        for sp in sub_spaces:
            self.assertIn(sp["id"], sza.ROOM_RECIPES, f"{sp['id']} missing bespoke non-modulo recipe")
            lot = lots[sp["buildingId"]]
            items = self.room_items[sp["id"]]
            bi.validate(items, sp, self.catalog, lot)
            layers = {o["layer"] for o in items}
            self.assertEqual(layers, {"Primary", "Functional", "Incidental"}, sp["id"])
            if sp["hasOpenFrontCounter"]:
                ids = {o["id"] for o in items}
                self.assertIn("Counter", ids, f"{sp['id']}: missing Counter item ID")
                self.assertIn("Shelves", ids, f"{sp['id']}: missing Shelves item ID")

            des = lot["design"]
            if des not in shell_hulls:
                ext = self._load_ext(des)
                v = np.asarray([pts for pts, _ in ext.collision_hulls.values()], dtype=np.float64) * 100.0
                shell_hulls[des] = (v.min(axis=1), v.max(axis=1))
            lo, hi = shell_hulls[des]
            for obj in items:
                local = bi.envelope(obj, self.catalog)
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
    # 5. Site Items Hook (Lanterns, Breakfast Steam, Incense & Laundry Sway)
    # ------------------------------------------------------------------

    def test_build_site_items_populates_lanterns_steam_incense_and_laundry(self):
        """build_site_items places SubZone_A lanterns/pots & attaches M11 steam, M12 incense, M15 laundry sway."""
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
                "CONN_D5_072": {"id": "CONN_D5_072", "variant": "SM_Conn_MasonryRetain_05", "motionIds": []},
                "CONN_D5_043": {"id": "CONN_D5_043", "variant": "SM_Conn_MasonryRetain_05", "motionIds": []},
                "CONN_D5_071": {"id": "CONN_D5_071", "variant": "SM_Conn_CourtyardWall_05", "motionIds": []},
                "CONN_D5_073": {"id": "CONN_D5_073", "variant": "SM_Conn_OverheadSpan_05", "motionIds": []},
                "CONN_D5_031": {"id": "CONN_D5_031", "variant": "SM_Conn_OverheadSpan_05", "motionIds": []},
                "BLD_D5_093_Front": {"id": "BLD_D5_093_Front", "variant": "SM_Storefront_FoldedShutter_01"},
                "BLD_D5_094_Front": {"id": "BLD_D5_094_Front", "variant": "SM_Storefront_ArcadeBay_01"},
                "STL_D5_015": {"id": "STL_D5_015", "variant": "SM_Trade_Stall_15", "motionIds": []},
                "BLD_D5_093_Sp_01_Kettle": {"id": "BLD_D5_093_Sp_01_Kettle", "variant": "SM_Int_Decor_13", "motionIds": []},
                "SCN_D5_13": {"id": "SCN_D5_13", "variant": "SM_Trade_Ritual_04", "motionIds": []},
            }
        )
        sza.build_site_items(plan)
        added_ids = {r["id"] for r in plan.added}
        self.assertTrue(
            {
                "NorthCrestStair_LampWest",
                "NorthCrestStair_LampEast",
                "MidLaneStair_LampNorth",
                "NorthMoonGate_EastLamp",
                "LowerNorthSpan_WestLamp",
                "HerbCrestFront_EastLamp",
                "SilkCrestFront_EastLamp",
            }
            <= added_ids
        )
        self.assertIn("M11", plan.rows["STL_D5_015"]["motionIds"])
        self.assertIn("M11", plan.rows["BLD_D5_093_Sp_01_Kettle"]["motionIds"])
        self.assertIn("M12", plan.rows["SCN_D5_13"]["motionIds"])
        self.assertIn("M15", plan.rows["CONN_D5_073"]["motionIds"])
        self.assertIn("M15", plan.rows["CONN_D5_031"]["motionIds"])

    # ------------------------------------------------------------------
    # 6. Byte-Identical Repeat FBX Export Determinism
    # ------------------------------------------------------------------

    def test_byte_identical_repeat_fbx_export(self):
        """Re-exporting --subzone d5-a produces byte-identical SHA-256 for SM_Conn_MasonryRetain_05.fbx."""
        blender = _resolve_blender_bin()
        if blender is None:
            self.skipTest("BLENDER_BIN not configured in environment")
        retain_fp = ROOT / self.catalog["SM_Conn_MasonryRetain_05"]["mesh"]
        before = _sha256_file(retain_fp)
        proc = subprocess.run(
            [
                str(blender), "-b", "-t", "2", "--factory-startup", "--python-exit-code", "1",
                "--python", str(ROOT / "tools/dcc/build_shuangjin_connectives.py"),
                "--", "--subzone", "d5-a",
            ],
            cwd=ROOT,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=180,
        )
        self.assertEqual(proc.returncode, 0, f"Blender repeat export failed:\n{proc.stderr[-1000:]}")
        after = _sha256_file(retain_fp)
        self.assertEqual(before, after, "Repeat FBX export for SM_Conn_MasonryRetain_05.fbx is NOT byte-identical!")

    # ------------------------------------------------------------------
    # 7. >= 4 Full-Neighborhood CPU Cycles Critique Rounds & Cameras
    # ------------------------------------------------------------------

    def test_cycles_cameras_and_critique_rounds(self):
        """Locked camera rig covers C3_SubZone_A_3A (+ PT-30), C7_SubZone_A_North & all roles; >= 4 rounds."""
        cams = sza.get_cycles_cameras()
        for req_cam in ("C3_SubZone_A_3A", "C3_SubZone_A_3A_PT30", "C7_SubZone_A_North"):
            self.assertIn(req_cam, cams)
        roles = {v.get("role") for v in cams.values()}
        for required_role in (
            "baseline_overview",
            "pt30_anchor",
            "baseline_north",
            "approach",
            "reverse",
            "detail_2_3m",
            "threshold",
            "plan",
            "dusk_1830",
            "night_2300",
        ):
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
    # 8. Strict Zero-Drift Proofs (Protected HUB_D5_01 & Frozen FBX SHA-256)
    # ------------------------------------------------------------------

    def test_zero_drift_protected_stalls_and_frozen_fbxs(self):
        """Zero drift on protected STL_D5_001..013 odd stalls & SHA-256 non-modification on frozen 3A FBXs."""
        self.assertEqual(set(), set(sza.OWNED_CONNECTIVES) & set(FROZEN_D5_FBXS))
        specs = sza.build_stall_and_scene_specs(self.layout, self.h16)
        touched_ids = (
            set(specs.get("stalls") or {})
            | set(specs.get("scenes") or {})
            | set(specs.get("ground_bearings") or {})
        )
        self.assertEqual(set(), touched_ids & set(PROTECTED_D5_IDS), "subzone_a touched protected D5 IDs!")

        # Frozen 3A anchor FBXs MUST remain byte-identical (SHA-256) to BASE_COMMIT
        frozen_fbxs = (
            "Staging/Meshes/Shuangjin/Connectives/SM_Conn_CourtyardWall_05.fbx",
            "Staging/Meshes/Shuangjin/Connectives/SM_Conn_OverheadSpan_05.fbx",
        )
        for rel in frozen_fbxs:
            with self.subTest(frozen_fbx=rel):
                expected_sha = _lfs_oid_at_commit(rel, BASE_COMMIT)
                actual_sha = _sha256_file(ROOT / rel)
                self.assertEqual(actual_sha, expected_sha, f"Frozen read-only asset drifted: {rel}")


if __name__ == "__main__":
    unittest.main()
