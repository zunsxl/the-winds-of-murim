"""Run the project's Unreal automation tests through the shared queue and print an honest tally.

  python tools/shuangjin/engine/tests.py [filter] [--log name]        the default filter is Murim

A pass needs all of these: editor exit 0, the controller's own "TEST COMPLETE. EXIT CODE: 0" at the end of the queue,
one success for every test it found, and every matching test declared in Source among them. A crash part way fails.
The modules must be the ones build_cpp.py compiled from the source on disk, before and after the run.
With "RunTests ...; Quit" UE 5.8 leaves through that line and never prints "Automation Test Queue Empty".
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from compiled import stale  # noqa: E402
from run import ERROR_MARKS, background_subprocess_kwargs, strip_editor_litter  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]


DECLARED = re.compile(r'IMPLEMENT_\w*AUTOMATION_TEST\w*\(\s*\w+\s*,\s*(?:\w+\s*,\s*)?"([^"]+)"([^)]*)\)')


def declared(pattern, needs_rendering=False):
    """Test paths in the project source that the filter covers. This run has no renderer, so NonNullRHI tests are apart."""
    names = {name for path in (ROOT / "Source").rglob("*.cpp")
             for name, flags in DECLARED.findall(path.read_text(encoding="utf-8", errors="replace"))
             if ("NonNullRHI" in flags) == needs_rendering}
    return {name for name in names if any(part.strip().lower() in name.lower() for part in pattern.split("+"))}


def problems(text, code, expected):
    """Every reason not to trust the run, apart from the failed tests themselves."""
    done = [path for _, _, path in RESULT.findall(text)]
    found = re.findall(r"Found (\d+) automation tests? based on", text)
    faults = [f"the editor exited with {code}"] if code else []
    if "**** TEST COMPLETE. EXIT CODE: 0 ****" not in text:
        faults.append("the test queue did not finish cleanly")
    if len(found) != 1 or int(found[0]) != len(done) or len(set(done)) != len(done) or not done:
        faults.append(f"found {'/'.join(found) or 'no'} tests but completed {len(set(done))}")
    missing = sorted(name for name in expected if not any(path == name or path.startswith(name + ".") for path in done))
    if missing:
        faults.append(f"{len(missing)} declared tests did not run: {', '.join(missing[:8])}")
    faults += [f"log contains {mark!r}" for mark in ERROR_MARKS if mark in text]
    return faults


RESULT = re.compile(r"Test Completed\. Result=\{(\w+)\} Name=\{([^}]*)\} Path=\{([^}]*)\}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("filter", nargs="?", default="Murim")
    parser.add_argument("--log", default="tests.log")
    args = parser.parse_args()
    if fault := stale(ROOT):
        print("RUN NOT STARTED:", fault)
        return 1
    log = ROOT / "Saved/Crossings/logs" / args.log
    log.parent.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, str(ROOT / "tools/shuangjin/common/dcc.py"), "ue",
           f"-ExecCmds=Automation RunTests {args.filter}; Quit", "-TestExit=Automation Test Queue Empty", "-unattended",
           "-nullrhi", "-nosound", "-nosplash", "-stdout", "-FullStdOutLogOutput"]
    strip_editor_litter()  # left by a run that was killed before it could clean up
    try:
        with log.open("w", encoding="utf-8", errors="replace") as out:
            code = subprocess.run(cmd, cwd=ROOT, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT,
                                  check=False, **background_subprocess_kwargs()).returncode
    finally:
        strip_editor_litter()
    text = log.read_text(encoding="utf-8", errors="replace")
    results = RESULT.findall(text)
    failed = [path for result, _, path in results if result != "Success"]
    for path in failed:
        print("FAIL", path)
    for line in re.findall(r"LogAutomationController: Error: .*", text)[:60]:
        print("   ", line[:260])
    faults = problems(text, code, declared(args.filter))
    if fault := stale(ROOT):
        faults.append(fault)
    for name in sorted(declared(args.filter, needs_rendering=True)):
        print("not covered, needs a renderer:", name)
    for fault in faults:
        print("RUN NOT VALID:", fault)
    print(f"{len(results) - len(failed)} passed, {len(failed)} failed, exit {code}, log {log.relative_to(ROOT)}")
    return 1 if failed or faults else 0


if __name__ == "__main__":
    raise SystemExit(main())
