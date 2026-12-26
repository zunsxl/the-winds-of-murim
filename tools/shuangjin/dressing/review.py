"""Blender review plates of rooms and streets, from the same cached meshes and placements the engine receives.

  python tools/shuangjin/common/dcc.py blender tools/shuangjin/dressing/review.py room:D4-12_R2:0 street:lantern=D4-34,6 sheet:Trade ...
"""
import json
import math
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
import bpy  # noqa: E402

from tools.shuangjin.common import cache_data, preview  # noqa: E402

OUT = ROOT / "Saved/Previews/dressing/plates"
DATA = {}


def obj(key, mesh):
    if key not in DATA:
        ob = mesh.to_object()
        DATA[key] = ob.data
        bpy.data.objects.remove(ob)
    return DATA[key]


def put(key, mesh, at, yaw, scale=1.0):
    ob = bpy.data.objects.new(key, obj(key, mesh))
    ob.location = at
    ob.rotation_euler = (0, 0, -math.radians(yaw))
    ob.scale = scale if isinstance(scale, (tuple, list)) else (scale,) * 3
    bpy.context.scene.collection.objects.link(ob)
    return ob


def lamp(at, power, r=.12, col=(1, .56, .26)):
    li = bpy.data.lights.new("p", "POINT")
    li.energy, li.color, li.shadow_soft_size = power, col, r
    ob = bpy.data.objects.new("p", li)
    ob.location = at
    bpy.context.scene.collection.objects.link(ob)


def clear():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)


def glow():
    for name, e in (("Paper_Lantern", 2.2), ("Paper_Lantern_Red", 1.8), ("Ember", 6)):
        m = bpy.data.materials.get(name)
        if m:
            m.use_nodes = True
            b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
            b.inputs["Emission Color"].default_value = (*preview.TONES[name], 1)
            b.inputs["Emission Strength"].default_value = e


def main(args):
    plates = json.loads((ROOT / "Saved/dressing/plates.json").read_text(encoding="utf-8"))
    for a in args:
        p = plates[a]
        clear()
        for key, path, at, yaw, scale in p["parts"]:
            if key not in DATA:
                m = cache_data.loads((ROOT / path).read_bytes()) if path else None
                m = m[1] if isinstance(m, tuple) else m["mesh"] if isinstance(m, dict) else m
            put(key, m if key not in DATA else None, at, yaw, scale)
        for at, w in p["lamps"]:
            lamp(at, w)
        glow()
        preview.shoot([], OUT / f"{p['name']}.png", p["eye"], p["target"], p["lens"], (1280, 760), sun=tuple(p["sun"]), samples=p.get("samples", 40), ground=None)
        print("plate", p["name"], flush=True)


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:])
