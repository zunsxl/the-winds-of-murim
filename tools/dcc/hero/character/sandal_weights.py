"""Seat the sandals on the feet. Cleared by the owner on 26 December 2026 for skin weights only.

In the pinned study the heel, the back straps and the sole under them follow the shin, so no planted heel can stay down
when the ankle bends. Here the shin's share fades out just above the ankle strap and the foot takes what it gives up.
Shape, UVs, slots and textures stay as approved, and no other joint's weight changes. Run after hair_weights.py.

  python tools/dcc/hero/character/sandal_weights.py             add the weights to the rig data
  python tools/dcc/hero/character/sandal_weights.py --report    also measure the heel against a rigid foot
"""
import json
import sys

import numpy as np

from regions import ROOT, WORK, load, smooth

REPORT = ROOT / 'ArtSource/Characters/HuaYanHero/sandal_check.json'

STRAP, SHIN = .094, .150  # metres above the floor. The ankle strap sits at .094 to .116
ANGLES = (-20., 20., 35.)
SIDES = (('l', 1.), ('r', -1.))


def seat(v, weights, names):
    new = weights.copy()
    share = smooth(STRAP, SHIN, v[:, 2])
    for side, sign in SIDES:
        shin, foot = (names.index(f'{joint}_{side}') for joint in ('calf_twist_01', 'foot'))
        here = (v[:, 0] * sign > 0.) & (v[:, 2] < SHIN)
        total = weights[:, shin] + weights[:, foot]
        kept = np.minimum(weights[:, shin], share * total)
        kept = np.where(kept < 1e-4, 0., kept)
        new[here, foot] = (total - kept)[here]
        new[here, shin] = kept[here]
    return new, (np.abs(new - weights) > 1e-7).any(1)


def turn(degrees):
    c, s = np.cos(np.radians(degrees)), np.sin(np.radians(degrees))
    return np.array([[1., 0., 0.], [0., c, -s], [0., s, c]])


def bend(v, weights, names, side, ankle, toe=0.):
    """Bend the shin over a foot that stays still, and lift the heel over the toes by `toe` degrees."""
    heads = {'foot': np.array([0., .0164, .0952]), 'ball': np.array([0., -.0886, .0295])}
    moves = {f'ball_{side}': (turn(toe), heads['ball'])}
    for joint in ('calf_twist_01', 'calf_twist_02', 'calf'):
        moves[f'{joint}_{side}'] = (turn(ankle), heads['foot'])
    out = v * weights.sum(1, keepdims=True)
    for name, (matrix, pivot) in moves.items():
        moved = (v - pivot) @ matrix.T + pivot
        out += weights[:, [names.index(name)]] * (moved - v)
    return out


def report(v, tri, old, new, names):
    rows = {}
    for side, sign in SIDES:
        mine = v[:, 0] * sign > 0.
        heel = mine & (v[:, 2] < .035) & (v[:, 1] > .0164)
        strap = mine & (v[:, 2] > STRAP) & (v[:, 2] < .116)
        faces = tri[(mine & (v[:, 2] < .30))[tri].all(1)]
        ends = np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]])
        rest = np.linalg.norm(v[ends[:, 0]] - v[ends[:, 1]], axis=1)
        long = rest > 5e-4
        for angle in ANGLES:
            row = {}
            for key, weights in (('before', old), ('after', new)):
                posed = bend(v, weights, names, side, angle)
                off = np.linalg.norm(posed - v, axis=1) * 100.
                ratio = np.linalg.norm(posed[ends[:, 0]] - posed[ends[:, 1]], axis=1)[long] / rest[long]
                row[key] = dict(heelMeanCm=round(float(off[heel].mean()), 3), heelMaxCm=round(float(off[heel].max()), 3),
                                strapMeanCm=round(float(off[strap].mean()), 3),
                                edgesOver2x=int((ratio > 2.).sum()), edgesUnderHalf=int((ratio < .5).sum()),
                                longestEdgeRatio=round(float(ratio.max()), 3))
            rows[f'{side} {angle:+.0f}'] = row
    return rows


def main():
    body = load('BodyClean')
    v, tri = body['v'].astype('f8'), body['t']
    with np.load(WORK / 'weights.npz') as stored:
        data = {key: stored[key] for key in stored.files}
    names = [str(n) for n in data['names']]
    old = np.zeros((len(v), len(names)))
    old[:, :len(body['names'])] = body['w']
    seated, changed = seat(v, old, names)  # always from the source weights, so a second run changes nothing
    if (changed & data['body_loose']).any():
        raise ValueError('The sandals and the hair overlap')
    new = data['body'].astype('f8')
    new[changed] = seated[changed]
    data.update(body=new.astype('f4'), body_sandal=changed)
    np.savez(WORK / 'weights.npz', **data)
    print('HERO sandals', int(changed.sum()), 'vertices moved from the shin to the foot')
    if '--report' in sys.argv:
        rows = report(v, tri, old, new, names)
        REPORT.write_text(json.dumps(dict(schemaVersion=1, unit='cm', method='shin bent over a foot held still', changedVertices=int(changed.sum()),
                                          angles=rows), indent=2) + '\n', encoding='utf8')
        for key, row in rows.items():
            print(key, 'before', row['before'], 'after', row['after'])


if __name__ == '__main__':
    main()
