"""Measure walkable rises on the exported ordinary buildings, including worn treads.

    python tools/shuangjin/arch/check_stairs.py [lot ids ...]

The FBX render mesh is in the builder's local metres. Undo the entrance
rotation so the street is always south, including on east-facing lots.
"""
from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / "quality-gates")]
from gates.art_quality_gate import FBX_MAGIC, _parse_fbx_nodes  # noqa: E402
from tools.shuangjin.arch.geo import rz  # noqa: E402
from tools.shuangjin.arch.houses import ROT  # noqa: E402
from tools.shuangjin.common import frame  # noqa: E402
from tools.shuangjin.survey import ground  # noqa: E402

RISE_LIMIT = .18 + .000001  # one micrometre for FBX float precision


def read_faces(row, rotation):
    """Use the render geometry only. Collision ramps cannot reveal a tall last step."""
    data = (frame.STAGE / row["file"]).read_bytes()
    if not data.startswith(FBX_MAGIC):
        raise ValueError("expected binary FBX")
    nodes = _parse_fbx_nodes(data, 27, len(data), struct.unpack_from("<I", data, 23)[0])
    objects = next(n.children for n in nodes if n.name == "Objects")
    mesh, = [n for n in objects if n.name == "Geometry" and n.props[1].split("\0")[0] == row["name"]]
    fields = {n.name: n for n in mesh.children}
    vertices = np.asarray(fields["Vertices"].props[0]).reshape(-1, 3) @ rotation
    indices = np.asarray(fields["PolygonVertexIndex"].props[0])
    ends = np.flatnonzero(indices < 0)
    indices[ends] = ~indices[ends]
    quads = np.diff(ends, prepend=-1) == 4
    faces = vertices[indices[ends[quads, None] - np.arange(3, -1, -1)]]
    materials = next(n.props[0] for n in fields["LayerElementMaterial"].children if n.name == "Materials")
    return faces, np.asarray(materials)[quads]


def profile(faces, depth):
    """Recover all seven transverse samples from the flat part of each _tread.

    Each tread has six strips across the width. Exclude the rounded nose
    and vertical edges. A missing strip or changed topology needs inspection.
    """
    extent = np.ptp(faces, axis=1)
    flat = faces[(extent[:, 2] < .013) & (extent[:, 0] > .07) &
                 (np.abs(extent[:, 1] - depth) < .00001)]
    rows = []
    for y in np.unique(np.round(flat[:, :, 1].mean(1), 4)):
        strips = flat[np.abs(flat[:, :, 1].mean(1) - y) < .0001]
        edge = np.unique(strips[:, :, [0, 2]].reshape(-1, 2).round(7), axis=0)
        if len(strips) != 6 or len(edge) != 7:
            raise ValueError(f"incomplete tread near y={y:g}")
        rows.append((y, edge))
    return sorted(rows, key=lambda pair: pair[1][3, 1])


def measure(steps, bottom, top):
    """Check every walking line, including the transition from each end."""
    z = np.array([np.full(7, bottom), *(edge[:, 1] for _, edge in steps), np.full(7, top)])
    rises = np.diff(z, axis=0)
    if not np.isfinite(rises).all() or rises.min() <= 0 or rises.max() > RISE_LIMIT:
        raise ValueError(f"rise {rises.min():.5f}..{rises.max():.5f} m")
    return float(rises.max())


def survey(lot, rotation, x, y, surface):
    """Sample a rectangle in the house frame, relative to the finished floor."""
    xx, yy = np.meshgrid(x, y)
    local = rotation[:2, :2] @ np.stack([xx.ravel(), yy.ravel()])
    e, s = frame.lot_to_plan(lot, local[0], -local[1])
    return surface(e, s).reshape(xx.shape) - lot["floor"]


def check_support(side, count, lot, rotation):
    """Every stone has a solid underside embedded in the surveyed substrate."""
    extent = np.ptp(side, axis=1)
    bases = side[(extent[:, 0] > 1.7) & (extent[:, 1] > .25) &
                 (extent[:, 2] < 1e-6) & (side[:, :, 2].max(1) < -.10)]
    if len(bases) != count:
        raise ValueError(f"{len(bases)} solid bases for {count} stone treads")
    # The steps share a plinth level. Include both ends and the outer corners.
    x0, y0, _ = bases.min((0, 1))
    x1, y1, top = bases.max((0, 1))
    gap = top - survey(lot, rotation, np.linspace(x0, x1, 17), np.linspace(y0, y1, 11), ground.subgrade).min()
    if not np.isfinite(gap) or gap > .01:
        raise ValueError(f"unsupported stone stair, maximum gap {gap:.4f} m")


def check_house(row, lot, rooms, back):
    rotation = rz(ROT[lot["door"]]).round()
    faces, materials = read_faces(row, rotation)
    results = []
    if rooms["stairs"]:
        stair, = rooms["stairs"]
        timber = faces[materials == row["slots"].index("Timber_Worn")]
        steps = profile(timber, .26 + .05 - .03)
        foot, top = ([e, -s, 0] @ rotation for e, s in (stair["foot"], stair["top"]))
        direction = np.sign(top[1] - foot[1])
        if not np.isclose(len(steps) * .26, abs(top[1] - foot[1]), atol=.001):
            raise ValueError("timber flight does not reach the surveyed landing")
        for i, (y, edge) in enumerate(steps):
            # The nose projects 28 mm. The flat begins 30 mm behind it.
            expected_y = foot[1] + direction * (i * .26 - .028 + .03 + .28 / 2)
            if abs(y - expected_y) > .001 or abs(edge[3, 0] - foot[0]) > .001:
                raise ValueError(f"timber tread {i + 1} misses the surveyed flight")
        # A plank can sit up to 4 mm above the nominal landing.
        results.append(("interior", measure(steps, stair["from"], stair["to"] + .004)))
    if "Stone_Step" in row["slots"]:
        stone = faces[materials == row["slots"].index("Stone_Step")]
    else:
        stone = faces[:0]
    for sign, going, label, expected in ((-1, .31, "front", bool(rooms["steps"])), (1, .29, "rear", back)):
        side = stone[stone[:, :, 1].mean(1) * sign > 0]
        steps = profile(side, going + .02 - .03)
        if sign < 0 and expected and not steps:
            going = .26   # compact flight over a sloping apron
            steps = profile(side, going + .02 - .03)
        if bool(steps) != expected:
            raise ValueError(f"{label} step geometry disagrees with entry records")
        if not steps:
            if sign < 0:
                results.append((label, measure([], lot["pad"]["h"] - lot["floor"], 0)))
            continue
        if not np.allclose(np.diff([y for y, _ in steps]), -sign * going, atol=.0001):
            raise ValueError(f"{label} treads are out of sequence")
        check_support(side, len(steps), lot, rotation)
        # Check the full width of the apron from the joint to 15 cm out.
        # A single centreline sample misses the downhill end of the stone.
        station, tread = steps[0]
        nose = station + sign * ((going - .01) / 2 + .03)
        across = np.linspace(tread[0, 0], tread[-1, 0], 49)
        grade = survey(lot, rotation, across, nose + sign * np.linspace(0, .15, 7), ground.height)
        first = np.interp(across, tread[:, 0], tread[:, 1]) - grade
        if not np.isfinite(first).all() or first.min() <= 0 or first.max() > RISE_LIMIT:
            raise ValueError(f"{label} approach rise {first.min():.5f}..{first.max():.5f} m")
        # Check any raised sill flush with the threshold, excluding recessed doors.
        x = tread[3, 0]
        edge = steps[-1][0] - sign * ((going - .01) / 2 + .02)
        sill = side[(side[:, :, 0].min(1) <= x) & (side[:, :, 0].max(1) >= x)
                    & (np.abs(side[:, :, 1] - edge).min(1) < .12)]
        top = float(sill[:, :, 2].max(initial=0))
        foot = np.interp(tread[:, 0], across, grade[0])
        results.append((label, max(float(first.max()), measure(steps, foot, top))))
    return results


def main(ids):
    def read(path, key):
        return json.loads((frame.STAGE / path).read_text(encoding="utf-8"))[key]

    lots = {lot["id"]: lot for lot in frame.load_city()["lots"] if not lot["landmark"]}
    rows = {r["owner"]: r for r in read("Manifest/Houses.json", "meshes")}
    rooms = {r["lot"]: r for r in read("Placements/rooms_houses.json", "lots")}
    back = {d["lot"] for d in read("Placements/doors_houses.json", "rows") if "_BackDoor_" in d["id"]}
    results = {"front": [], "rear": [], "interior": []}
    errors = 0
    for name in ids or sorted(lots):
        try:
            for label, rise in check_house(rows[name], lots[name], rooms[name], name in back):
                results[label].append(rise)
        except (ValueError, KeyError, StopIteration) as error:
            print(name, error)
            errors += 1
    for label, rises in results.items():
        print(f"{label}: {len(rises)} entries, maximum rise {max(rises, default=0):.5f} m")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
