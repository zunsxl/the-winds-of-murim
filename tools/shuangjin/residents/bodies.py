"""How much room each person takes in the work pose, measured on the delivered posed GLB files.

  python -B -m tools.shuangjin.residents.bodies        writes bodies.json (needs the GLB files from Git LFS)

Everything is in the actor's own axes in centimetres: x forward, y to the actor's right, z up from the soles. The bind
pose of unreal.json spreads the arms and says nothing about a staff held upright, so the survey uses these instead.
"""
from __future__ import annotations

import json
import re
import struct
from pathlib import Path

import numpy as np
from scipy.spatial import ConvexHull

ROOT = Path(__file__).resolve().parents[3]
GLB = ROOT / "Staging/Characters/ShuangjinR2/GLB"
OUT = Path(__file__).with_name("bodies.json")
BANDS = ((0, 15), (15, 60), (60, 110), (110, 150), (150, 400))  # heights in cm that get their own outline
KINDS = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
SIZES = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def accessor(doc, blob, index):
    row = doc["accessors"][index]
    if "sparse" in row:
        raise ValueError("a sparse base mesh is not expected here")
    view = doc["bufferViews"][row["bufferView"]]
    kind, size = np.dtype(KINDS[row["componentType"]]), SIZES[row["type"]]
    stride = view.get("byteStride", kind.itemsize * size)
    start = view.get("byteOffset", 0) + row.get("byteOffset", 0)
    raw = np.lib.stride_tricks.as_strided(np.frombuffer(blob, np.uint8, offset=start),
                                          (row["count"], kind.itemsize * size), (stride, 1))
    out = np.frombuffer(raw.tobytes(), kind).reshape(row["count"], size)
    return out / np.iinfo(kind).max if row.get("normalized") else out


def matrices(doc):
    def local(node):
        if "matrix" in node:
            return np.array(node["matrix"], float).reshape(4, 4).T
        out = np.eye(4)
        x, y, z, w = node.get("rotation", (0, 0, 0, 1))
        out[:3, :3] = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                       [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                       [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
        out[:3, :3] *= node.get("scale", (1, 1, 1))
        out[:3, 3] = node.get("translation", (0, 0, 0))
        return out

    world = {}

    def walk(index, parent):
        world[index] = parent @ local(doc["nodes"][index])
        for child in doc["nodes"][index].get("children", ()):
            walk(child, world[index])

    for root in doc["scenes"][doc.get("scene", 0)]["nodes"]:
        walk(root, np.eye(4))
    return world


def posed(path, bind_only=False):
    """{mesh name: points in actor axes, cm}. The bind pose instead comes in the mesh's own axes: x to the person's left,
    y forward."""
    data = path.read_bytes()
    if data[:4] != b"glTF":
        raise ValueError(f"{path.name}: not a GLB, is Git LFS pulled?")
    size = struct.unpack_from("<I", data, 12)[0]
    doc, blob = json.loads(data[20:20 + size]), memoryview(data)[28 + size:]
    world, out = matrices(doc), {}
    for node in doc["nodes"]:
        if "mesh" not in node:
            continue
        skin = doc["skins"][node["skin"]]
        bind = accessor(doc, blob, skin["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1)
        joints = np.array([world[j] for j in skin["joints"]]) @ bind
        parts = []
        for part in doc["meshes"][node["mesh"]]["primitives"]:
            where = part["attributes"]
            points = np.c_[accessor(doc, blob, where["POSITION"]), np.ones(doc["accessors"][where["POSITION"]]["count"])]
            if bind_only:
                parts.append(points[:, [0, 2, 1]] * 100)
                continue
            total = np.zeros((len(points), 3))
            for name in sorted(k for k in where if k.startswith("JOINTS_")):
                index = accessor(doc, blob, where[name]).astype(int)
                weight = accessor(doc, blob, where[name.replace("JOINTS", "WEIGHTS")])
                total += np.einsum("nk,nkij,nj->ni", weight, joints[index][..., :3, :], points)
            parts.append(np.c_[total[:, 2], -total[:, 0], total[:, 1]] * 100)
        out[node["name"]] = np.concatenate(parts)
    return out


def measure(path):
    parts = posed(path)
    points = np.concatenate(list(parts.values()))
    eyes = np.concatenate([p for name, p in parts.items() if name.endswith("_Eyes")])
    bind = np.concatenate([p for name, p in posed(path, True).items() if name.endswith("_Eyes")])
    half = [bind[bind[:, 0] > 0], bind[bind[:, 0] < 0]]
    bands = []
    for low, high in BANDS:
        flat = points[(points[:, 2] >= low) & (points[:, 2] < high)][:, :2]
        if len(flat) < 3:
            continue
        ring = flat[ConvexHull(flat).vertices]
        bands.append({"lowCm": low, "highCm": min(high, round(float(points[:, 2].max()), 1)),
                      "outlineCm": np.round(ring, 1).tolist()})
    return {"minCm": np.round(points.min(0), 1).tolist(), "maxCm": np.round(points.max(0), 1).tolist(),
            "eyeCm": np.round((eyes.min(0) + eyes.max(0)) / 2, 1).tolist(),
            "bindEyesCm": [np.round((h.min(0) + h.max(0)) / 2, 2).tolist() for h in half], "bands": bands}


def main():
    out = {}
    for path in sorted(GLB.glob("SK_SJ2_*.glb")):
        number, key = re.fullmatch(r"SK_SJ2_(\d\d)_(\w+)", path.stem).groups()
        if int(number) <= 24:
            out[key] = {"id": int(number), **measure(path)}
            print(number, key, out[key]["minCm"], out[key]["maxCm"], out[key]["eyeCm"], flush=True)
    if len(out) != 24:
        raise SystemExit(f"expected 24 people, found {len(out)}")
    OUT.write_text(json.dumps({"schemaVersion": 1, "people": out}, separators=(",", ":")) + "\n",
                   encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
