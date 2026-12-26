"""Win64 Development package of the city: build, cook, stage, then take the SJ views in it and compare.

  python tools/shuangjin/engine/package.py build [--skip-build]     cook log summary and cook gaps
  python tools/shuangjin/engine/package.py shots [--preset low] [--views SJ] [--conditions noon,rain]
                                                                     packaged frames beside the uncooked ones

The package is staged and archived beside the shared derived data cache, outside the repository. Shots run the archived
game. Both steps hold the shared queue. Packaged frames land in Saved/PlaytestCaptures/crossings/packaged-<preset>,
the comparison boards next to that folder.
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(Path(__file__).resolve().parent)]
from capture import CONDITIONS, MAP, PRESETS, SHOTS, build_facts, digest, record, script, shot_name, write  # noqa: E402
from run import LOGS, map_is_inspected, strip_editor_litter  # noqa: E402
from views import select  # noqa: E402
from tools.shuangjin.common.dcc import Lock, env_local, live_editors  # noqa: E402

NEEDED = ("Maps/L_ShuangjinCrossings", "Core/MPC_MurimWorldState", "Shuangjin/Engine/NS_CityRainPrecipitation",
          "Shuangjin/Textures/T_SJ_Shelter")
ALL_SJ = "SJ-01,SJ-02,SJ-03,SJ-04,SJ-05"


def stage() -> Path:
    env = env_local()
    drive = env.get("TWOM_UE_DDC_DIR")
    if not drive:
        raise SystemExit("TWOM_UE_DDC_DIR is not set in .env.local, so there is no build drive to stage on")
    return Path(drive).parent / "stage-v0.2.21-claude-dev"


def archive() -> Path:
    return stage().with_name("archive-v0.2.21-claude-dev")


def locked(command, log_path, cwd, env=None) -> int:
    LOGS.mkdir(parents=True, exist_ok=True)
    with Lock(), log_path.open("w", encoding="utf-8", errors="replace") as log:
        if live_editors():
            print("another editor is running, try again later")
            return 1
        return subprocess.run(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                              check=False).returncode


def container_listing(env) -> str:
    """Every file in the shipped container. The cook writes to the Zen store, so there are no loose cooked files."""
    listing = ROOT / "Saved/Crossings/container.csv"
    listing.unlink(missing_ok=True)
    paks = archive() / "Windows/TheWindsOfMurim/Content/Paks/TheWindsOfMurim-Windows.utoc"
    subprocess.run([str(Path(env["UE_ROOT"]) / "Engine/Binaries/Win64/UnrealPak.exe"), f"-ListContainer={paks}",
                    f"-csv={listing}"], stdin=subprocess.DEVNULL, capture_output=True, check=False)
    return listing.read_text(encoding="utf-8", errors="replace") if listing.is_file() else ""


def build(skip_build) -> int:
    if not map_is_inspected():
        print("refusing to package: the map has not passed run.py inspect")
        return 1
    env, out, log_path = env_local(), stage(), LOGS / "package.log"
    run_env = {**os.environ, "UE-LocalDataCachePath": env["TWOM_UE_DDC_DIR"].replace("/", "\\")}
    shutil.rmtree(archive(), ignore_errors=True)  # A file that is no longer staged must not survive here.
    start = time.monotonic()
    code = locked([env["UE_UAT"], "BuildCookRun", f"-project={ROOT / 'TheWindsOfMurim.uproject'}", "-noP4",
                   "-platform=Win64", "-clientconfig=Development", "-cook", "-stage", "-pak", "-unattended", "-utf8output",
                   f"-stagingdirectory={out}", "-archive", f"-archivedirectory={archive()}",
                   "-skipbuild" if skip_build else "-build"], log_path, ROOT, run_env)
    strip_editor_litter()
    text = log_path.read_text(encoding="utf-8", errors="replace")
    lines = Counter(re.sub(r"^.*?(Log\w+: (?:Error|Warning))", r"\1", line)[:220] for line in text.splitlines()
                    if re.search(r"Log\w+: (Error|Warning)|\berror C?\d*:|ERROR:", line))
    print(f"package exit {code} after {time.monotonic() - start:.0f}s, {sum(lines.values())} errors and warnings, log {log_path.relative_to(ROOT)}")
    for line, count in lines.most_common(25):
        print(f"{count:4d} x {line}")
    packed = container_listing(env)
    gaps = [name for name in NEEDED if f"/Content/{name}." not in packed]
    print("cook gaps:", ", ".join(gaps) or "none")
    source = {p.name: p.read_bytes() for p in (ROOT / "Content/Data/Crossings").glob("*.json")}
    data = {p.name: p.read_bytes() for p in archive().rglob("Data/Crossings/*.json")}
    print(f"archived city data files: {len(data)} of {len(source)}, identical {data == source}, "
          f"total {sum(p.stat().st_size for p in archive().rglob('*') if p.is_file()) >> 20} MB")
    return code or bool(gaps) or data != source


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


def shots(views, conditions, preset) -> int:
    game = archive() / "Windows/TheWindsOfMurim"
    exe = game / "Binaries/Win64/TheWindsOfMurim.exe"
    if not exe.is_file():
        print(f"no package at {game}")
        return 1
    _, width, height = PRESETS[preset]
    folder, taken, code = SHOTS / f"packaged-{preset}", [], 0
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    facts = {**build_facts(), "gameModuleSha256": digest(exe), "packaged": True}
    for condition in conditions:
        page = game / f"Saved/Crossings/{condition}.json"
        write(page, script(f"XC-packaged-{condition}", views, [condition], preset))
        code |= locked([str(exe), MAP, f"-PlaytestScript={page.relative_to(game).as_posix()}", "-ForceSeed=20260101",
                        f"-MurimPlaytestIni=Saved/Playtest/crossings_{preset}.ini", "-RenderOffscreen", "-Windowed",
                        f"-ResX={width}", f"-ResY={height}", "-ForceRes", "-nosound", "-unattended", "-usefixedtimestep",
                        "-fps=30", "-Deterministic", "-stdout", "-FullStdOutLogOutput"],
                       LOGS / f"packaged-{preset}-{condition}.log", game)
        for view in views:
            raw, name = game / "Saved/PlaytestCaptures" / shot_name(view, condition, preset), f"{view}__{condition}.png"
            if raw.is_file():
                shutil.move(raw, folder / name)
                record(folder / name, raw.with_suffix(".meta.json"), view, condition, preset, facts)
                taken.append(name)
    print(f"{len(taken)} of {len(views) * len(conditions)} packaged frames, game exit {code}")
    compare(taken, folder, preset)
    return code or len(taken) != len(views) * len(conditions)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=("build", "shots"))
    parser.add_argument("--skip-build", action="store_true")
    parser.add_argument("--views", default=ALL_SJ)
    parser.add_argument("--conditions", default="noon,rain,night")
    parser.add_argument("--preset", choices=PRESETS, default="epic")
    args = parser.parse_args()
    if args.step == "build":
        return build(args.skip_build)
    return shots(select(args.views), [c for c in args.conditions.split(",") if c in CONDITIONS], args.preset)


if __name__ == "__main__":
    raise SystemExit(main())
