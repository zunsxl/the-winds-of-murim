"""Native city sheets for two independent readings of ART-050. Keep the key out of both readings.

    python -B -m tools.shuangjin.residents.capture --presets epic,low --conditions noon,night --views figure,portrait,back
    python -B -m tools.shuangjin.residents.look_packets --controls

Run the two commands above on the comparison build. Then, on the candidate:

    python -B -m tools.shuangjin.residents.capture_looks
    python -B -m tools.shuangjin.residents.capture_looks --details
    python -B -m tools.shuangjin.residents.look_packets --round first

Each anonymous packet goes to one fresh reader. Supply its control and three references
only after the unaided record is frozen. Never resize, label or retouch a panel.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import random
import re
import shutil

from PIL import Image

from tools.shuangjin.residents import capture, capture_looks as looks


ROOT = capture.ROOT / "Saved/Residents/wardrobe"
CONTROLS = ROOT / "standing"
FIGURE = (560, 912)
LOW = (420, 684)


def write(path, data):
    path.write_text(json.dumps(data, indent=1) + "\n", encoding="utf8", newline="\n")


def crop_box(path, size, w, h):
    width, height = size
    if w > width or h > height:
        raise ValueError(f"undersize frame: {path}")
    left, top = (width - w) // 2, (height - h) // 2
    if path.name.startswith("portrait__") and h >= 1160:
        # Keep hat tips on the tallest variants. The control stays centred.
        top = 0
    if path.name == "shoulder__noon.png" and (w, h) == (990, 976):
        # Sheet d needs the hips as well as the sleeves. Keep a and c centred.
        top = height - h
    return [left, top, left + w, top + h]


def join(rows, target):
    """Pack rows of (frame, width, height). Copy just the native pixels and preserve the source rectangles."""
    width = max(sum(w for _, w, _ in row) for row in rows)
    heights = [max(h for _, _, h in row) for row in rows]
    if max(width, sum(heights)) > 2000:
        raise ValueError("oversize sheet")
    page = Image.new("RGB", (width, sum(heights)), (18, 18, 18))
    panels, y = [], 0
    for row, high in zip(rows, heights):
        x = 0
        for path, w, h in row:
            meta = json.loads(path.with_suffix(".json").read_text(encoding="utf8"))
            if capture.city_capture.digest(path) != meta["sha256"]:
                raise ValueError(f"image changed: {path}")
            with Image.open(path) as image:
                rect = crop_box(path, image.size, w, h)
                at = [x, y + (high - h) // 2]
                page.paste(image.crop(rect).convert("RGB"), at)
            panels.append(dict(file=path.relative_to(capture.OUT.parent).as_posix(), sha256=meta["sha256"],
                               frameSeal=meta["frameSeal"], box=rect, at=at))
            x += w
        y += high
    page.save(target, compress_level=2)
    return dict(sha256=capture.city_capture.digest(target), panels=panels)


def figure(frames):
    return [(frames[preset, "figure", when], *size) for preset, size in (("epic", FIGURE), ("low", LOW))
            for when in ("noon", "night")]


def controls():
    """Freeze the original cast before installing the wardrobe, including each build's input hashes."""
    cast = capture.on_disk()
    views = ("figure", "portrait", "back")
    shots, missing = capture.shot_list(cast, capture.cameras(cast, set(views)), ("epic", "low"), ("noon", "night"), views)
    build, seals = capture.build_inputs(), capture.people_seals(cast)
    if missing or len(shots) != 216 or not all(capture.reusable(shots, build, seals, cast)):
        raise ValueError("the comparison build needs 216 verified frames")
    frames = {}
    for shot in shots:
        path = looks.picture(shot)
        meta = json.loads(path.with_suffix(".json").read_text(encoding="utf8"))
        if meta["exec"] != ([] if shot["lens"] == "play" else [f"fov {capture.LENSES['face']:g}"]):
            raise ValueError(f"unexpected overrides on {path}")
        frames.setdefault(shot["id"], {})[shot["preset"], shot["view"], shot["condition"]] = path
    CONTROLS.mkdir(parents=True, exist_ok=False)

    def one(i):
        row = frames[i]
        extra = [(row["epic", view, when], 660, 1080)
                 for view, when in (("back", "noon"), ("portrait", "noon"), ("portrait", "night"))]
        return i, join([figure(row), extra], CONTROLS / f"{i:02d}.png")

    with ThreadPoolExecutor(4) as pool:
        sheets = dict(pool.map(one, sorted(frames)))
    write(CONTROLS / "key.json", dict(build=build, seals=seals, sheets=sheets))
    print(f"Froze {len(sheets)} control sheets from {len(shots)} checked pictures.")


def subjects(cast, rows):
    shots = looks.shot_list(cast, rows, ("epic", "low"), ("noon", "night"), ("figure",))
    shots.extend(looks.detail_shots(cast, rows))
    ready = looks.verified(shots, cast)
    frames = {}
    for shot in shots:
        path = looks.picture(shot)
        if path not in ready:
            raise ValueError(f"missing or stale frame {path}")
        frames.setdefault(shot["look"]["id"], {})[shot["preset"], shot["view"], shot["condition"]] = path
    if len(ready) != len(shots) or sorted(frames) != list(range(1, 311)):
        raise ValueError("incomplete or repeated frame list")
    return frames


def layout(frames, ids, heads, light, full):
    """Both quality presets on the same line. Reverse views and diagnostic lenses get more room."""
    def panel(row, view, w, h, when="noon", preset="epic"):
        return frames[row["id"]][preset, view, when], w, h

    # A sleeve can hide an entire book from both normal angles. Use the
    # same third angle with and without the load.
    loads = [panel(row, "load", 800, 1024) for row in (full, light)] if light["carry"] else []
    model = light["model"]
    wear = [(frames[i]["epic", "shoulder", "noon"], 990, 976) for i in looks.WEAR_RECHECKS.get(model, ())]
    for i in looks.LOWER_WEAR.get(model, ()):
        path = frames[i]["epic", "wear", "noon"]
        if model == 13:
            # The hem fits beside the two trays. Keep both shoulder views at full width.
            loads.append((path, 400, 1024))
        else:
            wear.append((path, 990, 976))

    # Use the spare row on sheet 08 for two details or the escort's hip.
    for k in range(0, len(ids), 2):
        rows = [figure(frames[i]) for i in ids[k:k + 2]]
        if len(rows) == 1:
            if model == 1:
                rows.append([(frames[i]["epic", "portrait", "night"], 990, 1080) for i in looks.PORTER_NIGHT])
            elif loads:
                rows.append(loads)
                loads = []
            elif wear:
                rows.append(wear)
                wear = []
        yield f"{1 + k // 2:02d}", rows

    yield "a", [[panel(row, "portrait", 660, 1200) for row in heads],
                [panel(row, "shoulder", 660, 800) for row in heads]]
    # The cook's rear camera has to come in to 2.3 m. Keep the entire vertical frame
    # on all the backs and put the three more distant level checks below them.
    yield "b", [[panel(row, "back", 980, 1440) for row in (full, light)],
                [panel(light, view, 660, 560) for view in capture.LEVELS]]
    rain = [(frames[i][preset, "figure", "rainnoon"], w, h)
            for preset, w, h in (("epic", 560, 840), ("low", *LOW))
            for i in (light["model"], light["id"])]
    yield "c", [[panel(light, view, 990, 1160, "night") for view in ("portrait", "shoulder")], rain]
    if loads or wear:
        yield "d", [row for row in (loads, wear) if row]


def reading_order(members, repeats, rng, further=()):
    """Join disputed pairs into runs, then shuffle runs and flip their directions.

    A row can have two neighbours, e.g. 148 / 9 / 129 / 277. Keep the
    original runs intact. Join later pairs wherever the ends are free.
    Every request, even a third neighbour or a cycle, stays in the key.
    """
    runs = {i: [i] for i in members}
    for required, pairs in ((True, repeats), (False, further)):
        for _, a, b in sorted(pairs):
            if a not in runs:
                continue
            left, right = runs[a], runs[b]
            if left is right or a not in (left[0], left[-1]) or b not in (right[0], right[-1]):
                if required:
                    raise ValueError("branching or cyclic disputes need a separate comparison")
                continue
            run = (left if left[-1] == a else left[::-1]) + (right if right[0] == b else right[::-1])
            for i in run:
                runs[i] = run

    singles = [i for i in members if len(runs[i]) == 1]
    rng.shuffle(singles)
    groups = []
    for i, run in runs.items():
        if i != run[0] or len(run) == 1:
            continue
        group = run if rng.choice((True, False)) else run[::-1]
        if len(group) % 2 and singles:
            group = [*group, singles.pop()]
        groups.append(group)
    groups.extend(singles[i:i + 2] for i in range(0, len(singles), 2))
    rng.shuffle(groups)
    # Put unpaired tails last so two-row comparisons fit on one sheet.
    groups.sort(key=lambda group: len(group) % 2)
    return [i for group in groups for i in group]


def packet(root, frames, rows, standing):
    """Randomise within each cut and give each role its own aliases and reading order."""
    root.mkdir(parents=True, exist_ok=False)
    rng = random.SystemRandom()
    groups = list(looks.samples(rows))
    repeats = looks.outfits.disputed_pairs(looks.outfits.RECHECKS, rows)
    requested = looks.outfits.required_pairs(rows)
    ids = [model for model, *_ in groups]
    orders = {role: rng.sample(ids, len(ids)) for role in ("D", "R")}

    def one(group):
        model, heads, light, full = group
        members = [r["id"] for r in rows if r["model"] == model]
        members = reading_order(members, repeats, rng, requested - repeats)
        aliases = [f"{role}{order.index(model) + 1:02d}" for role, order in orders.items()]
        first, other = [root / alias for alias in aliases]
        first.mkdir()
        other.mkdir()
        sheets = {}
        for name, parts in layout(frames, members, heads, light, full):
            file = name + ".png"
            sheets[file] = join(parts, first / file)
            shutil.copyfile(first / file, other / file)
            if capture.city_capture.digest(other / file) != sheets[file]["sha256"]:
                raise ValueError(f"packets differ at {file}")
        control = CONTROLS / f"{model:02d}.png"
        if capture.city_capture.digest(control) != standing["sheets"][str(model)]["sha256"]:
            raise ValueError(f"control changed at {model}")
        if len(sheets) + 4 > 15:
            raise ValueError("too many images for one reading")
        comparisons = [[a, b] for m, a, b in sorted(requested) if model == m]
        return dict(model=model, aliases=aliases, ids=members, comparisons=comparisons, heads=[r["id"] for r in heads],
                    light=light["id"], full=full["id"], sheets=sheets)

    with ThreadPoolExecutor(4) as pool:
        people = list(pool.map(one, groups))
    write(root / "key.json", dict(schemaVersion=1, catalogue=capture.seal(rows), standing=standing, models=people))
    print(f"{sum(len(p['sheets']) for p in people)} sheets per reader across {len(groups)} packets.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--controls", action="store_true")
    mode.add_argument("--round")
    args = parser.parse_args()
    if fault := capture.city_capture.compiled.stale(capture.ROOT):
        parser.error(fault)
    if json.loads(capture.importer.GAME.read_text(encoding="utf8")).get("validation") != "reopened":
        parser.error("verify the saved residents before making a packet")
    if args.controls:
        controls()
        return
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", args.round):
        parser.error("choose a new name of letters, numbers, underscores and hyphens")
    rows, _ = looks.catalogue()
    standing = json.loads((CONTROLS / "key.json").read_text(encoding="utf8"))
    packet(ROOT / args.round, subjects(capture.on_disk(), rows), rows, standing)


if __name__ == "__main__":
    main()
