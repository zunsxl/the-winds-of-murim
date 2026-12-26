"""Check the staged textures: presence, size, seams, value ranges.  python tools/shuangjin/surface/check.py"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tools.shuangjin.common.meshkit import MATERIALS  # noqa: E402
from tools.shuangjin.surface.slots import EXTRA_SETS, NO_TEXTURE, SHARED, SLOTS  # noqa: E402
from tools.shuangjin.surface.tex import OUT, lum, unsrgb  # noqa: E402

LARGE = {"Timber_Dark", "Timber_Worn", "Plaster_Lime", "Plaster_Damp", "Stone_Ashlar", "Stone_Rubble", "Stone_Paver", "Stone_Step", "Tile_Roof",
         "Rock_Cliff", "Earth", "Gravel", "Turf", "Mud_Tidal"}
RANGE = {"Plaster_Lime": (.28, .60), "Timber_Dark": (.02, .06), "Tile_Roof": (.03, .08), "Tile_Ridge": (.03, .08), "Stone_Paver": (.07, .13), "Stone_Pale": (.22, .34)}  # mean linear luminance


def seam(a):
    """Step across the wrap relative to the strongest steps inside the tile, such as a brick joint or a growth ring."""
    a = a.astype(np.float32)
    x = np.abs(a[:, 0] - a[:, -1]).mean() / np.percentile(np.abs(np.diff(a, axis=1)).mean((0, 2)), 99)
    y = np.abs(a[0] - a[-1]).mean() / np.percentile(np.abs(np.diff(a, axis=0)).mean((1, 2)), 99)
    return max(x, y)


def main():
    bad = []
    if set(SLOTS) != set(MATERIALS):
        bad.append(f"slot table differs from meshkit: {set(SLOTS) ^ set(MATERIALS)}")
    for s in [k for k in SLOTS if k not in NO_TEXTURE] + list(EXTRA_SETS):
        leaf = SLOTS.get(s, {}).get("master") == "Leaf"
        worst = 0
        for k in ("D", "N", "ORM"):
            p = OUT / f"T_{s}_{k}.png"
            if not p.is_file():
                bad.append(f"missing {p.name}")
                continue
            a = np.asarray(Image.open(p))
            if (s in LARGE or leaf) and a.shape[0] != 2048:
                bad.append(f"{p.name} is {a.shape[0]} px")
            if not leaf:
                worst = max(worst, seam(a[..., :3]))
            if k == "D":
                y = lum(unsrgb(a[::4, ::4, :3] / 255.0))
                if s in RANGE and not RANGE[s][0] <= y.mean() <= RANGE[s][1]:
                    bad.append(f"{s} mean albedo {y.mean():.3f} outside {RANGE[s]}")
                if np.percentile(y, 99.5) > .72:
                    bad.append(f"{s} has near-white albedo {np.percentile(y, 99.5):.2f}")
        if worst > 1.25:
            bad.append(f"{s} seam ratio {worst:.2f}")
    bad += [f"missing T_SJ_{n}" for n in SHARED if not (OUT / f"T_SJ_{n}.png").is_file()]
    print("\n".join(bad) or f"textures OK: {len(SLOTS) - len(NO_TEXTURE)} slots, {len(EXTRA_SETS)} extra, {len(SHARED)} shared")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
