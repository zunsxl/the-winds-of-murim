"""Runs in Blender: turns cached Mesh pickles into FBX files.  export_job.py houses <lot ids...> | doors"""
import hashlib
import os
import pickle
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from tools.shuangjin.common.meshkit import write_manifest  # noqa: E402

kind, *names = sys.argv[sys.argv.index("--") + 1:]
t, rows = time.time(), []
if kind == "houses":
    for n in names:
        data = (ROOT / os.environ.get("SJ_SHELLS", "Saved/arch/shells") / f"{n}.pkl").read_bytes()
        rows.append(pickle.loads(data).export("Houses", owner=n, source=hashlib.md5(data).hexdigest()))
    write_manifest("Houses", rows, partial=True)
else:
    from tools.shuangjin.arch.doors import leaves
    rows = [m.export("Doors", nanite=True) for m in leaves()]
    write_manifest("Doors", rows)
print(f"[arch] {len(rows)} {kind} in {time.time() - t:.0f} s", flush=True)
