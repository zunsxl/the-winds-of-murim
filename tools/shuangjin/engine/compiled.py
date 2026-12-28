"""Which source the editor modules on disk were compiled from. build_cpp.py writes the receipt after a clean build.

Without it a test or a capture could certify source that was never compiled: the commit moves, the modules do not.

  python tools/shuangjin/engine/compiled.py [checkout]     says why the modules are stale and exits 2, or exits 0
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RECEIPT = "Saved/Crossings/editor_build.json"
BUILD = "run tools/shuangjin/engine/build_cpp.py"


def source_file_hashes(root=ROOT) -> dict[str, str]:
    """Per-file SHA-256 map of Source, including untracked files. Line endings do not count."""
    root_path = Path(root)
    hashes: dict[str, str] = {}
    source_dir = root_path / "Source"
    if source_dir.is_dir():
        for path in sorted(source_dir.rglob("*")):
            if path.is_file():
                content = path.read_bytes().replace(b"\r\n", b"\n")
                hashes[path.relative_to(root_path).as_posix()] = hashlib.sha256(content).hexdigest()
    if not hashes:
        raise ValueError("missing project Source files")
    return hashes


def _digest_from_hashes(hashes: dict[str, str]) -> str:
    return hashlib.sha256(json.dumps(hashes, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def source_digest(root=ROOT) -> str:
    """Compact path-to-SHA map of Source, including untracked files. Line endings do not count."""
    return _digest_from_hashes(source_file_hashes(root))


def game_modules(root=ROOT) -> str:
    """One hash over every project module the build lists. The clock, weather and camera models live in MurimCore."""
    folder = Path(root) / "Binaries/Win64"
    try:
        listed = json.loads((folder / "UnrealEditor.modules").read_text(encoding="utf-8"))["Modules"]
        hashes = {name: hashlib.sha256((folder / file).read_bytes()).hexdigest() for name, file in listed.items()}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return ""
    if not {"MurimCore", "MurimGame"} <= hashes.keys():
        return ""  # Never identify a build by the modules that happen to be present.
    return hashlib.sha256(b"game-modules-v2\n" + json.dumps(hashes, sort_keys=True).encode()).hexdigest()


def identity(root=ROOT) -> dict:
    """The compiler's inputs and its result. The project file lists the modules and plugins."""
    root_path = Path(root)
    files = source_file_hashes(root_path)
    project = (root_path / "TheWindsOfMurim.uproject").read_bytes().replace(b"\r\n", b"\n")
    return dict(sourceSha256=_digest_from_hashes(files), projectSha256=hashlib.sha256(project).hexdigest(),
                modulesSha256=game_modules(root_path), sourceFiles=files)


def changed_source_files(root=ROOT, receipt_path=None) -> list[Path]:
    """Existing Source/ files whose content hash differs from the previous receipt (or is new)."""
    root_path = Path(root)
    if receipt_path is None:
        primary = root_path / RECEIPT
        target = primary if primary.is_file() else primary.with_name("editor_build_last.json")
    else:
        target = Path(receipt_path)
    try:
        receipt = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(receipt, dict):
        return []
    previous = receipt.get("sourceFiles")
    if not isinstance(previous, dict):
        return []
    try:
        current = source_file_hashes(root_path)
    except ValueError:
        return []
    return [root_path / rel for rel, digest in sorted(current.items()) if previous.get(rel) != digest]


def stale(root=ROOT) -> str:
    """Why the editor modules may not stand for the source on disk, or an empty string."""
    try:
        receipt = json.loads((root / RECEIPT).read_text(encoding="utf-8"))
        now = identity(root)
        for key, what in (("sourceSha256", "Source changed since the editor modules were compiled"),
                          ("projectSha256", "the project file changed since the editor modules were compiled"),
                          ("modulesSha256", "the editor modules are missing or not the ones that were compiled")):
            if not now[key] or receipt.get(key) != now[key]:
                return f"{what}, {BUILD}"
    except (OSError, ValueError, AttributeError) as error:
        return f"no usable editor build receipt ({type(error).__name__}), {BUILD}"
    return ""


def main(argv=None) -> int:
    args = sys.argv[1:] if argv is None else argv
    fault = stale(Path(args[0]) if args else ROOT)
    print(fault or "the editor modules match the source")
    return 2 if fault else 0


if __name__ == "__main__":
    raise SystemExit(main())
