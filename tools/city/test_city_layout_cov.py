"""Fast, zero-LFS coverage suite for Shuangjin layout compiler, geometry, census and validator."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

_CITY_DIR = Path(__file__).resolve().parent
if str(_CITY_DIR) not in sys.path:
    sys.path.insert(0, str(_CITY_DIR))

import build_layout
import shuangjin_census as census
import shuangjin_v3_census as v3_census
import shuangjin_v3_geom as geom
import shuangjin_v3_specs as sp
import shuangjin_v3_validate as validate


def _write_synthetic_vars(root: Path, *, flat_coast: bool = False) -> Path:
    vars_path = root / "ArtSource" / "Terrain" / "Shuangjin.vars.json"
    vars_path.parent.mkdir(parents=True, exist_ok=True)
    coast = [[-100.0, -50.0], [-90.0, -50.0], [-80.0, 50.0]] if flat_coast else [[-100.0, -50.0], [-80.0, 50.0]]
    payload = {
        "coastXYm": coast,
        "canals": {
            "North": {"halfWidthM": 6.0, "pointsM": [[-80.0, -10.0], [20.0, -10.0]]},
            "South": {"halfWidthM": 6.0, "pointsM": [[-80.0, 20.0], [20.0, 20.0]]},
            "Cross": {"halfWidthM": 4.0, "pointsM": [[-20.0, -10.0], [-20.0, 20.0]]},
        },
    }
    vars_path.write_text(json.dumps(payload), encoding="utf-8")
    return vars_path


def _make_geo(tmp: Path, *, flat_coast: bool = False) -> geom.TerrainGeography:
    return geom.TerrainGeography(_write_synthetic_vars(tmp, flat_coast=flat_coast))


def _make_valid_root_and_page(
    *,
    kind: str = "Lots",
    district: int = 1,
    page_num: int = 1,
    rows: list | None = None,
    root_schema: int = 3,
    root_rev: int = sp.REVISION,
    page_schema: int = 3,
    page_rev: int = sp.REVISION,
    page_kind: str | None = None,
    page_district: int | None = None,
    page_page: int | None = None,
    omit_page_file: bool = False,
) -> dict[str, bytes]:
    rows_val = rows if rows is not None else [{"id": "ROW_1", "kind": "OpenAir", "apertureKind": "OpenAir"}]
    page_obj = {
        "schemaVersion": page_schema,
        "revision": page_rev,
        "kind": page_kind or kind,
        "district": district if page_district is None else page_district,
        "page": page_num if page_page is None else page_page,
        "rows": rows_val,
    }
    raw_page = geom.serialize_json(page_obj)
    desc = {
        "kind": kind,
        "district": district,
        "page": page_num,
        "count": len(rows_val),
        "sha256": hashlib.sha256(raw_page).hexdigest(),
    }
    b_root = {
        "schemaVersion": root_schema,
        "revision": root_rev,
        "standingBuildingCount": census.TOTALS["Standing"],
        "openStorefrontCount": census.TOTALS["Fronts"],
        "parts": [desc] if kind != "Doors" else [],
    }
    d_root = {
        "schemaVersion": root_schema,
        "revision": root_rev,
        "doorCount": 0,
        "parts": [desc] if kind == "Doors" else [],
    }
    files: dict[str, bytes] = {
        "ShuangjinBuildings.json": geom.serialize_json(b_root),
        "ShuangjinDoors.json": geom.serialize_json(d_root),
        "ShuangjinMotion.json": geom.serialize_json(sp.MOTION_CONFIG),
    }
    if not omit_page_file:
        files[f"SJ_{kind}_D{district}_{page_num:02d}.json"] = raw_page
    return files


class CensusEdgeTests(unittest.TestCase):
    def test_census_short_tuple_and_missing_pages(self) -> None:
        bad_counts = {**census.EXPECTED, "Standing": (1, 2, 3)}
        errs = census.count_errors(bad_counts)
        self.assertIn("Standing must include D1 through D6", errs)
        missing_errs = census.validate_pages({"Lots": []}, {}, {}, {})
        self.assertTrue(missing_errs and "Missing census pages" in missing_errs[0])

    def test_v3_census_unclassified_link(self) -> None:
        tables = {
            "Lots": [],
            "Spaces": [],
            "Cover": [],
            "Doors": [],
            "Links": [{"id": "LNK_X", "kind": "unknown_kind", "ownerId": "D1"}],
            "Connectives": [],
            "Stalls": [],
            "Scenes": [],
            "Berths": [],
        }
        errs = v3_census.census_errors(tables, {"LNK_X": 1}, {}, {})
        self.assertIn("Unclassified city link", errs)


class GeometryAndLedgerTests(unittest.TestCase):
    def test_geography_bounds_degenerate_and_aabb(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            geo = _make_geo(Path(td), flat_coast=True)
            self.assertEqual(geo.coast_x_cm(-9000.0), -10000.0)
            self.assertEqual(geo.coast_x_cm(9000.0), -8000.0)
            self.assertEqual(geo.coast_x_cm(-5000.0), -10000.0)
            self.assertEqual(geo.coast_x_cm(float("nan")), -8000.0)
            d, cx, cy, t = geom.TerrainGeography._point_to_segment_dist(3.0, 4.0, 0.0, 0.0, 0.0, 0.0)
            self.assertAlmostEqual(d, 5.0)
            self.assertEqual((cx, cy, t), (0.0, 0.0, 0.0))

        self.assertEqual(geom._interp1d(20.0, (0.0, 10.0), (1.0, 5.0)), 5.0)
        self.assertEqual(geom._interp1d(float("nan"), (0.0, 10.0), (1.0, 5.0)), 5.0)
        aabb = geom.world_footprint_aabb([100, 200, 0], 90.0, [[-10, -20], [10, -20], [10, 20], [-10, 20]])
        self.assertEqual(aabb, (80, 190, 120, 210))

        poly_dup = [(0.0, 0.0), (0.0, 0.0), (10.0, 0.0), (10.0, 10.0)]
        poly_other = [(5.0, 5.0), (15.0, 5.0), (15.0, 15.0), (5.0, 15.0)]
        self.assertTrue(geom.obb_overlap_sat(poly_dup, poly_other))
        res = geom.sample_polyline_at([(0.0, 0.0), (float("nan"), 0.0)], 0.0)
        self.assertTrue(math.isnan(res[0]))

    def test_paginate_oversize_and_load_geography_missing(self) -> None:
        with self.assertRaisesRegex(ValueError, "exceeds"):
            geom.paginate_rows("Big", {1: [{"id": "BIG_1", "blob": "x" * 70000}]})
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(FileNotFoundError):
                geom.load_geography(Path(td))

    def test_check_source_ledger_all_branches(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self.assertTrue(geom.check_source_ledger(root)[0].startswith("Missing "))

            manifest_path = root / "ArtSource" / "NanoBanana_Manifest.json"
            manifest_path.parent.mkdir(parents=True, exist_ok=True)
            manifest_path.write_text(json.dumps({"outputs": []}), encoding="utf-8")
            self.assertIn("Expected 152", geom.check_source_ledger(root)[0])

            # 152 entries exercising empty/dup/missing/LFS/bad-sha/valid paths.
            entries = []
            valid_file = root / "ArtSource" / "ok.png"
            valid_file.write_bytes(b"PNG_DATA")
            valid_sha = hashlib.sha256(b"PNG_DATA").hexdigest()
            lfs_file = root / "ArtSource" / "lfs.png"
            lfs_file.write_bytes(b"version https://git-lfs.github.com/spec/v1\noid sha256:0\n")
            bad_sha_file = root / "ArtSource" / "bad.png"
            bad_sha_file.write_bytes(b"ACTUAL")
            entries.extend(
                [
                    {"path": ""},
                    {"path": "ArtSource/ok.png", "sha256": valid_sha},
                    {"path": "ArtSource/ok.png", "sha256": valid_sha},
                    {"path": "ArtSource/missing.png", "sha256": ""},
                    {"path": "ArtSource/lfs.png", "sha256": ""},
                    {"path": "ArtSource/bad.png", "sha256": "0" * 64},
                ]
            )
            for idx in range(152 - len(entries)):
                rel = f"ArtSource/f_{idx:03d}.png"
                (root / rel).write_bytes(b"X")
                entries.append({"output": rel, "sha256": hashlib.sha256(b"X").hexdigest()})
            manifest_path.write_text(json.dumps({"outputs": entries}), encoding="utf-8")
            errs = "\n".join(geom.check_source_ledger(root))
            self.assertIn("Invalid or duplicate manifest path", errs)
            self.assertIn("Missing source file", errs)
            self.assertIn("LFS pointer not hydrated", errs)
            self.assertIn("SHA-256 mismatch", errs)

            # 160 entries missing Connectives source pairs, then complete.
            entries_160 = []
            for idx in range(160):
                rel = f"ArtSource/p_{idx:03d}.png"
                (root / rel).write_bytes(b"Y")
                entries_160.append({"path": rel, "sha256": hashlib.sha256(b"Y").hexdigest()})
            manifest_path.write_text(json.dumps({"outputs": entries_160}), encoding="utf-8")
            errs_160 = "\n".join(geom.check_source_ledger(root))
            self.assertIn("Missing post-ARCH-002 Connectives source pair", errs_160)

            conn_dir = root / "ArtSource" / "Concepts_2D" / "Shuangjin" / "Connectives"
            conn_dir.mkdir(parents=True, exist_ok=True)
            k = 0
            for fam in geom.CONNECTIVE_SOURCE_PAIRS:
                for suffix in ("D", "H"):
                    rel = f"ArtSource/Concepts_2D/Shuangjin/Connectives/T_SJ_{fam}_{suffix}.png"
                    (root / rel).write_bytes(b"Z")
                    entries_160[k] = {"path": rel, "sha256": hashlib.sha256(b"Z").hexdigest()}
                    k += 1
            manifest_path.write_text(json.dumps({"outputs": entries_160}), encoding="utf-8")
            self.assertEqual(geom.check_source_ledger(root), [])


class ValidateEdgeTests(unittest.TestCase):
    def test_root_and_pages_error_branches(self) -> None:
        bad_schema = _make_valid_root_and_page(root_schema=2, root_rev=1)
        errs: list[str] = []
        validate._validate_root_and_pages(bad_schema, errs)
        text = "\n".join(errs)
        self.assertIn("schemaVersion == 3", text)
        self.assertIn("Root revision must be", text)
        self.assertIn("Missing or unexpected layout table", text)

        missing_page = _make_valid_root_and_page(omit_page_file=True)
        errs = []
        validate._validate_root_and_pages(missing_page, errs)
        self.assertIn("Missing page SJ_Lots_D1_01.json", "\n".join(errs))

        bad_page = _make_valid_root_and_page(page_schema=2, page_kind="Spaces")
        errs = []
        validate._validate_root_and_pages(bad_page, errs)
        text = "\n".join(errs)
        self.assertIn("Schema/revision mismatch", text)
        self.assertIn("Wrong page identity", text)

    def test_lots_and_corridors_error_branches(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            geo = _make_geo(Path(td))
            corr = sp.STREET_CORRIDOR_SPECS[0]
            px, py = corr["xy"][0]
            fp = [[-100, -100], [100, -100], [100, 100], [-100, 100]]
            lot_a = {
                "id": "BLD_D1_001",
                "kind": "Modular",
                "districtId": "D1_TwinFordWharves",
                "design": "SM_Kit_D1_01",
                "centerCm": [px, py, 200],
                "yawDeg": 90,
                "footprintCm": fp,
                "apertureKind": "OpenStorefront",
                "storefrontFrame": "SM_Storefront_Bad",
                "streetLinkId": corr["id"],
            }
            lot_b = {
                "id": "BLD_D1_002",
                "kind": "Modular",
                "districtId": "D1_TwinFordWharves",
                "design": "SM_Kit_D1_01",
                "centerCm": [px + 50, py, 200],
                "yawDeg": 90,
                "footprintCm": fp,
                "apertureKind": "WorkingDoor",
                "storefrontFrame": None,
                "streetLinkId": corr["id"],
            }
            lot_bad_yaw = {
                "id": "BLD_D1_003",
                "kind": "Modular",
                "districtId": "D1_TwinFordWharves",
                "design": "SM_Kit_D1_02",
                "centerCm": [5000, 0, 200],
                "yawDeg": 400,
                "footprintCm": fp,
                "apertureKind": "WorkingDoor",
                "storefrontFrame": None,
                "streetLinkId": corr["id"],
            }
            doors = [
                {"doorId": "D1", "buildingId": "BLD_D1_001", "from": "PUB_D1", "to": "BLD_D1_001_Sp_01"},
            ]
            errs: list[str] = []
            validate._validate_lots_and_corridors(geo, [lot_a, lot_b, lot_bad_yaw], [], doors, errs)
            text = "\n".join(errs)
            for needle in (
                "invalid yawDeg",
                "invalid storefrontFrame",
                "Wet standing lot",
                "Too many cyclic 90-deg",
                "OBB overlap between standing lots",
                "zero assigned buildings",
                "max unbuilt gap",
                "Expected 441 working doors",
                "OpenStorefront primary bay targeted",
                "modular designs missing",
                "Missing modular presets",
                "Adjacent same-side same design",
            ):
                self.assertIn(needle, text)

    def test_waterfront_and_berths_error_branches(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            geo = _make_geo(Path(td))
            lots = [
                {
                    "id": "OA_D3_01",
                    "kind": "OpenAir",
                    "districtId": "D3_GuildCustoms",
                    "design": "SM_Port_BoatShed_01",
                    "centerCm": [0, 0, 99],
                }
            ]
            berths = [
                # Z != 0, dry inland, and outside canal (x > coast, far from canal)
                {
                    "id": "BRTH_001",
                    "design": "SM_Vessel_Sampan_01",
                    "centerCm": [0, 4000, 15],
                    "yawDeg": 0,
                    "waterSetting": "MainCanal",
                },
                # Inside North canal centerline (dist=0 < CLEAR_CHANNEL_HALF_CM=200)
                {
                    "id": "BRTH_002",
                    "design": "SM_Vessel_Sampan_02",
                    "centerCm": [-4000, -1000, 0],
                    "yawDeg": 0,
                    "waterSetting": "MainCanal",
                },
                # Overlapping BRTH_002
                {
                    "id": "BRTH_003",
                    "design": "SM_Vessel_Sampan_02",
                    "centerCm": [-4010, -1000, 0],
                    "yawDeg": 0,
                    "waterSetting": "MainCanal",
                },
            ]
            errs: list[str] = []
            validate._validate_waterfront_and_berths(geo, lots, [], berths, errs)
            text = "\n".join(errs)
            for needle in (
                "Inland boat shed",
                "outside [-10, 35]",
                "Missing ART-023 designs",
                "Expected 82 ground links",
                "Hub set mismatch",
                "City Berths below minimum",
                "Expected 84 berths",
                "Z=15 != 0",
                "Dry inland berth",
                "encroaches on 400cm channel",
                "outside canal",
                "Berth hull overlap",
                "Missing waterSettings",
                "Expected 18 unique vessel designs",
            ):
                self.assertIn(needle, text)

    def test_connectives_stalls_scenes_cover_and_d3_gaps(self) -> None:
        connectives = [
            {"id": "C1", "design": "SM_Conn_Paifang_01", "subfamily": "Paifang", "headroomClearCm": 200, "centerCm": [0, 0, 0]},
            {"id": "C2", "design": "SM_Conn_Unknown_99", "subfamily": "Paifang", "headroomClearCm": 300, "centerCm": [0, 0, 0]},
        ]
        stalls = [{"id": "S1", "districtId": "D1_TwinFordWharves", "walkLaneClearCm": 150, "steamSource": False}]
        covers = [
            {"id": "COV_BeaconDeck", "ownerId": "LM_HarborShrine_Sp_BeaconDeck", "boxCm": [0, 0, 0, 100, 100, 6500]},
            *[
                {"id": f"COV_{i}", "ownerId": f"B_{i}", "boxCm": [0, 0, 0, 100, 100, 300]}
                for i in range(sp.MAX_COVER_PER_CELL + 1)
            ],
        ]
        m_root = {"schemaVersion": 2, "waveWeights": [0.5, 0.2]}
        errs: list[str] = []
        validate._validate_connectives_stalls_scenes_cover(connectives, stalls, [], covers, m_root, errs)
        text = "\n".join(errs)
        for needle in (
            "Missing ART-033",
            "Unexpected ART-033",
            "Expected 131 connectives",
            "headroomClearCm=200 < 260",
            "Duplicate connective centerCm",
            "Expected 290 stalls",
            "walkLaneClearCm=150 < 200",
            "hawker steamSource",
            "Expected 250 scenes",
            "cover boxes",
            "BeaconDeck must not be sheltered",
            "roofZ 6500 > 6000",
            "exceeds 32 candidates",
            "schemaVersion must be 1",
            "waveWeights must sum to 1.0",
        ):
            self.assertIn(needle, text)

        # Cover validate_layout_files lines 455 and 460-461 via mocked sub-validators.
        rows = {
            "Lots": [],
            "Spaces": [],
            "Cover": [],
            "Links": [
                {"id": "LNK_D3_Bad", "ownerId": "D3", "kind": "street", "pointsCm": [[0, 0, 0]]},
                {"id": "LNK_D3_Gap", "ownerId": "D3", "kind": "street", "pointsCm": [[0, 0, 0], [5000, 0, 0]]},
            ],
            "Berths": [],
            "Scenes": [],
            "Doors": [],
            "Connectives": [],
            "Stalls": [],
        }
        buf = io.StringIO()
        with (
            patch.object(geom, "load_geography", return_value=object()),
            patch.object(validate, "_validate_root_and_pages", return_value=({}, {}, {}, rows)),
            patch.object(validate, "_validate_lots_and_corridors"),
            patch.object(validate, "_validate_waterfront_and_berths"),
            patch.object(validate, "_validate_connectives_stalls_scenes_cover"),
            contextlib.redirect_stdout(buf),
        ):
            val_errs = validate.validate_layout_files({})
        joined = "\n".join(val_errs)
        self.assertIn("Missing coverage path for LNK_D3_Bad", joined)
        self.assertIn("D3 corridor gap >= 15 m on LNK_D3_Gap", joined)


class _DummyGeo:
    """Minimal mock TerrainGeography for fast build_layout error-branch tests."""

    def __init__(self, *, estuary_ok=None, canal_pts=None, dry: bool = True) -> None:
        self._estuary_ok = estuary_ok
        self._canal_pts = canal_pts
        self._dry = dry
        self.estuary_calls = 0
        self.canal_calls = 0
        self.canals = {
            "North": {"halfWidthCm": 600.0, "pointsCm": [(-8000.0, -1000.0), (2000.0, -1000.0)]},
            "South": {"halfWidthCm": 600.0, "pointsCm": [(-8000.0, 2000.0), (2000.0, 2000.0)]},
            "Cross": {"halfWidthCm": 400.0, "pointsCm": [(-2000.0, -1000.0), (-2000.0, 2000.0)]},
        }

    def coast_x_cm(self, _y: float) -> float:
        return -15000.0

    def is_in_estuary(self, _x: float, _y: float, margin_cm: float = 0.0) -> bool:
        self.estuary_calls += 1
        if callable(self._estuary_ok):
            return bool(self._estuary_ok(self.estuary_calls))
        return bool(self._estuary_ok)

    def is_in_canal(self, _x: float, _y: float, margin_cm: float = 0.0) -> bool:
        return False

    def is_dry_land(self, _x: float, _y: float, _cm: float = 0.0, _km: float = 0.0) -> bool:
        return self._dry

    def nearest_canal_info(self, _x: float, _y: float) -> tuple[str, float, float]:
        return "North", 99999.0, 600.0

    def sample_canal_point(self, _cname: str, _frac: float) -> tuple[float, float, float, float]:
        self.canal_calls += 1
        if callable(self._canal_pts):
            return self._canal_pts(self.canal_calls)
        return (-1000.0, -1000.0, 1.0, 0.0)


class BuildLayoutEdgeAndCliTests(unittest.TestCase):
    def test_small_helpers_and_connective_stall_additive_errors(self) -> None:
        self.assertTrue(build_layout._point_in_box_2d(5.0, 5.0, (0.0, 0.0, 10.0, 10.0)))
        self.assertFalse(build_layout._point_in_box_2d(15.0, 5.0, (0.0, 0.0, 10.0, 10.0)))
        self.assertEqual(build_layout._district_no_build_boxes(99), [])

        # Duplicate connective center bump (lines 1234-1235)
        dup_specs = [
            ("CivicFocal", 1, 1, "LNK_D1_WharfQuayCenter", 0.3, (-14350, -2100, 82), 0.0, 0),
            ("CivicFocal", 2, 1, "LNK_D1_WharfQuayCenter", 0.3, (-14350, -2100, 82), 0.0, 0),
        ]
        conn_by_d = {d: [] for d in range(1, 7)}
        cov_by_d = {d: [] for d in range(1, 7)}
        with patch.object(build_layout, "_connective_specs", return_value=dup_specs):
            build_layout._emit_connectives(conn_by_d, cov_by_d, [])
        self.assertEqual(conn_by_d[1][1]["centerCm"][0], -14320)

        # Steep slope rejection in _stall_slot_valid (line 1295)
        geo = _DummyGeo(dry=True)
        elevs = iter([0, 100, 0, 100, 0, 100, 0, 100, 0])
        with patch.object(geom, "terrain_elevation_cm", side_effect=lambda *_a: next(elevs)):
            self.assertFalse(build_layout._stall_slot_valid(geo, 1, 0, 0, 0, [], []))

        # _emit_stalls_and_scenes failure raise (line 1476)
        tiny_district = (dict(sp.DISTRICTS[0], stalls=1, additiveStalls=0, scenes=0, additiveScenes=0),)
        empty_tables = {d: [] for d in range(1, 7)}
        with (
            patch.object(sp, "DISTRICTS", tiny_district),
            patch.object(build_layout, "_stall_slot_valid", return_value=False),
            self.assertRaisesRegex(RuntimeError, "Failed to place dry flat stall"),
        ):
            build_layout._emit_stalls_and_scenes(geo, [], empty_tables, empty_tables, empty_tables)

        # _emit_additive_district_entities invalid upperScreen on 1-story lot (line 1650)
        tables = {k: {d: [] for d in range(1, 7)} for k in ("lots", "spaces", "cover", "links", "doors", "connectives", "stalls", "scenes")}
        bad_spec = [{
            "id": "BLD_D1_999",
            "d_idx": 1,
            "apertureKind": "WorkingDoor",
            "storefrontFrame": None,
            "centerCm": [0, 0, 200],
            "yawDeg": 0,
            "streetLinkId": "LNK_D1_WharfQuayCenter",
            "use": "WharfStore",
            "upperScreen": (0, 0, 360),
        }]
        with self.assertRaisesRegex(ValueError, "fitted screen requires an upper sliding door"):
            build_layout._emit_additive_district_entities(1, "D1_TwinFordWharves", bad_spec, (), (), (), 1, [0], tables)

    def test_modular_district_edge_branches(self) -> None:
        tiny_corr = (
            {
                "id": "LNK_D1_Test",
                "district": 1,
                "kind": "street",
                "widthCm": 500,
                "headroomMinCm": 320,
                "gradePct": 0.0,
                "xy": [(0, 0), (5000, 0)],
                "sides": (-1, 1),
            },
        )
        d_info = dict(sp.DISTRICTS[0], modular=1, openStorefronts=1, additiveOpenStorefronts=0)
        geo_dry = _DummyGeo(dry=True)
        empty = lambda: {d: [] for d in range(1, 7)}
        fp = [[-310, -270], [310, -270], [310, 270], [-310, 270]]
        # Phase 1 early break (558) + 1-floor open storefront fallback (679-682)
        with (
            patch.object(sp, "STREET_CORRIDOR_SPECS", tiny_corr),
            patch.object(build_layout, "_all_street_corridors", return_value=list(tiny_corr)),
            patch.object(build_layout, "_try_place_on_corridor", return_value=(1000, 1000, 200, 2, 1, fp, 1)),
        ):
            rooms, lots = build_layout._emit_modular_district(
                geo_dry, d_info, [], [0], empty(), empty(), empty(), empty(), empty()
            )
            self.assertEqual(rooms, 1)
            self.assertEqual(lots[0]["apertureKind"], "OpenStorefront")

        # Insufficient placement RuntimeError (652)
        geo_wet = _DummyGeo(dry=False)
        with (
            patch.object(sp, "STREET_CORRIDOR_SPECS", tiny_corr),
            patch.object(build_layout, "_all_street_corridors", return_value=list(tiny_corr)),
            patch.object(build_layout, "_try_place_on_corridor", return_value=None),
            self.assertRaisesRegex(RuntimeError, "placed 0/1"),
        ):
            build_layout._emit_modular_district(
                geo_wet, d_info, [], [0], empty(), empty(), empty(), empty(), empty()
            )

    def test_berth_failure_branches(self) -> None:
        empty = lambda: {d: [] for d in range(1, 7)}
        # 1. Side Junk fails (1047)
        with self.assertRaisesRegex(RuntimeError, "Failed side Junk"):
            build_layout._emit_berths(_DummyGeo(estuary_ok=False), empty())

        # 2. Tip Junk fails after 2 side junks (each hull tests 9 sample points -> 18 calls) (1049)
        with self.assertRaisesRegex(RuntimeError, "Failed tip Junk"):
            build_layout._emit_berths(_DummyGeo(estuary_ok=lambda n: n <= 18), empty())

        # 3. Canal slot fails when second canal slot collides with first (1068)
        with self.assertRaisesRegex(RuntimeError, "Failed canal slot"):
            build_layout._emit_berths(_DummyGeo(estuary_ok=True, canal_pts=lambda _n: (0.0, 0.0, 1.0, 0.0)), empty())

        # 4. BridgeCrossing fails after 24 distinct canal slots (1084)
        def _canal_24_then_dup(n: int) -> tuple[float, float, float, float]:
            if n <= 24:
                return (float(n * 4000), -5000.0, 1.0, 0.0)
            return (4000.0, -5000.0, 1.0, 0.0)

        with self.assertRaisesRegex(RuntimeError, "Failed BridgeCrossing"):
            build_layout._emit_berths(_DummyGeo(estuary_ok=True, canal_pts=_canal_24_then_dup), empty())

        # 5. _fill_estuary_quota fails after 12 Junks (12*9 = 108 estuary checks) + 32 canal slots (1103-1104)
        with self.assertRaisesRegex(RuntimeError, "Placed 0/4"):
            build_layout._emit_berths(
                _DummyGeo(
                    estuary_ok=lambda n: n <= 108,
                    canal_pts=lambda n: (float(n * 4000), -5000.0, 1.0, 0.0),
                ),
                empty(),
            )

    def test_cli_main_all_modes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            data_dir = root / "Content" / "Data"
            sample = {"SJ_Lots_D1_01.json": b"{}\n", "ShuangjinBuildings.json": b"{}\n"}

            # --check-sources fail and pass
            buf_out, buf_err = io.StringIO(), io.StringIO()
            with (
                patch.object(build_layout, "check_source_ledger", return_value=["bad ledger"]),
                contextlib.redirect_stderr(buf_err),
            ):
                self.assertEqual(build_layout.main(["--check-sources", "--repo-root", str(root)]), 1)
            self.assertIn("bad ledger", buf_err.getvalue())

            with (
                patch.object(build_layout, "check_source_ledger", return_value=[]),
                contextlib.redirect_stdout(buf_out),
            ):
                self.assertEqual(build_layout.main(["--check-sources", "--repo-root", str(root)]), 0)
            self.assertIn("SOURCES_OK", buf_out.getvalue())

            # Non-deterministic generation
            buf_err = io.StringIO()
            with (
                patch.object(build_layout, "generate_layout_files", side_effect=[sample, {"SJ_Lots_D1_01.json": b"X"}]),
                contextlib.redirect_stderr(buf_err),
            ):
                self.assertEqual(build_layout.main(["--check", "--repo-root", str(root)]), 1)
            self.assertIn("non-deterministic", buf_err.getvalue())

            # Validation errors
            buf_err = io.StringIO()
            with (
                patch.object(build_layout, "generate_layout_files", return_value=sample),
                patch.object(build_layout, "validate_layout_files", return_value=["broken invariant"]),
                contextlib.redirect_stderr(buf_err),
            ):
                self.assertEqual(build_layout.main(["--check", "--repo-root", str(root)]), 1)
            self.assertIn("VALIDATION ERROR: broken invariant", buf_err.getvalue())

            # --check with missing files
            buf_err = io.StringIO()
            with (
                patch.object(build_layout, "generate_layout_files", return_value=sample),
                patch.object(build_layout, "validate_layout_files", return_value=[]),
                contextlib.redirect_stderr(buf_err),
            ):
                self.assertEqual(build_layout.main(["--check", "--repo-root", str(root)]), 1)
            self.assertIn("MISSING SJ_Lots_D1_01.json", buf_err.getvalue())

            # --write writes files and unlinks stale SJ_*.json
            data_dir.mkdir(parents=True, exist_ok=True)
            stale = data_dir / "SJ_Stale_D9_01.json"
            stale.write_bytes(b"old")
            buf_out = io.StringIO()
            with (
                patch.object(build_layout, "generate_layout_files", return_value=sample),
                patch.object(build_layout, "validate_layout_files", return_value=[]),
                contextlib.redirect_stdout(buf_out),
            ):
                self.assertEqual(build_layout.main(["--write", "--repo-root", str(root)]), 0)
            self.assertFalse(stale.exists())
            self.assertIn("LAYOUT_WRITTEN", buf_out.getvalue())

            # --check OK
            buf_out = io.StringIO()
            with (
                patch.object(build_layout, "generate_layout_files", return_value=sample),
                patch.object(build_layout, "validate_layout_files", return_value=[]),
                contextlib.redirect_stdout(buf_out),
            ):
                self.assertEqual(build_layout.main(["--check", "--repo-root", str(root)]), 0)
            self.assertIn("LAYOUT_CHECK_OK", buf_out.getvalue())

            # --check DIFF and EXTRA
            (data_dir / "SJ_Lots_D1_01.json").write_bytes(b"changed")
            (data_dir / "SJ_Extra_D1_01.json").write_bytes(b"extra")
            buf_err = io.StringIO()
            with (
                patch.object(build_layout, "generate_layout_files", return_value=sample),
                patch.object(build_layout, "validate_layout_files", return_value=[]),
                contextlib.redirect_stderr(buf_err),
            ):
                self.assertEqual(build_layout.main(["--check", "--repo-root", str(root)]), 1)
            err_text = buf_err.getvalue()
            self.assertIn("DIFF SJ_Lots_D1_01.json", err_text)
            self.assertIn("EXTRA SJ_Extra_D1_01.json", err_text)


if __name__ == "__main__":
    unittest.main()
