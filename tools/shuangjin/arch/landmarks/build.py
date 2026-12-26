"""Build the eight landmarks. Plain Python: meshes go to a cache that dcc_job.py exports or renders inside Blender.

  python -m tools.shuangjin.arch.landmarks.build [hall teahouse ...]     build named and missing caches, or all if omitted
  python tools/shuangjin/common/dcc.py blender tools/shuangjin/arch/landmarks/dcc_job.py export|review [names]
"""
from __future__ import annotations

import importlib
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from tools.shuangjin.common import cache_data, frame  # noqa: E402

NAMES = ("den", "warehouse", "customs", "guildhall", "teahouse", "hall", "shrine", "tower")
CACHE = ROOT / "Saved" / "Landmarks" / "cache"


def one(name: str) -> str:
    t = time.time()
    L = importlib.import_module(f"tools.shuangjin.arch.landmarks.{name}").build()
    CACHE.mkdir(parents=True, exist_ok=True)
    rows = [{"mesh": m.name, "at": L.ue(0, 0, 0), "yaw": L.lot["yaw"], "owner": L.id, "cull": 0} for m in L.parts.values()]
    data = {"id": L.id, "meshes": list(L.parts.values()), "views": L.views, "grade": L.grade, "side": L.lot["door"], "floor": L.floor, "yaw": L.lot["yaw"],
            "lot": (L.lot["e"], L.lot["s"]), "tables": {"landmarks": rows, "doors_landmarks": L.doors, "lights_landmarks": L.lights, "effects_landmarks": L.effects},
            "rooms": L.record()}
    with open(CACHE / f"{name}.sjc", "wb") as fh:
        cache_data.dump(data, fh)
    tri = " ".join(f"{m.name}={m.triangles}/{len(m.hulls)}h" for m in L.parts.values())
    pk = L.pokes()
    if pk:
        print(name, "through the roof:", len(pk), pk[:14], flush=True)
    return f"{name}: {'surveyed' if L.surveyed else 'PROVISIONAL seat'} floor {L.floor:.2f} {tri} total {sum(m.triangles for m in L.parts.values())} in {time.time() - t:.1f}s"


def missing_caches() -> list[str]:
    return [n for n in NAMES if not (CACHE / f"{n}.sjc").is_file()]


def tables() -> None:
    missing = missing_caches()
    if missing:
        raise RuntimeError(f"Rebuild missing landmark caches before replacing placement tables: {missing}")
    packs = []
    for n in NAMES:
        p = CACHE / f"{n}.sjc"
        with open(p, "rb") as fh:
            packs.append(cache_data.load(fh))
    for t in ("landmarks", "doors_landmarks", "lights_landmarks", "effects_landmarks"):
        frame.write_json(frame.STAGE / "Placements" / f"{t}.json", {"schemaVersion": 1, "table": t, "rows": [r for p in packs for r in p["tables"][t]]})
    frame.write_json(frame.STAGE / "Placements" / "rooms_landmarks.json", {"schemaVersion": 1, "lots": [p["rooms"] for p in packs]})


def main(requested):
    unknown = set(requested) - set(NAMES)
    if unknown:
        raise SystemExit(f"Unknown landmarks: {sorted(unknown)}")
    names = list(dict.fromkeys(requested or NAMES))
    missing = [n for n in missing_caches() if n not in names]
    if missing:
        print("Building missing landmark caches:", ", ".join(missing), flush=True)
        names.extend(missing)
    if len(names) == 1:
        print(one(names[0]))
    else:
        with ProcessPoolExecutor(6) as ex:
            for line in ex.map(one, names):
                print(line, flush=True)
    tables()


if __name__ == "__main__":
    main(sys.argv[1:])
