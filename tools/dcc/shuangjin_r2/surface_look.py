"""A quick lit look at the body maps without a renderer. It finds faults and approves nothing.

    python -B surface_look.py out.jpg --id 19 --maps folder --box front:-0.3:0.9:0.3:1.45 [--lamps -60 60]

One lamp and a soft sky, no cast shadows. The weave tiles are blended by CLS
as Unreal will do it, so folds, weave and metal can be judged between bakes.
"""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image

import core
from surface_atlas import VIEWS, Mesh, project
from surface_parts import linear, srgb
from tiles import smooth

WEAVES = ('Hemp', 'Silk', 'Leather', 'Quilt')


def load(folder, p, tag, face=False, mode='RGB'):
    name = core.map_path(p, tag, face).name
    path = folder / name
    if not path.is_file():
        path = core.map_path(p, tag, face)
    if not path.is_file():
        path = core.PINNED_STAGE / 'Textures' / p.key / name.replace('T_SJ2_', 'T_SJ_')
    return np.asarray(Image.open(path).convert(mode), 'f') / 255. if path.is_file() else None


def sample(a, uv):
    n = a.shape[0]
    x, y = uv[:, 0] * n - .5, (1 - uv[:, 1]) * n - .5
    i, j = np.floor(x).astype('i'), np.floor(y).astype('i')
    p, q = (x - i)[:, None].astype('f'), (y - j)[:, None].astype('f')
    w = lambda r, c: a[r % n, c % n]
    return (w(j, i) * (1 - p) + w(j, i + 1) * p) * (1 - q) + (w(j + 1, i) * (1 - p) + w(j + 1, i + 1) * p) * q


def tile(name, tag, mm):
    """A tile shrunk to about the size of one sample."""
    width = json.loads((core.MAPS / 'tiles.json').read_text(encoding='utf-8'))[name]['width_m']
    im = Image.open(core.MAPS / f'T_SJ2_{name}_{tag}.png').convert('RGB')
    n = int(np.clip(2 ** np.round(np.log2(width * 1000 / mm)), 32, im.width))
    return width, np.asarray(im.resize((n, n), Image.BOX), 'f') / 255.


def surface(mesh, folder, view, box, scale):
    owner, bary, *_ = project(mesh, view, scale, window=box)
    hit = owner >= 0
    t, b = owner[hit], bary[hit]
    p = mesh.p
    uv = np.einsum('ij,ijk->ik', b, mesh.uv[t]).astype('f')
    keep = {}
    for tag in ('D', 'N', 'ORM', 'MSK'):
        body, face = load(folder, p, tag), load(folder, p, tag, True)
        out = sample(body, uv)
        on = mesh.slot[t] == 1
        out[on] = sample(face, uv[on])
        keep[tag] = out
    normal = np.einsum('ij,ijk->ik', b, mesh.normal[t])
    a, q, c = np.moveaxis(mesh.v[mesh.tri[t]], 1, 0)
    u, v, w = np.moveaxis(mesh.uv[t], 1, 0)
    s, r = v - u, w - u
    det = s[:, 0] * r[:, 1] - s[:, 1] * r[:, 0]
    det = np.where(abs(det) < 1e-14, 1e-14, det)[:, None]
    tangent = ((q - a) * r[:, 1:] - (c - a) * s[:, 1:]) / det
    bump = keep['N'] * 2 - 1
    detail_file = core.WORK / 'surface' / 'grain' / f'{p.i:02d}.npz'
    cls = load(folder, p, 'CLS', mode='RGBA')
    albedo, rough = linear(keep['D']), keep['ORM'][:, 1].copy()
    def frame(n, along):
        along = along - n * np.einsum('ij,ij->i', n, along)[:, None]
        along /= np.maximum(np.linalg.norm(along, axis=1, keepdims=True), 1e-9)
        return along, np.cross(n, along)
    if cls is not None and detail_file.is_file():
        with np.load(detail_file) as data:
            at = np.full(len(mesh.tri), -1)
            at[mesh.body] = np.arange(mesh.body.sum())
            corner = data['detail'][np.maximum(at[t], 0)]
        cloth = np.einsum('ij,ijk->ik', b, corner) * .1
        weight = sample(cls, uv) * (mesh.slot[t] == 0)[:, None]
        g1, g2 = corner[:, 1] - corner[:, 0], corner[:, 2] - corner[:, 0]
        d2 = g1[:, 0] * g2[:, 1] - g1[:, 1] * g2[:, 0]
        d2 = np.where(abs(d2) < 1e-14, 1e-14, d2)[:, None]
        weft = ((q - a) * g2[:, 1:] - (c - a) * g1[:, 1:]) / d2
        n = normal / np.linalg.norm(normal, axis=1, keepdims=True)
        t1, b1 = frame(n, weft)
        t0, b0 = frame(n, tangent)
        for k, name in enumerate(WEAVES):
            width, nm = tile(name, 'N', 1000. / scale)
            _, dm = tile(name, 'D', 1000. / scale)
            _, om = tile(name, 'ORM', 1000. / scale)
            q2 = cloth / width
            slope = sample(nm, q2) * 2 - 1
            slope = slope[:, :2] / np.maximum(slope[:, 2:], .2)
            world = t1 * slope[:, :1] + b1 * slope[:, 1:]
            wk = weight[:, k:k + 1]
            bump[:, 0] += (wk[:, 0] * np.einsum('ij,ij->i', world, t0))
            bump[:, 1] += (wk[:, 0] * np.einsum('ij,ij->i', world, b0))
            tint = linear(sample(dm, q2))
            albedo = albedo * (1 + wk * (tint / linear(dm).mean((0, 1)) - 1))
            rough += weight[:, k] * (sample(om, q2)[:, 1] - om[..., 1].mean())
    n = normal / np.linalg.norm(normal, axis=1, keepdims=True)
    t0, b0 = frame(n, tangent)
    n = n * bump[:, 2:] + t0 * bump[:, :1] + b0 * bump[:, 1:2]
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    return hit, n, albedo, np.clip(rough, .1, 1), keep['ORM'][:, 2], keep['ORM'][:, 0]


def light(view, hit, n, albedo, rough, metal, ao, azimuth, height=38., ground=.16):
    right, away = (np.array(a, 'd') for a in VIEWS[view])
    eye = away
    a, e = np.radians(azimuth), np.radians(height)
    lamp = right * np.sin(a) * np.cos(e) + away * np.cos(a) * np.cos(e) + np.array([0, 0, np.sin(e)])
    half = lamp + eye
    half /= np.linalg.norm(half)
    nl, nh, nv = np.clip(n @ lamp, 0, 1), np.clip(n @ half, 0, 1), np.clip(n @ eye, .05, 1)
    r2 = rough**4
    d = r2 / (np.pi * (nh**2 * (r2 - 1) + 1)**2)
    k = (rough + 1)**2 / 8
    g = nl / (nl * (1 - k) + k + 1e-5) * nv / (nv * (1 - k) + k)
    f0 = .04 * (1 - metal[:, None]) + albedo * metal[:, None]
    fresnel = f0 + (1 - f0) * (1 - np.clip(lamp @ half, 0, 1))**5
    direct = 3.3 * nl[:, None] * albedo * (1 - metal[:, None]) + 3.3 * np.pi * (d * g / (4 * nv))[:, None] * fresnel
    # A sky with a bright window overhead stands in for reflections.
    mirror = 2 * n * (n @ eye)[:, None] - eye
    blur = .15 + .85 * rough
    sky = lambda q, b: .30 + .55 * smooth(-.6 * b - .1, .6 * b + .5, q[:, 2]) + .8 * smooth(.95 - .9 * b, 1., q @ lamp)
    ambient = .62 * (.45 + .55 * (.5 + .5 * n[:, 2:])) * albedo * (1 - metal[:, None]) * np.array([.86, .94, 1.06])
    edge = f0 + (np.maximum(1 - rough[:, None], f0) - f0) * (1 - nv[:, None])**5
    ambient = ambient + .62 * sky(mirror, blur)[:, None] * edge * (1 - .45 * rough[:, None])
    c = (direct * (.55 + .45 * ao[:, None]) + ambient * ao[:, None]) * 1.15
    c = c * (1 + c / 9) / (1 + c)
    out = np.full((*hit.shape, 3), ground, 'f')
    out[hit] = c
    return out


def look(i, folder, view, box, lamps, scale, over=2, **kw):
    mesh = Mesh(i)
    parts = surface(mesh, Path(folder), view, box, scale * over)
    out = []
    for lamp in lamps:
        c = light(view, *parts, lamp, **kw)
        h, w = (c.shape[0] // over) * over, (c.shape[1] // over) * over
        c = c[:h, :w].reshape(h // over, over, w // over, over, 3).mean((1, 3))
        out.append(Image.fromarray((srgb(c) * 255).astype('uint8')))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('dest', type=Path)
    ap.add_argument('--id', type=int, required=True)
    ap.add_argument('--maps', nargs='+', default=['first', 'now'], help='Folders with T_SJ2 maps, "first" or "now"')
    ap.add_argument('--box', required=True, help='view:x0:z0:x1:z1 in the printed coordinates')
    ap.add_argument('--lamps', type=float, nargs='+', default=[-55.])
    ap.add_argument('--scale', type=int, default=1470, help='Pixels per metre. 1470 matches the torso view')
    args = ap.parse_args()
    view, *box = args.box.split(':')
    p = core.person(args.id)
    ims = []
    for name in args.maps:
        folder = {'first': core.WORK / 'none', 'now': core.MAPS / p.key}.get(name) or Path(name) / p.key
        if name == 'first':
            folder = pinned_copy(p)
        ims += look(args.id, folder, view, [float(b) for b in box], args.lamps, args.scale)
    out = Image.new('RGB', (sum(m.width + 6 for m in ims), max(m.height for m in ims)))
    x = 0
    for m in ims:
        out.paste(m, (x, 0))
        x += m.width + 6
    args.dest.parent.mkdir(parents=True, exist_ok=True)
    out.save(args.dest, quality=94)


def pinned_copy(p):
    """The first pass under R2 names, for side by side looks."""
    import shutil
    folder = core.WORK / 'surface' / 'first' / p.key
    for face in (False, True):
        for tag in core.TAGS:
            dest = folder / core.map_path(p, tag, face).name
            if not dest.is_file():
                dest.parent.mkdir(parents=True, exist_ok=True)
                part = '_Face' if face else ''
                shutil.copyfile(core.PINNED_STAGE / 'Textures' / p.key / f'T_SJ_{p.key}{part}_{tag}.png', dest)
    return folder


if __name__ == '__main__':
    main()
