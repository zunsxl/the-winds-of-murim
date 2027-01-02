"""Lead the cloth of each clip into the pose with which the next one begins.

    python -B tools/dcc/resident_moves/cloth_join.py [--ids 5]      changes clips in place, and cloth_solve.py runs it at its end

The solver looks at one clip after the other, so a robe that has come to rest in `Sleep` still lay higher at the end of `LieDown`. The
loops stay as they are, but for a limit to the sway of seated cloth. What leads into them or out of them takes over their cloth, over the last or first second. A meal is a loop
too, but one sits down to it and goes on sitting after it, so it takes over the cloth of `SitBare` at both ends and stays near it.
In the stance all cloth rests.
"""
import argparse

import numpy as np

import check
from check_chain import BACK, STANCE, pairs
from person import IDS, Person

LOOPS = ('Sit', 'SitBare', 'Sleep', 'Rest')
SWAY = .010                                 # metres that cloth may leave its place while somebody sits. They can get up at any moment
FRAMES = 30


def shifts(world, moves, parents):
    """The shift of every cloth joint in the world, in one frame."""
    return np.einsum('jab,jb->ja', world[parents, :3, :3], moves)


def lead(world, moves, parents, cell, want, at_end):
    """Change moves (frames, cloth joints, 3) so that the first or last frame has the shifts `want` of the cells."""
    n = min(FRAMES, len(moves) // 2)
    order = range(len(moves) - 1, len(moves) - 1 - n, -1) if at_end else range(n)
    first = np.unique(cell, return_index=True)[1]                       # all joints of a cell shift alike, so one of them can speak for it
    edge = order[0]
    lacks = want - shifts(world[edge], moves[edge], parents)[first]
    turned = np.einsum('jba,jb->ja', world[edge][parents[first], :3, :3], lacks)
    for k, f in enumerate(order):
        share = 1. - k / n
        now = np.einsum('jab,jb->ja', world[f][parents[first], :3, :3], turned) * share * share * (3. - 2. * share)
        moves[f] += np.einsum('jba,jb->ja', world[f][parents, :3, :3], now[cell])
    return 1000. * np.linalg.norm(lacks, axis=1).max()


def steady(world, moves, parents, cell, want):
    """Keep every frame of a seated loop within SWAY of the shifts `want`."""
    first = np.unique(cell, return_index=True)[1]
    for w, m in zip(world, moves):
        off = shifts(w, m, parents)[first] - want
        back = off * (np.minimum(1., SWAY / np.maximum(np.linalg.norm(off, axis=1), 1e-9)) - 1.)[:, None]
        m += np.einsum('jba,jb->ja', w[parents, :3, :3], back[cell])


def seated(world, moves, parents, cell, want):
    """A loop that begins and ends with the shifts `want` and stays near them. In this order, for leading the ends moves the frames next to them."""
    most = max((lead(world, moves, parents, cell, want, at_end), at_end) for at_end in (False, True))
    steady(world, moves, parents, cell, want)
    return most


def run(i):
    person = Person(i)
    bare, parents, cell = person.bones, np.array(person.rig.parent[person.bones:]), person.cell
    first, clips, most = np.unique(cell, return_index=True)[1], {}, (0., '')

    def clip(name):
        if name not in clips:
            file = check.CLIPS / f'{i:02d}/{name}.npz'
            with np.load(file) as data:
                rows = {k: data[k] for k in data.files}
            clips[name] = dict(file=file, rows=rows, world=check.worlds_from(person, file), moves=rows['moves'][:, bare:].astype('d'))
        return clips[name]
    for name in ('Sit', 'SitBare'):
        loop = clip(name)
        steady(loop['world'], loop['moves'], parents, cell, shifts(loop['world'][0], loop['moves'][0], parents)[first])
        loop['changed'] = True
    for a, c in pairs(i):
        if (a in LOOPS) == (c in LOOPS):
            continue
        loop, other, at_end = (clip(c), clip(a), True) if c in LOOPS else (clip(a), clip(c), False)
        k = 0 if at_end else -1
        want = shifts(loop['world'][k], loop['moves'][k], parents)[first]
        mm = lead(other['world'], other['moves'], parents, cell, want, at_end)
        other['changed'] = True
        most = max(most, (mm, f'{a} > {c}'))
    sat, meal = clip('SitBare'), clip('Eat')
    want = shifts(sat['world'][0], sat['moves'][0], parents)[first]
    mm, at_end = seated(meal['world'], meal['moves'], parents, cell, want)
    most = max(most, (mm, 'Eat > SitBare' if at_end else 'SitBare > Eat'))
    meal['changed'] = True
    rest = np.zeros((len(first), 3))
    for name, at_end in [(n, False) for n in STANCE] + [(n, True) for n in (*BACK, 'Work')]:                # `Work` goes round
        other = clip(name)
        mm = lead(other['world'], other['moves'], parents, cell, rest, at_end)
        other['changed'] = True
        most = max(most, (mm, f'{name} > stance' if at_end else f'stance > {name}'))
    for row in clips.values():
        if row.get('changed'):
            row['rows']['moves'][:, bare:] = row['moves']
            np.savez_compressed(row['file'], **row['rows'])
    print(f'{i:02d} {person.key}: cloth joined, {most[0]:.0f} mm at most in {most[1]}', flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--ids', type=int, nargs='+', default=list(IDS))
    for i in ap.parse_args().ids:
        run(i)


if __name__ == '__main__':
    main()
