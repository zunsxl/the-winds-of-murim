"""How much leg or skin one sees through the clothes: what a camera finds in front of a garment that ought to cover it.

    python -B check_seen.py ART [--workers 2] [--pictures DIR]

check.py writes the posed points of the finished figure to ART/seen/<asset>.npz. This reads every one of them, looks from eight
sides at eye height (8 degrees down) and writes ART/seen.json beside the other reports. It needs numpy and scipy, so not Blender's Python.
The measure is Costume's gaps.py: trousers or skin, never an arm, up to 12 mm in front of a garment, at least 9 mm inside its
edge, and the whole spot that hangs together with it. Slit annotations explain the measurement without reducing it.
Seen is the figure from the floor to 1.24 m. Ends of sashes are measured apart, because a leg may swing past them.

What covers is not a list of names. Until 27 December 2026 it was one, and pleats, wrapped skirts, gores and everything of 06 and 22
were never looked at. Now EVERY garment that hangs below the waist covers, and every garment that the settings call a coat, a sash
or a shell. Only what LEFT_OUT names does not, with the reason. An unknown piece is measured, never passed over. The report lists both.

The body part also holds what lies on the chest: a sculpted braid over the shoulder (21), a neck. That is no leg under hanging cloth.
What of it stands above the lower edge of the sash in the stance counts as "above_mm2" apart, without a limit. Trousers never do.

Where a hem swings up, one sees a leg below it and the far side of the skirt behind it, from inside. That is no fault. It counts
as "under_hem_mm2" apart: the camera then sees the inner side of the cloth that lies behind the leg. Which side of a cloth is the
outer one is decided once, in the stance, and holds in every pose, because in a stride a skirt wraps round the front leg.

Declared places, like cast/<NN>/head.json for the head: cast/<NN>/seen.json is a list of
    {"pose": "step_4", "view_degrees": 45, "piece": ["Trouser leg_r"], "through": ["Under panel front left"], "limit_mm2": 900, "why": "..."}
for a place that somebody has examined. A note covers that pose, view and its two neighbours, and the named pieces.
The report shows both the full area and the remainder outside those places. The raised floor uses the full area.
Only the owner can approve a slit. The existing coordinator notes carry no such approval.

Rows for the table: ROWS. Stance and walk have a limit. The long strides are only reported until the owner has decided.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
LIMIT = 300.                                               # mm2 in the worst single view, stance and walk
ROWS = {'stance_walk': 'Leg or skin seen through cloth, stance and walk, mm2', 'strides': 'Leg or skin seen through cloth, long strides, mm2'}
SIDES, DOWN = tuple(range(0, 360, 45)), 8.                 # degrees
WAIST = .55                                                # of the height: a garment that reaches lower than this hangs over the legs
PIXEL, WIDE = .0015, 1.24                                  # metres: one pixel, and the square that the camera sees
SKIM, WHOLE, EDGE = .012, .09, 6                           # metres in front of the cloth: surely, together with that, and pixels from its edge
ENDS = 'tail', ' end', 'tassel'                             # of a sash, unless a coat panel is called so ("Tail front left" of 04)
SMALL = .01                                                # square metres: a smaller piece covers no leg
LEFT_OUT = {                                               # garments below the waist that need not cover a leg, by a part of the name
    'lies on the leg itself': ('trouser', 'wrap top', 'ankle wrap', 'boot', 'garter'),
    'hangs in front of the cloth, narrow': ('cord', 'rope', 'strap', 'sling', 'tongue', 'thong', 'ring', 'chape'),
    'single strands': ('straw cape', 'fray'),
    'lies on another garment, which is measured': ('patch', 'mend', 'darn', 'stitches', 'lacing', 'edge', 'border', 'facing', 'gold', 'hem band', 'collar', 'rivet', 'hem line'),
    'a thing that is carried': ('case', 'coil', 'roll'),
    'belongs to an arm': ('sleeve', 'cuff'),
}


def write(path, i, joints, body, cloth, poses, sewn=None):
    """Save what look() needs: points by pose, triangles, the piece of each and whether it is leg or skin. body and cloth are parts of rig_skin.

    `sewn`: triangles of the body part that are a garment with a hem of its own, such as the cape of 23. They are no leg.
    """
    import rig_skin as skins
    import rig_weights as weights
    limb = ('upperarm', 'lowerarm', 'hand', 'thumb', 'index', 'middle', 'ring', 'pinky')
    reach = np.array([1. if n.startswith(limb) else .1 if n.startswith('clavicle') else 0. for n in joints])
    arm = (skins.dense(body.ids, body.w, len(joints)) @ reach)[body.tri].max(axis=1) > .3
    of = weights.names_of(cloth).astype(str)
    names, first, place = np.unique(of, return_index=True, return_inverse=True)
    small = np.isin(weights.kinds_of(cloth).astype(str)[first], ('fray', 'lace'))
    tri = cloth.tri[~small[place[cloth.tri[:, 0]]]]
    piece = place[tri[:, 0]] + 1
    leg = np.r_[False, np.char.startswith(names, 'Trouser')][piece]
    bare = ~arm if sewn is None else ~arm & ~sewn
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(path, i=i, tri=np.concatenate((body.tri, tri + len(body.v))).astype('i'), piece=np.r_[np.zeros(len(body.tri), int), piece].astype('i2'),
                        names=np.r_[['Body'], names], low=np.r_[bare, leg],
                        **{'at_' + k: np.concatenate((body.posed(m), cloth.posed(m))).astype('f') for k, m in poses.items()})


def declared(i):
    """The entries of cast/<NN>/seen.json with piece and through as lists. One with something missing or a wrong name of a pose stops the measure."""
    f = HERE / 'cast' / f'{i:02d}' / 'seen.json'
    rows = json.loads(f.read_text(encoding='utf-8')) if f.is_file() else []
    out = []
    for k, r in enumerate(rows):
        lost = [q for q in ('pose', 'view_degrees', 'piece', 'through', 'limit_mm2', 'why') if not r.get(q) and r.get(q) != 0]
        if lost or r['view_degrees'] not in SIDES or not r['pose'].startswith(('stance', 'walk', 'step_', 'stride_')) or set(r) - {'pose', 'view_degrees', 'piece', 'through', 'limit_mm2', 'why'}:
            raise SystemExit(f'cast/{i:02d}/seen.json, entry {k + 1}: it needs exactly pose, view_degrees (one of {SIDES}), piece, through, limit_mm2 and why {lost}')
        out.append({**r, **{q: [r[q]] if isinstance(r[q], str) else r[q] for q in ('piece', 'through')}})
    return out


def near_view(a, b):
    """The same of the eight views or one beside it."""
    return (a - b + 45) % 360 <= 90


def raster(p, tri, wide, high):
    """The nearest triangle of every pixel and its depth. p: screen x, screen y, depth, small is near."""
    ids, deep = np.full(wide * high, -1), np.full(wide * high, 1e9)
    a, b, c = p[tri].transpose(1, 0, 2)
    lo, hi = np.minimum(np.minimum(a, b), c), np.maximum(np.maximum(a, b), c)
    det = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1])
    k = np.flatnonzero((hi[:, 0] > 0) & (lo[:, 0] < wide - 1) & (hi[:, 1] > 0) & (lo[:, 1] < high - 1) & (abs(det) > 1e-9))
    x0, x1 = (np.clip(f(q[k, 0]), 0, wide - 1).astype(int) for f, q in ((np.floor, lo), (np.ceil, hi)))
    y0, y1 = (np.clip(f(q[k, 1]), 0, high - 1).astype(int) for f, q in ((np.floor, lo), (np.ceil, hi)))
    w, h = x1 - x0 + 1, y1 - y0 + 1
    n = w * h
    for part in np.array_split(np.arange(len(k)), max(1, int(n.sum() // 4e6) + 1)):
        t = np.repeat(part, n[part])
        o = np.arange(len(t)) - np.repeat(np.cumsum(n[part]) - n[part], n[part])
        x, y, q = x0[t] + o % w[t], y0[t] + o // w[t], k[t]
        u = ((x - a[q, 0]) * (c[q, 1] - a[q, 1]) - (c[q, 0] - a[q, 0]) * (y - a[q, 1])) / det[q]
        v = ((b[q, 0] - a[q, 0]) * (y - a[q, 1]) - (x - a[q, 0]) * (b[q, 1] - a[q, 1])) / det[q]
        m = (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6)
        z, at, q = (a[q, 2] + u * (b[q, 2] - a[q, 2]) + v * (c[q, 2] - a[q, 2]))[m], (y * wide + x)[m], q[m]
        s = np.lexsort((z, at))
        at, z, q = at[s], z[s], q[s]
        f = np.r_[True, at[1:] != at[:-1]][:len(at)]
        at, z, q = at[f], z[f], q[f]
        g = z < deep[at]
        deep[at[g]], ids[at[g]] = z[g], q[g]
    return ids.reshape(high, wide), deep.reshape(high, wide)


def settings(i):
    """The names of the garments that the settings of a person call a coat or a shell, and a sash."""
    made = json.loads((HERE / 'cast' / f'{i:02d}' / 'costume.json').read_text(encoding='utf-8')).get('garments', [])
    coat = [q[3] for g in made if g['kind'] == 'coat' for q in g['panels']] + [g['name'] for g in made if g['kind'] == 'shell' and 'name' in g]
    sash = [g['name'] for g in made if g['kind'] == 'sash' and 'name' in g]
    return coat, sash


def judge(name, area, high, coat, sash):
    """(2, 1 or 0 as in covers(), the reason why it is left out or None) for one piece. high: whether it ends above the waist."""
    small, starts = name.lower(), lambda some: any(name.startswith(q) for q in some)
    if starts(coat):
        return 2, None
    if any(q in small for q in ENDS):
        return 1, None
    if high and not starts(sash):
        return 0, 'ends above the waist' if area >= SMALL else None
    if reason := next((r for r, some in LEFT_OUT.items() if any(q in small for q in some)), None):
        return 0, reason
    return (0, 'smaller than 100 cm2') if area < SMALL else (2, None)


def covers(i, d):
    """(what each piece is, the reasons of what is left out). 2 covers, 1 is the end of a sash, 0 does not count.

    A name in the settings without cloth in the figure stops the measure: it would be blind there.
    """
    names, tri, piece, v = d['names'].astype(str), d['tri'], d['piece'], d['at_stance'] if 'at_stance' in d.files else d[next(k for k in d.files if k.startswith('at_'))]
    coat, sash = settings(i)
    lost = [q for q in coat + sash if not any(n.startswith(q) for n in names)]
    if lost:
        raise SystemExit(f'NO DATA for {i:02d}: the settings name garments that the figure does not have: {lost}')
    area = np.bincount(piece, .5 * np.linalg.norm(np.cross(v[tri[:, 1]] - v[tri[:, 0]], v[tri[:, 2]] - v[tri[:, 0]]), axis=1), len(names))
    floor, low = v[:, 2].min(), np.full(len(names), 9.)
    np.minimum.at(low, piece, v[tri][:, :, 2].min(axis=1))
    waist = floor + WAIST * (v[:, 2].max() - floor)
    kind, why = np.zeros(len(names), int), {}
    for k, n in enumerate(names):
        if k == 0 or not area[k]:
            continue                                        # the body part
        kind[k], reason = judge(n, area[k], low[k] > waist, coat, sash)
        if reason:
            why[n] = reason
    return kind, why


def through(low, cover, ids, deep, tri, piece, p, outer):
    """Pixels where something low lies in front of the outer side of a cover, away from the edge of that cover, the same for its
    inner side, and the cover of each pixel. outer: for each triangle whether the camera sees the outer side of its cloth."""
    from scipy import ndimage as nd
    far = np.flatnonzero(cover)
    size = ids.shape[0]
    none = np.zeros(ids.shape, bool)
    if not len(far):
        return none, none, np.zeros(ids.shape, int)
    back, z = raster(p, tri[far], size, size)
    near = piece[far][np.where(back >= 0, back, 0)]
    gap = z - deep
    here = (ids >= 0) & low[np.where(ids >= 0, ids, 0)] & (back >= 0) & (gap > 0)
    inner = np.zeros(ids.shape, bool)
    for k in np.unique(near[here]):
        inner |= nd.binary_erosion((back >= 0) & (near == k), iterations=EDGE)
    front = outer[far][np.where(back >= 0, back, 0)]
    out = []
    for side in (front, ~front):
        spot = here & side & inner & (gap < SKIM)
        # Where a leg goes far through, only the border of the spot lies close to the cloth. The whole spot is what one sees.
        lab, count = nd.label(here & side & (gap < WHOLE) & inner)
        start = np.bincount(lab[spot], minlength=count + 1)
        start[0] = 0
        out.append(spot | (start[lab] >= 3) & (lab > 0))
    return *out, near


@lru_cache(maxsize=2)
def above(f):
    """Triangles of the body part that stand above the lower edge of the sash in the stance."""
    d = np.load(f)
    v = d['at_stance' if 'at_stance' in d.files else next(k for k in d.files if k.startswith('at_'))]
    z = v[d['tri']][:, :, 2].mean(axis=1)
    return (d['piece'] == 0) & (z > belt(int(d['i']), d, v))


def belt(i, d, v):
    """Height of the lower edge of the sash. Its lowest twentieth is left out, because a sash hangs askew."""
    names, piece, tri = d['names'].astype(str), d['piece'], d['tri']
    _, sash = settings(i)
    mine = np.array([any(n == q or n.startswith(q + ' ') for q in sash) if sash else 'sash' in n.lower() for n in names])
    mine &= ~np.array([any(q in n.lower() for q in (*ENDS, 'knot')) for n in names])
    dots = np.unique(tri[mine[piece]])
    return float(np.quantile(v[dots, 2], .05)) if len(dots) else v[:, 2].min() + WAIST * (v[:, 2].max() - v[:, 2].min())


@lru_cache(maxsize=2)
def outward(f):
    """For every triangle whether its front looks away from the legs in the stance. The points of one layer of cloth agree on it,
    so the sides of a pleat follow the pleat."""
    d = np.load(f)
    tri, piece = d['tri'], d['piece']
    v = d['at_stance' if 'at_stance' in d.files else next(k for k in d.files if k.startswith('at_'))].astype('d')
    kind, _ = covers(int(d['i']), d)
    mine = tri[kind[piece] > 0]
    used, small = np.unique(mine, return_inverse=True)
    small, x = small.reshape(-1, 3), v[used]
    face = np.cross(x[small[:, 1]] - x[small[:, 0]], x[small[:, 2]] - x[small[:, 0]])
    n = np.zeros_like(x)
    for k in range(3):
        np.add.at(n, small[:, k], face)
    # The middle of the cloth by height, in steps of 2 cm.
    level = ((x[:, 2] - x[:, 2].min()) / .02).astype(int)
    heart = np.zeros((level.max() + 1, 2))
    for k in range(len(heart)):
        near = x[np.abs(level - k) <= 1, :2]
        heart[k] = .5 * (near.min(axis=0) + near.max(axis=0)) if len(near) else heart[k - 1]
    away = x[:, :2] - heart[level]
    much = (n[:, :2] * away).sum(axis=1) / np.maximum(np.linalg.norm(away, axis=1), 1e-9)
    weight = np.linalg.norm(n, axis=1) + 1e-15
    edge = np.concatenate((small[:, :2], small[:, 1:], small[:, [2, 0]]))
    a, b = np.concatenate((edge, edge[:, ::-1])).T
    for _ in range(40):
        much, weight = (q + np.bincount(a, q[b], len(q)) / np.maximum(np.bincount(a, minlength=len(q)), 1) for q in (much, weight))
        scale = weight.max()
        much, weight = much / scale, weight / scale
    out = np.ones(len(tri), bool)
    out[kind[piece] > 0] = much[small].sum(axis=1) > 0.
    return out


def look(job):
    """One pose from one side: mm2, the place of the largest spot and the pieces, for garments and for ends of sashes."""
    from scipy import ndimage as nd
    f, pose, side, folder = job
    d = np.load(f)
    v, tri, piece, names = d['at_' + pose].astype('d'), d['tri'], d['piece'], d['names'].astype(str)
    kind, _ = covers(int(d['i']), d)
    size = int(round(WIDE / PIXEL))
    a, e = np.radians(side), np.radians(DOWN)
    right, ahead = np.array([np.cos(a), np.sin(a), 0.]), np.array([-np.sin(a), np.cos(a), 0.])
    into, up = ahead * np.cos(e) - np.array([0., 0., np.sin(e)]), ahead * np.sin(e) + np.array([0., 0., np.cos(e)])
    floor = v[:, 2].min()
    waist = v[(v[:, 2] > floor + .68) & (v[:, 2] < floor + .88)].mean(axis=0)
    middle = np.array([waist[0], waist[1], floor + .5 * WIDE])
    q = v - middle
    p = np.c_[q @ right / PIXEL + size / 2, size / 2 - q @ up / PIXEL, q @ into]
    ids, deep = raster(p, tri, size, size)
    out = {'pose': pose, 'side': side}
    normal = np.cross(v[tri[:, 1]] - v[tri[:, 0]], v[tri[:, 2]] - v[tri[:, 0]])
    outer = ((normal @ into) < 0.) == outward(f)            # the camera sees this side of each triangle

    for tag, mine in (('cloth', kind == 2), ('ends', kind == 1)):
        spot, under, near = through(d['low'], mine[piece], ids, deep, tri, piece, p, outer)
        high = spot & above(f)[np.where(ids >= 0, ids, 0)]
        spot &= ~high
        row = {'mm2': round(float(spot.sum()) * 1e6 * PIXEL ** 2), 'above_mm2': round(float(high.sum()) * 1e6 * PIXEL ** 2), 'under_hem_mm2': round(float(under.sum()) * 1e6 * PIXEL ** 2)}
        if tag == 'cloth':
            # What cast/<NN>/seen.json declares for this pose and view. A spot over its own limit is not declared any more.
            rest, row['declared'] = spot.copy(), []
            for k, r in enumerate(declared(int(d['i']))):
                if r['pose'] != pose or not near_view(side, r['view_degrees']):
                    continue
                known = rest & np.isin(names[piece[np.where(ids >= 0, ids, 0)]], r['piece']) & np.isin(names[near], r['through'])
                much = round(float(known.sum()) * 1e6 * PIXEL ** 2)
                if much:
                    row['declared'].append({'entry': k, 'mm2': much, 'over': much > r['limit_mm2']})
                    if much <= r['limit_mm2']:
                        rest &= ~known
            row['counts_mm2'] = round(float(rest.sum()) * 1e6 * PIXEL ** 2)
        if row['mm2']:
            lab, count = nd.label(spot, structure=np.ones((3, 3)))
            big = lab == 1 + np.argmax(np.bincount(lab[spot])[1:])
            y, x = np.nonzero(big)
            at = middle + ((x - size / 2) * PIXEL)[:, None] * right + ((size / 2 - y) * PIXEL)[:, None] * up + deep[big][:, None] * into
            what, on = (np.bincount(k).argmax() for k in (piece[ids[big]], near[big]))
            row.update(largest_mm2=round(float(big.sum()) * 1e6 * PIXEL ** 2), at=at.mean(axis=0).round(3).tolist(), piece=str(names[what]), through=str(names[on]))
        out[tag] = row
        if folder and (row['mm2'] or row['under_hem_mm2']) and tag == 'cloth':
            from PIL import Image
            n = np.cross(v[tri[:, 1]] - v[tri[:, 0]], v[tri[:, 2]] - v[tri[:, 0]])
            light = .35 + .65 * abs(n @ into) / np.maximum(np.linalg.norm(n, axis=1), 1e-15)
            tone = np.where(d['low'][:, None], (225, 170, 130), np.where((kind == 2)[piece][:, None], (120, 135, 165), (150, 150, 130)))
            im = np.full((size, size, 3), 60.)
            im[ids >= 0] = (tone * light[:, None])[ids[ids >= 0]]
            im[spot], im[under] = (255, 0, 0), (255, 220, 0)
            Path(folder).mkdir(parents=True, exist_ok=True)
            Image.fromarray(im.astype('uint8')).save(Path(folder) / f'{Path(f).stem}_{pose}_{side:03d}.png')
    return out


def worst(rows, tag):
    r = max(rows, key=lambda q: q[tag]['mm2'])
    return {**{k: v for k, v in r[tag].items() if k != 'declared'}, 'pose': r['pose'], 'view_degrees': r['side']}


def accepted(i, rows):
    """For the report: every declared entry of a person with the most it covers in these views, and the entries that find nothing."""
    out = []
    for k, r in enumerate(declared(i)):
        found = [(q['mm2'], q['over'], row['side']) for row in rows for q in row['cloth'].get('declared', []) if q['entry'] == k]
        most = max(found, default=(0, False, None))
        out.append({**r, 'mm2': most[0], 'seen_from': most[2], 'over_its_limit': most[1], **({} if found else {'note': 'nothing there any more'})})
    return out


def within_limit(row):
    """Compare the full area with the raised floor, including any annotated slits."""
    return row['stance_walk']['mm2'] <= LIMIT


def measure(f, folder=None, workers=2):
    d = np.load(f)
    poses = [k[3:] for k in d.files if k.startswith('at_')]
    with ProcessPoolExecutor(workers) as pool:
        rows = list(pool.map(look, [(str(f), p, s, folder) for p in poses for s in SIDES]))
    parts = {'stance_walk': [r for r in rows if not r['pose'].startswith('stride')], 'strides': [r for r in rows if r['pose'].startswith('stride')]}
    out = {'asset': Path(f).stem, 'limit_mm2': LIMIT,
           'seen_sha256': hashlib.sha256(Path(f).read_bytes()).hexdigest()}
    for k, some in parts.items():
        out[k] = {**worst(some, 'cloth'), 'ends_of_sashes': worst(some, 'ends')}
        out[k].pop('counts_mm2')
        most = max(some, key=lambda q: q['cloth']['counts_mm2'])        # without what is declared, its own worst view
        if k == 'stance_walk':
            out[k]['counts_mm2'], out[k]['counts_in'] = most['cloth']['counts_mm2'], {'pose': most['pose'], 'view_degrees': most['side']}
        hem = max(some, key=lambda q: q['cloth']['under_hem_mm2'])      # its own largest value, not that of the view above
        out[k].update(under_hem_mm2=hem['cloth']['under_hem_mm2'], under_hem_in={'pose': hem['pose'], 'view_degrees': hem['side']})
        out[k].pop('above_mm2', None)
    out['above_waist_mm2'] = max(({'mm2': r['cloth']['above_mm2'], 'pose': r['pose'], 'view_degrees': r['side']} for r in rows), key=lambda q: q['mm2'])
    out['by_pose_mm2'] = {p: max(r['cloth']['mm2'] for r in rows if r['pose'] == p) for p in poses}
    names, (kind, why) = d['names'].astype(str), covers(int(d['i']), d)
    out['covers'], out['ends'], out['left_out'] = (sorted(names[kind == 2].tolist()), sorted(names[kind == 1].tolist()), {str(n): r for n, r in sorted(why.items())})
    if not out['covers']:
        raise SystemExit(f'NO DATA for {out["asset"]}: nothing on this figure covers the legs')
    if known := accepted(int(d['i']), rows):
        out['declared'] = known
    out['passed'] = within_limit(out)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('art', type=Path)
    ap.add_argument('--workers', type=int, default=2)
    ap.add_argument('--pictures')
    args = ap.parse_args()
    files = sorted((args.art / 'seen').glob('*.npz'))
    if not files:
        raise SystemExit(f'NO DATA: {args.art / "seen"} holds no figure')
    rows = [measure(f, args.pictures, args.workers) for f in files]
    (args.art / 'seen.json').write_text(json.dumps({'limit_mm2': LIMIT, 'rows': ROWS, 'residents': rows}, indent=1) + '\n', encoding='utf-8', newline='\n')
    for r in rows:
        print('ok   ' if r['passed'] else 'FAIL ', r['asset'], json.dumps({k: r[k] for k in ROWS}))
        for q in r.get('declared', []):
            print(f"      declared: {q['mm2']} of {q['limit_mm2']} mm2{' OVER ITS LIMIT, it counts' if q['over_its_limit'] else ''}, {q['pose']} from {q['view_degrees']}, {q.get('note') or q['why']}")
    sys.exit(not all(r['passed'] for r in rows))


if __name__ == '__main__':
    main()
