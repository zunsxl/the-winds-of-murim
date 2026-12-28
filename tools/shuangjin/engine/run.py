"""Run engine steps in one Unreal session and fail on any logged Python error.

  python tools/shuangjin/engine/run.py proof                         axis, winding, normal and yaw proof
  python tools/shuangjin/engine/run.py import [--groups A,B] [--names SM_x] [--force]
  python tools/shuangjin/engine/run.py assemble
  python tools/shuangjin/engine/run.py inspect
  python tools/shuangjin/engine/run.py traversal                    check the saved map after assembly
  python tools/shuangjin/engine/run.py relight,inspect               only the practical lights, in the saved map
  python tools/shuangjin/engine/run.py weather,inspect               rebuild the cloud and weather assets in place
  python tools/shuangjin/engine/run.py import,assemble,inspect       chained in one editor boot
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import uuid
from collections.abc import Iterable
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from compiled import stale  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
STEPS = {"proof": "axis_proof.py", "import": "import_assets.py", "assemble": "assemble.py", "inspect": "inspect_map.py",
         "relight": "relight.py", "traversal": "traversal.py", "weather": "sky_material.py"}
TEMPLATE = "/Engine/Maps/Templates/Template_Default"
LOGS = ROOT / "Saved/Crossings/logs"
ERROR_MARKS = ("LogPython: Error:", "Fatal error:", "Traceback (most recent call last)", "Unhandled Exception",
               "used on Nanite static mesh",  # an unsupported material draws as the grey default
               "missing usage flag Nanite!",  # UE can also warn before the first draw
               "City atmosphere rejected")  # the game would silently fall back to the old lighting
SHOW_MARKS = ("[SJX]", *ERROR_MARKS)


CITY_MAP = ROOT / "Content/Maps/L_ShuangjinCrossings.umap"
DETAIL_MAP = ROOT / "Content/Maps/L_ShuangjinCrossings_Detail.umap"
INSPECTED = ROOT / "Saved/Crossings/inspected.txt"
SHELTER = "Content/Shuangjin/Textures/T_SJ_Shelter.uasset"
ASSET_HASH_CACHE = "Saved/Crossings/asset_hash_cache.json"
ASSET_HASH_CACHE_SCHEMA = 2
LFS_POINTER_PREFIX = b"version https://git-lfs.github.com/spec/"
MIN_CACHE_BYTES = 1024


def _valid_cache_entry(entry: object) -> bool:
    return (isinstance(entry, list) and len(entry) == 4
            and type(entry[0]) is int and type(entry[1]) is int and type(entry[2]) is int
            and isinstance(entry[3], str) and len(entry[3]) == 64)


def _load_hash_cache(cache_file: Path) -> dict[str, list[int | str]]:
    try:
        data = json.loads(cache_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict) or data.get("schemaVersion") != ASSET_HASH_CACHE_SCHEMA:
        return {}
    raw = data.get("entries")
    if not isinstance(raw, dict):
        return {}
    return {k: v for k, v in raw.items() if isinstance(k, str) and _valid_cache_entry(v)}


def _save_hash_cache(cache_file: Path, entries: dict[str, list[int | str]]) -> None:
    try:
        cache_file.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(
            {"schemaVersion": ASSET_HASH_CACHE_SCHEMA, "entries": entries},
            sort_keys=True, separators=(",", ":"),
        ) + "\n"
        tmp = cache_file.with_name(f".{cache_file.name}.{os.getpid()}.{uuid.uuid4().hex[:8]}.tmp")
        tmp.write_text(payload, encoding="utf-8", newline="\n")
        try:
            os.replace(tmp, cache_file)
        except OSError:
            with contextlib.suppress(OSError):
                tmp.unlink(missing_ok=True)
    except OSError:
        pass


def cached_file_sha256(
    root: Path,
    paths: Iterable[Path],
    cache_path: Path | None = None,
    *,
    reject_lfs_pointer: bool = False,
) -> dict[str, str]:
    """Return {rel_posix: sha256} for paths under root using a stat-validated (size, mtime_ns) disk cache.

    Files smaller than MIN_CACHE_BYTES are always read directly so LFS pointers and rapid small-file writes
    never rely on cached stat tuples.
    """
    root_path = Path(root)
    cache_file = Path(cache_path) if cache_path is not None else (root_path / ASSET_HASH_CACHE)
    entries = _load_hash_cache(cache_file)
    hashes: dict[str, str] = {}
    dirty = False
    for raw_path in paths:
        path = Path(raw_path)
        rel = path.relative_to(root_path).as_posix()
        st = path.stat()
        cached = entries.get(rel) if st.st_size >= MIN_CACHE_BYTES else None
        if cached is not None and cached[0] == st.st_size and cached[1] == st.st_mtime_ns and cached[2] == st.st_ctime_ns:
            hashes[rel] = str(cached[3])
            continue
        with path.open("rb") as stream:
            is_lfs = stream.peek(64).startswith(LFS_POINTER_PREFIX)
            if reject_lfs_pointer and is_lfs:
                raise ValueError(f"unresolved Git LFS pointer: {rel}")
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        hashes[rel] = digest
        if st.st_size >= MIN_CACHE_BYTES and not is_lfs:
            entries[rel] = [st.st_size, st.st_mtime_ns, st.st_ctime_ns, digest]
            dirty = True
        elif rel in entries:
            entries.pop(rel, None)
            dirty = True
    if dirty:
        _save_hash_cache(cache_file, entries)
    return hashes


def map_digest() -> str:
    if not CITY_MAP.is_file():
        return ""
    try:
        rel = CITY_MAP.relative_to(ROOT).as_posix()
    except ValueError:
        with CITY_MAP.open("rb") as stream:
            return hashlib.file_digest(stream, "sha256").hexdigest()
    return cached_file_sha256(ROOT, [CITY_MAP])[rel]


def assets_digest() -> str:
    """Every imported mesh, material, texture and streaming sublevel the inspection depends on.

    The shelter bake comes after inspection by design.
    """
    paths: list[Path] = []
    for folder in ("Content/Shuangjin", "Content/VFX/Crossings"):
        base = ROOT / folder
        if not base.is_dir():
            continue
        for path in base.rglob("*"):
            if path.is_file() and path.suffix.lower() in (".uasset", ".uexp", ".ubulk", ".uptnl"):
                if path.relative_to(ROOT).as_posix() != SHELTER:
                    paths.append(path)
    detail_outside = False
    if DETAIL_MAP.is_file():
        try:
            DETAIL_MAP.relative_to(ROOT)
            paths.append(DETAIL_MAP)
        except ValueError:
            detail_outside = True
    hashes = cached_file_sha256(ROOT, paths) if paths else {}
    if detail_outside:
        with DETAIL_MAP.open("rb") as stream:
            hashes["Content/Maps/L_ShuangjinCrossings_Detail.umap"] = hashlib.file_digest(stream, "sha256").hexdigest()
    return hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest() if hashes else ""


def map_is_inspected() -> bool:
    """True when the last clean inspection looked at exactly the map and the assets on disk."""
    try:
        stamp = json.loads(INSPECTED.read_text(encoding="utf-8"))
        return bool(stamp["mapSha256"] and stamp["assetsSha256"]) and stamp["mapSha256"] == map_digest() \
            and stamp["assetsSha256"] == assets_digest()
    except (OSError, ValueError, KeyError, TypeError):
        return False  # also the earlier stamp, which held only the map's hash


def clean_engine_config(text: str) -> bytes:
    """The editor appends an Android file server block with a generated token to the project config. Never keep it."""
    text = re.sub(r"(?ms)^\[/Script/AndroidFileServerEditor\..*?(?=^\[|\Z)", "", text)
    return (text.rstrip("\n") + "\n").encode()  # Every other section stays as written.


def strip_editor_litter(root=None) -> None:
    path = (root or ROOT) / "Config/DefaultEngine.ini"
    if not path.is_file():
        return
    clean = clean_engine_config(path.read_text(encoding="utf-8"))
    if clean != path.read_bytes():  # It also rewrites the file with CRLF.
        path.write_bytes(clean)


def launch(args: list[str], log_name: str, env: dict[str, str], success: str = "") -> int:
    """Start Unreal through the shared queue, mirror the useful lines, and judge the run from its own output.

    Every capture and measurement starts the game here, and its evidence stands for the commit. So the modules must
    come from the source on disk. Editor steps such as import and inspect do not carry that claim.
    """
    if "-game" in args and (fault := stale(ROOT)):
        print(f"[SJX] refusing to start the game: {fault}")
        return 1
    LOGS.mkdir(parents=True, exist_ok=True)
    strip_editor_litter()  # left by a run that was killed before it could clean up
    try:
        return run_editor(args, log_name, env, success)
    finally:  # also after a crash or Ctrl+C
        strip_editor_litter()


def background_subprocess_kwargs() -> dict[str, int]:
    """Return Windows creationflags so background engine launches never flash a console window."""
    if os.name != "nt":
        return {}
    flags = getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0) | getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return {"creationflags": flags} if flags else {}


def run_editor(args: list[str], log_name: str, env: dict[str, str], success: str) -> int:
    log_path = LOGS / log_name
    cmd = [sys.executable, str(ROOT / "tools/shuangjin/common/dcc.py"), "ue", *args]
    failed, done = [], not success
    with log_path.open("w", encoding="utf-8", errors="replace") as log, subprocess.Popen(
            cmd, cwd=ROOT, env={**os.environ, **env}, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
            **background_subprocess_kwargs()) as proc:
        for line in proc.stdout:
            log.write(line)
            if any(mark in line for mark in ERROR_MARKS):
                failed.append(line.strip())
            done |= bool(success) and success in line
            if any(mark in line for mark in SHOW_MARKS) or line.startswith("[dcc]") or "LogPython: Error" in line:
                print(line.rstrip()[:240], flush=True)
        code = proc.wait()
    if failed or not done or code:
        print(f"[SJX] FAILED exit={code} errors={len(failed)} finished={done}. Log: {log_path.relative_to(ROOT)}")
        return code or 1
    print(f"[SJX] OK. Log: {log_path.relative_to(ROOT)}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("steps")
    parser.add_argument("--groups", default="")
    parser.add_argument("--names", default="")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--reconfigure", action="store_true",
                        help="update existing mesh build/collision/nav settings in place without FBX re-import")
    args = parser.parse_args()
    steps = args.steps.split(",")
    unknown = [s for s in steps if s not in STEPS]
    if unknown:
        parser.error(f"unknown step {unknown}")
    if "traversal" in steps and len(steps) != 1:
        parser.error("run traversal alone after saving the map")
    if "inspect" in steps[:-1]:
        parser.error("inspect must be the final step, after all changes")
    env = {"SJX_STEPS": ",".join(STEPS[s] for s in steps), "SJX_GROUPS": args.groups, "SJX_NAMES": args.names,
           "SJX_FORCE": "1" if args.force else "", "SJX_RECONFIGURE": "1" if args.reconfigure else "",
           "PYTHONDONTWRITEBYTECODE": "1"}
    city, kept = CITY_MAP, ROOT / "Saved/Crossings/last_good.umap"
    detail, kept_detail = DETAIL_MAP, ROOT / "Saved/Crossings/last_good_detail.umap"
    if {"assemble", "relight"} & set(steps) and map_is_inspected():
        kept.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(city, kept)
        if detail.is_file():
            shutil.copy2(detail, kept_detail)
    before = assets_digest() if steps == ["inspect"] else ""
    script = (ROOT / "tools/shuangjin/engine/session.py").as_posix()
    marker = {"traversal": "[SJX] traversal: PASS", "inspect": "[SJX] inspect: PASS"}.get(steps[-1])
    code = launch([TEMPLATE, f"-ExecutePythonScript={script}", "-unattended", "-nop4", "-nosplash", "-nosound",
                   "-RenderOffscreen", "-stdout", "-FullStdOutLogOutput"],
                  "-".join(steps) + ".log", env, success=marker or "[SJX] SESSION COMPLETE")
    if code and {"assemble", "relight"} & set(steps) and kept.is_file():
        shutil.copy2(kept, city)  # Never leave a half-built city for the next capture.
        if kept_detail.is_file():
            shutil.copy2(kept_detail, detail)
        print("[SJX] restored the last inspected map")
    if not code and "inspect" in steps:
        assets = assets_digest()
        if before and before != assets:
            print("[SJX] assets changed during the inspection, no stamp written")
            return 1
        INSPECTED.write_text(json.dumps({"mapSha256": map_digest(), "assetsSha256": assets}) + "\n", encoding="utf-8")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
