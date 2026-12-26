"""Export the prop library.  python tools/shuangjin/common/dcc.py blender tools/shuangjin/dressing/build_props.py [names...]"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tools.shuangjin.common.meshkit import write_manifest  # noqa: E402
from tools.shuangjin.dressing import kit  # noqa: E402
import tools.shuangjin.dressing.props  # noqa: E402,F401


def main(names):
    t, rows = time.time(), {}
    for name in names or kit.REG:
        m = kit.make(name)
        spec = kit.REG[name]
        rows.setdefault(spec["group"], []).append(m.export(spec["group"], mount=m.mount, flat=m.flat, tops=m.tops, **kit.facts(spec)))
    for group, r in rows.items():
        write_manifest(group, r, partial=bool(names))
    print(f"exported {sum(map(len, rows.values()))} props in {time.time() - t:.0f} s")


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
