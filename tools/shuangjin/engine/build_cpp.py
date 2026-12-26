"""Compile the editor target. Holds the shared queue so no editor of this checkout has the modules loaded.

  python tools/shuangjin/engine/build_cpp.py
"""
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from tools.shuangjin.common.dcc import Lock, env_local  # noqa: E402

batch = Path(env_local()["UE_ROOT"]) / "Engine/Build/BatchFiles/Build.bat"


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


with Lock():
    free_locked_modules()
    done = subprocess.run([str(batch), "TheWindsOfMurimEditor", "Win64", "Development",
                           f"-Project={ROOT / 'TheWindsOfMurim.uproject'}", "-WaitMutex", "-NoHotReload"],
                          stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", check=False)
for line in done.stdout.splitlines():
    if any(mark in line for mark in ("error", "warning", "Result:", "Total execution", "fatal")):
        print(line)
raise SystemExit(done.returncode)
