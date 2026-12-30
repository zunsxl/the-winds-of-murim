"""Locate the closest-looking pairs to inspect. This ranks native game images, never grants a visual pass.

    python -B -m tools.shuangjin.residents.look_audit --preset epic --condition noon

For a fixed model, sample the same grid from shin to shoulder at each recorded height.
Compare median colours, reducing the influence of single stitches, shadows and rain.
The eyes, face and sky lie outside this grid. An apron or tool can hide part of the cloth.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from itertools import combinations, groupby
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


def closest(frames, rows, preset, condition):
    """The upper quartile still measures a substantial panel when the person also wears a coat or cape."""
    bodies, roster = capture.bodies(), capture.importer.roster()

    def read(r):
        key = roster[r["model"]]
        return samples(frames[r["id"]][preset, "figure", condition], bodies[key]["maxCm"][2])

    with ThreadPoolExecutor(4) as pool:
        colours = dict(zip((r["id"] for r in rows), pool.map(read, rows), strict=True))
    for model, group in groupby(sorted(rows, key=lambda r: r["model"]), key=lambda r: r["model"]):
        pairs = combinations((r["id"] for r in group), 2)
        score, i, j = min((float(np.quantile(np.linalg.norm(colours[a] - colours[b], axis=1), .75)), a, b)
                          for a, b in pairs)
        yield dict(model=model, preset=preset, condition=condition, a=i, b=j, p75=round(score, 3))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preset", choices=("epic", "low"), default="epic")
    parser.add_argument("--condition", choices=("noon", "night"), default="noon")
    args = parser.parse_args()
    cast, (rows, _) = capture.on_disk(), capture_looks.catalogue()
    shots = capture_looks.shot_list(cast, rows, [args.preset], [args.condition], ["figure"])
    if len(capture_looks.verified(shots, cast)) != len(rows):
        parser.error("missing or stale figures")
    frames = {s["look"]["id"]: {(args.preset, "figure", args.condition): capture_looks.picture(s)} for s in shots}
    for row in sorted(closest(frames, rows, args.preset, args.condition), key=lambda r: r["p75"]):
        print(json.dumps(row))


if __name__ == "__main__":
    main()
