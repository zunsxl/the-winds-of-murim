"""One complete review round: data pages, import, map, tests, every capture and the boards. Stops at the first failure.

  python tools/shuangjin/engine/round.py --label review2 --only tests,form,shadows
  python tools/shuangjin/engine/round.py --only lamps
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ENGINE = "tools/shuangjin/engine/"
SNOW = "SJ-01-crown,SJ-03-centre,SJ-03-mid,SJ-05-street,market-turn,customs-canopy,orchard-stair,overview"
FORM = "SJ-01-landing,SJ-02-2-out,SJ-02-4-out,SJ-02-5-back,SJ-03-centre,SJ-04-court,SJ-04-open-exit"
LIFTS = ",".join(f"{hour}-staff{lift}" for hour in ("noon", "dawn", "rainnoon") for lift in (0, 10, 100))
LAMP_VIEWS = "SJ-03-centre,SJ-04-south,SJ-04-away,SJ-05-street,SJ-05-ridge"
RAIN_LAMPS = "rain,rain-noemission,rain-nolamps,rain-nobloom"
NOON_LAMPS = "noon,noon-lampson,noon-nolamps"
LAMP_RUNS = ((RAIN_LAMPS, "-2.91"), (NOON_LAMPS, "0"))


def both(views, conditions, *flags):
    return tuple([ENGINE + "capture.py", "--preset", preset, "--views", views, "--conditions", conditions, *flags]
                 for preset in ("epic", "low"))


def lamp_audits():
    """Match the fixed anchors and their controls across both presets before continuing the round."""
    batch = uuid.uuid4().hex[:12]
    return tuple([ENGINE + "audit_evidence.py", "--views", LAMP_VIEWS, "--conditions", conditions,
                  "--fixed-ev", ev, "--output", f"Saved/Crossings/lamps-{batch}-{conditions.split(',')[0]}.json"]
                 for conditions, ev in LAMP_RUNS)


STEPS = {
    "build": (["-m", "tools.shuangjin.survey.runtime_data"], [ENGINE + "run.py", "import,assemble,inspect"],
              ["tools/shuangjin/surface/run.py", "shelter"]),  # what lies under a roof, read by every material
    "tests": ([ENGINE + "tests.py", "--log", "tests_round.log"],),
    "traversal": ([ENGINE + "run.py", "traversal"],),
    "form": both(FORM, "noon-nohaze,noon,noon-figure", "--fixed-ev", "0", "--neutral"),
    "air": ([ENGINE + "air_pass.py", "--preset", "both", "--condition", "both"],),
    "return": ([ENGINE + "motion_pass.py", "--stage-a"],),
    "shadows": both("SJ-04-shadow", LIFTS, "--fixed-ev", "0"),
    "lamps": tuple(command for group, ev in LAMP_RUNS for command in both(LAMP_VIEWS, group, "--fixed-ev", ev)),
    "landings": both("tea-landing,tea-descent,SJ-04-south", "dawn,noon,rain,night"),
    "stairs": both("warehouse-climb,warehouse-return,customs-climb,customs-return", "noon,rain"),
    "shelter": both("customs-canopy,SJ-03-mid,SJ-04-open-exit", "noon,rain,rain-nostreaks"),
    "epic": ([ENGINE + "capture.py", "--views", "all", "--conditions", "dawn,noon,rain,night"],),
    "snow": both(SNOW, "snow"),
    "evidence": (both("SJ-02,SJ-03,SJ-05", "noon-nohaze,rain-nohaze,rain-nostreaks")
                 + both("SJ-05", "rainnoon")
                 + both("SJ-01-landing,SJ-03,SJ-04-hall,SJ-04-open-exit", "noon-figure,rain-figure")),
    "low": ([ENGINE + "capture.py", "--preset", "low", "--views", "all", "--conditions", "dawn,noon,rain,night"],),
    "presets": ([ENGINE + "presets.py"],),
    "weather": ([ENGINE + "weather_pass.py", "--preset", "both"],),
    "motion": ([ENGINE + "motion_pass.py", "--preset", "both", "--routes", "all"],),
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--label", default="latest")
    parser.add_argument("--only", default=",".join(STEPS))
    args = parser.parse_args()
    adaptive = set()
    for name in args.only.split(","):
        commands = STEPS[name] + (lamp_audits() if name == "lamps" else ())
        for command in commands:
            print(f"== {name}: {' '.join(command)}", flush=True)
            if subprocess.run([sys.executable, *command], cwd=ROOT, stdin=subprocess.DEVNULL, check=False).returncode:
                print(f"ROUND STOPPED: {name} failed")
                return 1
            if command[0] == ENGINE + "capture.py" and "--fixed-ev" not in command and "--neutral" not in command:
                adaptive.add(command[command.index("--preset") + 1] if "--preset" in command else "epic")
    for preset in sorted(adaptive):
        if subprocess.run([sys.executable, ENGINE + "capture.py", "--boards", args.label, "--preset", preset],
                          cwd=ROOT, check=False).returncode:
            return 1
    print("ROUND DONE")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
