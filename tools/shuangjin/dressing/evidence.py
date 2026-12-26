"""Keep what a check found, all of it, beside the exact inputs it read (release rows R-11 and R-12).

verify.py and verify_streets.py write Saved/dressing/evidence/<check>.log and <check>.json on every full run. The log is the whole
output without the console's cut-offs. The JSON repeats the result with the limits that were applied and a SHA-256 per input file.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import os
import sys
from pathlib import Path

from tools.shuangjin.common import frame
from tools.shuangjin.dressing.inputs import folder

OUT = frame.ROOT / "Saved/dressing/evidence"


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def name(path: Path) -> str:
    try:
        return path.resolve().relative_to(frame.ROOT.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def sources():
    """The checks and everything in this package that composed what they judge, with the survey."""
    here = Path(__file__).parent
    return [*sorted(here.glob("*.py")), *sorted((here / "props").glob("*.py")), frame.SOURCE / "city.json"]


def shells(lots=()):
    return [p for kind in ("shells", "landmarks") for p in sorted(folder(kind).glob("*.sjc")) if not lots or p.stem in lots or kind == "landmarks"]


def write(check: str, lines, result: dict, limits: dict, inputs):
    """-> the two paths. Missing inputs are named, never skipped."""
    OUT.mkdir(parents=True, exist_ok=True)
    seen = {}
    for p in inputs:
        p = Path(p)
        seen[name(p)] = digest(p) if p.is_file() else "MISSING"
    total = hashlib.sha256("\n".join(f"{v}  {k}" for k, v in sorted(seen.items())).encode()).hexdigest()
    head = [f"check {check}", f"written {datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')}", f"command {' '.join([Path(sys.executable).name, *sys.argv[:1], *sys.argv[1:]])}",
            f"inputs {len(seen)} files, sha256 of the list {total}", *(f"limit {k}: {v}" for k, v in limits.items()), ""]
    log, js = OUT / f"{check}.log", OUT / f"{check}.json"
    body = {"check": check, "result": result, "limits": limits, "inputsSha256": total, "inputs": seen}
    for path, text in ((log, "\n".join([*head, *map(str, lines), "", "inputs", *(f"{v}  {k}" for k, v in sorted(seen.items()))]) + "\n"), (js, json.dumps(body, indent=1, default=str) + "\n")):
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(text, encoding="utf-8", newline="\n")
        os.replace(tmp, path)
    print(f"  complete output: {name(log)} and {js.name}", flush=True)
    return log, js
