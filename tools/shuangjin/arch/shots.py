"""Assemble cached shells on their real lots and queue review renders.

  python tools/shuangjin/arch/shots.py <job name> <lot ids comma separated> <shot>...
Shot: out:eyeE,eyeS,eyeH:targetE,targetS,targetH[:lens]   plan metres and metres above the first lot's floor, or
      out:@lot:x,y,z:tx,ty,tz[:lens]                      metres in that lot's entrance frame (door faces -y)
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from tools.shuangjin.arch.geo import Fast, rz  # noqa: E402
from tools.shuangjin.arch.houses import ROT  # noqa: E402
from tools.shuangjin.common import cache_data, frame  # noqa: E402


def main(name, ids, *shots):
    """A job name starting with "soft" uses the numpy rasteriser and skips the Blender queue."""
    city = {q["id"]: q for q in frame.load_city()["lots"]}
    ids = ids.split(",")
    ref = city[ids[0]]
    o = np.array([ref["e"], -ref["s"], ref["floor"]])
    pos = lambda q: np.array([q["e"], -q["s"], q["floor"]]) - o
    meshes = []
    for i in ids:
        q = city[i]
        m = Fast(f"R_{i}")
        m.merge(cache_data.loads((ROOT / f"Saved/arch/shells/{i}.sjc").read_bytes()), pos(q), -q["yaw"], hulls=False)
        meshes.append(m)
        b = max(q["w"], q["d"]) / 2 + 5                      # a flat pad at local grade
        g = Fast(f"G_{i}")
        g.box(pos(q) + [0, 0, min(q["grade"].values()) - q["floor"] - .26], (2 * b, 2 * b, .5), "Stone_Paver", -q["yaw"])
        meshes.append(g)
    out = []
    for s in shots:
        f = s.split(":")
        if f[1].startswith("@"):
            q = city[f[1][1:]]
            r = rz(-q["yaw"]) @ rz(ROT[q["door"]])
            e, t = (pos(q) + r @ np.array([float(v) for v in p.split(",")]) for p in f[2:4])
            rest = f[4:]
        else:
            e, t = (np.array([float(p.split(",")[0]), -float(p.split(",")[1]), 0]) - [o[0], o[1], o[2] - float(p.split(",")[2])] for p in f[1:3])
            rest = f[3:]
        out.append(dict(out=str(ROOT / f"Saved/Previews/arch/{f[0]}.png"), eye=tuple(e), target=tuple(t), lens_deg=float(rest[0]) if rest else 65.0, ground=None, samples=24,
                        sun=(48, float(rest[1]) if len(rest) > 1 else 35), size=(1280, 720)))
    if name.startswith("soft"):
        from tools.shuangjin.arch import softview
        data = softview.soup(meshes)
        for q in out:
            softview.render(None, q["out"], q["eye"], q["target"], q["lens_deg"], q["size"], q["sun"], data=data, expose="expose" in name)
        return
    p = ROOT / f"Saved/arch/{name}.sjc"
    p.write_bytes(cache_data.dumps({"meshes": meshes, "shots": out}))
    r = subprocess.run([sys.executable, str(ROOT / "tools/shuangjin/common/dcc.py"), "blender", str(ROOT / "tools/shuangjin/arch/lookdev.py"), str(p)], capture_output=True, text=True)
    print(r.returncode, "\n".join(q for q in (r.stdout + r.stderr).splitlines() if "Error" in q or "rror:" in q)[-800:])


if __name__ == "__main__":
    main(*sys.argv[1:])
