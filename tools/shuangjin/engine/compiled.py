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


def source_digest(root=ROOT) -> str:
    """Compact path-to-SHA map of Source, including untracked files. Line endings do not count."""
    hashes = {}
    for path in (root / "Source").rglob("*"):
        if path.is_file():
            content = path.read_bytes().replace(b"\r\n", b"\n")
            hashes[path.relative_to(root).as_posix()] = hashlib.sha256(content).hexdigest()
    if not hashes:
        raise ValueError("missing project Source files")
    return hashlib.sha256(json.dumps(hashes, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def game_modules(root=ROOT) -> str:
    """One hash over every project module the build lists. The clock, weather and camera models live in MurimCore."""
    folder = root / "Binaries/Win64"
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
    project = (root / "TheWindsOfMurim.uproject").read_bytes().replace(b"\r\n", b"\n")
    return dict(sourceSha256=source_digest(root), projectSha256=hashlib.sha256(project).hexdigest(),
                modulesSha256=game_modules(root))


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
