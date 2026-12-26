"""Deterministic unit tests for v0.2.16 SJ0216 / v0.2.14 SJ0214 / v0.2.13 SJ0213 / v0.2.12 SJ0212 / v0.2.2 SJ022 art contracts, SP-5/RC-5 config bounds, and v3 layout invariants (T-TOOL-04, T-TOOL-08)."""

from __future__ import annotations

import base64
import hashlib
import json
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import zlib
from pathlib import Path
from typing import Any, Dict

REPO_ROOT = Path(__file__).resolve().parents[2]
GATES_ROOT = REPO_ROOT / "quality-gates"
CITY_ROOT = REPO_ROOT / "tools" / "city"

for p in (str(GATES_ROOT), str(CITY_ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

import build_layout  # type: ignore  # noqa: E402
import shuangjin_v3_geom as geom  # type: ignore  # noqa: E402
import shuangjin_v3_specs as sp  # type: ignore  # noqa: E402
from gates.art_quality_gate import (  # noqa: E402
    ArtDeliverable,
    TextureRule,
    _check_ue_import,
    inspect_png,
    parse_art_contract,
    run_art_quality_gate,
)
from gates.common import GateReport  # noqa: E402
from gates.correctness_maintainability_gate import run_correctness_maintainability_gate  # noqa: E402
from gates.security_privacy_gate import run_security_privacy_gate  # noqa: E402


def _make_grayscale8_png(width: int, height: int) -> bytes:
    """Build a valid 8-bit grayscale linear PNG for deterministic AQ tests."""
    def chunk(ctype: bytes, payload: bytes) -> bytes:
        crc = zlib.crc32(ctype + payload) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + ctype + payload + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)
    raw = (b"\x00" + (b"\x80" * width)) * height
    return b"".join([
        b"\x89PNG\r\n\x1a\n",
        chunk(b"IHDR", ihdr),
        chunk(b"IDAT", zlib.compress(raw, level=1)),
        chunk(b"IEND", b""),
    ])


class TestSj022Gates(unittest.TestCase):
    """T-TOOL-04 & T-TOOL-08: v0.2.2 SJ022 contract, SP-5/RC-5 config bounds, and v3 layout invariants."""

    def test_t_tool_04_sj022_contract_expansion_and_backward_compat(self) -> None:
        """T-TOOL-04: Verify 1,040-rule SJ022 expansion while preserving v0.2.0 (272) and SJ021 (877)."""
        v020 = parse_art_contract((REPO_ROOT / "docs" / "specs" / "v0.2.0-technical-spec.md").read_text(encoding="utf-8"))
        self.assertEqual(len(v020.deliverables), 272)

        v021 = parse_art_contract((REPO_ROOT / "docs" / "specs" / "v0.2.1-technical-spec.md").read_text(encoding="utf-8"))
        self.assertEqual(len(v021.deliverables), 877)

        v022 = parse_art_contract((REPO_ROOT / "docs" / "specs" / "v0.2.2-technical-spec.md").read_text(encoding="utf-8"))
        self.assertEqual(len(v022.deliverables), 1040)
        self.assertEqual(len({d.rel_path for d in v022.deliverables}), 1040)
        self.assertTrue(all(d.source_rule_text for d in v022.deliverables))

        by_path = {d.rel_path: d for d in v022.deliverables}
        shuangjin_fbxs = [
            d for d in v022.deliverables
            if d.kind == "model" and d.rel_path.startswith("Staging/Meshes/Shuangjin/")
        ]
        self.assertEqual(len(shuangjin_fbxs), 801)  # 799 city + 2 retained Terrain/Vista

        conn_models = [d for d in v022.deliverables if d.art_id == "ART-033" and d.kind == "model"]
        self.assertEqual(len(conn_models), 60)
        self.assertTrue(all(d.ue_package_dir == "/Game/Environment/Shuangjin/Connectives" for d in conn_models))

        conn_texs = [d for d in v022.deliverables if d.art_id == "ART-033" and d.kind == "texture"]
        self.assertEqual(len(conn_texs), 12)
        for texture in conn_texs:
            settings = texture.texture_rule.import_settings
            self.assertEqual(settings["address_x"], "Wrap", texture.filename)
            expected_y = "Wrap" if "CurvedFlagstone" in texture.filename else "Clamp"
            self.assertEqual(settings["address_y"], expected_y, texture.filename)

        kit_models = [d for d in v022.deliverables if d.art_id == "ART-022" and d.kind == "model"]
        self.assertEqual(len(kit_models), 60)
        self.assertTrue(all(d.ue_package_dir == "/Game/Environment/Shuangjin/Architecture" for d in kit_models))

        door_models = [d for d in v022.deliverables if d.art_id == "ART-024" and d.kind == "model"]
        self.assertEqual(len(door_models), 6)
        self.assertEqual(by_path["Staging/Meshes/Shuangjin/Doors/SM_Storefront_ArcadeBay_01.fbx"].model_rule.max_span_xyz_m, (4.20, 0.90, 3.60))
        self.assertEqual(by_path["Staging/Meshes/Shuangjin/Doors/SM_Door_SingleHinged_01.fbx"].model_rule.max_span_xyz_m, (1.75, 0.18, 3.10))

        paving_mask = by_path["Staging/Terrain/T_Shuangjin_Mask_PavingExclude.png"]
        self.assertEqual(paving_mask.ue_package_dir, "/Game/Environment/Shuangjin/Ground")
        self.assertEqual(paving_mask.texture_rule.width, 1009)
        self.assertEqual(paving_mask.texture_rule.height, 1009)
        self.assertEqual(paving_mask.texture_rule.channels, "Grayscale")
        self.assertEqual(paving_mask.texture_rule.import_settings.get("mip_gen"), "NoMipmaps")
        self.assertIs(paving_mask.texture_rule.import_settings.get("mipmaps"), False)
        self.assertEqual(paving_mask.texture_rule.import_settings.get("filter"), "Nearest")

        contact_map = by_path["Staging/Terrain/T_Shuangjin_ContactMap.png"]
        self.assertEqual(contact_map.texture_rule.import_settings.get("mip_gen"), "NoMipmaps")
        self.assertIs(contact_map.texture_rule.import_settings.get("mipmaps"), False)

        # Verify SJ022 retains 210,000-tri ART-020 cap while SJ0212 expands to 1,041 rules + 280,000-tri ART-020 cap.
        self.assertEqual(by_path["Staging/Meshes/Shuangjin/Streets/SM_Street_D2_Connections.fbx"].model_rule.max_triangles, 210000)

        v0212 = parse_art_contract((REPO_ROOT / "docs" / "specs" / "v0.2.12-technical-spec.md").read_text(encoding="utf-8"))
        self.assertEqual(len(v0212.deliverables), 1041)
        self.assertEqual(len({d.rel_path for d in v0212.deliverables}), 1041)
        self.assertTrue(all(d.source_rule_text for d in v0212.deliverables))
        by_path_12 = {d.rel_path: d for d in v0212.deliverables}
        shuangjin_fbxs_12 = [
            d for d in v0212.deliverables
            if d.kind == "model" and d.rel_path.startswith("Staging/Meshes/Shuangjin/")
        ]
        self.assertEqual(len(shuangjin_fbxs_12), 802)  # 800 city + 2 retained Terrain/Vista
        conn_models_12 = [d for d in v0212.deliverables if d.art_id == "ART-033" and d.kind == "model"]
        self.assertEqual(len(conn_models_12), 61)
        self.assertIn("Staging/Meshes/Shuangjin/Connectives/SM_Conn_MarketArcade_09.fbx", by_path_12)
        self.assertEqual(
            by_path_12["Staging/Meshes/Shuangjin/Streets/SM_Street_D2_Connections.fbx"].model_rule.max_triangles,
            280000,
        )

        # Verify SJ0213 expands to 1,043 rules / 802 city FBXs (+SM_Conn_MarketArcade_10 & SM_Conn_MasonryRetain_11).
        v0213 = parse_art_contract((REPO_ROOT / "docs" / "specs" / "v0.2.13-technical-spec.md").read_text(encoding="utf-8"))
        self.assertEqual(len(v0213.deliverables), 1043)
        self.assertEqual(len({d.rel_path for d in v0213.deliverables}), 1043)
        self.assertTrue(all(d.source_rule_text for d in v0213.deliverables))
        by_path_13 = {d.rel_path: d for d in v0213.deliverables}
        shuangjin_fbxs_13 = [
            d for d in v0213.deliverables
            if d.kind == "model" and d.rel_path.startswith("Staging/Meshes/Shuangjin/")
        ]
        self.assertEqual(len(shuangjin_fbxs_13), 804)  # 802 city + 2 retained Terrain/Vista
        conn_models_13 = [d for d in v0213.deliverables if d.art_id == "ART-033" and d.kind == "model"]
        self.assertEqual(len(conn_models_13), 63)
        self.assertIn("Staging/Meshes/Shuangjin/Connectives/SM_Conn_MarketArcade_10.fbx", by_path_13)
        self.assertIn("Staging/Meshes/Shuangjin/Connectives/SM_Conn_MasonryRetain_11.fbx", by_path_13)
        self.assertEqual(
            by_path_13["Staging/Meshes/Shuangjin/Streets/SM_Street_D5_Connections.fbx"].model_rule.max_triangles,
            280000,
        )

        # Verify SJ0214 expands to 1,048 rules / 807 city FBXs (+5 bespoke ART-033 meshes).
        v0214 = parse_art_contract((REPO_ROOT / "docs" / "specs" / "v0.2.14-technical-spec.md").read_text(encoding="utf-8"))
        self.assertEqual(len(v0214.deliverables), 1048)
        self.assertEqual(len({d.rel_path for d in v0214.deliverables}), 1048)
        self.assertTrue(all(d.source_rule_text for d in v0214.deliverables))
        by_path_14 = {d.rel_path: d for d in v0214.deliverables}
        shuangjin_fbxs_14 = [
            d for d in v0214.deliverables
            if d.kind == "model" and d.rel_path.startswith("Staging/Meshes/Shuangjin/")
        ]
        self.assertEqual(len(shuangjin_fbxs_14), 809)  # 807 city + 2 retained Terrain/Vista
        conn_models_14 = [d for d in v0214.deliverables if d.art_id == "ART-033" and d.kind == "model"]
        self.assertEqual(len(conn_models_14), 68)
        for new_stem in (
            "SM_Conn_MarketArcade_11",
            "SM_Conn_MasonryRetain_12",
            "SM_Conn_Paifang_07",
            "SM_Conn_OverheadSpan_13",
            "SM_Conn_CivicFocal_13",
        ):
            self.assertIn(f"Staging/Meshes/Shuangjin/Connectives/{new_stem}.fbx", by_path_14)
        for d_num in range(1, 7):
            self.assertEqual(
                by_path_14[f"Staging/Meshes/Shuangjin/Streets/SM_Street_D{d_num}_Connections.fbx"].model_rule.max_triangles,
                280000,
            )

        # Verify SJ0216 preserves closed 1,048-rule / 807-city-FBX inventory (0 new FBXs, 280k ART-020 cap).
        v0216 = parse_art_contract("**Closed inventory `SJ0216`**")
        self.assertEqual(len(v0216.deliverables), 1048)
        self.assertEqual(len({d.rel_path for d in v0216.deliverables}), 1048)
        self.assertTrue(all(d.source_rule_text for d in v0216.deliverables))
        by_path_16 = {d.rel_path: d for d in v0216.deliverables}
        shuangjin_fbxs_16 = [
            d for d in v0216.deliverables
            if d.kind == "model" and d.rel_path.startswith("Staging/Meshes/Shuangjin/")
        ]
        self.assertEqual(len(shuangjin_fbxs_16), 809)  # 807 city + 2 retained Terrain/Vista
        d3_kits = [d for d in shuangjin_fbxs_16 if "/Kits/SM_Kit_D3_" in d.rel_path]
        self.assertEqual(len(d3_kits), 10)
        self.assertEqual({d.model_rule.max_triangles for d in d3_kits}, {65000})
        conn_models_16 = [d for d in v0216.deliverables if d.art_id == "ART-033" and d.kind == "model"]
        self.assertEqual(len(conn_models_16), 68)
        self.assertEqual(
            by_path_16["Staging/Meshes/Shuangjin/Streets/SM_Street_D3_Connections.fbx"].model_rule.max_triangles,
            280000,
        )

        v0217 = parse_art_contract("**Closed inventory `SJ0217`**")
        expected = {
            f"Staging/Meshes/Shuangjin/Interiors/SM_Int_Furniture_{n}.fbx" for n in (49, 50, 51)
        }
        issued = {d.rel_path: d for d in v0217.deliverables}
        self.assertEqual(len(v0217.deliverables), 1051)
        self.assertEqual(issued.keys(), by_path_16.keys() | expected)
        self.assertTrue(all(d.source_rule_text for d in v0217.deliverables))
        for path in expected:
            self.assertEqual(issued[path].art_id, "ART-026")
            self.assertEqual(issued[path].model_rule.max_triangles, 18000)
        for path, rule in by_path_16.items():
            if rule.model_rule:
                self.assertEqual(issued[path].model_rule, rule.model_rule, path)

        active = parse_art_contract((REPO_ROOT / "docs" / "specs" / "v0.2.16-technical-spec.md").read_text(encoding="utf-8"))
        added = {f"Staging/Meshes/Shuangjin/Props/SM_Trade_Freight_{n}.fbx" for n in (41, 42, 43, 44, 45)}
        added.update({
            "Staging/Meshes/Shuangjin/Props/SM_Trade_Sign_43.fbx",
            "Staging/Meshes/Shuangjin/Props/SM_Trade_Domestic_29.fbx",
        })
        added.update(f"Staging/Meshes/Shuangjin/Props/SM_Trade_Sign_{n}.fbx" for n in range(44, 52))
        kits = {f"Staging/Meshes/Shuangjin/Kits/SM_Kit_D2_{n}.fbx" for n in (11, 12, 13)}
        kits.update(f"Staging/Meshes/Shuangjin/Kits/SM_Kit_D1_{n}.fbx" for n in range(14, 19))
        interiors = {
            f"Staging/Meshes/Shuangjin/Interiors/SM_Int_{group}_{n}.fbx"
            for group, numbers in (("Furniture", range(52, 66)), ("Decor", range(49, 63)))
            for n in numbers
        }
        additions = {
            f"Staging/Meshes/Shuangjin/Props/SM_Trade_Sign_{n}.fbx" for n in range(52, 63)
        } | {
            f"Staging/Meshes/Shuangjin/Kits/SM_Kit_D3_{n}.fbx" for n in (11, 12, 13)
        } | {
            f"Staging/Meshes/Shuangjin/Kits/SM_Kit_D4_{n}.fbx" for n in range(11, 17)
        } | {
            f"Staging/Meshes/Shuangjin/Interiors/SM_Int_Registry_{n:02}.fbx" for n in range(1, 36)
        } | {
            f"Staging/Meshes/Shuangjin/Interiors/SM_Int_Atelier_{n:02}.fbx" for n in range(1, 46)
        } | {
            f"Staging/Meshes/Shuangjin/Details/SM_Trace_Wear_{n}.fbx" for n in range(33, 51)
        }
        current = {d.rel_path: d for d in active.deliverables}
        self.assertEqual(len(active.deliverables), 1277)
        hills = {}
        for folder, prefix, art_id, triangles, materials, groups in (
            ("Kits", "Kit", "ART-022", 165000, 6, [("D6", 11, 14)]),
            ("Interiors", "Int", "ART-026", 20000, 4, [("CrestCraft", 1, 13), ("Weaving", 1, 6), ("SilkShop", 1, 7)]),
            ("Props", "Trade", "ART-027", 28000, 4, [
                ("CrestSign", 1, 3), ("CrestWork", 1, 7), ("Persimmon", 1, 4),
                ("Orchard", 1, 5), ("Harvest", 1, 6), ("SilkBanner", 1, 2),
            ]),
        ):
            for group, first, last in groups:
                for index in range(first, last + 1):
                    path = f"Staging/Meshes/Shuangjin/{folder}/SM_{prefix}_{group}_{index:02}.fbx"
                    hills[path] = (art_id, triangles, materials)
        self.assertEqual(len(hills), 57)
        self.assertEqual(current.keys(), issued.keys() | additions | added | interiors | kits | hills.keys())
        for path, expected_limits in hills.items():
            rule = current[path].model_rule
            self.assertEqual((current[path].art_id, rule.max_triangles, rule.max_materials), expected_limits, path)
        self.assertTrue(all(d.source_rule_text for d in active.deliverables))
        for path in additions:
            if "/Props/" in path:
                self.assertEqual(current[path].art_id, "ART-027")
                self.assertEqual(current[path].model_rule.max_triangles, 12000)
                self.assertEqual(current[path].model_rule.max_materials, 4)
                continue
            if "/Kits/" in path:
                self.assertEqual(current[path].art_id, "ART-022")
                self.assertEqual(current[path].model_rule.max_triangles, 165000 if "SM_Kit_D4_" in path else 65000)
                self.assertEqual(current[path].model_rule.max_materials, 6)
                continue
            detail = "/Details/" in path
            self.assertEqual(current[path].art_id, "ART-030" if detail else "ART-026")
            self.assertEqual(current[path].model_rule.max_triangles, 5500 if detail else 18000)
            self.assertEqual(current[path].model_rule.max_materials, 1 if detail else 3)
        for n, span in ((33, (1.92, 5.26, .01)), (34, (1.58, 2.64, .01)), (35, (1.74, 3.42, .01)),
                        (36, (1.86, 3.42, .01)), (37, (1.92, 5.78, .01)), (38, (1.68, 4.60, .01)),
                        (39, (1.94, 5.80, .01)), (40, (1.94, 5.00, .01)), (41, (1.80, 3.14, .01)),
                        (42, (1.92, 3.30, .01)), (43, (1.86, 4.92, .01)), (44, (1.92, 5.28, .01))):
            path = f"Staging/Meshes/Shuangjin/Details/SM_Trace_Wear_{n}.fbx"
            self.assertEqual(current[path].model_rule.max_span_xyz_m, span)
        for path in kits:
            self.assertEqual(current[path].art_id, "ART-022")
            self.assertEqual(current[path].model_rule.max_triangles, 65000)
        for path in added:
            self.assertEqual(current[path].art_id, "ART-027")
            self.assertEqual(current[path].model_rule.max_triangles, 28000)
        for path in interiors:
            self.assertEqual(current[path].art_id, "ART-026")
            self.assertEqual(current[path].model_rule.max_triangles, 18000)
        for path, rule in issued.items():
            if rule.model_rule:
                self.assertEqual(current[path].model_rule, rule.model_rule, path)

        with self.assertRaises(ValueError):
            parse_art_contract("**Closed inventory `UNKNOWN_RECIPE`**")

    def test_t_tool_04_sp5_rc5_oversized_ordinary_config_rejection(self) -> None:
        """T-TOOL-04: Verify SP-5 and RC-5 reject ordinary Content/Data/*.json exceeding 64 KiB."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            data_dir = tmp_root / "Content" / "Data"
            data_dir.mkdir(parents=True, exist_ok=True)
            big_payload = json.dumps({"schemaVersion": 1, "padding": "x" * 66000})
            big_cfg = data_dir / "ClockConfig.json"
            big_cfg.write_text(big_payload, encoding="utf-8")
            self.assertGreater(big_cfg.stat().st_size, 65536)

            rc_rep = run_correctness_maintainability_gate(tmp_root, paths=["Content/Data/ClockConfig.json"])
            rc5 = [c for c in rc_rep.checks if c.check_id == "RC-5"]
            self.assertEqual(len(rc5), 1)
            self.assertEqual(rc5[0].status, "FAIL")

            sp_rep = run_security_privacy_gate(tmp_root, paths=["Content/Data/ClockConfig.json"])
            sp5 = [c for c in sp_rep.checks if c.check_id == "SP-5"]
            self.assertEqual(len(sp5), 1)
            self.assertEqual(sp5[0].status, "FAIL")

    def test_t_tool_08_v3_layout_invariants_and_determinism(self) -> None:
        """T-TOOL-08: Verify deterministic v3 compilation, Content/Data parity, and mutation detection."""
        with tempfile.TemporaryDirectory() as tmp_det:
            out_b_path = Path(tmp_det) / "files_b.json"
            gen_b_code = (
                "import base64, json, sys; "
                "from pathlib import Path; "
                f"sys.path.insert(0, {str(CITY_ROOT)!r}); "
                "import build_layout; "
                f"files = build_layout.generate_layout_files(Path({str(REPO_ROOT)!r})); "
                f"Path({str(out_b_path)!r}).write_text("
                "json.dumps({k: base64.b64encode(v).decode('ascii') for k, v in files.items()}), "
                "encoding='utf-8')"
            )
            proc_b = subprocess.Popen(
                [sys.executable, "-B", "-c", gen_b_code],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
            )
            try:
                files_a = build_layout.generate_layout_files(REPO_ROOT)

                errs = build_layout.validate_layout_files(files_a, REPO_ROOT)
                self.assertEqual(errs, [])

                data_dir = REPO_ROOT / "Content" / "Data"
                for fname, raw in files_a.items():
                    self.assertLessEqual(len(raw), 65536, fname)
                    disk_file = data_dir / fname
                    self.assertTrue(disk_file.is_file(), f"Missing checked-in file: {fname}")
                    self.assertEqual(disk_file.read_bytes(), raw, f"Out-of-sync file: {fname}")

                b_root = json.loads(files_a["ShuangjinBuildings.json"].decode("utf-8"))
                d_root = json.loads(files_a["ShuangjinDoors.json"].decode("utf-8"))
                self.assertEqual(b_root["schemaVersion"], 3)
                self.assertEqual(d_root["schemaVersion"], 3)
                self.assertEqual(b_root["revision"], 20261221)
                self.assertEqual(d_root["revision"], 20261221)
                self.assertGreaterEqual(b_root["standingBuildingCount"], 440)
                self.assertEqual(b_root["standingBuildingCount"], 463)
                self.assertEqual(b_root["openAirStructureCount"], 5)
                self.assertGreaterEqual(b_root["openStorefrontCount"], 173)
                self.assertEqual(b_root["openStorefrontCount"], 186)
                self.assertEqual(b_root["connectiveCount"], 131)
                self.assertEqual(b_root["stallCount"], 290)
                self.assertEqual(b_root["sceneCount"], 250)
                self.assertEqual(b_root["hubCount"], 16)
                self.assertEqual(b_root["berthCount"], 84)
                self.assertGreaterEqual(d_root["doorCount"], 426)
                self.assertEqual(d_root["doorCount"], 441)
                total_spaces = sum(desc["count"] for desc in b_root["parts"] if desc["kind"] == "Spaces")
                total_covers = sum(desc["count"] for desc in b_root["parts"] if desc["kind"] == "Cover")
                self.assertGreaterEqual(total_spaces, 844)
                self.assertEqual(total_spaces, 877)
                self.assertGreaterEqual(total_covers, 488)
                self.assertEqual(total_covers, 511)
                self.assertIn("SJ_Spaces_D5_01.json", files_a)
                self.assertIn("SJ_Spaces_D5_02.json", files_a)

                # Verify DEC-152 D3 additive/repair invariants: relocated CONN_D3_103, shifted CONN_D3_111,
                # offset STL_D3_030, and ground-floor purpose overhaul on BLD_D3_038..041.
                conns_d3 = {r["id"]: r for r in json.loads(files_a["SJ_Connectives_D3_01.json"].decode("utf-8"))["rows"]}
                self.assertEqual(conns_d3["CONN_D3_103"]["centerCm"], [4200, -25100, 630])
                # D3-A-003 includes the 55 cm porch projection beyond DEC-152's footprint.
                self.assertEqual(conns_d3["CONN_D3_111"]["centerCm"], [-952, -21970, 560])
                stalls_d3 = {r["id"]: r for r in json.loads(files_a["SJ_Stalls_D3_01.json"].decode("utf-8"))["rows"]}
                self.assertEqual(stalls_d3["STL_D3_030"]["centerCm"], [5020, -22840, 641])
                spaces_d3 = {r["id"]: r for r in json.loads(files_a["SJ_Spaces_D3_01.json"].decode("utf-8"))["rows"]}
                self.assertEqual(spaces_d3["BLD_D3_038_Sp_01"]["purpose"], "DockWorkroom")
                self.assertEqual(spaces_d3["BLD_D3_039_Sp_01"]["purpose"], "MerchantShop")
                self.assertEqual(spaces_d3["BLD_D3_040_Sp_01"]["purpose"], "AdminOffice")
                self.assertEqual(spaces_d3["BLD_D3_041_Sp_01"]["purpose"], "MerchantShop")
                self.assertEqual(spaces_d3["BLD_D3_051_Sp_01"]["purpose"], "Warehouse")
                self.assertEqual(spaces_d3["BLD_D3_054_Sp_01"]["purpose"], "Workshop")
                covers_d3 = {r["id"] for r in json.loads(files_a["SJ_Cover_D3_01.json"].decode("utf-8"))["rows"]}
                self.assertIn("COV_CONN_D3_109", covers_d3)
                for n in range(51, 59):
                    self.assertIn(f"COV_BLD_D3_{n:03d}", covers_d3)

                # Verify DEC-144/DEC-145 + PT-FIX-P1-TA spatial repairs: CONN_D5_053 reseated onto open flagstones and STL_D4_035/038/041 moved instead of protected 002/005/008.
                conns_d5 = json.loads(files_a["SJ_Connectives_D5_01.json"].decode("utf-8"))["rows"]
                c53 = next(r for r in conns_d5 if r["id"] == "CONN_D5_053")
                self.assertEqual(c53["centerCm"], [18525, 1710, 1948])
                stalls_d4 = {r["id"]: r for r in json.loads(files_a["SJ_Stalls_D4_01.json"].decode("utf-8"))["rows"]}
                self.assertEqual(stalls_d4["STL_D4_035"]["centerCm"], [8950, -3250, 718])
                self.assertEqual(stalls_d4["STL_D4_038"]["centerCm"], [9350, -3600, 720])
                self.assertEqual(stalls_d4["STL_D4_041"]["centerCm"], [8900, -2450, 724])
                self.assertEqual(stalls_d4["STL_D4_002"]["centerCm"], [8787, -6211, 693])

                # Mutation check 1: SHA-256 tamper must fail validation.
                tampered = dict(files_a)
                tampered["SJ_Lots_D1_01.json"] = tampered["SJ_Lots_D1_01.json"].replace(b"BLD_D1_001", b"BLD_D1_999", 1)
                self.assertTrue(any("SHA-256 mismatch" in e for e in build_layout.validate_layout_files(tampered, REPO_ROOT)))

                # Mutation check 2: Door targeting an OpenStorefront primary bay must fail validation.
                lots_d1 = json.loads(files_a["SJ_Lots_D1_01.json"].decode("utf-8"))
                sf_lot = next(r for r in lots_d1["rows"] if r.get("apertureKind") == "OpenStorefront")
                doors_d1_raw = json.loads(files_a["SJ_Doors_D1_01.json"].decode("utf-8"))
                doors_d1_raw["rows"].append({
                    "doorId": f"{sf_lot['id']}_BadDoor",
                    "buildingId": sf_lot["id"],
                    "from": "PUB_D1_Junction_01",
                    "to": f"{sf_lot['id']}_Sp_01",
                    "variant": "SingleHinged",
                    "locationCm": sf_lot["centerCm"],
                    "yawDeg": 0,
                    "hingeSign": 1,
                    "initialState": "Closed",
                })
                bad_door_bytes = geom.serialize_json(doors_d1_raw)
                mutated_d = dict(files_a)
                mutated_d["SJ_Doors_D1_01.json"] = bad_door_bytes
                d_root_mut: Dict[str, Any] = json.loads(files_a["ShuangjinDoors.json"].decode("utf-8"))
                for desc in d_root_mut["parts"]:
                    if desc["district"] == 1 and desc["page"] == 1:
                        desc["count"] = len(doors_d1_raw["rows"])
                        desc["sha256"] = hashlib.sha256(bad_door_bytes).hexdigest()
                mutated_d["ShuangjinDoors.json"] = geom.serialize_json(d_root_mut)
                self.assertTrue(any("OpenStorefront primary bay" in e for e in build_layout.validate_layout_files(mutated_d, REPO_ROOT)))

                _stdout_b, stderr_b = proc_b.communicate(timeout=120)
                self.assertEqual(proc_b.returncode, 0, msg=stderr_b)
                raw_b = json.loads(out_b_path.read_text(encoding="utf-8"))
                files_b = {k: base64.b64decode(v) for k, v in raw_b.items()}
                self.assertEqual(files_a, files_b)
            finally:
                if proc_b.poll() is None:
                    proc_b.kill()
                    proc_b.wait(timeout=5)

    def test_t_tool_08_source_ledger_152_and_160(self) -> None:
        """T-TOOL-08: Verify check_source_ledger accepts 152 (pre-ARCH-002) and 160 (post-ARCH-002 with Connectives pairs)."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            outputs = []
            for idx in range(152):
                rel = f"ArtSource/Concepts_2D/Shuangjin/Detail/T_Dummy_{idx:03d}.png"
                fp = tmp_root / rel
                fp.parent.mkdir(parents=True, exist_ok=True)
                data = f"png-bytes-{idx}".encode("utf-8")
                fp.write_bytes(data)
                outputs.append({"path": rel, "sha256": hashlib.sha256(data).hexdigest()})

            manifest_path = tmp_root / "ArtSource" / "NanoBanana_Manifest.json"
            manifest_path.write_text(json.dumps({"schemaVersion": 1, "outputs": outputs}), encoding="utf-8")
            self.assertEqual(build_layout.check_source_ledger(tmp_root), [])

            # Add 4 Connectives pairs (8 files -> 160 total).
            outputs_160 = list(outputs)
            for fam in geom.CONNECTIVE_SOURCE_PAIRS:
                for suffix in ("D", "H"):
                    rel = f"ArtSource/Concepts_2D/Shuangjin/Connectives/T_SJ_{fam}_{suffix}.png"
                    fp = tmp_root / rel
                    fp.parent.mkdir(parents=True, exist_ok=True)
                    data = f"conn-{fam}-{suffix}".encode("utf-8")
                    fp.write_bytes(data)
                    outputs_160.append({"path": rel, "sha256": hashlib.sha256(data).hexdigest()})
            manifest_path.write_text(json.dumps({"schemaVersion": 1, "outputs": outputs_160}), encoding="utf-8")
            self.assertEqual(build_layout.check_source_ledger(tmp_root), [])

            # Invalid count (155) must fail.
            manifest_path.write_text(json.dumps({"schemaVersion": 1, "outputs": outputs_160[:155]}), encoding="utf-8")
            self.assertTrue(any("152" in e and "160" in e for e in build_layout.check_source_ledger(tmp_root)))

            # 160 entries missing a required Connectives pair must fail.
            outputs_bad160 = list(outputs_160[:-1])
            extra_rel = "ArtSource/Concepts_2D/Shuangjin/Detail/T_Extra.png"
            extra_fp = tmp_root / extra_rel
            extra_fp.write_bytes(b"extra")
            outputs_bad160.append({"path": extra_rel, "sha256": hashlib.sha256(b"extra").hexdigest()})
            manifest_path.write_text(json.dumps({"schemaVersion": 1, "outputs": outputs_bad160}), encoding="utf-8")
            self.assertTrue(any("Connectives source pair" in e for e in build_layout.check_source_ledger(tmp_root)))

    def test_t_tool_04_aq7_paving_exclude_mask_1009_passes(self) -> None:
        """T-TOOL-04 (AQ-F-013): Verify 1009x1009 T_Shuangjin_Mask_PavingExclude.png passes AQ-7 with 0 findings."""
        spec_path = REPO_ROOT / "docs" / "specs" / "v0.2.2-technical-spec.md"
        rel_mask = "Staging/Terrain/T_Shuangjin_Mask_PavingExclude.png"
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            mask_path = tmp_root / rel_mask
            mask_path.parent.mkdir(parents=True, exist_ok=True)
            mask_path.write_bytes(_make_grayscale8_png(1009, 1009))

            report = run_art_quality_gate(spec_path, tmp_root, paths=[rel_mask])
            self.assertEqual(report.decision, "PASS")
            self.assertEqual(report.exit_code, 0)
            self.assertEqual(report.findings, [])
            aq7_checks = [c for c in report.checks if c.check_id == "AQ-7"]
            self.assertEqual(len(aq7_checks), 1)
            self.assertEqual(aq7_checks[0].status, "PASS")

            # Also verify AQ-7 honors mip_gen="NoMipmaps" even without explicit mipmaps=False.
            png_info = inspect_png(mask_path)
            self.assertTrue(png_info.valid)
            deliverable_nomip = ArtDeliverable(
                art_id="ART-020",
                kind="texture",
                rel_path=rel_mask,
                filename="T_Shuangjin_Mask_PavingExclude.png",
                source_line=0,
                texture_rule=TextureRule(
                    width=1009,
                    height=1009,
                    channels="Grayscale",
                    bit_depth=8,
                    srgb=False,
                    seamless_4way=False,
                    import_settings={"mip_gen": "NoMipmaps"},
                ),
            )
            rep_nomip = GateReport(gate="Art Quality", target=str(spec_path), _finding_prefix="AQ")
            self.assertEqual(_check_ue_import(rep_nomip, deliverable_nomip, mask_path, tmp_root, False, png_info), 0)
            self.assertEqual(rep_nomip.findings, [])

            # Negative check: mipmapped 1009x1009 texture must still fail AQ-7.
            deliverable_mip = ArtDeliverable(
                art_id="ART-020",
                kind="texture",
                rel_path=rel_mask,
                filename="T_Shuangjin_Mask_PavingExclude.png",
                source_line=0,
                texture_rule=TextureRule(
                    width=1009,
                    height=1009,
                    channels="Grayscale",
                    bit_depth=8,
                    srgb=False,
                    seamless_4way=False,
                    import_settings={"mip_gen": "Full"},
                ),
            )
            rep_mip = GateReport(gate="Art Quality", target=str(spec_path), _finding_prefix="AQ")
            self.assertEqual(_check_ue_import(rep_mip, deliverable_mip, mask_path, tmp_root, False, png_info), 1)
            self.assertEqual(len(rep_mip.findings), 1)
            self.assertEqual(rep_mip.findings[0].check_id, "AQ-7")

    def test_t_tool_04_sj0212_hooks_subzone_cli_and_protected_bearings(self) -> None:
        """T-TOOL-04: Verify SJ0212 linter contract, --subzone CLI translation, and protected D2 bearing guards."""
        dcc_root = str(REPO_ROOT / "tools" / "dcc")
        art_root = str(REPO_ROOT / "tools" / "art")
        for extra in (dcc_root, art_root):
            if extra not in sys.path:
                sys.path.insert(0, extra)

        import lint_art  # type: ignore
        import shuangjin_street_levels as street  # type: ignore
        from regions.shuangjin import d2 as d2_hooks  # type: ignore

        deliverables, _, _ = lint_art.load_effective_contract(
            REPO_ROOT, REPO_ROOT / "docs" / "specs" / "v0.2.12-technical-spec.md"
        )
        self.assertEqual(len(deliverables), 1041)

        self.assertEqual(
            d2_hooks.translate_subzone_argv(["prog", "--", "--subzone", "e"], "Connectives"),
            [
                "prog",
                "--",
                "--only",
                "SM_Conn_MasonryRetain_12",
                "SM_Conn_MarketArcade_09",
                "SM_Conn_MasonryRetain_08",
                "SM_Conn_CourtyardWall_08",
            ],
        )
        self.assertEqual(
            d2_hooks.translate_subzone_argv(["prog", "--", "--subzone", "b"], "Landmarks"),
            ["prog", "--", "--only", "SM_Landmark_CanalWarehouse_Ext", "SM_Landmark_CanalWarehouse_Int"],
        )
        with self.assertRaises(ValueError):
            d2_hooks.translate_subzone_argv(["prog", "--", "--subzone", "d"], "Connectives")

        # Non-protected D2 ID may supply measured Wave 2 override bypassing stale COURSES tuple length.
        self.assertEqual(street.levels("STL_D2_042", 3, 280, override=(281, 282, 283)), (281, 282, 283))
        self.assertEqual(street.levels("STL_D2_042", 3, 280, allow_wave2_fallback=True), (280, 280, 280))
        # Protected D2 IDs must reject overrides.
        with self.assertRaises(ValueError):
            street.levels("STL_D2_001", 1, 280, override=300)
        with self.assertRaises(ValueError):
            street.levels("SCN_D2_04", 1, 280, override=300)

    def test_t_tool_04_sj0213_hooks_subzone_cli_and_protected_bearings(self) -> None:
        """T-TOOL-04: Verify SJ0213 linter contract, d5 --subzone CLI translation, and protected D5 guards."""
        dcc_root = str(REPO_ROOT / "tools" / "dcc")
        art_root = str(REPO_ROOT / "tools" / "art")
        for extra in (dcc_root, art_root):
            if extra not in sys.path:
                sys.path.insert(0, extra)

        import lint_art  # type: ignore
        import shuangjin_street_levels as street  # type: ignore
        from regions.shuangjin import d2 as d2_hooks, d5 as d5_hooks  # type: ignore

        deliverables, _, _ = lint_art.load_effective_contract(
            REPO_ROOT, REPO_ROOT / "docs" / "specs" / "v0.2.13-technical-spec.md"
        )
        self.assertEqual(len(deliverables), 1043)

        self.assertEqual(
            d5_hooks.translate_subzone_argv(["prog", "--", "--subzone", "d5-a"], "Connectives"),
            ["prog", "--", "--only", "SM_Conn_MasonryRetain_05"],
        )
        self.assertEqual(
            d5_hooks.translate_subzone_argv(["prog", "--", "--subzone", "d5-b"], "Connectives"),
            ["prog", "--", "--only", "SM_Conn_Paifang_05", "SM_Conn_OverheadSpan_11", "SM_Conn_CivicFocal_11"],
        )
        self.assertEqual(
            d5_hooks.translate_subzone_argv(["prog", "--", "--subzone", "d5-c"], "Connectives"),
            ["prog", "--", "--only", "SM_Conn_MarketArcade_10", "SM_Conn_CivicFocal_05", "SM_Conn_CourtyardWall_11"],
        )
        self.assertEqual(
            d5_hooks.translate_subzone_argv(["prog", "--", "--subzone", "d5-d"], "Connectives"),
            ["prog", "--", "--only", "SM_Conn_MasonryRetain_11"],
        )
        # Non-d5 subzone flag passes through to d2_hooks cleanly (including ARCH-010 SM_Conn_MasonryRetain_12).
        argv_e = d5_hooks.translate_subzone_argv(["prog", "--", "--subzone", "e"], "Connectives")
        self.assertEqual(
            d2_hooks.translate_subzone_argv(argv_e, "Connectives"),
            [
                "prog",
                "--",
                "--only",
                "SM_Conn_MasonryRetain_12",
                "SM_Conn_MarketArcade_09",
                "SM_Conn_MasonryRetain_08",
                "SM_Conn_CourtyardWall_08",
            ],
        )
        with self.assertRaises(ValueError):
            d5_hooks.translate_subzone_argv(["prog", "--", "--subzone", "d5-z"], "Connectives")

        # Non-protected D5 ID may supply measured Wave 2 override, use resurveyed DIRECT bearing,
        # or fall back past mismatched COURSES tuple lengths when allow_wave2_fallback=True.
        self.assertEqual(street.levels("STL_D5_002", 3, 1918, override=(1918, 1918, 1918)), (1918, 1918, 1918))
        self.assertEqual(street.levels("STL_D5_002", 3, 1918, allow_wave2_fallback=True), (1922, 1922, 1922))
        with mock.patch.dict(street.COURSES, {"STL_D5_002_FallbackProbe": (1928, 1905)}):
            self.assertEqual(
                street.levels("STL_D5_002_FallbackProbe", 3, 1918, allow_wave2_fallback=True),
                (1918, 1918, 1918),
            )
            with self.assertRaises(ValueError):
                street.levels("STL_D5_002_FallbackProbe", 3, 1918, allow_wave2_fallback=False)
        # Protected HUB_D5_01 odd stalls and their _Stock keys must reject overrides.
        for n in range(1, 14, 2):
            with self.assertRaises(ValueError):
                street.levels(f"STL_D5_{n:03d}", 1, 1414, override=1500)
            with self.assertRaises(ValueError):
                street.levels(f"STL_D5_{n:03d}_Stock", 1, 1410, override=1500)

    def test_t_tool_04_sj0214_six_district_hooks_catalog_and_protected_guards(self) -> None:
        """T-TOOL-04: Verify SJ0214 linter contract, 6-district registry, TIGHT_SIDE_KITS, BoatSheds & protected D1-D6 guards."""
        dcc_root = str(REPO_ROOT / "tools" / "dcc")
        art_root = str(REPO_ROOT / "tools" / "art")
        for extra in (dcc_root, art_root):
            if extra not in sys.path:
                sys.path.insert(0, extra)

        import lint_art  # type: ignore
        import shuangjin_common as sj  # type: ignore
        import shuangjin_street_levels as street  # type: ignore
        import regions.shuangjin as sj_hooks  # type: ignore

        deliverables, _, _ = lint_art.load_effective_contract(
            REPO_ROOT, REPO_ROOT / "docs" / "specs" / "v0.2.14-technical-spec.md"
        )
        self.assertEqual(len(deliverables), 1048)

        # Unified 6-district --subzone CLI translation for Connectives & Landmarks.
        self.assertEqual(
            sj_hooks.translate_subzone_argv(["prog", "--", "--subzone", "d1-b"], "Connectives"),
            ["prog", "--", "--only", "SM_Conn_MarketArcade_11"],
        )
        self.assertEqual(
            sj_hooks.translate_subzone_argv(["prog", "--", "--subzone", "d1-c"], "Landmarks"),
            ["prog", "--", "--only", "SM_Landmark_BlackMarketDen_Ext", "SM_Landmark_BlackMarketDen_Int"],
        )
        self.assertEqual(
            sj_hooks.translate_subzone_argv(["prog", "--", "--subzone", "d3-silver_exchange"], "Landmarks"),
            ["prog", "--", "--only", "SM_Landmark_PortGuildhall_Ext", "SM_Landmark_PortGuildhall_Int"],
        )
        self.assertEqual(
            sj_hooks.translate_subzone_argv(["prog", "--", "--subzone", "d3-customs_ave"], "Connectives"),
            ["prog", "--", "--only", "SM_Conn_OverheadSpan_03"],
        )
        self.assertEqual(
            sj_hooks.translate_subzone_argv(["prog", "--", "--subzone", "d4-c"], "Landmarks"),
            ["prog", "--", "--only", "SM_Landmark_MartialHall_Ext", "SM_Landmark_MartialHall_Int"],
        )
        self.assertEqual(
            sj_hooks.translate_subzone_argv(["prog", "--", "--subzone", "d6-a"], "Connectives"),
            ["prog", "--", "--only", "SM_Conn_CivicFocal_06", "SM_Conn_OverheadSpan_06"],
        )
        with self.assertRaises(ValueError):
            sj_hooks.translate_subzone_argv(["prog", "--", "--subzone", "d6-z"], "Connectives")

        # TIGHT_SIDE_KITS returns 8 cm without mutating LANTERN_SIDES (DEC-146).
        self.assertNotIn("SM_Kit_D4_04", sj.LANTERN_SIDES)
        for stem in ("SM_Kit_D1_01", "SM_Kit_D3_05", "SM_Kit_D4_04", "SM_Kit_D6_10"):
            self.assertEqual(sj.kit_side_reach(stem, "WideMerchant"), 8)

        # The five SJ0214 connectives and both seated sheds survive in the active inventory.
        catalog = sj.load_catalog(REPO_ROOT)
        self.assertEqual(len(catalog), 1036)
        self.assertEqual(catalog["SM_Port_BoatShed_01"]["boundsCm"][2], -270)
        self.assertEqual(catalog["SM_Port_BoatShed_03"]["boundsCm"][2], -170)
        self.assertEqual(catalog["SM_Conn_MarketArcade_11"]["spanCm"], [840, 520, 595])
        self.assertEqual(catalog["SM_Conn_MasonryRetain_12"]["boundsCm"][2], -240)
        self.assertEqual(catalog["SM_Conn_Paifang_07"]["spanCm"], [600, 240, 620])
        self.assertEqual(catalog["SM_Conn_OverheadSpan_13"]["headroomClearCm"], 355)
        self.assertTrue(catalog["SM_Conn_OverheadSpan_13"]["fabric"])
        self.assertEqual(catalog["SM_Conn_CivicFocal_13"]["boundsCm"][2], -20)

        # Protected route guards reject overrides across D1, D3, D4, D6 while non-protected IDs accept overrides.
        for protected_key in ("STL_D1_001", "SCN_D1_02", "STL_D3_001", "STL_D4_002", "SCN_D4_12", "STL_D6_002"):
            with self.assertRaises(ValueError):
                street.levels(protected_key, 1, 500, override=510)
        self.assertEqual(street.levels("STL_D4_035", 1, 718, override=720), (720,))
        self.assertEqual(street.levels("STL_D6_001", 1, 2402, override=2405), (2405,))

    def test_t_tool_04_sj0216_d3_four_zone_hooks_and_facades(self) -> None:
        """T-TOOL-04: Verify SJ0216 linter contract, 4-zone disjoint d3/ split, and thin compatibility facades (DEC-153)."""
        dcc_root = str(REPO_ROOT / "tools" / "dcc")
        art_root = str(REPO_ROOT / "tools" / "art")
        for extra in (dcc_root, art_root):
            if extra not in sys.path:
                sys.path.insert(0, extra)

        import lint_art  # type: ignore
        import shuangjin_common as sj  # type: ignore
        from regions.shuangjin import d3  # type: ignore
        from regions.shuangjin.d3 import subzone_a, subzone_b  # type: ignore

        deliverables, _, _ = lint_art.load_effective_contract(
            REPO_ROOT, REPO_ROOT / "docs" / "specs" / "v0.2.16-technical-spec.md"
        )
        self.assertEqual(len(deliverables), 1277)

        self.assertEqual(d3.SUBZONES, ("guild_west", "customs_ave", "silver_exchange", "east_quarter"))
        layout = sj.load_layout(REPO_ROOT)
        rooms = d3.collect_room_specs(layout)
        east_walk = {
            f"BLD_D3_{number:03d}_Sp_{floor:02d}"
            for number in (59, 60, 61, 62, 63)
            for floor in ((1,) if number in (59, 62) else (1, 2))
        }
        self.assertTrue(east_walk.issubset(rooms))
        self.assertEqual(len(set(rooms) - east_walk), 118)  # 122 older spaces minus four protected customs halls
        self.assertEqual(len(rooms), 126)
        outdoor = d3.collect_stall_and_scene_specs(layout)
        self.assertEqual(len(outdoor["stalls"]), 24)  # 32 D3 stalls minus 8 protected HUB_D3_01 odd stalls
        self.assertEqual(len(outdoor["scenes"]), 23)
        self.assertTrue(d3.PROTECTED_D3_IDS.isdisjoint(outdoor["stalls"]))
        self.assertTrue(d3.PROTECTED_D3_IDS.isdisjoint(outdoor["ground_bearings"]))

        # Verify thin compatibility facades expose legacy subsets without duplicating canonical ownership.
        a_out = subzone_a.build_stall_and_scene_specs(layout)
        b_out = subzone_b.build_stall_and_scene_specs(layout)
        self.assertEqual(set(a_out["stalls"]), {"STL_D3_017", "STL_D3_018", "STL_D3_019"})
        self.assertEqual(set(a_out["scenes"]), {"SCN_D3_08", "SCN_D3_15", "SCN_D3_16", "SCN_D3_17"})
        self.assertEqual(len(b_out["stalls"]), 15)
        self.assertEqual(len(b_out["scenes"]), 11)
        self.assertEqual(subzone_b.GUILD, "LM_PortGuildhall")


if __name__ == "__main__":
    unittest.main()
