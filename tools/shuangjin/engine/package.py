"""Win64 Development package of the city: build, cook, stage, then take the SJ views in it and compare.

  python tools/shuangjin/engine/package.py build [--skip-build] [--skip-zen-store]
  python tools/shuangjin/engine/package.py verify [--tar pkg.tar]
  python tools/shuangjin/engine/package.py shots [--preset low] [--views SJ] [--conditions noon,rain] [--viewport]

The archive lives beside TWOM_UE_DDC_DIR from .env.local. Sibling cache folders share one archive, so use
distinct parent directories for isolated builds. The build creates the staging parent if needed.
A process-level UE-LocalDataCachePath overrides the cooker's cache directory without moving the archive.
Use --skip-zen-store to cook and cache on disk when Zen is unavailable. Verify a transfer tar containing
Windows/ before sending it, without extracting it.
The receipt keeps the build machine's Git HEAD. Verification compares source and city bytes across checkouts.
Shots run offscreen by default. --viewport opens the game with its HUD and rejects offscreen fallbacks.
Frames land under Saved/PlaytestCaptures/crossings/packaged-[viewport-]<preset>.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import uuid
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(Path(__file__).resolve().parent)]
from capture import CONDITIONS, CONTROLS, MAP, PRESETS, SHOTS, build_facts, record, script, shot_name, write  # noqa: E402
from recover import check_still  # noqa: E402
from run import ERROR_MARKS, LOGS, map_is_inspected, strip_editor_litter  # noqa: E402
from views import select  # noqa: E402
from tools.shuangjin.common.dcc import Lock, env_local, live_editors  # noqa: E402

NEEDED = ("Maps/L_ShuangjinCrossings", "Core/MPC_MurimWorldState", "Shuangjin/Engine/NS_CityRainPrecipitation",
          "Shuangjin/Textures/T_SJ_Shelter")
ALL_SJ = "SJ-01,SJ-02,SJ-03,SJ-04,SJ-05"
GAME = "Windows/TheWindsOfMurim"
EXE = f"{GAME}/Binaries/Win64/TheWindsOfMurim.exe"
PAK = f"{GAME}/Content/Paks/TheWindsOfMurim-Windows"
RECEIPT = ROOT / "Saved/Crossings/package.json"


def archive() -> Path:
    env = env_local()
    drive = env.get("TWOM_UE_DDC_DIR")
    if not drive:
        raise SystemExit("TWOM_UE_DDC_DIR is not set in .env.local, so there is no build drive to stage on")
    return Path(drive).parent / "archive-v0.2.21-claude-dev"


def run_logged(command, log_path, cwd, env=None) -> int:
    LOGS.mkdir(parents=True, exist_ok=True)
    with log_path.open("w", encoding="utf-8", errors="replace") as log:
        if live_editors():
            print("another editor is running, try again later")
            return 1
        return subprocess.run(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                              check=False).returncode


def check_container(env, root):
    """Inspect the actual archived IoStore index, including the negative check in AC-013."""
    listing = ROOT / "Saved/Crossings/container.csv"
    listing.unlink(missing_ok=True)
    tool = Path(env["UE_ROOT"]) / "Engine/Binaries/Win64/UnrealPak.exe"
    subprocess.run([str(tool), f"-ListContainer={root / (PAK + '.utoc')}", f"-csv={listing}"],
                   stdin=subprocess.DEVNULL, capture_output=True, check=True)
    packed = listing.read_text(encoding="utf-8", errors="replace").replace("\\", "/")
    gaps = [name for name in NEEDED if f"/Content/{name}." not in packed]
    if gaps or "/Content/Maps/L_Shuangjin." in packed:
        raise ValueError(f"cook gaps {gaps} or old inspection map present")
    print("cook gaps: none, old inspection map absent")


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def payload(root):
    """Hash the immutable Windows payload. Running the game adds logs and captures to Saved."""
    files = {}
    for path in (root / "Windows").rglob("*"):
        name = path.relative_to(root).as_posix()
        if path.is_file() and not name.startswith(f"{GAME}/Saved/"):
            files[name] = [path.stat().st_size, file_hash(path)]
    for required in (EXE, PAK + ".utoc", PAK + ".ucas", PAK + ".pak"):
        if required not in files or not files[required][0]:
            raise ValueError(f"missing or empty {required}")
    city = f"{GAME}/Content/Data/Crossings/"
    source = {city + p.name: [p.stat().st_size, file_hash(p)] for p in (ROOT / "Content/Data/Crossings").glob("*.json")}
    shipped = {k: v for k, v in files.items() if k.startswith(city) and k.endswith(".json")}
    if city + "Atmosphere.json" not in source or any(not size for size, _ in source.values()) or source != shipped:
        raise ValueError("archived city data missing or different from source")
    return files


def verify_tar(path, files):
    """Every shipped byte must match the successful cook. Never transfer local playtest output."""
    pending = dict(files)
    with tarfile.open(path, "r:*") as bundle:
        for entry in bundle:
            if entry.isdir():
                continue
            name = entry.name.removeprefix("./")
            expected = pending.pop(name, None)
            if not entry.isfile() or not expected or expected[0] != entry.size:
                raise ValueError(f"unexpected, repeated or incomplete tar member {name}")
            with bundle.extractfile(entry) as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != expected[1]:
                    raise ValueError(f"tar content changed: {name}")
    if pending:
        raise ValueError(f"tar missing {len(pending)} files including {next(iter(pending))}")
    print(f"verified {path.name} {path.stat().st_size} bytes SHA-256 {file_hash(path)}")


def verify(tar=None):
    if not RECEIPT.is_file():
        raise ValueError("no successful package build receipt")
    facts = json.loads(RECEIPT.read_text(encoding="utf-8"))
    check_sources(facts)
    files = payload(archive())
    if (facts.get("packageSha256") != manifest_hash(files) or facts.get("gameModuleSha256") != files[EXE][1]
            or facts.get("packageBytes") != sum(size for size, _ in files.values()) or facts.get("packaged") is not True):
        raise ValueError("package changed since the successful cook")
    if tar:
        verify_tar(tar, files)
    print(f"Windows payload {facts['packageBytes']} bytes, manifest SHA-256 {facts['packageSha256']}")
    return facts


def manifest_hash(files):
    return hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()


def source_digest():
    """Match the desktop preflight's compact path-to-SHA map, including untracked Source overlay files."""
    hashes = {}
    for path in (ROOT / "Source").rglob("*"):
        if path.is_file():
            content = path.read_bytes().replace(b"\r\n", b"\n")
            hashes[path.relative_to(ROOT).as_posix()] = hashlib.sha256(content).hexdigest()
    if not hashes:
        raise ValueError("missing project Source files")
    return hashlib.sha256(json.dumps(hashes, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def check_sources(facts):
    if not isinstance(facts, dict) or not re.fullmatch(r"[0-9a-f]{40}", str(facts.get("commit", ""))):
        raise ValueError("missing package build commit")
    if facts.get("sourceSha256") != source_digest():
        raise ValueError("package does not match project Source files")
    current = build_facts()
    if not map_is_inspected() or not all(facts.get(k) and facts[k] == current[k]
                                         for k in ("mapSha256", "atmosphereSha256", "cityInputsSha256")):
        raise ValueError("package does not match the inspected map or city inputs")


def build(skip_build, skip_zen_store=False) -> int:
    RECEIPT.unlink(missing_ok=True)
    if not map_is_inspected():
        print("refusing to package: the map has not passed run.py inspect")
        return 1
    target = archive()
    facts = dict(build_facts(), sourceSha256=source_digest())
    # UAT must not see a previous stage. Keep the old archive untouched until the candidate is complete.
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent, prefix="sj-") as temporary:
        root = Path(temporary)
        candidate = root / "archive"
        code = cook(root / "stage", candidate, skip_build, skip_zen_store)
        if code:
            return code
        files = payload(candidate)
        # Compare against the fresh stage before treating archive hashes as the source of truth.
        staged = payload(root / "stage")
        for name in set(files) | set(staged):
            if (name == EXE or name.startswith(f"{GAME}/Content/Paks/")) and files.get(name) != staged.get(name):
                raise ValueError(f"staged and archived content differ: {name}")
        check_container(env_local(), candidate)
        check_sources(facts)
        facts.update(gameModuleSha256=files[EXE][1], packaged=True, packageSha256=manifest_hash(files),
                     packageBytes=sum(size for size, _ in files.values()))
        target.mkdir(exist_ok=True)
        windows = target / "Windows"
        previous = root / "previous"
        if windows.exists():
            windows.rename(previous)
        try:
            (candidate / "Windows").rename(windows)
        except OSError:
            if previous.exists():
                previous.rename(windows)
            raise
        write(RECEIPT, facts)
        print(f"Windows payload {facts['packageBytes']} bytes, manifest SHA-256 {facts['packageSha256']}")
    return 0


def cook(out, candidate, skip_build, skip_zen_store):
    env, log_path = env_local(), LOGS / "package.log"
    run_env = os.environ.copy()
    # Windows uppercases inherited keys. Avoid supplying the same variable twice with different casing.
    key = next((k for k in run_env if k.casefold() == "ue-localdatacachepath"), "UE-LocalDataCachePath")
    if not run_env.get(key):
        run_env[key] = env["TWOM_UE_DDC_DIR"].replace("/", "\\")
    start = time.monotonic()
    command = [env["UE_UAT"], "BuildCookRun", f"-project={ROOT / 'TheWindsOfMurim.uproject'}", "-noP4",
               "-platform=Win64", "-clientconfig=Development", "-cook", "-stage", "-pak", "-iostore", "-unattended",
               "-utf8output", f"-stagingdirectory={out}", "-archive", f"-archivedirectory={candidate}",
               "-skipbuild" if skip_build else "-build"]
    if skip_zen_store:
        # The cooked output store and the derived data cache are independent in UE 5.8.
        command.extend(["-AdditionalCookerOptions=-SkipZenStore", "-ddc=InstalledNoZenLocalFallback"])
    try:
        code = run_logged(command, log_path, ROOT, run_env)
    finally:
        strip_editor_litter()
    text = log_path.read_text(encoding="utf-8", errors="replace")
    lines = Counter(re.sub(r"^.*?(Log\w+: (?:Error|Warning))", r"\1", line)[:220] for line in text.splitlines()
                    if re.search(r"Log\w+: (Error|Warning)|\berror C?\d*:|ERROR:", line))
    print(f"package exit {code} after {time.monotonic() - start:.0f}s, "
          f"{sum(lines.values())} errors and warnings, log {log_path.relative_to(ROOT)}")
    for line, count in lines.most_common(25):
        print(f"{count:4d} x {line}")
    if code or "BUILD SUCCESSFUL" not in text or "AutomationTool exiting with ExitCode=0" not in text:
        print("cook failed or did not finish, no package receipt issued")
        return code or 1
    return 0


def compare(names, folder, preset):
    """Same pose, same clock. Reports how far the packaged picture is from the uncooked one and boards both."""
    import numpy as np
    from PIL import Image, ImageDraw
    pairs = []
    for name in names:
        cooked, plain = folder / name, SHOTS / preset / name
        if not plain.is_file():
            print(f"{name}: no uncooked frame to compare")
            continue
        a, b = (Image.open(p).convert("RGB").resize((640, 360), Image.LANCZOS) for p in (plain, cooked))
        x, y = (np.asarray(i, float) @ (0.2126, 0.7152, 0.0722) for i in (a, b))
        note = f"{Path(name).stem}  mean {x.mean():.1f} > {y.mean():.1f}, difference {np.abs(x - y).mean():.1f}"
        print(note)
        tile = Image.new("RGB", (1280, 360))
        tile.paste(a, (0, 0))
        tile.paste(b, (640, 0))
        ImageDraw.Draw(tile).text((8, 6), f"uncooked | packaged  {note}", fill=(255, 240, 120))
        pairs.append(tile)
    for index in range(0, len(pairs), 12):
        rows = pairs[index:index + 12]
        board = Image.new("RGB", (2560, 360 * -(-len(rows) // 2)))
        for place, tile in enumerate(rows):
            board.paste(tile, (place % 2 * 1280, place // 2 * 360))
        board.save(SHOTS / f"packaged-compare-{preset}-{index // 12}.jpg", quality=90)


def check_frame(raw, check_id, view, condition, preset, viewport, run_id):
    meta = json.loads(raw.with_suffix(".meta.json").read_text(encoding="utf-8-sig"))
    check_still(raw, meta, check_id, view, condition, *PRESETS[preset])
    method = "playerViewport" if viewport else "offscreenViewport"
    if meta.get("packaged") is not True or meta.get("captureMethod") != method:
        raise ValueError(f"wrong packaged viewport for {raw.name}, expected {method}")
    if (meta.get("runId") != run_id or meta.get("seed") != "20260101" or meta.get("renderScalePct") != 100
            or type(meta.get("scalabilityLevel")) is not int or meta["scalabilityLevel"] != (3 if preset == "epic" else 0)):
        raise ValueError(f"wrong run, seed or graphics settings for {raw.name}")


def shots(views, conditions, preset, viewport=False) -> int:
    if not views or not conditions or len(set(conditions)) != len(conditions):
        raise ValueError("expected views and distinct conditions")
    for condition in conditions:
        base, sep, control = condition.partition("-")
        if base not in CONDITIONS or (sep and control not in CONTROLS):
            raise ValueError(f"unknown condition {condition!r}")
    facts = verify()
    game, exe = archive() / GAME, archive() / EXE
    _, width, height = PRESETS[preset]
    label = f"packaged-{'viewport-' if viewport else ''}{preset}"
    folder = SHOTS / label
    (folder / "raw").mkdir(parents=True, exist_ok=True)
    taken = []
    for condition in conditions:
        run_id = uuid.uuid4().hex
        page = game / f"Saved/Crossings/{condition}.json"
        plan = script(f"XC-packaged-{condition}", views, [condition], preset)
        if viewport:
            plan["steps"] = [s for s in plan["steps"] if s["op"] != "toggle_hud"]
        write(page, plan)
        frames = [game / "Saved/PlaytestCaptures" / shot_name(v, condition, preset) for v in views]
        for raw in frames:
            raw.unlink(missing_ok=True)
            raw.with_suffix(".meta.json").unlink(missing_ok=True)
        log = LOGS / f"{label}-{condition}.log"
        # Leave the map argument out. AC-013 is about the map the packaged game opens by default.
        command = [str(exe), f"-PlaytestScript={page.relative_to(game).as_posix()}", "-ForceSeed=20260101",
                   f"-PlaytestRunId={run_id}", f"-MurimPlaytestIni=Saved/Playtest/{label}_{run_id}.ini",
                   "-Windowed", f"-ResX={width}",
                   f"-ResY={height}", "-ForceRes", "-nosound", "-unattended", "-usefixedtimestep", "-fps=30",
                   "-Deterministic", "-devlog", "-stdout", "-FullStdOutLogOutput"]
        if not viewport:
            command.append("-RenderOffscreen")
        code = run_logged(command, log, game)
        result = log.read_text(encoding="utf-8", errors="replace")
        failures = (*ERROR_MARKS, "Playtest script finished: FAIL", "Rejected invalid -MurimPlaytestIni argument")
        if (code or f"Bringing World {MAP}." not in result or "Playtest script finished: PASS" not in result
                or any(marker in result for marker in failures)):
            print(f"{label} {condition} failed or incomplete, see {log}")
            return code or 1
        check_sources(facts)  # Once per game launch, before accepting any of its frames.
        for view, raw in zip(views, frames):
            check_frame(raw, plan["id"], view, condition, preset, viewport, run_id)
        for view, raw in zip(views, frames):
            name = f"{view}__{condition}.png"
            meta = raw.with_suffix(".meta.json")
            shutil.copy2(meta, folder / "raw" / meta.name)
            shutil.move(raw, folder / name)
            record(folder / name, meta, view, condition, preset, facts)
            taken.append(name)
    print(f"{len(taken)} of {len(views) * len(conditions)} {label} frames")
    if not viewport:  # The viewport retains the HUD. Only the offscreen pairs match.
        compare(taken, folder, preset)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="step", required=True)
    builder = commands.add_parser("build")
    builder.add_argument("--skip-build", action="store_true")
    builder.add_argument("--skip-zen-store", action="store_true",
                         help="cook to disk using the installed non-Zen cache graph and UE-LocalDataCachePath")
    commands.add_parser("verify").add_argument("--tar", type=Path)
    viewer = commands.add_parser("shots")
    viewer.add_argument("--views", default=ALL_SJ)
    viewer.add_argument("--conditions", default="noon,rain,night")
    viewer.add_argument("--preset", choices=PRESETS, default="epic")
    viewer.add_argument("--viewport", action="store_true")
    args = parser.parse_args()
    try:
        with Lock():  # Include validation, publication and frame collection in the shared queue.
            if args.step == "build":
                return build(args.skip_build, args.skip_zen_store)
            if args.step == "verify":
                verify(args.tar)
                return 0
            return shots(select(args.views), args.conditions.split(","), args.preset, args.viewport)
    except (OSError, ValueError, subprocess.CalledProcessError, tarfile.TarError) as error:
        print(f"package {args.step} failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
