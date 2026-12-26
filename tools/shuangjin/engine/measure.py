"""Clipping, black and spread per capture. Descriptive numbers for tuning, never a verdict on the picture.

  python tools/shuangjin/engine/measure.py [--preset epic] [--conditions noon,rain]
"""
import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from capture import CONDITIONS, SHOTS  # noqa: E402
from views import VIEWS  # noqa: E402

parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument("--preset", default="epic")
parser.add_argument("--conditions", default="dawn,noon,rain,night")
args = parser.parse_args()
for condition in (c for c in args.conditions.split(",") if c in CONDITIONS):
    print(f"{condition:22s}   p05   p50   p95  spread  %>250  %<12")
    for view in VIEWS:
        path = SHOTS / args.preset / f"{view}__{condition}.png"
        if path.is_file():
            rgb = np.asarray(Image.open(path).convert("RGB").resize((640, 360), Image.BILINEAR), float)
            luma = rgb @ (0.2126, 0.7152, 0.0722)
            lo, mid, hi = np.percentile(luma, (5, 50, 95))
            print(f"  {view:20s} {lo:5.0f} {mid:5.0f} {hi:5.0f} {hi - lo:6.0f} {(luma > 250).mean() * 100:6.1f} "
                  f"{(luma < 12).mean() * 100:6.1f}")
