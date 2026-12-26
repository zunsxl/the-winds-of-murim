"""Run the project's Unreal automation tests through the shared queue and print an honest tally.

  python tools/shuangjin/engine/tests.py [filter] [--log name]        the default filter is Murim
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run import strip_editor_litter  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("filter", nargs="?", default="Murim")
    parser.add_argument("--log", default="tests.log")
    args = parser.parse_args()
    log = ROOT / "Saved/Crossings/logs" / args.log
    log.parent.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, str(ROOT / "tools/shuangjin/common/dcc.py"), "ue",
           f"-ExecCmds=Automation RunTests {args.filter}; Quit", "-TestExit=Automation Test Queue Empty", "-unattended",
           "-nullrhi", "-nosound", "-nosplash", "-stdout", "-FullStdOutLogOutput"]
    with log.open("w", encoding="utf-8", errors="replace") as out:
        code = subprocess.run(cmd, cwd=ROOT, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT,
                              check=False).returncode
    strip_editor_litter()
    text = log.read_text(encoding="utf-8", errors="replace")
    results = re.findall(r"Test Completed\. Result=\{(\w+)\} Name=\{([^}]*)\} Path=\{([^}]*)\}", text)
    failed = [path for result, _, path in results if result != "Success"]
    for path in failed:
        print("FAIL", path)
    for line in re.findall(r"LogAutomationController: Error: .*", text)[:60]:
        print("   ", line[:260])
    print(f"{len(results) - len(failed)} passed, {len(failed)} failed, exit {code}, log {log.relative_to(ROOT)}")
    return 0 if results and not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
