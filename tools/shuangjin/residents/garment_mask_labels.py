"""Reconstruct the R2 painter's garment labels from the pinned, exported bind mesh.

The painter normally exports an intermediate mesh into Saved using Blender. Its
inputs also exist in the first-pass GLB. Use that read-only path even on machines
with the working files, so a local bake can never change a mask.
"""
import json
from pathlib import Path
import struct
import sys
from types import SimpleNamespace

import numpy as np

from tools.shuangjin.residents.bodies import accessor

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/dcc/shuangjin_r2"))
import surface_maps as maps  # noqa: E402  R2 scripts import each other by local name.
import surface_parts as parts  # noqa: E402


def axes(points):
    """glTF to the painter's bind axes in metres, +X left, -Y forward, +Z up."""
    return points[:, [0, 2, 1]] * [1., -1., 1.]


def bind_mesh(person, path, *, delivered=False):
    data = path.read_bytes()
    if data[:4] != b"glTF":
        raise ValueError(f"{path} needs the original GLB from Git LFS")
    size = struct.unpack_from("<I", data, 12)[0]
    doc, blob = json.loads(data[20:20 + size]), memoryview(data)[28 + size:]
    node, = [n for n in doc["nodes"] if n["name"].endswith("_Body")]
    skin = doc["skins"][node["skin"]]
    groups = np.array([doc["nodes"][j]["name"] for j in skin["joints"]])
    inv = accessor(doc, blob, skin["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1)
    heads = axes(np.linalg.inv(inv.astype(float))[:, :3, 3])
    joint = {name: (head, None) for name, head in zip(groups, heads)}
    sections = doc["meshes"][node["mesh"]]["primitives"]
    material = f"M_SJ2_{person.key}" if delivered else f"M_SJ_{person.key}"
    if [doc["materials"][s["material"]]["name"] for s in sections] != [material, material + "_Face"]:
        raise ValueError(f"{path} has different atlas slots")

    # Keep the face in the depth test when projecting seed strokes. Only slot 0
    # participates in Atlas, so a face UV can never seed a body texel directly.
    vertices, triangles, slots, normals, coords, limbs = [], [], [], [], [], []
    for slot, section in enumerate(sections):
        attr = section["attributes"]
        tri = accessor(doc, blob, section["indices"]).astype(int).reshape(-1, 3)
        triangles.append(tri + sum(map(len, vertices)))
        slots.append(np.full(len(tri), slot))
        vertices.append(axes(accessor(doc, blob, attr["POSITION"])))
        normals.append(axes(accessor(doc, blob, attr["NORMAL"]))[tri].astype("f"))
        uv = accessor(doc, blob, attr["TEXCOORD_0"]).copy()
        uv[:, 1] = 1 - uv[:, 1]
        coords.append(uv[tri])
        weights = accessor(doc, blob, attr["WEIGHTS_0"])
        joints = accessor(doc, blob, attr["JOINTS_0"])
        limbs.append(groups[joints[np.arange(len(weights)), weights.argmax(1)]])
    return SimpleNamespace(p=person, v=np.concatenate(vertices), tri=np.concatenate(triangles),
                           slot=np.concatenate(slots), uv=np.concatenate(coords), normal=np.concatenate(normals),
                           limb=np.concatenate(limbs), groups=groups, joint=joint)


def check_mesh(number, path, rgb):
    """Sample Body triangle centres on the *delivered* mesh, after costume cuts.

    A hand bone also drives wraps and cuffs. Check the digits themselves. For
    shoes use triangles wholly attached to the foot or ball, including any old
    painted hem still attached there after a replacement skirt was fitted.
    """
    mesh = bind_mesh(maps.core.person(number), path, delivered=True)
    body = mesh.slot == 0
    tri = mesh.tri[body]
    uv = mesh.uv[body].mean(1)
    uv[:, 1] = 1 - uv[:, 1]
    col, row = np.clip((uv * len(rgb)).astype(int), 0, len(rgb) - 1).T
    samples = rgb[row, col]
    protected = [name for name in mesh.groups if name.startswith((*parts.DIGITS, "foot_", "ball_"))]
    fixed = np.isin(mesh.limb, protected)[tri].all(1)
    if samples[fixed].any():
        raise ValueError(f"{mesh.p.key} dye reaches a finger or shoe on the delivered body")
    a, b, c = np.moveaxis(mesh.v[tri], 1, 0)
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1)
    return np.average(samples, weights=area, axis=0) / 255.


def labels(number, path):
    """Follow surface_parts.parts with the GLB adapter in place of the Blender loader."""
    person = maps.core.person(number)
    mesh = bind_mesh(person, path)
    conf = parts.settings(number)
    coarse = maps.Atlas(mesh, maps.LABELS)
    paint = coarse.take(parts.smoothed_paint(person, coarse.size))
    skin = coarse.take(parts.pinned(person, "MSK", coarse.size))
    names, label, traced, drawn = parts.segment(coarse, paint, skin, conf)
    thin = [k for k, g in conf["garments"].items() if g.get("thin")]
    label = parts.round_off(coarse, label, names, thin)
    for name, g in conf["garments"].items():
        if "round" in g:
            label = parts.round_off(coarse, label, names, thin, g["round"] / 1000., 4, name)
        if g.get("straight", g.get("turned")):
            label = parts.square_off(coarse, label, names, name, drawn)
        if "hem_of" in g:
            label = parts.border(coarse, label, names, name, g)
    label = np.where(traced >= 0, traced, label)
    # Refine at the original paint resolution. Only UV coverage is needed here,
    # so avoid constructing 3D positions and normals for ~10M fine texels.
    from finish import raster
    size = maps.SIZE
    covered = np.zeros((size, size), bool)
    points = mesh.uv[mesh.slot == 0] * [size, -size] + [-.5, size - .5]
    for _, row, col, _ in raster(points, size):
        covered[row, col] = True
    rows, cols = np.nonzero(covered)
    fine = SimpleNamespace(size=size, row=rows, col=cols)
    index = np.full(covered.shape, -1, np.int16)
    index[rows, cols] = maps.refine(coarse, label, fine, len(names))
    return names, index
