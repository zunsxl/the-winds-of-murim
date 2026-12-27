"""What hair_maps.py may never touch, tested on real maps. Python 3.12, no Blender.

    python -B check_hair_maps.py --ids 19 9 --base DIR     maps after the face step in DIR/<Key>, as face_maps.bake leaves them
    python -B check_hair_maps.py                           everybody. Without --base the face step runs first, half a minute each

Works in a private folder and compares the maps before and after the hair step, on both charts and all four maps:

nostrils, lips  every texel inside keeps its value, and so does the underside of the nose between the nostrils
other pieces    no texel changes on a triangle that the step does not paint. Its gutter once drew a dark line there

The exit code is 1 on any fault.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import shutil
import sys
import tempfile

import numpy as np
from PIL import Image

import core
import face_chart
import hair_groom
import hair_maps
import hair_mesh
from finish import raster


def read(folder, p, face, tag):
    name = f"T_SJ2_{p.key}{'_Face' if face else ''}_{tag}.png"
    return np.asarray(Image.open(folder / p.key / name)).astype('i2')


def nostril_or_lip(p, places):
    """Texels right on them: 1 for a nostril, 2 for the lips."""
    unit = p.height*face_chart.WINDOW/face_chart.UNITS*1000.
    x, y = places[:, 0]/unit+128., 128.-places[:, 2]/unit
    kind = np.zeros(len(places), 'i')
    for cx, cy, wide, _ in hair_maps.NOSTRILS[p.i-1]:
        kind[np.hypot((x-cx)/(wide*1.1+1.), (y-cy)/(2.6+.16*wide)) < 1.] = 1
    (ax, ay, *_), (bx, by, *_) = sorted(n[:4] for n in hair_maps.NOSTRILS[p.i-1])
    kind[(x > ax) & (x < bx) & (y > (ay+by)/2.-7.) & (places[:, 1] < 10.)] = 1
    left, right, seam, above, below, _ = face_chart.LIPS[p.i]
    line = np.interp(x, np.linspace(left, right, len(seam)), seam)
    full = np.sqrt(np.maximum(0., 1.-((x-(left+right)/2.)/((right-left)*.49))**2))
    kind[(full > .15) & (y > line-above*full) & (y < line+below*full)] = 2
    return np.where(places[:, 1] < 45., kind, 0)


def test(job):
    i, base = job
    p = core.person(i)
    if not core.settings(i, 'hair'):
        return i, 'no hair settings', []
    with tempfile.TemporaryDirectory(prefix='hair_maps_test_', dir=core.WORK / 'hair') as folder:
        before, core.MAPS = Path(folder) / 'before', Path(folder) / 'after'
        if base:
            shutil.copytree(base / p.key, core.MAPS / p.key)
        else:
            import face_maps
            core.seed_maps(p, force=True)
            face_maps.bake(p)
        shutil.copytree(core.MAPS, before)
        painted, texels = {}, hair_maps.texels

        def note(body, face, tri, uv, size, chart):
            painted[face] = chart
            return texels(body, face, tri, uv, size, chart)
        hair_maps.texels = note
        hair_maps.bake(p)
        hair_maps.texels = texels
        mesh, faults = hair_mesh.load(i), []
        for face in (False, True):
            if face not in painted:
                continue
            own = mesh['slot'] == int(face)
            for tag in core.TAGS:
                a, b = (read(f, p, face, tag) for f in (before, core.MAPS))
                moved = np.abs(a-b).max(2) if a.ndim == 3 else np.abs(a-b)
                size, count = len(a), {1: 0, 2: 0, 3: 0}
                for part, chosen in ((True, own & painted[face]), (False, own & ~painted[face])):
                    uv = mesh['uv'][chosen].astype('d')*[size, -size]+[-.5, size-.5]
                    corner = mesh['v'][mesh['tri'][chosen]].astype('d')
                    for j, r, c, w in raster(uv, size):
                        hit = moved[r, c] > 0
                        if part:
                            hit &= moved[r, c] > 1
                            kind = nostril_or_lip(p, np.einsum('ijk,ij->ik', corner[j[hit]], w[hit]))
                            count[1] += int((kind == 1).sum())
                            count[2] += int((kind == 2).sum())
                        else:
                            # Texels on a shared edge belong to both pieces.
                            count[3] += int((hit & (w.min(1) > .08)).sum())
                for k, name in ((1, 'nostrils'), (2, 'lips'), (3, 'other pieces')):
                    if count[k]:
                        faults.append(f"{name}: {count[k]} texels of {'Face_' if face else ''}{tag}")
        return i, '', faults


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--ids', type=int, nargs='+', default=list(range(1, 25)))
    ap.add_argument('--base', type=Path, help='Maps after the face step, one folder per person')
    ap.add_argument('--workers', type=int, default=3)
    args = ap.parse_args()
    bad = False
    with ProcessPoolExecutor(min(args.workers, len(args.ids))) as pool:
        for i, note, faults in pool.map(test, [(i, args.base and args.base.resolve()) for i in args.ids]):
            bad |= bool(faults)
            print(f'{i:02d}', 'FAIL  ' + ', '.join(faults) if faults else 'ok  ' + note, flush=True)
    sys.exit(bad)


if __name__ == '__main__':
    main()
