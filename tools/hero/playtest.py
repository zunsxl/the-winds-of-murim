"""Runs the hero playtests in the real city and judges them by the baselines. See tests/playtest/hero/README.md.

  python tools/hero/playtest.py                         every script at every time step it asks for
  python tools/hero/playtest.py PT-36 PT-39-obstacles   some of them, by the start of their names
  python tools/hero/playtest.py PT-39 --fps 30          one time step
  python tools/hero/playtest.py --packaged              in the Win64 package that package.py built
  python tools/hero/playtest.py --judge-only            judge the logs that are already there again
  python tools/hero/playtest.py --zip                   also pack the results folder into one file

The same command goes on where it stopped: a script that has all its logs from this very build is not played again.
--again plays it anyway. A script that crashes the game is named, and the ones after it still run.
Everything lands in Saved/HeroPlaytest/<editor|packaged>. A log that is missing or cut short is BLOCKED, never a pass.
PT-39 and PT-40 run without a renderer, because they judge only movement and collision.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import time
import uuid
import zipfile
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tools/shuangjin/engine")]
from tools.hero import rules, telemetry  # noqa: E402

SCRIPTS = ROOT / "tests/playtest/hero"
RESULTS = ROOT / "Saved/HeroPlaytest"
MAP = "/Game/Maps/L_ShuangjinCrossings"
STEPS = (30, 60, 120)
CHECKS = {
    "PT-36": "Speed and rhythm", "PT-37": "Start, stop, reverse and input delay", "PT-38": "Foot contact",
    "PT-39": "Snagging", "PT-40": "Furniture", "PT-41": "Doors and stairs", "PT-42": "Walk toggle", "PT-43": "Jump",
    "PT-44": "Falls and water", "PT-45": "Resting frame", "PT-46": "Steady lens, limit and hands off",
    "PT-47": "Mouse wins, same at any frame rate", "PT-48": "Threshold", "PT-49": "Corner", "PT-50": "Pumping",
    "PT-51": "Readability",
}
ORDER = (rules.FAIL, rules.BLOCKED, rules.REVIEW, rules.RECORDED, rules.PASS)


def select(wanted):
    scripts = [json.loads(path.read_text(encoding="utf-8")) for path in sorted(SCRIPTS.glob("PT-*.json"))]
    missing = [name for name in wanted if not any(s["id"].startswith(name) for s in scripts)]
    if missing or not scripts:
        raise SystemExit(f"no hero script starts with {', '.join(missing) or 'PT-'}")
    return [s for s in scripts if not wanted or any(s["id"].startswith(name) for name in wanted)]


def launches(scripts, steps):
    """One game start per time step, picture size and renderer. Pictures and logs never share a start with another size."""
    groups = {}
    for script in scripts:
        for fps in script["fps"]:
            if fps in steps:
                groups.setdefault((fps, *script["resolution"], script["headless"]), []).append(script)
    return groups


def arguments(manifest, tag, run_id, fps, width, height, headless):
    return [f"-PlaytestBatch={manifest}", "-ForceSeed=20260101", f"-PlaytestRunId={run_id}",
            f"-MurimPlaytestIni=Saved/Playtest/hero_{tag}.ini", "-nullrhi" if headless else "-RenderOffscreen", "-Windowed",
            f"-ResX={width}", f"-ResY={height}", "-ForceRes", "-nosound", "-unattended", "-usefixedtimestep", f"-fps={fps}",
            "-Deterministic", "-devlog", "-stdout", "-FullStdOutLogOutput"]


def start_editor(args, log_name):
    from run import LOGS, launch
    (LOGS / log_name).unlink(missing_ok=True)  # when the start is refused, an older log must not speak for it
    launch([MAP, "-game", *args], log_name, {}, success="Playtest script finished: PASS")
    return LOGS / log_name


def start_package(args, log_name):
    import package
    from tools.shuangjin.common.dcc import Lock
    log = package.LOGS / log_name
    log.unlink(missing_ok=True)
    with Lock():
        if package.run_logged([str(package.archive() / package.EXE), *args], log, package.archive() / package.GAME):
            print(f"the packaged game ended with an error, see {log.name}", flush=True)
    return log


def digest(*parts):
    return hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()


def build_identity(packaged):
    """What the logs stand for: source, modules and the content that decides how the hero moves, looks and stands."""
    import compiled
    build = compiled.identity(ROOT)
    if packaged:
        import package
        build["packageSha256"] = package.verify()["packageSha256"]
    files = [ROOT / "Content/Maps/L_ShuangjinCrossings.umap"]
    files += [path for folder in ("Characters", "Data") for path in (ROOT / "Content" / folder).rglob("*") if path.is_file()]
    hashes = {path.relative_to(ROOT).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
              for path in sorted(files) if path.is_file()}
    return {**build, "contentSha256": digest(hashes)}


class Progress:
    """Which scripts are done, in progress.json beside the logs. Written after every start, so nothing is lost."""

    def __init__(self, target, build):
        self.target, self.build, self.path = target, build, target / "progress.json"
        try:
            self.data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.data = {}
        self.data.setdefault("done", {})
        self.data.setdefault("faults", {})
        self.data.setdefault("steps", {})  # what each log was played from, for judging it again later

    def save(self):
        self.path.write_text(json.dumps({**self.data, "build": self.build}, indent=1) + "\n", encoding="utf-8")

    def stamp(self, script):
        return digest(script, self.build)

    def is_done(self, script, fps):
        return self.data["done"].get(f"{script['id']}@{fps}") == self.stamp(script) and all(
            (self.target / str(fps) / name).is_file() for name in script["evidence"])

    def collect(self, game):
        """Take in what the last start wrote, also when the runner itself was stopped. Returns the scripts that finished."""
        last = self.data.pop("started", None)
        if not last:
            return []
        captures, out, finished = game / "Saved/PlaytestCaptures", self.target / str(last["fps"]), []
        out.mkdir(parents=True, exist_ok=True)
        for script in last["scripts"]:
            whole = True
            for name in script["evidence"]:
                whole &= wrote(captures / name, last["runId"])
                for file in (name, *([Path(name).with_suffix(".meta.json").name] if name.endswith(".png") else [])):
                    if (captures / file).is_file():
                        shutil.move(captures / file, out / file)
            key = f"{script['id']}@{last['fps']}"
            self.data["done"].pop(key, None)
            self.data["steps"][key] = last.get("steps", {}).get(script["id"], "")
            if whole:
                finished.append(script["id"])
                self.data["done"][key] = last["stamps"][script["id"]]
        self.save()
        return finished


def wrote(path, run_id):
    """True for a file of this very start. A leftover must never stand in for a log that was not written."""
    side = path.with_suffix(".meta.json") if path.suffix == ".png" else path
    try:
        data = json.loads(side.read_text(encoding="utf-8-sig"))
        return path.is_file() and data["runId"] == run_id and data.get("completed", True) is True
    except (OSError, ValueError, KeyError, TypeError):
        return False


def sort_faults(text, names):
    """script -> its faults, from the game's own lines: `Playtest assertion failed: hero_place (PT-40: set-up fault ...)`."""
    faults = {name: [] for name in names}
    for line in text.splitlines():
        fault = line.partition("Playtest assertion failed: ")[2].strip()
        what, _, detail = fault.partition(" (")
        owner, _, reason = detail.partition(": ")
        if fault and owner in faults:
            fault = f"{what} ({reason}"
        elif fault:
            owner = names[0]
            fault += ", script not named"
        if fault and fault not in faults[owner]:
            faults[owner].append(fault)
    return faults


def play(game, group, key, progress, starter):
    """One start of the game. Returns the scripts that finished."""
    fps, width, height, headless = key
    tag = f"{fps}_{width}x{height}" + ("_headless" if headless else "")
    folder, captures = game / "Saved/HeroPlaytest/scripts" / tag, game / "Saved/PlaytestCaptures"
    folder.mkdir(parents=True, exist_ok=True)
    paths = []
    for script in group:
        path = folder / f"{script['id']}.json"
        path.write_text(json.dumps(script, separators=(",", ":")), encoding="utf-8", newline="\n")
        paths.append(path.relative_to(game).as_posix())
        for name in script["evidence"]:
            for file in (name, Path(name).with_suffix(".meta.json").name):
                (captures / file).unlink(missing_ok=True)
                (progress.target / str(fps) / file).unlink(missing_ok=True)
    manifest = folder / "batch.json"
    manifest.write_text(json.dumps({"schemaVersion": 1, "scripts": paths}), encoding="utf-8", newline="\n")
    run_id, begun = uuid.uuid4().hex, time.monotonic()
    progress.data["started"] = {
        "fps": fps, "runId": run_id, "stamps": {s["id"]: progress.stamp(s) for s in group},
        "steps": {s["id"]: digest(s.get("steps")) for s in group},
        "scripts": [{"id": s["id"], "evidence": s["evidence"]} for s in group]}
    progress.save()
    log = starter(arguments(manifest.relative_to(game).as_posix(), tag, run_id, fps, width, height, headless),
                  f"hero-{progress.target.name}-{tag}.log")
    text = log.read_text(encoding="utf-8", errors="replace") if log.is_file() else ""
    (progress.target / "logs").mkdir(exist_ok=True)
    if log.is_file():
        shutil.copy2(log, progress.target / "logs" / f"{tag}-{run_id[:8]}.log")
    finished = progress.collect(game)
    faults = sort_faults(text, [script["id"] for script in group])
    if f"Load map complete {MAP}" not in text and f"Bringing World {MAP}." not in text:
        faults[group[0]["id"]].append("the game never opened the city")
    for name, found in faults.items():
        progress.data["faults"].pop(f"{name}@{fps}", None)
        if found:
            progress.data["faults"][f"{name}@{fps}"] = found
    progress.save()
    print(f"{tag}: {len(finished)} of {len(group)} scripts, {time.monotonic() - begun:.0f} s", flush=True)
    return finished


def play_all(game, scripts, steps, progress, starter, again=False):
    """Every start that is still needed. After a crash the scripts behind the one that failed get a new start."""
    if finished := progress.collect(game):
        print(f"kept {len(finished)} scripts from the start that was interrupted", flush=True)
    for key, group in sorted(launches(scripts, steps).items()):
        waiting = [s for s in group if again or not progress.is_done(s, key[0])]
        if len(waiting) < len(group):
            print(f"1/{key[0]} s: {len(group) - len(waiting)} of {len(group)} scripts are done already", flush=True)
        while waiting:
            finished = play(game, waiting, key, progress, starter)
            left = [s for s in waiting if s["id"] not in finished]
            if left:
                print(f"  {left[0]['id']} did not finish, going on without it", flush=True)
            # The game plays them in order, so whatever stands behind the first failure may never have been reached.
            waiting = left[1:]


def picture_fault(path):
    """Why this picture is no evidence, or an empty string."""
    if not path.is_file():
        return "no picture"
    try:
        hero = json.loads(path.with_suffix(".meta.json").read_text(encoding="utf-8-sig"))["hero"]
        if hero["stillCompiling"]:
            return f"NOT READY: {hero['stillCompiling']} shaders, textures or meshes were still being built"
        return hero["setupFault"] or ("" if hero["grounded"] else "she was not standing on the ground")
    except (OSError, ValueError, KeyError, TypeError):
        return "the picture has no record of the hero"


def routes_of(script, log):
    """The points of each walk that she was sent on while this log was open."""
    routes, opened = [], False
    for step in script.get("steps", ()):
        if step["op"] == "hero_log_begin":
            opened = step["output"] == log
        elif step["op"] == "hero_route" and opened:
            routes.append(step["waypointsCm"])
    return routes


def replaced_scripts(scripts, steps, target):
    """{(script, fps)} whose logs were played by other steps than the script has now. Their numbers would mislead."""
    played = Progress(target, {}).data["steps"]
    unknown = sum(f"{s['id']}@{fps}" not in played for s in scripts for fps in s["fps"] if fps in steps)
    if unknown:
        print(f"{unknown} scripts have no record of the steps they were played from. If a script changed since, play it again")
    return {(s["id"], fps) for s in scripts for fps in s["fps"]
            if played.get(f"{s['id']}@{fps}", digest(s.get("steps"))) != digest(s.get("steps"))}


class Logs:
    """The logs of one script, each read once. One that may not be judged raises BadLog with the reason."""

    def __init__(self, script, target, replaced):
        self.script, self.target, self.replaced, self.read = script, target, replaced, {}

    def get(self, fps, name):
        if (self.script["id"], fps) in self.replaced:
            raise rules.BadLog("the script has changed since this log was played. Play it again")
        if (fps, name) not in self.read:
            log = telemetry.load(self.target / str(fps) / name)
            if log.fps != fps:
                raise rules.BadLog(f"the log ran at {log.fps} fps")
            self.read[fps, name] = log
        return self.read[fps, name]


def judge_one(script, check, fps, logs):
    params = dict(check["params"])
    if check["rule"] in rules.WITH_ROUTES:
        params["routes"] = routes_of(script, check["log"])
    try:
        return rules.apply(check["rule"], logs.get(fps, check["log"]), params)
    except rules.BadLog as error:
        return [rules.Result(rules.BLOCKED, check["params"].get("subject", check["rule"]), note=str(error))]


def judge_several(rule, wanted, logs, params=None):
    """A rule that reads more than one log. `wanted` is {what the rule calls it: (fps, file)}."""
    try:
        return {**rules.TOGETHER, **rules.ACROSS}[rule](
            {key: logs.get(*which) for key, which in wanted.items()}, **(params or {}))
    except rules.BadLog as error:
        return [rules.Result(rules.BLOCKED, rule, note=str(error))]


def judge(scripts, steps, target):
    """Every check at every time step it asks for. The reason comes with each result."""
    rows = []

    def add(script, fps, results, **more):
        rows.extend({"id": script["id"], "check": CHECKS[script["id"][:5]], "fps": fps, **r.row(), **more} for r in results)

    replaced = replaced_scripts(scripts, steps, target)
    for script in scripts:
        logs = Logs(script, target, replaced)
        pictures = [name for name in script["evidence"] if name.endswith(".png")]
        for fps in (f for f in script["fps"] if f in steps):
            for check in script["checks"]:
                add(script, fps, judge_one(script, check, fps, logs), log=check["log"])
            for check in script.get("together", ()):
                wanted = {name.removesuffix(".json"): (fps, name) for name in check["logs"]}
                add(script, fps, judge_several(check["rule"], wanted, logs))
            faults = {name: picture_fault(target / str(fps) / name) for name in pictures}
            add(script, fps, [rules.Result(rules.BLOCKED, name, note=fault) for name, fault in faults.items() if fault])
        for check in script.get("across", ()):
            add(script, 0, judge_several(check["rule"], {fps: (fps, check["log"]) for fps in STEPS}, logs,
                                         check.get("params")))
    return rows


def table(rows):
    """One line per check and time step: how many of each, and the worst result."""
    lines = ["| ID | Check | Step | PASS | FAIL | BLOCKED | Recorded | To look at |", "|---|---|---|---|---|---|---|---|"]
    groups = {}
    for row in rows:
        groups.setdefault((row["id"][:5], row["fps"]), []).append(row["status"])
    for (check, fps), found in sorted(groups.items()):
        count = Counter(found)
        step = f"1/{fps} s" if fps else "all three"
        lines.append(f"| {check} | {CHECKS[check]} | {step} | {count[rules.PASS]} | {count[rules.FAIL]} | "
                     f"{count[rules.BLOCKED]} | {count[rules.RECORDED]} | {count[rules.REVIEW]} |")
    return lines


def report(rows, faults, build):
    count = Counter(row["status"] for row in rows)
    out = ["# Hero playtest", "", f"{count[rules.PASS]} passed, {count[rules.FAIL]} failed, {count[rules.BLOCKED]} blocked, "
           f"{count[rules.REVIEW]} to look at. Source `{build.get('sourceSha256', '')[:12]}`, modules "
           f"`{build.get('modulesSha256', '')[:12]}`.", "", *table(rows)]
    for status in (rules.FAIL, rules.BLOCKED):
        chosen = [row for row in rows if row["status"] == status]
        if chosen:
            out += ["", f"## {status}", "", "| Script | Step | What | Value | Rule | First frame | Owner | Note |",
                    "|---|---|---|---|---|---|---|---|"]
            out += [f"| {r['id']} | {r['fps'] or 'all'} | {r['what']} | {r.get('value', '')} | {r.get('limit', '')} | "
                    f"{r.get('frame', '')} at {r.get('time', '')} s | {r.get('owner', '')} | {r.get('note', '')} |"
                    if "frame" in r else
                    f"| {r['id']} | {r['fps'] or 'all'} | {r['what']} | {r.get('value', '')} | {r.get('limit', '')} | | "
                    f"{r.get('owner', '')} | {r.get('note', '')} |" for r in chosen]
    noted = [row for row in rows if row.get("shown")
             or row["status"] == rules.RECORDED and not row["what"].endswith(" pivot")]
    if noted:
        out += ["", "## Measured", "", "Without a rule, or worth reading when it passed.", "",
                "| Script | Step | What | Value | Rule | Result | Numbers | Note |", "|---|---|---|---|---|---|---|---|"]
        for r in noted:
            numbers = ", ".join(f"{name} {value}" for name, value in r.get("numbers", {}).items())
            out.append(f"| {r['id']} | {r['fps'] or 'all'} | {r['what']} | {r.get('value', '')} | {r.get('limit', '')} | "
                       f"{r['status']} | {numbers} | {r.get('note', '')} |")
    pivots = [row for row in rows if row["what"].endswith(" pivot")]
    if pivots:
        out += ["", "## Allowed pivots", "", "Corners of 120 degrees or more, where the baseline has her plant and pivot. "
                "Everything here was slower than 80% and was not counted as a snag.", ""]
        out += [f"- {r['id']}, 1/{r['fps']} s, {r['what'].removesuffix(' pivot')}: {r['note']}" for r in pivots]
    if faults:
        out += ["", "## Faults the game reported", "", *(f"- {fault}" for fault in faults)]
    out += ["", "## Deferred", "", *(f"- **{name}** ({source}): {why}." for name, source, why in rules.DEFERRALS)]
    return "\n".join(out) + "\n"


def plain(value):
    """What JSON does not know: numpy numbers and arrays, paths. Anything else is written as text, never refused."""
    if isinstance(value, np.generic):
        return value.item()
    return value.tolist() if isinstance(value, np.ndarray) else str(value)


def write_results(target, name, rows, faults, build):
    data = {"schemaVersion": 1, "build": build, "faults": faults, "results": rows}
    (target / f"results-{name}.json").write_text(json.dumps(data, indent=1, default=plain) + "\n", encoding="utf-8")
    (target / f"report-{name}.md").write_text(report(rows, faults, build), encoding="utf-8", newline="\n")


def pack(target):
    """One file to send back: logs, pictures, reports and the game's own output."""
    archive = target.with_suffix(".zip")
    archive.unlink(missing_ok=True)
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as bundle:
        for path in sorted(target.rglob("*")):
            if path.is_file():
                bundle.write(path, path.relative_to(target.parent).as_posix())
    print(f"packed {archive.relative_to(ROOT).as_posix()}, {archive.stat().st_size / 1e6:.0f} MB")


def main(argv=None):
    args = parse(argv)
    scripts, target = select(args.ids), RESULTS / ("packaged" if args.packaged else "editor")
    target.mkdir(parents=True, exist_ok=True)
    try:
        return run(args, scripts, target)
    finally:  # also after a fault in this tool or Ctrl+C, so the logs can always be sent back
        if args.zip:
            pack(target)


def parse(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("ids", nargs="*")
    parser.add_argument("--fps", nargs="+", type=int, choices=STEPS, default=list(STEPS))
    parser.add_argument("--packaged", action="store_true")
    parser.add_argument("--judge-only", action="store_true")
    parser.add_argument("--again", action="store_true")
    parser.add_argument("--zip", action="store_true")
    return parser.parse_args(argv)


def run(args, scripts, target):
    if args.judge_only:
        progress = Progress(target, {})
        build = progress.data.get("build", {})  # the build that made these logs, not the one on disk now
    else:
        import compiled
        if not args.packaged and (fault := compiled.stale(ROOT)):
            print(f"nothing was played: {fault}")
            return 2
        build = build_identity(args.packaged)
        progress = Progress(target, build)
        game, starter = ROOT, start_editor
        if args.packaged:
            import package
            game, starter = package.archive() / package.GAME, start_package
        play_all(game, scripts, args.fps, progress, starter, args.again)
    chosen = {f"{s['id']}@{fps}" for s in scripts for fps in s["fps"] if fps in args.fps}
    faults = [f"{key}: {fault}" for key, found in sorted(progress.data["faults"].items()) if key in chosen for fault in found]
    rows = judge(scripts, args.fps, target)
    name = "-".join([*args.ids, *(map(str, args.fps) if len(args.fps) < len(STEPS) else ())]) or "all"
    write_results(target, name, rows, faults, build)
    print("\n".join(table(rows)))
    bad = [r for r in rows if r["status"] in (rules.FAIL, rules.BLOCKED)]
    for row in sorted(bad, key=lambda r: ORDER.index(r["status"]))[:60]:
        print(f"{row['status']} {row['id']} 1/{row['fps'] or 'all'} {row['what']}: {row.get('value', '')} "
              f"[{row.get('limit', '')}] frame {row.get('frame', '')} {row.get('owner', '')} {row.get('note', '')}")
    for row in rows:
        if row.get("shown"):
            print(f"{row['status']} {row['id']} 1/{row['fps']} {row['what']}: {row.get('value', '')} [{row.get('limit', '')}]")
        if row["what"].endswith(" pivot"):
            print(f"ALLOWED {row['id']} 1/{row['fps']} {row['what'].removesuffix(' pivot')}: {row['note']}")
    if len(bad) > 60:
        print(f"and {len(bad) - 60} more in the report")
    for fault in faults:
        print("FAULT", fault)
    print(f"report {(target / f'report-{name}.md').relative_to(ROOT).as_posix()}")
    return 1 if faults or bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
