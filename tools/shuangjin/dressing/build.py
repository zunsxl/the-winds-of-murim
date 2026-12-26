"""Rebuild every dressing table and check it. Run again whenever the survey, the shells or the works move.

  python -m tools.shuangjin.dressing.build           tables and checks, plain Python, about 25 minutes
  python -m tools.shuangjin.dressing.build rooms verify          only these steps, in this order
  python tools/shuangjin/common/dcc.py blender tools/shuangjin/dressing/build_props.py      the FBX library, only after a prop changes
"""
import subprocess
import sys

from tools.shuangjin.dressing import inputs

STEPS = ("library", "streets", "rooms", "lights", "verify", "verify_streets")

if __name__ == "__main__":
    inputs.freeze()
    failed = []
    for s in sys.argv[1:] or STEPS:
        print(f"== {s}", flush=True)
        if subprocess.run([sys.executable, "-m", f"tools.shuangjin.dressing.{s}"], check=False).returncode:
            failed.append(s)
            if not s.startswith("verify"):      # the later tables are built on the earlier ones
                break
    print("FAILED: " + ", ".join(failed) if failed else "all steps passed")
    late = inputs.moved()
    print(f"inputs changed during the build: {len(late)} {late[:12]}")
    raise SystemExit(bool(failed or late))
