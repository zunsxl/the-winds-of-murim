"""Dye weights for the painted Body atlas of the 24 Shuangjin residents.

    python -B -m tools.shuangjin.residents.garment_masks --write
    python -B -m tools.shuangjin.residents.garment_masks --check

Both commands require the staged LFS originals, NumPy, SciPy and Pillow. --check
rebuilds in memory and compares decoded texels. Append --ids 1 12 for a subset.
One resident at a time, with up to four workers in the surface painter.

Sample as linear RGB at the same corrected UV0 as Body D, never on Face or Tile.
These are coverage weights. For a multiplicative preview with linear factors
P, S, T use D * (1 + r*(P-1) + g*(S-1) + b*(T-1)). White factors are neutral
in that preview. The city wardrobe uses target colours and bypasses dye on the
original residents. Its identity control is the unassigned model.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path

# The R2 surface search already uses four workers. Avoid a second BLAS pool.
if __name__ == "__main__":
    for variable in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
        os.environ[variable] = "1"

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

ROOT = Path(__file__).resolve().parents[3]
STAGE = ROOT / "Staging/Characters"
OUTPUT = STAGE / "Residents/Masks"
CAST = ROOT / "tools/dcc/shuangjin_r2/cast"
SIZE = 2048
PADDING = 12

# The names are the painter's garment IDs in cast/NN/surface.json. Columns are
# primary, supporting layer and sash/trim. Deliberately leave out hats and hair
# ties (some straddle Face), footwear, gaiters, equipment and carried cloth.
# Leave the original pale inner collars and sleeve turnbacks against the
# coloured edging. The darker sewn-on collars are part of the outer garment.
# Keep the runner’s neck cowl and the instructor’s fitted wrist bindings.
# His folded lapel comes from the same bolt as his coat. Only the constable’s
# knot and the lining of his vents carry the red, never his linen or lapel.
# Keep the broker's gold embroidery in its own colour like the raised gold. His
# old painted hemband survives only on the shoes below the 8.5 cm costume cut.
# These labels describe the original paint. The fitted pieces in garment_charts
# replace it where the body was cut away. In particular, 06 wears a protected
# Leather apron and 14 wears two main-dyed trouser legs behind a layer apron.
GARMENTS = {
    "Porter": ("jacket", "trousers", "cuffs sash loops"),
    "Pilot": ("smock", "shirt trousers rolls", "band sash"),
    "Shipwright": ("jacket", "trousers", "band sash tie"),
    "Runner": ("tunic tails sleeves", "trousers wraps", "facing sash waist tie"),
    "TeaFactor": ("jacket", "dress skirt", "facing obi tail"),
    "FishSeller": ("smock", "apron trousers", "band sash ties"),
    "Dyer": ("dress", "apron trousers", "band trim sash"),
    "Cook": ("jacket", "under apron trousers", "band cuffedge sash"),
    "Inspector": ("coat facing", "trousers", "border vent wrist"),
    "Scribe": ("vest", "shirt sleeves skirt", "facing bow sash cord"),
    "Constable": ("coat", "trousers", "sash lining"),
    "Broker": ("robe", "lining over", "facing sash cord ribbon"),
    "TeaHost": ("jacket", "apron skirt", "sash cord band"),
    "LanternMaker": ("coat sleeves", "apron pocket trousers", "binding facing wrist_wraps under_sash sash"),
    "Instructor": ("coat collar", "shirt trousers", "sash"),
    "Escort": ("tunic", "shirt arm_wraps under_coat trousers", "facing scarf sash"),
    "Orchard": ("jacket", "shirt apron trousers", "sash"),
    "Weaver": ("jacket", "apron skirt", "cuffs sash band"),  # r18.EDGE keeps the painted ash collar
    "Mender": ("jacket", "shirt skirt trousers", "cuffs collar ties sash"),
    "WaterCarrier": ("shirt", "trousers", "sash"),
    "Florist": ("jacket", "apron skirt", "collar under_sash sash"),
    "Attendant": ("robe", "shirt sleeve_lining under_skirt", "collar sleeve_bands sash"),
    "SignalKeeper": ("tunic", "shirt cape trousers", "cape_ties wrap"),
    "Watchman": ("coat", "shirt trousers", "lapel sash vent"),
}


def channels(key, garments):
    """Map named parts to channels 1..3. Unlisted parts always have zero weight."""
    result = {}
    for channel, group in enumerate(GARMENTS[key], 1):
        for name in group.split():
            if name in result or garments[name]["material"] not in ("hemp", "linen", "silk", "quilt"):
                raise ValueError(f"{key} {name} is repeated or is not cloth")
            result[name] = channel
    return result


def roster():
    people = json.loads(Path(__file__).with_name("bodies.json").read_text(encoding="utf-8"))["people"]
    rows = {row["id"]: key for key, row in people.items()}
    if set(rows) != set(range(1, 25)) or set(people) != set(GARMENTS):
        raise ValueError("expected the 24 delivered residents")
    return rows


def sources(number, key):
    """Pin both the original segmentation inputs and the delivered exclusions."""
    glb = STAGE / f"Shuangjin/GLB/SK_SJ_{number:02d}_{key}.glb"
    delivered = STAGE / f"ShuangjinR2/GLB/SK_SJ2_{number:02d}_{key}.glb"
    original = [STAGE / f"Shuangjin/Textures/{key}/T_SJ_{key}_{t}.png" for t in ("D", "MSK")]
    masks = [STAGE / f"ShuangjinR2/Textures/{key}/T_SJ2_{key}_{t}.png" for t in ("CLS", "MSK", "ORM")]
    for stage, files in (("Shuangjin", [glb, *original]), ("ShuangjinR2", [delivered, *masks])):
        ledger = ROOT / f"ArtSource/Characters/{stage}/files.sha256"
        expected = {path: sha for sha, path in (line.split(None, 1) for line in ledger.read_text().splitlines())}
        for path in files:
            if hashlib.sha256(path.read_bytes()).hexdigest() != expected[path.relative_to(ROOT).as_posix()]:
                raise ValueError(f"{path} differs from {ledger}, check Git LFS")
    return glb, delivered, masks


def blocks(a):
    """Group the four full-resolution paint samples belonging to one mask texel."""
    h, w = a.shape
    return a.reshape(h // 2, 2, w // 2, 2)


def allowed(cls, msk, metal):
    """Veto repaired edges, studs and any trace of skin, eye, hair, hide or lacquer.

    CLS.R is 158 for linen, 255 for hemp. G is silk, B is hide/lacquer,
    A is quilt with a one-byte floor. Require at least a full linen sample.
    """
    r, g, b, a = np.moveaxis(cls, -1, 0)
    cloth = r.astype(np.uint16) + g + a >= 158
    return cloth & (b == 0) & ~msk.any(axis=2) & ~blocks(metal).any(axis=(1, 3))


def exclusions(paths):
    cls, msk, orm = paths
    with Image.open(cls) as weave, Image.open(msk) as body, Image.open(orm) as surface:
        return ~allowed(np.asarray(weave), np.asarray(body), np.asarray(surface.getchannel("B")))


def weights(index, names, mapping, exclude, padding=PADDING):
    """Box filter only covered samples, then extend the nearest edge into empty UV space."""
    # -1 in the source index is outside the UV islands, distinct from a protected
    # surface (channel zero). A protected sample vetoes the entire mask texel.
    lookup = np.array([mapping.get(name, 0) for name in names] + [-1], np.int8)
    samples = blocks(lookup[index])
    count = (samples >= 0).sum(axis=(1, 3), dtype=np.uint8)
    protected = (samples == 0).any(axis=(1, 3))
    rgb = np.zeros((*count.shape, 3), np.uint8)
    for c in range(3):
        votes = (samples == c + 1).sum(axis=(1, 3), dtype=np.uint16)
        rgb[..., c] = votes * 255 // np.maximum(count, 1)
    rgb[protected | exclude] = 0
    gap, nearest = ndi.distance_transform_edt(count == 0, return_indices=True)
    extend = (gap > 0) & (gap <= padding) & ~exclude
    rgb[extend] = rgb[tuple(nearest[:, extend])]
    return rgb, count > 0


def build(number, key):
    from tools.shuangjin.residents.garment_mask_labels import check_mesh, labels

    conf = json.loads((CAST / f"{number:02d}/surface.json").read_text(encoding="utf-8"))
    mapping = channels(key, conf["garments"])
    glb, delivered, masks = sources(number, key)
    names, index = labels(number, glb)
    exclude = exclusions(masks)
    rgb, covered = weights(index, names, mapping, exclude)
    share = rgb[covered].mean(axis=0) / 255.
    if min(share) < .002 or share.sum() < .25 or share.sum() > .95:
        raise ValueError(f"{key} unexpected garment coverage {share}")
    if rgb[exclude].any() or rgb.sum(axis=2).max() > 255:
        raise ValueError(f"{key} dyed protected paint or overlapping channels")
    used = check_mesh(number, delivered, rgb)
    print(f"{number:02d} {key} atlas RGB " + " ".join(f"{s:.2%}" for s in share)
          + " | delivered Body area " + " ".join(f"{s:.2%}" for s in used), flush=True)
    return rgb


def compare(path, expected):
    with Image.open(path) as image:
        if image.format != "PNG" or image.mode != "RGB" or image.size != (SIZE, SIZE):
            raise ValueError(f"{path} must be a {SIZE} square RGB PNG")
        if {"srgb", "gamma", "icc_profile", "transparency"} & image.info.keys():
            raise ValueError(f"{path} must be untagged opaque linear data")
        if not np.array_equal(np.asarray(image), expected):
            raise ValueError(f"{path} differs from rebuilt garment weights")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    people = roster()
    parser.add_argument("--ids", type=int, nargs="+", choices=people, default=sorted(people))
    args = parser.parse_args()
    if args.write:
        OUTPUT.mkdir(parents=True, exist_ok=True)
    for number in args.ids:
        key = people[number]
        path = OUTPUT / f"T_SJ2_{key}_Garment.png"
        rgb = build(number, key)
        if args.write:
            Image.fromarray(rgb).save(path)
        compare(path, rgb)


if __name__ == "__main__":
    main()
