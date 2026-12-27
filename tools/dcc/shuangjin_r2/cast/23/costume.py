"""Steps of 23's own: the back below the short cape, and the sling of the rack over the rolled edge of the cape.

In the sculpt the old cape was the back, and only the inside of the smock hung there.
"""
import numpy as np

import costume_ties as ties
import garment as g


def inside_off(w, low=1.08, high=1.34, reach=.85):
    """Drop faces of the sculpt at the back that look inward, and the crumbs that then hang alone. The gore pieces close the back."""
    b = w.body
    v = b.v[b.tri]
    c = v.mean(axis=1)
    n = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
    out = c - w.spine(c[:, 2])
    out[:, 2] = 0.
    out = g.unit(out)
    here = (c[:, 2] > low) & (c[:, 2] < high) & (out[:, 1] > .1) & (b.arm[b.tri].max(axis=1) < reach)
    gone = here & (g.dot(n, out) < -.05) & ~b.gone
    b.gone |= gone
    print(f'INSIDE OFF {gone.sum()} faces', flush=True)


def _clear_of(path, tops, gap, low, rounds=30):
    """Move a line square off the pieces it lies on until it is clear of all of them. Below the height `low` it stays."""
    here = np.zeros(len(path), bool)
    for k in range(rounds):
        for top in tops:
            _, n, _, d = top.nearest(path)
            near = (d < gap) & (d > -.02) & (path[:, 2] > low)
            path = np.where(near[:, None], path + n * (gap - d)[:, None], path)
            here |= near
        if k < rounds - 6:                                      # smooth between, never at the end
            some = np.flatnonzero((np.convolve(here, np.ones(5), 'same') > 0.) & (path[:, 2] > low))
            some = some[(some > 0) & (some < len(path) - 1)]
            way = g.unit(path[some + 1] - path[some - 1])
            move = .25 * (path[some - 1] + path[some + 1]) - .5 * path[some]
            path[some] += move - way * g.dot(move, way)[:, None]      # across only, so that the knot keeps its place
    return path


def rope_on(w, over, rolled, columns=12, low=1.3, clear=.001, **rest):
    """rope() that lies on a rolled edge as well. rolled: that piece, a tube of so many `columns`. low: only above this height does the
    edge count, metres in the bind pose. clear: metres between rope and cloth on top of rope()'s own gap.
    """
    roll = w.named(rolled)[0]
    roll.notes['ring'] = (len(roll.v) - 2) // columns, columns, None
    usual = ties._on_top

    def laid(b, path, tops, skin, gap):
        path = usual(b, path, tops[:-1], skin, gap)              # the line as it lies without the rolled edge
        return _clear_of(usual(b, path, tops, skin, gap), tops, gap + clear, low)

    ties._on_top = laid
    try:
        ties.rope(w, over=[*over, rolled], **rest)
    finally:
        ties._on_top = usual


OWN = {'inside_off': inside_off, 'rope_on': rope_on}
