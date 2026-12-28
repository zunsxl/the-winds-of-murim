"""The leather at the broker's belt a little closer to the sash, a step only they need."""
import numpy as np

import core
import garment as g

hang, bind_band, round_mouth, gathers, clear_lining, slim_under, wrist_cuff, unfold = (getattr(core.hook(22, 'costume'), k) for k in ('hang', 'bind_band', 'round_mouth', 'gathers', 'clear_lining', 'slim_under', 'wrist_cuff', 'unfold'))      # the attendant's robe is made the same way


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


def bare_wrists(w, reach=.05):
    """Take off what the sculpted figure still has of its old sleeve on both forearms, up to where the skin of the hand begins.
    The narrow under sleeve covers the arm, and a cuff goes over the seam.

    reach: metres beyond the wrist joint in which old cloth is looked for. Finger nails, further out, stay.
    """
    b, bare = w.body, core.hook(22, 'costume')._bare(w)
    taken = 0
    for side, sign in (('l', 1.), ('r', -1.)):
        a, c = b.joint('lowerarm_' + side), b.joint('hand_' + side)
        t = (b.v - a) @ g.unit(c - a)
        mine = (b.arm > .5) & (b.v[:, 0] * sign > 0.) & (t > .02) & (t < np.linalg.norm(c - a) + reach)
        old = mine[b.tri].all(axis=1) & (~bare)[b.tri].any(axis=1) & ~b.gone
        b.gone |= old
        taken += int(old.sum())
    b.trees.clear()
    print(f'BARE WRISTS: {taken} triangles of the old sleeves taken off', flush=True)


def make_collar(w, rows):
    """Cut the robe once in the plain way, sew its collar and trims on it, and keep only these. lay_collar() puts them on the robe that is worn.

    On a finer cut the edge of the opening runs in small kinks, and a band that follows it shows them. rows: the steps as in costume.json,
    the first one the shell.
    """
    import costume
    b, steps = w.body, costume.kinds()
    before = b.v.copy(), b.gone.copy(), b.layers[:], w.pieces[:], dict(getattr(w, 'shells', {}))
    for row in rows:
        row = dict(row)
        steps[row.pop('kind')](w, **row)
    names = [r['name'] for r in rows if r['kind'] in ('collar', 'edge_band')]
    w.kept_collar = [p for p in w.pieces if p.name in names]
    b.v, b.gone, b.layers[:], w.pieces, w.shells = before
    b.trees.clear()
    print(f'MAKE COLLAR: {len(w.kept_collar)} pieces kept', flush=True)


def lay_collar(w, on, thick=.0028):
    """Lay the collar of make_collar() on the garment, where it was sewn, and press the cloth down below it."""
    from costume_shell import _bed
    made = w.shells[on]
    for k, piece in enumerate(w.kept_collar):
        w.add(piece)
        if k:                                                     # a trim lies on the first band
            continue
        rows, cols, _ = piece.notes['grid']
        p = piece.near[:rows * cols].reshape(rows, cols, 3)
        normal = g.unit((piece.v[:rows * cols].reshape(rows, cols, 3) - p).mean(axis=1))
        g.wear_layer(w.body, p, np.asarray(piece.w)[:rows * cols].reshape(rows, cols, -1))
        old = made['piece'].v.copy()
        _bed(made, p, normal, thick)
        print(f'LAY COLLAR {piece.name}: the cloth below gives way by at most {1000. * np.linalg.norm(made["piece"].v - old, axis=1).max():.1f} mm', flush=True)
    w.body.trees.clear()


OWN = {'hang': hang, 'bind_band': bind_band, 'round_mouth': round_mouth, 'gathers': gathers, 'clear_lining': clear_lining, 'slim_under': slim_under, 'wrist_cuff': wrist_cuff, 'unfold': unfold, 'bare_wrists': bare_wrists, 'make_collar': make_collar, 'lay_collar': lay_collar, 'closer': closer}
