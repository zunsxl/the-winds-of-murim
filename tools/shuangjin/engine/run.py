"""Run engine steps in one Unreal session and fail on any logged Python error.

  python tools/shuangjin/engine/run.py proof                         axis, winding, normal and yaw proof
  python tools/shuangjin/engine/run.py import [--groups A,B] [--names SM_x] [--force]
  python tools/shuangjin/engine/run.py assemble
  python tools/shuangjin/engine/run.py inspect
  python tools/shuangjin/engine/run.py relight,inspect               only the practical lights, in the saved map
  python tools/shuangjin/engine/run.py import,assemble,inspect       chained in one editor boot
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
STEPS = {"proof": "axis_proof.py", "import": "import_assets.py", "assemble": "assemble.py", "inspect": "inspect_map.py", "relight": "relight.py"}
TEMPLATE = "/Engine/Maps/Templates/Template_Default"
LOGS = ROOT / "Saved/Crossings/logs"
ERROR_MARKS = ("LogPython: Error:", "Fatal error:", "Traceback (most recent call last)", "Unhandled Exception",
               "used on Nanite static mesh",  # an unsupported material draws as the grey default
               "City atmosphere rejected")  # the game would silently fall back to the old lighting
SHOW_MARKS = ("[SJX]", *ERROR_MARKS)


CITY_MAP = ROOT / "Content/Maps/L_ShuangjinCrossings.umap"
INSPECTED = ROOT / "Saved/Crossings/inspected.txt"


def map_digest() -> str:
    return hashlib.sha256(CITY_MAP.read_bytes()).hexdigest() if CITY_MAP.is_file() else ""


def map_is_inspected() -> bool:
    """True when the last clean inspection looked at exactly the map on disk."""
    return bool(map_digest()) and INSPECTED.is_file() and INSPECTED.read_text(encoding="utf-8").strip() == map_digest()


def strip_editor_litter() -> None:
    """The editor appends an Android file server block with a generated token to the project config. Never keep it."""
    path = ROOT / "Config/DefaultEngine.ini"
    text = re.sub(r"(?ms)^\[/Script/AndroidFileServerEditor\..*?(?=^\[|\Z)", "", path.read_text(encoding="utf-8"))
    clean = (text.rstrip("\n") + "\n").encode()  # Every other section stays as written.
    if clean != path.read_bytes():  # It also rewrites the file with CRLF.
        path.write_bytes(clean)


def launch(args: list[str], log_name: str, env: dict[str, str], success: str = "") -> int:
    """Start Unreal through the shared queue, mirror the useful lines, and judge the run from its own output."""
    LOGS.mkdir(parents=True, exist_ok=True)
    log_path = LOGS / log_name
    cmd = [sys.executable, str(ROOT / "tools/shuangjin/common/dcc.py"), "ue", *args]
    failed, done = [], not success
    with log_path.open("w", encoding="utf-8", errors="replace") as log, subprocess.Popen(
            cmd, cwd=ROOT, env={**os.environ, **env}, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace") as proc:
        for line in proc.stdout:
            log.write(line)
            if any(mark in line for mark in ERROR_MARKS):
                failed.append(line.strip())
            done |= bool(success) and success in line
            if any(mark in line for mark in SHOW_MARKS) or line.startswith("[dcc]") or "LogPython: Error" in line:
                print(line.rstrip()[:240], flush=True)
        code = proc.wait()
    strip_editor_litter()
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
    args = parser.parse_args()
    steps = args.steps.split(",")
    unknown = [s for s in steps if s not in STEPS]
    if unknown:
        parser.error(f"unknown step {unknown}")
    env = {"SJX_STEPS": ",".join(STEPS[s] for s in steps), "SJX_GROUPS": args.groups, "SJX_NAMES": args.names,
           "SJX_FORCE": "1" if args.force else "", "PYTHONDONTWRITEBYTECODE": "1"}
    city, kept = CITY_MAP, ROOT / "Saved/Crossings/last_good.umap"
    if {"assemble", "relight"} & set(steps) and map_is_inspected():
        kept.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(city, kept)
    script = (ROOT / "tools/shuangjin/engine/session.py").as_posix()
    code = launch([TEMPLATE, f"-ExecutePythonScript={script}", "-unattended", "-nop4", "-nosplash", "-nosound",
                   "-RenderOffscreen", "-stdout", "-FullStdOutLogOutput"],
                  "-".join(steps) + ".log", env, success="[SJX] SESSION COMPLETE")
    if code and {"assemble", "relight"} & set(steps) and kept.is_file():
        shutil.copy2(kept, city)  # Never leave a half-built city for the next capture.
        print("[SJX] restored the last inspected map")
    if not code and "inspect" in steps:
        INSPECTED.write_text(map_digest() + "\n", encoding="utf-8")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
