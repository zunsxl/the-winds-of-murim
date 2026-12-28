"""09: the moustache is closed under the nose, as in the first pass, and no hair grows out of the nostrils.

The sculpted moustache reaches up to the nose, so the hairline of the solver runs along both nostrils. Short hairs stood over the
nose there, two strands ran from the middle up to the left nostril, and a short tuft stood alone above the left half. They go.
Both halves start under the skin at the middle, and a bare strip was left between them. Copies of their own strands close it.
"""
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

import core
import hair_refit

NOSE = -10.8        # mm below the tip of the nose: no hair of the upper lip has its root above this
WRONG = ((-2.1, -11.8), (-.9, -11.7))       # roots x, z of the strands that run up to the nostril
LONE = ((-.5, -14.6), (2.8, -15.9))         # and of the tuft that belongs to neither half
# Root x, z of a strand beside the gap, and how far its copies go: mm to his left and up.
COPIES = (((-2.3, -20.3), ((-5.5, .4), (-9., 1.6))), ((2.7, -19.1), ((-6.5, 1.8), (-9.5, 3.2))),
          ((3.1, -17.2), ((-5., 2.0), (-8.5, 3.4))), ((-2.7, -20.5), ((4., .6), (6.5, -.6))), ((-1.7, -17.7), ((3.5, 1.2), (5.5, 2.4))),
          ((-2.6, -21.9), ((4.5, .2),)))
# Strands under the nose that only his right half has. Their mirror images give the left half the same upper edge.
MIRRORED = (((-3.5, -11.6), ((-1.5, -.3),)), ((-2.2, -11.9), ((-1., -.8),)), ((-6.4, -12.9), ((-3.5, -.9),)))
SMOOTH = 3          # rounds that even out how far the rows of a copy move
CARD, POINT = ('size', 'dye', 'root', 'layer', 'rank', 'tag'), ('p', 'n', 'uv')      # one row per card, one row per point


def apply(ctx):
    mesh = ctx.body.data
    mesh.calc_loop_triangles()
    tree = BVHTree.FromPolygons(core.vertices(ctx.body).tolist(), [t.vertices[:] for t in mesh.loop_triangles], all_triangles=True)

    def change(data):
        x, y, z = data['root'].T
        size = data['size'].prod(axis=1)
        last = np.cumsum(size) - 1
        gone = (abs(x) < 24.) & (y < 40.) & (z > NOSE) & (z < 0.)
        if not gone.any():
            return None
        lip = (y < 40.) & (data['layer'] != 0)
        for a, b in WRONG:
            gone |= (np.hypot(x - a, z - b) < .6) & (y < 40.) & (data['p'][last, 0] > x + 3.)
        for a, b in LONE:
            gone |= (np.hypot(x - a, z - b) < .3) & lip & (data['p'][last, 0] > x + 8.)
        nose = data['nose']

        def height(point):
            """Millimetres over the skin, and the way out."""
            near, normal, _, _ = tree.find_nearest(Vector(nose + point * .001))
            return (Vector(nose + point * .001) - near).dot(normal) * 1000., np.array(normal)

        def beside(point, move, start):
            """The place beside start that lies as high over the skin as point does."""
            high = height(point)[0] * .001
            near, _, _, _ = tree.find_nearest(Vector(nose + start * .001))
            near, normal, _, _ = tree.find_nearest(near + Vector(move) * .001)
            return (np.array(near + normal * high) - nose) * 1000.

        def laid(points, count, move, mirror):
            """The strand at its new place. Each row of points moves as one, and by nearly as much as the rows beside it, for on the
            uneven lip points that moved on their own turned triangles over. No row sinks deeper into the skin than it did."""
            rows = points.reshape(count, -1, 3)
            start = rows
            if mirror:
                start = (rows * (-1., 1., 1.))[:, ::-1]
                rows = rows[:, ::-1]
            way = np.array([np.mean([beside(q, move, o) - o for q, o in zip(row, new)], axis=0) for row, new in zip(rows, start)])
            for _ in range(SMOOTH):
                way[1:-1] = .25 * way[:-2] + .5 * way[1:-1] + .25 * way[2:]
                way[-1] = .5 * way[-1] + .5 * way[-2]
            was = np.array([min(height(q)[0] for q in row) for row in rows])
            for _ in range(5):
                now = [min((height(q) for q in row), key=lambda h: h[0]) for row in start + way[:, None]]
                low = np.maximum(was - [h[0] for h in now], 0.)
                low[0] = 0.                                     # the root stays as deep as it is
                low = np.maximum(low, np.convolve(np.pad(low, 1, 'edge'), (.25, .5, .25), 'valid'))
                low[0] = min(low[0], .1)
                way = way + low[:, None] * np.array([h[1] for h in now])
            return (start + way[:, None]).reshape(-1, 3)

        new = {k: [] for k in (*CARD, *POINT)}
        for (a, b), moves, mirror in [(*q, False) for q in COPIES] + [(*q, True) for q in MIRRORED]:
            found = np.flatnonzero((np.hypot(x - a, z - b) < .3) & lip & (abs(data['p'][last, 0] - x) > 9.))
            if not len(found):
                raise ValueError(f'09: no strand of the moustache roots at {a}, {b}. The solve is another one')
            k = found[np.argmax(size[found])]
            pick = slice(last[k] + 1 - size[k], last[k] + 1)
            for right, up in moves:
                p = laid(data['p'][pick].astype('d'), data['size'][k][0], (right, 0., up), mirror).astype(data['p'].dtype)
                for key in CARD:
                    new[key].append(data[key][k:k + 1])
                new['root'][-1] = p[:data['size'][k][1]].mean(axis=0, keepdims=True).astype(data['root'].dtype)
                new['p'].append(p)
                n = data['n'][pick]
                if mirror:
                    n = (n.reshape(data['size'][k][0], -1, 3)[:, ::-1] * (-1., 1., 1.)).reshape(-1, 3).astype(n.dtype)
                new['n'].append(n)
                new['uv'].append(data['uv'][pick])
        print(f'HAIR 09 leaves out {gone.sum()} hairs at the nostrils, {len(new["size"])} strands close the moustache', flush=True)
        stay = np.repeat(~gone, size)
        return {**data, **{k: np.concatenate((data[k][~gone], *new[k])) for k in CARD},
                **{k: np.concatenate((data[k][stay], *new[k])) for k in POINT}}

    hair_refit.lay_again(ctx, change)
