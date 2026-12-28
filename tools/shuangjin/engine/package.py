"""Win64 Development package of the city: build, cook, stage, then take the SJ views in it and compare.

  python tools/shuangjin/engine/package.py build [--skip-build | --force-build] [--clean-cook] [--skip-zen-store]
                                                          reuses the last compiled executable automatically when unchanged;
                                                          --skip-build fails if source or binary changed; --force-build always compiles
  python tools/shuangjin/engine/package.py verify [--tar pkg.tar]
  python tools/shuangjin/engine/package.py shots [--preset low] [--views SJ] [--conditions noon,rain] [--viewport]

The archive lives beside TWOM_UE_DDC_DIR from .env.local. Sibling cache folders share one archive, so use
distinct parent directories for isolated builds. The build creates the staging parent if needed.
A process-level UE-LocalDataCachePath overrides the cooker's cache directory without moving the archive.
Use --skip-zen-store to cook and cache on disk when Zen is unavailable. Verify a transfer tar containing
Windows/ before sending it, without extracting it.
The receipt keeps the build machine's Git HEAD. Verification compares source and city bytes across checkouts.
Shots run offscreen by default. --viewport opens the game with its HUD and rejects offscreen fallbacks.
Frames land under Saved/PlaytestCaptures/crossings/packaged-[viewport-]<preset>. Offscreen shots are compared with
the editor frames of the same map in crossings/<preset>, so run capture.py with the same views and conditions first.
Verification accepts the one settings file the engine writes on first start, by exact path and bytes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile
import time
import uuid
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(Path(__file__).resolve().parent)]
from capture import (  # noqa: E402
    CONDITIONS, CONTROLS, MAP, PRESETS, SHOTS, build_facts, check_diagnostics, check_doors, lamp_trials, record, script,
    shot_name, write,
)
import compiled  # noqa: E402
from compiled import stale  # noqa: E402
from recover import check_still  # noqa: E402
from run import ERROR_MARKS, LOGS, map_is_inspected, strip_editor_litter  # noqa: E402
from views import select  # noqa: E402
from tools.shuangjin.common.dcc import (  # noqa: E402
    Lock,
    background_creationflags,
    env_local,
    hidden_startupinfo,
    live_editors,
    uba_cache_endpoint,
)

NEEDED = ("Maps/L_ShuangjinCrossings", "Maps/L_ShuangjinCrossings_Detail", "Core/MPC_MurimWorldState",
          "Shuangjin/Engine/NS_CityRainPrecipitation", "Shuangjin/Textures/T_SJ_Shelter")
ALL_SJ = "SJ-01,SJ-02,SJ-03,SJ-04,SJ-05"
GAME = "Windows/TheWindsOfMurim"
EXE = f"{GAME}/Binaries/Win64/TheWindsOfMurim.exe"
PAK = f"{GAME}/Content/Paks/TheWindsOfMurim-Windows"
RECEIPT = ROOT / "Saved/Crossings/package.json"
COMPILED = ROOT / "Saved/Crossings/compiled.json"  # what the last full build compiled, for --skip-build
# The engine writes this outside the project's Saved folder when the game first starts. In UE 5.8
# FConfigManifest::UpgradeFromPreviousVersions records the config layout version, 2, before any other setting loads.
# The bytes are "[Manifest]", "Version=2" and a blank line, ending in CRLF. Anything else at this path is a change.
FIRST_RUN = {"Windows/Engine/Saved/Config/Windows/Manifest.ini":
             [25, "531bfb7088f544a87ff1268a69a3648dc0648ba49aaca9c3c67d4c4dcf87f088"]}


def archive() -> Path:
    env = env_local()
    drive = env.get("TWOM_UE_DDC_DIR")
    if not drive:
        raise SystemExit("TWOM_UE_DDC_DIR is not set in .env.local, so there is no build drive to stage on")
    return Path(drive).parent / "archive-v0.2.22-atmosphere-dev"


def run_logged(command, log_path, cwd, env=None) -> int:
    LOGS.mkdir(parents=True, exist_ok=True)
    with log_path.open("w", encoding="utf-8", errors="replace") as log:
        if live_editors():
            print("another editor is running, try again later")
            return 1
        flags = background_creationflags(no_window=True)
        run_kwargs = {"creationflags": flags} if flags else {}
        is_visible_game = (
            bool(command)
            and str(command[0]).lower().endswith("thewindsofmurim.exe")
            and "-RenderOffscreen" not in command
        )
        if not is_visible_game and (info := hidden_startupinfo()) is not None:
            run_kwargs["startupinfo"] = info
        return subprocess.run(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                              check=False, **run_kwargs).returncode


def check_container(env, root):
    """Inspect the actual archived IoStore index, including the negative check in AC-013."""
    listing = ROOT / "Saved/Crossings/container.csv"
    listing.unlink(missing_ok=True)
    tool = Path(env["UE_ROOT"]) / "Engine/Binaries/Win64/UnrealPak.exe"
    flags = background_creationflags(no_window=True)
    run_kwargs = {"creationflags": flags} if flags else {}
    subprocess.run([str(tool), f"-ListContainer={root / (PAK + '.utoc')}", f"-csv={listing}"],
                   stdin=subprocess.DEVNULL, capture_output=True, check=True, **run_kwargs)
    packed = listing.read_text(encoding="utf-8", errors="replace").replace("\\", "/")
    gaps = [name for name in NEEDED if f"/Content/{name}." not in packed]
    if gaps or "/Content/Maps/L_Shuangjin." in packed:
        raise ValueError(f"cook gaps {gaps} or old inspection map present")
    print("cook gaps: none, old inspection map absent")


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


_CHUNK_DIGEST_SIZE = 64 * 1024 * 1024


def _chunk_sha256(task):
    path, offset, length = task
    with path.open("rb") as stream:
        stream.seek(offset)
        return hashlib.sha256(stream.read(length)).digest()


def fast_file_digest(path):
    """Cryptographic SHA-256 digest; splits >64 MiB files across worker threads."""
    size = path.stat().st_size
    if size <= _CHUNK_DIGEST_SIZE:
        return f"sha256:{file_hash(path)}"
    tasks = [(path, off, min(_CHUNK_DIGEST_SIZE, size - off)) for off in range(0, size, _CHUNK_DIGEST_SIZE)]
    workers = min(12, os.cpu_count() or 4, len(tasks))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        digests = list(pool.map(_chunk_sha256, tasks))
    root = hashlib.sha256(struct.pack("<QQ", size, _CHUNK_DIGEST_SIZE) + b"".join(digests)).hexdigest()
    return f"csha256-v1:{root}"


def _engine_build_version_sha(env):
    ue_root = str((env or {}).get("UE_ROOT", "")).strip()
    if not ue_root:
        return ""
    ver_file = Path(ue_root) / "Engine/Build/Build.version"
    if not ver_file.is_file():
        return ""
    try:
        return hashlib.sha256(ver_file.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    except OSError:
        return ""


def _compression_config_digest(root):
    parts = {}
    for rel in ("Config/DefaultGame.ini", "Config/DefaultEngine.ini"):
        path = root / rel
        if path.is_file():
            try:
                text = path.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
                if rel == "Config/DefaultGame.ini":
                    lines = [ln for ln in text.splitlines() if not re.match(r"^\s*ProjectVersion\s*=", ln)]
                    text = "\n".join(lines) + ("\n" if lines else "")
                parts[rel] = hashlib.sha256(text.encode("utf-8")).hexdigest()
            except OSError:
                return ""
    return hashlib.sha256(json.dumps(parts, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def _invalidate_release_cook_receipt():
    for rel in ("Saved/Crossings/release_build_receipt.json", "Saved/Crossings/release_cook_stamp.json"):
        (ROOT / rel).unlink(missing_ok=True)


def _container_digests(root):
    paks_dir = root / GAME / "Content/Paks"
    if not paks_dir.is_dir():
        return {}
    digests = {}
    for path in sorted(paks_dir.rglob("*")):
        if path.is_file() and path.suffix.lower() in (".utoc", ".ucas", ".pak"):
            rel = path.relative_to(root).as_posix()
            digests[rel] = fast_file_digest(path)
    return digests


def _load_receipt():
    if not RECEIPT.is_file():
        return None
    try:
        data = json.loads(RECEIPT.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def _verified_reference_container(target, prev_receipt, env):
    if not isinstance(prev_receipt, dict) or prev_receipt.get("packaged") is not True:
        return None
    if prev_receipt.get("clientConfig") != "Development":
        return None
    if prev_receipt.get("compressionConfigDigest") != _compression_config_digest(ROOT):
        return None
    if prev_receipt.get("engineBuildVersionSha256", "") != _engine_build_version_sha(env):
        return None
    expected = prev_receipt.get("containerDigests")
    global_rel = f"{GAME}/Content/Paks/global.utoc"
    if not isinstance(expected, dict) or global_rel not in expected:
        return None
    if not any(rel.lower().endswith(".ucas") for rel in expected):
        return None
    if _container_digests(target) != expected:
        return None
    return target / global_rel


def payload(root):
    """Hash the immutable Windows payload. Running the game adds logs and captures to Saved."""
    saved_prefix = f"{GAME}/Saved/"
    items = []
    for path in (root / "Windows").rglob("*"):
        if not path.is_file():
            continue
        name = path.relative_to(root).as_posix()
        if not name.startswith(saved_prefix):
            items.append((name, path, path.stat().st_size))
    if items:
        # Hash largest files first so small files overlap with the multi-GB .ucas digest.
        ordered = sorted(items, key=lambda row: (-row[2], row[0]))
        workers = min(8, os.cpu_count() or 4, len(ordered))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            digests = dict(zip((row[0] for row in ordered), pool.map(file_hash, (row[1] for row in ordered))))
    else:
        digests = {}
    files = {name: [size, digests[name]] for name, _, size in sorted(items, key=lambda row: row[0])}
    for required in (EXE, PAK + ".utoc", PAK + ".ucas", PAK + ".pak"):
        if required not in files or not files[required][0]:
            raise ValueError(f"missing or empty {required}")
    city = f"{GAME}/Content/Data/Crossings/"
    source = {city + p.name: [p.stat().st_size, file_hash(p)] for p in (ROOT / "Content/Data/Crossings").glob("*.json")}
    shipped = {k: v for k, v in files.items() if k.startswith(city) and k.endswith(".json")}
    if city + "Atmosphere.json" not in source or any(not size for size, _ in source.values()) or source != shipped:
        raise ValueError("archived city data missing or different from source")
    return files


def without_first_run(files):
    """Drop only the exact file the engine writes on first start. Every other file still counts."""
    return {name: row for name, row in files.items() if FIRST_RUN.get(name) != row}


def refuse_first_run(files, where):
    """A fresh cook has never run, so it cannot contain this file. Never ship it."""
    present = sorted(FIRST_RUN.keys() & files.keys())
    if present:
        raise ValueError(f"the {where} contains a first-run file: {present[0]}")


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
    files = without_first_run(payload(archive()))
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
    return compiled.source_digest(ROOT)


def check_sources(facts):
    if not isinstance(facts, dict) or not re.fullmatch(r"[0-9a-f]{40}", str(facts.get("commit", ""))):
        raise ValueError("missing package build commit")
    if facts.get("sourceSha256") != source_digest():
        raise ValueError("package does not match project Source files")
    current = build_facts()
    if not map_is_inspected() or not all(facts.get(k) and facts[k] == current[k]
                                         for k in ("mapSha256", "atmosphereSha256", "cityInputsSha256")):
        raise ValueError("package does not match the inspected map or city inputs")


def compiled_now(files=None):
    """The source and the game executables that belong together. The staged copy joins once it exists."""
    binary = ROOT / "Binaries/Win64/TheWindsOfMurim.exe"
    now = dict(
        sourceSha256=source_digest(),
        projectSha256=file_hash(ROOT / "TheWindsOfMurim.uproject"),
        binarySha256=file_hash(binary) if binary.is_file() else "",
        engineBuildVersionSha256=_engine_build_version_sha(env_local()),
        editorDebugInfo=os.environ.get("TWOM_EDITOR_DEBUG_INFO", ""),
    )
    return dict(now, stagedSha256=files[EXE][1]) if files else now


def check_compiled(files=None):
    """--skip-build may only reuse the exact result of the last full build. Nothing else ties an old binary to source."""
    if not COMPILED.is_file():
        raise ValueError("--skip-build needs a successful full build first")
    last, now = json.loads(COMPILED.read_text(encoding="utf-8")), compiled_now(files)
    if not isinstance(last, dict):
        raise ValueError("--skip-build needs a successful full build first")
    for key, what in (("sourceSha256", "Source"), ("projectSha256", "the project file"),
                      ("binarySha256", "the executable"), ("stagedSha256", "the staged executable")):
        if key in now and (not now[key] or last.get(key) != now[key]):
            raise ValueError(f"{what} changed since the last full build, run it without --skip-build")
    for key, what in (("engineBuildVersionSha256", "engine version"), ("editorDebugInfo", "build settings")):
        if last.get(key, "") != now[key]:
            raise ValueError(f"{what} changed since the last full build, run it without --skip-build")


def _resolve_skip_build(skip_build: bool, force_build: bool) -> bool:
    """Decide whether to pass -skipbuild to UAT, clearing COMPILED before any full build."""
    if skip_build and force_build:
        raise ValueError("cannot combine --skip-build and --force-build")
    if skip_build:
        check_compiled()
        return True
    if not force_build:
        try:
            check_compiled()
            return True
        except ValueError:
            pass
    COMPILED.unlink(missing_ok=True)  # A failed build may leave a new executable behind.
    return False


def build(skip_build, skip_zen_store=False, clean_cook=False, force_build=False) -> int:
    prev_receipt = _load_receipt()
    RECEIPT.unlink(missing_ok=True)
    _invalidate_release_cook_receipt()
    effective_skip_build = _resolve_skip_build(skip_build, force_build)
    if not map_is_inspected():
        print("refusing to package: the map has not passed run.py inspect")
        return 1
    if fault := stale(ROOT):  # The editor cooks the city, so its modules must match the source as well.
        print(f"refusing to package: {fault}")
        return 1
    target = archive()
    facts = dict(build_facts(), sourceSha256=source_digest())
    if effective_skip_build and not skip_build:
        print("reusing compiled executable (-skipbuild)")
    # UAT must not see a previous stage. Keep the old archive untouched until the stage is verified.
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent, prefix="sj-") as temporary:
        root = Path(temporary)
        stage = root / "stage"
        code = cook(stage, effective_skip_build, skip_zen_store, clean_cook, target, prev_receipt)
        if code:
            return code
        files = payload(stage)
        refuse_first_run(files, "stage")
        env = env_local()
        check_container(env, stage)
        check_sources(facts)
        if effective_skip_build:
            check_compiled(files)
        else:
            write(COMPILED, compiled_now(files))
        facts.update(
            gameModuleSha256=files[EXE][1],
            packaged=True,
            clientConfig="Development",
            engineBuildVersionSha256=_engine_build_version_sha(env),
            compressionConfigDigest=_compression_config_digest(ROOT),
            containerDigests=_container_digests(stage),
            packageSha256=manifest_hash(files),
            packageBytes=sum(size for size, _ in files.values()),
        )
        target.mkdir(exist_ok=True)
        windows = target / "Windows"
        previous = root / "previous"
        if windows.exists():
            windows.rename(previous)
        try:
            (stage / "Windows").rename(windows)
        except OSError:
            if previous.exists():
                previous.rename(windows)
            raise
        write(RECEIPT, facts)
        print(f"Windows payload {facts['packageBytes']} bytes, manifest SHA-256 {facts['packageSha256']}")
    return 0


def _warm_zen_ddc(ddc_dir: Path) -> bool:
    ns_dir = ddc_dir / "Zen" / "cache" / "ns_ue.ddc"
    try:
        return ns_dir.is_dir() and any(ns_dir.iterdir())
    except OSError:
        return False


def _asset_registry_cache_opt(project_file: Path, ddc_dir: Path) -> str:
    if not ddc_dir.is_absolute():
        return ""
    proj_key = hashlib.sha256(str(project_file.resolve()).lower().encode("utf-8")).hexdigest()[:12]
    ar_dir = ddc_dir / "AssetRegistry" / proj_key
    if " " in str(ar_dir):
        return ""
    ar_dir.mkdir(parents=True, exist_ok=True)
    return f"-AssetRegistryCacheRootFolder={ar_dir}"


def cook(out, skip_build, skip_zen_store=False, clean_cook=False, target=None, prev_receipt=None):
    _invalidate_release_cook_receipt()
    env, log_path = env_local(), LOGS / "package.log"
    run_env = os.environ.copy()
    # Windows uppercases inherited keys. Avoid supplying the same variable twice with different casing.
    key = next((k for k in run_env if k.casefold() == "ue-localdatacachepath"), "UE-LocalDataCachePath")
    if not run_env.get(key):
        run_env[key] = env["TWOM_UE_DDC_DIR"].replace("/", "\\")
    ddc_dir = Path(run_env[key])
    project_file = ROOT / "TheWindsOfMurim.uproject"
    start = time.monotonic()
    command = [
        env["UE_UAT"], "BuildCookRun", f"-project={project_file}", "-noP4",
        "-platform=Win64", "-clientconfig=Development", "-cook", "-stage", "-pak", "-iostore",
        "-unattended", "-utf8output", "-nocompile", "-nocompileuat", "-nocompileeditor",
        "-ini:Engine:[DevOptions.Shaders]:NumUnusedShaderCompilingThreads=0",
        "-ini:Engine:[DevOptions.Shaders]:PercentageUnusedShaderCompilingThreads=0",
        f"-stagingdirectory={out}",
        "-skipbuild" if skip_build else "-build",
    ]
    if not skip_build:
        ubt_args = ["-AllCores", "-EnableUHTInputCache"]
        if cache_ep := uba_cache_endpoint(env.get("UE_ROOT"), ddc_dir):
            ubt_args.extend([f"-UBACache={cache_ep}", "-UBAWriteCache"])
            command.extend([
                f"-ini:Engine:[Uba.CacheProvider]:Url={cache_ep}",
                "-ini:Engine:[Uba.CacheProvider]:Write=True",
            ])
        command.append(f"-ubtargs={' '.join(ubt_args)}")
    if skip_zen_store:
        # The cooked output store and the derived data cache are independent in UE 5.8.
        command.extend(["-AdditionalCookerOptions=-SkipZenStore", "-ddc=InstalledNoZenLocalFallback"])
    else:
        command.append("-ddc=InstalledZenOnly")
        cooker_opts = []
        if ar_opt := _asset_registry_cache_opt(project_file, ddc_dir):
            cooker_opts.append(ar_opt)
        has_prior_cook = (ROOT / "Saved/Cooked/Windows/ue.projectstore").is_file()
        if not clean_cook and has_prior_cook:
            command.append("-iterate")
        elif not _warm_zen_ddc(ddc_dir):
            workers = min(4, max(2, (os.cpu_count() or 4) // 4))
            cooker_opts.append(f"-CookProcessCount={workers}")
        if cooker_opts:
            command.append(f"-AdditionalCookerOptions={' '.join(cooker_opts)}")
    if not clean_cook:
        prev_target = archive() if target is None else target
        receipt_data = prev_receipt if prev_receipt is not None else _load_receipt()
        if ref_utoc := _verified_reference_container(prev_target, receipt_data, env):
            command.append(f"-ReferenceContainerGlobalFileName={ref_utoc}")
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


def uncooked(name, preset, facts):
    """The editor frame of the same view, if it shows the same map, city inputs and sky."""
    plain = SHOTS / preset / name
    try:
        build = json.loads(plain.with_suffix(".json").read_text(encoding="utf-8"))["build"]
        same = plain.is_file() and all(build[k] == facts[k] for k in ("mapSha256", "atmosphereSha256", "cityInputsSha256"))
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return plain if same else None


def announce_comparison(views, conditions, preset, facts):
    """Say before the game starts which editor frames are missing, while there is still time to take them."""
    missing = [(v, c) for c in conditions for v in views if not uncooked(f"{v}__{c}.png", preset, facts)]
    if missing:
        print(f"{len(missing)} of {len(views) * len(conditions)} editor frames of this map are missing. Without them there "
              "is no comparison. Take them with:\n  python tools/shuangjin/engine/capture.py "
              f"--preset {preset} --views {','.join(dict.fromkeys(v for v, _ in missing))} "
              f"--conditions {','.join(dict.fromkeys(c for _, c in missing))}", flush=True)


def compare(names, folder, preset, facts):
    """Same pose, same clock. Reports how far the packaged picture is from the uncooked one and boards both."""
    import numpy as np
    from PIL import Image, ImageDraw
    pairs = []
    for name in names:
        cooked, plain = folder / name, uncooked(name, preset, facts)
        if not plain:
            print(f"{name}: no uncooked frame of this map to compare")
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
    print(f"compared {len(pairs)} of {len(names)} packaged frames with the editor")


def check_frame(raw, check_id, view, condition, preset, viewport, run_id):
    meta = json.loads(raw.with_suffix(".meta.json").read_text(encoding="utf-8-sig"))
    check_still(raw, meta, check_id, view, condition, *PRESETS[preset])
    method = "playerViewport" if viewport else "offscreenViewport"
    if meta.get("packaged") is not True or meta.get("captureMethod") != method:
        raise ValueError(f"wrong packaged viewport for {raw.name}, expected {method}")
    if (meta.get("runId") != run_id or meta.get("seed") != "20260101" or meta.get("renderScalePct") != 100
            or type(meta.get("scalabilityLevel")) is not int or meta["scalabilityLevel"] != (3 if preset == "epic" else 0)):
        raise ValueError(f"wrong run, seed or graphics settings for {raw.name}")
    check_diagnostics(meta, condition, [], {}, frozen=lamp_trials([condition]))
    check_doors(meta, view)


def run_playtest(command, log, game) -> int:
    """Require the cooked game to open the city by default and complete its script."""
    code = run_logged(command, log, game)
    result = log.read_text(encoding="utf-8", errors="replace")
    failures = (*ERROR_MARKS, "Playtest script finished: FAIL", "Rejected invalid -MurimPlaytestIni argument")
    if (code or f"Bringing World {MAP}." not in result or "Playtest script finished: PASS" not in result
            or any(marker in result for marker in failures)):
        print(f"Packaged playtest failed or incomplete, see {log}")
        return code or 1
    return 0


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
    if not viewport:
        announce_comparison(views, conditions, preset, facts)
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
                   f"-ResY={height}", "-ForceRes", "-nosound", "-nosplash", "-unattended", "-usefixedtimestep",
                   "-fps=30", "-Deterministic", "-devlog", "-stdout", "-FullStdOutLogOutput"]
        if not viewport:
            command.extend(["-RenderOffscreen", "-MurimNoCursorWarp"])
        if code := run_playtest(command, log, game):
            return code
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
        compare(taken, folder, preset, facts)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="step", required=True)
    builder = commands.add_parser("build")
    builder.add_argument("--skip-build", action="store_true",
                         help="require and reuse the compiled executable from the last full build")
    builder.add_argument("--force-build", action="store_true",
                         help="always compile the game executable even when compiled.json matches")
    builder.add_argument("--clean-cook", action="store_true",
                         help="disable incremental cook (-iterate) and IoStore reference container reuse")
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
                return build(args.skip_build, args.skip_zen_store, args.clean_cook, args.force_build)
            if args.step == "verify":
                verify(args.tar)
                return 0
            return shots(select(args.views), args.conditions.split(","), args.preset, args.viewport)
    except (OSError, ValueError, subprocess.CalledProcessError, tarfile.TarError) as error:
        print(f"package {args.step} failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
