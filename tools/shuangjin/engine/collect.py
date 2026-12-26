"""Move finished hook captures into Saved/PlaytestCaptures/crossings, with their records, after a broken run."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from capture import HOOK_OUT, SHOTS, build_facts, record, sheet  # noqa: E402

for preset in ("epic", "low"):
    found, build, moved = sorted(HOOK_OUT.glob(f"XC-{preset}-*.png")), build_facts(), []
    (SHOTS / preset).mkdir(parents=True, exist_ok=True)
    for raw in found:
        view, _, condition = raw.stem.removeprefix(f"XC-{preset}-").partition("__")
        moved.append(raw.replace(SHOTS / preset / f"{view}__{condition}.png"))
        record(moved[-1], raw.with_suffix(".meta.json"), view, condition, preset, build)
    if moved:
        sheet(moved, SHOTS / f"sheet-{preset}.jpg")
