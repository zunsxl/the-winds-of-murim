"""T-TOOL-36. Reload D3 modular kits, BLD_D3_040 north relief, and connective framing in project Python."""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import struct
import sys
import unittest

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
for folder in ("art", "city", "dcc", "ue_import"):
    path_str = str(ROOT / "tools" / folder)
    if path_str not in sys.path:
        sys.path.insert(0, path_str)

import build_shuangjin_interiors as interiors
import city_coverage as coverage
import shuangjin_common as sj
from import_shuangjin_assets import Plan
from lint_art import inspect_fbx_extended
from regions.shuangjin import d3
from regions.shuangjin.d3 import subzone_guild_west as guild_west
from test_shuangjin_d5_a import _bvh_tris_intersect, _world_tris
from test_shuangjin_sites import feet, landscape, surface, triangles, world

FROZEN_D3 = {
    "SM_Conn_Paifang_03": "ce5d12e83d4d06fea026d02f78cd5428807f7814086797c4c9d98cb8fc2cd1e4",
    "SM_Conn_MasonryRetain_03": "e1c134464d2acdd675654d55940af390b0394c386cd5b273b811cb851752d898",
    "SM_Landmark_CustomsHouse_Ext": "4e99e112a4835fcf4e0a1cb2da8814cbdbcfbe3be6be50af4ce285b03b1a52f8",
    "SM_Landmark_CustomsHouse_Int": "0576848959241fea7d4b0459ab400697341d10b9d14057d3536ede0eb139cab2",
}
EXPECTED_KIT_SLOTS = [
    "TimberWrap",
    "PlasterWrap",
    "RoofTileWrap",
    "StoneWrap",
    "LatticeClamp",
    "TimberWrapDry",
]


def _poly_min_dist_2d(poly_a, poly_b):
    """Minimum Euclidean 2D distance between two convex polygons in cm."""
    def _pt_seg(p, a, b):
        dx, dy = b[0] - a[0], b[1] - a[1]
        l2 = dx * dx + dy * dy
        t = 0.0 if l2 < 1e-9 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2))
        return math.hypot(p[0] - (a[0] + t * dx), p[1] - (a[1] + t * dy))

    best = float("inf")
    for p in poly_a:
        for i in range(len(poly_b)):
            best = min(best, _pt_seg(p, poly_b[i], poly_b[(i + 1) % len(poly_b)]))
    for p in poly_b:
        for i in range(len(poly_a)):
            best = min(best, _pt_seg(p, poly_a[i], poly_a[(i + 1) % len(poly_a)]))
    return best


class CustomsArchitecture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layout = sj.load_layout()
        cls.catalog = sj.load_catalog()
        cls.d3_lots = {
            r["id"]: r for r in cls.layout["Lots"] if r["districtId"].startswith("D3_")
        }
        cls.d3_conns = {
            r["id"]: r for r in cls.layout["Connectives"] if r["id"].startswith("CONN_D3_")
        }
        cls.kits = {
            f"SM_Kit_D3_{i:02d}": inspect_fbx_extended(
                ROOT / cls.catalog[f"SM_Kit_D3_{i:02d}"]["mesh"]
            )
            for i in range(1, 14)
        }
        with Image.open(ROOT / "Staging/Terrain/T_Shuangjin_H16.png") as image:
            cls.h16 = (np.asarray(image).astype(float) - 32768.0) / 1.28

    def test_ashlar_has_recessed_joints_on_both_faces(self):
        # Stone faces must stop the light. A solid collision slab behind
        # an open joint would pass the ordinary contact checks.
        for stem, half, depth, blocks in (("SM_Kit_D3_03", 280, 410, 7),
                                           ("SM_Kit_D3_04", 290, 420, 8)):
            kit = self.kits[stem]
            mask = np.asarray(kit.poly_material_indices) == kit.material_names.index("StoneWrap")
            stone = np.asarray(kit.render_verts_m)[np.asarray(kit.render_polys)[mask]]*100
            # Project along local X through the plinth, just inside each
            # edge of the old slot and at its centre. Dimensions in cm.
            joints = np.linspace(-depth, depth, blocks+1)[1:-1]
            u, v, inset = np.meshgrid(joints, (22.6, 33, 43.9), (-.7, 0, .7))
            for side in (-1, 1):
                with self.subTest(kit=stem, side=side):
                    # Orient the outer normal upwards, then turn the
                    # same section over to check the face in the room.
                    faces = stone[:, ::side, :][:, :, [1, 2, 0]]*(1, 1, side)
                    probes = np.c_[(u+inset).ravel(), v.ravel(), np.full(u.size, half-10)]
                    outside = surface(faces, probes, 11)
                    flip = (1, 1, -1)
                    inside = -surface(faces[:, ::-1]*flip, probes*flip, 11)
                    self.assertTrue(np.isfinite(outside).all() and np.isfinite(inside).all())
                    self.assertGreaterEqual((outside-inside).min(), 14)
                    self.assertLessEqual(outside.max(), half-.5)
                    self.assertGreaterEqual(inside.min(), half-19.5)
                    flank = probes+(2.5, 0, 0)
                    np.testing.assert_allclose(surface(faces, flank, 11), half, atol=.01, rtol=0)

    def test_party_stair_grip_and_clearance_from_foot_to_landing(self):
        # Check halfway between spindles. The raised grip and separate
        # lower rail stay outside the 200 cm by 320 cm stair section.
        for stem, half in (("SM_Kit_D3_03", 280), ("SM_Kit_D3_04", 290)):
            geometry = dict(triangles(self.kits[stem]))
            rank = np.arange(20)+.5
            y = 104-rank*19
            z = rank*18
            x = np.full_like(y, 235-half)
            hand = np.c_[x, y, z+103]
            grip = surface(geometry["visible"], hand, 5)
            with self.subTest(kit=stem):
                self.assertTrue(np.isfinite(grip).all())
                self.assertGreaterEqual((grip-z).min(), 102)
                rail = surface(geometry["visible"], np.c_[x, y, z+60], 5)
                self.assertTrue(np.isfinite(rail).all())
                for kind, faces in geometry.items():
                    dx, station = np.meshgrid(np.arange(-100, 101, 5), np.arange(20))
                    walk = np.c_[128-half+dx.ravel(), y[station].ravel(), (station.ravel()+1)*18]
                    floor = surface(faces, walk, 4)
                    np.testing.assert_allclose(floor, walk[:, 2], atol=3, rtol=0, err_msg=kind)
                    walk[:, 2] = floor+160
                    flip = (1, 1, -1)
                    over = surface(faces[:, ::-1]*flip, walk*flip, 159.99)
                    self.assertFalse(np.isfinite(over).any(), kind)

    def test_party_wall_zero_protrusion_and_clerestory_relief(self):
        for stem, half_x, min_bays, y_lo, y_hi in (
            ("SM_Kit_D3_04", 290.0, 5, -335.0, 415.0),
            ("SM_Kit_D3_03", 280.0, 4, -320.0, 405.0),
        ):
            ext = self.kits[stem]
            verts = np.asarray(ext.render_verts_m, dtype=float) * 100.0
            polys = np.asarray(ext.render_polys)
            mats = np.asarray(ext.poly_material_indices)
            uv0 = np.asarray(ext.uv0_per_corner, dtype=float).reshape(-1, 3, 2)

            # Party wall span must be strictly 0.0 cm proud of +/-half_x.
            side_verts = verts[
                (np.abs(verts[:, 0]) >= half_x - 18.5)
                & (verts[:, 1] >= y_lo)
                & (verts[:, 1] <= y_hi)
                & (verts[:, 2] >= -34.5)
                & (verts[:, 2] <= 715.0)
            ]
            self.assertGreater(len(side_verts), 100, stem)
            self.assertLessEqual(float(np.abs(side_verts[:, 0]).max()), half_x + 1e-3, stem)

            # Flush dark-walnut timber pilasters & horizontal floor-beam ledger band at |X| == half_x.
            wood_idx = ext.material_names.index("TimberWrap")
            wood_tris = verts[polys[mats == wood_idx]]
            flush_wood = wood_tris[
                (np.abs(wood_tris[:, :, 0]).max(axis=1) >= half_x - 0.1)
                & (wood_tris[:, :, 1].min(axis=1) >= -420.5)
                & (wood_tris[:, :, 1].max(axis=1) <= 420.5)
            ]
            self.assertGreater(len(flush_wood), 80, f"{stem}: missing flush side timber relief")
            # Ledger band spans 1F/2F seam Z in [326, 385].
            ledger = flush_wood[
                (flush_wood[:, :, 2].min(axis=1) >= 325.0)
                & (flush_wood[:, :, 2].max(axis=1) <= 386.0)
            ]
            self.assertGreater(len(ledger), 20, f"{stem}: missing floor-beam ledger band")
            # At least min_bays + 1 vertical pilaster stations along Y.
            pilaster_tris = flush_wood[
                (flush_wood[:, :, 2].min(axis=1) <= 100.0)
                & (flush_wood[:, :, 2].max(axis=1) >= 300.0)
            ]
            y_stations = np.unique(np.round(pilaster_tris[:, :, 1].mean(axis=1) / 20.0))
            self.assertGreaterEqual(len(y_stations), min_bays + 1, stem)

            # Zero coplanar face overlap on the flush outer party planes (|X| == half_x, Y in [-335, 415]).
            # Each butt-jointed timber/stone outer rectangle must have strictly disjoint YZ interiors.
            for side_sign in (-1.0, 1.0):
                plane_x = side_sign * half_x
                flush_mask = (
                    (np.abs(verts[polys, 0] - plane_x).max(axis=1) < 0.05)
                    & (verts[polys, 1].min(axis=1) >= y_lo)
                    & (verts[polys, 1].max(axis=1) <= y_hi)
                    & (verts[polys, 2].min(axis=1) >= -34.5)
                    & (verts[polys, 2].max(axis=1) <= 715.0)
                )
                plane_tris = verts[polys[flush_mask]]
                # Keep outward-facing triangles only (normal along side_sign * +X).
                e1 = plane_tris[:, 1] - plane_tris[:, 0]
                e2 = plane_tris[:, 2] - plane_tris[:, 0]
                nx = e1[:, 1] * e2[:, 2] - e1[:, 2] * e2[:, 1]
                out_tris = plane_tris[nx * side_sign > 1e-3]
                # Group triangles by unique (y0, y1, z0, z1) quad bounds and verify zero interior overlap.
                quads = sorted(
                    {
                        (
                            round(float(t[:, 1].min()), 2),
                            round(float(t[:, 1].max()), 2),
                            round(float(t[:, 2].min()), 2),
                            round(float(t[:, 2].max()), 2),
                        )
                        for t in out_tris
                    }
                )
                self.assertGreater(len(quads), 20, stem)
                for qi, (ay0, ay1, az0, az1) in enumerate(quads):
                    for by0, by1, bz0, bz1 in quads[qi + 1 :]:
                        y_ov = min(ay1, by1) - max(ay0, by0)
                        z_ov = min(az1, bz1) - max(az0, bz0)
                        self.assertFalse(
                            y_ov > 0.2 and z_ov > 0.2,
                            f"{stem} side {side_sign:+.0f} coplanar overlap: {(ay0,ay1,az0,az1)} vs {(by0,by1,bz0,bz1)}",
                        )

            # Segmented ashlar plinth strictly on ground floor (Z <= 60, min Z <= -24) and ZERO 2F stone stripe.
            stone_idx = ext.material_names.index("StoneWrap")
            stone_tris = verts[polys[mats == stone_idx]]
            side_stone = stone_tris[
                (np.abs(stone_tris[:, :, 0]).max(axis=1) >= half_x - 0.5)
                & (stone_tris[:, :, 1].min(axis=1) >= -420.5)
                & (stone_tris[:, :, 1].max(axis=1) <= 420.5)
                & (stone_tris[:, :, 2].min(axis=1) <= 715.0)
            ]
            self.assertLessEqual(float(side_stone[:, :, 2].min()), -24.0 + 1e-3, stem)
            level1_stone = side_stone[side_stone[:, :, 2].min(axis=1) > 100.0]
            self.assertEqual(len(level1_stone), 0, f"{stem}: residual Level 1 stone stripe on party wall")

            # Recessed upper clerestory lattice transom (3.0 cm inset mullions + LatticeClamp screen).
            lat_idx = ext.material_names.index("LatticeClamp")
            lat_mask = mats == lat_idx
            lat_tris = verts[polys[lat_mask]]
            side_lat = lat_tris[
                (np.abs(lat_tris[:, :, 0]).min(axis=1) >= half_x - 18.0)
                & (lat_tris[:, :, 2].min(axis=1) >= 570.0)
                & (lat_tris[:, :, 2].max(axis=1) <= 695.0)
            ]
            self.assertGreaterEqual(len(side_lat), 16, f"{stem}: missing recessed upper clerestory lattice")
            self.assertLessEqual(float(np.abs(side_lat[:, :, 0]).max()), half_x - 3.0 + 1e-3, stem)
            # Clamp UVs strictly inside [0.002, 0.998].
            lat_uv = uv0[lat_mask]
            self.assertGreaterEqual(float(lat_uv.min()), 0.002, stem)
            self.assertLessEqual(float(lat_uv.max()), 0.998, stem)

        # Party lots BLD_D3_003/009/027 have 0 BVH clashes against immediate neighbors.
        party_pairs = (
            ("BLD_D3_003", "BLD_D3_001"),
            ("BLD_D3_009", "BLD_D3_008"),
            ("BLD_D3_009", "BLD_D3_010"),
            ("BLD_D3_027", "BLD_D3_026"),
            ("BLD_D3_027", "BLD_D3_028"),
        )
        for a_id, b_id in party_pairs:
            a, b = self.d3_lots[a_id], self.d3_lots[b_id]
            ta = _world_tris(self.kits[a["design"]], a["centerCm"], a["yawDeg"])
            tb = _world_tris(self.kits[b["design"]], b["centerCm"], b["yawDeg"])
            with self.subTest(pair=(a_id, b_id)):
                self.assertFalse(_bvh_tris_intersect(ta, tb))

    def test_d3_kit_roof_repairs_silhouettes_and_budgets(self):
        tri_counts = set()
        for idx in range(1, 14):
            stem = f"SM_Kit_D3_{idx:02d}"
            row = self.catalog[stem]
            ext = self.kits[stem]
            verts = np.asarray(ext.render_verts_m, dtype=float) * 100.0
            polys = np.asarray(ext.render_polys)
            mats = np.asarray(ext.poly_material_indices)
            uv0 = np.asarray(ext.uv0_per_corner, dtype=float).reshape(-1, 3, 2)

            with self.subTest(kit=stem):
                self.assertEqual(ext.material_names, EXPECTED_KIT_SLOTS)
                self.assertEqual(set(ext.poly_material_indices), set(range(len(EXPECTED_KIT_SLOTS))))
                self.assertLessEqual(len(polys), 65000)
                tri_counts.add(len(polys))
                # Bounds & span parity against Catalog.json.
                lo, hi = verts.min(axis=0), verts.max(axis=0)
                span = hi - lo
                nominal = np.asarray(row["spanCm"], dtype=float)
                tol = np.maximum(1.0, nominal * 0.01)
                self.assertTrue(np.all(np.abs(span - nominal) <= tol), (stem, span, nominal))
                self.assertTrue(np.all(np.abs(lo - row["boundsCm"][:3]) <= tol), stem)
                self.assertTrue(np.all(np.abs(hi - row["boundsCm"][3:]) <= tol), stem)
                # Side reach <= 8 cm on GUILD_CUSTOMS_SIDES.
                if stem in sj.GUILD_CUSTOMS_SIDES:
                    lot = next(l for l in self.d3_lots.values() if l["design"] == stem)
                    fp_half_x = max(abs(p[0]) for p in lot["footprintCm"])
                    self.assertLessEqual(float(np.abs(verts[:, 0]).max()) - fp_half_x, 8.1)
                # >= 24 cm stone plinth overlap below floor Z=0.
                stone_idx = ext.material_names.index("StoneWrap")
                stone_z = verts[polys[mats == stone_idx], 2]
                self.assertLessEqual(float(stone_z.min()), -24.0 + 1e-3)
                # Darker replacement-tile roof-repair patch (UV-shifted dark column or ridge saddle).
                tile_idx = ext.material_names.index("RoofTileWrap")
                tile_mask = mats == tile_idx
                tile_tris = verts[polys[tile_mask]]
                roof_floor = 350.0 if row["typology"] == "1StoryWork" else 710.0
                high_tile_uv = uv0[tile_mask][tile_tris[:, :, 2].min(axis=1) > roof_floor]
                # Replacement patch barrels shift U by +0.875 onto T_Arch_RoofClayTile_D dark column.
                self.assertGreater(len(high_tile_uv), 100)
                self.assertGreater(float(high_tile_uv[:, :, 0].max()), 0.55)
        self.assertEqual(len(tri_counts), 13, "All 13 D3 kits must have differentiated geometry")

    def test_bld040_north_return_and_conn111_clearance(self):
        plan = Plan(self.layout, self.catalog)
        plan.add(3, "Street_D3", "D3", "SM_Street_D3_Connections", (0, 0, 0), 0)
        for key in ("BLD_D3_040", "BLD_D3_053"):
            lot = self.d3_lots[key]
            plan.add(3, key, key, lot["design"], lot["centerCm"], lot["yawDeg"])
        c111 = self.d3_conns["CONN_D3_111"]
        self.assertEqual(c111["centerCm"], [-952, -21970, 560])
        plan.add(3, c111["id"], c111["id"], c111["design"], c111["centerCm"], c111["yawDeg"])
        guild_west.build_site_items(plan)

        for req in ("BrokerNorth_PentReturn", "BrokerNorth_SideLantern", "BrokerNorth_GuildPlaque"):
            self.assertIn(req, plan.rows)
        pent = plan.rows["BrokerNorth_PentReturn"]
        lamp = plan.rows["BrokerNorth_SideLantern"]
        plaque = plan.rows["BrokerNorth_GuildPlaque"]
        self.assertEqual(pent["variant"], "SM_Storefront_ArcadeBay_01")
        self.assertEqual(lamp["variant"], "SM_Light_StreetLantern_01")
        self.assertEqual(plaque["variant"], "SM_Trade_Sign_12")
        self.assertEqual(lamp["layer"], "Fixture")
        self.assertIn("M04", lamp["motionIds"])

        # CONN_D3_111 clears both BLD_D3_040 and BLD_D3_053 by >= 29.5 cm.
        c111_bounds = self.catalog[c111["design"]]["boundsCm"]
        c111_poly = [
            sj.transform_cm((x, y, 0), c111["centerCm"], c111["yawDeg"])[:2]
            for x, y in (
                (c111_bounds[0], c111_bounds[1]),
                (c111_bounds[3], c111_bounds[1]),
                (c111_bounds[3], c111_bounds[4]),
                (c111_bounds[0], c111_bounds[4]),
            )
        ]
        for bid in ("BLD_D3_040", "BLD_D3_053"):
            lot = self.d3_lots[bid]
            lot_poly = [
                sj.transform_cm((x, y, 0), lot["centerCm"], lot["yawDeg"])[:2]
                for x, y in lot["footprintCm"]
            ]
            self.assertGreaterEqual(_poly_min_dist_2d(c111_poly, lot_poly), 29.49, bid)

        # Ground contact <= 1.0 cm for PentReturn.
        rim = feet(pent)
        ground_err = float(np.max(np.abs(rim[:, 2] - landscape(self.h16, rim))))
        self.assertLessEqual(ground_err, 1.0)

        # Soffit bearing <= 1.0 cm for SideLantern and GuildPlaque on PentReturn.
        sf_mesh = inspect_fbx_extended(ROOT / self.catalog[pent["variant"]]["mesh"])
        self.assertTrue(interiors.lamp_bears_on_soffit(sf_mesh, lamp["offsetCm"]))
        self.assertTrue(interiors.lamp_bears_on_soffit(sf_mesh, plaque["offsetCm"]))
        _, sf_tris = next(triangles(sf_mesh))
        sf_world = world(sf_tris, pent)[:, ::-1] * np.array([1.0, 1.0, -1.0])
        for item in (lamp, plaque):
            item_mesh = inspect_fbx_extended(ROOT / self.catalog[item["variant"]]["mesh"])
            vw = world(np.asarray(item_mesh.render_verts_m, dtype=float) * 100.0, item)
            pts = vw[vw[:, 2] > vw[:, 2].max() - 0.15] * np.array([1.0, 1.0, -1.0])
            self.assertLessEqual(float(np.max(np.abs(pts[:, 2] - surface(sf_world, pts, 5.0)))), 1.0, item["id"])

        # Zero BVH interpenetration across BrokerNorth_*, BLD_D3_040, BLD_D3_053, CONN_D3_111.
        t_pent = _world_tris(sf_mesh, pent["locationCm"], pent["yawDeg"])
        t_b40 = _world_tris(self.kits["SM_Kit_D3_04"], self.d3_lots["BLD_D3_040"]["centerCm"], self.d3_lots["BLD_D3_040"]["yawDeg"])
        t_b53 = _world_tris(self.kits["SM_Kit_D3_05"], self.d3_lots["BLD_D3_053"]["centerCm"], self.d3_lots["BLD_D3_053"]["yawDeg"])
        t_c111 = _world_tris(
            inspect_fbx_extended(ROOT / self.catalog[c111["design"]]["mesh"]),
            c111["centerCm"],
            c111["yawDeg"],
        )
        # Check the projecting porches and eaves, not only the lot footprints.
        for building in (t_b40, t_b53):
            self.assertGreaterEqual(building[:, :, 0].min() - t_c111[:, :, 0].max(), 10.0)
        t_lamp = _world_tris(
            inspect_fbx_extended(ROOT / self.catalog[lamp["variant"]]["mesh"]),
            lamp["locationCm"],
            lamp["yawDeg"],
            -0.05,
        )
        t_plaque = _world_tris(
            inspect_fbx_extended(ROOT / self.catalog[plaque["variant"]]["mesh"]),
            plaque["locationCm"],
            plaque["yawDeg"],
            -0.05,
        )
        for name, a, b in (
            ("Pent vs B40", t_pent, t_b40),
            ("Pent vs B53", t_pent, t_b53),
            ("Pent vs C111", t_pent, t_c111),
            ("Lamp vs Pent", t_lamp, t_pent),
            ("Lamp vs B40", t_lamp, t_b40),
            ("Lamp vs C111", t_lamp, t_c111),
            ("Plaque vs Pent", t_plaque, t_pent),
            ("Plaque vs B40", t_plaque, t_b40),
            ("Plaque vs Lamp", t_plaque, t_lamp),
        ):
            with self.subTest(bvh=name):
                self.assertFalse(_bvh_tris_intersect(a, b))

    def test_bld055_north_terminus_and_connective_framing(self):
        b55 = self.d3_lots["BLD_D3_055"]
        self.assertEqual(b55["design"], "SM_Kit_D3_07")
        self.assertEqual(b55["apertureKind"], "OpenStorefront")
        self.assertEqual(b55["centerCm"], [-1140, -26350, 545])
        self.assertEqual(b55["yawDeg"], 180)
        # 3-story apex rises >= 18.5 m world Z sealing the bare northern cliff vista.
        b55_tris = _world_tris(self.kits["SM_Kit_D3_07"], b55["centerCm"], b55["yawDeg"])
        self.assertGreaterEqual(float(b55_tris[:, :, 2].max()), 1850.0)
        self.assertGreaterEqual(float(b55_tris[:, :, 0].max() - b55_tris[:, :, 0].min()), 780.0)
        # Clears flanking BLD_D3_028 (>= 125 cm) and BLD_D3_041 (>= 160 cm) with 0 BVH overlap.
        b55_poly = [sj.transform_cm((x, y, 0), b55["centerCm"], b55["yawDeg"])[:2] for x, y in b55["footprintCm"]]
        for neighbor, min_cm in (("BLD_D3_028", 125.0), ("BLD_D3_041", 160.0)):
            nlot = self.d3_lots[neighbor]
            npoly = [sj.transform_cm((x, y, 0), nlot["centerCm"], nlot["yawDeg"])[:2] for x, y in nlot["footprintCm"]]
            self.assertGreaterEqual(_poly_min_dist_2d(b55_poly, npoly), min_cm, neighbor)
            ntris = _world_tris(self.kits[nlot["design"]], nlot["centerCm"], nlot["yawDeg"])
            self.assertFalse(_bvh_tris_intersect(b55_tris, ntris), neighbor)

        # Relocated CONN_D3_103 clears CONN_D3_015 by >= 20.7 m (20.8 m contract) and BLD_D3_031 by >= 450 cm.
        c103 = self.d3_conns["CONN_D3_103"]
        c015 = self.d3_conns["CONN_D3_015"]
        self.assertEqual(c103["centerCm"], [4200, -25100, 630])
        self.assertGreaterEqual(math.dist(c103["centerCm"][:2], c015["centerCm"][:2]), 2070.0)
        b31 = self.d3_lots["BLD_D3_031"]
        self.assertGreaterEqual(math.dist(c103["centerCm"][:2], b31["centerCm"][:2]), 450.0)

        # Additive connectives CONN_D3_109..112 present with zero BVH overlap against nearby buildings.
        for cid in ("CONN_D3_109", "CONN_D3_110", "CONN_D3_111", "CONN_D3_112"):
            self.assertIn(cid, self.d3_conns)
        self.assertGreaterEqual(self.d3_conns["CONN_D3_109"]["headroomClearCm"], 360)

        # All 7 D3 ground links have 0 corridor building gaps >= 15 m (max <= 1352 cm; Guild West <= 872 cm).
        d3_links = [r for r in self.layout["Links"] if r["ownerId"] == "D3"]
        street_links = [r for r in d3_links if r["kind"] in ("street", "alley", "quay", "stair_street")]
        self.assertEqual(len(street_links), 7)
        max_gap_cm, gaps = coverage.corridor_gaps(list(self.d3_lots.values()), d3_links)
        self.assertEqual(gaps, [], f"D3 corridor gaps >= 15 m: {gaps}")
        self.assertLessEqual(max_gap_cm, 1360.0)

    def test_zero_close_pair_eave_overlaps_and_frozen_zero_drift(self):
        # Frozen HUB_D3_01 & LM_CustomsHouse FBXs remain byte-identical.
        self.assertEqual(set(FROZEN_D3), set(d3.FROZEN_D3_FBXS))
        for stem, expected_sha in FROZEN_D3.items():
            actual = hashlib.sha256((ROOT / self.catalog[stem]["mesh"]).read_bytes()).hexdigest()
            self.assertEqual(actual, expected_sha, stem)

        # Zero BVH building/eave overlaps across all 65 D3 standing buildings.
        self.assertEqual(len(self.d3_lots), 65)
        meshes = dict(self.kits)
        for lot in self.d3_lots.values():
            design = lot["design"]
            if design not in meshes:
                meshes[design] = [
                    inspect_fbx_extended(ROOT / self.catalog[f"{design}_{p}"]["mesh"])
                    for p in ("Ext", "Int")
                ]
        lots = list(self.d3_lots.values())
        world_cache = {}
        for i, a in enumerate(lots):
            for b in lots[i + 1 :]:
                if math.dist(a["centerCm"][:2], b["centerCm"][:2]) > 1600.0:
                    continue
                for row in (a, b):
                    if row["id"] not in world_cache:
                        entry = meshes[row["design"]]
                        parts = entry if isinstance(entry, list) else [entry]
                        world_cache[row["id"]] = np.vstack(
                            [_world_tris(g, row["centerCm"], row["yawDeg"]) for g in parts]
                        )
                with self.subTest(pair=(a["id"], b["id"])):
                    self.assertFalse(_bvh_tris_intersect(world_cache[a["id"]], world_cache[b["id"]]))

    def test_wave2_cycles_render_budget_and_evidence(self):
        previews = ROOT / "Saved/Previews/ARCH-004"
        if not previews.is_dir():
            self.skipTest("Local Cycles plates are gitignored and absent in fresh checkouts")
        rounds = sorted(p for p in previews.iterdir() if p.is_dir() and p.name.startswith("round_"))
        self.assertLessEqual(len(rounds), 2, f"Exceeded 2-round render budget: {[p.name for p in rounds]}")
        self.assertEqual([p.name for p in rounds], ["round_1_before", "round_2_after"])
        m1 = json.loads((previews / "round_1_before/manifest.json").read_text(encoding="utf-8"))
        m2 = json.loads((previews / "round_2_after/manifest.json").read_text(encoding="utf-8"))
        self.assertEqual((m2["device"], m2["threads"]), ("CPU", 2))
        required_views = (
            "C01_GuildWest_Northbound",
            "C02_GuildWest_Southbound",
            "BLD040_NorthFlank_Close",
            "BLD040_SouthFlank_Close",
            "BLD055_NorthTerminus",
            "C05_CustomsTransferTransition",
            "C07_Probe203_PaifangResolved",
            "C09_GuildEastCross_GapClosed",
            "C10_EastGuildRetainingTerrace",
            "D3_Roofline_AerialOblique",
        )
        for cam in required_views:
            self.assertIn(cam, m2["views"], cam)
            p2 = previews / "round_2_after" / m2["views"][cam]["file"]
            raw = p2.read_bytes()
            self.assertEqual(raw[:8], b"\x89PNG\r\n\x1a\n", cam)
            w, h = struct.unpack(">II", raw[16:24])
            self.assertGreaterEqual(min(w, h), 540, cam)
            self.assertEqual(hashlib.sha256(raw).hexdigest(), m2["views"][cam]["sha256"], cam)
            if cam in m1["views"]:
                self.assertNotEqual(m1["views"][cam]["sha256"], m2["views"][cam]["sha256"], cam)
        critique = (previews / "critique_log.md").read_text(encoding="utf-8")
        self.assertIn("Round 1", critique)
        self.assertIn("Round 2", critique)


if __name__ == "__main__":
    unittest.main(verbosity=2)
