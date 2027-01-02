"""Whether each move ends where the next one begins, in the clip files.

    python -B check_chain.py [--ids 1 2] [--limit 15] [--body]      --body: before the cloth is solved

Prints every pair whose worst joint differs by more than the limit in millimetres, or 12 degrees. The game blends over a
fifth of a second, which hides a breath but no jump. Loops are entered and left at any time, so their own sway counts too.
At a meal the hands go up to the bowl, so there only the shift of the cloth is compared, and from every frame of a seated loop.
"""
import argparse
import json
from concurrent.futures import ProcessPoolExecutor

import numpy as np

import check
from clips import OUT
from person import IDS, Person

CHAIN = (('SitDown', 'Sit'), ('Sit', 'StandUp'), ('SitDownBare', 'SitBare'), ('SitBare', 'StandUpBare'), ('SitBare', 'LieDown'), ('LieDown', 'Sleep'),
         ('Sleep', 'GetUp'), ('GetUp', 'SitBare'), ('TakeOff', 'Rest'), ('Rest', 'PutOn'), ('Rest', 'PickUp'), ('PutDown', 'Rest'), ('Rest', 'SitDownBare'),
         ('StandUpBare', 'Rest'))
DOZE = (('Rest', 'LieDown'), ('LieDown', 'Sleep'), ('Sleep', 'GetUp'), ('GetUp', 'Rest'))
MEAL = (('SitDownBare', 'Eat'),)
ANYWHERE = (('SitBare', 'Eat'), ('Eat', 'SitBare'), ('Eat', 'StandUpBare'), ('SitBare', 'StandUpBare'), ('Sit', 'StandUp'))        # left at any moment
STANCE = ('SitDown', 'TakeOff', 'DoorPush', 'DoorPull', 'DoorSlide', 'GestureOut', 'Salute', 'StumbleF', 'StumbleB', 'StumbleL', 'StumbleR', 'Work')      # begin in the stance
BACK = ('StandUp', 'PutOn', 'DoorPush', 'DoorPull', 'DoorSlide', 'GestureOut', 'Salute', 'StumbleF', 'StumbleB', 'StumbleL', 'StumbleR')                 # and end in it


def cloth_apart(person, a, c):
    """The same for how far cloth has shifted from where the body alone would carry it."""
    rig, new = person.rig, np.arange(person.bones, len(person.rig.names))
    by = lambda w, k: np.einsum('nij,nj->ni', w[k][:, :3, :3], rig.head[new]) + w[k][:, :3, 3]
    shift = lambda w: by(w, new) - by(w, np.array(rig.parent)[new])
    far = np.linalg.norm(shift(a) - shift(c), axis=1)
    return 1000. * far.max(), rig.names[new[int(far.argmax())]], 0., 'cloth'


def apart(person, a, c):
    """Worst distance of a joint in mm and worst turn in degrees between two poses, spare joints left out."""
    rig = person.rig
    keep = [k for k, n in enumerate(rig.names) if not n.startswith(('ik_', 'interaction', 'center_of_mass'))]
    at = lambda w: np.einsum('nij,nj->ni', w[keep][:, :3, :3], rig.head[keep]) + w[keep][:, :3, 3]
    far = np.linalg.norm(at(a) - at(c), axis=1)
    turned = np.degrees(np.arccos(np.clip((np.einsum('nij,nij->n', a[keep][:, :3, :3], c[keep][:, :3, :3]) - 1.) / 2., -1., 1.)))
    return 1000. * far.max(), rig.names[keep[int(far.argmax())]], turned.max(), rig.names[keep[int(turned.argmax())]]


def pairs(i):
    told = json.loads((OUT / f'{i:02d}/moves.json').read_text(encoding='utf8'))
    return DOZE + CHAIN[:4] + CHAIN[8:] if told['doze'] else CHAIN


def one(job):
    i, body = job
    person, folder = Person(i, cloth=not body), OUT if body else check.CLIPS
    stance, clips = person.rig.world().copy(), {}

    def clip(name):
        if name not in clips:
            clips[name] = check.worlds_from(person, folder / f'{i:02d}/{name}.npz')
        return clips[name]
    rows = []
    for a, c in pairs(i):
        rows.append((i, f'{a} > {c}', *apart(person, clip(a)[-1], clip(c)[0])))
    if not body:
        rows += [(i, f'{a} > {c}', *cloth_apart(person, clip(a)[-1], clip(c)[0])) for a, c in MEAL]
        rows += [(i, f'{a} anywhere > {c}', *max((cloth_apart(person, w, clip(c)[0]) for w in clip(a)), key=lambda r: r[0])) for a, c in ANYWHERE]
    rows += [(i, f'stance > {n}', *apart(person, stance, clip(n)[0])) for n in STANCE]
    rows += [(i, f'{n} > stance', *apart(person, clip(n)[-1], stance)) for n in BACK]
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--ids', type=int, nargs='+', default=list(IDS))
    ap.add_argument('--limit', type=float, default=15.)
    ap.add_argument('--jobs', type=int, default=4)
    ap.add_argument('--body', action='store_true')
    a = ap.parse_args()
    with ProcessPoolExecutor(a.jobs) as pool:
        rows = [r for part in pool.map(one, [(i, a.body) for i in a.ids]) for r in part]
    bad = [r for r in rows if r[2] > a.limit or r[4] > 12.]
    for i, pair, mm, joint, deg, other in sorted(bad, key=lambda r: -r[2]):
        print(f'{i:02d} {pair:26s} {mm:6.0f} mm {joint:14s} {deg:5.0f} deg {other}')
    print(f'{len(rows) - len(bad)} of {len(rows)} hand-overs fit')
    return bool(bad)


if __name__ == '__main__':
    raise SystemExit(main())
