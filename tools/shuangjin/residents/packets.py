"""Rebuild two independent, anonymised AC-009 packets from the verified city frames.

    python -B -m tools.shuangjin.residents.capture
    python -B -m tools.shuangjin.residents.packets <new-round-name>

Give each reviewer only their own D or R directory. Withhold key.json, source frames,
prior findings and all controls until the unaided reading is on record. The PNGs are
native centre crops. Read left to right and then down for the four gaze directions.
"""
from __future__ import annotations

import argparse
import json
import random
import re
import shutil
from concurrent.futures import ThreadPoolExecutor

from tools.shuangjin.residents import capture


def subjects(cast):
    """Every prescribed frame, allowing only distance pairs blocked by the city."""
    if sorted(row["id"] for row in cast) != list(range(1, 25)):
        raise ValueError("the whole cast is required")
    shots, missing = capture.shot_list(cast, capture.cameras(cast), ("epic", "low"), ("noon", "night"), capture.GROUPS)
    good = capture.verified(cast)
    groups = {r["id"]: {} for r in cast}
    for shot in shots:
        view, condition = shot["view"], shot["condition"]
        path = capture.folder(shot) / f"{view}__{condition}.png"
        if path not in good:
            raise ValueError(f"missing or stale frame {path}")
        record = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
        expected = [] if shot["lens"] == "play" else [f"fov {capture.LENSES['face']:g}"]
        if record.get("exec") != expected:
            raise ValueError(f"diagnostic override in {path}")
        groups[shot["id"]][shot["preset"], view, condition] = path
    for number, view, reason in missing:
        if view in ("left", "right"):
            continue
        if not view.startswith("lod") or ("epic", "lod" + str(capture.PARTNER[int(view[3:])]), "noon") in groups[number]:
            raise ValueError(f"{number} lacks {view}: {reason}")
    return groups, missing


def layout(number, frames):
    """Ten sheets at most, the same for both reviewers. None is wider or taller than 2000 pixels, because a viewer that
    has to shrink a sheet hides what it is for."""
    play = [("epic", view, when) for view in ("shoulder", "left", "right") for when in ("noon", "night")]
    yield "01-front", (1000, 1280), [frames[key] for key in play[:2]]
    for name, keys in (("02-one-side", play[2:4]), ("03-other-side", play[4:])):
        if keys[0] in frames:
            yield name, (1000, 1280), [frames[key] for key in keys]
    yield "04-figure", (660, 1320), [frames["epic", view, when] for view, when in
                                     (("figure", "noon"), ("figure", "night"), ("back", "noon"))]
    yield "05-low-and-closed", (660, 1040), [frames["low", "figure", "noon"], frames["low", "figure", "night"],
                                             frames["epic", "shoulder-closed", "noon"]]
    pairs = [frames["epic", f"lod{cm}", "noon"] for pair in capture.LOD_PAIRS.get(number, capture.LOD_PAIRS[0]) for cm in pair
             if ("epic", f"lod{pair[0]}", "noon") in frames]
    if pairs:
        yield "06-distance", (580, 690), pairs
    yield "07-levels", (660, 1170), [frames["epic", view, "noon"] for view in capture.LEVELS]
    yield "08-face", (1000, 1400), [frames["epic", "portrait", when] for when in ("noon", "night")]
    yield "09-low-face", (900, 1040), [frames["low", "portrait", when] for when in ("noon", "night")]
    yield "10-eyes", (640, 580), [*(frames["epic", "eyes-" + view, "noon"] for view in capture.EYES),
                                  *(frames["low", view, "noon"] for view in capture.LOW_EYES)]


def join(paths, size, target):
    """No scaling, enhancement or text on the images. The original SHA-256s and boxes stay in the separate key."""
    from PIL import Image

    width, height = size
    # A turn moves the eye pair horizontally by up to 142 px and vertically by 201 px
    # from the centre. Keep the entire arc on the sheet, including the outer lashes.
    columns = {4: 2, 9: 3}.get(len(paths), len(paths))
    sheet = Image.new("RGB", (width * columns, height * (len(paths) // columns)))
    sources = []
    for index, path in enumerate(paths):
        record = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
        if capture.city_capture.digest(path) != record["sha256"]:
            raise ValueError(f"source changed during assembly: {path}")
        with Image.open(path) as image:
            x, y = (image.width - width) // 2, (image.height - height) // 2
            if min(x, y) < 0:
                raise ValueError(f"{path} is smaller than its crop")
            box = (x, y, x + width, y + height)
            sheet.paste(image.crop(box).convert("RGB"), ((index % columns) * width, (index // columns) * height))
        sources.append(dict(file=path.relative_to(capture.OUT).as_posix(), sha256=record["sha256"],
                            frameSeal=record["frameSeal"], box=box))
    sheet.save(target, compress_level=2)
    return dict(sha256=capture.city_capture.digest(target), columns=columns, sources=sources)


def make_packet(root, groups, missing):
    """Discard no prior round. Never issue a key for a partial set."""
    root.mkdir(parents=True, exist_ok=False)
    ids = sorted(groups)
    rng = random.SystemRandom()
    orders = {role: rng.sample(ids, len(ids)) for role in ("D", "R")}

    def one(number):
        aliases = [f"{role}{order.index(number)+1:02d}" for role, order in orders.items()]
        first, other = [root / alias[0] / alias for alias in aliases]
        for directory in (first, other):
            directory.mkdir(parents=True)
        sheets = {}
        for name, size, paths in layout(number, groups[number]):
            file = name + ".png"
            sheets[file] = join(paths, size, first / file)
            shutil.copyfile(first / file, other / file)
            if capture.city_capture.digest(other / file) != sheets[file]["sha256"]:
                raise ValueError("the packets differ")
        return dict(id=number, aliases=aliases, sheets=sheets)

    with ThreadPoolExecutor(4) as pool:
        people = list(pool.map(one, ids))
    key = dict(schemaVersion=1, blockedDistances=missing, residents=people)
    (root / "key.json").write_text(json.dumps(key, indent=1) + "\n", encoding="utf-8", newline="\n")
    return sum(len(p["sheets"]) for p in people)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("name")
    args = parser.parse_args()
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", args.name):
        parser.error("choose a name of letters, numbers, underscores and hyphens")
    if fault := capture.city_capture.compiled.stale(capture.ROOT):
        parser.error(fault)
    if json.loads(capture.importer.GAME.read_text(encoding="utf-8")).get("validation") != "reopened":
        parser.error("verify the normal import before making a packet")
    root = capture.ROOT / "Saved/Residents/packets" / args.name
    groups, missing = subjects(capture.on_disk())
    print(f"{make_packet(root, groups, missing)} sheets per role in {root.relative_to(capture.ROOT)}")


if __name__ == "__main__":
    main()
