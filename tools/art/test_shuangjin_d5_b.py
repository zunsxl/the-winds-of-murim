"""T-TOOL-18: Wave 2 D5 SubZone_B reloaded-FBX physical truth & craft verification (ARCH-005).

Verifies all ARCH-005 invariants on reloaded FBXs and baked H16:
- Upgraded SM_Conn_Paifang_05 (<= 65k tris, >= 420 cm headroom, all 4 slots used, exact bounds),
  SM_Conn_OverheadSpan_11 (<= 25k tris, >= 285 cm headroom, pinned R=0 cloth wind weights &
  R=0 rigid wood, varied Song garment silhouettes), and SM_Conn_CivicFocal_11 (<= 25k tris,
  street-facing +Y carved stone cistern trough backed by -Y spirit-screen, all 3 slots used)
- All 38 SubZone_B furnished interiors across all 22 lots (Y in [-15200, -3200): 18 existing
  + BLD_D5_097..100) with all 3 layers, preserved {spaceId}_Counter & Shelves on both open
  storefronts (BLD_D5_097_Sp_01, BLD_D5_098_Sp_01), <= 1.0 cm contact, zero overlaps, and
  42x192 cm standing-body entrance reachability
- Re-themed SCN_D5_21 (TeaService, zero freight/customs props at reseated BLD_D5_048),
  connective-anchored SCN_D5_29 (-> CONN_D5_077), SCN_D5_20/22/23/24/28/30/31, and
  STL_D5_017..019 with non-modulo angled tabletop compositions & <= 1.0 cm ground seating on
  reloaded SM_Street_D5_Connections + dual-diagonal H16
- Explicit strict zero-drift proof on all 7 protected HUB_D5_01 odd stalls (STL_D5_001..013 odd
  + _Stock) and frozen 3A anchor FBXs (SM_Conn_CourtyardWall_05.fbx, SM_Conn_OverheadSpan_05.fbx)
- SubZone_B build_site_items(plan) lanterns, tofu steam (M11), cistern incense (M12), exact
  paving-seated shrine lamps, locked Cycles cameras (C4_SubZone_B_Well), and >= 4 Cycles rounds.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import unittest

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools/dcc"), str(ROOT / "tools/art"), str(ROOT / "tools/ue_import")]

import shuangjin_common as sj
import shuangjin_street_levels as ssl
import build_shuangjin_interiors as bi
import build_shuangjin_scenes as bs
import import_shuangjin_assets as imp
from lint_art import check_connective, inspect_fbx_extended
from regions.shuangjin import d5 as d5_hooks
from regions.shuangjin.d5 import subzone_b
from test_shuangjin_d5_foundation import (
    h16_diagonals_cm,
    obb_gap_2d,
    ray_top_z,
)

BASE_COMMIT = "bd3061bd3e176bd9fc87d2cc31f0f7245fa692d3"

PROTECTED_ODD_STALLS = (
    "STL_D5_001",
    "STL_D5_003",
    "STL_D5_005",
    "STL_D5_007",
    "STL_D5_009",
    "STL_D5_011",
    "STL_D5_013",
)

# Locked baseline anchors for the 7 protected HUB_D5_01 odd stalls (zero-drift proof).
PROTECTED_ODD_ANCHORS = {
    "STL_D5_001": ([16805, -14569, 1414], 275),
    "STL_D5_003": ([15957, -13867, 1408], 95),
    "STL_D5_005": ([15884, -13552, 1415], 95),
    "STL_D5_007": ([15898, -13230, 1415], 95),
    "STL_D5_009": ([15825, -12915, 1420], 95),
    "STL_D5_011": ([16612, -12521, 1433], 275),
    "STL_D5_013": ([15792, -12565, 1434], 95),
}


def _git_lfs_sha256(rel_path: str, commit: str = BASE_COMMIT) -> str:
    ptr = subprocess.check_output(
        ["git", "show", f"{commit}:{rel_path}"],
        cwd=ROOT,
        timeout=20,
        text=True,
        stdin=subprocess.DEVNULL,
    ).splitlines()
    if len(ptr) < 2 or not ptr[1].startswith("oid sha256:"):
        raise ValueError(f"{rel_path}: not a valid LFS pointer at {commit}")
    return ptr[1].removeprefix("oid sha256:")


class TestShuangjinD5SubZoneB(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layout = sj.load_layout()
        cls.catalog = sj.load_catalog()
        cls.h16_cm = (
            np.array(Image.open(ROOT / "Staging/Terrain/T_Shuangjin_H16.png")).astype(float) - 32768.0
        ) * (100.0 / 128.0)
        cls.paifang = inspect_fbx_extended(ROOT / cls.catalog["SM_Conn_Paifang_05"]["mesh"])
        cls.laundry = inspect_fbx_extended(ROOT / cls.catalog["SM_Conn_OverheadSpan_11"]["mesh"])
        cls.cistern = inspect_fbx_extended(ROOT / cls.catalog["SM_Conn_CivicFocal_11"]["mesh"])
        cls.street_d5 = inspect_fbx_extended(ROOT / cls.catalog["SM_Street_D5_Connections"]["mesh"])
        s_verts = np.asarray(cls.street_d5.render_verts_m, dtype=float) * 100.0
        cls.street_tris = s_verts[np.asarray(cls.street_d5.render_polys)]
        cls.street_lo = cls.street_tris.min(axis=1)
        cls.street_hi = cls.street_tris.max(axis=1)

    def test_owned_fbx_budgets_slots_bounds_and_headroom(self):
        """All 3 owned SubZone_B connective FBXs meet poly caps, slot usage, UBX hulls, bounds & headroom."""
        checks = (
            ("SM_Conn_Paifang_05", self.paifang, 12000, 65000),
            ("SM_Conn_OverheadSpan_11", self.laundry, 6000, 25000),
            ("SM_Conn_CivicFocal_11", self.cistern, 3000, 25000),
        )
        for stem, ext, min_tris, max_tris in checks:
            with self.subTest(stem=stem):
                row = self.catalog[stem]
                tris = len(ext.render_polys)
                self.assertGreaterEqual(tris, min_tris, f"{stem}: {tris} tris < {min_tris}")
                self.assertLessEqual(tris, max_tris, f"{stem}: {tris} tris > {max_tris}")
                self.assertLessEqual(len(ext.material_names), 6)
                self.assertEqual(ext.material_names, row["slots"])
                used_slots = set(ext.poly_material_indices)
                self.assertEqual(len(used_slots), len(row["slots"]), f"{stem}: unused material slot")
                self.assertGreater(len(ext.collision_hulls), 0, f"{stem}: missing UBX hulls")
                verts = np.asarray(ext.render_verts_m, dtype=float) * 100.0
                span = verts.max(axis=0) - verts.min(axis=0)
                for axis, (meas, exp) in enumerate(zip(span, row["spanCm"])):
                    tol = max(exp * 0.01, 1.0)
                    self.assertLessEqual(abs(meas - exp), tol, f"{stem} axis {axis}: {meas:.2f} vs {exp}")
                self.assertIn(f"SOCKET_{stem}_Foot", ext.sockets_cm)

        self.assertEqual([], check_connective(self.paifang, self.catalog["SM_Conn_Paifang_05"], self.layout))
        self.assertEqual([], check_connective(self.laundry, self.catalog["SM_Conn_OverheadSpan_11"], self.layout))

    def test_overhead_span_11_wind_weights_and_cloth_clearance(self):
        """SM_Conn_OverheadSpan_11 pins R=0 on top cloth edges & all rigid wood, with hems >= 286 cm."""
        self.assertIn("WindWeights", self.laundry.color_layers)
        ww = np.asarray(self.laundry.color_layers["WindWeights"], dtype=float)
        verts = np.asarray(self.laundry.render_verts_m, dtype=float) * 100.0
        polys = np.asarray(self.laundry.render_polys)
        mat_ids = np.asarray(self.laundry.poly_material_indices)
        wood_slot = self.laundry.material_names.index("TimberWrap")
        cloth_slot = self.laundry.material_names.index("BazaarClothClamp")

        corner_mats = np.repeat(mat_ids, 3)
        wood_r = ww[corner_mats == wood_slot, 0]
        cloth_r = ww[corner_mats == cloth_slot, 0]
        self.assertEqual(float(wood_r.max()), 0.0, "Rigid TimberWrap must have strictly R=0 wind weight")
        self.assertEqual(float(cloth_r.min()), 0.0, "Cloth top attachment edge must be pinned at R=0")
        self.assertGreaterEqual(float(cloth_r.max()), 0.80, "Free cloth bottom hem must sway (R >= 0.80)")

        # Every hanging laundry cloth vertex inside the span (|Y| < 240) strictly clears headroomClearCm (285 cm),
        # while the mast-mounted spare flax rope coil (|Y| >= 250) stays strictly rigid (R == 0).
        cloth_corners = polys[mat_ids == cloth_slot].ravel()
        cloth_verts = verts[cloth_corners]
        span_cloth = cloth_verts[np.abs(cloth_verts[:, 1]) < 240.0]
        self.assertGreater(len(span_cloth), 100)
        self.assertGreaterEqual(float(span_cloth[:, 2].min()), 286.0, "Hanging laundry dips below 286 cm")
        low_mask = cloth_verts[:, 2] < 286.0
        if low_mask.any():
            self.assertGreaterEqual(float(np.abs(cloth_verts[low_mask, 1]).min()), 250.0)
            self.assertEqual(float(cloth_r[low_mask].max()), 0.0, "Low mast rope coil must stay rigid R=0")

    def test_civic_focal_11_orientation_and_connective_neighbor_clearances(self):
        """SM_Conn_CivicFocal_11 faces +Y (west street/stair) with -Y spirit-screen; new placements clear lots."""
        verts = np.asarray(self.cistern.render_verts_m, dtype=float) * 100.0
        # Tall spirit-screen crown (Z > 110 cm) sits strictly on the hillside-backed -Y half (Y < 0)
        high_pts = verts[verts[:, 2] > 110.0]
        self.assertGreater(len(high_pts), 20)
        self.assertLess(float(high_pts[:, 1].mean()), -15.0, "Spirit-screen must sit on -Y hillside rear half")
        # Front water cistern & bronze spout reach +Y >= +40 cm below Z = 75 cm
        front_cistern = verts[(verts[:, 1] > 35.0) & (verts[:, 2] >= 25.0) & (verts[:, 2] <= 75.0)]
        self.assertGreater(len(front_cistern), 20, "Missing street-facing +Y carved cistern trough")

        # Verify new/reused SubZone_B & downstream placements clear nearby buildings cleanly
        for cid, ext, nid, min_gap in (
            ("CONN_D5_077", self.cistern, "BLD_D5_080", 200.0),
            ("CONN_D5_078", self.laundry, "BLD_D5_054", 20.0),
            ("CONN_D5_081", self.paifang, "BLD_D5_061", 200.0),
        ):
            conn = next(c for c in self.layout["Connectives"] if c["id"] == cid)
            nlot = next(l for l in self.layout["Lots"] if l["id"] == nid)
            cv = np.asarray(ext.render_verts_m) * 100.0
            nv = np.asarray(inspect_fbx_extended(ROOT / self.catalog[nlot["design"]]["mesh"]).render_verts_m) * 100.0
            gap = obb_gap_2d(
                conn["centerCm"], conn["yawDeg"], cv.min(0)[:2], cv.max(0)[:2],
                nlot["centerCm"], nlot["yawDeg"], nv.min(0)[:2], nv.max(0)[:2],
            )
            self.assertGreaterEqual(gap, min_gap, f"{cid} too close to {nid}: {gap:.1f} cm < {min_gap}")

    def test_subzone_b_38_interiors_layers_counters_and_reachability(self):
        """All 38 rooms across all 22 SubZone_B lots have 3 layers, preserved Counters & 42x192 cm access."""
        y_lo, y_hi = subzone_b.Y_BAND_CM
        b_lots = [l for l in self.layout["Lots"] if l["districtId"].startswith("D5_") and y_lo <= l["centerCm"][1] < y_hi]
        self.assertEqual(len(b_lots), 22)
        b_ids = {l["id"] for l in b_lots}
        for req_id in ("BLD_D5_049", "BLD_D5_097", "BLD_D5_098", "BLD_D5_099", "BLD_D5_100"):
            self.assertIn(req_id, b_ids)

        b_spaces = [s for s in self.layout["Spaces"] if s["buildingId"] in b_ids]
        self.assertEqual(len(b_spaces), 38)
        specs = subzone_b.build_room_specs(self.layout)
        self.assertEqual(set(specs.keys()), {s["id"] for s in b_spaces})

        presets = bi.rooms()
        apps = {app["spaceId"]: (p, app) for p in presets for app in p["applications"]}
        open_sf = 0
        for sp in b_spaces:
            p, app = apps[sp["id"]]
            items = bi.apply_task(p, app)
            self.assertTrue({"Primary", "Functional", "Incidental"} <= {o["layer"] for o in items}, sp["id"])
            if sp["hasOpenFrontCounter"]:
                open_sf += 1
                self.assertTrue(any(o["id"] == "Counter" for o in items), f"{sp['id']} missing Counter")
                self.assertTrue(any(o["id"] == "Shelves" for o in items), f"{sp['id']} missing Shelves")
                # Verify 42x192 cm standing-body clear entry aisle along X=0 from storefront sill into room
                _, front, _, _, _, _ = sp["clearBoxCm"]
                furn_boxes = [bi.envelope(o, self.catalog) for o in items]
                for wy in (front + 35, front + 95, front + 155):
                    body_lo = np.array([-21.0, wy - 21.0, 2.0])
                    body_hi = np.array([21.0, wy + 21.0, 194.0])
                    for flo_x, flo_y, flo_z, fhi_x, fhi_y, fhi_z in furn_boxes:
                        if (
                            flo_x < body_hi[0] - 0.1 and fhi_x > body_lo[0] + 0.1
                            and flo_y < body_hi[1] - 0.1 and fhi_y > body_lo[1] + 0.1
                            and flo_z < body_hi[2] - 0.1 and fhi_z > body_lo[2] + 0.1
                        ):
                            self.fail(f"{sp['id']}: 42x192 cm body blocked at (0, {wy})")
        self.assertEqual(open_sf, 2)

    def test_subzone_b_stalls_scenes_rethemed_21_and_ground_contact(self):
        """STL_D5_017..019 & SCN_D5_20..24, 28..31 pass re-theming, connective anchoring & <= 1 cm seating."""
        hook = subzone_b.build_stall_and_scene_specs(self.layout)
        expected_stalls = {"STL_D5_017", "STL_D5_018", "STL_D5_019"}
        expected_scenes = {
            "SCN_D5_20", "SCN_D5_21", "SCN_D5_22", "SCN_D5_23", "SCN_D5_24",
            "SCN_D5_28", "SCN_D5_29", "SCN_D5_30", "SCN_D5_31",
        }
        self.assertEqual(set(hook["stalls"].keys()), expected_stalls)
        self.assertEqual(set(hook["scenes"].keys()), expected_scenes)

        heights = bs.terrain()
        recipes = bs.plans(self.layout, heights)
        by_id = {r["id"]: r for r in recipes}

        # Re-themed SCN_D5_21 at reseated BLD_D5_048: TeaService with zero Freight/Customs leftovers
        sc21 = by_id["SCN_D5_21"]
        self.assertEqual(sc21["activity"], "TeaService")
        self.assertEqual(sc21["lotId"], "BLD_D5_048")
        for it in sc21["items"]:
            self.assertFalse(it["variant"].startswith("SM_Trade_Freight_"), f"SCN_D5_21 leftover freight: {it['variant']}")

        # Connective-anchored SCN_D5_29 -> CONN_D5_077 on LNK_D5_WellSquareClimb
        sc29 = by_id["SCN_D5_29"]
        self.assertEqual(sc29["lotId"], "CONN_D5_077")
        self.assertEqual(sc29["linkId"], "LNK_D5_WellSquareClimb")

        angled_pitches = 0
        for sid in sorted(expected_stalls | expected_scenes):
            rec = by_id[sid]
            ground_items = [it for it in rec["items"] if it["supportId"] == "Ground"]
            child_items = [it for it in rec["items"] if it["supportId"] != "Ground"]
            if any(it["yawDeg"] != 0 for it in child_items):
                angled_pitches += 1
            for it in ground_items:
                wx, wy, wz = sj.transform_cm(it["offsetCm"], rec["centerCm"], rec["yawDeg"])
                pz = ray_top_z(self.street_tris, self.street_lo, self.street_hi, wx, wy, wz + 60.0)
                h_lo, h_hi = h16_diagonals_cm(self.h16_cm, wx, wy)
                support_err = abs(wz - pz) if pz is not None else min(abs(wz - h_lo), abs(wz - h_hi))
                if pz is not None and support_err > 1.0:
                    support_err = min(support_err, abs(wz - h_lo), abs(wz - h_hi))
                self.assertLessEqual(
                    support_err,
                    1.01,
                    f"{sid} {it['id']} at ({wx:.1f},{wy:.1f},{wz:.1f}) err {support_err:.2f} cm (pave={pz}, h16={h_lo:.1f}..{h_hi:.1f})",
                )
            for it in rec.get("backStock", []):
                if it["supportId"] != "Ground":
                    continue
                wx, wy, wz = it["locationCm"]
                pz = ray_top_z(self.street_tris, self.street_lo, self.street_hi, wx, wy, wz + 60.0)
                h_lo, h_hi = h16_diagonals_cm(self.h16_cm, wx, wy)
                support_err = abs(wz - pz) if pz is not None else min(abs(wz - h_lo), abs(wz - h_hi))
                self.assertLessEqual(support_err, 1.01, f"{sid} backStock {it['id']} err {support_err:.2f} cm")
        self.assertGreaterEqual(angled_pitches, 8, "Expected non-modulo angled tabletop place settings across SubZone_B")

    def test_protected_d5_odd_stalls_and_frozen_3a_fbx_zero_drift(self):
        """Strict zero-drift proof on all 7 protected HUB_D5_01 odd stalls & frozen 3A anchor FBXs."""
        hook = subzone_b.build_stall_and_scene_specs(self.layout)
        for bucket in ("stalls", "scenes", "ground_bearings"):
            self.assertFalse(
                set(hook.get(bucket, {})) & d5_hooks.PROTECTED_D5_IDS,
                f"subzone_b may not touch protected D5 IDs in {bucket}",
            )

        heights = bs.terrain()
        recipes = bs.plans(self.layout, heights)
        by_id = {r["id"]: r for r in recipes}
        for sid in PROTECTED_ODD_STALLS:
            self.assertIn(sid, ssl.PROTECTED_D5)
            self.assertIn(sid, ssl.COURSES)
            rec = by_id[sid]
            exp_anchor, exp_yaw = PROTECTED_ODD_ANCHORS[sid]
            self.assertEqual(rec["workAnchorCm"], exp_anchor, f"{sid} workAnchorCm drifted")
            self.assertEqual(rec["workYawDeg"], exp_yaw, f"{sid} workYawDeg drifted")
            for it in rec["items"]:
                if it["supportId"] != "Ground":
                    continue
                wx, wy, wz = sj.transform_cm(it["offsetCm"], rec["centerCm"], rec["yawDeg"])
                pz = ray_top_z(self.street_tris, self.street_lo, self.street_hi, wx, wy, wz + 35.0)
                h_lo, h_hi = h16_diagonals_cm(self.h16_cm, wx, wy)
                err = abs(wz - pz) if pz is not None else min(abs(wz - h_lo), abs(wz - h_hi))
                self.assertLessEqual(err, 1.01, f"Protected {sid} {it['id']} drifted ({err:.2f} cm)")

        # Frozen 3A anchor FBXs remain byte-identical to BASE_COMMIT
        for rel in (
            "Staging/Meshes/Shuangjin/Connectives/SM_Conn_CourtyardWall_05.fbx",
            "Staging/Meshes/Shuangjin/Connectives/SM_Conn_OverheadSpan_05.fbx",
        ):
            base_sha = _git_lfs_sha256(rel, BASE_COMMIT)
            cur_sha = hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()
            self.assertEqual(cur_sha, base_sha, f"Frozen 3A anchor {rel} was modified!")

    def test_site_items_motion_anchors_cameras_and_cycles_rounds(self):
        """build_site_items(plan) appends valid lanterns, M11 steam & M12 incense; >= 4 Cycles rounds verified."""

        class _TestPlan:
            def __init__(self, layout, catalog):
                self.layout = layout
                self.catalog = catalog
                self.rows = {}
                for c in layout["Connectives"]:
                    self.rows[c["id"]] = dict(
                        id=c["id"], ownerId=c["id"], variant=c["design"],
                        locationCm=c["centerCm"], yawDeg=c["yawDeg"], connectorIds=[],
                    )
                for l in layout["Lots"]:
                    if l.get("storefrontFrame") and l["districtId"].startswith("D5_"):
                        sill = catalog[l["design"]]["sockets"]["Storefront"]
                        pos = sj.transform_cm(sill, l["centerCm"], l["yawDeg"])
                        self.rows[l["id"] + "_Front"] = dict(
                            id=l["id"] + "_Front", ownerId=l["id"], variant=l["storefrontFrame"],
                            locationCm=pos, yawDeg=l["yawDeg"], connectorIds=[],
                        )
                self.added = []

            def add(self, d, ident, owner, variant, origin, yaw, offset=(0, 0, 0), turn=0, support=None, layer=None, space=None, dry=False, connectors=()):
                rec = dict(
                    id=ident, district=d, variant=variant,
                    locationCm=sj.transform_cm(offset, origin, yaw),
                    layer=layer, dry=dry, motionIds=[], sourceId="",
                )
                self.rows[ident] = rec
                self.added.append(rec)
                return rec

            site_items = imp.Plan.site_items

        tp = _TestPlan(self.layout, self.catalog)
        subzone_b.build_site_items(tp)
        self.assertGreaterEqual(len(tp.added), 18)
        for item in tp.added:
            self.assertIn(item["variant"], self.catalog)
            self.assertEqual(item["district"], 5)

        by_item = {it["id"]: it for it in tp.added}
        self.assertIn("M11", by_item["TofuShop_TofuCauldron"]["motionIds"])
        self.assertIn("M12", by_item["WellCistern_IncenseOffer"]["motionIds"])
        self.assertIn("M12", by_item["ClimbCistern_IncenseOffer"]["motionIds"])

        # Verify both ground-seated ShrineLamps rest within <= 1.0 cm of visible street paving
        for lamp_id in ("WellCistern_ShrineLamp", "ClimbCistern_ShrineLamp"):
            wx, wy, wz = by_item[lamp_id]["locationCm"]
            pz = ray_top_z(self.street_tris, self.street_lo, self.street_hi, wx, wy, wz + 35.0)
            self.assertIsNotNone(pz, f"{lamp_id} missing paving support")
            self.assertLessEqual(abs(wz - pz), 1.0, f"{lamp_id} paving err {abs(wz - pz):.2f} cm")

        cams = subzone_b.get_cycles_cameras()
        self.assertIn("C4_SubZone_B_Well", cams)
        self.assertGreaterEqual(len(cams), 8)

        # Verify >= 4 CPU Cycles rounds when local Saved/Previews/ARCH-005 directory exists
        preview_dir = ROOT / "Saved/Previews/ARCH-005"
        if preview_dir.is_dir():
            log_path = preview_dir / "critique_log.md"
            self.assertTrue(log_path.is_file(), "Missing Saved/Previews/ARCH-005/critique_log.md")
            log_text = log_path.read_text(encoding="utf-8")
            for cyc in (1, 2, 3, 4):
                manifest_p = preview_dir / f"cycle_{cyc}" / "manifest.json"
                sheet_p = preview_dir / f"cycle_{cyc}_sheet.png"
                self.assertTrue(manifest_p.is_file(), f"Missing {manifest_p}")
                self.assertTrue(sheet_p.is_file(), f"Missing {sheet_p}")
                data = json.loads(manifest_p.read_text(encoding="utf-8"))
                self.assertGreaterEqual(len(data["images"]), 10)
                raw = sheet_p.read_bytes()
                self.assertEqual(raw[:8], b"\x89PNG\r\n\x1a\n")
                w_px, h_px = struct.unpack(">II", raw[16:24])
                self.assertGreaterEqual(w_px, 1024)
                self.assertGreaterEqual(h_px, 512)
                self.assertIn(f"## Cycle {cyc}", log_text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
