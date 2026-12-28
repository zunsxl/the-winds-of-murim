#!/usr/bin/env python3
"""Single-session UnrealEditor-Cmd Python step runner & launcher.

Chains multiple tools/ue_import/*.py scripts (e.g. import_all_assets.py + build_materials_vfx.py)
inside ONE UnrealEditor-Cmd boot to avoid repeated 30-90s engine cold-starts and Asset Registry scans.

Also supports:
- --diff-base <sha>: auto-scopes import_all_assets.py via MURIM_ONLY_MESHES / MURIM_ONLY_TEXTURES
- --use-mirror / --pull-paths: syncs through TWOM_WIN_MIRROR_DIR warm NTFS mirror & shared TWOM_UE_DDC_DIR
- --steps sj-import, sj-rebind, sj-readback, sj-assemble, sj-lock, sj-preview, sj-survey or sj-handoff
  (supports single-session warm chaining like `--steps sj-import,sj-rebind,sj-assemble,sj-preview`
  and warm Asset Registry reuse by default; pass `--cold-asset-registry` after destructive OFPA moves).
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import runpy
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path, PureWindowsPath
from typing import Dict, List, Sequence, Tuple

STEP_ALIASES: Dict[str, str] = {
    "import": "tools/ue_import/import_all_assets.py",
    "materials": "tools/ue_import/build_materials_vfx.py",
    "assemble": "tools/ue_import/assemble_home_valley.py",
}

# City steps support warm single-session chaining inside UnrealEditor-Cmd.
# Incremental runs reuse the warm Asset Registry cache; pass --cold-asset-registry
# (or TWOM_COLD_ASSET_REGISTRY=1) after destructive --prepare OFPA moves.
_IMPORT = "tools/ue_import/import_shuangjin_assets.py"
_CONNECTIVES = "tools/ue_import/repair_shuangjin_connectives.py"
_MATERIALS = "tools/ue_import/build_shuangjin_materials_vfx.py"
_ASSEMBLE = "tools/ue_import/assemble_shuangjin.py"
_TEMPLATE = "/Engine/Maps/Templates/Template_Default"
_CITY = "/Game/Maps/L_Shuangjin"
COLD_REGISTRY_CITY_STEPS = frozenset({"sj-assemble", "sj-lock", "sj-handoff"})
CITY_STEPS = {
    "sj-connectives": (_CONNECTIVES, _TEMPLATE, ()),
    "sj-import": (_IMPORT, _TEMPLATE, ("-SJDeltaImport",)),
    "sj-rebind": (_MATERIALS, _TEMPLATE, ("-SJRebind", "-SJBuildOnly")),
    "sj-build": (_MATERIALS, _TEMPLATE, ("-SJBuildOnly",)),
    "sj-readback": (_MATERIALS, _TEMPLATE, ("-SJPreviewOnly", "-SJBuildOnly")),
    "sj-swatches": (_MATERIALS, _TEMPLATE, ("-SJPreviewOnly",)),
    "sj-assemble": (_ASSEMBLE, _TEMPLATE, ()),
    "sj-lock": (_ASSEMBLE, _CITY, ("-SJLock",)),
    "sj-preview": (_ASSEMBLE, _CITY, ("-SJPreview",)),
    "sj-survey": (_ASSEMBLE, _CITY, ("-SJSurvey",)),
    "sj-handoff": (_ASSEMBLE, _CITY, ("-SJHandoff",)),
}
STEP_ALIASES.update({name: step[0] for name, step in CITY_STEPS.items()})


def _resolve_city_entries(
    repo_root: Path,
    steps_csv: str,
    scripts: Sequence[Path],
) -> List[Tuple[str, str, str, Tuple[str, ...]]]:
    """Return resolved city step tuples (action_key, rel_script, world_map, flags), or [] for valley steps."""
    defaults = {_CONNECTIVES: "sj-connectives", _IMPORT: "sj-import", _MATERIALS: "sj-rebind", _ASSEMBLE: "sj-assemble"}
    keys = [t.strip().lower() for t in steps_csv.split(",") if t.strip()]
    entries: List[Tuple[str, str, str, Tuple[str, ...]]] = []
    non_city = 0
    for key, script in zip(keys, scripts):
        rel = script.relative_to(repo_root).as_posix() if script.is_relative_to(repo_root) else ""
        default = defaults.get(rel)
        if default:
            action = key if key in CITY_STEPS else default
            _, world, flags = CITY_STEPS[action]
            entries.append((action, rel, world, flags))
        else:
            non_city += 1
    if entries and non_city:
        raise ValueError("Shuangjin city steps cannot be mixed with non-city steps; use a separate editor launch.")
    return entries


def _city_launch(
    repo_root: Path,
    steps_csv: str,
    scripts: Sequence[Path],
    *,
    cold_asset_registry: bool = False,
) -> Tuple[str, ...]:
    """Resolve Shuangjin launch map + editor flags for single or chained city steps."""
    entries = _resolve_city_entries(repo_root, steps_csv, scripts)
    if not entries:
        return ()
    world = entries[0][2]
    merged_flags: List[str] = ["-SJCitySurfaces", "-RenderOffscreen"]
    needs_cold = False
    for action, _, _, flags in entries:
        for flag in flags:
            if flag not in merged_flags:
                merged_flags.append(flag)
        if action in COLD_REGISTRY_CITY_STEPS:
            needs_cold = True
    if cold_asset_registry and needs_cold and "-NoAssetRegistryCacheRead" not in merged_flags:
        merged_flags.append("-NoAssetRegistryCacheRead")
    return (world, *merged_flags)


def _is_inside_unreal() -> bool:
    try:
        import unreal  # type: ignore # noqa: F401
        return True
    except ImportError:
        return False


def _load_env_local(repo_root: Path) -> Dict[str, str]:
    env_map: Dict[str, str] = {}
    for cand in (repo_root / ".env.local", repo_root.parent / "the-winds-of-murim" / ".env.local"):
        if not cand.is_file():
            continue
        for raw in cand.read_text(encoding="utf-8", errors="replace").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            env_map[k.strip()] = v.strip().strip('"').strip("'")
        break
    return env_map


def _to_win_path(raw: str) -> str:
    if len(raw) >= 2 and raw[1] == ":":
        return raw.replace("/", "\\")
    if shutil.which("wslpath"):
        return subprocess.check_output(["wslpath", "-w", raw], stdin=subprocess.DEVNULL, text=True).strip()
    return raw


def resolve_step_scripts(repo_root: Path, steps_csv: str) -> List[Path]:
    """Resolve comma-separated step aliases or relative script paths under the repo."""
    resolved: List[Path] = []
    for raw in steps_csv.split(","):
        tok = raw.strip()
        if not tok:
            continue
        rel = STEP_ALIASES.get(tok.lower(), tok)
        candidate = (repo_root / rel).resolve()
        if not candidate.is_file():
            raise FileNotFoundError(f"UE step script not found: {rel}")
        resolved.append(candidate)
    if not resolved:
        raise ValueError("At least one step script must be specified via --steps.")
    return resolved


def compute_diff_scoped_import_env(repo_root: Path, diff_base: str) -> Dict[str, str]:
    """Inspect git diff <diff_base>..HEAD for changed Staging/ meshes & textures."""
    res = subprocess.run(
        ["git", "-C", str(repo_root), "diff", "--name-only", f"{diff_base}..HEAD"],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=False,
    )
    if res.returncode != 0:
        raise RuntimeError(f"git diff failed for {diff_base}..HEAD: {res.stderr.strip()}")
    meshes: set[str] = set()
    textures: set[str] = set()
    for line in res.stdout.splitlines():
        rel = line.strip().replace("\\", "/")
        if rel.startswith("Staging/Meshes/") and rel.lower().endswith(".fbx"):
            meshes.add(Path(rel).stem)
        elif rel.startswith(("Staging/Textures/", "Staging/Terrain/")) and rel.lower().endswith(".png"):
            textures.add(Path(rel).stem)
    env_overrides: Dict[str, str] = {}
    if meshes:
        env_overrides["MURIM_ONLY_MESHES"] = ",".join(sorted(meshes))
    if textures:
        env_overrides["MURIM_ONLY_TEXTURES"] = ",".join(sorted(textures))
    return env_overrides


def _parse_kv_overrides(pairs: Sequence[str]) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for item in pairs:
        if "=" not in item:
            raise ValueError(f"Invalid --env entry '{item}' (expected KEY=VALUE).")
        k, v = item.split("=", 1)
        out[k.strip()] = v.strip()
    return out


def _shared_city_tokens(unreal, city: Tuple[str, ...]) -> List[str] | None:
    """The editor's command line without any step's -SJ flags, or None when a flag these steps need is missing."""
    tokens = str(unreal.SystemLibrary.get_command_line() or "").split()
    missing = [flag for flag in city if flag.startswith("-SJ") and flag not in tokens]
    if missing:
        unreal.log_error(f"[UE-STEPS] Missing Shuangjin editor flags: {missing}")
        return None
    all_sj_flags = {
        flag
        for _, _, step_flags in CITY_STEPS.values()
        for flag in step_flags
        if flag.startswith("-SJ")
    }
    return [tok for tok in tokens if tok not in all_sj_flags]


def _run_city_step(
    unreal,
    script_path: Path,
    entry: Tuple[str, str, str, Tuple[str, ...]],
    current_map: str,
    shared_tokens: List[str] | None,
) -> int:
    """Run one city step on its own map. `shared_tokens` is None for a single step, which keeps the real command line."""
    action, _, target_map, step_flags = entry
    # Switch map cleanly inside the warm session when transitioning Template -> L_Shuangjin
    if target_map and current_map and target_map != current_map:
        level_sub = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
        if not level_sub.load_level(target_map):
            unreal.log_error(f"[UE-STEPS] Failed to load map {target_map} for step {action}")
            return 1
    orig_get_cmdline = unreal.SystemLibrary.get_command_line
    try:
        if shared_tokens is not None:
            scoped_cmdline = " ".join([*shared_tokens, *step_flags])
            unreal.SystemLibrary.get_command_line = lambda: scoped_cmdline
        # Material and assembly scripts dispatch in their __main__ guards.
        # Executing their module body by import alone silently skips them.
        runpy.run_path(str(script_path), run_name="__main__")
    finally:
        unreal.SystemLibrary.get_command_line = orig_get_cmdline
    return 0


def _run_module_step(unreal, spec, label: str) -> int:
    """Import one valley step and call its main(), if it has one."""
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    main_fn = getattr(module, "main", None)
    rc = main_fn() if callable(main_fn) else 0
    if isinstance(rc, int) and rc != 0:
        unreal.log_error(f"[UE-STEPS] Step {label} returned exit code {rc}")
        return rc
    return 0


def _run_inside_unreal(repo_root: Path, steps_csv: str) -> int:
    import unreal  # type: ignore

    scripts = resolve_step_scripts(repo_root, steps_csv)
    city_entries = _resolve_city_entries(repo_root, steps_csv, scripts)
    shared_tokens: List[str] | None = None
    if city_entries:
        shared_tokens = _shared_city_tokens(unreal, _city_launch(repo_root, steps_csv, scripts))
        if shared_tokens is None:
            return 1
        if len(city_entries) == 1:
            shared_tokens = None
    current_map = city_entries[0][2] if city_entries else ""
    t_total = time.monotonic()
    for idx, script_path in enumerate(scripts, start=1):
        label = script_path.relative_to(repo_root).as_posix() if script_path.is_relative_to(repo_root) else script_path.name
        unreal.log(f"[UE-STEPS] ({idx}/{len(scripts)}) Running {label} ...")
        t0 = time.monotonic()
        script_dir = str(script_path.parent)
        if script_dir not in sys.path:
            sys.path.insert(0, script_dir)
        spec = importlib.util.spec_from_file_location(f"murim_ue_step_{idx}_{script_path.stem}", script_path)
        if spec is None or spec.loader is None:
            unreal.log_error(f"[UE-STEPS] Could not load module spec for {label}")
            return 1
        prev_argv = sys.argv
        try:
            sys.argv = [str(script_path)]
            if city_entries:
                entry = city_entries[idx - 1]
                # Note the new map first: a step may leave through SystemExit(0) after it was loaded.
                loaded_map, current_map = current_map, entry[2] or current_map
                rc = _run_city_step(unreal, script_path, entry, loaded_map, shared_tokens)
            else:
                rc = _run_module_step(unreal, spec, label)
        except SystemExit as exc:
            rc = exc.code if isinstance(exc.code, int) else (0 if exc.code is None else 1)
            if rc != 0:
                unreal.log_error(f"[UE-STEPS] Step {label} exited with code {rc}")
        finally:
            sys.argv = prev_argv
        if rc != 0:
            return rc
        unreal.log(f"[UE-STEPS] ({idx}/{len(scripts)}) Completed {label} in {time.monotonic() - t0:.1f}s")
    unreal.log(f"[UE-STEPS] SUCCESS: All {len(scripts)} step(s) finished in {time.monotonic() - t_total:.1f}s")
    return 0


def _build_ue_launch_command(
    ue_cmd: str,
    uproject: str,
    script_arg: str,
    nullrhi: bool,
    city: Tuple[str, ...] = (),
) -> List[str]:
    cmd = [
        ue_cmd,
        uproject,
        *city,
        f"-ExecutePythonScript={script_arg}",
        "-unattended",
        "-nop4",
        "-nosplash",
        "-nosound",
        "-stdout",
        "-FullStdOutLogOutput",
    ]
    if nullrhi:
        cmd.append("-nullrhi")
    return cmd


def _prepare_ue_run_env(
    step_env: Dict[str, str],
    ddc_dir: str,
    is_win_exe: bool,
) -> Dict[str, str]:
    run_env = os.environ.copy()
    run_env.update(step_env)
    wslenv_keys = list(step_env.keys())
    if ddc_dir:
        run_env["UE-LocalDataCachePath"] = _to_win_path(ddc_dir)
        wslenv_keys.append("UE-LocalDataCachePath")
    if wslenv_keys and is_win_exe:
        existing = run_env.get("WSLENV", "")
        run_env["WSLENV"] = ":".join([x for x in [existing, *wslenv_keys] if x])
    return run_env


def _city_completion(flags: Tuple[str, ...]) -> bytes:
    """Require the last diagnostic from the requested action, including render callbacks."""
    if "-SJDeltaImport" in flags:
        return b"[SJ] Batch import complete:"
    if "-SJBuildOnly" in flags:
        if "-SJRebind" in flags:
            return b"mesh bindings verified"
        if "-SJPreviewOnly" in flags:
            return b"[SJ] Serialized readback complete"
        return b"[SJ] Build complete"
    if any(flag in flags for flag in ("-SJSurvey", "-SJPreview", "-SJPreviewOnly")):
        return b"[SJ] Preview complete"
    if "-SJHandoff" in flags:
        return b"[SJ10] Handoff complete"
    if "-SJLock" in flags:
        return b"[SJ10] Reopened "
    return b"[SJ10] Saved "


def _windows_background_kwargs(*, piped: bool) -> Dict[str, int]:
    if os.name != "nt":
        return {}
    flags = getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)
    interactive = False
    if not piped:
        for stream in (sys.stdout, sys.stderr):
            try:
                interactive = interactive or bool(stream and stream.isatty())
            except (AttributeError, OSError, ValueError):
                pass
    if piped or not interactive:
        flags |= getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return {"creationflags": flags} if flags else {}


def _run_editor(
    cmd: List[str],
    env: Dict[str, str],
    city: Tuple[str, ...],
    cwd: str | None = None,
    *,
    chained_city: bool = False,
) -> int:
    if not city:
        return subprocess.run(
            cmd,
            cwd=cwd,
            stdin=subprocess.DEVNULL,
            env=env,
            check=False,
            **_windows_background_kwargs(piped=False),
        ).returncode
    # UE can exit with code 0 after a Python exception. Preserve the live log
    # while checking the actual child output, never a prior editor log on disk.
    marker = b"[UE-STEPS] SUCCESS:" if chained_city else _city_completion(city)
    complete = failed = False
    with subprocess.Popen(cmd, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          **_windows_background_kwargs(piped=True)) as editor:
        assert editor.stdout is not None
        for line in editor.stdout:
            if hasattr(sys.stdout, "buffer"):
                sys.stdout.buffer.write(line)
                sys.stdout.buffer.flush()
            else:
                sys.stdout.write(line.decode("utf-8", errors="replace"))
            complete |= b"LogPython:" in line and marker in line
            failed |= b"LogPython: Error:" in line or b"Fatal error:" in line
        rc = editor.wait()
    if rc:
        return rc
    if failed or not complete:
        reason = "editor script error" if failed else "missing " + marker.decode()
        print(f"[UE-STEPS] Shuangjin failed ({reason}). See the editor output above.", file=sys.stderr)
        return 1
    return 0


def _invoke_ue_process(
    ue_cmd: str,
    project_root_win: str,
    exec_arg: str,
    run_env: Dict[str, str],
    opts: Tuple[Path, bool],
    city: Tuple[str, ...] = (),
    *,
    chained_city: bool = False,
) -> int:
    repo_root, nullrhi = opts
    is_win_exe = ue_cmd.lower().endswith(".exe")
    if is_win_exe and project_root_win.startswith("\\\\") and shutil.which("powershell.exe"):
        run_env["MURIM_WIN_REPO"] = project_root_win
        run_env["MURIM_UE_CMD"] = _to_win_path(ue_cmd)
        run_env["MURIM_PY_ARG"] = exec_arg
        existing = run_env.get("WSLENV", "")
        run_env["WSLENV"] = ":".join([x for x in [existing, "MURIM_WIN_REPO", "MURIM_UE_CMD", "MURIM_PY_ARG"] if x])
        rhi_tok = " -nullrhi" if nullrhi else ""
        city_args = " ".join(city)
        ps_cmd = (
            'cmd.exe /v:on /c "pushd ""%MURIM_WIN_REPO%"" && ""%MURIM_UE_CMD%"" '
            f'!CD!\\TheWindsOfMurim.uproject {city_args} ""-ExecutePythonScript=%MURIM_PY_ARG%"" '
            f'-unattended -nop4 -nosplash -nosound{rhi_tok} -stdout -FullStdOutLogOutput '
            '& set RC=!ERRORLEVEL! & popd & exit /b !RC!"'
        )
        return _run_editor(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps_cmd],
            run_env,
            city,
            chained_city=chained_city,
        )
    uproject = f"{project_root_win}\\TheWindsOfMurim.uproject" if is_win_exe else str(repo_root / "TheWindsOfMurim.uproject")
    cmd = _build_ue_launch_command(ue_cmd, uproject, exec_arg, nullrhi, city)
    print(f"[UE-STEPS] Executing: {' '.join(shlex.quote(c) for c in cmd)}", flush=True)
    return _run_editor(cmd, run_env, city, cwd=str(repo_root), chained_city=chained_city)


def _resolve_bash_bin() -> str:
    if os.name == "nt":
        for cand in (
            r"C:\Program Files\Git\bin\bash.exe",
            r"C:\Program Files\Git\usr\bin\bash.exe",
            shutil.which("bash") or "",
        ):
            if cand and Path(cand).is_file() and "system32" not in cand.lower():
                return cand
    return shutil.which("bash") or "bash"


def _resolve_sync_mirror_script(repo_root: Path) -> Path:
    """Resolve tools/sync_win_mirror.sh."""
    return repo_root / "tools" / "sync_win_mirror.sh"


def _wants_cold_registry(args: argparse.Namespace) -> bool:
    return bool(
        getattr(args, "cold_asset_registry", False)
        or (os.environ.get("TWOM_COLD_ASSET_REGISTRY") or "").strip().lower() in ("1", "true", "yes")
    )


def _machine_settings(repo_root: Path, use_mirror: bool) -> Tuple[str, str, str, bool]:
    """Editor, mirror folder, cache folder and mirror switch, from the environment first and then .env.local."""
    env_local = _load_env_local(repo_root)
    ue_cmd, mirror_dir, ddc_dir = (
        os.environ.get(key) or env_local.get(key, "")
        for key in ("UE_EDITOR_CMD", "TWOM_WIN_MIRROR_DIR", "TWOM_UE_DDC_DIR")
    )
    wanted = use_mirror or "1" in (os.environ.get("TWOM_USE_WIN_MIRROR"), env_local.get("TWOM_USE_WIN_MIRROR"))
    return ue_cmd, mirror_dir, ddc_dir, bool(wanted)


def _sync_mirror(repo_root: Path, action: str, mirror_dir: str, *extra: str) -> int:
    script = _resolve_sync_mirror_script(repo_root)
    return subprocess.run(
        [_resolve_bash_bin(), str(script), action, "--worktree", str(repo_root), "--mirror", mirror_dir, *extra],
        stdin=subprocess.DEVNULL,
        check=False,
    ).returncode


def _python_script_arg(steps_csv: str, rel_steps: str, root_win: str, *, windows: bool, single_city: bool) -> str:
    """Single city step enters the script directly; chained city steps run through run_ue_steps.py --in-unreal
    so multiple Shuangjin actions share ONE warm UnrealEditor-Cmd boot cleanly."""
    if single_city:
        # UE interprets backslash escapes in -ExecutePythonScript (e.g. a tab before tools).
        return ((PureWindowsPath if windows else Path)(root_win) / rel_steps).as_posix()
    return f"tools/ue_import/run_ue_steps.py --in-unreal --steps {steps_csv}"


def _run_launcher(args: argparse.Namespace) -> int:
    repo_root = args.repo_root.resolve() if args.repo_root else Path(__file__).resolve().parents[2]
    scripts = resolve_step_scripts(repo_root, args.steps)
    cold_registry = _wants_cold_registry(args)
    city = _city_launch(repo_root, args.steps, scripts, cold_asset_registry=cold_registry)
    chained_city = bool(city and len(scripts) > 1)
    if city and args.nullrhi:
        raise ValueError("Shuangjin editor steps require an active RHI")
    ue_cmd, mirror_dir, ddc_dir, use_mirror = _machine_settings(repo_root, args.use_mirror)

    step_env: Dict[str, str] = compute_diff_scoped_import_env(repo_root, args.diff_base) if args.diff_base else {}
    step_env.update(_parse_kv_overrides(args.env))
    rel_steps = ",".join(
        p.relative_to(repo_root).as_posix() if p.is_relative_to(repo_root) else str(p) for p in scripts
    )
    sync_script = _resolve_sync_mirror_script(repo_root)
    if args.dry_run:
        print(
            json.dumps(
                {
                    "dry_run": True,
                    "steps": rel_steps.split(","),
                    **({"map": city[0], "editor_flags": list(city[1:]), "chained_city": chained_city} if city else {}),
                    "cold_asset_registry": cold_registry,
                    "sync_script": sync_script.relative_to(repo_root).as_posix() if sync_script.is_relative_to(repo_root) else str(sync_script),
                    "use_mirror": use_mirror and bool(mirror_dir),
                    "mirror_dir": mirror_dir if use_mirror else "",
                    "ddc_dir": ddc_dir,
                    "env_overrides": step_env,
                    "nullrhi": bool(args.nullrhi),
                },
                indent=2,
            )
        )
        return 0
    if not ue_cmd or not Path(ue_cmd).is_file():
        print("ERROR: UE_EDITOR_CMD not configured or missing in .env.local.", file=sys.stderr)
        return 2

    if use_mirror and mirror_dir:
        rc_push = _sync_mirror(repo_root, "push", mirror_dir)
        if rc_push != 0:
            return rc_push
        project_root_win = _to_win_path(mirror_dir)
    else:
        project_root_win = _to_win_path(str(repo_root))

    windows = ue_cmd.lower().endswith(".exe")
    run_env = _prepare_ue_run_env(step_env, ddc_dir, windows)
    exec_arg = _python_script_arg(
        args.steps if chained_city else rel_steps,
        rel_steps,
        project_root_win,
        windows=windows,
        single_city=bool(city) and not chained_city,
    )
    rc = _invoke_ue_process(
        ue_cmd,
        project_root_win,
        exec_arg,
        run_env,
        (repo_root, bool(args.nullrhi)),
        city,
        chained_city=chained_city,
    )
    if rc != 0:
        return rc
    if use_mirror and mirror_dir and args.pull_paths:
        return _sync_mirror(repo_root, "pull", mirror_dir, "--paths", args.pull_paths)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run multiple tools/ue_import/*.py scripts in one UnrealEditor-Cmd boot.")
    parser.add_argument("--steps", required=True, help="Comma-separated aliases (import,materials,assemble) or script paths")
    parser.add_argument("--repo-root", type=Path, default=None, help="Repository root directory")
    parser.add_argument("--diff-base", default=None, help="Git base SHA to auto-scope Staging/ imports via MURIM_ONLY_*")
    parser.add_argument("--env", action="append", default=[], help="Extra KEY=VALUE env override(s) forwarded to UE5")
    parser.add_argument("--nullrhi", action="store_true", help="Pass -nullrhi to UnrealEditor-Cmd")
    parser.add_argument(
        "--cold-asset-registry",
        action="store_true",
        help="Pass -NoAssetRegistryCacheRead on sj-assemble/sj-lock/sj-handoff (default: warm incremental cache)",
    )
    parser.add_argument("--use-mirror", action="store_true", help="Sync and execute on TWOM_WIN_MIRROR_DIR local NTFS")
    parser.add_argument("--pull-paths", default="", help="Comma-separated owned relative paths to pull back after mirror run")
    parser.add_argument("--in-unreal", action="store_true", help="Internal flag when invoked inside UnrealEditor-Cmd")
    parser.add_argument("--dry-run", action="store_true", help="Print resolved execution plan JSON without launching UE5")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.in_unreal or _is_inside_unreal():
        repo_root = args.repo_root.resolve() if args.repo_root else Path(__file__).resolve().parents[2]
        return _run_inside_unreal(repo_root, args.steps)
    return _run_launcher(args)


if __name__ == "__main__":
    raise SystemExit(main())
