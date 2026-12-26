"""Oblique review renders of the exported terrain with massing stand-ins:

  python tools/shuangjin/common/dcc.py blender tools/shuangjin/survey/terrain_preview.py [view ...] [--bare]
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

import bpy  # noqa: E402

from tools.shuangjin.common import preview  # noqa: E402
from tools.shuangjin.common.frame import STAGE, load_city, world_bl  # noqa: E402
from tools.shuangjin.common.meshkit import Mesh  # noqa: E402
from tools.shuangjin.survey.terrain import tiles  # noqa: E402

# eye e, s, h; target e, s, h; lens; radius of tiles loaded
VIEWS = {
    "arrival": ((-30, 350, 3.2), (140, 300, 14), 62, 420), "over_west": ((-60, 420, 150), (230, 260, 5), 62, 700),
    "over_east": ((470, 60, 120), (230, 260, 5), 62, 700), "bank_walk": ((225, 300, 4), (262, 292, 9), 70, 110),
    "bank_eye": ((236, 328, 9.2), (262, 288, 10.5), 70, 110), "headland": ((95, 560, 12), (160, 470, 16), 60, 170),
    "cove": ((70, 440, 3), (140, 432, 12), 65, 130), "terraces": ((300, 215, 45), (375, 110, 24), 60, 190),
    "lane": ((331, 238, 16.2), (372, 218, 18), 75, 90), "well": ((338, 172, 23.5), (362, 140, 25), 70, 80),
    "stair": ((232, 214, 3), (270, 206, 9), 65, 90), "north": ((118, 172, 4), (170, 120, 9), 70, 150),
    "island": ((20, 330, 30), (110, 250, 2), 60, 170), "pilgrim": ((188, 420, 11), (166, 455, 20), 70, 90),
    "lane_d6_shore": ((240.5, 383.5, 9.9), (249, 395, 11.0), 75, 60), "lane_d4_back": ((339.8, 311.3, 14.55), (302, 306, 11.6), 75, 70),
    "lane_d3_hill": ((262.3, 63.2, 16.0), (301, 35, 20.2), 75, 80), "lane_d6_climb": ((219, 449.9, 15.76), (248, 420, 12.4), 75, 70),
    "shrine": ((160, 456, 21.6), (146, 446, 22.0), 75, 50),
}


def massing(city):
    m = Mesh("Massing")
    for x in city["lots"]:
        h = 3.4 + 4.0 * (x["storeys"] - 1)
        c = world_bl(x["e"], x["s"], 0)
        base = x["gradeMin"]
        m.box((c[0], c[1], (base + x["floor"]) / 2 - .1), (x["w"] + .3, x["d"] + .3, x["floor"] - base + .2), "Stone_Rubble", -x["yaw"])
        m.box((c[0], c[1], x["floor"] + h / 2), (x["w"], x["d"], h), "Plaster_Lime", -x["yaw"])
        r = math.radians(-x["yaw"])
        R = np.array([[math.cos(r), -math.sin(r)], [math.sin(r), math.cos(r)]])
        along_w = x["roof"]["ridge"] == "w"
        L, S = (x["w"], x["d"]) if along_w else (x["d"], x["w"])
        t = math.tan(math.radians(x["roof"]["pitch"])) * (S / 2 + .6)
        inset = 0 if x["roof"]["form"] == "gable" else S * .28
        p = [(-L / 2 - .6, -S / 2 - .6, 0), (L / 2 + .6, -S / 2 - .6, 0), (L / 2 + .6, S / 2 + .6, 0), (-L / 2 - .6, S / 2 + .6, 0), (-L / 2 - .6 + inset, 0, t), (L / 2 + .6 - inset, 0, t)]
        q = []
        for a, b, z in p:
            u = np.array([a, b]) if along_w else np.array([-b, a])
            u = R @ u
            q.append((c[0] + u[0], c[1] + u[1], x["floor"] + h + z))
        m.add(q, [(0, 1, 5, 4), (2, 3, 4, 5), (1, 2, 5), (3, 0, 4), (3, 2, 1, 0)], "Tile_Roof")

    def wall(line, thick, mat, cap=0.0):
        for a, b in zip(line, line[1:]):
            pa, pb = np.array(world_bl(a[0], a[1])), np.array(world_bl(b[0], b[1]))
            d = pb - pa
            n = np.array([d[1], -d[0], 0]) / max(np.hypot(d[0], d[1]), 1e-6) * thick        # behind the face
            v = [pa + [0, 0, a[3] - .4], pb + [0, 0, b[3] - .4], pb + n + [0, 0, b[3] - .4], pa + n + [0, 0, a[3] - .4]]
            v += [pa + [0, 0, a[2] + cap], pb + [0, 0, b[2] + cap], pb + n + [0, 0, b[2] + cap], pa + n + [0, 0, a[2] + cap]]
            m.add(v, [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], mat)
    for r in city["retaining"]:
        if r["kind"] in ("garden", "retaining"):
            wall(r["line"], 0.3, "Stone_Rubble")
    for r in city["banks"]:
        if r["kind"] in ("quay", "landing"):
            wall(r["line"], 0.35, "Stone_Ashlar")
    for r in city["walls"]:
        wall(r["line"], 0.3, "Plaster_Damp")

    def deck(line, w, t, mat):
        for a, b in zip(line, line[1:]):
            pa, pb = np.array(world_bl(*a[:3])), np.array(world_bl(*b[:3]))
            d = pb - pa
            if np.hypot(d[0], d[1]) < 1e-3:
                continue
            n = np.array([-d[1], d[0], 0]) / np.hypot(d[0], d[1]) * w / 2
            v = [pa - n, pb - n, pb + n, pa + n]
            v = [x + [0, 0, .02] for x in v] + [x - [0, 0, t] for x in v]
            m.add(v, [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], mat)
    for st in city["streets"]:
        if st["kind"] != "deck":
            deck(st["points"], st["width"], 0.12, "Stone_Paver")
    for c in city["courts"]:
        p = world_bl(c["e"] + c["w"] / 2, c["s"] + c["d"] / 2, c["h"] - .065)
        m.box(p, (c["w"], c["d"], .14), "Stone_Pale")
    for cr in city["crossings"]:
        deck(cr["deck"], cr["width"] + .8, 1.2, "Stone_Ashlar")
    for p in city["piers"]:
        deck(p["line"], p["width"], 0.3, "Timber_Worn")
    return m


def main(argv):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bare = "--bare" in argv
    names = [a for a in argv if not a.startswith("--")] or list(VIEWS)
    city = load_city()
    have = {}
    for name, e, s, size in tiles():
        if any(math.dist((e + size / 2, s + size / 2), VIEWS[v][1][:2]) < VIEWS[v][3] + size * .7 for v in names):
            path = STAGE / "Meshes/Terrain" / f"{name}.fbx"
            if path.is_file():
                bpy.ops.import_scene.fbx(filepath=str(path))
                have[name] = bpy.context.selected_objects[:]
    for ob in bpy.data.objects:
        for sl in ob.material_slots:
            b = sl.material.name.split(".")[0]
            if sl.material.name != b:
                sl.material = bpy.data.materials.get(b)
    if not bare:
        massing(city).to_object()
    sea = Mesh("Sea")
    sea.add([(-4000, -4000, 0), (4000, -4000, 0), (4000, 4000, 0), (-4000, 4000, 0)], [(0, 1, 2, 3)], "Water")
    sea.to_object()
    print("tiles", len(have), flush=True)
    for v in names:
        eye, aim, lens, _ = VIEWS[v]
        preview.shoot([], ROOT / f"Saved/Previews/survey/{v}{'_bare' if bare else ''}.png", world_bl(*eye), world_bl(*aim), lens,
                      size=(1280, 720), sun=(34, 125), samples=24, ground=None)
        print("shot", v, flush=True)


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
