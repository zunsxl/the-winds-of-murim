"""The leather at the broker's belt a little closer to the sash, a step only they need."""
import numpy as np

import garment as g


def closer(w, piece, rivet, much, reach=.030):
    """Move one small piece of the equipment and the rivet on it straight in towards the body. What else has the same name stays:
    other rivets of this group sit on the abacus in the hand.

    piece, rivet: names as in the catalog. much: metres. reach: a rivet this close to the piece belongs to it.
    """
    import core
    import strip
    gear = w.ctx.gear
    v, mine, studs = core.vertices(gear), strip.pick(w.ctx, [piece]), strip.pick(w.ctx, [rivet])
    middle = v[mine].mean(axis=0)
    mine |= studs & (np.linalg.norm(v - middle, axis=1) < reach)
    way = g.unit((middle - w.spine(middle[2:3])[0]) * [1., 1., 0.])
    v[mine] -= way * much
    gear.data.vertices.foreach_set('co', v.astype('f').ravel())
    gear.data.update()
    print(f'CLOSER {piece}: {int(mine.sum())} points, {int((mine & studs).sum())} of them the rivet, {1000. * much:.1f} mm in', flush=True)


OWN = {'closer': closer}
