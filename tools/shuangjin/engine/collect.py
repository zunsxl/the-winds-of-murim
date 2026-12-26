"""Move finished hook captures into Saved/PlaytestCaptures/crossings and rebuild the contact sheet after a broken run."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from capture import HOOK_OUT, SHOTS, sheet  # noqa: E402

for preset in ("epic", "low"):
    found = sorted(HOOK_OUT.glob(f"XC-{preset}-*.png"))
    (SHOTS / preset).mkdir(parents=True, exist_ok=True)
    moved = [f.replace(SHOTS / preset / f.name.removeprefix(f"XC-{preset}-")) for f in found]
    if moved:
        sheet(moved, SHOTS / f"sheet-{preset}.jpg")
