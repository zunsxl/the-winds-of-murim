"""Compile the editor target. Holds the shared queue so no editor of this checkout has the modules loaded.

  python tools/shuangjin/engine/build_cpp.py [--fresh]

A clean build leaves Saved/Crossings/editor_build.json, the receipt that ties the modules to the source (compiled.py).
Unreal's build tool goes by file times, so it can skip a changed file that carries an old time. If the source differs
from the last receipt and the modules do not, there is no new receipt. --fresh gives every source file the present
time first, so that all of them compile. Identical modules are then a real result.
"""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from tools.shuangjin.common.dcc import (  # noqa: E402
    Lock,
    background_creationflags,
    env_local,
    resolve_ddc_dir,
    uba_cache_endpoint,
)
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


def touch_changed_sources(root: Path, last: Path) -> list[Path]:
    """Give only changed Source/ files the present time so UBT recompiles them without a cold --fresh build."""
    changed = compiled.changed_source_files(root, receipt_path=last)
    for path in changed:
        if path.is_file():
            os.utime(path)
    return changed


def compiler_skipped(last, after) -> bool:
    """True when the inputs differ from the last proven build and yet its very modules are still there."""
    try:
        proven = json.loads(last.read_text(encoding="utf-8"))
        return proven["modulesSha256"] == after["modulesSha256"] and any(
            proven[key] != after[key] for key in ("sourceSha256", "projectSha256"))
    except (OSError, ValueError, KeyError, TypeError):
        return False  # Nothing to compare with, as on a new checkout.


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--fresh", action="store_true", help="give every source file the present time, so all compile")
    args = parser.parse_args(argv)
    env = env_local()
    batch = Path(env["UE_ROOT"]) / "Engine/Build/BatchFiles/Build.bat"
    receipt = ROOT / compiled.RECEIPT
    last = receipt.with_name("editor_build_last.json")  # the last proven pair, kept while no receipt is valid
    with Lock():
        if receipt.is_file():
            os.replace(receipt, last)  # A failed build may leave some new modules behind.
        free_locked_modules()
        if args.fresh:
            for path in (ROOT / "Source").rglob("*"):
                if path.is_file():
                    os.utime(path)
        elif last.is_file():
            touched = touch_changed_sources(ROOT, last)
            if touched:
                print(f"touched {len(touched)} changed source file(s)")
        before = compiled.identity(ROOT)
        flags = background_creationflags(no_window=True)
        run_kwargs = {"creationflags": flags} if flags else {}
        cmd = [
            str(batch), "TheWindsOfMurimEditor", "Win64", "Development",
            f"-Project={ROOT / 'TheWindsOfMurim.uproject'}", "-WaitMutex", "-NoHotReload",
            "-AllCores", "-EnableUHTInputCache",
        ]
        if cache_ep := uba_cache_endpoint(env.get("UE_ROOT"), resolve_ddc_dir(env, ROOT)):
            cmd.extend([f"-UBACache={cache_ep}", "-UBAWriteCache"])
        done = subprocess.run(cmd,
                              stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", check=False,
                              **run_kwargs)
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
        if not args.fresh and compiler_skipped(last, after):
            print("the source changed but the modules did not, so the compiler may have skipped a file with an old time. "
                  "No receipt written. Run build_cpp.py --fresh.")
            return 1
        receipt.parent.mkdir(parents=True, exist_ok=True)
        temporary = receipt.with_suffix(".new")
        temporary.write_text(json.dumps(after, indent=1) + "\n", encoding="utf-8", newline="\n")
        os.replace(temporary, receipt)
        print(f"receipt {receipt.relative_to(ROOT).as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
