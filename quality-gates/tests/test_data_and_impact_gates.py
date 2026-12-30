"""Unit and real-repository tests for data_integrity_gate (DI-1, DI-3) and test_impact_gate (TI-1..TI-2)."""

from __future__ import annotations

import hashlib
import io
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock
import zlib
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

QG_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[2]
if str(QG_ROOT) not in sys.path:
    sys.path.insert(0, str(QG_ROOT))

from gates.common import EXIT_BLOCKED, EXIT_FAIL, EXIT_PASS
from gates import test_impact_gate
from gates.data_integrity_gate import main as di_main
from gates.data_integrity_gate import run_data_integrity_gate
from gates.test_impact_gate import main as ti_main
from gates.test_impact_gate import run_test_impact_gate, select_impacted_targets


# ---------------------------------------------------------------------------
# Binary fixture builders (stdlib-only)
# ---------------------------------------------------------------------------

def _png_chunk(ctype: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)


def _make_png(
    width: int = 64,
    height: int = 64,
    text_chunks: Optional[List[Tuple[bytes, bytes]]] = None,
) -> bytes:
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    # 1x1-safe minimal IDAT (we only inspect headers & metadata chunks in DI-3)
    idat = zlib.compress(b"\x00" + b"\x00" * 4)
    parts = [b"\x89PNG\r\n\x1a\n", _png_chunk(b"IHDR", ihdr)]
    for ctype, payload in text_chunks or []:
        parts.append(_png_chunk(ctype, payload))
    parts.append(_png_chunk(b"IDAT", idat))
    parts.append(_png_chunk(b"IEND", b""))
    return b"".join(parts)


def _make_valid_binary_fbx() -> bytes:
    return b"Kaydara FBX Binary  \x00\x1a\x00" + struct.pack("<I", 7400) + b"\x00" * 32


def _make_valid_font(magic: bytes = b"\x00\x01\x00\x00") -> bytes:
    return magic + struct.pack(">HHHH", 0, 0, 0, 0) + b"\x00" * 16


# ---------------------------------------------------------------------------
# Shuangjin Schema-3 synthetic fixture builder
# ---------------------------------------------------------------------------

def _write_shuangjin_fixture(
    repo: Path,
    lots_rows: Optional[List[Dict[str, Any]]] = None,
    spaces_rows: Optional[List[Dict[str, Any]]] = None,
    links_rows: Optional[List[Dict[str, Any]]] = None,
    doors_rows: Optional[List[Dict[str, Any]]] = None,
    schema_version: int = 3,
    revision: int = 20261221,
) -> Path:
    data_dir = repo / "Content" / "Data"
    data_dir.mkdir(parents=True, exist_ok=True)

    lots = lots_rows if lots_rows is not None else [
        {"id": "BLD_D1_001", "kind": "Modular", "streetLinkId": "LNK_D1_Main"},
        {"id": "BLD_D1_002", "kind": "Modular", "streetLinkId": "LNK_D1_Main"},
    ]
    spaces = spaces_rows if spaces_rows is not None else [
        {"id": "BLD_D1_001_Sp_01", "buildingId": "BLD_D1_001"},
        {"id": "BLD_D1_001_Sp_02", "buildingId": "BLD_D1_001"},
        {"id": "BLD_D1_002_Sp_01", "buildingId": "BLD_D1_002"},
    ]
    links = links_rows if links_rows is not None else [
        {"id": "LNK_D1_Main", "kind": "street", "ownerId": "D1", "from": "PUB_A", "to": "PUB_B"},
        {"id": "LNK_Air_BLD_D1_001", "kind": "air", "ownerId": "BLD_D1_001", "from": "BLD_D1_001_Sp_02", "to": "AIR_D1_Overhead"},
        {"id": "LNK_Air_BLD_D1_002", "kind": "air", "ownerId": "BLD_D1_002", "from": "BLD_D1_002_Sp_01", "to": "AIR_D1_Overhead"},
        {"id": "LNK_D1_OverheadToHome", "kind": "air", "ownerId": "D1", "from": "AIR_D1_Overhead", "to": "AIR_Home_Pose"},
    ]
    doors = doors_rows if doors_rows is not None else [
        {"doorId": "BLD_D1_001_Entry", "buildingId": "BLD_D1_001", "from": "PUB_Street", "to": "BLD_D1_001_Sp_01"},
        {"doorId": "BLD_D1_001_Upper", "buildingId": "BLD_D1_001", "from": "BLD_D1_001_Sp_01", "to": "BLD_D1_001_Sp_02"},
    ]

    b_parts: List[Dict[str, Any]] = []
    d_parts: List[Dict[str, Any]] = []

    def _emit_page(kind: str, rows: List[Dict[str, Any]], target_parts: List[Dict[str, Any]]) -> None:
        fname = f"SJ_{kind}_D1_01.json"
        payload = {
            "schemaVersion": schema_version,
            "revision": revision,
            "kind": kind,
            "district": 1,
            "page": 1,
            "rows": rows,
        }
        raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        (data_dir / fname).write_bytes(raw)
        target_parts.append(
            {
                "kind": kind,
                "district": 1,
                "page": 1,
                "count": len(rows),
                "sha256": hashlib.sha256(raw).hexdigest(),
            }
        )

    _emit_page("Lots", lots, b_parts)
    _emit_page("Spaces", spaces, b_parts)
    _emit_page("Links", links, b_parts)
    _emit_page("Doors", doors, d_parts)

    (data_dir / "ShuangjinBuildings.json").write_text(
        json.dumps({"schemaVersion": schema_version, "revision": revision, "parts": b_parts}),
        encoding="utf-8",
    )
    (data_dir / "ShuangjinDoors.json").write_text(
        json.dumps({"schemaVersion": schema_version, "revision": revision, "doorCount": len(doors), "parts": d_parts}),
        encoding="utf-8",
    )
    return data_dir


def _write_playtest_fixture(repo: Path) -> Tuple[Path, Path]:
    routes_dir = repo / "tests" / "playtest" / "routes"
    scripts_dir = repo / "tests" / "playtest" / "scripts"
    routes_dir.mkdir(parents=True, exist_ok=True)
    scripts_dir.mkdir(parents=True, exist_ok=True)

    page_bytes = json.dumps({"schemaVersion": 1, "district": 1, "stops": [{"id": "S1"}]}).encode("utf-8")
    (routes_dir / "routes_D1.json").write_bytes(page_bytes)
    index_obj = {
        "schemaVersion": 1,
        "pages": [
            {
                "file": "routes_D1.json",
                "kind": "DistrictRoutes",
                "bytes": len(page_bytes),
                "sha256": hashlib.sha256(page_bytes).hexdigest(),
            }
        ],
    }
    (routes_dir / "routes_index.json").write_text(json.dumps(index_obj, indent=2), encoding="utf-8")

    pt_obj = {
        "schemaVersion": 1,
        "id": "PT-01",
        "kind": "Capture",
        "steps": [{"op": "wait_frames", "frames": 10}, {"op": "quit_app"}],
    }
    (scripts_dir / "PT-01.json").write_text(json.dumps(pt_obj, indent=2), encoding="utf-8")
    return routes_dir, scripts_dir


# ---------------------------------------------------------------------------
# DI-1 Tests
# ---------------------------------------------------------------------------

class DataIntegrityDI1Tests(unittest.TestCase):
    def test_valid_shuangjin_fixture_passes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            _write_shuangjin_fixture(repo)
            rep = run_data_integrity_gate(repo)
            self.assertEqual(rep.decision, "PASS", rep.to_markdown())
            self.assertEqual(rep.exit_code, EXIT_PASS)
            di1 = next(c for c in rep.checks if c.check_id == "DI-1")
            self.assertEqual(di1.status, "PASS")

    def test_tampered_sha256_fails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            data_dir = _write_shuangjin_fixture(repo)
            # Append trailing space to alter SHA-256 without changing JSON content
            p = data_dir / "SJ_Lots_D1_01.json"
            p.write_bytes(p.read_bytes() + b" ")
            rep = run_data_integrity_gate(repo)
            self.assertEqual(rep.decision, "FAIL")
            self.assertTrue(any("SHA-256 mismatch" in f.message for f in rep.findings))

    def test_row_count_mismatch_fails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            data_dir = _write_shuangjin_fixture(repo)
            b_path = data_dir / "ShuangjinBuildings.json"
            b_obj = json.loads(b_path.read_text(encoding="utf-8"))
            b_obj["parts"][0]["count"] += 1
            b_path.write_text(json.dumps(b_obj), encoding="utf-8")
            rep = run_data_integrity_gate(repo)
            self.assertEqual(rep.decision, "FAIL")
            self.assertTrue(any("Row count mismatch" in f.message for f in rep.findings))

    def test_orphan_page_detected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            data_dir = _write_shuangjin_fixture(repo)
            (data_dir / "SJ_Stale_D9_01.json").write_text(
                json.dumps({"schemaVersion": 3, "revision": 20261221, "rows": []}),
                encoding="utf-8",
            )
            rep = run_data_integrity_gate(repo)
            self.assertEqual(rep.decision, "FAIL")
            self.assertTrue(any("orphan" in f.message.lower() for f in rep.findings))

    def test_orphan_page_matches_platform_fnmatch_case_semantics(self) -> None:
        import fnmatch

        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            data_dir = _write_shuangjin_fixture(repo)
            (data_dir / "sj_orphan.json").write_text(
                json.dumps({"schemaVersion": 3, "revision": 20261221, "rows": []}),
                encoding="utf-8",
            )
            rep = run_data_integrity_gate(repo)
            expected_match = fnmatch.fnmatch("sj_orphan.json", "SJ_*.json")
            if expected_match:
                self.assertEqual(rep.decision, "FAIL", rep.to_markdown())
                self.assertTrue(any("sj_orphan.json" in f.message for f in rep.findings))
            else:
                self.assertEqual(rep.decision, "PASS", rep.to_markdown())

    def test_duplicate_entity_ids_fail(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            _write_shuangjin_fixture(
                repo,
                doors_rows=[
                    {"doorId": "DUP_DOOR", "buildingId": "BLD_D1_001", "from": "PUB_Street", "to": "BLD_D1_001_Sp_01"},
                    {"doorId": "DUP_DOOR", "buildingId": "BLD_D1_001", "from": "BLD_D1_001_Sp_01", "to": "BLD_D1_001_Sp_02"},
                ],
            )
            rep = run_data_integrity_gate(repo)
            self.assertEqual(rep.decision, "FAIL")
            self.assertTrue(any("Duplicate `Doors` entity ID `DUP_DOOR`" in f.message for f in rep.findings))

    def test_self_linked_door_and_bad_door_endpoints_fail(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            _write_shuangjin_fixture(
                repo,
                doors_rows=[
                    {"doorId": "D_SELF", "buildingId": "BLD_D1_001", "from": "BLD_D1_001_Sp_01", "to": "BLD_D1_001_Sp_01"},
                    {"doorId": "D_WRONG_TO", "buildingId": "BLD_D1_001", "from": "PUB_Street", "to": "BLD_D1_002_Sp_01"},
                    {"doorId": "D_NO_LOT", "buildingId": "BLD_MISSING", "from": "PUB_Street", "to": "BLD_D1_001_Sp_01"},
                ],
            )
            rep = run_data_integrity_gate(repo)
            self.assertEqual(rep.decision, "FAIL")
            msgs = "\n".join(f.message for f in rep.findings)
            self.assertIn("Self-linked door `D_SELF`", msgs)
            self.assertIn("D_WRONG_TO", msgs)
            self.assertIn("D_NO_LOT", msgs)

    def test_bad_air_return_owner_and_missing_street_link_fail(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            _write_shuangjin_fixture(
                repo,
                lots_rows=[
                    {"id": "BLD_D1_001", "kind": "Modular", "streetLinkId": "LNK_NONEXISTENT"},
                    {"id": "BLD_D1_002", "kind": "Modular", "streetLinkId": "LNK_D1_Main"},
                ],
                links_rows=[
                    {"id": "LNK_D1_Main", "kind": "street", "ownerId": "D1", "from": "PUB_A", "to": "PUB_B"},
                    # Air return for BLD_D1_001 erroneously starts in a room owned by BLD_D1_002!
                    {"id": "LNK_Air_BLD_D1_001", "kind": "air", "ownerId": "BLD_D1_001", "from": "BLD_D1_002_Sp_01", "to": "AIR_D1_Overhead"},
                ],
            )
            rep = run_data_integrity_gate(repo)
            self.assertEqual(rep.decision, "FAIL")
            msgs = "\n".join(f.message for f in rep.findings)
            self.assertIn("streetLinkId", msgs)
            self.assertIn("LNK_Air_BLD_D1_001", msgs)

    def test_oversized_and_nan_json_and_bool_schema_version_fail(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            data_dir = repo / "Content" / "Data"
            data_dir.mkdir(parents=True, exist_ok=True)
            (data_dir / "TooBig.json").write_text(
                json.dumps({"schemaVersion": 1, "pad": "x" * 70000}),
                encoding="utf-8",
            )
            (data_dir / "HasNaN.json").write_text('{"schemaVersion": 1, "val": NaN}', encoding="utf-8")
            (data_dir / "BoolVer.json").write_text('{"schemaVersion": true}', encoding="utf-8")
            rep = run_data_integrity_gate(repo)
            self.assertEqual(rep.decision, "FAIL")
            msgs = "\n".join(f.message for f in rep.findings)
            self.assertIn("exceeds 65536 bytes", msgs)
            self.assertIn("Non-finite JSON constant", msgs)
            self.assertIn("integer `schemaVersion`", msgs)

    def test_waiver_and_ctx_cache_support(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            data_dir = repo / "Content" / "Data"
            data_dir.mkdir(parents=True, exist_ok=True)
            (data_dir / "Bad.json").write_text('{"schemaVersion": 1, "x": Infinity}', encoding="utf-8")
            docs_dir = repo / "docs"
            docs_dir.mkdir(parents=True, exist_ok=True)
            (docs_dir / "decisions.md").write_text("DEC-999: WAIVED: DI-F-001 temporary fixture.\n", encoding="utf-8")

            class _FakeCtx:
                is_git_repo = True
                waivers = {"DI-F-001": "decisions.md:1"}

                @staticmethod
                def rev_parse(ref: str) -> str:
                    return "deadbeef"

                @staticmethod
                def changed_files(base: str, head: str) -> List[str]:
                    return ["Content/Data/Bad.json"]

                @staticmethod
                def deleted_files(base: str, head: str) -> List[str]:
                    return []

            rep = run_data_integrity_gate(repo, base="a", head="b", ctx=_FakeCtx())
            self.assertEqual(rep.decision, "PASS")
            self.assertEqual(len(rep.findings), 1)
            self.assertTrue(rep.findings[0].waived)

    def test_real_repo_content_data_passes(self) -> None:
        rep = run_data_integrity_gate(REPO_ROOT, paths=["Content/Data"])
        self.assertEqual(rep.decision, "PASS", rep.to_markdown())
        di1 = next(c for c in rep.checks if c.check_id == "DI-1")
        self.assertEqual(di1.status, "PASS")

    def test_shuangjin_manifest_kind_path_traversal_rejected_without_reading_outside(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            data_dir = _write_shuangjin_fixture(repo)
            outside = repo / "Content" / "x_D1_01.json"
            outside_bytes = json.dumps({"schemaVersion": 3, "revision": 20261221, "rows": []}).encode("utf-8")
            outside.write_bytes(outside_bytes)

            b_path = data_dir / "ShuangjinBuildings.json"
            b_obj = json.loads(b_path.read_text(encoding="utf-8"))
            b_obj["parts"].append(
                {
                    "kind": "../x",
                    "district": 1,
                    "page": 1,
                    "count": 0,
                    "sha256": hashlib.sha256(outside_bytes).hexdigest(),
                }
            )
            b_path.write_text(json.dumps(b_obj), encoding="utf-8")

            read_paths: List[Path] = []

            class _SpyCtx:
                @staticmethod
                def read_bytes(fp: Path) -> bytes:
                    read_paths.append(fp.resolve())
                    return fp.read_bytes()

            rep = run_data_integrity_gate(repo, ctx=_SpyCtx())
            self.assertEqual(rep.decision, "FAIL")
            self.assertTrue(
                any(f.check_id == "DI-1" and f.severity == "HIGH" and "invalid `kind`" in f.message for f in rep.findings),
                rep.to_markdown(),
            )
            data_dir_resolved = data_dir.resolve()
            for rp in read_paths:
                self.assertTrue(
                    rp.is_relative_to(data_dir_resolved),
                    f"Gate unexpectedly read file outside Content/Data: {rp}",
                )


# ---------------------------------------------------------------------------
# DI-2 Retirement Tests (DEC-171)
# ---------------------------------------------------------------------------

class DataIntegrityDI2RetiredTests(unittest.TestCase):
    def test_playtest_routes_and_scripts_are_ignored_after_dec171_retirement(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            routes_dir, scripts_dir = _write_playtest_fixture(repo)
            # Tamper with route index and script to prove DI-2 is no longer enforced.
            p = routes_dir / "routes_D1.json"
            p.write_bytes(p.read_bytes() + b"  ")
            (scripts_dir / "PT-02.json").write_text(
                json.dumps({"schemaVersion": 1, "id": "PT-99", "kind": "Capture", "steps": [{"no_op": 1}]}),
                encoding="utf-8",
            )
            rep = run_data_integrity_gate(repo, paths=["tests/playtest/routes", "tests/playtest/scripts"])
            self.assertEqual(rep.decision, "PASS", rep.to_markdown())
            self.assertNotIn("DI-2", {c.check_id for c in rep.checks})
            self.assertEqual(rep.findings, [])


# ---------------------------------------------------------------------------
# DI-3 Tests
# ---------------------------------------------------------------------------

class DataIntegrityDI3Tests(unittest.TestCase):
    def test_valid_art_assets_and_exempt_textures_pass(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            (repo / "Staging" / "Textures").mkdir(parents=True)
            (repo / "Staging" / "UI").mkdir(parents=True)
            (repo / "Staging" / "Terrain").mkdir(parents=True)
            (repo / "Staging" / "Meshes").mkdir(parents=True)
            (repo / "ArtSource" / "Fonts").mkdir(parents=True)

            (repo / "Staging" / "Textures" / "T_Stone_D.png").write_bytes(_make_png(512, 512))
            (repo / "Staging" / "UI" / "T_UI_HudBarFrame.png").write_bytes(_make_png(512, 96))
            (repo / "Staging" / "Terrain" / "T_Shuangjin_H16.png").write_bytes(_make_png(1009, 1009))
            (repo / "Staging" / "Terrain" / "T_HomeValley_Mask_Rock.png").write_bytes(_make_png(2521, 2521))
            (repo / "Staging" / "Meshes" / "SM_Lantern_01.fbx").write_bytes(_make_valid_binary_fbx())
            (repo / "ArtSource" / "Fonts" / "Body.ttf").write_bytes(_make_valid_font(b"\x00\x01\x00\x00"))
            (repo / "ArtSource" / "Fonts" / "Display.otf").write_bytes(_make_valid_font(b"OTTO"))

            rep = run_data_integrity_gate(repo, paths=["Staging", "ArtSource"])
            self.assertEqual(rep.decision, "PASS", rep.to_markdown())
            self.assertEqual(len(rep.findings), 0, rep.to_markdown())

    def test_non_pot_material_texture_emits_medium_warning_only(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            tex = repo / "Staging" / "Textures" / "T_Plaster_D.png"
            tex.parent.mkdir(parents=True)
            tex.write_bytes(_make_png(300, 200))
            rep = run_data_integrity_gate(repo, paths=["Staging/Textures/T_Plaster_D.png"])
            self.assertEqual(rep.decision, "PASS")
            self.assertEqual(len(rep.findings), 1)
            self.assertEqual(rep.findings[0].severity, "MEDIUM")

    def test_watermarked_and_oversized_png_fail(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            art = repo / "ArtSource" / "Textures"
            art.mkdir(parents=True)
            (art / "T_BadWM_text.png").write_bytes(
                _make_png(64, 64, text_chunks=[(b"tEXt", b"Software\x00Shutterstock Preview")])
            )
            (art / "T_BadWM_ztxt.png").write_bytes(
                _make_png(64, 64, text_chunks=[(b"zTXt", b"Comment\x00\x00" + zlib.compress(b"Adobe Stock sample"))])
            )
            (art / "T_Huge.png").write_bytes(_make_png(9000, 64))

            rep = run_data_integrity_gate(repo, paths=["ArtSource"])
            self.assertEqual(rep.decision, "FAIL")
            msgs = "\n".join(f.message for f in rep.findings)
            self.assertIn("Shutterstock", msgs)
            self.assertIn("Adobe Stock", msgs)
            self.assertIn("exceed maximum 8192px", msgs)

    def test_ascii_corrupt_fbx_and_bad_prefix_and_corrupt_font_fail(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            meshes = repo / "Staging" / "Meshes"
            fonts = repo / "ArtSource" / "Fonts"
            meshes.mkdir(parents=True)
            fonts.mkdir(parents=True)

            (meshes / "SM_Ascii.fbx").write_text("; FBX 7.4.0 project file\nFBXHeaderExtension: {}\n", encoding="utf-8")
            (meshes / "SM_Corrupt.fbx").write_bytes(b"NOT_AN_FBX_FILE_AT_ALL")
            (meshes / "CrateNoPrefix.fbx").write_bytes(_make_valid_binary_fbx())
            (fonts / "Broken.ttf").write_bytes(b"BAD!fontdata0000")

            rep = run_data_integrity_gate(repo, paths=["Staging", "ArtSource"])
            self.assertEqual(rep.decision, "FAIL")
            msgs = "\n".join(f.message for f in rep.findings)
            self.assertIn("ASCII FBX", msgs)
            self.assertIn("Invalid or corrupt FBX header", msgs)
            self.assertIn("lacks standard UE prefix", msgs)
            self.assertIn("Invalid or corrupt TTF/OTF font header", msgs)

    def test_unhydrated_lfs_pointers_pass_binary_check_while_prefix_still_enforced(self) -> None:
        pointer = (
            "version https://git-lfs.github.com/spec/v1\n"
            "oid sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef\n"
            "size 123456\n"
        )
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            tex = repo / "ArtSource" / "Textures" / "T_Wood_D.png"
            good_mesh = repo / "Staging" / "Meshes" / "SM_Crate_01.fbx"
            bad_mesh = repo / "Staging" / "Meshes" / "BadPrefix.fbx"
            tex.parent.mkdir(parents=True)
            good_mesh.parent.mkdir(parents=True)
            tex.write_text(pointer, encoding="utf-8")
            good_mesh.write_text(pointer, encoding="utf-8")
            bad_mesh.write_text(pointer, encoding="utf-8")

            rep_ok = run_data_integrity_gate(repo, paths=["ArtSource/Textures/T_Wood_D.png", "Staging/Meshes/SM_Crate_01.fbx"])
            self.assertEqual(rep_ok.decision, "PASS", rep_ok.to_markdown())
            self.assertTrue(any("unhydrated Git LFS pointer" in n for n in rep_ok.notes))

            rep_bad = run_data_integrity_gate(repo, paths=["Staging/Meshes/BadPrefix.fbx"])
            self.assertEqual(rep_bad.decision, "FAIL")
            self.assertIn("lacks standard UE prefix", rep_bad.findings[0].message)

    def test_full_repo_mode_skips_bulk_art_scan(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            bad_mesh = repo / "Staging" / "Meshes" / "Bad.fbx"
            bad_mesh.parent.mkdir(parents=True)
            bad_mesh.write_bytes(b"corrupt")
            rep = run_data_integrity_gate(repo)
            self.assertEqual(rep.decision, "PASS")
            di3 = next(c for c in rep.checks if c.check_id == "DI-3")
            self.assertEqual(di3.status, "SKIP")

    def test_cli_json_output_and_blocked_half_diff(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = di_main(["--repo", td, "--base", "HEAD", "--format", "json"])
            self.assertEqual(rc, EXIT_BLOCKED)
            payload = json.loads(buf.getvalue())
            self.assertEqual(payload["decision"], "BLOCKED")

    def test_oversized_png_ztxt_stream_caps_decompression_safely(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            art = repo / "ArtSource" / "Textures"
            art.mkdir(parents=True)

            # 8 MiB highly-compressible payload + sentinel past the 1 MiB cap:
            # verifies decompression caps at 1_048_576 bytes instead of inflating the full stream.
            bomb_payload = (b"A" * 2_000_000) + b"Shutterstock" + (b"B" * 6_000_000)
            compressed_bomb = zlib.compress(bomb_payload, level=9)
            (art / "T_Bomb.png").write_bytes(
                _make_png(64, 64, text_chunks=[(b"zTXt", b"Comment\x00\x00" + compressed_bomb)])
            )
            # Corrupt zTXt payload should also be handled cleanly without crashing.
            (art / "T_CorruptZtxt.png").write_bytes(
                _make_png(64, 64, text_chunks=[(b"zTXt", b"Comment\x00\x00not-valid-zlib")])
            )

            rep = run_data_integrity_gate(repo, paths=["ArtSource"])
            self.assertEqual(rep.decision, "PASS", rep.to_markdown())
            self.assertEqual(rep.findings, [])

            # Watermark inside the first 1 MiB of an oversized stream is still detected.
            early_wm_payload = b"Source Adobe Stock" + (b"Z" * 2_000_000)
            (art / "T_BombEarlyWM.png").write_bytes(
                _make_png(64, 64, text_chunks=[(b"zTXt", b"Comment\x00\x00" + zlib.compress(early_wm_payload, level=9))])
            )
            rep_wm = run_data_integrity_gate(repo, paths=["ArtSource/Textures/T_BombEarlyWM.png"])
            self.assertEqual(rep_wm.decision, "FAIL")
            self.assertTrue(any("Adobe Stock" in f.message for f in rep_wm.findings))


# ---------------------------------------------------------------------------
# TI-1 & TI-2 Tests
# ---------------------------------------------------------------------------

VERIFICATION_SCRIPTS = ".agents/skills/verification-pipeline/scripts"


class TestImpactGateTests(unittest.TestCase):
    _git_tpl_tmp: tempfile.TemporaryDirectory[str]
    _empty_git_dir: Path

    @classmethod
    def setUpClass(cls) -> None:
        cls._git_tpl_tmp = tempfile.TemporaryDirectory()
        tpl_repo = Path(cls._git_tpl_tmp.name) / "tpl"
        tpl_repo.mkdir()
        subprocess.run(["git", "init", "-q", str(tpl_repo)], check=True, capture_output=True)
        cfg_path = tpl_repo / ".git" / "config"
        cfg_path.write_text(
            cfg_path.read_text(encoding="utf-8")
            + "\n[user]\n\tname = Test User\n\temail = test@example.com\n"
            + "[core]\n\tautocrlf = false\n[gc]\n\tauto = 0\n[commit]\n\tgpgsign = false\n",
            encoding="utf-8",
            newline="\n",
        )
        cls._empty_git_dir = tpl_repo / ".git"

    @classmethod
    def tearDownClass(cls) -> None:
        cls._git_tpl_tmp.cleanup()

    def _init_fast_git(self, repo: Path) -> None:
        shutil.copytree(self._empty_git_dir, repo / ".git")

    def test_docs_only_skips_in_fast_path(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            doc = repo / "docs" / "notes.md"
            doc.parent.mkdir(parents=True)
            doc.write_text("# Notes\n", encoding="utf-8")

            with mock.patch("gates.test_impact_gate.subprocess.run") as sub_mock:
                rep = run_test_impact_gate(repo, paths=["docs/notes.md"])

            self.assertEqual(rep.decision, "PASS")
            self.assertEqual(rep.checks[0].check_id, "TI-1")
            self.assertEqual(rep.checks[0].status, "SKIP")
            sub_mock.assert_not_called()

    def test_routing_rules_on_real_repo_dry_run(self) -> None:
        agents_targets = select_impacted_targets(REPO_ROOT, [".agents/skills/release-pipeline/SKILL.md"], exclude_active=False)
        self.assertEqual(
            agents_targets,
            [
                ".agents/skills/release-pipeline/scripts/test_release_pipeline_cov.py",
                ".agents/skills/release-pipeline/scripts/test_release_pipeline_flow.py",
                ".agents/skills/release-pipeline/scripts/test_release_pipeline_gates.py",
                ".agents/skills/release-pipeline/scripts/test_release_pipeline_release.py",
                ".agents/skills/release-pipeline/scripts/test_release_pipeline_remediation.py",
                ".agents/skills/release-pipeline/scripts/test_release_pipeline_state.py",
                ".agents/skills/workflow/scripts/test_workflow_config.py",
                ".agents/skills/workflow/scripts/test_workflow_config_cov.py",
            ],
        )

        self.assertEqual(
            select_impacted_targets(REPO_ROOT, ["tests/pipeline_git_fixture.py"], exclude_active=False),
            [
                ".agents/skills/release-pipeline/scripts/test_release_pipeline_flow.py",
                ".agents/skills/release-pipeline/scripts/test_release_pipeline_gates.py",
                ".agents/skills/release-pipeline/scripts/test_release_pipeline_release.py",
                ".agents/skills/release-pipeline/scripts/test_release_pipeline_remediation.py",
                *(p.relative_to(REPO_ROOT).as_posix() for p in sorted((REPO_ROOT / VERIFICATION_SCRIPTS).glob("test_*.py"))),
                "tests/test_pipeline_git_fixture.py",
            ],
        )

        city_targets = select_impacted_targets(REPO_ROOT, ["Content/Data/SJ_Lots_D1_01.json"], exclude_active=False)
        self.assertEqual(
            city_targets,
            [
                "tools/city/test_district_design.py",
                "tools/city/test_district_review.py",
                "tools/city/test_shuangjin_growth.py",
            ],
        )

        qg_targets = select_impacted_targets(REPO_ROOT, ["quality-gates/gates/common.py"], exclude_active=False)
        self.assertIn("quality-gates/tests/test_gates.py", qg_targets)
        self.assertIn("quality-gates/tests/test_data_and_impact_gates.py", qg_targets)

        docs_targets = select_impacted_targets(REPO_ROOT, ["README.md", "Source/MurimCore/Foo.cpp"], exclude_active=False)
        self.assertEqual(docs_targets, [])

        playtest_targets = select_impacted_targets(
            REPO_ROOT,
            [
                "tests/playtest/run_playtests.py",
                "tests/playtest/evidence/validators.py",
                "tests/playtest/evidence/test_evidence.py",
            ],
            exclude_active=False,
        )
        self.assertEqual(playtest_targets, [])

        with mock.patch.dict(os.environ, {"TWOM_TI_ACTIVE_TARGETS": ""}, clear=False):
            rep = run_test_impact_gate(REPO_ROOT, paths=[".agents/skills/workflow/SKILL.md"], dry_run=True)
        self.assertEqual(rep.decision, "PASS")
        self.assertEqual(rep.checks[0].status, "PASS")
        self.assertEqual(rep.checks[1].status, "SKIP")
        self.assertIn("test_workflow_config.py", rep.checks[0].evidence)

    def test_test_impact_gate_self_edit_excludes_gate_module(self) -> None:
        for variant in (
            "quality-gates/gates/test_impact_gate.py",
            "./quality-gates/gates/test_impact_gate.py",
            "quality-gates\\gates\\test_impact_gate.py",
        ):
            targets = select_impacted_targets(REPO_ROOT, [variant], exclude_active=False)
            self.assertNotIn("quality-gates/gates/test_impact_gate.py", targets)
            self.assertEqual(
                targets,
                [
                    "quality-gates/tests/test_cov_hygiene_data_gates.py",
                    "quality-gates/tests/test_data_and_impact_gates.py",
                    "quality-gates/tests/test_runner_engine.py",
                ],
            )

    def test_fine_grained_quality_gates_impact_rules(self) -> None:
        # Individual gate edits route narrowly without pulling in unrelated 10s+ suites.
        self.assertEqual(
            select_impacted_targets(REPO_ROOT, ["quality-gates/gates/repo_hygiene_gate.py"], exclude_active=False),
            [
                "quality-gates/tests/test_cov_hygiene_data_gates.py",
                "quality-gates/tests/test_repo_and_config_gates.py",
                "quality-gates/tests/test_runner_engine.py",
            ],
        )
        self.assertEqual(
            select_impacted_targets(REPO_ROOT, ["quality-gates/gates/config_integrity_gate.py"], exclude_active=False),
            [
                "quality-gates/tests/test_cov_hygiene_data_gates.py",
                "quality-gates/tests/test_repo_and_config_gates.py",
                "quality-gates/tests/test_runner_engine.py",
            ],
        )
        self.assertEqual(
            select_impacted_targets(REPO_ROOT, ["quality-gates/gates/data_integrity_gate.py"], exclude_active=False),
            [
                "quality-gates/tests/test_cov_hygiene_data_gates.py",
                "quality-gates/tests/test_data_and_impact_gates.py",
                "quality-gates/tests/test_runner_engine.py",
            ],
        )
        self.assertEqual(
            select_impacted_targets(REPO_ROOT, ["quality-gates/gates/ue5_cpp_safety_gate.py"], exclude_active=False),
            [
                "quality-gates/tests/test_cov_static_gates.py",
                "quality-gates/tests/test_runner_engine.py",
                "quality-gates/tests/test_static_analysis_gates.py",
            ],
        )
        self.assertEqual(
            select_impacted_targets(REPO_ROOT, ["quality-gates/gates/python_quality_gate.py"], exclude_active=False),
            [
                "quality-gates/tests/test_cov_static_gates.py",
                "quality-gates/tests/test_runner_engine.py",
                "quality-gates/tests/test_static_analysis_gates.py",
            ],
        )
        self.assertEqual(
            select_impacted_targets(REPO_ROOT, ["quality-gates/gates/art_quality_gate.py"], exclude_active=False),
            [
                "quality-gates/tests/test_cov_specs_art_gates.py",
                "quality-gates/tests/test_gates.py",
            ],
        )
        self.assertIn(
            "quality-gates/tests/test_sj022_gates.py",
            select_impacted_targets(
                REPO_ROOT, ["quality-gates/gates/art_quality_gate.py"], exclude_active=False, tier="nightly"
            ),
        )
        self.assertEqual(
            select_impacted_targets(REPO_ROOT, ["quality-gates/gates/security_privacy_gate.py"], exclude_active=False),
            [
                "quality-gates/tests/test_cov_static_gates.py",
                "quality-gates/tests/test_gates.py",
                "quality-gates/tests/test_runner_engine.py",
            ],
        )
        self.assertEqual(
            select_impacted_targets(REPO_ROOT, ["quality-gates/gates/correctness_maintainability_gate.py"], exclude_active=False),
            [
                "quality-gates/tests/test_cov_hygiene_data_gates.py",
                "quality-gates/tests/test_gates.py",
                "quality-gates/tests/test_runner_engine.py",
            ],
        )
        self.assertEqual(
            select_impacted_targets(REPO_ROOT, ["quality-gates/gates/code_quality_gate.py"], exclude_active=False),
            [
                "quality-gates/tests/test_cov_static_gates.py",
                "quality-gates/tests/test_gates.py",
                "quality-gates/tests/test_runner_engine.py",
            ],
        )

        # Core shared engine edits run all PR-eligible quality-gates/tests/test_*.py suites (excluding heavy Nightly-only suites)
        for core_path in (
            "quality-gates/run_gates.py",
            "quality-gates/gates/common.py",
            "quality-gates/gates/scan_context.py",
            "quality-gates/gates/cache.py",
        ):
            core_targets = select_impacted_targets(REPO_ROOT, [core_path], exclude_active=False)
            self.assertIn("quality-gates/tests/test_gates.py", core_targets, core_path)
            self.assertNotIn("quality-gates/tests/test_sj022_gates.py", core_targets, core_path)
            self.assertIn("quality-gates/tests/test_runner_engine.py", core_targets, core_path)
            self.assertIn(".agents/skills/release-pipeline/scripts/test_release_pipeline_gates.py", core_targets, core_path)
            nightly_core = select_impacted_targets(REPO_ROOT, [core_path], exclude_active=False, tier="nightly")
            self.assertIn("quality-gates/tests/test_sj022_gates.py", nightly_core, core_path)

        # A C++ test that moves or changes its name must recheck the nightly C++ filters, which name tests by group
        scope_suite = ".agents/skills/verification-pipeline/scripts/test_verification_scope.py"
        cpp_test = "Source/MurimGameTests/Private/Tests/Runtime/MurimHeroSessionRuntimeTests.cpp"
        self.assertEqual(
            select_impacted_targets(REPO_ROOT, [cpp_test], exclude_active=False, tier="nightly"), [scope_suite]
        )

        # Edits to the PR gates workflow run every release pipeline suite
        wf_targets = select_impacted_targets(
            REPO_ROOT, [".github/workflows/pr-quality-gates.yml"], exclude_active=False
        )
        self.assertEqual(
            wf_targets,
            [
                ".agents/skills/release-pipeline/scripts/test_release_pipeline_cov.py",
                ".agents/skills/release-pipeline/scripts/test_release_pipeline_flow.py",
                ".agents/skills/release-pipeline/scripts/test_release_pipeline_gates.py",
                ".agents/skills/release-pipeline/scripts/test_release_pipeline_release.py",
                ".agents/skills/release-pipeline/scripts/test_release_pipeline_remediation.py",
                ".agents/skills/release-pipeline/scripts/test_release_pipeline_state.py",
                ".agents/skills/workflow/scripts/test_workflow_config.py",
                ".agents/skills/workflow/scripts/test_workflow_config_cov.py",
            ],
        )

    def test_shuangjin_navigation_impact(self) -> None:
        for path in (
            "tools/shuangjin/navigation/bake.py",
            "tools/shuangjin/arch/landmarks/den.py",
            "Staging/Crossings/Placements/rooms_dressing_D1.json",
            "Staging/Crossings/Placements/dressing_D6.json",
            "Staging/Crossings/Manifest/Trade.json",
            "Staging/Crossings/Manifest/Street.json",
            "Staging/Crossings/Manifest/Furniture.json",
            "ArtSource/Shuangjin/Crossings/city.json",
            "Staging/Crossings/Placements/rooms_houses.json",
            "Staging/Crossings/Placements/doors_landmarks.json",
            "Content/Data/Crossings/SJ_Spaces_D5_01.json",
            "Content/Data/Residents.json",
            "Content/Data/Footpaths/000.json",
            "Content/Data/Population/Workplaces.json",
            "Content/Data/Population/Haunts.json",
        ):
            targets = select_impacted_targets(REPO_ROOT, [path], tier="pr", exclude_active=False)
            self.assertIn("tools/shuangjin/navigation/test_footpaths.py", targets, path)
        # Measuring the rendered steps and hanging sails requires the LFS meshes.
        suite = "tools/shuangjin/arch/landmarks/test_stairways.py"
        for path in (
            "Content/Data/Footpaths/000.json",
            "Staging/Crossings/Meshes/Landmarks/SM_BlackMarketDen_Fixtures.fbx",
            "Staging/Crossings/Meshes/Trade/SM_Sail_Hung.fbx",
            "Staging/Crossings/Meshes/Trade/SM_Net_Hung.fbx",
            "Staging/Crossings/Meshes/Furniture/SM_Hanging_Map.fbx",
            "Staging/Crossings/Placements/dressing_D4.json",
            "tools/shuangjin/navigation/dressing.py",
            "Staging/Crossings/Placements/rooms_dressing_D1.json",
        ):
            self.assertNotIn(suite, select_impacted_targets(REPO_ROOT, [path], tier="pr", exclude_active=False))
            self.assertIn(suite, select_impacted_targets(REPO_ROOT, [path], tier="nightly", exclude_active=False))

    def test_issues_pipeline_impact(self) -> None:
        expected = {
            f".agents/skills/issues-pipeline/scripts/test_issues_{part}.py"
            for part in ("pipeline", "trigger", "handoff")
        }
        for path in (
            ".github/workflows/issues-pipeline-trigger.yml", ".agents/orchestrator.json",
            ".agents/skills/issues-pipeline/DISPATCH.md", ".claude/skills/issues-pipeline/SKILL.md",
        ):
            self.assertTrue(expected.issubset(select_impacted_targets(REPO_ROOT, [path], exclude_active=False)), path)

    def test_verification_pipeline_impact(self) -> None:
        suites = [f"{VERIFICATION_SCRIPTS}/test_verification_{part}.py" for part in ("council", "pipeline", "playtest")]
        release = ".agents/skills/release-pipeline/scripts/test_release_pipeline_flow.py"
        workflow = ".agents/skills/workflow/scripts/test_workflow_config.py"
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            for name in (*suites, release, workflow, "tests/test_pipeline_git_fixture.py"):
                (repo / name).parent.mkdir(parents=True, exist_ok=True)
                (repo / name).write_text("import unittest\n", encoding="utf-8")
            for path, expected in {
                f"{VERIFICATION_SCRIPTS}/verification_council.py": [release, *suites, workflow],
                ".agents/skills/verification-pipeline/roles/art-auditor.md": [release, *suites, workflow],
                ".claude/skills/verification-pipeline/SKILL.md": [release, *suites, workflow],
                ".agents/orchestrator.json": [release, *suites, workflow],
                ".agents/skills/release-pipeline/scripts/release_pipeline_state.py": [release, *suites, workflow],
                "tests/pipeline_git_fixture.py": [release, *suites, "tests/test_pipeline_git_fixture.py"],
                "tools/shuangjin/engine/views.py": [workflow],
                # Elsewhere the older rules decide alone.
                ".agents/skills/release-pipeline/SKILL.md": [release, workflow],
                ".agents/skills/workflow/SKILL.md": [release, workflow],
                ".github/workflows/pr-quality-gates.yml": [release, workflow],
            }.items():
                with self.subTest(path=path):
                    self.assertEqual(select_impacted_targets(repo, [path], exclude_active=False), expected)

    def test_combined_agents_and_quality_gates_active_guard_preserves_dry_run(self) -> None:
        active_targets = os.pathsep.join(
            str((REPO_ROOT / rel).resolve())
            for rel in (
                ".agents/skills/release-pipeline/scripts/test_release_pipeline_state.py",
                ".agents/skills/release-pipeline/scripts/test_release_pipeline_release.py",
                ".agents/skills/workflow/scripts/test_workflow_config.py",
                "quality-gates/tests/test_data_and_impact_gates.py",
            )
        )
        with mock.patch.dict(os.environ, {"TWOM_TI_ACTIVE_TARGETS": active_targets}, clear=False):
            self.test_routing_rules_on_real_repo_dry_run()

    def test_directly_changed_test_file_passes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            tfile = repo / "scripts" / "test_sample_ok.py"
            tfile.parent.mkdir(parents=True)
            tfile.write_text(
                "import unittest\n"
                "class OkTest(unittest.TestCase):\n"
                "    def test_add(self):\n"
                "        self.assertEqual(2 + 2, 4)\n",
                encoding="utf-8",
            )
            rep = run_test_impact_gate(repo, paths=["scripts/test_sample_ok.py"])
            self.assertEqual(rep.decision, "PASS", rep.to_markdown())
            self.assertEqual(rep.exit_code, EXIT_PASS)
            self.assertEqual(len(rep.findings), 0)
            self.assertTrue(any("PASS: `scripts/test_sample_ok.py`" in n for n in rep.notes))

    def test_failing_test_reports_high_finding_with_traceback_snippet(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            tfile = repo / "scripts" / "sample_fail_test.py"
            tfile.parent.mkdir(parents=True)
            tfile.write_text(
                "import unittest\n"
                "class BoomTest(unittest.TestCase):\n"
                "    def test_boom(self):\n"
                "        self.assertEqual(1, 2, 'UNIQUE_BOOM_SENTINEL')\n",
                encoding="utf-8",
            )
            rep = run_test_impact_gate(repo, paths=["scripts/sample_fail_test.py"])
            self.assertEqual(rep.decision, "FAIL")
            self.assertEqual(rep.exit_code, EXIT_FAIL)
            self.assertEqual(len(rep.findings), 1)
            f = rep.findings[0]
            self.assertEqual(f.check_id, "TI-2")
            self.assertEqual(f.severity, "HIGH")
            self.assertIn("UNIQUE_BOOM_SENTINEL", f.message)
            self.assertIn("unittest discover", f.message)

    def test_timeout_reports_high_finding(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            tfile = repo / "scripts" / "test_slow_timeout.py"
            tfile.parent.mkdir(parents=True)
            tfile.write_text(
                "import time, unittest\n"
                "class SlowTest(unittest.TestCase):\n"
                "    def test_sleep(self):\n"
                "        time.sleep(5)\n",
                encoding="utf-8",
            )
            rep = run_test_impact_gate(repo, paths=["scripts/test_slow_timeout.py"], timeout_sec=1)
            self.assertEqual(rep.decision, "FAIL")
            self.assertEqual(len(rep.findings), 1)
            self.assertIn("TIMEOUT", rep.findings[0].message)
            self.assertIn("Timed out after 3s", rep.findings[0].message)
            self.assertIn("re-run alone after a 1s timeout", rep.notes[0])
            self.assertNotIn("passed only after", rep.checks[-1].evidence)

    def test_a_suite_that_times_out_takes_its_worker_processes_with_it(self) -> None:
        """A worker that outlives its suite holds the output pipe open. The gate used to wait for it without end."""
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            (repo / "scripts").mkdir()
            started, survived = repo / "started", repo / "survived"
            worker = (
                f"import pathlib, time; pathlib.Path({str(started)!r}).touch(); time.sleep(20); "
                f"pathlib.Path({str(survived)!r}).touch()"
            )
            (repo / "scripts" / "test_workers.py").write_text(
                "import subprocess, sys, unittest\n"
                "class WorkerTest(unittest.TestCase):\n"
                "    def test_wait(self):\n"
                f"        subprocess.run([sys.executable, '-c', {worker!r}])\n",
                encoding="utf-8",
            )
            begun = time.monotonic()
            result = test_impact_gate._run_single_target(repo, "scripts/test_workers.py", 5, "")
            took = time.monotonic() - begun
            self.assertEqual(result.status, "TIMEOUT")
            self.assertTrue(started.exists(), "the worker never ran")
            self.assertLess(took, 5 + test_impact_gate._STOPPED_OUTPUT_SEC)
            time.sleep(max(0.0, 22 - took))
            self.assertFalse(survived.exists(), "the worker outlived its suite")

    def test_suites_that_time_out_under_load_are_rerun_alone(self) -> None:
        names = ("scripts/test_a.py", "scripts/test_b.py", "scripts/test_c.py")
        calls: list[tuple[str, int]] = []

        def fake(_repo: Path, target: str, timeout_sec: int, _env: str) -> object:
            calls.append((target, timeout_sec))
            status = "TIMEOUT" if timeout_sec == 60 and target != names[1] else "PASS"
            return test_impact_gate.TargetRunResult(target, status, 1, 0, "cmd")

        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            (repo / "scripts").mkdir()
            for name in names:
                (repo / name).write_text("import unittest\n", encoding="utf-8")
            with mock.patch.object(test_impact_gate, "_run_single_target", side_effect=fake):
                rep = run_test_impact_gate(repo, paths=list(names), max_workers=3)
        self.assertEqual(rep.decision, "PASS", rep.to_markdown())
        self.assertCountEqual(calls[:3], [(n, 60) for n in names])
        self.assertEqual(calls[3:], [(names[0], 180), (names[2], 180)])
        self.assertEqual(["re-run alone" in note for note in rep.notes], [True, False, True])
        self.assertIn(
            f"2 passed only after exceeding the 60s limit: {names[0]}, {names[2]}", rep.checks[-1].evidence
        )

    def test_parallel_execution_runs_concurrently_and_orders_deterministically(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            sdir = repo / "scripts"
            barrier_dir = repo / "barrier"
            sdir.mkdir(parents=True)
            barrier_dir.mkdir(parents=True)
            rel_paths = []
            for name in ("test_par_c.py", "test_par_a.py", "test_par_b.py"):
                (sdir / name).write_text(
                    "import pathlib, time, unittest\n"
                    f"BARRIER = pathlib.Path({str(barrier_dir)!r})\n"
                    f"TAG = {name!r}\n"
                    "class ParTest(unittest.TestCase):\n"
                    "    def test_barrier(self):\n"
                    "        (BARRIER / (TAG + '.ready')).write_text('1', encoding='utf-8')\n"
                    "        deadline = time.monotonic() + 10.0\n"
                    "        while time.monotonic() < deadline:\n"
                    "            if len(list(BARRIER.glob('*.ready'))) >= 3:\n"
                    "                return\n"
                    "            time.sleep(0.02)\n"
                    "        self.fail('Subprocesses did not execute concurrently')\n",
                    encoding="utf-8",
                )
                rel_paths.append(f"scripts/{name}")

            rep = run_test_impact_gate(repo, paths=rel_paths, max_workers=3, timeout_sec=15)

            self.assertEqual(rep.decision, "PASS", rep.to_markdown())
            # Results must be emitted in deterministic sorted order regardless of completion order
            self.assertEqual(len(rep.notes), 3)
            self.assertIn("test_par_a.py", rep.notes[0])
            self.assertIn("test_par_b.py", rep.notes[1])
            self.assertIn("test_par_c.py", rep.notes[2])

    def test_git_diff_mode_and_cli_json(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            self._init_fast_git(repo)

            (repo / "README.md").write_text("init\n", encoding="utf-8")
            subprocess.run(["git", "add", "README.md"], cwd=str(repo), check=True, capture_output=True)
            subprocess.run(["git", "commit", "-m", "init"], cwd=str(repo), check=True, capture_output=True)

            tfile = repo / "test_git_diff_ok.py"
            tfile.write_text(
                "import unittest\n"
                "class GitDiffOk(unittest.TestCase):\n"
                "    def test_ok(self):\n"
                "        self.assertTrue(True)\n",
                encoding="utf-8",
            )
            subprocess.run(["git", "add", "test_git_diff_ok.py"], cwd=str(repo), check=True, capture_output=True)
            subprocess.run(["git", "commit", "-m", "add test"], cwd=str(repo), check=True, capture_output=True)

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = ti_main(["--repo", str(repo), "--base", "HEAD~1", "--head", "HEAD", "--format", "json"])
            self.assertEqual(rc, EXIT_PASS)
            payload = json.loads(buf.getvalue())
            self.assertEqual(payload["decision"], "PASS")
            self.assertEqual(payload["checks"][1]["status"], "PASS")

    def test_out_of_repo_paths_ignored_without_crashing(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            repo = root / "repo"
            outside = root / "outside"
            repo.mkdir()
            outside.mkdir()
            ext_test = outside / "test_external.py"
            ext_test.write_text(
                "import unittest\n"
                "class ExtTest(unittest.TestCase):\n"
                "    def test_ok(self):\n"
                "        self.assertTrue(True)\n",
                encoding="utf-8",
            )

            self.assertEqual(
                select_impacted_targets(repo, [str(ext_test), "../outside/test_external.py"], exclude_active=False),
                [],
            )
            rep = run_test_impact_gate(repo, paths=[str(ext_test), "../outside/test_external.py"])
            self.assertEqual(rep.decision, "PASS", rep.to_markdown())
            self.assertEqual(rep.checks[0].status, "SKIP")

    def test_diff_mode_deleted_files_route_to_impacted_suites(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            self._init_fast_git(repo)

            city_dir = repo / "tools" / "city"
            city_dir.mkdir(parents=True)
            (city_dir / "obsolete_helper.py").write_text("X = 1\n", encoding="utf-8")
            (city_dir / "test_district_design.py").write_text(
                "import unittest\n"
                "class CityTest(unittest.TestCase):\n"
                "    def test_ok(self):\n"
                "        self.assertTrue(True)\n",
                encoding="utf-8",
            )

            notices_dir = repo / "Build" / "Notices"
            notices_dir.mkdir(parents=True)
            (notices_dir / "stale_notice.txt").write_text("stale\n", encoding="utf-8")
            art_dir = repo / "tools" / "art"
            art_dir.mkdir(parents=True)
            (art_dir / "verify_release_notices.py").write_text(
                "import unittest\n"
                "class NoticeTest(unittest.TestCase):\n"
                "    def test_ok(self):\n"
                "        self.assertTrue(True)\n",
                encoding="utf-8",
            )

            subprocess.run(["git", "add", "."], cwd=str(repo), check=True, capture_output=True)
            subprocess.run(["git", "commit", "-m", "base"], cwd=str(repo), check=True, capture_output=True)

            # Deleting tools/city/obsolete_helper.py must still select tools/city/test_district_design.py
            subprocess.run(["git", "rm", "tools/city/obsolete_helper.py"], cwd=str(repo), check=True, capture_output=True)
            subprocess.run(["git", "commit", "-m", "delete city helper"], cwd=str(repo), check=True, capture_output=True)
            rep_city = run_test_impact_gate(repo, base="HEAD~1", head="HEAD")
            self.assertEqual(rep_city.decision, "PASS", rep_city.to_markdown())
            self.assertEqual(rep_city.checks[0].status, "PASS")
            self.assertEqual(rep_city.checks[1].status, "PASS")
            self.assertIn("tools/city/test_district_design.py", rep_city.checks[0].evidence)

            # Deleting Build/Notices/stale_notice.txt must still select tools/art/verify_release_notices.py
            subprocess.run(["git", "rm", "Build/Notices/stale_notice.txt"], cwd=str(repo), check=True, capture_output=True)
            subprocess.run(["git", "commit", "-m", "delete stale notice"], cwd=str(repo), check=True, capture_output=True)
            rep_not = run_test_impact_gate(repo, base="HEAD~1", head="HEAD")
            self.assertEqual(rep_not.decision, "PASS", rep_not.to_markdown())
            self.assertEqual(rep_not.checks[0].status, "PASS")
            self.assertEqual(rep_not.checks[1].status, "PASS")
            self.assertIn("tools/art/verify_release_notices.py", rep_not.checks[0].evidence)

    def test_recursion_guard_normcase_and_ctx_repo_files_reuse(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            tfile = repo / "scripts" / "test_guard_case.py"
            tfile.parent.mkdir(parents=True)
            tfile.write_text(
                "import unittest\n"
                "class GuardTest(unittest.TestCase):\n"
                "    def test_ok(self):\n"
                "        self.assertTrue(True)\n",
                encoding="utf-8",
            )
            resolved_str = str(tfile.resolve())
            guard_val = resolved_str.upper() if os.name == "nt" else resolved_str
            with mock.patch.dict(os.environ, {"TWOM_TI_ACTIVE_TARGETS": guard_val}):
                self.assertEqual(select_impacted_targets(repo, ["scripts/test_guard_case.py"]), [])

            repo_files_calls: List[object] = []

            class _SpyCtx:
                def repo_files(self, paths=None, exts=None):
                    repo_files_calls.append(paths)
                    return [tfile]

            rep = run_test_impact_gate(repo, paths=["scripts/test_guard_case.py"], dry_run=True, ctx=_SpyCtx())
            self.assertEqual(rep.decision, "PASS")
            self.assertEqual(len(repo_files_calls), 1)

    def test_nightly_only_tests_excluded_from_pr_even_when_directly_changed(self) -> None:
        nightly_only = (
            "quality-gates/tests/test_coverage_integration_nightly.py",
            "quality-gates/tests/test_sj022_gates.py",
            "tools/art/test_visual_fidelity.py",
            "tools/terrain/test_shuangjin_terrain.py",
            "tools/shuangjin/nature/test_repair.py",
            "tools/dcc/shuangjin_r2/test_check_head.py",
        )
        for rel in nightly_only:
            with self.subTest(rel=rel):
                pr_targets = select_impacted_targets(REPO_ROOT, [rel], exclude_active=False, tier="pr")
                self.assertNotIn(rel, pr_targets)
                nightly = select_impacted_targets(REPO_ROOT, [rel], exclude_active=False, tier="nightly")
                self.assertIn(rel, nightly)

        rep_defer = run_test_impact_gate(
            REPO_ROOT,
            paths=["quality-gates/tests/test_sj022_gates.py"],
            tier="pr",
        )
        self.assertEqual(rep_defer.decision, "PASS", rep_defer.to_markdown())
        self.assertEqual(rep_defer.checks[0].status, "SKIP")
        self.assertIn("deferred to --tier nightly: quality-gates/tests/test_sj022_gates.py", rep_defer.checks[0].evidence)

    def test_nightly_coverage_errors_remain_strictly_report_only(self) -> None:
        import coverage_report as cr

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            repo = root / "mini"
            pkg = repo / "pkg"
            pkg.mkdir(parents=True)
            (pkg / "test_mod.py").write_text("import unittest\n", encoding="utf-8")
            valid_rc = repo / ".coveragerc"
            valid_rc.write_text("[run]\nparallel = True\nsource = pkg\n", encoding="utf-8")

            def ok_target(_r: Path, target: str, _to: int, _env: str, coverage_rc: Optional[Path] = None) -> Any:
                return test_impact_gate.TargetRunResult(target, "PASS", 5, 0, "cmd")

            # 1. Preflight failure -> runs uninstrumented, TI-2 PASS, TI-3 SKIP.
            pf_cov_rcs: List[Optional[Path]] = []

            def track_ok(_r: Path, target: str, _to: int, _env: str, coverage_rc: Optional[Path] = None) -> Any:
                pf_cov_rcs.append(coverage_rc)
                return test_impact_gate.TargetRunResult(target, "PASS", 5, 0, "cmd")

            with (
                mock.patch.object(cr, "coverage_available", return_value=True),
                mock.patch.object(cr, "preflight_rcfile", return_value=(False, "bad patch config")),
                mock.patch.object(test_impact_gate, "_run_single_target", side_effect=track_ok),
            ):
                rep_bad = run_test_impact_gate(
                    repo, paths=["pkg/test_mod.py"], tier="nightly", coverage_enabled=True, coverage_config=valid_rc
                )
            self.assertEqual(rep_bad.decision, "PASS", rep_bad.to_markdown())
            self.assertEqual(rep_bad.findings, [])
            self.assertEqual(pf_cov_rcs, [None])
            by_bad = {c.check_id: c for c in rep_bad.checks}
            self.assertEqual((by_bad["TI-2"].status, by_bad["TI-3"].status), ("PASS", "SKIP"))
            self.assertIn("bad patch config", by_bad["TI-3"].evidence)

            # 2. Aggregation exception (e.g. FileExistsError/JSONDecodeError) -> TI-2 PASS, TI-3 SKIP.
            with (
                mock.patch.object(cr, "coverage_available", return_value=True),
                mock.patch.object(cr, "preflight_rcfile", return_value=(True, "")),
                mock.patch.object(cr, "combine_and_summarize", side_effect=FileExistsError("occupied")),
                mock.patch.object(test_impact_gate, "_run_single_target", side_effect=ok_target),
            ):
                rep_agg = run_test_impact_gate(
                    repo, paths=["pkg/test_mod.py"], tier="nightly", coverage_enabled=True, coverage_config=valid_rc
                )
            self.assertEqual(rep_agg.decision, "PASS", rep_agg.to_markdown())
            self.assertEqual(rep_agg.findings, [])
            by_agg = {c.check_id: c for c in rep_agg.checks}
            self.assertEqual((by_agg["TI-2"].status, by_agg["TI-3"].status), ("PASS", "SKIP"))
            self.assertIn("coverage aggregation failed", by_agg["TI-3"].evidence)

            # 3. Coverage-error fallback inside _execute_targets_parallel re-runs uninstrumented.
            calls: List[Optional[Path]] = []

            def fake_run(_r: Path, target: str, _to: int, _env: str, coverage_rc: Optional[Path] = None) -> Any:
                calls.append(coverage_rc)
                if coverage_rc is not None:
                    return test_impact_gate.TargetRunResult(target, "FAIL", 5, 1, "cmd", "CoverageException: bad")
                return test_impact_gate.TargetRunResult(target, "PASS", 5, 0, "cmd")

            with mock.patch.object(test_impact_gate, "_run_single_target", side_effect=fake_run):
                fallback_res = test_impact_gate._execute_targets_parallel(
                    repo, ["pkg/test_mod.py"], 1, 15, "", coverage_rc=valid_rc
                )
            self.assertEqual(fallback_res[0].status, "PASS")
            self.assertTrue(fallback_res[0].uninstrumented_fallback)
            self.assertEqual(calls, [valid_rc, None])

            # 4. Instrumented TIMEOUT retries WITHOUT coverage (coverage_rc=None), preserving TI-2 PASS & TI-3 SKIP.
            timeout_calls: List[Tuple[int, Optional[Path]]] = []

            def fake_timeout(_r: Path, target: str, timeout_s: int, _env: str, coverage_rc: Optional[Path] = None) -> Any:
                timeout_calls.append((timeout_s, coverage_rc))
                if coverage_rc is not None:
                    return test_impact_gate.TargetRunResult(target, "TIMEOUT", 2000, -1, "cmd", "Timed out")
                return test_impact_gate.TargetRunResult(target, "PASS", 500, 0, "cmd")

            with (
                mock.patch.object(cr, "coverage_available", return_value=True),
                mock.patch.object(cr, "preflight_rcfile", return_value=(True, "")),
                mock.patch.object(test_impact_gate, "_run_single_target", side_effect=fake_timeout),
            ):
                rep_to = run_test_impact_gate(
                    repo,
                    paths=["pkg/test_mod.py"],
                    timeout_sec=2,
                    tier="nightly",
                    coverage_enabled=True,
                    coverage_config=valid_rc,
                )
            self.assertEqual(rep_to.decision, "PASS", rep_to.to_markdown())
            self.assertEqual(rep_to.findings, [])
            self.assertEqual(len(timeout_calls), 2)
            self.assertIsNotNone(timeout_calls[0][1])
            self.assertEqual(timeout_calls[1], (6, None))
            by_to = {c.check_id: c for c in rep_to.checks}
            self.assertEqual((by_to["TI-2"].status, by_to["TI-3"].status), ("PASS", "SKIP"))
            self.assertIn("coverage incomplete", by_to["TI-3"].evidence)

            # 5. Temp-dir cleanup failure after execution reaches __exit__ and preserves first results without double-running.
            exec_count = 0
            exit_reached = False
            orig_temp_dir = tempfile.TemporaryDirectory
            real_exec = test_impact_gate._execute_targets_parallel

            def count_exec(*args: Any, **kwargs: Any) -> Any:
                nonlocal exec_count
                exec_count += 1
                return real_exec(*args, **kwargs)

            class _FailExitTempDir:
                def __init__(self, *args: Any, **kwargs: Any) -> None:
                    self._fail_on_exit = kwargs.get("prefix") == "murim-ti-cov-"
                    self._inner = orig_temp_dir(*args, **kwargs)

                def __enter__(self) -> str:
                    return self._inner.__enter__()

                def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> bool:
                    nonlocal exit_reached
                    self._inner.__exit__(exc_type, exc, tb)
                    if self._fail_on_exit:
                        exit_reached = True
                        raise PermissionError("simulated locked temp cleanup")
                    return False

            ok_summary = {
                "available": True,
                "total": {"files": 1, "statements": 2, "covered": 2, "missed": 0, "percent": 100.0},
                "directories": [],
                "files": [],
            }
            with (
                mock.patch.object(cr, "coverage_available", return_value=True),
                mock.patch.object(cr, "preflight_rcfile", return_value=(True, "")),
                mock.patch.object(cr, "combine_and_summarize", return_value=ok_summary),
                mock.patch.object(test_impact_gate, "_run_single_target", side_effect=ok_target),
                mock.patch.object(test_impact_gate, "_execute_targets_parallel", side_effect=count_exec),
                mock.patch.object(test_impact_gate.tempfile, "TemporaryDirectory", _FailExitTempDir),
            ):
                rep_cl = run_test_impact_gate(
                    repo,
                    paths=["pkg/test_mod.py"],
                    tier="nightly",
                    coverage_enabled=True,
                    coverage_config=valid_rc,
                )
            self.assertTrue(exit_reached)
            self.assertEqual(exec_count, 1)
            self.assertEqual(rep_cl.decision, "PASS", rep_cl.to_markdown())
            self.assertEqual(rep_cl.findings, [])
            by_cl = {c.check_id: c for c in rep_cl.checks}
            self.assertEqual((by_cl["TI-2"].status, by_cl["TI-3"].status), ("PASS", "PASS"))


if __name__ == "__main__":
    unittest.main()
