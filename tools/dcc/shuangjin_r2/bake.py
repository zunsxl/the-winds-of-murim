"""Bake the working maps of each person. Python 3.12, no Blender.

    python -B bake.py --ids 10 19 24 [--only surface_maps] [--workers 4]

Order: pinned maps, then face_maps, surface_maps and hair_maps. Each module
offers bake(p) and rewrites files in core.MAPS / p.key. Every run starts from
the pinned maps, so results never depend on an earlier run.
"""
import argparse
import ctypes
from concurrent.futures import ProcessPoolExecutor
import importlib
import time

import core

STEPS = ('face_maps', 'surface_maps', 'hair_maps')


def polite():
    """Below normal priority, because other work shares this computer."""
    ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1), 0x4000)


def one(job):
    i, only = job
    p = core.person(i)
    start = time.time()
    core.seed_maps(p, force=True)
    done = []
    for step in STEPS:
        if (only and step not in only) or not core.owns(step):
            continue
        importlib.import_module(step).bake(p)
        done.append(step)
    return f'{p.i:02d} {p.key}: {", ".join(done) or "pinned maps only"} in {time.time() - start:.0f} s'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ids', type=int, nargs='+', default=list(range(1, 25)))
    ap.add_argument('--only', nargs='+', choices=STEPS)
    ap.add_argument('--workers', type=int, default=3)
    args = ap.parse_args()
    jobs = [(i, args.only) for i in args.ids]
    with ProcessPoolExecutor(min(args.workers, len(jobs)), initializer=polite) as pool:
        for line in pool.map(one, jobs):
            print(line, flush=True)


if __name__ == '__main__':
    main()
