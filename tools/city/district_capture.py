"""Run one packaged district sweep in a dedicated staging directory with build binding and quarantine."""

from datetime import datetime, timezone
import shutil
import subprocess
from pathlib import Path


def verify_build_manifest(stage, revision, sha, load):
    """Verify build-written revision and package hashes when build-manifest.json is present."""
    manifest_path = stage / "build-manifest.json"
    if not manifest_path.is_file():
        return None
    build_meta = load(manifest_path)
    if build_meta.get("commit") != revision:
        raise ValueError(
            f"Build manifest commit mismatch: expected {revision}, got {build_meta.get('commit')}"
        )
    files = build_meta.get("files") or {}
    if not files:
        raise ValueError("Build manifest has no package file hashes")
    for rel, expected_hash in files.items():
        target = stage / rel
        if not target.is_file():
            raise ValueError(f"Build manifest missing packaged file: {rel}")
        if sha(target) != expected_hash:
            raise ValueError(f"Packaged file hash mismatch for {rel}")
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


def launch(stage, run, checks, revision, sha, load, save):
    stage = stage.resolve()
    project = stage / "TheWindsOfMurim"
    exe = project / "Binaries/Win64/TheWindsOfMurim.exe"
    content = project / "Content/Paks"
    payload = [f for f in content.iterdir() if f.suffix in (".pak", ".ucas", ".utoc")]
    if not payload or not exe.is_file():
        raise ValueError("Expected a packaged Windows Development build")
    build_meta = verify_build_manifest(stage, revision, sha, load)
    dest = run / "captures"
    dest.mkdir(parents=True, exist_ok=True)
    source = project / "Saved/PlaytestCaptures"
    crash_dir = project / "Saved/Crashes"
    receipt = dict(
        commit=revision,
        buildManifestVerified=build_meta is not None,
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
            "-RenderOffscreen",
            "-Windowed",
            f"-ResX={width}",
            f"-ResY={height}",
            "-nosound",
            "-unattended",
            "-usefixedtimestep",
            "-fps=30",
            "-Deterministic",
        ]
        try:
            subprocess.run(cmd, cwd=stage, check=True, timeout=8 * 3600)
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

