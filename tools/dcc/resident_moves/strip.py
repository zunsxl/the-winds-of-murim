"""Contact sheets of moves, for judging by eye.

    <venv python> -B strip.py --ids 1 5 --moves Sit Eat [--frames 6] [--views 30 90] [--cast]

--cast puts one frame of every person side by side instead of a strip per person.
"""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from body import Body
from moves import BED, SEAT, SEATED, moves_of, settings, top_of
from person import IDS, ROOT
from render import FLOOR, Stage, box, figure, joined
from settle import settle

SHARED = ROOT / 'Saved/ResidentMoves/shared'
LOOK = ROOT / 'Saved/ResidentMoves/look'


def shared(name):
    with np.load(SHARED / f'{name}.npz') as d:
        return d['v'].astype('d'), d['tri'], d['rgb']


def carried(b, clip, world, t):
    """The things on the spare joints, as solids."""
    out = []
    for joint, name in clip.carry.items():
        m = world[b.rig.ids[joint]]
        if name in ('Left', 'Right', 'Load'):
            if not clip.off(t):
                continue
            from things import mask
            for part in ('Equipment', 'Garments'):
                q = b.person.parts[part]
                mine = mask(b.person, part, name)
                tri = q.tri[mine[q.tri].all(axis=1)]
                if len(tri):
                    out.append((q.v @ m[:3, :3].T + m[:3, 3], tri, q.rgb))
        else:
            v, tri, rgb = shared(name)
            v = v + b.rig.at(joint)
            out.append((v @ m[:3, :3].T + m[:3, 3], tri, rgb))
    return out


def hidden(b, clip, t):
    if not clip.off(t):
        return ()
    try:
        from things import mask
    except ImportError:
        return ()
    return [(n, np.any([mask(b.person, n, k) for k in ('Left', 'Right', 'Load')], axis=0)) for n in b.person.parts]


def furniture(b, clip):
    """What the move sits or lies on."""
    top = top_of(b, clip.name)
    if top is None:
        return []
    x, y, lie = top.x, top.y, settings(b.person.i)['lie']
    if clip.name in SEATED:
        return [box((x - .17, y - .17, .44), (x + .17, y + .17, SEAT), (150, 70, 50))] + [
            box((x + p * .15 - .02, y + q * .15 - .02, 0.), (x + p * .15 + .02, y + q * .15 + .02, .44), (150, 70, 50)) for p in (-1, 1) for q in (-1, 1)]
    return [box((x - 1., y - .475, .30), (x + 1., y + .475, BED), (150, 120, 80)),
            box((x + lie * .82 - .062, y - .24, BED - .02), (x + lie * .82 + .062, y + .24, .592), (190, 180, 150))]


def shots(b, clip, times, views, size, high=None, middle=None, up=10.):
    lying = clip.name in ('LieDown', 'Sleep', 'GetUp')
    high = high or (2.05 if not lying else 1.9)
    stage, out = Stage.get(), []
    solids, top = furniture(b, clip), top_of(b, clip.name)
    for t in times:
        hide = hidden(b, clip, t)
        clip.solve(b, t * clip.frames)
        w = b.world()
        v, tri, rgb = joined([(settle(q, top), *rest) for q, *rest in figure(b.person, w, hide)] + [FLOOR] + solids + carried(b, clip, w, t))
        at = middle if middle is not None else (b.centre[0], b.centre[1] + (.2 if solids else 0.), .92 if not lying else .7)
        out.append([stage.draw(v, tri, rgb, a, size, at, high, up) for a in views])
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--ids', type=int, nargs='+', default=list(IDS))
    ap.add_argument('--moves', nargs='+')
    ap.add_argument('--frames', type=int, default=6)
    ap.add_argument('--at', type=float, nargs='+', help='exact times of the clip from 0 to 1')
    ap.add_argument('--views', type=float, nargs='+', default=[30, 110])
    ap.add_argument('--size', type=int, default=300)
    ap.add_argument('--high', type=float)
    ap.add_argument('--cast', action='store_true')
    ap.add_argument('--out', default='strip')
    a = ap.parse_args()
    LOOK.mkdir(parents=True, exist_ok=True)
    size = (a.size, int(1.3 * a.size))
    tiles = {}
    for i in a.ids:
        b = Body(i)
        for name, clip in moves_of(b, a.moves).items():
            times = a.at or [k / (a.frames if clip.loop else max(1, a.frames - 1)) for k in range(a.frames)]
            tiles.setdefault(name, []).append((i, b.person.key, times, shots(b, clip, times, a.views, size, a.high)))
    for name, rows in tiles.items():
        if a.cast:
            cells = [(f'{i} {key} {times[k]:.2f}', column) for i, key, times, columns in rows for k, column in enumerate(columns)]
            sheets = {f'{a.out}_{name}': cells}
        else:
            sheets = {f'{a.out}_{name}_{i:02d}': [(f'{i} {key} {times[k]:.2f}', column) for k, column in enumerate(columns)] for i, key, times, columns in rows}
        for title, cells in sheets.items():
            wide = min(12, len(cells)) if a.cast else len(cells)
            lines = -(-len(cells) // wide)
            out = Image.new('RGB', (wide * size[0], lines * len(a.views) * size[1]))
            pen = ImageDraw.Draw(out)
            for k, (text, column) in enumerate(cells):
                for r, shot in enumerate(column):
                    at = k % wide * size[0], (k // wide * len(a.views) + r) * size[1]
                    out.paste(shot, at)
                    pen.text((at[0] + 4, at[1] + 3), text, fill=(0, 0, 0))
            if out.width > 2000:
                out = out.resize((2000, round(out.height * 2000 / out.width)), Image.LANCZOS)
            out.save(LOOK / f'{title}.png')
            print(LOOK / f'{title}.png')


if __name__ == '__main__':
    main()
