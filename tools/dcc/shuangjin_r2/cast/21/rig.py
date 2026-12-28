"""21 carries her basket on the left hip. Its wall stands on sash and skirt, and they give way under it as cloth does under a load.

All of it is done in the space of the hips, which carry the basket, over a grid of depth and height on her left side.
"""
import numpy as np

import rig_skin as skins
from rig import paces, place

CELL = .004                                                 # metres between the lines of the grid
GRID = np.arange(-.24, .16, CELL), np.arange(.74, 1.20, CELL)     # to the back, and up


def side(points, tri, inner):
    """The outermost, or innermost, place to the left of a surface over a grid of depth and height."""
    a, b, c = points[tri].transpose(1, 0, 2)
    n = np.clip(np.ceil((np.linalg.norm(b - a, axis=1) + np.linalg.norm(c - a, axis=1)) / CELL).astype(int), 1, 40)
    out = np.full([len(g) for g in GRID], 9. if inner else -9.)
    for k in np.unique(n):
        i, j = np.array([(i, j) for i in range(k + 1) for j in range(k + 1 - i)]).T[:, None, :, None] / k
        p = (a[n == k][:, None] + i * (b - a)[n == k][:, None] + j * (c - a)[n == k][:, None]).reshape(-1, 3)
        at = [np.rint((p[:, q + 1] - g[0]) / CELL).astype(int) for q, g in enumerate(GRID)]
        ok = np.logical_and.reduce([(q >= 0) & (q < len(g)) for q, g in zip(at, GRID)])
        (np.minimum if inner else np.maximum).at(out, (at[0][ok], at[1][ok]), p[ok, 0])
    return out


def around(grid, reach, join):
    """Every cell joined with its neighbours up to `reach` cells away in both directions."""
    for axis in (0, 1):
        wide = np.pad(grid, [(reach, reach) if q == axis else (0, 0) for q in (0, 1)], mode='edge')
        grid = join(np.lib.stride_tricks.sliding_window_view(wide, 2 * reach + 1, axis=axis))
    return grid


def read(grid, at, outside):
    """The grid between its lines, at places counted in cells."""
    low = [np.floor(q).astype(int) for q in at]
    ok = np.logical_and.reduce([(q >= 0) & (q < n - 1) for q, n in zip(low, grid.shape)])
    (i, j), (s, t) = (q[ok] for q in low), (q[ok] - k[ok] for q, k in zip(at, low))
    out = np.full(len(ok), float(outside))
    out[ok] = (1 - s) * (1 - t) * grid[i, j] + s * (1 - t) * grid[i + 1, j] + (1 - s) * t * grid[i, j + 1] + s * t * grid[i + 1, j + 1]
    return out


def weigh(ctx, rig, parts):
    """Hold the clothes under the basket to the hips, and press them in so far that nothing stands in the cane in stance and walk.

    pose.json, "dent": {"air": metres left between cloth and cane, "deep": how far below the outer cloth the layers still follow,
    "hold": [low, high] between these heights the cloth is let go again, above the sash}
    """
    rule, row = ctx.settings('pose')['dent'], ctx.settings('pose')['hung']['basket']
    cloth, gear = (next(p for p in parts if p.name == n) for n in ('Garments', 'Equipment'))
    hips, stance = rig.ids['pelvis'], rig.world().copy()
    own = np.where(gear.ids == hips, gear.w, 0.).sum(axis=1) > .99          # all else she carries is in her right hand
    solid = own & (gear.v[:, 2] < row['to']['at'][2] + .03)
    cane = side(gear.v, gear.tri[solid[gear.tri].all(axis=1)], True)
    arm = np.array([n.endswith('_l') and n.startswith(('upperarm', 'lowerarm', 'hand')) for n in rig.names])
    free = np.where(arm[cloth.ids], cloth.w, 0.).sum(axis=1) < .6
    tri = cloth.tri[free[cloth.tri].all(axis=1)]
    at_hips = lambda world: cloth.posed(np.linalg.inv(world[hips]) @ world)
    bell = lambda wide: (lambda q: q / q.sum())(np.exp(-.5 * (np.arange(-3 * wide, 3 * wide + 1) / wide) ** 2))
    x = at_hips(stance)
    cells = [(x[:, q + 1] - g[0]) / CELL for q, g in enumerate(GRID)]
    outer = side(x, tri, False)
    top = read(around(outer, 2, lambda q: q.max(axis=-1)), cells, 9.)
    layer = free * np.clip(1. - (top - x[:, 0] - rule['deep']) / .02, 0., 1.)
    # The cloth between basket and hip does not swing with the leg.
    under = np.where((cane < 8.) & (outer > -8.) & (cane - outer < .012), 1., 0.)
    much = around(around(under, 3, lambda q: q.max(axis=-1)), 15, lambda q: q @ bell(5))
    low, high = rule['hold']
    hold = read(much, cells, 0.) * layer * np.clip((high - x[:, 2]) / (high - low), 0., 1.)
    rows = np.flatnonzero(hold > 1e-3)
    table = skins.dense(cloth.ids[rows], cloth.w[rows], len(rig.names))
    table *= 1. - hold[rows, None]
    table[:, hips] += hold[rows]
    cloth.ids[rows], cloth.w[rows] = skins.sparse(table)
    seat(cloth, rows, x[rows], np.linalg.inv(stance[hips]) @ stance)
    # The deepest place of all steps decides.
    need = np.zeros([len(g) for g in GRID])
    for world in (stance, *paces(ctx).values()):
        outer = side(at_hips(world), tri, False)
        need = np.maximum(need, np.where((cane < 8.) & (outer > -8.), outer - cane + rule['air'], 0.))
    if need.max() > .02:
        raise ValueError(f'{ctx.p.i:02d} the basket stands {1000. * need.max():.0f} mm in the clothes. Hang it further out')
    much = around(around(need, 5, lambda q: q.max(axis=-1)), 9, lambda q: q @ bell(3))
    move = read(much, cells, 0.) * layer
    pressed = np.flatnonzero(move > 1e-5)
    x[pressed, 0] -= move[pressed]
    seat(cloth, pressed, x[pressed], np.linalg.inv(stance[hips]) @ stance)
    place(cloth)
    print(f'DENT {ctx.p.i:02d}: {len(rows)} points of the clothes go with the hips, {len(pressed)} give way to the basket, by up to '
          f'{1000. * move.max():.1f} mm. It lies on them over {(need > 0.).sum() * CELL ** 2 * 1e4:.0f} cm2', flush=True)


def seat(part, rows, goal, joints):
    """New places in the bind pose, so that these joints and the weights of now bring the points to their goals."""
    m = np.einsum('nk,nkij->nij', part.w[rows], joints[part.ids[rows]])
    part.v[rows] = np.linalg.solve(m[:, :3, :3], (goal - m[:, :3, 3])[:, :, None])[:, :, 0]
