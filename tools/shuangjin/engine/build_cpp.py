"""Compile the editor target. Holds the shared queue so no editor of this checkout has the modules loaded.

  python tools/shuangjin/engine/build_cpp.py

A clean build leaves Saved/Crossings/editor_build.json, the receipt that ties the modules to the source (compiled.py).
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from tools.shuangjin.common.dcc import Lock, env_local  # noqa: E402
from tools.shuangjin.engine import compiled  # noqa: E402


def free_locked_modules():
    """An editor that died badly can keep a module mapped. Windows still lets the file be renamed out of the way."""
    for module in (ROOT / "Binaries/Win64").glob("UnrealEditor-Murim*.dll"):
        try:
            with module.open("r+b"):
                pass
        except PermissionError:
            aside = ROOT / "Saved/Crossings/locked" / f"{module.stem}-{time.time_ns()}.dll"
            aside.parent.mkdir(parents=True, exist_ok=True)
            module.rename(aside)
            print(f"moved locked {module.name} aside")


def main() -> int:
    batch = Path(env_local()["UE_ROOT"]) / "Engine/Build/BatchFiles/Build.bat"
    receipt = ROOT / compiled.RECEIPT
    with Lock():
        receipt.unlink(missing_ok=True)  # A failed build may leave some new modules behind.
        free_locked_modules()
        before = compiled.identity(ROOT)
        done = subprocess.run([str(batch), "TheWindsOfMurimEditor", "Win64", "Development",
                               f"-Project={ROOT / 'TheWindsOfMurim.uproject'}", "-WaitMutex", "-NoHotReload"],
                              stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", check=False)
        for line in done.stdout.splitlines():
            if any(mark in line for mark in ("error", "warning", "Result:", "Total execution", "fatal")):
                print(line)
        if done.returncode:
            return done.returncode
        after = compiled.identity(ROOT)
        if any(before[key] != after[key] for key in ("sourceSha256", "projectSha256")):
            print("Source changed during the build, no receipt written. Run it again.")
            return 1
        if not after["modulesSha256"]:
            print("the build succeeded but its modules are not all there, no receipt written")
            return 1
        receipt.parent.mkdir(parents=True, exist_ok=True)
        temporary = receipt.with_suffix(".new")
        temporary.write_text(json.dumps(after, indent=1) + "\n", encoding="utf-8")
        os.replace(temporary, receipt)
        print(f"receipt {receipt.relative_to(ROOT).as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
