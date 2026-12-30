"""Locate the closest-looking pairs to inspect. This ranks native game images, never grants a visual pass.

    python -B -m tools.shuangjin.residents.look_audit --preset epic --condition noon
    python -B -m tools.shuangjin.residents.look_audit --matrix

For a fixed model, sample the same grid from shin to shoulder at each recorded height.
Compare median colours, reducing the influence of single stitches, shadows and rain.
The eyes, face and sky lie outside this grid. An apron or tool can hide part of the cloth.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from itertools import combinations, groupby, product
import json
import math

import numpy as np
from PIL import Image

from tools.dcc.shuangjin_r2.surface_palette import lab
from tools.shuangjin.residents import capture, capture_looks


def samples(path, cm):
    """Project the actor's upright centre line using the actual lens, pitch and eye position."""
    record = json.loads(path.with_suffix(".json").read_text(encoding="utf8"))
    game = record["game"]
    cam = game["cameraPose"]
    x, y, z = record["feetCm"]
    far = math.hypot(x - cam["eyeXCm"], y - cam["eyeYCm"])
    pitch = math.radians(cam["pitchDeg"])
    h = cm * game["resident"]["heightScale"]
    with Image.open(path) as frame:
        w, high = frame.size
        focal = w * .5 / math.tan(math.radians(record["lensDeg"] * .5))
        radius = round(.02 * h * focal / far)
        colours = []
        for level in np.linspace(.24, .78, 10):
            rise = z + h * level - cam["eyeZCm"]
            depth = far * math.cos(pitch) + rise * math.sin(pitch)
            v = round(high * .5 - (rise * math.cos(pitch) - far * math.sin(pitch)) * focal / depth)
            for side in (-.11, -.055, 0, .055, .11):
                u = round(w * .5 + side * h * focal / depth)
                patch = frame.crop((u - radius, v - radius, u + radius, v + radius)).convert("RGB")
                colours.append(np.median(np.asarray(patch), axis=(0, 1)))
    c = np.array(colours) / 255.
    return lab(np.where(c > .04045, ((c + .055) / 1.055) ** 2.4, c / 12.92))


def pairs(frames, rows, preset, condition):
    """The upper quartile still measures a substantial panel when the person also wears a coat or cape."""
    bodies, roster = capture.bodies(), capture.importer.roster()

    def read(r):
        key = roster[r["model"]]
        return samples(frames[r["id"]][preset, "figure", condition], bodies[key]["maxCm"][2])

    with ThreadPoolExecutor(4) as pool:
        colours = dict(zip((r["id"] for r in rows), pool.map(read, rows), strict=True))
    for model, group in groupby(sorted(rows, key=lambda r: r["model"]), key=lambda r: r["model"]):
        for a, b in combinations((r["id"] for r in group), 2):
            score = float(np.quantile(np.linalg.norm(colours[a] - colours[b], axis=1), .75))
            yield (model, a, b), score


def closest(frames, rows, preset, condition):
    for model, group in groupby(pairs(frames, rows, preset, condition), key=lambda p: p[0][0]):
        (_, a, b), score = min(group, key=lambda p: p[1])
        yield dict(model=model, preset=preset, condition=condition, a=a, b=b, p75=round(score, 3))


def matrix(frames, rows, views, path):
    columns = {f"{preset}-{light}": dict(pairs(frames, rows, preset, light)) for preset, light in views}
    keys = sorted(next(iter(columns.values())))
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf8", newline="") as out:
        tsv = csv.writer(out, delimiter="\t", lineterminator="\n")
        tsv.writerow(["model", "a", "b", *columns])
        for key in keys:
            tsv.writerow([*key, *(round(column[key], 3) for column in columns.values())])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preset", choices=("epic", "low"))
    parser.add_argument("--condition", choices=("noon", "night"))
    parser.add_argument("--matrix", action="store_true",
                        help="write all four comparisons to Saved/Residents/wardrobe/pairs.tsv")
    args = parser.parse_args()
    if args.matrix and (args.preset or args.condition):
        parser.error("--matrix uses both presets and both lighting conditions")
    presets = ["epic", "low"] if args.matrix else [args.preset or "epic"]
    lights = ["noon", "night"] if args.matrix else [args.condition or "noon"]
    cast, (rows, _) = capture.on_disk(), capture_looks.catalogue()
    shots = capture_looks.shot_list(cast, rows, presets, lights, ["figure"])
    if len(capture_looks.verified(shots, cast)) != len(rows) * len(presets) * len(lights):
        parser.error("missing or stale figures")
    frames = {r["id"]: {} for r in rows}
    for s in shots:
        frames[s["look"]["id"]][s["preset"], "figure", s["condition"]] = capture_looks.picture(s)
    if args.matrix:
        path = capture.OUT.parent / "wardrobe/pairs.tsv"
        matrix(frames, rows, product(presets, lights), path)
        print(path)
        return
    for row in sorted(closest(frames, rows, presets[0], lights[0]), key=lambda r: r["p75"]):
        print(json.dumps(row))


if __name__ == "__main__":
    main()
