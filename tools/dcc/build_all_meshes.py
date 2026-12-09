#!/usr/bin/env python3
"""Orchestrate all headless Blender 5.2 mesh builds for ARCH-004 (ART-001..ART-007).

Loads BLENDER_BIN from .env.local (never hardcodes local user paths — SP-2).
Handles WSL2 -> Windows path conversion via wslpath -w and redirects stdin from /dev/null.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Dict, List


def load_env_local(repo_root: Path) -> Dict[str, str]:
    env_map: Dict[str, str] = {}
    for candidate in (repo_root / ".env.local", repo_root.parent / "the-winds-of-murim" / ".env.local"):
        if candidate.is_file():
            for raw_line in candidate.read_text(encoding="utf-8", errors="replace").splitlines():
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                env_map[k.strip()] = v.strip().strip('"').strip("'")
            break
    return env_map


def to_tool_path(p: Path, is_windows_exe: bool) -> str:
    if is_windows_exe and shutil.which("wslpath"):
        return subprocess.check_output(["wslpath", "-w", str(p.resolve())], text=True).strip()
    return str(p.resolve())


def run_blender_script(
    blender_bin: str,
    script_path: Path,
    extra_args: List[str],
    is_win: bool,
) -> None:
    cmd = [
        blender_bin,
        "--background",
        "--factory-startup",
        "--python-exit-code",
        "1",
        "--python",
        to_tool_path(script_path, is_win),
        "--",
        *extra_args,
    ]
    print(f"[DCC] Running {script_path.name} ...")
    proc = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    if proc.returncode != 0:
        print(proc.stdout, file=sys.stderr)
        print(proc.stderr, file=sys.stderr)
        raise RuntimeError(f"Blender script failed ({proc.returncode}): {script_path.name}")
    for line in proc.stdout.splitlines():
        if line.startswith("[ART-"):
            print(f"  {line}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Build all v0.1.0 Staging/Meshes FBXs via Blender 5.2.")
    parser.add_argument("--seed", type=int, default=20260101)
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[2]
    env_local = load_env_local(repo_root)
    blender_bin = os.environ.get("BLENDER_BIN") or env_local.get("BLENDER_BIN", "")
    if not blender_bin or not Path(blender_bin).is_file():
        print("ERROR: BLENDER_BIN not found. Configure BLENDER_BIN in .env.local.", file=sys.stderr)
        return 2

    is_win = blender_bin.lower().endswith(".exe")
    dcc = repo_root / "tools" / "dcc"

    # Ensure all staging mesh subdirectories exist before wslpath conversion
    for subdir in ("Terrain", "Water", "Foliage", "Rocks"):
        (repo_root / "Staging" / "Meshes" / subdir).mkdir(parents=True, exist_ok=True)

    jobs = [
        (
            dcc / "build_horizon_ring.py",
            [
                "--output",
                to_tool_path(repo_root / "Staging/Meshes/Terrain/SM_HorizonRidgeRing.fbx", is_win),
                "--seed",
                str(args.seed),
            ],
        ),
        (
            dcc / "build_water_meshes.py",
            [
                "--vars",
                to_tool_path(repo_root / "ArtSource/Terrain/HomeValley.vars.json", is_win),
                "--h16",
                to_tool_path(repo_root / "Staging/Terrain/T_HomeValley_H16.png", is_win),
                "--output-dir",
                to_tool_path(repo_root / "Staging/Meshes/Water", is_win),
            ],
        ),
        (
            dcc / "build_deciduous_trees.py",
            [
                "--output-dir",
                to_tool_path(repo_root / "Staging/Meshes/Foliage", is_win),
                "--seed",
                str(args.seed + 2),
            ],
        ),
        (
            dcc / "build_pine_trees.py",
            [
                "--output-dir",
                to_tool_path(repo_root / "Staging/Meshes/Foliage", is_win),
                "--seed",
                str(args.seed + 3),
            ],
        ),
        (
            dcc / "build_bamboo_groves.py",
            [
                "--output-dir",
                to_tool_path(repo_root / "Staging/Meshes/Foliage", is_win),
                "--seed",
                str(args.seed + 4),
            ],
        ),
        (
            dcc / "build_groundcover.py",
            [
                "--output-dir",
                to_tool_path(repo_root / "Staging/Meshes/Foliage", is_win),
                "--seed",
                str(args.seed + 5),
            ],
        ),
        (
            dcc / "build_rocks.py",
            [
                "--output-dir",
                to_tool_path(repo_root / "Staging/Meshes/Rocks", is_win),
                "--seed",
                str(args.seed + 6),
            ],
        ),
    ]

    for script_path, extra in jobs:
        run_blender_script(blender_bin, script_path, extra, is_win)

    print("[DCC] All 17 static mesh FBXs built successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
