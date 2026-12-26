"""One complete review round: data pages, import, map, tests, every capture and the boards. Stops at the first failure.

  python tools/shuangjin/engine/round.py --label round3 [--only build,tests,epic,snow,evidence,low,presets,motion]
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ENGINE = "tools/shuangjin/engine/"
SNOW = "SJ-01-crown,SJ-03-centre,SJ-05-street,market-turn,orchard-stair,overview"
STEPS = {
    "build": (["-m", "tools.shuangjin.survey.runtime_data"], [ENGINE + "run.py", "import,assemble,inspect"],
              ["tools/shuangjin/surface/run.py", "shelter"]),  # what lies under a roof, read by every material
    "tests": ([ENGINE + "tests.py", "--log", "tests_round.log"],),
    "epic": ([ENGINE + "capture.py", "--views", "all", "--conditions", "dawn,noon,rain,night"],),
    "snow": ([ENGINE + "capture.py", "--views", SNOW, "--conditions", "snow"],),
    "evidence": (
        [ENGINE + "capture.py", "--views", "SJ-02,SJ-03,SJ-05", "--conditions", "noon-nohaze,rain-nohaze,rain-nostreaks"],
        [ENGINE + "capture.py", "--views", "SJ-05", "--conditions", "rainnoon"],
        [ENGINE + "capture.py", "--views", "SJ-01-landing,SJ-03,SJ-04-hall,SJ-04-open-exit", "--conditions",
         "noon-figure,rain-figure"]),
    "low": ([ENGINE + "capture.py", "--preset", "low", "--views", "all", "--conditions", "dawn,noon,rain,night"],),
    "presets": ([ENGINE + "presets.py"],),
    "motion": ([ENGINE + "capture.py", "--motion", "all"],),
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--label", default="latest")
    parser.add_argument("--only", default=",".join(STEPS))
    args = parser.parse_args()
    for name in args.only.split(","):
        for command in STEPS[name]:
            print(f"== {name}: {' '.join(command)}", flush=True)
            if subprocess.run([sys.executable, *command], cwd=ROOT, stdin=subprocess.DEVNULL, check=False).returncode:
                print(f"ROUND STOPPED: {name} failed")
                return 1
    for preset in ("epic", "low"):
        subprocess.run([sys.executable, ENGINE + "capture.py", "--boards", args.label, "--preset", preset], cwd=ROOT,
                       check=False)
    print("ROUND DONE")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
