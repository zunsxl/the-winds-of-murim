"""Rebuild every dressing table and check it. Run again whenever the survey, the shells or the works move.

  python -m tools.shuangjin.dressing.build           tables and checks, plain Python, about 25 minutes
  python -m tools.shuangjin.dressing.build update [sites...]    keeps every outdoor site that still holds, composes the others again
  python -m tools.shuangjin.dressing.build rooms verify          only these steps, in this order
  python tools/shuangjin/common/dcc.py blender tools/shuangjin/dressing/build_props.py      the FBX library, only after a prop changes
"""
import subprocess
import sys

from tools.shuangjin.dressing import inputs

UPDATE = ("streets --update", "rooms", "lights", "interior_lights", "verify", "verify_streets")      # after small changes to ground, walls or a few houses
STEPS = ("library", "streets", "rooms", "lights", "interior_lights", "verify", "verify_streets")

if __name__ == "__main__":
    inputs.freeze()
    failed = []
    steps = sys.argv[1:] or STEPS
    if steps[0] == "update":                    # what follows are sites whose recipe or mark changed: Yard_Quay, D1-08_Front, Ground_8_10
        steps = (" ".join((UPDATE[0], *steps[1:])), *UPDATE[1:])
    for s in steps:
        print(f"== {s}", flush=True)
        if subprocess.run([sys.executable, "-m", *f"tools.shuangjin.dressing.{s}".split()], check=False).returncode:
            failed.append(s)
            if not s.startswith("verify"):      # the later tables are built on the earlier ones
                break
    print("FAILED: " + ", ".join(failed) if failed else "all steps passed")
    late = inputs.moved()
    print(f"inputs changed during the build: {len(late)} {late[:12]}")
    raise SystemExit(bool(failed or late))
