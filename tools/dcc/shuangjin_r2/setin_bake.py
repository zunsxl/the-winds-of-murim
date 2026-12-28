"""Set-in after a bake: a private bake of one person, of which only named places go into finished maps.

    python -B setin_bake.py 14 --out FOLDER --rim collar:3
    python -B setin_bake.py 22 --out FOLDER --rim shirt:3 --keep-box -9 9 -9 .012 -9 9
    python -B setin_bake.py 17 --out FOLDER --old settings_before.json --tube .026 -.023 1.299 .052 .008 1.36 .022

A plain bake.py run lays every map down afresh. Use this one when only an edge is wrong and the rest is accepted.
Afterwards run setin_cure.py and setin_dye.py, in this order, with FOLDER as the first base.

--rim CLOTH:MM   At full size narrow slivers beside a cloth lose the vote of the labels and keep old paint. Those within
                 MM of that cloth whose old paint is no skin become that cloth.
--old FILE       The settings before a change in cast/<NN>/surface.json. The texels whose label differs are set in.
--full           Runs all three painters. Needed when cloth becomes skin. Without it the face step and the hair step are
                 left out, and hair painted on cloth is lost inside the places: setin_check.py finds that.
--tube, --keep-box   Nothing changes outside: a line and its radius, or x0 x1 y0 y1 z0 z1. Metres in the bind pose.

New up to 6 mm around a place, unchanged beyond 10 mm. The face maps and the thread coordinates stay as they are.
"""
import argparse
import importlib
import json
from pathlib import Path
import shutil
import tempfile

import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from scipy.spatial import cKDTree

import bake
import core
import surface_maps
import surface_parts as parts
from setin_dye import ease
from surface_atlas import Atlas


def fleshy(rgb):
    """Old paint that looks like skin, from linear colours."""
    c = parts.lab(rgb)
    wide = np.hypot(c[:, 1], c[:, 2])
    return (c[:, 1] > 3.5) & (c[:, 2] > .55 * c[:, 1]) & (wide > np.clip(.38 * c[:, 0], 7., 17.)), c[:, 0]


def with_slivers(vote, names, rims, given):
    """The label step of the bake, with slivers beside some garments given to them. `given` collects the texels."""
    def refine(coarse, label, fine, count):
        out = vote(coarse, label, fine, count)
        skin, light = fleshy(parts.linear(fine.take(parts.pinned(fine.mesh.p, 'D', fine.size))))
        for name, far in rims:
            n = names.index(name)
            k = np.flatnonzero((out == names.index('head')) & ~skin & (light > 16))
            near = cKDTree(coarse.P[label == n]).query(fine.P[k], distance_upper_bound=far / 1000.)[0]
            k = k[np.isfinite(near)]
            out[k] = n
            given.append(fine.P[k])
            print(f'slivers given to {name}: {len(k)} texels', flush=True)
        return out
    return refine


def private(p, base, folder, full):
    """Bake into `folder`, on a copy of `base`, and leave the live maps and thread coordinates alone."""
    (folder / p.key).mkdir(parents=True)
    for f in [*core.MAPS.glob('*.png'), *core.MAPS.glob('*.json')]:
        shutil.copy2(f, folder / f.name)
    for f in (base / p.key).glob('*.png'):
        shutil.copy2(f, folder / p.key / f.name)
    core.MAPS, surface_maps.GRAIN = folder, folder / 'grain'
    if full:
        core.seed_maps(p, force=True)
    for step in bake.STEPS if full else ('surface_maps',):
        importlib.import_module(step).bake(p)


def merge(p, mesh, base, new, out, places, allowed):
    """Lay the new maps over the old ones near `places`, soft from 6 to 10 mm."""
    tree, weight = cKDTree(places), {}
    out.mkdir(parents=True, exist_ok=True)
    for f in sorted((base / p.key).glob('*.png')):
        if '_Face_' in f.name:
            shutil.copyfile(f, out / f.name)
            continue
        old, fresh = Image.open(f), Image.open(new / p.key / f.name)
        n = old.width
        if n not in weight:
            atlas = Atlas(mesh, n)
            far = tree.query(atlas.P, distance_upper_bound=.011)[0]
            w = ease(.010, .006, np.where(np.isfinite(far), far, 1.)) * allowed(atlas.P)
            gap = ndi.distance_transform_edt(atlas.at.reshape(n, n) < 0, return_distances=False, return_indices=True)
            weight[n] = atlas.image(w.astype('f'))[tuple(gap)][..., None]
        a, b, w = np.asarray(old).astype('f'), np.asarray(fresh).astype('f'), weight[n]
        done = np.rint(a + (b - a) * w)
        if f.stem.endswith('_N'):       # two mixed normals are shorter than one
            mixed = ((w > 0) & (w < 1))[..., 0]
            v = done[mixed] / 127.5 - 1.
            done[mixed] = np.rint((v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-6) + 1.) * 127.5)
        Image.fromarray(np.clip(done, 0, 255).astype('u1'), old.mode).save(out / f.name, compress_level=3)
        print(f'{f.name}: {(np.abs(done - a).max(-1) > 0).mean():.3%} changed', flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('id', type=int)
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--base', type=Path, default=core.MAPS)
    ap.add_argument('--old', type=Path)
    ap.add_argument('--rim', action='append', default=[])
    ap.add_argument('--full', action='store_true')
    ap.add_argument('--tube', type=float, nargs=7, action='append', default=[])
    ap.add_argument('--keep-box', type=float, nargs=6)
    args = ap.parse_args()
    p, live = core.person(args.id), core.settings
    mesh, coarse, _, names, label = parts.parts(args.id, surface_maps.LABELS)
    places = []
    if args.old:
        before = json.loads(args.old.read_text(encoding='utf-8'))
        core.settings = lambda i, domain, default=None: before if domain == 'surface' else live(i, domain, default)
        places.append(coarse.P[parts.parts(args.id, surface_maps.LABELS)[4] != label])
        core.settings = live
    rims = [(r.split(':')[0], float((r.split(':') + [3])[1])) for r in args.rim]
    if rims:
        surface_maps.refine = with_slivers(surface_maps.refine, names, rims, places)

    def allowed(P):
        ok = np.ones(len(P), bool)
        if args.tube:
            ok[:] = False
        for a, b, r in ((np.array(t[:3]), np.array(t[3:6]), t[6]) for t in args.tube):
            s = np.clip((P - a) @ (b - a) / ((b - a) @ (b - a)), 0., 1.)
            ok |= np.linalg.norm(P - a - s[:, None] * (b - a), axis=1) < r
        if args.keep_box:
            low, high = np.array(args.keep_box).reshape(3, 2).T
            ok &= ((P > low) & (P < high)).all(1)
        return ok

    bake.polite()
    with tempfile.TemporaryDirectory(dir=core.WORK) as folder:
        private(p, args.base, Path(folder) / 'maps', args.full)
        places = np.concatenate(places) if places else np.zeros((0, 3))
        if not len(places):
            raise SystemExit('Nothing to set in: give --rim or --old')
        merge(p, mesh, args.base, Path(folder) / 'maps', args.out / p.key, places, allowed)


if __name__ == '__main__':
    main()
