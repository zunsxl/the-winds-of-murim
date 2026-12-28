"""Fast, zero-LFS coverage suite for city coverage, routes, viewer, capture, object library, render, design & review."""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image

_CITY_DIR = Path(__file__).resolve().parent
if str(_CITY_DIR) not in sys.path:
    sys.path.insert(0, str(_CITY_DIR))

import city_coverage
import district_capture
import district_design as dd
import district_review as dr
import district_routes as routes
import district_viewer as viewer
import object_library
import render_design
import shuangjin_common as sj


def _write_h16(root: Path, val: int = 34000, size: int = 32) -> Path:
    path = root / "Staging" / "Terrain" / "T_Shuangjin_H16.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    arr = np.full((size, size), val, dtype=np.uint16)
    Image.fromarray(arr).save(path)
    return path


def _write_jpeg(path: Path, size: tuple[int, int] = (960, 540), *, blank: bool = False, seed: int = 10) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    arr = np.full((size[1], size[0], 3), seed % 250, dtype=np.uint8)
    if not blank:
        arr[0:size[1] // 2, :, 0] = (seed + 90) % 255
        arr[:, 0:size[0] // 2, 1] = (seed + 170) % 255
    Image.fromarray(arr, mode="RGB").save(path, format="JPEG")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_png(path: Path, size: tuple[int, int] = (64, 36)) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, (40, 80, 120)).save(path, format="PNG")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _synthetic_layout_and_catalog() -> tuple[dict, dict, dict]:
    fp = [[-300, -250], [300, -250], [300, 250], [-300, 250]]
    layout = {
        "Lots": [
            {
                "id": "BLD_D6_001",
                "kind": "Modular",
                "districtId": "D6_HarborShrine",
                "design": "SM_Kit_D6_01",
                "typology": "1StoryWork",
                "centerCm": [1000, 500, 200],
                "yawDeg": 0,
                "footprintCm": fp,
                "apertureKind": "WorkingDoor",
                "streetLinkId": "LNK_D6_Main",
                "use": "IncenseShop",
            },
            {
                "id": "BLD_D6_002",
                "kind": "Modular",
                "districtId": "D6_HarborShrine",
                "design": "SM_Kit_D6_02",
                "typology": "PartyShophouse",
                "centerCm": [1000, -500, 200],
                "yawDeg": 180,
                "footprintCm": fp,
                "apertureKind": "OpenStorefront",
                "streetLinkId": "LNK_D6_Main",
                "use": "TeaParlor",
            },
            {
                "id": "LM_D6_Hall",
                "kind": "Landmark",
                "districtId": "D6_HarborShrine",
                "design": "SM_Landmark_Hall",
                "typology": "Landmark",
                "centerCm": [2500, 700, 200],
                "yawDeg": 0,
                "footprintCm": [[-500, -400], [500, -400], [500, 400], [-500, 400]],
                "apertureKind": "WorkingDoor",
                "streetLinkId": "LNK_D6_Main",
                "use": "Shrine",
            },
        ],
        "Spaces": [
            {
                "id": "BLD_D6_001_Sp_01",
                "buildingId": "BLD_D6_001",
                "floor": 0,
                "purpose": "MerchantShop",
                "layout": "A",
                "anchorCm": [0, 0, 0],
                "clearBoxCm": [-260, -210, 0, 260, 210, 340],
                "hasOpenFrontCounter": False,
                "stairLinkId": "None",
            },
            {
                "id": "BLD_D6_002_Sp_01",
                "buildingId": "BLD_D6_002",
                "floor": 0,
                "purpose": "MerchantShop",
                "layout": "A",
                "anchorCm": [0, 0, 0],
                "clearBoxCm": [-260, -210, 0, 260, 210, 340],
                "hasOpenFrontCounter": True,
                "stairLinkId": "BLD_D6_002_Stair_01",
            },
            {
                "id": "BLD_D6_002_Sp_02",
                "buildingId": "BLD_D6_002",
                "floor": 1,
                "purpose": "Bedroom",
                "layout": "B",
                "anchorCm": [0, 0, 360],
                "clearBoxCm": [-260, -210, 360, 260, 210, 700],
                "hasOpenFrontCounter": False,
                "stairLinkId": "BLD_D6_002_Stair_01",
            },
            {
                "id": "LM_D6_Hall_Sp_Main",
                "buildingId": "LM_D6_Hall",
                "floor": 0,
                "purpose": "ShrineChamber",
                "layout": "LM_Main",
                "anchorCm": [0, 0, 0],
                "clearBoxCm": [-400, -300, 0, 400, 300, 400],
                "hasOpenFrontCounter": False,
                "stairLinkId": "None",
            },
        ],
        "Links": [
            {
                "id": "LNK_D6_Main",
                "kind": "street",
                "ownerId": "D6",
                "pointsCm": [[0, 0, 200], [3000, 0, 200]],
                "widthCm": 500,
            }
        ],
        "Connectives": [
            {
                "id": "CONN_D6_001",
                "districtId": "D6_HarborShrine",
                "design": "SM_Conn_CourtyardWall_01",
                "subfamily": "CourtyardWall",
                "centerCm": [1800, 600, 200],
                "yawDeg": 0,
            }
        ],
        "Stalls": [
            {
                "id": "STL_D6_001",
                "districtId": "D6_HarborShrine",
                "centerCm": [500, 400, 200],
                "yawDeg": 0,
            }
        ],
        "Scenes": [
            {
                "id": "SCN_D6_01",
                "lotId": "BLD_D6_001",
                "linkId": "LNK_D6_Main",
                "centerCm": [700, 400, 200],
                "yawDeg": 0,
            }
        ],
    }
    catalog = {
        "SM_Kit_D6_01": {
            "mesh": "Staging/Meshes/SM_Kit_D6_01.fbx",
            "spanCm": [600, 500, 420],
            "sockets": {"Door_01": [0, -250, 0]},
        },
        "SM_Kit_D6_02": {
            "mesh": "Staging/Meshes/SM_Kit_D6_02.fbx",
            "spanCm": [600, 500, 760],
            "sockets": {"Door_01": [0, -250, 0]},
        },
        "SM_Landmark_Hall": {"mesh": "Staging/Meshes/SM_Landmark_Hall.fbx", "spanCm": [1000, 800, 900]},
        "SM_Conn_CourtyardWall_01": {"mesh": "Staging/Meshes/SM_Conn_Wall.fbx", "spanCm": [300, 80, 280]},
        "SM_Storefront_ArcadeBay_01": {"mesh": "Staging/Meshes/SM_Front.fbx", "spanCm": [300, 60, 300]},
        "SM_Int_Furniture_01": {"mesh": "Staging/Meshes/SM_Furn01.fbx", "spanCm": [120, 60, 80], "category": "Furniture", "counted": True},
        "SM_Int_Furniture_02": {"mesh": "Staging/Meshes/SM_Furn02.fbx", "spanCm": [100, 60, 80], "category": "Furniture", "counted": True},
        "SM_Trade_Sign_01": {"mesh": "Staging/Meshes/SM_Sign01.fbx", "spanCm": [120, 10, 60], "category": "Sign", "counted": True},
        "SM_Trade_Sign_02": {"mesh": "Staging/Meshes/SM_Sign02.fbx", "spanCm": [60, 10, 50], "category": "Sign", "counted": True},
        "SM_Light_StreetLantern_01": {"mesh": "Staging/Meshes/SM_Lamp.fbx", "spanCm": [30, 30, 40], "category": "StreetLantern", "pivot": "Suspension", "counted": True},
        "SM_Trace_Wear_01": {"mesh": "Staging/Meshes/SM_Mat.fbx", "spanCm": [200, 200, 2], "category": "Wear", "counted": True},
    }
    sizes = {
        "SM_Int_Furniture_01": {"name": "table", "group": "Furniture", "sizeCm": [120, 60, 80], "mount": "floor"},
        "SM_Int_Furniture_02": {"name": "bench", "group": "Furniture", "sizeCm": [100, 60, 80], "mount": "floor"},
        "SM_Int_Furniture_03": {"name": "tall rack", "group": "Furniture", "sizeCm": [80, 60, 200], "mount": "floor"},
        "SM_Trade_Sign_01": {"name": "wide sign", "group": "Sign", "sizeCm": [120, 10, 60], "mount": "hang"},
        "SM_Trade_Sign_02": {"name": "small sign", "group": "Sign", "sizeCm": [60, 10, 50], "mount": "hang"},
        "SM_Light_StreetLantern_01": {"name": "lamp", "group": "StreetLantern", "sizeCm": [30, 30, 40], "mount": "hang"},
        "SM_Trace_Wear_01": {"name": "mat", "group": "Wear", "sizeCm": [200, 200, 2], "mount": "floor"},
    }
    return layout, catalog, sizes


class CoverageRoutesViewerCaptureTests(unittest.TestCase):
    def test_city_coverage_dry_flags_with_h16(self) -> None:
        class _DryGeo:
            def is_dry_land(self, _x: float, _y: float, _cm: float, _km: float) -> bool:
                return True

        rec = {"minXCm": 0, "maxXCm": 2400, "minYCm": 0, "maxYCm": 2400, "minZCm": 100}
        data = {"Lots": [], "Stalls": [], "Scenes": [], "Connectives": []}
        h16 = np.full((16, 16), 345.5, dtype=np.float64)
        voids = city_coverage.dry_flags(rec, data, _DryGeo(), h16_cm=h16)
        self.assertTrue(voids)
        self.assertEqual(voids[0]["centerCm"][2], 345.5)

    def test_district_routes_edge_branches(self) -> None:
        survey = {
            "areaId": "D6",
            "coverage": {"streets": []},
            "entities": {
                "lots": [
                    {
                        "id": "OA_1",
                        "kind": "OpenAir",
                        "centerCm": [0, 0, 0],
                        "yawDeg": 0,
                        "worldPolyCm": [[0, 0]],
                    }
                ],
                "hubs": [],
            },
            "baselineCameras": [],
        }
        self.assertEqual(list(routes.viewpoints(survey)), [])
        with self.assertRaisesRegex(ValueError, "Unsupported weather"):
            routes.script(survey, "day", weather="fog")

        # Trailing non-evidence step in _split_step_groups (line 238)
        preamble, groups, epilogue = routes._split_step_groups(
            [{"op": "start_session"}, {"op": "wait_frames", "frames": 5}, {"op": "quit_app"}]
        )
        self.assertEqual(len(preamble), 1)
        self.assertEqual(len(groups), 1)
        self.assertEqual(len(epilogue), 1)

        # paginate_script guards (263, 269, 279, 289)
        base_check = {"id": "CHK", "steps": [{"op": "start_session"}, {"op": "quit_app"}], "evidence": []}
        with self.assertRaisesRegex(ValueError, "strictly <"):
            routes.paginate_script(base_check, max_bytes=routes.HARD_SCRIPT_JSON_CAP_BYTES)
        no_groups = {
            "id": "CHK_" + "x" * 200,
            "steps": [{"op": "start_session"}, {"op": "quit_app"}],
            "evidence": [],
        }
        with self.assertRaisesRegex(ValueError, "no step groups"):
            routes.paginate_script(no_groups, max_bytes=120)

        single_big = {
            "id": "CHK",
            "steps": [
                {"op": "start_session"},
                {"op": "capture_screenshot", "output": "CHK-a.png", "pad": "x" * 400},
                {"op": "quit_app"},
            ],
            "evidence": ["CHK-a.png"],
        }
        with self.assertRaisesRegex(ValueError, "Single step group"):
            routes.paginate_script(single_big, max_bytes=200)

        # Group 1 fits, group 2 exceeds HARD_SCRIPT_JSON_CAP_BYTES on trailing flush (line 279)
        huge_second = {
            "id": "CHK",
            "steps": [
                {"op": "start_session"},
                {"op": "capture_screenshot", "output": "CHK-a.png"},
                {"op": "capture_screenshot", "output": "CHK-b.png", "pad": "y" * 70000},
                {"op": "quit_app"},
            ],
            "evidence": ["CHK-a.png", "CHK-b.png"],
        }
        with self.assertRaisesRegex(ValueError, "still exceeds 64 KiB"):
            routes.paginate_script(huge_second, max_bytes=50000)

    def test_district_viewer_full_branches(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            run_dir = root / "run"
            (run_dir / "captures").mkdir(parents=True)
            other = root / "outside" / "img.png"
            other.parent.mkdir(parents=True)
            # _safe_rel ValueError fallback (lines 21-22)
            self.assertEqual(viewer._safe_rel(other, run_dir / "sub"), other.as_posix())

            plan = {"area": "D6", "scopeMode": "street"}
            manifest = {
                "commit": "abcdef1234567890",
                "required": 2,
                "captured": {"a-detail_Z1_50cm.png": "sha1", "b.png": "sha2"},
                "errors": {},
            }
            review = {
                "weakest": {
                    "ignored": ["not-a-dict"],
                    "streets": {"b.png": "bare facade"},
                }
            }
            stages = {
                "cameras": [
                    {
                        "cameraId": "C01",
                        "phase": "day",
                        "weather": "clear",
                        "preset": "Epic",
                        "notes": "comparison",
                        "states": {"released": "captures/b.png", "aged_surfaces": ""},
                    }
                ]
            }
            out = viewer.build_comparison_viewer(run_dir, plan, manifest, {}, review=review, stages=stages)
            html_text = out.read_text(encoding="utf-8")
            self.assertIn("bare facade", html_text)
            self.assertIn("C01", html_text)
            self.assertIn("a-detail_Z1_50cm.png", html_text)

    def test_district_capture_manifest_quarantine_and_launch(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            stage = root / "stage"
            run = root / "run"
            proj = stage / "TheWindsOfMurim"
            exe = proj / "Binaries" / "Win64" / "TheWindsOfMurim.exe"
            pak = proj / "Content" / "Paks" / "game.pak"
            source = proj / "Saved" / "PlaytestCaptures"
            crashes = proj / "Saved" / "Crashes"
            exe.parent.mkdir(parents=True)
            pak.parent.mkdir(parents=True)
            source.mkdir(parents=True)
            crashes.mkdir(parents=True)
            (run / "scripts").mkdir(parents=True)

            # Missing exe/pak -> launch raises (line 92)
            with self.assertRaisesRegex(ValueError, "Expected a packaged Windows Development build"):
                district_capture.launch(stage, run, [], "rev1", dr.sha, dr.load, dr.save)

            exe.write_bytes(b"EXE")
            pak.write_bytes(b"PAK")

            # verify_build_manifest errors (lines 17, 22, 27)
            dr.save(stage / "build-manifest.json", {"commit": "other", "files": {"a": "b"}})
            with self.assertRaisesRegex(ValueError, "commit mismatch"):
                district_capture.verify_build_manifest(stage, "rev1", dr.sha, dr.load)

            dr.save(stage / "build-manifest.json", {"commit": "rev1", "files": {}})
            with self.assertRaisesRegex(ValueError, "no package file hashes"):
                district_capture.verify_build_manifest(stage, "rev1", dr.sha, dr.load)

            dr.save(stage / "build-manifest.json", {"commit": "rev1", "files": {"../escape.bin": "0"}})
            with self.assertRaisesRegex(ValueError, "missing packaged file"):
                district_capture.verify_build_manifest(stage, "rev1", dr.sha, dr.load)

            # Non-Windows _background_run_kwargs branch (line 72)
            with patch.object(district_capture.os, "name", "posix"):
                self.assertEqual(district_capture._background_run_kwargs(), {})

            # Quarantine duplicate timestamp collision suffix loop (lines 42-43)
            with patch.object(district_capture, "datetime") as mock_dt:
                mock_dt.now.return_value.strftime.return_value = "20261228T000000Z"
                b1 = district_capture.quarantine_attempt(run, source, "CHK", "r1", save=dr.save)
                b2 = district_capture.quarantine_attempt(run, source, "CHK", "r2", save=dr.save)
                self.assertTrue(b2.name.endswith("-1"))
                self.assertNotEqual(b1, b2)

            # Valid manifest for launch tests
            manifest = {
                "commit": "rev1",
                "files": {
                    str(exe.relative_to(stage)): dr.sha(exe),
                    str(pak.relative_to(stage)): dr.sha(pak),
                },
            }
            dr.save(stage / "build-manifest.json", manifest)
            check = {"id": "CHK_1", "resolution": [1280, 720], "steps": []}

            # Changed script error (line 109)
            dr.save(run / "scripts" / "CHK_1.json", {"id": "DIFFERENT"})
            with self.assertRaisesRegex(ValueError, "Changed script"):
                district_capture.launch(stage, run, [check], "rev1", dr.sha, dr.load, dr.save)

            # Previous captures present error (line 111)
            dr.save(run / "scripts" / "CHK_1.json", check)
            stale_cap = source / "CHK_1-old.png"
            stale_cap.write_bytes(b"OLD")
            with self.assertRaisesRegex(ValueError, "Archive previous captures"):
                district_capture.launch(stage, run, [check], "rev1", dr.sha, dr.load, dr.save)
            stale_cap.unlink()

            # Launch subprocess failure -> quarantine + crash logs + packaged.failed.json (lines 138-143)
            (crashes / "crash.log").write_text("boom", encoding="utf-8")

            def _fail_run(*_a, **_kw):
                (source / "CHK_1-partial.png").write_bytes(b"PART")
                raise subprocess.CalledProcessError(1, "exe")

            with patch.object(district_capture.subprocess, "run", side_effect=_fail_run):
                with self.assertRaises(subprocess.CalledProcessError):
                    district_capture.launch(stage, run, [check], "rev1", dr.sha, dr.load, dr.save, offscreen=True)
            self.assertTrue((run / "packaged.failed.json").is_file())

            # Launch subprocess success -> copies captures & saves packaged.json (lines 145-146)
            def _ok_run(*_a, **_kw):
                (source / "CHK_1-shot.png").write_bytes(b"PNG")
                (source / "CHK_1-dir").mkdir(exist_ok=True)
                return subprocess.CompletedProcess([], 0)

            with patch.object(district_capture.subprocess, "run", side_effect=_ok_run):
                district_capture.launch(stage, run, [check], "rev1", dr.sha, dr.load, dr.save, offscreen=False)
            self.assertTrue((run / "captures" / "CHK_1-shot.png").is_file())
            self.assertTrue((run / "packaged.json").is_file())


class ObjectLibraryTests(unittest.TestCase):
    def test_name_of_all_categories_and_build_load_main(self) -> None:
        self.assertEqual(object_library.name_of("SM_Int_Registry_01", "Furniture"), "notary's locking deed counter")
        self.assertEqual(object_library.name_of("SM_Int_Furniture_01", "Furniture"), "two-drawer walnut table")
        self.assertEqual(object_library.name_of("SM_Int_Decor_01", "Decor"), "lantern box")
        self.assertEqual(object_library.name_of("SM_Int_Decor_02", "Decor"), "open basket of supplies")
        self.assertIn("rack of drying", object_library.name_of("SM_Trade_Goods_49", "Goods"))
        self.assertEqual(object_library.name_of("SM_Trade_Goods_01", "Goods"), "small parcel tray")
        self.assertEqual(object_library.name_of("SM_Trade_Freight_01", "Freight"), "open tea chest")
        self.assertEqual(object_library.name_of("SM_Trade_Freight_05", "Freight"), "open chest of parcels")
        self.assertEqual(object_library.name_of("SM_Trade_Freight_18", "Freight"), "banded strongbox")
        self.assertEqual(object_library.name_of("SM_Trade_Freight_19", "Freight"), "woven shipping hamper")
        self.assertEqual(object_library.name_of("SM_Trade_Freight_32", "Freight"), "loaded handcart")
        self.assertEqual(object_library.name_of("SM_Trade_Freight_02", "Freight"), "bound crate")
        self.assertEqual(object_library.name_of("SM_Trade_Ritual_01", "Ritual"), "wish-paper stand")
        self.assertEqual(object_library.name_of("SM_Trade_Ritual_05", "Ritual"), "wish-tablet stand")
        self.assertEqual(object_library.name_of("SM_Trade_Ritual_02", "Ritual"), "offering table")
        self.assertEqual(object_library.name_of("SM_Trade_Fishing_03", "Fishing"), "bundled oars")
        self.assertEqual(object_library.name_of("SM_Trade_Fishing_01", "Fishing"), "net-mending frame")
        self.assertIn("reading", object_library.name_of("SM_Trade_Sign_01", "Sign"))
        self.assertEqual(object_library.name_of("SM_Trace_Ceramic_01", "Ceramic"), "tea bowl")
        self.assertEqual(object_library.name_of("SM_Light_StreetLantern_01", "StreetLantern"), "hanging lantern")

        fake_catalog = {
            "SM_Uncounted_01": {"counted": False, "category": "Furniture", "spanCm": [10, 10, 10]},
            "SM_Int_Furniture_01": {"counted": True, "category": "Furniture", "spanCm": [100, 60, 80]},
            "SM_Int_Decor_01": {"counted": True, "category": "Decor", "spanCm": [20, 20, 30]},
            "SM_Light_StreetLantern_01": {"counted": True, "category": "StreetLantern", "pivot": "Suspension", "spanCm": [30, 30, 40]},
            "SM_Int_Registry_01": {"counted": True, "category": "Furniture", "spanCm": [120, 60, 90]},
        }
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            # Missing library file -> falls back to build(root) (line 303)
            with patch.object(sj, "load_catalog", return_value=fake_catalog):
                built = object_library.load(root)
            self.assertIn("SM_Int_Registry_01", built)
            self.assertNotIn("SM_Uncounted_01", built)
            self.assertEqual(built["SM_Light_StreetLantern_01"]["mount"], "hang")
            self.assertEqual(built["SM_Int_Decor_01"]["mount"], "top")

            # Existing library file missing commission key while Catalog.json exists (lines 309-310)
            lib_path = root / object_library.LIBRARY.relative_to(object_library.ROOT)
            lib_path.parent.mkdir(parents=True, exist_ok=True)
            lib_path.write_text(json.dumps({"objects": {"SM_Int_Furniture_01": built["SM_Int_Furniture_01"]}}), encoding="utf-8")
            cat_path = root / "Staging" / "City" / "Catalog.json"
            cat_path.parent.mkdir(parents=True, exist_ok=True)
            cat_path.write_text("{}", encoding="utf-8")
            with patch.object(sj, "load_catalog", return_value=fake_catalog):
                merged = object_library.load(root)
            self.assertIn("SM_Int_Registry_01", merged)

            # main() --write and --find (lines 315-327)
            buf = io.StringIO()
            with (
                patch.object(object_library, "ROOT", root),
                patch.object(object_library, "LIBRARY", lib_path),
                patch.object(object_library, "build", return_value=built),
                patch.object(sys, "argv", ["object_library.py", "--write", "--find", "lantern"]),
                contextlib.redirect_stdout(buf),
            ):
                object_library.main()
            self.assertIn("SM_Int_Decor_01", buf.getvalue())
            self.assertTrue(lib_path.is_file())


class RenderDesignTests(unittest.TestCase):
    def test_ground_collect_planting_matters_run_jobs_and_find_blender(self) -> None:
        layout, catalog, sizes = _synthetic_layout_and_catalog()
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _write_h16(root, val=34000, size=32)

            # Create dummy fbx files referenced by catalog, streets and plants
            for entry in catalog.values():
                p = root / entry["mesh"]
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(b"FBX")
            street_fbx = root / "Staging/Meshes/Shuangjin/Streets/SM_Street_D6_Connections.fbx"
            street_fbx.parent.mkdir(parents=True, exist_ok=True)
            street_fbx.write_bytes(b"STREET")
            for rel in ("Staging/Meshes/Foliage/SM_Tree_Pine_01.fbx", "Staging/Meshes/Rocks/SM_Rock_Boulder_01.fbx"):
                p = root / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(b"PLANT")

            design = {
                "newObjects": {
                    "SM_New_Hang": {"name": "hang", "sizeCm": [40, 20, 30], "mount": "hang"},
                    "SM_New_Prop": {"name": "prop", "sizeCm": [50, 50, 60], "mount": "floor"},
                },
                "newLots": {
                    "BLD_D6_099": {
                        "design": "SM_Kit_D6_01",
                        "centerCm": [-50200, -50200, 900],
                        "yawDeg": 0,
                        "apertureKind": "OpenStorefront",
                        "streetLinkId": "LNK_D6_Main",
                        "use": "IncenseShop",
                    }
                },
                "places": {
                    "CONN_NEW": {
                        "design": "SM_Conn_CourtyardWall_01",
                        "centerCm": [-40000, -40000, 800],
                        "yawDeg": 0,
                        "items": [
                            {"object": "SM_New_Prop", "at": [10, 20], "yaw": 0},
                            {"object": "SM_New_Hang", "at": [0, 0, 120], "yaw": 0},
                        ],
                    }
                },
                "footings": {
                    "BLD_D6_099": {"padCm": [400, 400], "groundCm": [900, 900, 900, 900, 900]},
                    "CONN_NEW": {"padCm": [200, 100], "groundCm": [800, 800, 800, 800, 800]},
                },
                "removed": ["REMOVED_1"],
                "rooms": {
                    "BLD_D6_001_Sp_01": {
                        "items": [
                            {"id": "t1", "object": "SM_Int_Furniture_01", "mount": "floor", "at": [0, 0]},
                            {"id": "h1", "object": "SM_New_Hang", "mount": "hang", "at": [0, 0, 280]},
                        ],
                        "sign": {"object": "SM_Trade_Sign_02", "mount": "beside door"},
                    },
                    "BLD_D6_002_Sp_01": {
                        "items": [{"id": "t2", "object": "SM_Int_Furniture_02", "mount": "floor", "at": [0, 0]}],
                        "sign": {"object": "SM_Trade_Sign_02", "mount": "projecting"},
                    },
                },
                "upperRooms": {
                    "BLD_D6_002_Sp_02": {
                        "items": [{"id": "u1", "object": "SM_Int_Furniture_01", "mount": "floor", "at": [0, 0]}],
                        "eyeCm": [0, 0, 150],
                        "yawDeg": 0,
                    }
                },
                "planting": {
                    "PLANT_01": {
                        "centerCm": [-50100, -50100, 900],
                        "points": [
                            ["Tree_Pine_01", -50100, -50100, 0],
                            ["Rock_Boulder_01", -50000, -50000, 45],
                        ],
                    }
                },
            }
            plan = {"area": "D6"}

            # ground() with nearby pad (both above and below) + close & far footings
            lots_list = [
                {"centerCm": [-50300, -50300, 800]},
                {"centerCm": [-50000, -50000, 1500]},
            ]
            g = render_design.ground(root, (-50400, -50400, -50000, -50000), design, lots_list, step=200)
            self.assertEqual(len(g["z"]), g["n"] * g["rows"])

            placement_rows = [
                # Replaced room -> skipped
                {"id": "P1", "ownerId": "BLD_D6_001", "spaceId": "BLD_D6_001_Sp_01", "layer": "Primary", "variant": "SM_Int_Furniture_01", "locationCm": [0, 0, 0], "yawDeg": 0},
                # Door with empty spaceId on unreplaced room -> kept
                {"id": "P2", "ownerId": "LM_D6_Hall", "spaceId": "", "layer": "Door", "variant": "SM_Int_Furniture_01", "locationCm": [10, 0, 0], "yawDeg": 0},
                # Door with empty spaceId on replaced room -> skipped
                {"id": "P3", "ownerId": "BLD_D6_001", "spaceId": "", "layer": "Door", "variant": "SM_Int_Furniture_01", "locationCm": [0, 0, 0], "yawDeg": 0},
                # Removed owner -> skipped
                {"id": "REMOVED_1_01", "ownerId": "REMOVED_1", "spaceId": "", "layer": "Primary", "variant": "SM_Int_Furniture_01", "locationCm": [0, 0, 0], "yawDeg": 0},
                # Regular kept row
                {"id": "P4", "ownerId": "LM_D6_Hall", "spaceId": "", "layer": "Primary", "variant": "SM_Int_Furniture_01", "locationCm": [20, 0, 0], "yawDeg": 0},
            ]
            with (
                patch.object(sj, "load_layout", return_value=layout),
                patch.object(sj, "load_catalog", return_value=catalog),
                patch.object(object_library, "load", return_value=sizes),
                patch.object(sj, "read_table", return_value=placement_rows),
            ):
                rows, _spaces, _lots = render_design.collect(design, plan, root)
            ids = {r["id"] for r in rows}
            self.assertIn("SM_Street_D6_Connections", ids)
            self.assertIn("P2", ids)
            self.assertIn("P4", ids)
            self.assertNotIn("P1", ids)
            self.assertNotIn("REMOVED_1_01", ids)
            self.assertIn("BLD_D6_099_Front", ids)
            self.assertIn("BLD_D6_001_Sp_01_Sign", ids)
            self.assertIn("BLD_D6_002_Sp_01_Sign", ids)

            # planting() with existing Sites table: ignored non-plant, blocked plant, kept plant, new planting
            old_sites = [
                {"id": "S_IGN", "family": "Boat_01", "point": [0, 0, 0, 0]},
                {"id": "S_HIT", "family": "Tree_Pine_01", "point": [-50200, -50200, 900, 0]},
                {"id": "S_OK", "family": "Tree_Pine_01", "point": [0, 0, 200, 10]},
            ]
            with (
                patch.object(sj, "read_table", return_value=old_sites),
                patch.object(sj, "load_layout", return_value=layout),
                patch.object(sj, "load_catalog", return_value=catalog),
            ):
                plant_rows = render_design.planting(design, root, root / "Sites.json")
            plant_ids = {r["id"] for r in plant_rows}
            self.assertIn("S_OK", plant_ids)
            self.assertNotIn("S_HIT", plant_ids)
            self.assertIn("PLANT_01_0", plant_ids)
            self.assertIn("PLANT_01_1", plant_ids)

            # matters() branches (lines 378, 383, 385)
            wide_view = {"id": "wide_1", "eye": [0, 0, 200], "must": ["OWN_MUST"]}
            self.assertTrue(render_design.matters({"owner": "street", "at": [99999, 0, 0]}, wide_view))
            self.assertTrue(render_design.matters({"owner": "OWN_MUST", "at": [99999, 0, 0]}, wide_view))
            self.assertTrue(render_design.matters({"owner": "plants", "at": [100, 0, 0]}, wide_view))
            self.assertFalse(render_design.matters({"owner": "PLANT_1", "at": [20000, 0, 0]}, wide_view))
            self.assertTrue(render_design.matters({"owner": "other", "at": [5000, 0, 0], "inside": False}, wide_view))

            # run_jobs() success and failure (lines 399-431)
            work = root / "work"
            work.mkdir()
            (work / "scene.py").write_text("", encoding="utf-8")
            fake_args = argparse.Namespace(jobs=2, threads=1)
            base = {"ground": {}, "water": 20, "size": [960, 540], "samples": 1, "render": False, "out": str(work), "cache": str(work)}
            views = [
                {"id": "door_1", "eye": [0, 0, 160], "yaw": 0, "pitch": 0, "must": ["M1"]},
                {"id": "wide_1", "eye": [100, 0, 200], "yaw": 0, "pitch": 0, "must": ["M1"]},
            ]
            seats = [{"seats": [{"key": "K", "at": [0, 0, 100]}]}]

            class _OkProc:
                def __init__(self, cmd, **_kw) -> None:
                    job_json = Path(cmd[-1])
                    cfg = json.loads(job_json.read_text(encoding="utf-8"))
                    rep = {"views": {c["id"]: {"seen": {"M1": 0.1}, "near": 0.0} for c in cfg["cameras"]}, "seats": {"K": [100.0]} if cfg.get("seats") else {}}
                    Path(cfg["report"]).write_text(json.dumps(rep), encoding="utf-8")

                def wait(self) -> int:
                    return 0

            with patch.object(render_design.subprocess, "Popen", side_effect=_OkProc):
                res = render_design.run_jobs(fake_args, Path("blender"), base, views, rows, work, seats)
            self.assertIn("door_1", res["views"])
            self.assertIn("wide_1", res["views"])
            self.assertEqual(res["seats"]["K"], [100.0])

            class _FailProc:
                def __init__(self, _cmd, stdout=None, **_kw) -> None:
                    if stdout is not None:
                        stdout.write("blender crash\n")

                def wait(self) -> int:
                    return 1

            with patch.object(render_design.subprocess, "Popen", side_effect=_FailProc):
                with self.assertRaises(SystemExit):
                    render_design.run_jobs(fake_args, Path("blender"), base, views, rows, work, seats)

            # find_blender() (lines 435-437)
            fake_bin = root / "blender.exe"
            fake_bin.write_bytes(b"BIN")
            with patch.dict(os.environ, {"BLENDER_BIN": str(fake_bin)}):
                self.assertEqual(render_design.find_blender(root), fake_bin)

    def test_render_design_main_cli_modes(self) -> None:
        layout, catalog, _sizes = _synthetic_layout_and_catalog()
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            spec_dir = root / "specs"
            out_dir = root / "out"
            spec_dir.mkdir()
            plan_path = spec_dir / "v1-district.json"
            design_path = spec_dir / "v1-design.json"
            plan = {
                "area": "D6",
                "design": "v1-design.json",
                "referenceViews": [{"id": "C01", "eyeCm": [0, 0, 160], "yawDeg": 0, "mustShow": ["M1"]}],
                "environmentalWitnesses": [],
                "studies": {},
            }
            design = {
                "schemaVersion": 1,
                "area": "D6",
                "newLots": {
                    "BLD_D6_099": {"design": "SM_Kit_D6_01", "centerCm": [100, 100, 200], "yawDeg": 0, "apertureKind": "WorkingDoor", "streetLinkId": "LNK_D6_Main", "use": "X"}
                },
                "places": {
                    "STL_1": {"centerCm": [200, 200, 200], "yawDeg": 0, "items": [{"object": "SM_Int_Furniture_01", "at": [0, 0, 0]}]}
                },
                "footings": {"BLD_D6_099": {"groundCm": [100, 100, 100, 100, 100], "padCm": [200, 200]}},
                "rooms": {},
                "upperRooms": {},
                "newObjects": {},
            }
            plan_path.write_text(json.dumps(plan), encoding="utf-8")
            design_path.write_text(json.dumps(design), encoding="utf-8")

            rows = [{"id": "R1", "owner": "M1", "at": [100, 100, 200], "size": [10, 10, 10], "kind": "floor", "yaw": 0}]
            spaces = {s["id"]: s for s in layout["Spaces"]}
            lots = {l["id"]: l for l in layout["Lots"]}
            views = [{"id": "C01", "eye": [0, 0, 160], "yaw": 0, "pitch": -5, "must": ["M1"]}]
            fake_ground = {"x": 0, "y": 0, "n": 2, "rows": 2, "step": 100, "z": [200, 200, 200, 200]}

            def _run_main(extra_argv: list[str], *, expect_exit: bool = False, blender=Path("blender.exe"), cam_list=None) -> str:
                buf = io.StringIO()
                err = io.StringIO()
                argv = ["render_design.py", "--plan", str(plan_path), "--out", str(out_dir), "--root", str(root), *extra_argv]
                with (
                    patch.object(render_design, "collect", return_value=(rows, spaces, lots)),
                    patch.object(render_design, "planting", return_value=[]),
                    patch.object(render_design, "cameras", return_value=views if cam_list is None else cam_list),
                    patch.object(render_design, "ground", return_value=fake_ground),
                    patch.object(render_design, "find_blender", return_value=blender),
                    patch.object(render_design, "run_jobs", side_effect=_fake_run_jobs),
                    patch.object(sj, "load_layout", return_value=layout),
                    patch.object(sj, "load_catalog", return_value=catalog),
                    patch.object(dd, "city_life", return_value={}),
                    patch.object(sys, "argv", argv),
                    contextlib.redirect_stdout(buf),
                    contextlib.redirect_stderr(err),
                ):
                    if expect_exit:
                        with self.assertRaises(SystemExit):
                            render_design.main()
                    else:
                        render_design.main()
                return buf.getvalue()

            def _fake_run_jobs(_args, _blender, _base, to_draw, _rows, work, _seats=()):
                for v in to_draw:
                    _write_jpeg(work / f"{v['id']}.jpg")
                return {
                    "views": {v["id"]: {"seen": {"M1": 0.001}, "near": 0.3} for v in to_draw},
                    "seats": {"BLD_D6_099": [200.0, 200.0, 200.0, 200.0, 200.0], "STL_1": [150.0]},
                }

            # 1. Duplicate camera IDs -> cli.error (SystemExit)
            _run_main([], expect_exit=True, cam_list=[views[0], views[0]])

            # 2. Missing blender -> cli.exit(1)
            _run_main([], expect_exit=True, blender=None)

            # 3. Full render run: creates JPEG in work, triggers FOOTING/SEAT mismatch prints, writes design.json
            out_txt = _run_main(["--only", "C*"])
            self.assertIn("FOOTING BLD_D6_099", out_txt)
            self.assertIn("SEAT STL_1", out_txt)
            self.assertIn("WEAK C01", out_txt)
            self.assertIn("Recorded 1 after-previews", out_txt)

            # 4. Second run hits unchanged cache (`kept` branch)
            out_txt2 = _run_main([])
            self.assertIn("1 views unchanged, 0 to draw", out_txt2)

            # 5. --measure mode skips copy & write
            out_txt3 = _run_main(["--measure"])
            self.assertNotIn("Recorded", out_txt3)


class DistrictDesignComprehensiveTests(unittest.TestCase):
    def test_room_geometry_and_preview_helpers(self) -> None:
        layout, _catalog, sizes = _synthetic_layout_and_catalog()
        lm_space = next(s for s in layout["Spaces"] if s["id"] == "LM_D6_Hall_Sp_Main")
        lm_lot = next(l for l in layout["Lots"] if l["id"] == "LM_D6_Hall")
        # keep_clear Landmark branch (line 220)
        clear, flight = dd.keep_clear(lm_space, lm_lot)
        self.assertEqual(len(clear), 1)
        self.assertIsNone(flight)

        # _ray parallel outside slab (line 265)
        self.assertFalse(dd._ray((50.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 0.0, 10.0, 10.0, 10.0), 100.0))

        # check_room KeyError on missing parent (306-307), repeated item id (309), stair soffit clash (324)
        mod_space = layout["Spaces"][1]
        mod_lot = layout["Lots"][1]
        errs_miss, _ = dd.check_room(
            mod_space["id"],
            {"items": [{"id": "a", "object": "SM_Int_Furniture_01", "mount": "on:Missing", "at": [0, 0]}]},
            mod_space,
            mod_lot,
            sizes,
        )
        self.assertIn("not placed before it", errs_miss[0])

        errs_dup, _ = dd.check_room(
            mod_space["id"],
            {
                "profile": "workshop",
                "items": [
                    {"id": "dup", "object": "SM_Int_Furniture_01", "mount": "floor", "at": [-180, 100]},
                    {"id": "dup", "object": "SM_Int_Furniture_01", "mount": "floor", "at": [180, 100]},
                    {"id": "tall", "object": "SM_Int_Furniture_03", "mount": "floor", "at": [-180, 100]},
                ],
            },
            mod_space,
            mod_lot,
            sizes,
        )
        self.assertIn("repeated item id", " ".join(errs_dup))
        self.assertIn("under a", " ".join(errs_dup))

        # plant_hits far away (line 383), check_place non-grounded/unknown size skip (line 407)
        self.assertFalse(dd.plant_hits(10000, 10000, 100, [(0, 0), (100, 0), (100, 100), (0, 100)]))
        self.assertEqual(
            dd.check_place(
                "P1",
                {"centerCm": [0, 0, 0], "yawDeg": 0, "items": [{"object": "NO_SUCH", "at": [0, 0, 0]}, {"object": "SM_Int_Furniture_01", "at": [0, 0, 80]}]},
                sizes,
                layout,
                {"LNK_D6_Main"},
            ),
            [],
        )

        # room_camera upper/landmark (549-551) & cameras() + unsafe id (565-581)
        up_space = layout["Spaces"][2]
        cam_up = dd.room_camera(up_space["id"], {"eyeCm": [0, 0, 150], "yawDeg": 15}, up_space, mod_lot)
        self.assertTrue(cam_up["id"].startswith("inside_"))

        spaces_map = {s["id"]: s for s in layout["Spaces"]}
        lots_map = {l["id"]: l for l in layout["Lots"]}
        plan_cams = {
            "referenceViews": [{"id": "C01", "eyeCm": [0, 0, 160], "yawDeg": 0, "mustShow": ["BLD_D6_001"]}],
            "environmentalWitnesses": [{"id": "W01", "eyeCm": [0, 0, 160], "yawDeg": 0, "conditions": ["clear", "night"], "mustShow": ["BLD_D6_001"]}],
            "studies": {"Z1": {"targetCm": [0, 0, 100], "yawDeg": 0, "pitchDeg": -5, "mustShow": ["BLD_D6_001"]}},
        }
        design_cams = {"rooms": {"BLD_D6_001_Sp_01": {"items": []}}, "upperRooms": {}}
        cams = dd.cameras(design_cams, plan_cams, spaces_map, lots_map)
        self.assertTrue(any(c["id"] == "env_W01_night" for c in cams))
        self.assertTrue(any(c["id"].startswith("detail_Z1_") for c in cams))
        bad_plan_cams = dict(plan_cams, referenceViews=[{"id": "BAD ID!", "eyeCm": [0, 0, 160], "yawDeg": 0, "mustShow": ["X"]}])
        with self.assertRaisesRegex(ValueError, "Unsafe preview camera ID"):
            dd.cameras(design_cams, bad_plan_cams, spaces_map, lots_map)

        # check_preview() all branches (585-607)
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            cam = {"id": "C01", "eye": [0, 0, 160], "yaw": 0, "pitch": -5, "must": ["BLD_D6_001"]}
            cam_sha = dd.digest(cam)

            # Wrong sha, blocked lens, mismatched shows, low share, missing image
            bad: list[str] = []
            dd.check_preview("C01", cam, {"cameraSha256": "old", "lensBlocked": True, "shows": {"OTHER": 0.0001}, "image": "missing.jpg"}, base, bad)
            joined = "\n".join(bad)
            self.assertIn("preview camera changed", joined)
            self.assertIn("blocked or unmeasured lens", joined)
            self.assertIn("do not match mustShow", joined)
            self.assertIn("does not show OTHER", joined)
            self.assertIn("image missing or changed", joined)

            # Small JPEG -> size error
            small_sha = _write_jpeg(base / "C01.jpg", size=(320, 200))
            bad = []
            dd.check_preview("C01", cam, {"cameraSha256": cam_sha, "lensBlocked": False, "shows": {"BLD_D6_001": 0.2}, "image": "C01.jpg", "sha256": small_sha}, base, bad)
            self.assertIn("at least 960 by 540", bad[0])

            # Blank JPEG -> blank error
            blank_sha = _write_jpeg(base / "C01.jpg", size=(960, 540), blank=True)
            bad = []
            dd.check_preview("C01", cam, {"cameraSha256": cam_sha, "lensBlocked": False, "shows": {"BLD_D6_001": 0.2}, "image": "C01.jpg", "sha256": blank_sha}, base, bad)
            self.assertIn("blank image", bad[0])

            # Valid JPEG -> 0 errors
            ok_sha = _write_jpeg(base / "C01.jpg", size=(960, 540), blank=False)
            bad = []
            dd.check_preview("C01", cam, {"cameraSha256": cam_sha, "lensBlocked": False, "shows": {"BLD_D6_001": 0.2}, "image": "C01.jpg", "sha256": ok_sha}, base, bad)
            self.assertEqual(bad, [])

    def test_check_early_returns_and_full_validation_branches(self) -> None:
        layout, catalog, sizes = _synthetic_layout_and_catalog()
        survey = {"areaId": "D6", "coverage": {"streets": [], "cells": [], "buildings": []}}
        plan = {
            "area": "D6",
            "zones": {"Z1": {}},
            "routes": {"LNK_D6_Main": "Z1"},
            "protection": {
                "BLD_D6_001": "open",
                "BLD_D6_002": "open",
                "LM_D6_Hall": "open",
                "BLD_D6_NO_SPACES": "open",
                "BLD_D6_099": "open",
            },
            "histories": {
                "BLD_D6_001": {f: "Unique weathered timber beam near south eaves" for f in dd.STORY_FIELDS},
                "BLD_D6_002": {f: "Unique weathered timber beam near south eaves" for f in dd.STORY_FIELDS},
                "BLD_D6_099": {f: "Distinct stone hearth in new guild house" for f in dd.STORY_FIELDS},
            },
            "land": {"cell_1": "underdeveloped"},
            "referenceViews": [
                {"id": "C01", "eyeCm": [0, 0, 160], "yawDeg": 0, "expectedSubjectId": "BLD_D6_001", "requiredFeatures": ["roof"], "mustShow": ["UNKNOWN_SUBJ"]},
                {"id": "C02", "eyeCm": [0, 0, 160], "yawDeg": 0, "expectedSubjectId": "BLD_D6_001", "requiredFeatures": ["roof"], "mustShow": []},
            ],
            "environmentalWitnesses": [
                {"id": "W01", "eyeCm": [0, 0, 160], "yawDeg": 0, "conditions": ["clear"], "expectedSubjectId": "BLD_D6_001", "requiredFeatures": ["smoke"], "mustShow": ["BLD_D6_001"]}
            ],
            "studies": {},
        }

        with patch.object(object_library, "load", return_value=sizes):
            # Early returns: bad schema, bad area, bad newObjects, bad newLots
            self.assertIn("Unsupported settled design", dd.check({"schemaVersion": 2}, plan, survey, layout=layout, catalog=catalog, previews=False)[0][0])
            self.assertIn("another district", dd.check({"schemaVersion": 1, "area": "D1"}, plan, survey, layout=layout, catalog=catalog, previews=False)[0][0])
            bad_new_obj = {
                "schemaVersion": 1,
                "area": "D6",
                "newObjects": {"SM_Int_Furniture_01": {"name": "dup", "look": "short"}},
            }
            errs, _ = dd.check(bad_new_obj, plan, survey, layout=layout, catalog=catalog, previews=False)
            self.assertIn("already exists", "\n".join(errs))

            bad_new_lots = {
                "schemaVersion": 1,
                "area": "D6",
                "newObjects": {},
                "newLots": {
                    "BAD_ID": {"design": "NO_KIT", "centerCm": [0, 0, 0], "yawDeg": 0, "apertureKind": "WorkingDoor", "streetLinkId": "NO_STR", "use": "X"},
                    "BLD_D6_001": {"design": "SM_Kit_D6_01", "centerCm": [9000, 9000, 0], "yawDeg": 0, "apertureKind": "OpenStorefront", "streetLinkId": "LNK_D6_Main", "use": "X"},
                },
            }
            errs, _ = dd.check(bad_new_lots, plan, survey, layout=layout, catalog=catalog, previews=False)
            joined = "\n".join(errs)
            self.assertIn("use a building ID from this district", joined)
            self.assertIn("unknown building kit", joined)
            self.assertIn("unknown or inactive street", joined)
            self.assertIn("no 1StoryWork building anywhere", joined)
            self.assertIn("building outside its street", joined)
            self.assertIn("infill ID already exists", joined)

            # Comprehensive design triggering sections 1..7 + check_life + previews=True
            same_view = "Warm lantern light washes over stacked tea chests beside the counter"
            shared_items = [
                {"id": "c1", "object": "SM_Int_Furniture_01", "mount": "floor", "at": [-160, 0]},
                {"id": "s1", "object": "SM_Int_Furniture_02", "mount": "floor", "at": [160, 0]},
            ]
            design = {
                "schemaVersion": 1,
                "area": "D6",
                "newObjects": {
                    "SM_Unused_New": {
                        "name": "unused",
                        "sizeCm": [40, 40, 40],
                        "mount": "floor",
                        "look": "Hand-carved cedar stool with pegged rails and brass corner mounts",
                        "materials": "cedar",
                        "reference": "ref",
                        "why": "testing unused check",
                    }
                },
                "newLots": {
                    "BLD_D6_099": {
                        "design": "SM_Kit_D6_01",
                        "centerCm": [1050, 500, 200],  # overlaps BLD_D6_001!
                        "yawDeg": 0,
                        "apertureKind": "WorkingDoor",
                        "streetLinkId": "LNK_D6_Main",
                        "use": "IncenseShop",
                    }
                },
                "rooms": {
                    "BLD_D6_001_Sp_01": {
                        "purpose": "MerchantShop",
                        "profile": "retail",
                        "roles": {"counter": "c1", "stock": "s1"},
                        "circulation": "Clear two-meter entry path straight past the counter",
                        "view": same_view,
                        "door": "closed, opens with E",
                        "sign": {"object": "SM_Trade_Sign_01", "mount": "bad-mount"},
                        "items": shared_items,
                    },
                    "BLD_D6_002_Sp_01": {
                        "purpose": "MerchantShop",
                        "profile": "retail",
                        "roles": {"counter": "c1", "stock": "s1"},
                        "circulation": "Clear two-meter entry path straight past the counter",
                        "view": same_view,
                        "door": "open front",
                        "sign": {"object": "SM_Trade_Sign_01", "mount": "beside door"},  # too wide for 73cm bay
                        "items": shared_items,
                    },
                    "BLD_D6_099_Sp_01": {
                        "purpose": "MerchantShop",
                        "profile": "retail",
                        "roles": {"counter": "c1", "stock": "s1"},
                        "circulation": "Clear two-meter entry path straight past the counter",
                        "view": "Cedar shelves hold neat bundles of fragrant incense sticks behind the door",
                        "door": "closed, opens with E",
                        "sign": {"object": "SM_Trade_Sign_01", "mount": "projecting"},  # > 95 cm
                        "items": shared_items,
                    },
                    "LM_D6_Hall_Sp_Main": {
                        "purpose": "ShrineChamber",
                        "profile": "shrine",
                        "roles": {"focus": "c1", "ritual": "s1"},
                        "circulation": "Processional path enters straight to the altar screen",
                        "view": "Tall lacquered pillars frame the bronze censer in front of the hall",
                        "eyeCm": [-160, 0, 120],  # inside c1!
                        "yawDeg": 0,
                        "items": shared_items,
                    },
                    "BLD_D6_002_Sp_02": "not-a-dict",  # wrong section + incomplete
                    "UNKNOWN_ROOM": {"items": []},
                },
                "upperRooms": {},
                "routes": {
                    "LNK_D6_Main": {
                        "left": [
                            {"m": [1, 30], "kind": "bad-kind", "reads": "Too short", "by": ["NO_SUCH", "NO_SUCH", "BLD_D6_001", "LNK_D6_Main"]},
                        ],
                        "right": [
                            {"m": [0, 5], "kind": "open", "reads": "Long clear description of an open market frontage overlooking water", "purpose": "", "edge": ""},
                            {"m": [5, 25], "kind": "frontage", "reads": "Long clear description of shops standing along the right curb of the lane", "by": ["BLD_D6_001"]},
                        ],
                    }
                },
                "land": {"cell_1": {"do": "Grade and pave the yard with dressed flagstones along the edge", "by": ["UNKNOWN_FIX"]}},
                "places": {
                    "STL_D6_001": {"centerCm": [500, 400, 200], "yawDeg": 0, "story": "short", "items": [{"object": "NO_OBJ", "at": [0, 0, 0]}]},
                    "SCN_D6_01": {"centerCm": [700, 400, 200], "yawDeg": 0, "story": "Two porters unload fragrant timber boxes beside the stone curb every dawn", "items": [{"object": "SM_Int_Furniture_01", "at": [0, 0, 0]}, {"object": "SM_Int_Furniture_02", "at": [150, 0, 0]}, {"object": "SM_Light_StreetLantern_01", "at": [0, 0, 150]}]},
                    "EDGE_01": {"centerCm": [900, 400, 200], "yawDeg": 0, "story": "Another distinct outdoor display showing identical items for dup check", "items": [{"object": "SM_Int_Furniture_01", "at": [0, 0, 0]}, {"object": "SM_Int_Furniture_02", "at": [150, 0, 0]}, {"object": "SM_Light_StreetLantern_01", "at": [0, 0, 150]}]},
                    "CONN_BAD": {"design": "NO_STRUCT", "centerCm": [0, 0, 0], "yawDeg": 0},
                },
                "joins": {"A+B": "short"},
                "footings": {"BLD_D6_099": {"groundCm": [200, 200, 200, 200, 200], "padCm": [600, 500]}},
                "planting": {
                    "PLANT_BAD": {"centerCm": [0, 0, 200], "reads": "Dense border of ornamental evergreens lining the boundary", "points": [["Unknown_Plant", 0, 0, 0]]}
                },
                "removed": ["STL_D6_999"],
                "activities": {
                    "Z1": {
                        "route": "LNK_D6_Main",
                        "economic": "festivalMarket",
                        "social": "shrineVisits",
                        "supply": "Porters bring fresh incense and cut flowers uphill from the docks",
                        "dispatch": "Completed bundles leave downhill in covered baskets each evening",
                        "gathering": "Neighbours exchange news by the stone basin before noon trade",
                        "routine": "Shutters open at dawn, lamps light at dusk and sweepers clear ash",
                        "access": "Wide flagged approach clears loaded handcarts from street to bench",
                        "shelter": "Deep timber eaves keep waiting visitors dry during sudden rain",
                        "sound": "Wooden clappers, quiet bargaining and temple bells drift down the street",
                        "domestic": "Tea kettles steam in the rear yard while linen dries on bamboo poles",
                        "capacity": 5,
                        "deliveryAt": "BLD_D6_001",
                        "workAt": "BLD_D6_001",
                        "waitAt": "BLD_D6_001",
                        "shelterAt": "BLD_D6_001",
                        "positions": {
                            "deliveryAt": [[1000, 500, 200]],  # len != 4
                            "workAt": [[3000, 500, 200, 0], [1000, 50, 200, 0]],  # too far + in lane
                            "waitAt": [[1000, 50, 200, 0]],  # <60cm from workAt
                            "shelterAt": [[1000, 500, 200, 0]],
                        },
                    }
                },
                "life": [
                    {
                        "zone": "Z1",
                        "route": "LNK_D6_Main",
                        "at": "BLD_D6_001",
                        "kind": "smoke",
                        "witness": "W01",
                        "what": "Thin curls of sandalwood incense smoke rising from the doorway",
                        "morning": "Fresh sticks lit at dawn send steady gray ribbons upward",
                        "working": "Fresh sticks lit at dawn send steady gray ribbons upward",  # duplicate state
                        "closing": "Embers glow faintly as shutters fold across the counter",
                        "closed": "Ash cold in the bronze bowl with zero smoke after dark",
                        "weatherResponse": "Rain dampens the plume so smoke clings below the eaves",
                    },
                    {
                        "zone": "Z1",
                        "route": "LNK_D6_Main",
                        "at": "BLD_D6_001",
                        "kind": "smoke",
                        "witness": "W01",  # duplicate (witness, kind)
                        "what": "Second duplicate smoke effect on the same witness camera",
                        "morning": "State one description long enough",
                        "working": "State two description long enough",
                        "closing": "State three description long enough",
                        "closed": "State four description long enough",
                        "weatherResponse": "Wind bends the smoke away from the lane",
                    },
                    {
                        "zone": "Z1",
                        "route": "LNK_D6_Main",
                        "at": "BLD_D6_002",
                        "kind": "bogus",
                        "witness": "W01",  # mismatched subject + unsupported kind
                        "what": "Unsupported life kind to verify validation message",
                        "morning": "Morning description long enough",
                        "working": "Working description long enough",
                        "closing": "Closing description long enough",
                        "closed": "Closed description long enough",
                        "weatherResponse": "Weather description long enough",
                    },
                ],
                "traces": {
                    "BLD_D6_001": {
                        "repair": {"subject": "BLD_D6_002", "feature": "none", "evidence": "short", "view": "C01"}
                    }
                },
                "builderRules": [],
                "previews": {
                    "designSha256": "stale",
                    "views": {},
                    "seats": {
                        "BLD_D6_099": [100, 100, 100, 100, 100],
                        "STL_D6_001": None,
                        "SCN_D6_01": [150, 220],  # spread 70 > SEAT_SPREAD + off > 5
                        "EDGE_01": [220, 220],  # planned below ground
                    },
                },
            }
            with tempfile.TemporaryDirectory() as td:
                errs, _ = dd.check(design, plan, survey, root=Path(td), layout=layout, catalog=catalog, previews=True, spec_dir=Path(td))
            joined = "\n".join(errs)
            for needle in (
                "no surveyed accessible rooms",
                "unknown or protected room",
                "wrong room section",
                "incomplete room layout",
                "camera inside furnishings",
                "say how the sign is mounted",
                "does not fit the",
                "reaches into the street",
                "nearly the same shop",
                "room view repeats",
                "is copied from",
                "Unknown preview subject",
                "gap or overlap",
                "unknown edge kind",
                "repeated edge ID",
                "does not stand on this side",
                "carried by",
                "unknown UNKNOWN_FIX",
                "list at least three objects",
                "unknown object NO_OBJ",
                "unknown structure",
                "Same contents:",
                "touches BLD_D6_001",
                "unknown plant Unknown_Plant",
                "give deliveryAt world XYZ",
                "too far from its anchor",
                "out of the lane",
                "separate working and waiting",
                "insufficient work and waiting",
                "Duplicate effect on witness",
                "describe the change at closing",
                "require a matched environmental witness",
                "trace must belong to its building",
                "New object SM_Unused_New is never used",
                "State the builder rule changes",
                "recorded ground does not match",
                "ground height not measured",
                "ground falls",
                "planned 50 cm above the ground",
                "planned 20 cm below the ground",
                "list the IDs it must show",
            ):
                self.assertIn(needle, joined)

            # Duplicate preview image sha256 + cameras() exception + duplicate camera IDs (914-929)
            with tempfile.TemporaryDirectory() as td:
                base = Path(td)
                p_dup = {
                    **plan,
                    "protection": {"BLD_D6_001": "hard"},
                    "histories": {},
                    "land": {},
                    "routes": {},
                    "zones": {},
                    "referenceViews": [
                        {"id": "C01", "eyeCm": [0, 0, 160], "yawDeg": 0, "mustShow": ["BLD_D6_001"]},
                        {"id": "C02", "eyeCm": [10, 0, 160], "yawDeg": 0, "mustShow": ["BLD_D6_001"]},
                    ],
                    "environmentalWitnesses": [],
                }
                d_dup = {
                    "schemaVersion": 1,
                    "area": "D6",
                    "newObjects": {},
                    "newLots": {},
                    "rooms": {},
                    "upperRooms": {},
                    "routes": {},
                    "land": {},
                    "places": {},
                    "joins": {},
                    "footings": {},
                    "planting": {},
                    "activities": {},
                    "life": [],
                    "traces": {},
                    "builderRules": ["ok"],
                }
                sha1 = _write_jpeg(base / "C01.jpg", seed=5)
                (base / "C02.jpg").write_bytes((base / "C01.jpg").read_bytes())
                cams = dd.cameras(d_dup, p_dup, {}, {})
                d_dup["previews"] = {
                    "designSha256": dd.proof_digest(d_dup, p_dup),
                    "views": {
                        "C01": {"cameraSha256": dd.digest(cams[0]), "lensBlocked": False, "shows": {"BLD_D6_001": 0.2}, "image": "C01.jpg", "sha256": sha1},
                        "C02": {"cameraSha256": dd.digest(cams[1]), "lensBlocked": False, "shows": {"BLD_D6_001": 0.2}, "image": "C02.jpg", "sha256": sha1},
                    },
                    "seats": {},
                }
                errs_dup, _ = dd.check(d_dup, p_dup, survey, root=base, layout=layout, catalog=catalog, previews=True, spec_dir=base)
                self.assertIn("C02: duplicate preview image", errs_dup)

                # cameras() exception branch (914-916) and duplicate camera ID branch (918)
                with patch.object(dd, "cameras", side_effect=ValueError("bad cam")):
                    e1, _ = dd.check(d_dup, p_dup, survey, root=base, layout=layout, catalog=catalog, previews=True, spec_dir=base)
                self.assertIn("Incomplete camera or room definitions: bad cam", e1)

                with patch.object(dd, "cameras", return_value=[cams[0], cams[0]]):
                    e2, _ = dd.check(d_dup, p_dup, survey, root=base, layout=layout, catalog=catalog, previews=True, spec_dir=base)
                self.assertIn("Duplicate preview camera IDs", e2)

            # Edge cases: missing by on non-open route segment & unsupported room profile
            p_min = {
                **plan,
                "protection": {"BLD_D6_001": "open"},
                "histories": {"BLD_D6_001": {f: "x" * 25 for f in dd.STORY_FIELDS}},
                "land": {},
                "referenceViews": [],
                "environmentalWitnesses": [],
                "zones": {},
            }
            d_min = {
                "schemaVersion": 1,
                "area": "D6",
                "newObjects": {},
                "newLots": {},
                "rooms": {
                    "BLD_D6_001_Sp_01": {
                        "purpose": "BadPurpose",
                        "profile": "bad",
                        "roles": {},
                        "circulation": "x" * 25,
                        "view": "x" * 45,
                        "door": "closed, opens with E",
                        "items": [],
                    }
                },
                "upperRooms": {},
                "routes": {"LNK_D6_Main": {"left": [{"m": [0, 30], "kind": "frontage", "reads": "x" * 30, "by": []}], "right": []}},
                "land": {},
                "places": {},
                "joins": {},
                "footings": {},
                "planting": {},
                "activities": {},
                "life": [],
                "traces": {},
                "builderRules": ["ok"],
            }
            e_min, _ = dd.check(d_min, p_min, survey, layout=layout, catalog=catalog, previews=False)
            self.assertIn("choose a supported purpose and matching profile", "\n".join(e_min))
            self.assertIn("name what stands there", "\n".join(e_min))


class DistrictReviewEdgeAndCliTests(unittest.TestCase):
    def test_helpers_subject_inspection_reconcile_and_packet(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            # load_exceptions missing file (95), open_exception_ids None (123), _near_street_points empty (198)
            self.assertEqual(dr.load_exceptions(Path(td))["decisions"], [])
            self.assertEqual(dr.open_exception_ids(None, "D3"), {})
            self.assertTrue(dr._near_street_points((0, 0), []))

            # check_design success return (532)
            plan_path = Path(td) / "v1-district.json"
            design_path = Path(td) / "v1-design.json"
            dr.save(design_path, {"newLots": {}})
            plan = {"schemaVersion": 3, "design": "v1-design.json", "protection": {"B1": "open"}, "original": {"B1": "h"}}
            with patch.object(dd, "check", return_value=([], {})):
                self.assertEqual(dr.check_design(plan, plan_path, {}), {"newLots": {}})

        # _parse_check_parts without explicit phase (620-624)
        self.assertEqual(dr._parse_check_parts({"check": "District-D3-env-day-rain-Epic"}), ("day", "rain", "Epic"))
        self.assertEqual(dr._parse_check_parts({"check": "District-D3-dusk-Low"}), ("dusk", "clear", "Low"))

        # inspect_subject life, rain/sheltered, snow, night (640-646, 663-670)
        step_rain = {"expectedLife": {"smoke": "curls down"}, "sheltered": True}
        meta_rain = {
            "lifeObserved": {"smoke": "Smoke curls down beneath the dry eaves"},
            "lifeMatches": True,
            "sheltered": True,
            "wetSurfaceDetected": False,
        }
        self.assertEqual(dr.inspect_subject(meta_rain, step_rain, "rain", "day"), {})
        with self.assertRaisesRegex(ValueError, "wet reflection"):
            dr.inspect_subject({**meta_rain, "wetSurfaceDetected": True}, step_rain, "rain", "day")

        step_snow = {"sheltered": False}
        self.assertEqual(dr.inspect_subject({"sheltered": False, "stretchedSlopeDetected": False}, step_snow, "snow", "day"), {})
        with self.assertRaisesRegex(ValueError, "Stretched terrain"):
            dr.inspect_subject({"sheltered": False, "stretchedSlopeDetected": True}, step_snow, "snow", "day")

        self.assertEqual(dr.inspect_subject({"sheltered": False, "clippedHighlightRatio": 0.1}, step_snow, "clear", "night"), {})
        with self.assertRaisesRegex(ValueError, "Blown-out"):
            dr.inspect_subject({"sheltered": False, "clippedHighlightRatio": 0.5}, step_snow, "clear", "night")

        # reconcile_changed_set OpenAir skip (793) and valid exclusion (782-789)
        survey = {
            "areaId": "D6",
            "coverage": {"streets": [{"id": "S1", "samples": [{"id": "S1_0", "xyz": [0, 0, 0], "yaw": 0}]}], "buildings": [], "cells": [], "gaps": []},
            "entities": {
                "lots": [
                    {"id": "OA_1", "kind": "OpenAir"},
                    {"id": "BLD_1", "kind": "Modular"},
                ],
                "hubs": [],
            },
        }
        plan_rec = {
            "scopeMode": "district",
            "protection": {"BLD_1": "open"},
            "original": {},
            "changedExclusions": {
                "BLD_1": {"reason": "excluded", "owner": "dev", "evidence": "e1"},
                "S1": {"reason": "excluded", "owner": "dev", "evidence": "e2"},
            },
        }
        self.assertTrue(dr.reconcile_changed_set(plan_rec, survey, []))

        # _capture_scripts with design rooms (567-571)
        layout, _catalog, _sizes = _synthetic_layout_and_catalog()
        plan_cap = {
            "area": "D6",
            "referenceViews": [{"id": "C01", "eyeCm": [0, 0, 160], "yawDeg": 0, "mustShow": ["BLD_D6_001"]}],
            "studies": {},
            "environmentalWitnesses": [],
        }
        scoped = {"areaId": "D6", "coverage": {"streets": []}, "entities": {"lots": [], "hubs": []}}
        design_cap = {"newLots": {}, "rooms": {"BLD_D6_001_Sp_01": {"roles": {"counter": "c1"}}}, "upperRooms": {}}
        with patch.object(sj, "load_layout", return_value=layout):
            scripts = list(dr._capture_scripts(plan_cap, scoped, design_cap))
        self.assertTrue(any("door_BLD_D6_001_Sp_01" in str(s) for s in scripts))

        # anonymous_packet skips non-PNG entries (1055)
        with tempfile.TemporaryDirectory() as td:
            run = Path(td)
            (run / "captures").mkdir()
            _write_png(run / "captures" / "CHK-a.png")
            checks = [
                {
                    "id": "CHK",
                    "resolution": [64, 36],
                    "steps": [
                        {"op": "set_camera_pose", "x": 0, "y": 0, "z": 160, "yaw": 0, "pitch": 0},
                        {"op": "capture_screenshot", "output": "CHK-a.png"},
                        {"op": "follow_route", "output": "CHK-walk.json"},
                    ],
                }
            ]
            plan_pkt = {"scopeMode": "district", "zones": {"Z1": {}}, "routes": {"S1": "Z1"}}
            dr.anonymous_packet(run, plan_pkt, survey, checks)
            self.assertTrue((run / "private-key.json").is_file())

    def test_execute_and_main_cli_actions(self) -> None:
        layout, _catalog, _sizes = _synthetic_layout_and_catalog()
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            ev = root / "evidence"
            ev.mkdir()
            plan_path = root / "v1-district.json"
            design_path = root / "v1-design.json"

            # 1. exceptions action via main()
            buf = io.StringIO()
            with (
                patch.object(dr, "load_exceptions", return_value={"schemaVersion": 1, "decisions": [], "findings": [], "streetReceipts": []}),
                patch.object(sys, "argv", ["district_review.py", "exceptions"]),
                contextlib.redirect_stdout(buf),
            ):
                dr.main()
            self.assertIn("DISTRICT exceptions PASS", buf.getvalue())

            # 2. pt29 action via main()
            pt29_path = root / "pt29.json"
            dr.save(pt29_path, {"records": [{"requestedPreset": p, "effectivePreset": p} for p in dr.PT29_PRESETS]})
            buf = io.StringIO()
            with (
                patch.object(sys, "argv", ["district_review.py", "pt29", "--pt29-file", str(pt29_path)]),
                contextlib.redirect_stdout(buf),
            ):
                dr.main()
            self.assertIn("PT-29 effective presets verified", buf.getvalue())

            # 3. Missing --plan/--evidence -> cli.error (SystemExit)
            with (
                patch.object(sys, "argv", ["district_review.py", "reopen"]),
                contextlib.redirect_stderr(io.StringIO()),
                self.assertRaises(SystemExit),
            ):
                dr.main()

            # 4. template action (1082-1094)
            mini_survey = {
                "areaId": "D6",
                "coverage": {
                    "streets": [{"id": "LNK_D6_Main", "samples": [{"id": "LNK_D6_Main_0", "xyz": [0, 0, 200], "yaw": 0}]}],
                    "cells": [{"id": "land_1", "xy": [0, 0], "candidate": "occupied"}],
                    "buildings": [{"id": "BLD_D6_001", "centerCm": [100, 100]}],
                    "gaps": [],
                },
                "entities": {"lots": [layout["Lots"][0]], "hubs": []},
            }
            with (
                patch.object(dr, "audit", return_value=mini_survey),
                patch.object(sj, "load_layout", return_value=layout),
                patch.object(sys, "argv", ["district_review.py", "template", "--area", "D6", "--plan", str(plan_path), "--evidence", str(ev)]),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                dr.main()
            self.assertTrue(plan_path.is_file())
            self.assertTrue(design_path.is_file())

            # 5. reopen action (1096-1097)
            dr.save(ev / "craft.json", {"wave": "craft"})
            with (
                patch.object(sys, "argv", ["district_review.py", "reopen", "--wave", "craft", "--reason", "fix", "--plan", str(plan_path), "--evidence", str(ev)]),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                dr.main()
            self.assertFalse((ev / "craft.json").exists())

            # 6. plan action with empty streetReceipts advisory (1104-1115)
            plan = dr.load(plan_path)
            plan["zones"] = {"Z1": {}}
            plan["routes"] = {"LNK_D6_Main": "Z1"}
            dr.save(plan_path, plan)
            design = dr.load(design_path)
            design["previews"] = {"designSha256": dd.proof_digest(design, plan)}
            dr.save(design_path, design)
            buf = io.StringIO()
            with (
                patch.object(dr, "audit", return_value=mini_survey),
                patch.object(dr, "check_plan"),
                patch.object(dr, "check_design", return_value=design),
                patch.object(dr, "load_exceptions", return_value={"schemaVersion": 1, "decisions": [], "findings": [], "streetReceipts": []}),
                patch.object(sys, "argv", ["district_review.py", "plan", "--plan", str(plan_path), "--evidence", str(ev)]),
                contextlib.redirect_stdout(buf),
            ):
                dr.main()
            self.assertIn("ADVISORY: No verified representative-street receipt", buf.getvalue())

            # 7. wave action (1121-1130)
            rev = "a" * 40
            b_img = ev / "before.png"
            a_img = ev / "after.png"
            b_img.write_bytes(b"BEFORE")
            a_img.write_bytes(b"AFTER")
            dr.save(
                ev / "foundation.json",
                {
                    "wave": "foundation",
                    "verdict": "PASS",
                    "author": "alice",
                    "reviewer": "bob",
                    "revision": rev,
                    "views": [
                        {
                            "camera": "C1",
                            "observation": "ok",
                            "change": "fixed",
                            "before": "before.png",
                            "after": "after.png",
                            "beforeSha256": dr.sha(b_img),
                            "afterSha256": dr.sha(a_img),
                        }
                    ],
                },
            )
            with (
                patch.object(dr, "audit", return_value=mini_survey),
                patch.object(dr, "check_plan"),
                patch.object(dr, "load_exceptions", return_value={"schemaVersion": 1, "decisions": [], "findings": [], "streetReceipts": []}),
                patch.object(dr.subprocess, "run", return_value=subprocess.CompletedProcess([], 0)),
                patch.object(sys, "argv", ["district_review.py", "wave", "--wave", "foundation", "--plan", str(plan_path), "--evidence", str(ev)]),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                dr.main()

            # 8. run & packet actions via execute (1200-1201, 1237-1238)
            run_dir = ev / rev
            check = {
                "id": "CHK",
                "resolution": [64, 36],
                "steps": [
                    {"op": "set_camera_pose", "x": 0, "y": 0, "z": 200, "yaw": 0, "pitch": 0},
                    {"op": "capture_screenshot", "output": "CHK-a.png"},
                ],
            }
            dr.save(run_dir / "plan.json", plan)
            dr.save(run_dir / "design.json", design)
            dr.save(run_dir / "survey.json", mini_survey)
            dr.save(run_dir / "required.json", dr.inventory([check]))
            dr.save(run_dir / "scripts" / "CHK.json", check)
            _write_png(run_dir / "captures" / "CHK-a.png")
            dr.save(
                run_dir / "packaged.json",
                {
                    "commit": rev,
                    "buildManifestVerified": True,
                    "buildManifestSha256": "b" * 64,
                    "files": {"exe": "c" * 64},
                    "scripts": {"CHK": dr.sha(run_dir / "scripts" / "CHK.json")},
                },
            )
            fake_manifest = {
                "commit": rev,
                "pending": {},
                "proofs": {},
                "subjects": {"CHK-a.png": "C01"},
                "required": 1,
                "captured": {"CHK-a.png": dr.sha(run_dir / "captures" / "CHK-a.png")},
                "metadata": {},
                "errors": {},
            }
            with (
                patch.object(dr, "audit", return_value=mini_survey),
                patch.object(dr, "check_plan"),
                patch.object(dr, "load_exceptions", return_value={"schemaVersion": 1, "decisions": [], "findings": [], "streetReceipts": []}),
                patch.object(dr, "generate", side_effect=lambda *_a: iter([check])),
                patch.object(dr, "reconcile_changed_set", return_value=True),
                patch.object(dr.subprocess, "check_output", return_value=rev),
                patch.object(district_capture, "launch") as mock_launch,
                patch.object(dr, "record", return_value=dict(fake_manifest)),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                dr.execute(
                    argparse.Namespace(
                        action="run",
                        package=root / "pkg",
                        plan=plan_path,
                        evidence=ev,
                        no_exceptions=True,
                    )
                )
                mock_launch.assert_called_once()

                dr.execute(
                    argparse.Namespace(
                        action="packet",
                        package=None,
                        plan=plan_path,
                        evidence=ev,
                        no_exceptions=True,
                    )
                )
                self.assertTrue((run_dir / "private-key.json").is_file())

            # 9. main() catches ValueError and exits 1 with DISTRICT BLOCKED (1323-1333)
            err_buf = io.StringIO()
            with (
                patch.object(dr, "execute", side_effect=ValueError("bad input")),
                patch.object(sys, "argv", ["district_review.py", "exceptions"]),
                contextlib.redirect_stderr(err_buf),
                self.assertRaises(SystemExit) as cm,
            ):
                dr.main()
            self.assertEqual(cm.exception.code, 1)
            self.assertIn("DISTRICT BLOCKED - bad input", err_buf.getvalue())


if __name__ == "__main__":
    unittest.main()
