#!/usr/bin/env python3
"""Orchestrate all headless Blender 5.2 mesh builds (30 FBXs across ART-001..008, 016..018).

Supports bounded parallel execution (--workers), selective filtering (--only), and optional
SHA-256 input-hash incremental skipping (--incremental, cache in gitignored Saved/Logs/).
Loads BLENDER_BIN from .env.local (never hardcodes local user paths — SP-2).
Handles WSL2 -> Windows path conversion via wslpath -w and redirects stdin from /dev/null.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from dcc_env import load_env_local, to_tool_path  # noqa: E402


@dataclass(frozen=True)
class DccJob:
    """Single deterministic Blender mesh generation job."""

    script_path: Path
    extra_args: Tuple[str, ...]
    input_paths: Tuple[Path, ...]
    output_dir: Path
    seed: int


def compute_job_fingerprint(repo_root: Path, job: DccJob) -> str:
    """Hash script, shared DCC helpers, declared input paths, and seed deterministically."""
    hasher = hashlib.sha256()
    hasher.update(f"seed={job.seed}\n".encode("utf-8"))
    shared = (
        job.script_path,
        repo_root / "tools" / "dcc" / "common_fbx.py",
        repo_root / "tools" / "dcc" / "dcc_common.py",
        repo_root / "tools" / "dcc" / "dcc_env.py",
        repo_root / "tools" / "terrain_spline.py",
    )
    files_to_hash: List[Path] = []
    for p in (*shared, *job.input_paths):
        if p.is_file():
            files_to_hash.append(p)
        elif p.is_dir():
            files_to_hash.extend(sorted(c for c in p.rglob("*") if c.is_file()))
    seen: set[Path] = set()
    for fp in files_to_hash:
        resolved = fp.resolve()
        if resolved in seen:
            continue
        seen.add(resolved)
        rel = fp.relative_to(repo_root).as_posix() if fp.is_relative_to(repo_root) else fp.name
        hasher.update(rel.encode("utf-8"))
        hasher.update(b"\x00")
        hasher.update(fp.read_bytes())
        hasher.update(b"\x00")
    return hasher.hexdigest()


def _load_cache(cache_path: Path) -> Dict[str, Dict[str, object]]:
    if not cache_path.is_file():
        return {}
    try:
        data = json.loads(cache_path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _save_cache(cache_path: Path, data: Dict[str, Dict[str, object]]) -> None:
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = cache_path.with_suffix(f".json.tmp.{os.getpid()}")
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, cache_path)


def _cached_outputs_present(entry: Dict[str, object], repo_root: Path) -> bool:
    outputs = entry.get("outputs")
    if not isinstance(outputs, list) or not outputs:
        return False
    return all((repo_root / str(rel)).is_file() for rel in outputs)


def run_blender_script(
    blender_bin: str,
    job: DccJob,
    is_win: bool,
) -> Tuple[str, List[str]]:
    """Execute one headless Blender script and return (script_name, ART-* summary lines)."""
    cmd = [
        blender_bin,
        "--background",
        "--factory-startup",
        "--python-exit-code",
        "1",
        "--python",
        to_tool_path(job.script_path, is_win),
        "--",
        *job.extra_args,
    ]
    proc = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    if proc.returncode != 0:
        detail = (proc.stdout + "\n" + proc.stderr).strip()
        raise RuntimeError(f"Blender script failed ({proc.returncode}): {job.script_path.name}\n{detail}")
    lines = [line for line in proc.stdout.splitlines() if line.startswith("[ART-")]
    return job.script_path.name, lines


def build_job_list(repo_root: Path, seed: int, is_win: bool) -> List[DccJob]:
    """Construct all 10 deterministic static-mesh Blender jobs with disjoint outputs."""
    dcc = repo_root / "tools" / "dcc"
    return [
        DccJob(
            dcc / "build_horizon_ring.py",
            (
                "--output",
                to_tool_path(repo_root / "Staging/Meshes/Terrain/SM_HorizonRidgeRing.fbx", is_win),
                "--cloud-output",
                to_tool_path(repo_root / "Staging/Meshes/Terrain/SM_RidgeCloudBank_01.fbx", is_win),
                "--seed",
                str(seed),
            ),
            (),
            repo_root / "Staging/Meshes/Terrain",
            seed,
        ),
        DccJob(
            dcc / "build_water_meshes.py",
            (
                "--vars",
                to_tool_path(repo_root / "ArtSource/Terrain/HomeValley.vars.json", is_win),
                "--h16",
                to_tool_path(repo_root / "Staging/Terrain/T_HomeValley_H16.png", is_win),
                "--output-dir",
                to_tool_path(repo_root / "Staging/Meshes/Water", is_win),
            ),
            (
                repo_root / "ArtSource/Terrain/HomeValley.vars.json",
                repo_root / "Staging/Terrain/T_HomeValley_H16.png",
            ),
            repo_root / "Staging/Meshes/Water",
            seed,
        ),
        DccJob(
            dcc / "build_deciduous_trees.py",
            ("--output-dir", to_tool_path(repo_root / "Staging/Meshes/Foliage", is_win), "--seed", str(seed + 2)),
            (),
            repo_root / "Staging/Meshes/Foliage",
            seed + 2,
        ),
        DccJob(
            dcc / "build_pine_trees.py",
            ("--output-dir", to_tool_path(repo_root / "Staging/Meshes/Foliage", is_win), "--seed", str(seed + 3)),
            (),
            repo_root / "Staging/Meshes/Foliage",
            seed + 3,
        ),
        DccJob(
            dcc / "build_bamboo_groves.py",
            ("--output-dir", to_tool_path(repo_root / "Staging/Meshes/Foliage", is_win), "--seed", str(seed + 4)),
            (),
            repo_root / "Staging/Meshes/Foliage",
            seed + 4,
        ),
        DccJob(
            dcc / "build_willow_trees.py",
            ("--output-dir", to_tool_path(repo_root / "Staging/Meshes/Foliage", is_win), "--seed", str(seed + 15)),
            (),
            repo_root / "Staging/Meshes/Foliage",
            seed + 15,
        ),
        DccJob(
            dcc / "build_groundcover.py",
            ("--output-dir", to_tool_path(repo_root / "Staging/Meshes/Foliage", is_win), "--seed", str(seed + 5)),
            (),
            repo_root / "Staging/Meshes/Foliage",
            seed + 5,
        ),
        DccJob(
            dcc / "build_rocks.py",
            (
                "--output-dir",
                to_tool_path(repo_root / "Staging/Meshes/Rocks", is_win),
                "--raw3d-dir",
                to_tool_path(repo_root / "ArtSource/Raw3D/Rocks", is_win),
                "--seed",
                str(seed + 6),
            ),
            (repo_root / "ArtSource/Raw3D/Rocks",),
            repo_root / "Staging/Meshes/Rocks",
            seed + 6,
        ),
        DccJob(
            dcc / "build_woodland_debris.py",
            (
                "--output-dir",
                to_tool_path(repo_root / "Staging/Meshes/Debris", is_win),
                "--raw3d-dir",
                to_tool_path(repo_root / "ArtSource/Raw3D/Debris", is_win),
                "--seed",
                str(seed + 16),
            ),
            (repo_root / "ArtSource/Raw3D/Debris",),
            repo_root / "Staging/Meshes/Debris",
            seed + 16,
        ),
        DccJob(
            dcc / "build_aquatic_flora.py",
            ("--output-dir", to_tool_path(repo_root / "Staging/Meshes/Aquatic", is_win), "--seed", str(seed + 17)),
            (),
            repo_root / "Staging/Meshes/Aquatic",
            seed + 17,
        ),
    ]


def filter_jobs(jobs: Sequence[DccJob], only_csv: str) -> List[DccJob]:
    """Filter job list by comma-separated script stems (e.g. build_rocks,build_water_meshes)."""
    if not only_csv.strip():
        return list(jobs)
    wanted = {tok.strip().removesuffix(".py") for tok in only_csv.split(",") if tok.strip()}
    known = {j.script_path.stem for j in jobs}
    unknown = sorted(wanted - known)
    if unknown:
        raise ValueError(f"Unknown --only script(s): {unknown}. Valid: {sorted(known)}")
    return [j for j in jobs if j.script_path.stem in wanted]


def _default_workers(repo_root: Path) -> int:
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))
    from tools.shuangjin.common.dcc import host_tool_limit
    return min(host_tool_limit(root=repo_root), max(1, os.cpu_count() or 2))


def main(argv: Sequence[str] | None = None) -> int:
    repo_root = Path(__file__).resolve().parents[2]
    default_workers = _default_workers(repo_root)
    parser = argparse.ArgumentParser(description="Build Staging/Meshes FBXs in parallel via Blender 5.2.")
    parser.add_argument("--seed", type=int, default=20260101)
    parser.add_argument("--workers", type=int, default=default_workers, help=f"Parallel Blender workers (default: {default_workers})")
    parser.add_argument("--only", default="", help="Optional comma-separated script stems to build")
    parser.add_argument("--incremental", action="store_true", help="Skip jobs whose SHA-256 input fingerprint is unchanged")
    args = parser.parse_args(argv)

    env_local = load_env_local(repo_root)
    blender_bin = os.environ.get("BLENDER_BIN") or env_local.get("BLENDER_BIN", "")
    if not blender_bin or not Path(blender_bin).is_file():
        print("ERROR: BLENDER_BIN not found. Configure BLENDER_BIN in .env.local.", file=sys.stderr)
        return 2

    is_win = blender_bin.lower().endswith(".exe")
    for subdir in ("Terrain", "Water", "Foliage", "Rocks", "Debris", "Aquatic"):
        (repo_root / "Staging" / "Meshes" / subdir).mkdir(parents=True, exist_ok=True)

    jobs = filter_jobs(build_job_list(repo_root, args.seed, is_win), args.only)
    cache_path = repo_root / "Saved" / "Logs" / "dcc_cache.json"
    cache = _load_cache(cache_path) if args.incremental else {}

    to_run: List[Tuple[DccJob, str]] = []
    skipped = 0
    for job in jobs:
        fp = compute_job_fingerprint(repo_root, job) if args.incremental else ""
        entry = cache.get(job.script_path.stem)
        if args.incremental and isinstance(entry, dict) and entry.get("fingerprint") == fp and _cached_outputs_present(entry, repo_root):
            print(f"[DCC] Skipping {job.script_path.name} (unchanged fingerprint)")
            skipped += 1
            continue
        to_run.append((job, fp))

    workers = max(1, min(args.workers, len(to_run))) if to_run else 1
    results: Dict[str, List[str]] = {}
    if to_run:
        print(f"[DCC] Running {len(to_run)} Blender job(s) with workers={workers} (skipped={skipped})...")
        with ThreadPoolExecutor(max_workers=workers) as pool:
            fmap = {pool.submit(run_blender_script, blender_bin, job, is_win): (job, fp) for job, fp in to_run}
            for fut in as_completed(fmap):
                job, fp = fmap[fut]
                name, lines = fut.result()
                results[name] = lines
                if args.incremental:
                    fbx_files = sorted(
                        p.relative_to(repo_root).as_posix()
                        for p in job.output_dir.glob("*.fbx")
                    )
                    cache[job.script_path.stem] = {"fingerprint": fp, "outputs": fbx_files}

    for job, _ in to_run:
        print(f"[DCC] Completed {job.script_path.name}")
        for line in results.get(job.script_path.name, ()):
            print(f"  {line}")

    if args.incremental and to_run:
        _save_cache(cache_path, cache)

    print(f"[DCC] Static mesh FBX build finished (ran={len(to_run)}, skipped={skipped}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
