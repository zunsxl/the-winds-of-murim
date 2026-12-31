"""Author and check the fixed looks for Shuangjin without loading a mesh.

  python -B -m tools.shuangjin.population.looks --check --coverage
  python -B -m tools.shuangjin.population.looks --write

Edit look_outfits.py. Only --write changes Looks.json. The tests concern dry
thread colours before weaving. Lighting, coverage and finish need city review.
"""
import argparse
import csv
import json
import math
import re
from collections import Counter, defaultdict
from functools import cache
from itertools import combinations, product

import numpy as np

from tools.dcc.shuangjin_r2 import surface_palette
from tools.shuangjin.common import frame
from tools.shuangjin.population import check, look_outfits
from tools.shuangjin.residents import garment_masks
from tools.ue_import import resident_loads

PAGE = check.DATA / "Looks.json"
REVIEWS = frame.ROOT / "docs/reviews/v0.4.0-looks"
RECHECKS = REVIEWS / "sixth/pairs.tsv"
FOLLOWUPS = (REVIEWS / "seventh/pairs.tsv", REVIEWS / "eighth/pairs.tsv")
TOTAL = check.RESIDENTS + check.VISITORS
DYES = ("main", "layer", "trim")
HEX = re.compile("[0-9a-f]{6}")
RANGES = {"hair": (1, 3), "weather": (-2, 2), "wear": (0, 3), "carry": (0, 1), "height": (97, 103)}
FIELDS = {"id", "model", *DYES, *RANGES}
# Only models proved to support removing a load may appear here. Select people separately.
OPTIONAL_LOAD_MODELS = frozenset(resident_loads.MODELS)
WITHOUT_LOAD = frozenset(look_outfits.WITHOUT_LOAD)

# Authoring margins in CIELAB, independent of hair, height and wear. A main field
# must differ on its own, and two close fields need much more distance in the layer.
MIN_MAIN = 12
MIN_PAIR = 22
# Reference-depth lamp margins (main, joint). The stricter limits would
# have caught 40 of the first 64 objections. Retain every disputed pair
# for a visual check, including those that cleared both numerical limits.
LAMP_MIN = (5, 12)
RECHECK_MIN = (11, 22)


def original(model):
    return dict(id=model, model=model, main="000000", layer="000000", trim="000000",
                hair=0, weather=0, wear=0, carry=0, height=100)


def build():
    if not WITHOUT_LOAD.issubset(range(check.FIRST + 1, TOTAL + 1)):
        raise ValueError("only a variant can have its load removed")
    rows = [original(i) for i in range(1, check.FIRST + 1)]
    for model, outfits in look_outfits.OUTFITS.items():
        for who, main, layer, trim, hair, weather, wear, height in outfits:
            rows.append(dict(id=who, model=model, main=main, layer=layer, trim=trim, hair=hair,
                             weather=weather, wear=wear, carry=int(who in WITHOUT_LOAD), height=height))
    return sorted(rows, key=lambda r: r["id"])


@cache
def lab(dye):
    return tuple(surface_palette.lab(surface_palette.linear(dye)))


@cache
def lantern(dye):
    """Stress-test dry cloth under warm light. The city's 2850 K lamps are
    approximately 1 : .45 : .125 in linear RGB when normalised to red.
    """
    return tuple(surface_palette.lab(surface_palette.linear(dye) * (1., .45, .125)))


def contrasts_at_night(row, previous):
    def distance(key):
        return math.dist(lantern(row[key]), lantern(previous[key]))

    return distance("main") >= 11 or distance("trim") >= 22


@cache
def original_dyes(model):
    """Read the actual main and layer pieces used by the masks. The original
    zeroes mean 'keep the maps'. Compare to the R2 painter's lifted thread
    targets and also protect the raw primary dyes from reuse.
    """
    key = garment_masks.roster()[model]
    path = garment_masks.CAST / f"{model:02d}/surface.json"
    surface = json.loads(path.read_text(encoding="utf-8"))
    main, layer, _ = garment_masks.GARMENTS[key]

    def lifted(name):
        g = surface["garments"][name]
        target = surface_palette.lifted(surface_palette.linear(g["dye"]), g["material"], {**surface, **g})
        return tuple(surface_palette.lab(target))

    raw = [lab(surface["garments"][name]["dye"]) for name in main.split()]
    return raw, list(product(map(lifted, main.split()), map(lifted, layer.split())))


@cache
def lamp_panel(original, dye):
    """Approximate DYE at reference depth, before wear, on a single lit thread."""
    base = surface_palette.from_lab(np.asarray(original))
    if dye is not None:
        thread = surface_palette.linear(dye)
        dry = thread @ (.2126, .7152, .0722)
        t = min(1., max(0., (dry - .027) / (.143 - .027)))
        gain = .73 + .30 * t * t * (3 - 2 * t)
        thread = (.885 * thread + .115 * dry) * gain / (1 + 2.8 * dry)
        base = .05 * base + .95 * thread
    return tuple(surface_palette.lab(base * (1., .45, .125)))


def night_pairs(rows):
    """Measure all same-cut pairs, including the painted original. Trim cannot hide a close pair."""
    by_model = defaultdict(list)
    for row in rows:
        by_model[row["model"]].append(row)
    for model, group in by_model.items():
        _, pieces = original_dyes(model)
        for left, right in combinations(sorted(group, key=lambda r: r["id"]), 2):
            def separation(field, original):
                a, b = (lamp_panel(original, None if r["id"] == model else r[field]) for r in (left, right))
                return math.dist(a, b)

            main = min(separation("main", a) for a, _ in pieces)
            layer = min(separation("layer", b) for _, b in pieces)
            yield model, left["id"], right["id"], main, layer


def disputed_pairs(path, rows):
    """Either reader can require a repeat. Keep the original and split votes, too."""
    models = {r["id"]: r["model"] for r in rows}
    repeats = set()
    with path.open(encoding="utf-8-sig", newline="") as stream:
        records = csv.DictReader(stream, delimiter="\t")
        required = {"model", "top", "bottom", "designer", "artReviewer"}
        if not required.issubset(records.fieldnames or ()):
            raise ValueError("expected a pair decision TSV with model, top, bottom, designer and artReviewer")
        for record in records:
            try:
                model, top, bottom = (int(record[k]) for k in ("model", "top", "bottom"))
            except (TypeError, ValueError) as error:
                raise ValueError(f"invalid pair IDs at line {records.line_num}") from error
            if top == bottom or models.get(top) != model or models.get(bottom) != model:
                raise ValueError(f"pair at line {records.line_num} disagrees with the cast")
            if record["designer"] != "PASS" or record["artReviewer"] != "PASS":
                repeats.add((model, min(top, bottom), max(top, bottom)))
    return repeats


def required_pairs(rows):
    """A later pass cannot silently drop an earlier objection from the regression set."""
    repeats = disputed_pairs(RECHECKS, rows)
    for report in FOLLOWUPS:
        repeats.update(disputed_pairs(report, rows))
    return repeats


def night_review(rows):
    """Show every unresolved comparison first, even if it is far apart in the lamp estimate."""
    repeats = required_pairs(rows)
    for pair in sorted(night_pairs(rows), key=lambda p: (p[:3] not in repeats, math.hypot(*p[3:]))):
        yield (*pair, pair[:3] in repeats)


def check_night_panels(rows, repeats=()):
    """Protect the minimum main and joint separation of the delivered set on every cut."""
    for model, left, right, main, layer in night_pairs(rows):
        field, joint = RECHECK_MIN if (model, left, right) in repeats else LAMP_MIN
        if main < field or math.hypot(main, layer) < joint:
            raise ValueError(f"looks {left} and {right} on model {model} lose their large panels in lantern light "
                             f"(main {main:.2f}, combined {math.hypot(main, layer):.2f}, need {field} and {joint})")


def check_row(row, who):
    label = f"look {who}"
    if not isinstance(row, dict) or row.keys() != FIELDS:
        raise ValueError(f"{label} has missing or unexpected fields")
    for field, value in row.items():
        if field in DYES:
            if not isinstance(value, str) or not HEX.fullmatch(value):
                raise ValueError(f"{label} {field} needs six lowercase hex digits")
        elif type(value) is not int:
            raise ValueError(f"{label} {field} must be an integer")
    if row["id"] != who or not 1 <= row["model"] <= check.FIRST:
        raise ValueError(f"{label} has the wrong id or model")
    if who <= check.FIRST:
        if row != original(who):
            raise ValueError(f"{label} must keep the original appearance")
        return
    if who > check.RESIDENTS and row["model"] in check.STRIKING:
        raise ValueError(f"visitor {who} cannot use rare model {row['model']}")
    for field, (low, high) in RANGES.items():
        if not low <= row[field] <= high:
            raise ValueError(f"{label} {field} must be within {low}..{high}")
    if row["carry"] and row["model"] not in OPTIONAL_LOAD_MODELS:
        raise ValueError(f"{label} cannot remove a load from model {row['model']}")


def check_cast(rows, residents):
    if sorted(r["id"] for r in residents) != list(range(1, check.RESIDENTS + 1)):
        raise ValueError("expected every resident once")
    for person in residents:
        who = person["id"]
        model = rows[who - 1]["model"]
        if model != person["model"] or model not in check.KINDS.get(person["kind"], ()):
            raise ValueError(f"look {who} disagrees with the resident's model or kind")
    counts = Counter(r["model"] for r in rows)
    for model in check.STRIKING:
        if counts[model] != check.FEW:
            raise ValueError(f"rare model {model} must stay at {check.FEW} residents")
    # After reserving 12 places, 298 looks divide into 17 groups of 14 and four of 15.
    for model in range(1, check.FIRST + 1):
        if model not in check.STRIKING and counts[model] not in (14, 15):
            raise ValueError(f"model {model} needs 14 or 15 looks")


def check_colours(rows, repeats=()):
    """Return the closest same-model distances, including the original garments."""
    closest_main = closest_pair = math.inf
    seen = defaultdict(list)
    combinations = {}
    for row in rows[check.FIRST:]:
        who, model = row["id"], row["model"]
        main, layer, trim = (lab(row[k]) for k in DYES)
        red, green, blue = bytes.fromhex(row["main"])
        luma = .2126 * red + .7152 * green + .0722 * blue
        if not 55 <= luma <= 115:
            raise ValueError(f"look {who} needs a dark midtone for the main cloth")
        # Modest chroma even in the trim. Separate the two large planes in
        # lightness so a hue change alone cannot conceal a flat outfit.
        for key, (light, a, b) in zip(DYES, (main, layer, trim)):
            if not 14 <= light <= 67 or math.hypot(a, b) > (24 if key == "main" else 28):
                raise ValueError(f"look {who} {key} is outside the muted cloth palette")
        if abs(main[0] - layer[0]) < 9 or min(math.dist(main, trim), math.dist(layer, trim)) < 10:
            raise ValueError(f"look {who} loses the layer or trim against the other cloth")

        raw, originals = original_dyes(model)
        nearest = min(math.dist(main, dye) for dye in raw)
        if nearest < MIN_MAIN:
            raise ValueError(f"look {who} is too close to model {model}'s original main dye")
        closest_main = min(closest_main, nearest)
        if not seen[model]:
            seen[model].extend((model, a, b) for a, b in originals)
        for other, a, b in seen[model]:
            field = math.dist(main, a)
            pair = math.hypot(field, math.dist(layer, b))
            if field < MIN_MAIN or pair < MIN_PAIR:
                raise ValueError(f"looks {other} and {who} on model {model} are too close "
                                 f"(main {field:.2f}, main and layer {pair:.2f})")
            # Long coats and work aprons can hide the second cloth. Preserve
            # contrast at the chest even when the lower panels also change.
            if model in (3, 7, 8, 9, 11, 12, 14, 15, 16, 17, 20, 21) and other > check.FIRST:
                if not contrasts_at_night(row, rows[other - 1]):
                    raise ValueError(f"looks {other} and {who} lose contrast in lantern light")
            closest_main, closest_pair = min(closest_main, field), min(closest_pair, pair)
        seen[model].append((who, main, layer))
        key = row["main"], row["layer"]
        if key in combinations:
            raise ValueError(f"looks {combinations[key]} and {who} reuse the same main and layer")
        combinations[key] = who
    check_night_panels(rows, repeats)
    return closest_main, closest_pair


def validate(rows, residents):
    if len(rows) != TOTAL:
        raise ValueError(f"expected {TOTAL} looks")
    for who, row in enumerate(rows, 1):
        check_row(row, who)
    check_cast(rows, residents)
    return check_colours(rows, required_pairs(rows))


def encode(rows):
    # One line per person, as in the district files. Validate bytes before replacing the page.
    body = ",\n".join(json.dumps(r) for r in rows)
    data = f'{{"schemaVersion": 1, "rows": [\n{body}\n]}}\n'.encode("utf-8")
    if len(data) > check.MAX_BYTES:
        raise ValueError("Looks.json exceeds 64 KiB")
    return data


def coverage(rows):
    """Show residents and visitor slots separately, with the models used by each kind."""
    for kind, models in check.KINDS.items():
        group = [r for r in rows if r["model"] in models]
        local = sum(r["id"] <= check.RESIDENTS for r in group)
        counts = Counter(r["model"] for r in group)
        detail = " ".join(f"{m:02d}={counts[m]}" for m in models)
        colours = {r["main"] for r in group if r["id"] > check.FIRST}
        yield f"{kind:12} {local:3} residents + {len(group) - local:2} visitors  {len(colours):2} main dyes  {detail}"
    for key in RANGES:
        variants = Counter(r[key] for r in rows[check.FIRST:])
        yield f"{key:12} " + " ".join(f"{k}={v}" for k, v in sorted(variants.items()))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true", help="compare to the checked-in page (default)")
    parser.add_argument("--coverage", action="store_true", help="report counts by kind, model and variant field")
    parser.add_argument("--night-review", action="store_true", help="list disputed pairs first, then rank the others")
    args = parser.parse_args()
    try:
        rows = build()
        field, pair = validate(rows, check.load()[0])
        data = encode(rows)
        if args.write:
            PAGE.write_bytes(data)
        else:
            with PAGE.open("rb") as source:
                if source.read(check.MAX_BYTES + 1) != data:
                    raise ValueError("Looks.json is stale. Check the outfits and run with --write")
    except (OSError, ValueError) as error:
        raise SystemExit(str(error)) from error
    print(f"{len(rows)} looks, {len(data)} bytes. Minimum same-model CIE76 {field:.3f} main, {pair:.3f} combined.")
    if args.coverage:
        print("\n".join(coverage(rows)))
    if args.night_review:
        print("model first second main layer combined (lamp CIE76, reference depth)")
        for model, a, b, main, layer, repeat in night_review(rows):
            mark = " recheck" if repeat else ""
            print(f"{model:02d} {a:3d} {b:3d} {main:5.2f} {layer:5.2f} {math.hypot(main, layer):5.2f}{mark}")


if __name__ == "__main__":
    main()
