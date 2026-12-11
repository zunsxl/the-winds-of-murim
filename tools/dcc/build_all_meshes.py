#!/usr/bin/env python3
"""Orchestrate all headless Blender 5.2 mesh builds for ARCH-004 (v0.1.1 — 30 FBXs across ART-001..008, 016..018).

Loads BLENDER_BIN from .env.local (never hardcodes local user paths — SP-2).
Handles WSL2 -> Windows path conversion via wslpath -w and redirects stdin from /dev/null.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path
from typing import List

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from dcc_env import load_env_local, to_tool_path  # noqa: E402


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
    parser = argparse.ArgumentParser(description="Build all 30 v0.1.1 Staging/Meshes FBXs via Blender 5.2.")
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
    for subdir in ("Terrain", "Water", "Foliage", "Rocks", "Debris", "Aquatic"):
        (repo_root / "Staging" / "Meshes" / subdir).mkdir(parents=True, exist_ok=True)

    jobs = [
        (
            dcc / "build_horizon_ring.py",
            [
                "--output",
                to_tool_path(repo_root / "Staging/Meshes/Terrain/SM_HorizonRidgeRing.fbx", is_win),
                "--cloud-output",
                to_tool_path(repo_root / "Staging/Meshes/Terrain/SM_RidgeCloudBank_01.fbx", is_win),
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
            dcc / "build_willow_trees.py",
            [
                "--output-dir",
                to_tool_path(repo_root / "Staging/Meshes/Foliage", is_win),
                "--seed",
                str(args.seed + 15),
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
                "--raw3d-dir",
                to_tool_path(repo_root / "ArtSource/Raw3D/Rocks", is_win),
                "--seed",
                str(args.seed + 6),
            ],
        ),
        (
            dcc / "build_woodland_debris.py",
            [
                "--output-dir",
                to_tool_path(repo_root / "Staging/Meshes/Debris", is_win),
                "--raw3d-dir",
                to_tool_path(repo_root / "ArtSource/Raw3D/Debris", is_win),
                "--seed",
                str(args.seed + 16),
            ],
        ),
        (
            dcc / "build_aquatic_flora.py",
            [
                "--output-dir",
                to_tool_path(repo_root / "Staging/Meshes/Aquatic", is_win),
                "--seed",
                str(args.seed + 17),
            ],
        ),
    ]

    for script_path, extra in jobs:
        run_blender_script(blender_bin, script_path, extra, is_win)

    print("[DCC] All 30 static mesh FBXs built successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
