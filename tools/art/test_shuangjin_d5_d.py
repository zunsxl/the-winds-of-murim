"""T-TOOL-20: Wave 2 D5 SubZone_D reloaded-FBX physical truth, craft & D4/D6 boundary verification (ARCH-007).

Verifies all ARCH-007 invariants on reloaded FBXs and baked H16:
- New bespoke SJ0213 ART-033 FBX SM_Conn_MasonryRetain_11.fbx (CONN_D5_084 Southern Panoramic
  Overlook Balustrade & Retaining Wall: 960x140x385 cm, low_z=-240, top Z=+145 cm, <= 25k tris,
  all 3 catalog slots used, UBX hulls inside bounds, Foot socket, full 340 cm LNK_D5_SouthTerraceCrest
  walkway clear, <= 105 cm level parapet preserving eye-level vista)
- Strictly frozen 3A anchor FBXs (SM_Conn_CourtyardWall_05.fbx, SM_Conn_OverheadSpan_05.fbx)
  remain byte-identical to pre-ARCH-006 BASE_COMMIT (ARCH-006 owns SM_Conn_CourtyardWall_11.fbx)
- All 28 SubZone_D furnished interiors across all 18 lots (Y in [+6200, +16000]: 12 existing +
  BLD_D5_106..110 and BLD_D5_112 incl. 3-story BLD_D5_108 Southern Clan Weaver Hall & BLD_D5_110 Crest Tea-Garden
  Cottage) with all 3 layers, preserved {spaceId}_Counter & Shelves on all three open storefronts
  (BLD_D5_106_Sp_01, BLD_D5_107_Sp_01, BLD_D5_112_Sp_01), 42x192 cm standing-body entrance reachability, zero
  overlaps, and deterministic repeatability
- 5 stalls (STL_D5_022..024, 027..028) & 9 scenes (SCN_D5_38..44, 49..50 incl. connective-anchored
  SCN_D5_43 -> CONN_D5_083) with non-modulo angled tabletop compositions & <= 1.0 cm ground seating
  on reloaded SM_Street_D5_Connections + dual-diagonal H16
- Explicit D4/D6 non-encroachment proof across all SubZone_D lots, connectives, stalls, scenes &
  build_site_items() placements + zero mutation of protected HUB_D5_01 odd stalls
- SubZone_D build_site_items(plan) overlook newel lanterns, bench tea steam (M11), dry under-rafter
  CONN_D5_083 smoldering bronze brazier (M13+M12) on its dais and straw rain-cape on the bench,
  locked Cycles cameras (C8_SubZone_D_Orchard, C9_SubZone_D_Crest), and >= 4 Cycles critique rounds.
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
import build_shuangjin_interiors as bi
import build_shuangjin_scenes as bs
import import_shuangjin_assets as imp
from lint_art import check_connective, inspect_fbx_extended
from test_shuangjin_sites import feet, mesh, surface, triangles, world
from regions.shuangjin import d5 as d5_hooks
from regions.shuangjin.d5 import subzone_d
from test_shuangjin_d5_foundation import (
    h16_diagonals_cm,
    obb_gap_2d,
    ray_top_z,
)

BASE_COMMIT = "0de5cdec271d63007969acdf269877e1334e3b03"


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


def _make_test_plan(layout, catalog):
    class _TestPlan:
        def __init__(self):
            self.layout = layout
            self.catalog = catalog
            self.rows = {}
            for c in layout["Connectives"]:
                self.rows[c["id"]] = dict(
                    id=c["id"],
                    ownerId=c["id"],
                    variant=c["design"],
                    locationCm=c["centerCm"],
                    yawDeg=c["yawDeg"],
                    connectorIds=[],
                )
            for lot in layout["Lots"]:
                if lot.get("storefrontFrame") and lot["districtId"].startswith("D5_"):
                    sill = catalog[lot["design"]]["sockets"]["Storefront"]
                    pos = sj.transform_cm(sill, lot["centerCm"], lot["yawDeg"])
                    self.rows[lot["id"] + "_Front"] = dict(
                        id=lot["id"] + "_Front",
                        ownerId=lot["id"],
                        variant=lot["storefrontFrame"],
                        locationCm=pos,
                        yawDeg=lot["yawDeg"],
                        connectorIds=[],
                    )
            self.added = []

        def add(
            self,
            d,
            ident,
            owner,
            variant,
            origin,
            yaw,
            offset=(0, 0, 0),
            turn=0,
            support=None,
            layer=None,
            space=None,
            dry=False,
            connectors=(),
        ):
            rec = dict(
                id=ident,
                district=d,
                variant=variant,
                locationCm=sj.transform_cm(offset, origin, yaw),
                yawDeg=yaw + turn,
                supportId=support,
                layer=layer,
                dry=dry,
                motionIds=[],
                sourceId="",
            )
            self.rows[ident] = rec
            self.added.append(rec)
            return rec

        site_items = imp.Plan.site_items

    return _TestPlan()


class TestShuangjinD5SubZoneD(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layout = sj.load_layout()
        cls.catalog = sj.load_catalog()
        cls.h16_cm = (
            np.array(Image.open(ROOT / "Staging/Terrain/T_Shuangjin_H16.png")).astype(float) - 32768.0
        ) * (100.0 / 128.0)
        cls.balustrade = inspect_fbx_extended(ROOT / cls.catalog["SM_Conn_MasonryRetain_11"]["mesh"])
        cls.street_d5 = inspect_fbx_extended(ROOT / cls.catalog["SM_Street_D5_Connections"]["mesh"])
        s_verts = np.asarray(cls.street_d5.render_verts_m, dtype=float) * 100.0
        cls.street_tris = s_verts[np.asarray(cls.street_d5.render_polys)]
        cls.street_lo = cls.street_tris.min(axis=1)
        cls.street_hi = cls.street_tris.max(axis=1)

    def test_masonry_retain_11_contract_bounds_slots_vista_and_walkway_clearance(self):
        """SM_Conn_MasonryRetain_11 meets 960x140x385 cm, low_z=-240, top Z=145, <=25k tris & clears crest walk."""
        stem = "SM_Conn_MasonryRetain_11"
        row = self.catalog[stem]
        ext = self.balustrade
        tris = len(ext.render_polys)
        self.assertGreaterEqual(tris, 8000, f"{stem}: {tris} tris too low for bespoke Song balustrade")
        self.assertLessEqual(tris, 25000, f"{stem}: {tris} tris exceeds 25,000 cap")
        self.assertEqual(ext.material_names, row["slots"])
        self.assertEqual(
            ext.material_names,
            ["ConnectiveStoneClamp", "CurvedFlagstoneClamp", "TimberWrap"],
        )
        self.assertEqual(len(set(ext.poly_material_indices)), 3, f"{stem}: unused material slot")
        self.assertGreater(len(ext.collision_hulls), 0, f"{stem}: missing UBX collision hulls")
        self.assertIn(f"SOCKET_{stem}_Foot", ext.sockets_cm)

        verts = np.asarray(ext.render_verts_m, dtype=float) * 100.0
        lo = verts.min(axis=0)
        hi = verts.max(axis=0)
        span = hi - lo
        for axis, (meas, exp) in enumerate(zip(span, row["spanCm"])):
            tol = max(exp * 0.01, 1.0)
            self.assertLessEqual(abs(meas - exp), tol, f"{stem} axis {axis}: {meas:.2f} vs {exp}")
        self.assertAlmostEqual(float(lo[2]), -240.0, delta=1.0)
        self.assertAlmostEqual(float(hi[2]), 145.0, delta=1.0)

        # Rigid masonry/timber must carry strictly R=0 wind weight if WindWeights exists
        if "WindWeights" in ext.color_layers:
            ww = np.asarray(ext.color_layers["WindWeights"], dtype=float)
            self.assertEqual(float(ww[:, 0].max()), 0.0)

        # Eye-level harbor vista preservation: level overlook bays (X in [-445, +75], away from newels)
        # stay strictly <= 106 cm so a 175 cm eye looks unobstructed over D2/D4/D6.
        bay_mask = (
            (verts[:, 0] > -445.0) & (verts[:, 0] < 75.0)
            & (np.abs(verts[:, 0] + 279.0) > 18.0)
            & (np.abs(verts[:, 0] + 93.0) > 18.0)
        )
        self.assertGreater(int(bay_mask.sum()), 100)
        self.assertLessEqual(float(verts[bay_mask, 2].max()), 106.0, "Overlook balustrade blocks eye-level vista")

        # Full 340 cm LNK_D5_SouthTerraceCrest walkway clearance:
        # Crest node [17950, 14350] has width 340 cm -> south curb Y = 14520.0.
        # CONN_D5_084 at [17950, 14590], yaw=0, local Y min = -70 -> world Y min = 14520.0 (zero encroachment!).
        conn84 = next(c for c in self.layout["Connectives"] if c["id"] == "CONN_D5_084")
        world_y_min = conn84["centerCm"][1] + float(lo[1])
        self.assertGreaterEqual(world_y_min, 14519.0, f"CONN_D5_084 encroaches into crest walkway: Y={world_y_min:.1f}")
        self.assertEqual([], check_connective(ext, row, self.layout))

    def test_readonly_reused_and_frozen_fbxs_unmodified(self):
        """Frozen 3A anchor FBXs remain byte-identical to pre-ARCH-006 BASE_COMMIT."""
        for rel in (
            "Staging/Meshes/Shuangjin/Connectives/SM_Conn_CourtyardWall_05.fbx",
            "Staging/Meshes/Shuangjin/Connectives/SM_Conn_OverheadSpan_05.fbx",
        ):
            base_sha = _git_lfs_sha256(rel, BASE_COMMIT)
            cur_sha = hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()
            self.assertEqual(cur_sha, base_sha, f"Frozen 3A anchor FBX {rel} was modified!")

    def test_subzone_d_interiors_layers_counters_reachability_and_repeatability(self):
        """All 28 rooms across 18 SubZone_D lots pass 3-layer, Counter, reachability & repeatability checks."""
        y_lo, y_hi = subzone_d.Y_BAND_CM
        d_lots = [
            l for l in self.layout["Lots"]
            if l["districtId"].startswith("D5_") and y_lo <= l["centerCm"][1] < y_hi
        ]
        self.assertEqual(len(d_lots), 18)
        d_ids = {l["id"] for l in d_lots}
        for req_id in ("BLD_D5_106", "BLD_D5_107", "BLD_D5_108", "BLD_D5_109", "BLD_D5_110", "BLD_D5_112"):
            self.assertIn(req_id, d_ids)

        d_spaces = [s for s in self.layout["Spaces"] if s["buildingId"] in d_ids]
        self.assertEqual(len(d_spaces), 28)
        specs_a = subzone_d.build_room_specs(self.layout)
        specs_b = subzone_d.build_room_specs(self.layout)
        self.assertEqual(set(specs_a.keys()), {s["id"] for s in d_spaces})
        self.assertEqual(set(specs_a.keys()), set(specs_b.keys()))

        presets = bi.rooms()
        apps = {app["spaceId"]: (p, app) for p in presets for app in p["applications"]}
        open_sf = 0
        for sp in d_spaces:
            p, app = apps[sp["id"]]
            items = bi.apply_task(p, app)
            items_repeat = bi.apply_task(p, app)
            self.assertEqual(items, items_repeat, f"{sp['id']}: non-deterministic interior generation")
            self.assertTrue({"Primary", "Functional", "Incidental"} <= {o["layer"] for o in items}, sp["id"])
            if sp["id"] == "BLD_D5_108_Sp_03":
                self.assertTrue(any(o["id"] == "F5" for o in items), "3-story BLD_D5_108_Sp_03 missing folding screen")
            if sp["hasOpenFrontCounter"]:
                open_sf += 1
                self.assertTrue(any(o["id"] == "Counter" for o in items), f"{sp['id']} missing Counter")
                self.assertTrue(any(o["id"] == "Shelves" for o in items), f"{sp['id']} missing Shelves")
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
        self.assertEqual(open_sf, 3)

    def test_subzone_d_stalls_scenes_ground_contact_and_connective_anchor(self):
        """The five stalls and nine scenes pass angled composition, SCN_D5_43 anchor & <= 1.0 cm contact."""
        hook = subzone_d.build_stall_and_scene_specs(self.layout)
        expected_stalls = {"STL_D5_022", "STL_D5_023", "STL_D5_024", "STL_D5_027", "STL_D5_028"}
        expected_scenes = {f"SCN_D5_{n}" for n in (*range(38, 45), 49, 50)}
        self.assertEqual(set(hook["stalls"].keys()), expected_stalls)
        self.assertEqual(set(hook["scenes"].keys()), expected_scenes)
        for bucket in ("stalls", "scenes", "ground_bearings"):
            self.assertFalse(set(hook.get(bucket, {})) & d5_hooks.PROTECTED_D5_IDS)

        heights = bs.terrain()
        recipes = bs.plans(self.layout, heights)
        by_id = {r["id"]: r for r in recipes}

        # Connective-anchored SCN_D5_43 -> CONN_D5_083 on LNK_D5_SouthTerraceCrest (clear of cloister footprint)
        sc43 = by_id["SCN_D5_43"]
        self.assertEqual(sc43["lotId"], "CONN_D5_083")
        self.assertEqual(sc43["linkId"], "LNK_D5_SouthTerraceCrest")
        conn83 = next(c for c in self.layout["Connectives"] if c["id"] == "CONN_D5_083")
        c83_lo, c83_hi = self.catalog["SM_Conn_MarketArcade_10"]["boundsCm"][:2], self.catalog["SM_Conn_MarketArcade_10"]["boundsCm"][3:5]
        for it in sc43["items"]:
            if it["supportId"] == "Ground":
                wx, wy, _ = sj.transform_cm(it["offsetCm"], sc43["centerCm"], sc43["yawDeg"])
                ib = self.catalog[it["variant"]]["boundsCm"]
                gap = obb_gap_2d(
                    (wx, wy), sc43["yawDeg"] + it["yawDeg"], ib[:2], ib[3:5],
                    conn83["centerCm"], conn83["yawDeg"], c83_lo, c83_hi,
                )
                self.assertGreater(gap, 5.0, f"SCN_D5_43 {it['id']} clips CONN_D5_083: gap={gap:.1f} cm")

        angled_pitches = 0
        for sid in sorted(expected_stalls | expected_scenes):
            rec = by_id[sid]
            child_items = [it for it in rec["items"] if it["supportId"] != "Ground"]
            if any(it["yawDeg"] != 0 for it in child_items):
                angled_pitches += 1
            for it in rec["items"]:
                if it["supportId"] != "Ground":
                    continue
                wx, wy, wz = sj.transform_cm(it["offsetCm"], rec["centerCm"], rec["yawDeg"])
                pz = ray_top_z(self.street_tris, self.street_lo, self.street_hi, wx, wy, wz + 60.0)
                h_lo, h_hi = h16_diagonals_cm(self.h16_cm, wx, wy)
                err = abs(wz - pz) if pz is not None else min(abs(wz - h_lo), abs(wz - h_hi))
                if pz is not None and err > 1.0:
                    err = min(err, abs(wz - h_lo), abs(wz - h_hi))
                self.assertLessEqual(err, 1.01, f"{sid} {it['id']} ground contact err {err:.2f} cm")
            for it in rec.get("backStock", []):
                if it["supportId"] != "Ground":
                    continue
                wx, wy, wz = it["locationCm"]
                pz = ray_top_z(self.street_tris, self.street_lo, self.street_hi, wx, wy, wz + 60.0)
                h_lo, h_hi = h16_diagonals_cm(self.h16_cm, wx, wy)
                err = abs(wz - pz) if pz is not None else min(abs(wz - h_lo), abs(wz - h_hi))
                self.assertLessEqual(err, 1.01, f"{sid} backStock {it['id']} err {err:.2f} cm")
        self.assertGreaterEqual(angled_pitches, 8, "Expected non-modulo angled place settings across SubZone_D")

    def test_explicit_d4_and_d6_non_encroachment(self):
        """Explicit proof that ZERO SubZone_D lots, connectives, stalls, scenes, or site items encroach D4 or D6."""
        y_lo, y_hi = subzone_d.Y_BAND_CM
        d_lots = [
            l for l in self.layout["Lots"]
            if l["districtId"].startswith("D5_") and y_lo <= l["centerCm"][1] < y_hi
        ]
        d_conns = [c for c in self.layout["Connectives"] if c["id"].startswith("CONN_D5_") and c["centerCm"][1] >= y_lo]
        d4_d6_lots = [l for l in self.layout["Lots"] if l["districtId"].startswith(("D4_", "D6_"))]
        d4_d6_conns = [c for c in self.layout["Connectives"] if c["id"].startswith(("CONN_D4_", "CONN_D6_"))]

        # 1. Strict D5 territorial envelope: X >= 15000 cm (east of D4 rim), Y <= 16000 cm (north of D6)
        for lot in d_lots:
            b = self.catalog[lot["design"]]["boundsCm"]
            for cx_l in (b[0], b[3]):
                for cy_l in (b[1], b[4]):
                    wx, wy, _ = sj.transform_cm((cx_l, cy_l, 0.0), lot["centerCm"], lot["yawDeg"])
                    self.assertGreaterEqual(wx, 15000.0, f"{lot['id']} crosses west into D4 (X={wx:.1f})")
                    self.assertLessEqual(wy, 16000.0, f"{lot['id']} crosses south into D6 (Y={wy:.1f})")

        for conn in d_conns:
            b = self.catalog[conn["design"]]["boundsCm"]
            for cx_l in (b[0], b[3]):
                for cy_l in (b[1], b[4]):
                    wx, wy, _ = sj.transform_cm((cx_l, cy_l, 0.0), conn["centerCm"], conn["yawDeg"])
                    self.assertGreaterEqual(wx, 15000.0, f"{conn['id']} crosses west into D4 (X={wx:.1f})")
                    self.assertLessEqual(wy, 16000.0, f"{conn['id']} crosses south into D6 (Y={wy:.1f})")

        # 2. Positive 2D SAT OBB gap from every D4 and D6 lot/connective against CONN_D5_084 & all SubZone_D lots
        bal_v = np.asarray(self.balustrade.render_verts_m, dtype=float) * 100.0
        bal_lo, bal_hi = bal_v.min(axis=0)[:2], bal_v.max(axis=0)[:2]
        conn84 = next(c for c in d_conns if c["id"] == "CONN_D5_084")
        for neighbor in d4_d6_lots:
            nrow = self.catalog.get(neighbor["design"]) or self.catalog[f"{neighbor['design']}_Ext"]
            nb = nrow["boundsCm"]
            gap = obb_gap_2d(
                conn84["centerCm"], conn84["yawDeg"], bal_lo, bal_hi,
                neighbor["centerCm"], neighbor["yawDeg"], nb[:2], nb[3:5],
            )
            self.assertGreaterEqual(gap, 200.0, f"CONN_D5_084 too close to {neighbor['id']}: {gap:.1f} cm")
        for neighbor in d4_d6_conns:
            nb = self.catalog[neighbor["design"]]["boundsCm"]
            gap = obb_gap_2d(
                conn84["centerCm"], conn84["yawDeg"], bal_lo, bal_hi,
                neighbor["centerCm"], neighbor["yawDeg"], nb[:2], nb[3:5],
            )
            self.assertGreaterEqual(gap, 200.0, f"CONN_D5_084 too close to {neighbor['id']}: {gap:.1f} cm")

        # 3. Every SubZone_D build_site_items() placement stays strictly inside D5 (X >= 15000, Y <= 16000)
        tp = _make_test_plan(self.layout, self.catalog)
        subzone_d.build_site_items(tp)
        for item in tp.added:
            wx, wy, _ = item["locationCm"]
            self.assertGreaterEqual(wx, 15000.0, f"Site item {item['id']} encroaches D4 (X={wx:.1f})")
            self.assertLessEqual(wy, 16000.0, f"Site item {item['id']} encroaches D6 (Y={wy:.1f})")

    def test_site_items_motion_anchors_cameras_and_cycles_rounds(self):
        """build_site_items(plan) places overlook lanterns, tea steam, dry brazier/cape; >= 4 Cycles verified."""
        tp = _make_test_plan(self.layout, self.catalog)
        subzone_d.build_site_items(tp)
        self.assertGreaterEqual(len(tp.added), 19)
        for item in tp.added:
            self.assertIn(item["variant"], self.catalog)
            self.assertEqual(item["district"], 5)

        by_item = {it["id"]: it for it in tp.added}
        # Overlook newel lanterns & viewing-bench tea steam (M11)
        for lid in ("SouthOverlook_NewelLamp_W", "SouthOverlook_NewelLamp_Mid", "SouthOverlook_NewelLamp_E"):
            self.assertIn(lid, by_item)
        self.assertIn("M11", by_item["SouthOverlook_BenchTeapot"]["motionIds"])
        self.assertIn("M11", by_item["OrchardNoodle_BrothCauldron"]["motionIds"])

        # Sheltered ember and incense anchor opposite the dry viewing bench.
        brazier = by_item["CrestCloister_BronzeBrazier"]
        cape = by_item["CrestCloister_StrawRainCape"]
        self.assertTrue(brazier["dry"])
        self.assertTrue(cape["dry"])
        self.assertIn("M13", brazier["motionIds"])
        self.assertIn("M12", brazier["motionIds"])
        arcade = tp.rows["CONN_D5_083"]
        for kind, faces in triangles(mesh(arcade["variant"])):
            support = world(faces, arcade)
            for prop_id in ("CrestCloister_BronzeBrazier", "CrestCloister_StrawRainCape",
                            "CrestCloister_CloisterTeaFlask"):
                item = by_item[prop_id]
                self.assertEqual(item["supportId"], arcade["id"])
                rim = feet(item)
                dz = rim[:, 2] - surface(support, rim, 4)
                self.assertLessEqual(float(np.abs(dz).max()), 1.0, (prop_id, kind))

        # Locked Cycles cameras anchored on C8_SubZone_D_Orchard & C9_SubZone_D_Crest
        cams = subzone_d.get_cycles_cameras()
        self.assertIn("C8_SubZone_D_Orchard", cams)
        self.assertIn("C9_SubZone_D_Crest", cams)
        self.assertGreaterEqual(len(cams), 10)

        # Verify >= 4 CPU Cycles rounds when local Saved/Previews/ARCH-007 exists
        preview_dir = ROOT / "Saved/Previews/ARCH-007"
        if preview_dir.is_dir():
            log_path = preview_dir / "critique_log.md"
            self.assertTrue(log_path.is_file(), "Missing Saved/Previews/ARCH-007/critique_log.md")
            log_text = log_path.read_text(encoding="utf-8")
            for cyc in (1, 2, 3, 4):
                manifest_p = preview_dir / f"cycle_{cyc}" / "manifest.json"
                sheet_p = preview_dir / f"cycle_{cyc}_sheet.png"
                self.assertTrue(manifest_p.is_file(), f"Missing {manifest_p}")
                self.assertTrue(sheet_p.is_file(), f"Missing {sheet_p}")
                data = json.loads(manifest_p.read_text(encoding="utf-8"))
                self.assertGreaterEqual(len(data["images"]), 12)
                raw = sheet_p.read_bytes()
                self.assertEqual(raw[:8], b"\x89PNG\r\n\x1a\n")
                w_px, h_px = struct.unpack(">II", raw[16:24])
                self.assertGreaterEqual(w_px, 1024)
                self.assertGreaterEqual(h_px, 512)
                self.assertIn(f"## Cycle {cyc}", log_text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
