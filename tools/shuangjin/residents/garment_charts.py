"""Trace the named pieces of the delivered clothes into the two UV sets used in Unreal.

    python -B tools/shuangjin/common/dcc.py blender tools/shuangjin/residents/garment_charts.py --check

Use --write to refresh the table. Never save a scene. surface.cut translates a
whole piece to a fresh part of the bolt, so Detail - UVMap is its signature even
as a panel bends. The fitted bodices have a second unwrap and take the main dye.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys

import numpy as np


ROOT = Path(__file__).resolve().parents[3]
CAST = ROOT / "ArtSource/Characters/ShuangjinR2"
CHARTS = ROOT / "Staging/Characters/Residents/garments.json"
FABRICS = ("Hemp", "Linen", "Quilt", "Silk", "Brocade", "Damask")

# These are folded underclothes, reserves in the painted Body maps, or
# separate sewn pieces. Keep the pale flax at the neck and wrists.
RESERVED = {
    2: ("cuff hem",),
    4: ("under collar",),
    6: ("oilcloth apron",),  # The visible apron is the Leather panel over the painted cloth.
    8: ("turned cuff",),
    9: ("cuff", "oxblood sash"),  # Match the original leather showing above the linen at the back.
    10: ("neckband", "cuff hem"),
    11: ("linen cuff", "neckband", "coat collar", "waist cloth"),
    12: ("wrist cuff",),
    13: ("flax collar", "cuff"),
    14: ("neckband", "linen cuff"),
    16: ("neckband", "throat cloth"),
    17: ("cuff hem",),
    18: ("ash collar",),
    20: ("cuff hem",),
    21: ("flax collar", "sleeve turn"),
    24: ("neckband",),
}


def role(model, piece):
    """Match the painted clothes. Leave the pilot's straw backing and working gear in their own colours."""
    name = piece.lower()
    if any(word in name for word in RESERVED.get(model, ())):
        return "keep"
    if model == 9 and name in ("coat front", "coat back", "coat side left", "coat side right",
                               "coat front pleat", "coat back pleat"):
        # These linen skirts meet the painted coat beneath the oxblood sash.
        return "layer"
    if model == 14 and name in ("trouser leg_l", "trouser leg_r"):
        # Keep the long apron distinct from the coat and both woven legs.
        return "main"
    if model == 15 and name == "left sleeve end":
        return "main"
    if model == 15 and name in ("coat front left", "coat front right", "coat back left", "coat back right"):
        # The instructor's split skirt meets the jacket beneath the sash.
        return "layer"
    if model == 11:
        # Each of these six skirt panels joins the padded chest under
        # the belt. Only the red vent lining shows between them.
        if "vent lining" in name:
            return "trim"
        if name.startswith(("coat front ", "coat back ", "coat side ")):
            return "layer"
    if model == 24 and name.startswith(("under coat left ", "under coat right ", "under coat front fold")):
        # The four torn panels and the fold behind their slit hang below the
        # coat. "Under coat body" is the fitted shell in the outer blue cloth.
        return "layer"
    if any(word in name for word in ("gold", "band line", "cape base", "tool ", "sling", "towel", "wrap top",
                                     "boot garter", "ankle wrap", "topknot", "patch", "darn", "mend")):
        return "keep"
    if any(word in name for word in ("sash", "knot", "collar", "neckband", "facing", "cuff", "sleeve hem",
                                     "sleeve turn", "sleeve end", "sleeve band", "binding", "border", "waist cloth",
                                     "sleeve cord", "writing band", "scarf", "throat cloth", "hem band")):
        return "trim"
    if any(word in name for word in ("trouser", "apron", "full skirt", "pleated skirt", "gathered skirt",
                                     "under skirt", "mantle", "hood", "lining", "under panel", "under sleeve",
                                     "under layer", "working cloth", "weather cape", "cape throat")):
        return "layer"
    return "main"


def values(data, key, width=1, dtype="i"):
    result = np.empty(len(data) * width, dtype)
    data.foreach_get(key, result)
    return result.reshape(-1, width) if width > 1 else result


def pieces(obj):
    mesh = obj.data
    names = json.loads(obj["pieces"])
    group = values(mesh.attributes["Piece"].data, "value")[values(mesh.loops, "vertex_index")]
    materials = [m.name.split(".")[0].removeprefix("M_SJ2_") for m in mesh.materials]
    slots = np.repeat(values(mesh.polygons, "material_index"), values(mesh.polygons, "loop_total"))
    detail, main = (values(mesh.uv_layers[k].uv, "vector", 2, "f") for k in ("Detail", "UVMap"))
    difference = (detail - main) * (1., -1.)  # Unreal V = 1 - Blender V in both sets.
    for piece in np.unique(group):
        where = group == piece
        index, = np.unique(slots[where])
        slot = materials[index]
        if slot in FABRICS or slot == "Rope":
            yield names[piece], slot, difference[where]


def default_role(model, slot):
    return "keep" if slot == "Rope" or (model == 2 and slot == "Hemp") else "main"


def masks(model, panels):
    """Emit only exceptions to the material's usual treatment."""
    by_slot = {}
    for piece, slot, offsets in panels:
        colour = role(model, piece)
        # Both of the weaver's armholes are stitched in jacket thread. Other
        # Rope charts, including the light stitches on her apron darn, stay put.
        if slot == "Rope" and (model, piece) != (18, "Crossed jacket seam stitches"):
            colour = "keep"
        default = default_role(model, slot)
        center = offsets.mean(axis=0).round(5)
        spread = np.abs(offsets - center).max()
        if spread > .001:
            # A change to either of these two bind cuts needs a new fit.
            if model in (7, 17) and piece.startswith("Trouser leg") and spread < .25:
                continue
            if colour != default:
                raise ValueError(f"{model} {piece} has no single chart translation")
            continue
        rows = by_slot.setdefault(slot, {})
        key = tuple(center)
        if any(np.max(np.abs(center - other)) < .002 and other_role != colour
               for other, other_role in rows.items()):
            raise ValueError(f"Ambiguous chart {model} {slot} {piece} at {key}")
        rows[key] = colour
    result = {}
    for slot, rows in sorted(by_slot.items()):
        default = default_role(model, slot)
        for coord, colour in sorted(rows.items()):
            if colour != default:
                result.setdefault(slot, {}).setdefault(colour, []).append(list(coord))
    return result


def extract():
    import bpy

    pins = {line[66:].strip(): line[:64] for line in (CAST / "files.sha256").read_text(encoding="utf-8").splitlines()}
    result = {}
    for model in range(1, 25):
        path, = (CAST / "rig").glob(f"SK_SJ2_{model:02d}_*.blend")
        if hashlib.sha256(path.read_bytes()).hexdigest() != pins[path.relative_to(ROOT).as_posix()]:
            raise ValueError(f"Missing or modified R2 source for {model}")
        bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False)
        clothes, = [o for o in bpy.context.scene.objects if o.type == "MESH" and o.name.endswith("_Garments")]
        result[str(model)] = masks(model, pieces(clothes))
    return result


if __name__ == "__main__":
    option, = sys.argv[sys.argv.index("--") + 1:]
    rows = extract()
    text = "{\n" + ",\n".join(f'  "{i}": {json.dumps(v)}' for i, v in rows.items()) + "\n}\n"
    if option == "--write":
        CHARTS.write_text(text, encoding="utf-8", newline="\n")
    elif option != "--check" or text != CHARTS.read_text(encoding="utf-8"):
        raise ValueError("Check failed. Regenerate the garment chart table with --write.")
    print(f"Garment charts verified on {len(rows)} models.")
