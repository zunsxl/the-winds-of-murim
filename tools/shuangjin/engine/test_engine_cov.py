"""Focused unit coverage tests for pure-Python modules under tools/shuangjin/engine.

Exercises CLI entry points, error paths, manifest/receipt/capture/package/
presets/recover/round/run/solids/tables/tests/mesh/weather/motion/air branches
strictly inside tempfile.TemporaryDirectory() with zero LFS reads and zero
real Unreal/Blender launches.
"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import math
import os
import runpy
import struct
import sys
import tarfile
import tempfile
import types
import unittest
import zlib
from pathlib import Path
from unittest import mock

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[3]
ENGINE_DIR = REPO_ROOT / "tools" / "shuangjin" / "engine"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.shuangjin.common import meshkit  # noqa: E402
from tools.shuangjin.engine import (  # noqa: E402
    air_pass,
    audit_evidence,
    build_cpp,
    capture,
    collect,
    compiled,
    motion_pass,
    package,
    presets,
    recover,
    round as sj_round,
    run as sj_run,
    solids,
    tables,
    tests as sj_tests,
    weather_pass,
)


def _save_png(path: Path, size: tuple[int, int] = (16, 16), *, uniform: bool = False,
              black: bool = False, variant: int = 0) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if black:
        Image.new("L", size, 0).save(path, format="PNG", compress_level=1)
        return
    if uniform:
        Image.new("L", size, 80).save(path, format="PNG", compress_level=1)
        return
    img = Image.new("L", size, 100)
    img.putpixel((0, 0), 210)
    img.putpixel((min(size[0] - 1, 1 + variant), 0), 40 + (variant % 120))
    img.save(path, format="PNG", compress_level=1)


def _make_native_png_bytes(size: tuple[int, int]) -> bytes:
    img = Image.new("1", size, 0)
    img.putpixel((0, 0), 1)
    buf = io.BytesIO()
    img.save(buf, format="PNG", compress_level=1)
    return buf.getvalue()


def _write_unique_png(path: Path, base_png: bytes, tag: str) -> None:
    payload = f"stop\x00{tag}".encode("ascii")
    chunk = struct.pack(">I", len(payload)) + b"tEXt" + payload + struct.pack(">I", zlib.crc32(b"tEXt" + payload) & 0xFFFFFFFF)
    path.write_bytes(base_png[:-12] + chunk + base_png[-12:])


def _valid_build(dirty: bool = False) -> dict[str, object]:
    return {
        "commit": "a" * 40,
        "dirty": dirty,
        "mapSha256": "b" * 64,
        "atmosphereSha256": "c" * 64,
        "gameModuleSha256": "d" * 64,
        "cityInputsSha256": "e" * 64,
    }


def _air_probe_payload(stem: str, preset: str = "low", condition: str = "rain") -> dict[str, object]:
    rows = []
    for repeat in (0, 1):
        for pockets in (True, False):
            for dist, ratio in ((6, 0.92), (35, 0.80), (100, 0.58), (253, 0.28)):
                adj = ratio - (0.04 if pockets else 0.0) + 0.005 * repeat
                depths = {"lightDepthCm": dist * 100, "darkDepthCm": dist * 100}
                rows.append({
                    "pockets": pockets,
                    "distanceM": dist,
                    "repeat": repeat,
                    "off": {"light": 0.6, "dark": 0.1, **depths},
                    "on": {"light": 0.2 + adj * 0.5, "dark": 0.2, **depths},
                    "ratio": adj,
                })
    hour, season, day, state = air_pass.capture.CONDITIONS[condition]
    weather_name = audit_evidence.WEATHER[state]
    return {
        "schemaVersion": 1,
        "checkId": stem,
        "runId": stem,
        "seed": str(air_pass.SEED),
        "frameId": 100,
        "effectivePreset": audit_evidence.NATIVE[preset][0],
        "scalabilityLevel": 3 if preset == "epic" else 0,
        "captureSource": "SCS_SceneColorSceneDepth",
        "resolution": [256, 256],
        "cameraCm": [-25900, 5500, 160],
        "samplePixels": [16, 8],
        "preExposure": 1,
        "yawDeg": 0,
        "pitchDeg": 0,
        "fovDeg": 8,
        "cardPixels": 64,
        "pocketCount": 8,
        "cardKeyLux": 4,
        "cardLightChannel": 2,
        "clock": {"year": 1, "season": season, "day": day, "paused": True,
                  "tickInDay": round(hour * air_pass.capture.TICKS_PER_HOUR)},
        "weather": {"state": weather_name, "currentState": weather_name, "targetState": weather_name,
                    "blendAlpha": 1, "rain": int(state == air_pass.capture.RAIN), "snow": 0},
        "rows": rows,
    }


def _lamp_row(control: str | None, *, fixed_ev: float = -2.91, ev100: float = -2.91,
              spill: float = 0.5, intensity: float = 31.2, fixed_applied: bool = True) -> dict[str, object]:
    cond = f"rain-{control}" if control else "rain"
    return {
        "file": f"low/SJ-03-centre__{cond}.png",
        "sha256": f"sha-{control or 'base'}",
        "metaSha256": f"msha-{control or 'base'}",
        "preset": "low",
        "view": "SJ-03-centre",
        "condition": cond,
        "control": control,
        "status": "READY",
        "clockPaused": True,
        "tickInDay": round(18.5 * capture.TICKS_PER_HOUR),
        "lampWeight": 0.5,
        "lampSpillWeight": spill,
        "hallLampIntensity": intensity,
        "ev100": ev100,
        "sky": {"sunSimDirection": [1.0, 0.0, 0.0], "sunLux": 1.0, "rain": 1.0},
        "diagnostics": {"fixedApplied": fixed_applied, "fixedEV100": fixed_ev if fixed_applied else None},
    }


def _weather_stop_meta(stem: str, idx: int, name: str, phase: int, wet: float, pool: float,
                       history_all: list[dict[str, object]], view: str) -> dict[str, object]:
    current, target = weather_pass.STATES[phase]
    if current != target:
        alpha = 0.4
        rain = alpha if target == "Rain" else 1.0 - alpha
    else:
        alpha = 1.0
        rain = float(target == "Rain")
    x, y, z, yaw, pitch = weather_pass.capture.pose(view)
    rad = math.radians(30.0)
    sun_dir = [math.cos(rad), 0.0, math.sin(rad)]
    return {
        "schemaVersion": 1,
        "checkId": stem,
        "runId": stem,
        "filename": f"{stem}-{name}.png",
        "captureMethod": "offscreenViewport",
        "packaged": False,
        "seed": str(weather_pass.SEED),
        "graphicsQualityPreset": "Low",
        "effectivePreset": "Low",
        "activeUpscalerRenderer": "TSR",
        "scalabilityLevel": 0,
        "expectedWidth": 1920,
        "expectedHeight": 1080,
        "observedViewportWidth": 1920,
        "observedViewportHeight": 1080,
        "observedBackbufferWidth": 1920,
        "observedBackbufferHeight": 1080,
        "screenPercentageActual": 100,
        "renderScalePct": 100,
        "frameId": 100 + idx * 10,
        "clock": {"year": 1, "season": 0, "day": 1, "tickInDay": 21600 + idx * 100, "paused": False},
        "weather": {
            "state": target,
            "currentState": current,
            "targetState": target,
            "snow": 0,
            "rain": rain,
            "blendAlpha": alpha,
            "simWetness": wet,
            "simPuddle": pool,
            "mist": 0.1,
            "windStrength": 0.3,
            "windGustStrength": 0.2,
            "morningMistWeight": 0.0,
            "windX": 1.0,
            "windY": 0.0,
            "windTime": 1.0 + idx,
        },
        "weatherHistory": history_all[:phase + 1],
        "weatherHistoryTruncated": False,
        "wetness": wet,
        "puddle": pool,
        "sheltered": False,
        "lensBlocked": False,
        "nearPlaneHitDistanceCm": 120.0,
        "cameraPose": {"eyeXCm": x, "eyeYCm": y, "eyeZCm": z, "eyeYawDeg": yaw, "eyePitchDeg": pitch,
                       "eyeRollDeg": 0.0, "fovDeg": 75.0},
        "actorPose": {"kind": "ghostCamera", "xCm": x, "yCm": y, "zCm": z,
                      "yawDeg": yaw, "pitchDeg": pitch, "rollDeg": 0.0},
        "shoulderDistanceCm": None,
        "lampWeight": 0.0,
        "sunSimDeg": 30.0,
        "sunSimDirection": sun_dir,
        "sunRenderedDeg": 30.0,
        "sunRenderedDirection": sun_dir,
        "sunLux": 10.0,
        "ev100": 0.0,
        "adaptation": {"enabled": True, "method": 1, "minBrightness": -2, "maxBrightness": 4,
                       "bias": 0, "exposure": 1.0, "luminanceMax": 1.0},
        "overrides": {"forcedWeather": False, "precipitationSettled": False, "fog": True,
                      "scaleFigure": False, "pointLights": True, "spotLights": True,
                      "directionalLights": True, "engineMessages": False,
                      "rainHidden": name == "nostreaks"},
    }


class TestScriptModules(unittest.TestCase):
    def test_axis_mesh_and_water_mesh_scripts(self) -> None:
        class _StubMesh:
            def __init__(self, name: str) -> None:
                self.name = name
                self.triangles = 0

            def box(self, *_args: object, **_kwargs: object) -> None:
                self.triangles += 12

            def hull_box(self, *_args: object, **_kwargs: object) -> None:
                pass

            def add(self, _pts: object, faces: list[object], _slot: str, **_kwargs: object) -> None:
                self.triangles = len(faces) * 2

            def export(self, group: str, **_kwargs: object) -> dict[str, str]:
                return {"name": self.name, "group": group}

        manifests: list[tuple[str, list[dict[str, str]]]] = []
        with (
            mock.patch.object(meshkit, "Mesh", _StubMesh),
            mock.patch.object(meshkit, "write_manifest", side_effect=lambda g, rows: manifests.append((g, rows))),
            contextlib.redirect_stdout(io.StringIO()) as out,
        ):
            runpy.run_path(str(ENGINE_DIR / "axis_mesh.py"), run_name="axis_mesh_cov")
            runpy.run_path(str(ENGINE_DIR / "water_mesh.py"), run_name="water_mesh_cov")

        self.assertEqual([g for g, _ in manifests], ["Proof", "Engine"])
        self.assertIn("AXIS MESH OK", out.getvalue())
        self.assertIn("WATER MESH OK", out.getvalue())

    def test_collect_package_and_standalone_imports(self) -> None:
        self.assertIs(collect.main, recover.main)
        ns = runpy.run_path(str(ENGINE_DIR / "collect.py"), run_name="collect_standalone_cov")
        self.assertTrue(callable(ns["main"]))

    def test_measure_script_cli_prints_stats(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            shots = Path(tmp) / "shots"
            _save_png(shots / "low" / "SJ-01-crown__noon.png", size=(16, 16))
            cap_mod = sys.modules.get("capture")
            with (
                mock.patch.object(sys, "argv", ["measure.py", "--preset", "low", "--conditions", "noon"]),
                mock.patch.object(cap_mod if cap_mod is not None else capture, "SHOTS", shots),
                contextlib.redirect_stdout(io.StringIO()) as out,
            ):
                runpy.run_path(str(ENGINE_DIR / "measure.py"), run_name="measure_cov")
            self.assertIn("SJ-01-crown", out.getvalue())


class TestBuildCompiledTablesTestsSolidsRound(unittest.TestCase):
    def test_build_cpp_free_locked_modules_renames_locked_dll(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dll = root / "Binaries" / "Win64" / "UnrealEditor-MurimGame.dll"
            dll.parent.mkdir(parents=True)
            dll.write_bytes(b"dll")
            real_open = Path.open

            def fake_open(self_path: Path, *args: object, **kwargs: object):
                if self_path == dll:
                    raise PermissionError("in use")
                return real_open(self_path, *args, **kwargs)

            with (
                mock.patch.object(build_cpp, "ROOT", root),
                mock.patch.object(Path, "open", fake_open),
                contextlib.redirect_stdout(io.StringIO()) as out,
            ):
                build_cpp.free_locked_modules()
            self.assertFalse(dll.exists())
            locked = list((root / "Saved" / "Crossings" / "locked").glob("UnrealEditor-MurimGame-*.dll"))
            self.assertEqual(len(locked), 1)
            self.assertIn("moved locked UnrealEditor-MurimGame.dll aside", out.getvalue())

    def test_compiled_edge_paths_and_cli_main(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bin_dir = root / "Binaries" / "Win64"
            bin_dir.mkdir(parents=True)
            (bin_dir / "UnrealEditor-MurimCore.dll").write_bytes(b"core")
            (bin_dir / "UnrealEditor.modules").write_text(
                json.dumps({"Modules": {"MurimCore": "UnrealEditor-MurimCore.dll"}}),
                encoding="utf-8",
            )
            self.assertEqual(compiled.game_modules(root), "")
            self.assertEqual(compiled.changed_source_files(root, root / "missing.json"), [])

            bad_receipt = root / "list.json"
            bad_receipt.write_text("[]", encoding="utf-8")
            self.assertEqual(compiled.changed_source_files(root, bad_receipt), [])

            valid_receipt = root / "valid.json"
            valid_receipt.write_text(json.dumps({"sourceFiles": {}}), encoding="utf-8")
            self.assertEqual(compiled.changed_source_files(root, valid_receipt), [])

            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(compiled.main([str(root)]), 2)
            self.assertIn("no usable editor build receipt", out.getvalue())

            with mock.patch.object(compiled, "stale", return_value=""), contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(compiled.main([str(root)]), 0)
            self.assertIn("match the source", out.getvalue())

    def test_tables_validation_errors_and_occupied_lots(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            stage = Path(tmp)
            (stage / "Manifest").mkdir()
            (stage / "Placements").mkdir()
            (stage / "Manifest" / "00_bad.json").write_text("{corrupt", encoding="utf-8")
            (stage / "Manifest" / "01_ok.json").write_text(
                json.dumps({"meshes": [
                    {"name": "SM_Leaf", "group": "Doors"},
                    {"name": "SM_Ground", "group": "Terrain"},
                ]}),
                encoding="utf-8",
            )
            (stage / "Placements" / "00_bad.json").write_text("{corrupt", encoding="utf-8")
            (stage / "Placements" / "houses.json").write_text(
                json.dumps({"rows": [
                    {"mesh": "SM_Leaf", "at": [float("inf"), 0, 0]},
                    {"mesh": "SM_Unknown", "at": [0, 0, 0]},
                ]}),
                encoding="utf-8",
            )
            (stage / "Placements" / "lights_a.json").write_text(
                json.dumps({"rows": [{"kind": "InvalidLight", "at": [0, 0, 0]}]}), encoding="utf-8",
            )
            (stage / "Placements" / "effects_a.json").write_text(
                json.dumps({"rows": [{"kind": "InvalidFx", "at": [0, 0, 0], "extent": 50}]}), encoding="utf-8",
            )
            (stage / "Placements" / "doors_a.json").write_text(
                json.dumps({"rows": [
                    {"id": "D1", "variant": "BadVar", "leaf": "SM_Leaf", "at": [0, 0, 0]},
                    {"id": "D2", "variant": "SingleHinged", "leaf": "SM_Missing", "at": [0, 0, 0]},
                    {"id": "D3", "variant": "SingleHinged", "leaf": "SM_Leaf", "at": [0, 0, 0]},
                    {"id": "D3", "variant": "SingleHinged", "leaf": "SM_Leaf", "at": [1, 0, 0]},
                ]}),
                encoding="utf-8",
            )
            with mock.patch.object(tables, "STAGE", stage):
                rows, problems = tables.read()
                self.assertEqual(len(problems), 8)
                self.assertEqual(len(rows["doors"]), 1)
                self.assertEqual([r["mesh"] for r in rows["mesh"]], ["SM_Ground"])
                self.assertIsNone(tables.occupied_lots())
                (stage / "Placements" / "occupied.json").write_text(
                    json.dumps({"lots": ["D1-01", "D2-02"]}), encoding="utf-8",
                )
                self.assertEqual(tables.occupied_lots(), {"D1-01", "D2-02"})

    def test_tests_prints_automation_controller_errors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "Source" / "MurimGame" / "T.cpp"
            src.parent.mkdir(parents=True)
            src.write_text('IMPLEMENT_SIMPLE_AUTOMATION_TEST(FT, "Murim.T", Flags)\n', encoding="utf-8")
            log_text = (
                "LogAutomationCommandLine: Display: Found 1 automation tests based on 'Murim'\n"
                "LogAutomationController: Error: assertion failed at line 10\n"
                "LogAutomationController: Display: Test Completed. Result={Fail} Name={x} Path={Murim.T}\n"
                "LogAutomationCommandLine: Display: **** TEST COMPLETE. EXIT CODE: 0 ****\n"
            )

            def fake_run(_cmd, _cwd=None, stdout=None, **_kw):
                stdout.write(log_text)
                return types.SimpleNamespace(returncode=0)

            with (
                mock.patch.object(sj_tests, "ROOT", root),
                mock.patch.object(sj_tests, "strip_editor_litter"),
                mock.patch.object(sj_tests, "stale", return_value=""),
                mock.patch.object(sj_tests.subprocess, "run", side_effect=fake_run),
                mock.patch.object(sys, "argv", ["tests.py"]),
                contextlib.redirect_stdout(io.StringIO()) as out,
            ):
                self.assertEqual(sj_tests.main(), 1)
            self.assertIn("LogAutomationController: Error: assertion failed", out.getvalue())

    def test_solids_collision_errors_and_main(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            stage = Path(tmp)
            bad = stage / "bad.fbx"
            bad.write_bytes(b"not an fbx")
            empty = stage / "empty.fbx"
            empty.write_bytes(solids.FBX_MAGIC + (7400).to_bytes(4, "little"))
            with mock.patch.object(solids, "STAGE", stage):
                with self.assertRaisesRegex(ValueError, "binary FBX"):
                    solids.collision("SM_Bad", {"file": "bad.fbx", "collision": "hulls"})
                fake_nodes = [types.SimpleNamespace(name="Objects", children=[])]
                with (
                    mock.patch.object(solids, "_parse_fbx_nodes", return_value=fake_nodes),
                    self.assertRaisesRegex(ValueError, "does not have"),
                ):
                    solids.collision("SM_Empty", {"file": "empty.fbx", "collision": "hulls"})

        with (
            mock.patch.object(solids, "cameras", return_value=[("c1", (0, 0, 0), 10.0, ())]),
            mock.patch.object(solids, "flights", return_value=[]),
            contextlib.redirect_stdout(io.StringIO()) as out,
        ):
            with mock.patch.object(solids, "hits", return_value=[]):
                self.assertEqual(solids.main(), 0)
            with mock.patch.object(solids, "hits", return_value=[("c1", "SM_Wall", 4.2)]):
                self.assertEqual(solids.main(), 1)
        self.assertIn("4.2 cm too close to SM_Wall", out.getvalue())

    def test_round_adaptive_boards_pass_and_fail(self) -> None:
        for board_rc, expected in ((0, 0), (1, 1)):
            rcs = iter([0, board_rc])
            with (
                mock.patch.object(sys, "argv", ["round.py", "--only", "epic", "--label", "r1"]),
                mock.patch.object(sj_round.subprocess, "run", side_effect=lambda *_a, **_k: types.SimpleNamespace(returncode=next(rcs))),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                self.assertEqual(sj_round.main(), expected)


class TestRunAndRecoverAndPresets(unittest.TestCase):
    def test_run_cache_outside_digests_run_editor_and_main(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            root.mkdir()
            outside = Path(tmp) / "outside"
            outside.mkdir()
            bad_schema = root / "bad_schema.json"
            bad_schema.write_text(json.dumps({"schemaVersion": 999, "entries": {}}), encoding="utf-8")
            self.assertEqual(sj_run._load_hash_cache(bad_schema), {})
            bad_entries = root / "bad_entries.json"
            bad_entries.write_text(json.dumps({"schemaVersion": sj_run.ASSET_HASH_CACHE_SCHEMA, "entries": []}), encoding="utf-8")
            self.assertEqual(sj_run._load_hash_cache(bad_entries), {})

            file_as_dir = root / "not_a_dir"
            file_as_dir.write_bytes(b"x")
            sj_run._save_hash_cache(file_as_dir / "cache.json", {})

            city_out = outside / "L_ShuangjinCrossings.umap"
            detail_out = outside / "L_ShuangjinCrossings_Detail.umap"
            with mock.patch.multiple(sj_run, ROOT=root, CITY_MAP=root / "missing.umap", DETAIL_MAP=detail_out):
                self.assertEqual(sj_run.map_digest(), "")
            city_out.write_bytes(b"city-bytes")
            detail_out.write_bytes(b"detail-bytes")
            with mock.patch.multiple(sj_run, ROOT=root, CITY_MAP=city_out, DETAIL_MAP=detail_out):
                self.assertEqual(sj_run.map_digest(), hashlib.sha256(b"city-bytes").hexdigest())
                self.assertTrue(sj_run.assets_digest())

            with mock.patch.object(sj_run.os, "name", "posix"):
                self.assertEqual(sj_run.background_subprocess_kwargs(), {})

            logs = root / "Saved" / "Crossings" / "logs"
            logs.mkdir(parents=True)
            for lines, rc, expect in (
                (["[dcc] slot ok\n", "[SJX] SESSION COMPLETE\n"], 0, 0),
                (["LogPython: Error: boom\n"], 0, 1),
            ):
                fake_proc = mock.MagicMock()
                fake_proc.__enter__.return_value = fake_proc
                fake_proc.stdout = iter(lines)
                fake_proc.wait.return_value = rc
                with (
                    mock.patch.multiple(sj_run, ROOT=root, LOGS=logs),
                    mock.patch.object(sj_run.subprocess, "Popen", return_value=fake_proc),
                    contextlib.redirect_stdout(io.StringIO()),
                ):
                    self.assertEqual(sj_run.run_editor(["-nullrhi"], "ed.log", {}, "[SJX] SESSION COMPLETE"), expect)

    def test_run_main_parser_errors_and_map_restore(self) -> None:
        for bad_steps in ("bogus", "traversal,inspect", "inspect,relight"):
            with (
                mock.patch.object(sys, "argv", ["run.py", bad_steps]),
                contextlib.redirect_stderr(io.StringIO()),
                self.assertRaises(SystemExit),
            ):
                sj_run.main()

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            city = root / "Content" / "Maps" / "L_ShuangjinCrossings.umap"
            detail = root / "Content" / "Maps" / "L_ShuangjinCrossings_Detail.umap"
            city.parent.mkdir(parents=True)
            city.write_bytes(b"good-city")
            detail.write_bytes(b"good-detail")

            def fail_launch(*_args: object, **_kwargs: object) -> int:
                city.write_bytes(b"broken-city")
                detail.write_bytes(b"broken-detail")
                return 2

            with (
                mock.patch.multiple(sj_run, ROOT=root, CITY_MAP=city, DETAIL_MAP=detail),
                mock.patch.object(sj_run, "map_is_inspected", return_value=True),
                mock.patch.object(sj_run, "launch", side_effect=fail_launch),
                mock.patch.object(sys, "argv", ["run.py", "assemble"]),
                contextlib.redirect_stdout(io.StringIO()) as out,
            ):
                self.assertEqual(sj_run.main(), 2)
            self.assertEqual(city.read_bytes(), b"good-city")
            self.assertEqual(detail.read_bytes(), b"good-detail")
            self.assertIn("restored the last inspected map", out.getvalue())

    def test_recover_invalid_png_and_main_exit_codes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            png = Path(tmp) / "XC-low-SJ-01-crown__noon.png"
            png.write_bytes(b"not-png")
            x, y, z, yaw, pitch = recover.capture.pose("SJ-01-crown")
            game = {
                "schemaVersion": 1, "filename": png.name, "checkId": "XC-run-0",
                "effectivePreset": "Low", "graphicsQualityPreset": "Low",
                "activeUpscalerRenderer": "TSR", "screenPercentageActual": 100,
                "expectedWidth": 1920, "expectedHeight": 1080,
                "observedViewportWidth": 1920, "observedViewportHeight": 1080,
                "observedBackbufferWidth": 1920, "observedBackbufferHeight": 1080,
                "lensBlocked": False,
                "cameraPose": {"eyeXCm": x, "eyeYCm": y, "eyeZCm": z, "yawDeg": yaw, "pitchDeg": pitch, "fovDeg": 75},
                "clock": {"year": 1, "season": 0, "day": 3, "tickInDay": 21600},
                "weather": {"state": "Clear", "rain": 0, "snow": 0, "blendAlpha": 1},
                "ev100": 0.0, "sunSimDeg": 45, "sunRenderedDeg": 45, "sunLux": 10, "wetness": 0, "puddle": 0,
            }
            with mock.patch("PIL.Image.open", side_effect=SyntaxError("corrupt")), \
                    self.assertRaisesRegex(ValueError, "invalid PNG"):
                recover.check_still(png, game, "XC-run-0", "SJ-01-crown", "noon", "Low", 1920, 1080)

        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            with mock.patch.object(sys, "argv", ["recover.py"]), \
                    mock.patch.object(recover, "audit", return_value={"pairs": {}, "missing": [], "rejected": {"a.png": "bad"}, "diagnosticOnly": True}):
                self.assertEqual(recover.main(), 2)
            with mock.patch.object(sys, "argv", ["recover.py"]), \
                    mock.patch.object(recover, "audit", return_value={"pairs": {"a.png": {}}, "missing": [], "rejected": {}, "diagnosticOnly": False}):
                self.assertEqual(recover.main(), 0)
            with mock.patch.object(sys, "argv", ["recover.py"]), \
                    mock.patch.object(recover, "audit", side_effect=ValueError("no batch")), \
                    self.assertRaises(SystemExit):
                recover.main()

    def test_presets_missing_settled_corrupt_sweep_and_main_guards(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            hook = root / "hook"
            hook.mkdir()
            (root / "Saved" / "Crossings").mkdir(parents=True)
            (root / "Saved" / "Crossings" / "presets-failure-bad.json").write_text("{corrupt", encoding="utf-8")
            with (
                mock.patch.multiple(presets, ROOT=root, OUT=root / "presets", LOGS=root),
                mock.patch.object(presets.capture, "HOOK_OUT", hook),
                contextlib.redirect_stdout(io.StringIO()) as out,
            ):
                faults = presets.validate("run1")
                self.assertTrue(any("settled-Low" in f for f in faults))
                self.assertIsNone(presets.last_sweep(_valid_build()))

                with mock.patch.object(presets, "map_is_inspected", return_value=False):
                    self.assertEqual(presets.main([]), 1)
                with (
                    mock.patch.object(presets, "map_is_inspected", return_value=True),
                    mock.patch.object(presets.capture, "build_facts", return_value={"commit": "a" * 40}),
                ):
                    self.assertEqual(presets.main([]), 1)
                with (
                    mock.patch.object(presets, "map_is_inspected", return_value=True),
                    mock.patch.object(presets.capture, "build_facts", return_value=_valid_build()),
                    mock.patch.object(presets, "launch", return_value=1),
                ):
                    self.assertEqual(presets.main(["--low-control"]), 1)
            self.assertIn("no PT-35 run of this build to match", out.getvalue())


class TestAirAuditWeatherMotion(unittest.TestCase):
    def test_air_pass_end_to_end_measure_and_summarize(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            build = _valid_build()

            def fake_launch(args: list[str], log_name: str, _env: dict[str, str], success: str = "") -> int:
                stem = next(a.split("=", 1)[1] for a in args if a.startswith("-PlaytestRunId="))
                (root / log_name).write_text(f"Load map complete {air_pass.capture.MAP}\n{success}\n", encoding="utf-8")
                (root / f"{stem}.json").write_text(
                    json.dumps(_air_probe_payload(stem, "low", "rain")), encoding="utf-8",
                )
                return 0

            with (
                mock.patch.multiple(air_pass.capture, ROOT=root, SHOTS=root, HOOK_OUT=root,
                                    launch=fake_launch, map_is_inspected=lambda: True, build_facts=lambda: dict(build)),
                mock.patch.object(air_pass, "LOGS", root),
                contextlib.redirect_stdout(io.StringIO()) as out,
            ):
                self.assertEqual(air_pass.main(["--preset", "low", "--condition", "rain"]), 0)
            self.assertIn("pockets=True", out.getvalue())
            report = json.loads(next(root.rglob("report.json")).read_text(encoding="utf-8"))
            self.assertEqual(report["status"], "MEASURED")

    def test_audit_evidence_lamp_comparisons_and_cli_errors(self) -> None:
        adaptive = _lamp_row("nobloom", fixed_applied=False)
        audit_evidence.check_lamp_comparisons([adaptive])
        self.assertEqual(adaptive["comparison"], {"kind": "adaptive diagnostic only"})

        anchor = _lamp_row(None)
        wrong_ev = _lamp_row("nobloom", fixed_ev=-1.0)
        audit_evidence.check_lamp_comparisons([dict(anchor), wrong_ev])
        self.assertEqual((wrong_ev["status"], wrong_ev["reason"]), ("FAIL", "wrong lamp comparison exposure"))

        spill_diff = _lamp_row("noemission", spill=0.2)
        audit_evidence.check_lamp_comparisons([dict(anchor), spill_diff])
        self.assertEqual((spill_diff["status"], spill_diff["reason"]), ("FAIL", "lamp spill changed with emission or bloom"))

        ev_diff = _lamp_row("nobloom", ev100=-2.5)
        audit_evidence.check_lamp_comparisons([dict(anchor), ev_diff])
        self.assertEqual((ev_diff["status"], ev_diff["reason"]), ("FAIL", "lamp comparison exposure changed"))

        with contextlib.redirect_stderr(io.StringIO()):
            for argv in (
                ["--method", "packaged-offscreen"],
                ["--conditions", "noon,noon"],
                ["--build-manifest", "nonexistent_manifest_cov.json", "--views", "SJ-01-crown",
                 "--conditions", "noon", "--preset", "low"],
            ):
                with self.assertRaises(SystemExit):
                    audit_evidence.main(argv)

    def test_weather_pass_inspect_and_take_error_handling(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            stem = "XW-low-test"
            view = "SJ-05-ridge"
            wet = [0.0, 0.1, 0.3, 0.7, 1.0, 1.0, 1.0, 1.0, 0.8, 0.5, 0.2, 0.0, 0.0, 0.0]
            pool = [0.0, 0.0, 0.05, 0.3, 0.7, 1.0, 1.0, 1.0, 1.0, 0.9, 0.7, 0.4, 0.1, 0.0]
            history_all = [
                {"frameId": p + 1, "currentState": before, "targetState": after, "forcedWeather": False,
                 "tickInDay": 10000 + p * 1000, "simWetness": 0.0, "simPuddle": 0.0}
                for p, (before, after) in enumerate(weather_pass.STATES)
            ]
            base_png = _make_native_png_bytes((1920, 1080))
            for idx, (name, _ticks, phase) in enumerate(weather_pass.STOPS):
                png = folder / f"{stem}-{name}.png"
                _write_unique_png(png, base_png, name)
                meta = _weather_stop_meta(stem, idx, name, phase, wet[idx], pool[idx], history_all, view)
                png.with_suffix(".meta.json").write_text(json.dumps(meta), encoding="utf-8")

            rows: list[dict[str, object]] = []
            with contextlib.redirect_stdout(io.StringIO()):
                weather_pass.inspect(folder, stem, "low", view, rows)
            self.assertEqual(len(rows), len(weather_pass.STOPS))

            for exc, expected_status in ((audit_evidence.Mismatch("bad frame"), "FAIL"), (ValueError("broken"), "BLOCKED")):
                sub = folder / expected_status
                sub.mkdir()

                def fake_launch(args: list[str], _log: str, _env: dict[str, str], success: str = "") -> int:
                    run_stem = next(a.split("=", 1)[1] for a in args if a.startswith("-PlaytestRunId="))
                    for sname, _, _ in weather_pass.STOPS:
                        (sub / f"{run_stem}-{sname}.png").write_bytes(b"p")
                        (sub / f"{run_stem}-{sname}.meta.json").write_text("{}", encoding="utf-8")
                    return 0

                with (
                    mock.patch.multiple(weather_pass.capture, ROOT=sub, SHOTS=sub, HOOK_OUT=sub,
                                        map_is_inspected=lambda: True, build_facts=_valid_build, launch=fake_launch),
                    mock.patch.object(weather_pass, "inspect", side_effect=exc),
                    contextlib.redirect_stdout(io.StringIO()),
                    self.assertRaises(ValueError),
                ):
                    weather_pass.take("low", view, dry_run=False)
                rep = json.loads(next(sub.rglob("report.json")).read_text(encoding="utf-8"))
                self.assertEqual(rep["status"], expected_status)

    def test_motion_pass_valley_helpers_limits_and_editor_record(self) -> None:
        self.assertEqual(motion_pass.corner((1.0, 0.0, 0.0), (1.0, 0.0, 0.0)), ([], 0.0))
        with self.assertRaisesRegex(ValueError, "no distance to walk"):
            motion_pass.unit((1.0, 2.0, 3.0), (1.0, 2.0, 3.0))

        with (
            mock.patch.object(motion_pass, "route", return_value=((0, 0, 0, 0, 0), False, [[(float(i), 0.0, 0.0) for i in range(257)]])),
            self.assertRaisesRegex(ValueError, "256 waypoints"),
        ):
            motion_pass.script("gate", "low", "noon", "XM-test")

        with (
            mock.patch.object(motion_pass, "route", return_value=((0, 0, 0, 0, 0), False, [[(400000.0, 0.0, 0.0)]])),
            self.assertRaisesRegex(ValueError, "7200 frames"),
        ):
            motion_pass.script("gate", "low", "noon", "XM-test")

        with mock.patch.object(audit_evidence, "check_sky"), mock.patch.object(audit_evidence, "check_light") as cl:
            meta = {
                "clock": {"year": 1, "season": 0, "day": 3, "tickInDay": 21600, "paused": False},
                "overrides": {"fog": True, "hallLampVisible": True, "hallLampIntensity": 0.0},
            }
            motion_pass.check_environment(meta, "noon", {"frameIndex": 0, "paused": False, "tickInDay": 21600}, valley=True)
            passed_overrides = cl.call_args.args[0]["overrides"]
            self.assertNotIn("hallLampVisible", passed_overrides)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            umap = root / "Content" / "Maps" / "L_HomeValley.umap"
            ext = root / "Content" / "__ExternalActors__" / "Maps" / "L_HomeValley" / "a.uasset"
            for p in (umap, ext):
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(b"hv")
            plan = motion_pass.script("valley-still", "low", "noon", "XM-valley-1")
            folder = root / "Saved" / "PlaytestCaptures" / "crossings" / "motion" / "XM-valley-1"

            def fake_launch(_args: list[str], log_name: str, _env: dict[str, str], success: str = "") -> int:
                lp = root / "Saved" / "Crossings" / "logs" / log_name
                lp.parent.mkdir(parents=True, exist_ok=True)
                lp.write_text(f"Load map complete {motion_pass.VALLEY_MAP}\n", encoding="utf-8")
                hook = root / "Saved" / "PlaytestCaptures"
                hook.mkdir(parents=True, exist_ok=True)
                (hook / "XM-valley-1.clip.json").write_text("{}", encoding="utf-8")
                (hook / "XM-valley-1_frames").mkdir(exist_ok=True)
                return 0

            with (
                mock.patch.multiple(motion_pass.capture, ROOT=root, map_is_inspected=lambda: True,
                                    build_facts=_valid_build, launch=fake_launch),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                ev = motion_pass.record(folder, "valley-still", plan, "low", [], 10, diagnostic=False, packaged=False)
            self.assertEqual(ev, "committed build")
            self.assertTrue((folder / "XM-valley-1.clip.json").is_file())


class TestCaptureAndPackage(unittest.TestCase):
    def test_capture_helpers_sheets_and_checks(self) -> None:
        steps = capture.steps_for(["SJ-01-crown"], "noon-figure", "low")
        self.assertTrue(any(s["op"] == "scale_figure" and s["flag"] is True for s in steps))

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shots = root / "shots"
            with self.assertRaises(SystemExit):
                capture.write(root / "big.json", {"blob": "x" * (capture.MAX_SCRIPT_BYTES + 100)})

            with (
                mock.patch.multiple(capture, ROOT=root, SCRIPTS=root / "scripts", SHOTS=shots),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                capture.write_scripts()
                self.assertEqual(len(list((root / "scripts").glob("*.json"))), 9)

                p1 = shots / "low" / "SJ-01-crown__noon.png"
                p2 = shots / "low" / "wharf-hoist__noon.png"
                black = root / "black.png"
                _save_png(p1, size=(32, 18))
                _save_png(p2, size=(32, 18))
                _save_png(black, size=(16, 16), black=True)
                self.assertTrue(capture.is_black(black))
                self.assertFalse(capture.is_black(p1))

                with (
                    mock.patch.object(capture, "VIEWS", {"SJ-01-crown": capture.VIEWS["SJ-01-crown"]}),
                    mock.patch.object(capture, "STUDIES", {}),
                    mock.patch.object(capture, "CONTROLS", {}),
                ):
                    capture.condition_sheets("r1", "low")
                self.assertTrue((root / "Saved" / "Previews" / "engine" / "r1_low_noon.jpg").is_file())

                base_png = root / "tests" / "playtest" / "baselines" / "v0.2.0" / "PT-03-d1-wharves.png"
                _save_png(base_png, size=(32, 18))
                self.assertEqual(capture.port_sheet("low"), 1)
                self.assertTrue((root / "Saved" / "Previews" / "engine" / "port_v020_low.jpg").is_file())

            with mock.patch.object(capture.subprocess, "run", return_value=types.SimpleNamespace(stdout="abc\n")):
                self.assertEqual(capture.git("rev-parse", "HEAD"), "abc")

            with self.assertRaisesRegex(ValueError, "no rain or snow"):
                capture.check_controls({}, "noon", "nostreaks")
            with self.assertRaisesRegex(ValueError, "missing openDoors"):
                capture.check_doors({}, "SJ-01-crown", required=True)

            with mock.patch.object(capture, "ROOT", root):
                outside = Path(tmp).parent / "outside_script.json"
                norm = capture._normalize_prepend_scripts(["   ", root / "a" / "b.json", outside])
                self.assertEqual(norm, ["a/b.json", outside.as_posix()])

    def test_capture_motion_black_and_capture_run_branches(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            hook = root / "hook"
            shots = root / "shots"

            def motion_launch(_args, _log, _env, success=""):
                raw = hook / "XC-rain-street_frames"
                raw.mkdir(parents=True)
                for i in range(120):
                    (raw / f"frame_{i:06d}.png").write_bytes(b"p")
                capture.write(hook / "XC-rain-street.clip.json", {
                    "clipStem": "XC-rain-street", "fps": 30, "frameCount": 120,
                    "frames": [{"frameIndex": i} for i in range(120)],
                })
                return 0

            with (
                mock.patch.multiple(capture, ROOT=root, HOOK_OUT=hook, SHOTS=shots, launch=motion_launch,
                                    sheet=lambda *_a, **_k: None, is_black=lambda _p: True),
                mock.patch.object(capture.subprocess, "run"),
                contextlib.redirect_stdout(io.StringIO()) as out,
            ):
                self.assertEqual(capture.motion(["rain-street"]), 1)
            self.assertIn("checked frames are black", out.getvalue())

            build = _valid_build()
            with (
                mock.patch.multiple(capture, ROOT=root, HOOK_OUT=hook, SHOTS=shots,
                                    build_facts=lambda: dict(build), sheet=lambda *_a, **_k: None),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                # A run that stopped after the shoulder swap left its side behind. The next one starts on the right.
                section = "[/Script/MurimGame.MurimUserSettings]"
                settings = root / "Saved" / "Playtest" / "crossings_low.ini"
                settings.parent.mkdir(parents=True, exist_ok=True)
                for before, after in (
                    (None, [section, "bHeroLeftShoulder=False"]),
                    (["[Other]", "A=1", section, "HeroFovDeg=75.0", "bHeroLeftShoulder=True"],
                     ["[Other]", "A=1", section, "bHeroLeftShoulder=False", "HeroFovDeg=75.0"]),
                ):
                    if before:
                        settings.write_text("\n".join(before) + "\n", encoding="utf-8")
                    with mock.patch.object(capture, "launch", return_value=2) as started:
                        self.assertEqual(capture.capture(["SJ-01-crown"], ["noon"], "low", []), 2)
                    self.assertIn("-MurimPlaytestIni=Saved/Playtest/crossings_low.ini", started.call_args.args[0])
                    self.assertEqual(settings.read_text(encoding="utf-8").splitlines(), after)

                log_file = root / "Saved" / "Crossings" / "logs" / "capture-low.log"
                log_file.parent.mkdir(parents=True, exist_ok=True)
                log_file.write_text("Playtest script finished: FAIL\n", encoding="utf-8")
                with mock.patch.object(capture, "launch", return_value=0):
                    self.assertEqual(capture.capture(["SJ-01-crown"], ["noon"], "low", []), 1)

                log_file.write_text(f"Load map complete {capture.MAP}\n", encoding="utf-8")

                def ok_launch(_args, _log, _env, success=""):
                    for view, cond, game in (
                        ("SJ-01-crown", "rain", {"openDoors": []}),
                        ("SJ-04-open-court", "rain-nobloom", {}),
                    ):
                        png = hook / capture.shot_name(view, cond, "low")
                        _save_png(png, size=(16, 16))
                        png.with_suffix(".meta.json").write_text(json.dumps(game), encoding="utf-8")
                    return 0

                with (
                    mock.patch.object(capture, "launch", side_effect=ok_launch),
                    mock.patch("recover.check_still"),
                    mock.patch.object(capture, "check_diagnostics"),
                    mock.patch.object(capture, "record"),
                ):
                    self.assertEqual(capture.capture(["SJ-01-crown"], ["rain"], "low", []), 0)
                    # Also exercise missing-openDoors notice on SJ-04-open-court + lamp sheet path.
                    def lamp_launch(_args, _log, _env, success=""):
                        for cond in ("rain", "rain-nobloom"):
                            png = hook / capture.shot_name("SJ-04-open-court", cond, "low")
                            _save_png(png, size=(16, 16))
                            png.with_suffix(".meta.json").write_text("{}", encoding="utf-8")
                        return 0

                    with mock.patch.object(capture, "launch", side_effect=lamp_launch):
                        self.assertEqual(capture.capture(["SJ-04-open-court"], ["rain", "rain-nobloom"], "low", []), 0)

    def test_capture_main_cli_dispatch_and_errors(self) -> None:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            with mock.patch.object(capture.compiled, "stale", return_value=""), \
                    mock.patch.object(capture, "build_facts", return_value={"commit": "a"}):
                self.assertEqual(capture.resume(["SJ-01-crown"], ["noon"], ["low"], []), 1)

            for bad_argv in (
                ["capture.py", "--preset", "both"],
                ["capture.py", "--conditions", "bogus"],
                ["capture.py", "--conditions", "noon,noon"],
                ["capture.py", "--resume", "--conditions", "rain,rain-nobloom"],
            ):
                with mock.patch.object(sys, "argv", bad_argv), \
                        mock.patch.object(capture, "map_is_inspected", return_value=True), \
                        self.assertRaises(SystemExit):
                    capture.main()

            with mock.patch.object(sys, "argv", ["capture.py", "--port-sheet"]), \
                    mock.patch.object(capture, "port_sheet", return_value=0) as ps:
                self.assertEqual(capture.main(), 0)
                ps.assert_called_once()
            with mock.patch.object(sys, "argv", ["capture.py", "--write-scripts"]), \
                    mock.patch.object(capture, "write_scripts") as ws:
                self.assertEqual(capture.main(), 0)
                ws.assert_called_once()
            with mock.patch.object(sys, "argv", ["capture.py"]), \
                    mock.patch.object(capture, "map_is_inspected", return_value=False):
                self.assertEqual(capture.main(), 1)
            with mock.patch.object(sys, "argv", ["capture.py", "--motion", "rain-street"]), \
                    mock.patch.object(capture, "map_is_inspected", return_value=True), \
                    mock.patch.object(capture, "motion", return_value=0) as mt:
                self.assertEqual(capture.main(), 0)
                mt.assert_called_once_with(["rain-street"])
            with mock.patch.object(sys, "argv", ["capture.py", "--boards", "r1"]), \
                    mock.patch.object(capture, "condition_sheets") as cs:
                self.assertEqual(capture.main(), 0)
                cs.assert_called_once_with("r1", "epic")
            with tempfile.TemporaryDirectory() as tmp:
                shots = Path(tmp)
                _save_png(shots / "epic" / "a.png")
                with mock.patch.object(sys, "argv", ["capture.py", "--sheet"]), \
                        mock.patch.object(capture, "SHOTS", shots), \
                        mock.patch.object(capture, "sheet") as sh:
                    self.assertEqual(capture.main(), 0)
                    sh.assert_called_once()
            with mock.patch.object(sys, "argv", ["capture.py", "--resume", "--views", "SJ-01-crown", "--conditions", "noon"]), \
                    mock.patch.object(capture, "map_is_inspected", return_value=True), \
                    mock.patch.object(capture, "resume", return_value=0) as rs:
                self.assertEqual(capture.main(), 0)
                rs.assert_called_once()

    def test_package_archive_run_logged_tar_rollback_and_main(self) -> None:
        with mock.patch.object(package, "env_local", return_value={}), self.assertRaises(SystemExit):
            package.archive()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ddc = root / "ddc"
            with mock.patch.object(package, "env_local", return_value={"TWOM_UE_DDC_DIR": str(ddc)}):
                self.assertEqual(package.archive(), root / "archive-v0.2.22-atmosphere-dev")

            logs = root / "logs"
            with mock.patch.object(package, "LOGS", logs), contextlib.redirect_stdout(io.StringIO()):
                with mock.patch.object(package, "live_editors", return_value={123}):
                    self.assertEqual(package.run_logged(["cmd"], logs / "a.log", root), 1)
                with (
                    mock.patch.object(package, "live_editors", return_value=set()),
                    mock.patch.object(package.subprocess, "run", return_value=types.SimpleNamespace(returncode=0)) as sr,
                ):
                    self.assertEqual(package.run_logged(["tool.exe"], logs / "b.log", root), 0)
                    self.assertEqual(package.run_logged(["TheWindsOfMurim.exe"], logs / "c.log", root), 0)
                    if os.name == "nt":
                        self.assertIn("startupinfo", sr.call_args_list[0].kwargs)
                        self.assertNotIn("startupinfo", sr.call_args_list[1].kwargs)

            # verify_tar content mismatch (same size, different bytes)
            tar_path = root / "bad.tar"
            payload_file = root / "f.bin"
            payload_file.write_bytes(b"abcd")
            with tarfile.open(tar_path, "w") as bundle:
                bundle.add(payload_file, arcname="Windows/f.bin")
            with self.assertRaisesRegex(ValueError, "tar content changed"):
                package.verify_tar(tar_path, {"Windows/f.bin": [4, hashlib.sha256(b"wxyz").hexdigest()]})

            with self.assertRaisesRegex(ValueError, "missing package build commit"):
                package.check_sources({"commit": "short"})

            with (
                mock.patch.multiple(package, RECEIPT=root / "pkg.json", COMPILED=root / "cmp.json",
                                    map_is_inspected=lambda: False),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                self.assertEqual(package.build(False), 1)

            # Cook prints error/warning summary lines
            log_file = logs / "package.log"
            log_file.write_text("LogShader: Warning: sample\nBUILD SUCCESSFUL\nAutomationTool exiting with ExitCode=0\n",
                                encoding="utf-8")
            with (
                mock.patch.multiple(package, ROOT=root, LOGS=logs,
                                    env_local=lambda: {"UE_UAT": "uat", "TWOM_UE_DDC_DIR": str(ddc)},
                                    run_logged=lambda *_a, **_k: 0, strip_editor_litter=lambda: None),
                contextlib.redirect_stdout(io.StringIO()) as out,
            ):
                self.assertEqual(package.cook(root / "st", root / "ca", False, False), 0)
            self.assertIn("LogShader: Warning: sample", out.getvalue())

            # Atomic swap rollback when candidate rename fails
            target = root / "target_archive"
            (target / "Windows").mkdir(parents=True)
            sentinel = target / "Windows" / "old.txt"
            sentinel.write_text("keep", encoding="utf-8")
            real_rename = Path.rename

            def failing_rename(self_path: Path, dst: Path):
                if self_path.parent.name == "stage" and self_path.name == "Windows":
                    raise OSError("swap failed")
                return real_rename(self_path, dst)

            def fake_cook(stage_dir: Path, *_a: object) -> int:
                for rel in (package.EXE, package.PAK + ".utoc", package.PAK + ".ucas", package.PAK + ".pak",
                            package.GAME + "/Content/Data/Crossings/Atmosphere.json"):
                    fp = stage_dir / rel
                    fp.parent.mkdir(parents=True, exist_ok=True)
                    fp.write_bytes(b"{}")
                return 0

            (root / "Content" / "Data" / "Crossings").mkdir(parents=True)
            (root / "Content" / "Data" / "Crossings" / "Atmosphere.json").write_bytes(b"{}")
            (root / "TheWindsOfMurim.uproject").write_bytes(b"{}")
            (root / "Source").mkdir()
            (root / "Source" / "A.cpp").write_bytes(b"int a;\n")
            with (
                mock.patch.multiple(package, ROOT=root, RECEIPT=root / "pkg.json", COMPILED=root / "cmp.json",
                                    archive=lambda: target, map_is_inspected=lambda: True, stale=lambda _r: "",
                                    build_facts=_valid_build, cook=fake_cook, check_container=lambda *_a: None,
                                    env_local=lambda: {"UE_ROOT": "ue"}),
                mock.patch.object(Path, "rename", failing_rename),
                self.assertRaisesRegex(OSError, "swap failed"),
            ):
                package.build(False)
            self.assertTrue(sentinel.is_file())

    def test_package_main_subcommands_and_error_handling(self) -> None:
        class _NullLock:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

        with (
            mock.patch.object(package, "Lock", _NullLock),
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(io.StringIO()) as err,
        ):
            with mock.patch.object(sys, "argv", ["package.py", "build", "--skip-zen-store"]), \
                    mock.patch.object(package, "build", return_value=0) as bld:
                self.assertEqual(package.main(), 0)
                bld.assert_called_once_with(False, True, False, False)
            with mock.patch.object(sys, "argv", ["package.py", "verify"]), \
                    mock.patch.object(package, "verify") as vfy:
                self.assertEqual(package.main(), 0)
                vfy.assert_called_once_with(None)
            with mock.patch.object(sys, "argv", ["package.py", "shots", "--views", "SJ-01-crown", "--conditions", "noon", "--preset", "low"]), \
                    mock.patch.object(package, "shots", return_value=0) as sht:
                self.assertEqual(package.main(), 0)
                sht.assert_called_once_with(["SJ-01-crown"], ["noon"], "low", False)
            with mock.patch.object(sys, "argv", ["package.py", "verify"]), \
                    mock.patch.object(package, "verify", side_effect=ValueError("bad receipt")):
                self.assertEqual(package.main(), 1)
        self.assertIn("package verify failed: bad receipt", err.getvalue())


if __name__ == "__main__":
    unittest.main()
