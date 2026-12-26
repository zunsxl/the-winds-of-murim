"""Read a rig in Blender and write its joints (JSON) and skinned mesh (NPZ) for the NumPy tools. Changes nothing.

  python tools/shuangjin/common/dcc.py blender tools/dcc/hero/animation/dump_rig.py <rig.blend> <output folder>
"""
import json
import sys
from pathlib import Path

import bpy
import numpy as np

SOURCE_JOINTS = 89


def colours(mesh, vertex_slot):
    """One colour per vertex from the base colour map, for previews only."""
    n = len(mesh.vertices)
    out = np.full((n, 3), .6, "f4")
    loops = np.empty(len(mesh.loops), "i4")
    mesh.loops.foreach_get("vertex_index", loops)
    uv = np.empty(len(mesh.loops) * 2, "f4")
    mesh.uv_layers[0].data.foreach_get("uv", uv)
    at = np.zeros((n, 2), "f4")
    at[loops] = uv.reshape(-1, 2)
    for slot, material in enumerate(mesh.materials):
        image = next((k.image for k in (material.node_tree.nodes if material and material.node_tree else [])
                      if k.type == "TEX_IMAGE" and k.image and k.image.name.split(".")[0].endswith("_D")), None)
        if image is None or not image.size[0]:
            continue
        w, h = image.size
        pixels = np.empty(w * h * 4, "f4")
        image.pixels.foreach_get(pixels)
        rows = vertex_slot == slot
        u = at[rows] % 1.
        out[rows] = pixels.reshape(h, w, 4)[np.minimum((u[:, 1] * h).astype(int), h - 1),
                                            np.minimum((u[:, 0] * w).astype(int), w - 1), :3]
    return out


def main(rig: str, folder: str) -> None:
    bpy.ops.wm.open_mainfile(filepath=rig, load_ui=False, use_scripts=False)
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    bones = [b for b in arm.data.bones if not b.name.startswith("hair_")]
    if len(bones) != SOURCE_JOINTS:
        raise ValueError(f"Expected {SOURCE_JOINTS} joints and found {len(bones)}")
    names = [b.name for b in bones]
    dest = Path(folder)
    dest.mkdir(parents=True, exist_ok=True)
    rows = [{"name": b.name, "parent": b.parent.name if b.parent else None, "m": [list(r) for r in b.matrix_local]} for b in bones]
    (dest / "rig.json").write_text(json.dumps(rows), encoding="utf8")
    parts = {"v": [], "t": [], "J": [], "W": [], "c": [], "m": []}
    base = 0
    for obj in arm.children:
        if obj.type != "MESH" or "Lash" in obj.name:
            continue
        mesh = obj.data
        mesh.calc_loop_triangles()
        n = len(mesh.vertices)
        v = np.empty(n * 3, "f4")
        mesh.vertices.foreach_get("co", v)
        t = np.empty(len(mesh.loop_triangles) * 3, "i4")
        mesh.loop_triangles.foreach_get("vertices", t)
        slot = np.empty(len(mesh.loop_triangles), "i4")
        mesh.loop_triangles.foreach_get("material_index", slot)
        vertex_slot = np.zeros(n, "i4")
        vertex_slot[t] = np.repeat(slot, 3)
        # Hair chains are not keyed. In these previews they move with the head.
        group = {g.index: names.index(g.name) if g.name in names else names.index("head") for g in obj.vertex_groups}
        joint, weight = np.zeros((n, 4), "i4"), np.zeros((n, 4), "f4")
        for i, x in enumerate(mesh.vertices):
            for k, g in enumerate(sorted(x.groups, key=lambda g: -g.weight)[:4]):
                joint[i, k], weight[i, k] = group[g.group], g.weight
        for key, value in (("v", v.reshape(-1, 3)), ("t", t.reshape(-1, 3) + base), ("J", joint),
                           ("W", weight / weight.sum(1, keepdims=True)), ("c", colours(mesh, vertex_slot)), ("m", vertex_slot)):
            parts[key].append(value)
        base += n
    np.savez(dest / "mesh.npz", names=np.array(names), **{"BodyClean|" + k: np.concatenate(v) for k, v in parts.items()})
    print("RIG", len(names), "joints", base, "vertices", flush=True)


main(*sys.argv[sys.argv.index("--") + 1:][:2])
