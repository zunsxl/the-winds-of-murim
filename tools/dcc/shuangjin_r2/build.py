"""Assemble people from the pinned rigs and the R2 stages. Run in Blender 5.2.

    python -B slot.py blender build.py -- --ids 24 --views portrait hair full --folder mytest

Stages run in order. A stage is a module here with apply(ctx). A missing
module is skipped, so each owner can work before the others finish.
"""
import argparse
import importlib
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import core
import studio

# face: eyes, lids, mouth and marks. strip: remove the modern straps. hair: cards and beards.
# costume: garments, armour, straps and props. surface: materials and detail UVs.
# hands: skin joins and grips. pose: stance and props in hand. rig: weights, checks and helper bones.
STAGES = ('face', 'strip', 'hair', 'costume', 'surface', 'hands', 'pose', 'rig')


def build(i, only=None, skip=()):
    ctx = core.open_person(i)
    core.stamp(ctx)
    for stage in STAGES:
        if (only and stage not in only) or stage in skip or not core.owns(stage):
            continue
        start = time.time()
        importlib.import_module(stage).apply(ctx)
        print(f'STAGE {ctx.p.i:02d} {stage} {time.time() - start:.1f} s', flush=True)
    return ctx


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ids', type=int, nargs='+', default=list(range(1, 25)))
    ap.add_argument('--only', nargs='+', choices=STAGES)
    ap.add_argument('--skip', nargs='+', choices=STAGES, default=[])
    ap.add_argument('--views', nargs='*', default=[])
    ap.add_argument('--folder', default='build', help='Subfolder of Saved/ShuangjinR2/review')
    ap.add_argument('--samples', type=int, default=48)
    ap.add_argument('--pixels', type=int, default=1440)
    ap.add_argument('--no-save', action='store_true')
    ap.add_argument('--scene', type=Path, help='Folder for the working .blend files')
    args = ap.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    studio.setup()
    for i in args.ids:
        ctx = build(i, args.only, args.skip)
        if not args.no_save:
            core.save(ctx, args.scene and args.scene / f'{i:02d}.blend')
        if args.views:
            import views
            views.shoot(ctx, args.views, args.folder, args.samples, args.pixels)


if __name__ == '__main__':
    main()
