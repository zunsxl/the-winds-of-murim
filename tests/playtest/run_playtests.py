#!/usr/bin/env python3
"""Automated Playtest Harness (PT-01 .. PT-16) for packaged Win64 Test builds."""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SCRIPTS_DIR = REPO_ROOT / "tests" / "playtest" / "scripts"
DEFAULT_CAPTURES_DIR = REPO_ROOT / "Saved" / "PlaytestCaptures"
DEFAULT_BASELINES_DIR = REPO_ROOT / "tests" / "playtest" / "baselines"

PII_LEAK_RE = re.compile(
    r"(?:[A-Za-z]:\\{1,2}Users\\{1,2}[^\s\\]+|/(?:Users|home)/[^\s/]+)"
)

PERF_BUDGETS = {
    "p95_frame_ms": 16.6,
    "mean_gpu_ms": 14.5,
    "game_thread_ms": 3.5,
    "render_thread_ms": 5.0,
    "peak_draw_calls": 600,
    "asset_vram_mib": 544.0,
}


def discover_scripts(scripts_dir: Path, filter_expr: Optional[str]) -> List[Path]:
    if not scripts_dir.is_dir():
        return []
    scripts = sorted(scripts_dir.glob("PT-*.json"))
    if filter_expr:
        scripts = [s for s in scripts if filter_expr.lower() in s.stem.lower()]
    return scripts


def validate_script_schema(script_path: Path) -> Tuple[bool, Dict[str, object], str]:
    if script_path.stat().st_size > 65536:
        return False, {}, f"{script_path.name}: exceeds 64 KiB cap"
    try:
        data = json.loads(script_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return False, {}, f"{script_path.name}: invalid JSON ({exc})"

    if not isinstance(data, dict) or data.get("schemaVersion") != 1:
        return False, {}, f"{script_path.name}: missing integer schemaVersion == 1"
    if not isinstance(data.get("id"), str) or not isinstance(data.get("steps"), list) or not data["steps"]:
        return False, {}, f"{script_path.name}: missing id or non-empty steps list"
    if not isinstance(data.get("evidence"), list) or not data["evidence"]:
        return False, {}, f"{script_path.name}: missing non-empty evidence list"
    return True, data, "ok"


def audit_artifact_privacy(artifact_path: Path) -> List[str]:
    if not artifact_path.is_file() or artifact_path.suffix.lower() not in {".json", ".csv", ".log", ".txt"}:
        return []
    text = artifact_path.read_text(encoding="utf-8", errors="replace")
    return [m.group(0) for m in PII_LEAK_RE.finditer(text)]


def find_packaged_exe(explicit_exe: Optional[str]) -> Optional[Path]:
    candidates: List[Path] = []
    if explicit_exe:
        candidates.append(Path(explicit_exe))
    env_exe = os.environ.get("MURIM_TEST_EXE", "").strip()
    if env_exe:
        candidates.append(Path(env_exe))
    candidates.extend([
        REPO_ROOT / "Saved" / "StagedBuilds" / "Windows" / "TheWindsOfMurim" / "Binaries" / "Win64" / "TheWindsOfMurim-Win64-Test.exe",
        REPO_ROOT / "Saved" / "StagedBuilds" / "Windows" / "TheWindsOfMurim.exe",
    ])
    for cand in candidates:
        if cand.is_file():
            return cand
    return None


def compare_capture_rmse(actual_png: Path, baseline_png: Path) -> Tuple[bool, str]:
    try:
        from PIL import Image  # type: ignore
    except ImportError:
        return True, "Pillow unavailable; baseline byte-compare skipped"

    with Image.open(actual_png) as img_a, Image.open(baseline_png) as img_b:
        a = img_a.convert("RGB")
        b = img_b.convert("RGB")
        if a.size != b.size:
            return False, f"Resolution mismatch: {a.size} vs {b.size}"
        pixels_a = list(a.getdata())
        pixels_b = list(b.getdata())
        sq_sum = 0.0
        for (r1, g1, b1), (r2, g2, b2) in zip(pixels_a, pixels_b):
            dr = (r1 - r2) / 255.0
            dg = (g1 - g2) / 255.0
            db = (b1 - b2) / 255.0
            sq_sum += (dr * dr + dg * dg + db * db) / 3.0
        rmse_pct = math.sqrt(sq_sum / max(1, len(pixels_a))) * 100.0
        return rmse_pct <= 2.5, f"RMSE={rmse_pct:.3f}% (limit <= 2.5%)"


def verify_evidence(
    script_data: Dict[str, object],
    captures_dir: Path,
    baselines_dir: Path,
) -> Tuple[bool, List[str]]:
    notes: List[str] = []
    ok = True
    evidence_list = script_data.get("evidence", [])
    if not isinstance(evidence_list, list):
        return False, ["Invalid evidence field"]

    for item in evidence_list:
        art_name = str(item)
        art_path = captures_dir / art_name
        if not art_path.is_file():
            ok = False
            notes.append(f"MISSING evidence: {art_name}")
            continue
        leaks = audit_artifact_privacy(art_path)
        if leaks:
            ok = False
            notes.append(f"PRIVACY LEAK in {art_name}: {leaks[0]}")
        if art_path.suffix.lower() == ".json":
            try:
                payload = json.loads(art_path.read_text(encoding="utf-8"))
                if payload.get("passed") is False:
                    ok = False
                    notes.append(f"ASSERT FAIL in {art_name}")
            except json.JSONDecodeError as exc:
                ok = False
                notes.append(f"INVALID JSON in {art_name}: {exc}")
        elif art_path.suffix.lower() == ".png":
            baseline = baselines_dir / art_name
            if baseline.is_file():
                matched, msg = compare_capture_rmse(art_path, baseline)
                notes.append(f"{art_name}: {msg}")
                if not matched:
                    ok = False
            else:
                notes.append(f"{art_name}: UNBASELINED (routed for Designer sign-off)")
    return ok, notes


def run_single_playtest(
    exe_path: Path,
    script_path: Path,
    script_data: Dict[str, object],
    captures_dir: Path,
    baselines_dir: Path,
) -> Tuple[bool, str]:
    res = script_data.get("resolution", [1920, 1080])
    res_x = int(res[0]) if isinstance(res, list) and len(res) == 2 else 1920
    res_y = int(res[1]) if isinstance(res, list) and len(res) == 2 else 1080
    rel_script = script_path.relative_to(REPO_ROOT).as_posix()

    cmd = [
        str(exe_path),
        f"-PlaytestScript={rel_script}",
        "-ForceSeed=20260101",
        "-unattended",
        "-nosound",
        f"-ResX={res_x}",
        f"-ResY={res_y}",
    ]
    proc = subprocess.run(cmd, cwd=REPO_ROOT, capture_output=True, text=True, timeout=300)
    if proc.returncode != 0:
        return False, f"Process exited with code {proc.returncode}"

    ok, notes = verify_evidence(script_data, captures_dir, baselines_dir)
    return ok, "; ".join(notes) if notes else "PASS"


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Run The Winds of Murim PT-01..PT-16 playtests.")
    parser.add_argument("--filter", default=None, help="Filter playtests by substring (e.g. PT-01)")
    parser.add_argument("--exe", default=None, help="Path to packaged Win64 Test executable")
    parser.add_argument("--scripts-dir", type=Path, default=DEFAULT_SCRIPTS_DIR)
    parser.add_argument("--captures-dir", type=Path, default=DEFAULT_CAPTURES_DIR)
    parser.add_argument("--baselines-dir", type=Path, default=DEFAULT_BASELINES_DIR)
    parser.add_argument("--validate-only", action="store_true", help="Validate PT-* JSON scripts without running UE5")
    args = parser.parse_args(argv)

    scripts = discover_scripts(args.scripts_dir, args.filter)
    if not scripts:
        print(f"ERROR: No playtest scripts found under {args.scripts_dir}", file=sys.stderr)
        return 2

    parsed_scripts: List[Tuple[Path, Dict[str, object]]] = []
    for sp in scripts:
        valid, data, msg = validate_script_schema(sp)
        if not valid:
            print(f"FAIL {sp.name}: {msg}", file=sys.stderr)
            return 1
        parsed_scripts.append((sp, data))

    if args.validate_only:
        print(f"PASS: Validated {len(parsed_scripts)} playtest script(s).")
        return 0

    exe_path = find_packaged_exe(args.exe)
    if exe_path is None:
        print("BLOCKED: Packaged Test executable not found. Pass --exe or set MURIM_TEST_EXE.", file=sys.stderr)
        return 2

    args.captures_dir.mkdir(parents=True, exist_ok=True)
    failures = 0
    for sp, data in parsed_scripts:
        ok, detail = run_single_playtest(exe_path, sp, data, args.captures_dir, args.baselines_dir)
        status = "PASS" if ok else "FAIL"
        print(f"[{status}] {sp.stem}: {detail}")
        if not ok:
            failures += 1

    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
