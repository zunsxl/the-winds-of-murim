"""What the dressing reads from teammates, frozen for the length of one build so that nobody can change it half way through.

build.py calls freeze(), which copies the shells and tables into Saved/dressing/inputs and points DRESSING_INPUTS at the copy.
Without that variable everything reads the live files.
"""
import hashlib
import os
import shutil
import time
from pathlib import Path

from tools.shuangjin.common import cache_data, frame

SOURCES = {"shells": (frame.ROOT / "Saved/arch/shells", "*.sjc"), "landmarks": (frame.ROOT / "Saved/Landmarks/cache", "*.sjc"),
           "trees": (frame.ROOT / "Saved/nature/cache", "SM_Tree_*.sjc"),
           "Placements": (frame.STAGE / "Placements", "*.json"), "Manifest": (frame.STAGE / "Manifest", "*.json")}
OURS = ("rooms_dressing", "rooms_lanterns", "dressing_", "lights_dressing", "lights_interiors", "effects_dressing", "occupied", "nature", "lights_nature", "effects_nature", "Furniture", "Trade", "Street")
FROZEN = frame.ROOT / "Saved/dressing/inputs"


def folder(kind: str) -> Path:
    base = os.environ.get("DRESSING_INPUTS")
    return Path(base) / kind if base else SOURCES[kind][0]


def freeze(tries=20):
    """Copy everything. A file caught in the middle of a write is copied again until it reads whole."""
    import json
    shutil.rmtree(FROZEN, ignore_errors=True)
    for kind, (src, pattern) in SOURCES.items():
        (FROZEN / kind).mkdir(parents=True)
        for p in src.glob(pattern):
            for n in range(tries):
                try:
                    b = p.read_bytes()
                    cache_data.loads(b) if p.suffix == ".sjc" else json.loads(b)
                    break
                except (EOFError, OSError, ValueError):
                    if n == tries - 1:
                        raise
                    time.sleep(1)
            (FROZEN / kind / p.name).write_bytes(b)
    os.environ["DRESSING_INPUTS"] = str(FROZEN)


def moved():
    """Inputs that differ from the frozen copy now, as 'kind/name'. Our own tables, and nature's, which follow ours, do not count."""
    digest = lambda p: hashlib.md5(p.read_bytes()).digest() if p.is_file() else None  # noqa: E731
    out = []
    for kind, (src, pattern) in SOURCES.items():
        names = {p.name for p in src.glob(pattern)} | {p.name for p in (FROZEN / kind).glob(pattern)}
        out += [f"{kind}/{n}" for n in sorted(names) if not n.startswith(OURS) and digest(src / n) != digest(FROZEN / kind / n)]
    return out
