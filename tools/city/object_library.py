"""Named index of every placeable Shuangjin object, so a spec can commission real assets by ID.

python -B tools/city/object_library.py --write    regenerate docs/references/shuangjin-object-library.json
python -B tools/city/object_library.py --find tea  search by word
"""

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools/city"), str(ROOT / "tools/dcc")]
import shuangjin_common as sj

LIBRARY = ROOT / "docs/references/shuangjin-object-library.json"

# Names follow the shape and series each builder actually models. Index = series.
FURNITURE = (
    ("two-drawer walnut table", "firebox table with clay hearth", "pair of small tea tables", "one-drawer writing desk",
     "panelled shop table", "workbench with stock shelf", "four-drawer bench", "pierced-apron altar table"),
    ("cushioned square stool", "framed stool", "turned drum stool", "cushioned scholar stool", "slatted stool",
     "tall drum stool", "banded stool", "ceremonial drum stool"),
    ("bedded daybed", "long lidded chest", "two-rail couch", "three-rail couch", "two-part chest", "three-part chest",
     "four-part chest", "shrine couch"),
    ("drawer cabinet", "crockery and flask cabinet", "bowl and caddy cabinet", "folded-goods cabinet",
     "tea-cargo cabinet", "cloth-bolt cabinet", "scroll-rack cabinet", "offering-ware cabinet"),
    ("one-drawer console", "two-drawer console", "three-drawer console", "four-drawer console",
     "closed serving counter", "two-drawer stock console", "three-drawer stock console", "four-drawer stock console"),
    ("folding panorama screen", "open lattice partition", "tall folding screen", "plain folding screen",
     "close lattice partition", "rack of wrapped staves", "dense lattice partition", "low-rail folding screen"),
)
DECOR = {
    1: "lantern box", 7: "tiered bamboo steamer", 13: "iron tea kettle on stove", 17: "tea tray with three cups",
    22: "rack of six scrolls", 23: "iron pan, jar and ladle", 28: "brass balance scale", 29: "abacus",
    31: "small banded barrel", 37: "stoppered sack jar", 43: "bronze offering censer", 45: "candle stand",
    46: "row of name tablets",
}
DECOR_FORMS = ("corded lidded jar", "open basket of supplies", "pot with coiled cord", "small hanging-tool rack",
               "tray of cups and jar", "banded lidded box")
TRADE = {
    "Stall": ("canopied steamer cart", "flat market counter", "tiered produce stall", "covered goods booth"),
    "Goods": ("small parcel tray", "large parcel tray", "tall storage jar", "tray of rolls", "sample tray",
              "stacked rolls"),
    "Freight": ("slatted crate", "bound crate", "lidded barrel", "loaded parcel sled"),
    "Fishing": ("net-mending frame", "cane fish trap", "bundled oars", "rope spool on stand"),
    "Amenity": ("long bench", "drawer serving table", "bound notice pillar", "carved stone basin"),
    "Domestic": ("wash tub with folded cloth", "folding and sewing bench", "drying frame with cloth",
                 "tub of upright canes"),
    "Garden": ("potted shrub", "planter box shrub", "tall potted tree", "wide planter hedge"),
    "Ritual": ("spirit-tablet pillar", "offering table", "tall incense burner", "large standing censer"),
}
SIGN_WORDS = {
    0: ("tea", "wine", "rice", "cloth", "medicine", "incense"),
    1: ("inn", "cloth dealer", "boat dealer", "south-north goods", "tea dealer", "wine dealer", "rice dealer",
        "medicine dealer", "incense dealer"),
    2: ("boat", "travel", "south", "north", "tea", "wine"),
    3: ("mountain", "water", "spring", "good fortune", "medicine", "rice"),
    4: ("cloth", "incense", "tea", "wine", "rice", "medicine"),
}
SIGN_FORMS = ("hanging cloth banner", "wide board", "tall cloth banner", "square board", "long fascia board")
LIGHT = {"StreetLantern": "hanging lantern", "InteriorLamp": "standing lamp", "HearthEmbers": "ember hearth",
         "SignalBeacon": "signal brazier", "LanternGarland": "lantern garland"}
TRACE = {
    "Ceramic": ("tea bowl", "deep bowl", "serving dish", "handled jug", "bud bottle", "spoon and rest",
                "covered dish", "incense cup"),
    "Document": ("bound register", "rolled scroll", "open ledger page", "labelled booklet"),
    "Textile": ("folded garment", "folded blanket", "laid cloth length", "folded cloth stack"),
    "Personal": ("small tie case", "comb or tool roll", "thread spool", "thread dish"),
    "Meal": ("leaf dish of grain", "bamboo plate of food", "grain scoop", "open food parcel"),
    "Medicine": ("dropper vial", "medicine crock", "rack of packets", "stoppered vial"),
    "Wear": ("foot-wear mark", "scattered chips", "drag scratches", "damp joint stain"),
}
MOUNT = {"Suspension": "hang", "ContactPlane": "mark"}


def name_of(stem, category):
    number = int(stem[-2:]) - 1
    if category == "Furniture":
        series, form = divmod(number, 6)
        return FURNITURE[form][series]
    if category == "Decor":
        return DECOR.get(number + 1) or DECOR_FORMS[number % 6]
    if category == "Goods" and number >= 48:
        return "rack of drying " + ("chillies", "flower buds", "rice ears")[number % 3]
    if category == "Freight":
        series, form = divmod(number, 4)
        if form == 0 and series < 4:
            return "open tea chest" if not series else "open chest of parcels"
        if form == 1 and series >= 4:
            return "banded strongbox"
        if form == 2 and series >= 4:
            return "woven shipping hamper"
        if form == 3 and series >= 7:
            return "loaded handcart"
    if category == "Ritual" and number in (0, 4):
        return ("wish-paper stand", "wish-tablet stand")[number // 4]
    if category == "Fishing" and number % 4 == 2 and number < 12:
        return "bundled oars"
    if category == "Sign":
        series, form = divmod(number, 5)
        words = SIGN_WORDS[form]
        return f"{SIGN_FORMS[form]} reading '{words[series % len(words)]}'"
    if category in TRADE:
        return TRADE[category][number % len(TRADE[category])]
    if category in TRACE:
        return TRACE[category][number % len(TRACE[category])]
    return LIGHT[category]


def build(root=ROOT):
    rows = {}
    for stem, row in sj.load_catalog(root).items():
        if not row.get("counted"):
            continue
        prefix = stem.split("_")[1]
        mount = MOUNT.get(row.get("pivot")) or ("top" if prefix == "Trace" or row["category"] in ("Decor", "Goods")
                                                else "floor")
        rows[stem] = dict(name=name_of(stem, row["category"]), group=row["category"], sizeCm=row["spanCm"], mount=mount)
    return rows


def load(root=ROOT):
    path = Path(root) / LIBRARY.relative_to(ROOT)
    return json.loads(path.read_text(encoding="utf-8"))["objects"] if path.is_file() else build(root)


def main():
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("--write", action="store_true")
    cli.add_argument("--find", default="")
    args = cli.parse_args()
    rows = build()
    if args.write:
        lines = ",\n".join(f"    {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}" for k, v in sorted(rows.items()))
        LIBRARY.write_text('{\n  "note": "Generated by tools/city/object_library.py --write",\n  "objects": {\n'
                           + lines + "\n  }\n}\n", encoding="utf-8")
        print(f"{len(rows)} objects -> {LIBRARY.relative_to(ROOT)}")
    for stem, row in sorted(rows.items()):
        if args.find and args.find.lower() in (row["name"] + row["group"]).lower():
            print(f"{stem:28} {row['name']:44} {row['sizeCm']} {row['mount']}")


if __name__ == "__main__":
    main()
