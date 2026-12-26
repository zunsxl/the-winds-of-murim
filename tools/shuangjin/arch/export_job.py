"""Runs in Blender: turns cached meshes into FBX files.  export_job.py houses <lot ids...> | doors [mesh names...]"""
import hashlib
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from tools.shuangjin.common import cache_data  # noqa: E402
from tools.shuangjin.common.meshkit import write_manifest  # noqa: E402

kind, *names = sys.argv[sys.argv.index("--") + 1:]
t, rows = time.time(), []
if kind == "houses":
    for n in names:
        data = (ROOT / os.environ.get("SJ_SHELLS", "Saved/arch/shells") / f"{n}.sjc").read_bytes()
        rows.append(cache_data.loads(data).export("Houses", owner=n, source=hashlib.md5(data).hexdigest()))
    write_manifest("Houses", rows, partial=True)
else:
    from tools.shuangjin.arch.doors import leaves
    doors = {m.name: m for m in leaves()}
    missing = set(names) - doors.keys()
    if missing:
        raise ValueError(f"Unknown door meshes: {sorted(missing)}")
    rows = [m.export("Doors", nanite=True) for name, m in doors.items() if not names or name in names]
    write_manifest("Doors", rows, partial=bool(names))
print(f"[arch] {len(rows)} {kind} in {time.time() - t:.0f} s", flush=True)
