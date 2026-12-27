"""Blender 5.2: the two reduced levels of a working scene, for people without a delivery yet.

    python -B ../slot.py blender engine/levels.py -- --ids 24 --scenes DIR

The work is Rig's levels_r2.py. Here it writes to Saved/ShuangjinR2/engine/levels and never to Staging.
"""
import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import core  # noqa: E402
import levels_r2  # noqa: E402

DEST = core.WORK / 'engine' / 'levels'

if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--ids', type=int, nargs='+', required=True)
    ap.add_argument('--scenes', type=Path, default=core.SCENES)
    args = ap.parse_args(sys.argv[sys.argv.index('--') + 1:])
    core.STAGE = DEST
    for i in args.ids:
        for level in (1, 2):
            _, row = levels_r2.generate(i, level, args.scenes)
            print(f'LEVEL {i:02d} {level} {row}', flush=True)
