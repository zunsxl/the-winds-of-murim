"""Run one packaged district sweep in a dedicated staging directory with build binding and quarantine."""

from datetime import datetime, timezone
import os
import shutil
import subprocess
from pathlib import Path


def verify_build_manifest(stage, revision, sha, load, required=()):
    """Bind the executable and every payload to the revision supplied by the build."""
    manifest_path = stage / "build-manifest.json"
    if not manifest_path.is_file():
        raise ValueError("Missing build-manifest.json")
    build_meta = load(manifest_path)
    if build_meta.get("commit") != revision:
        raise ValueError(
            f"Build manifest commit mismatch: expected {revision}, got {build_meta.get('commit')}"
        )
    files = build_meta.get("files") or {}
    if not isinstance(files, dict) or not files:
        raise ValueError("Build manifest has no package file hashes")
    remaining = {p.resolve() for p in required}
    for rel, expected_hash in files.items():
        target = (stage / rel).resolve()
        if not target.is_relative_to(stage.resolve()) or not target.is_file():
            raise ValueError(f"Build manifest missing packaged file: {rel}")
        if sha(target) != expected_hash:
            raise ValueError(f"Packaged file hash mismatch for {rel}")
        remaining.discard(target)
    if remaining:
        raise ValueError("Build manifest omits " + ", ".join(sorted(p.name for p in remaining)))
    return build_meta


def quarantine_attempt(run, source, check_id, reason, crash_logs=(), save=None):
    """Preserve incomplete captures and crash logs under quarantine without overwriting prior runs."""
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    bucket = run / "quarantine" / f"{stamp}-{check_id}"
    suffix = 1
    while bucket.exists():
        bucket = run / "quarantine" / f"{stamp}-{check_id}-{suffix}"
        suffix += 1
    bucket.mkdir(parents=True, exist_ok=True)
    moved = []
    if source.is_dir():
        for path in sorted(source.glob(check_id + "-*")):
            if path.is_file():
                target = bucket / path.name
                shutil.move(str(path), str(target))
                moved.append(path.name)
    copied_logs = []
    for log_path in crash_logs:
        lp = Path(log_path)
        if lp.is_file():
            shutil.copyfile(lp, bucket / lp.name)
            copied_logs.append(lp.name)
    record = {
        "timestamp": stamp,
        "checkId": check_id,
        "reason": str(reason),
        "quarantinedFiles": moved,
        "crashLogs": copied_logs,
    }
    if save is not None:
        save(bucket / "failure.json", record)
    return bucket


def _background_run_kwargs(*, hide_window=True):
    if os.name != "nt":
        return {}
    kwargs = {}
    flags = getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0) | getattr(subprocess, "CREATE_NO_WINDOW", 0)
    if flags:
        kwargs["creationflags"] = flags
    if hide_window:
        info = subprocess.STARTUPINFO()
        info.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        info.wShowWindow = 0
        kwargs["startupinfo"] = info
    return kwargs


def launch(stage, run, checks, revision, sha, load, save, *, offscreen=True):
    stage = stage.resolve()
    project = stage / "TheWindsOfMurim"
    exe = project / "Binaries/Win64/TheWindsOfMurim.exe"
    content = project / "Content/Paks"
    payload = [f for f in content.iterdir() if f.suffix in (".pak", ".ucas", ".utoc")]
    if not payload or not exe.is_file():
        raise ValueError("Expected a packaged Windows Development build")
    verify_build_manifest(stage, revision, sha, load, [exe, *payload])
    dest = run / "captures"
    dest.mkdir(parents=True, exist_ok=True)
    source = project / "Saved/PlaytestCaptures"
    crash_dir = project / "Saved/Crashes"
    receipt = dict(
        commit=revision,
        buildManifestVerified=True,
        buildManifestSha256=sha(stage / "build-manifest.json"),
        files={str(p.relative_to(stage)): sha(p) for p in [exe, *payload]},
        scripts={},
        quarantinedAttempts=[],
    )
    for check in checks:
        script = run / "scripts" / (check["id"] + ".json")
        if load(script) != check:
            raise ValueError("Changed script")
        if any(source.glob(check["id"] + "-*")):
            raise ValueError("Archive previous captures before starting a new run")
        width, height = check["resolution"]
        cmd = [
            str(exe),
            "-PlaytestScript=" + str(script),
            "-ForceSeed=20260101",
            "-Windowed",
            f"-ResX={width}",
            f"-ResY={height}",
            "-nosound",
            "-nosplash",
            "-unattended",
            "-usefixedtimestep",
            "-fps=30",
            "-Deterministic",
        ]
        if offscreen:
            cmd.extend(["-RenderOffscreen", "-MurimNoCursorWarp"])
        try:
            subprocess.run(
                cmd,
                cwd=stage,
                stdin=subprocess.DEVNULL,
                check=True,
                timeout=8 * 3600,
                **_background_run_kwargs(hide_window=offscreen),
            )
        except Exception as exc:
            logs = list(crash_dir.rglob("*.log")) if crash_dir.is_dir() else []
            qdir = quarantine_attempt(run, source, check["id"], exc, crash_logs=logs, save=save)
            receipt["quarantinedAttempts"].append(str(qdir.relative_to(run)))
            save(run / "packaged.failed.json", receipt)
            raise
        for path in source.glob(check["id"] + "-*"):
            if path.is_file():
                shutil.copyfile(path, dest / path.name)
        receipt["scripts"][check["id"]] = sha(script)
    save(run / "packaged.json", receipt)

