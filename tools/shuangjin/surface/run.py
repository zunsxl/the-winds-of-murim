"""Run surface steps in one Unreal session, queued through common/dcc.py.

  python tools/shuangjin/surface/run.py import,materials            build the library
  python tools/shuangjin/surface/run.py shelter                     after every assembly: what lies under a roof
  python tools/shuangjin/surface/run.py city --states rain --views SJ-03-mid,market-turn   material review in the real map
  python tools/shuangjin/surface/run.py swatches [--states dry,rain,night,snow] [--views wall,balls]
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from tools.shuangjin.engine.run import strip_editor_litter  # noqa: E402

STEPS = ("import", "materials", "swatches", "shelter", "city")
BAD = ("LogPython: Error:", "Fatal error:", "Traceback (most recent call last)", "[SM6]", "Failed to compile Material")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("steps")
    ap.add_argument("--states", default="")
    ap.add_argument("--views", default="")
    ap.add_argument("--quality", default="", choices=("", "low"), help="low renders at the Low preset and times the ground master")
    ap.add_argument("--only", default="", help="comma separated masters to rebuild")
    ap.add_argument("--hold", default="0", help="idle seconds to keep the editor for steps written to Saved/Crossings/surface.cmd")
    a = ap.parse_args()
    steps = a.steps.split(",")
    if set(steps) - set(STEPS):
        ap.error(f"steps are {', '.join(STEPS)}")
    env = {**os.environ, "SJS_STEPS": ",".join(steps), "SJS_STATES": a.states, "SJS_VIEWS": a.views, "SJS_ONLY": a.only, "SJS_HOLD": a.hold, "SJS_QUALITY": a.quality,
           "PYTHONDONTWRITEBYTECODE": "1"}
    log = ROOT / "Saved/Crossings/logs" / f"surface-{a.steps.replace(',', '-')}.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    script = (ROOT / "tools/shuangjin/surface/session.py").as_posix()
    cmd = [sys.executable, str(ROOT / "tools/shuangjin/common/dcc.py"), "ue", "/Engine/Maps/Templates/Template_Default",
           f"-ExecutePythonScript={script}", "-unattended", "-nop4", "-nosplash", "-nosound", "-stdout", "-FullStdOutLogOutput",
           "-RenderOffscreen"]
    bad, done = [], False
    with log.open("w", encoding="utf-8", errors="replace") as out, subprocess.Popen(
            cmd, cwd=ROOT, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            encoding="utf-8", errors="replace") as proc:
        for line in proc.stdout:
            out.write(line)
            done |= "[SJS] SESSION COMPLETE" in line
            if "[SJS] M_SJ_" in line and ": PS " in line:          # the finished master compiled, so its half-built states do not count
                name = line.split("[SJS] ")[1].split(":")[0]
                bad = [b for b in bad if f"{name}." not in b]
            if any(b in line for b in BAD):
                bad.append(line)
            if "[SJS]" in line or "LogPython: Error" in line or line.startswith("[dcc]"):
                print(line.rstrip()[:400], flush=True)
        code = proc.wait()
    strip_editor_litter()
    for line in bad[:12]:
        print(line.rstrip()[:400])
    print(f"[SJS] {'OK' if done and not bad else 'FAILED'} exit={code} log={log.relative_to(ROOT)}")
    return 0 if done and not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
