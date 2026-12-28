"""The narrow woven band above the hem of the loom keeper's skirt and the slit in its back, steps only she needs."""
import numpy as np

import core
import costume_robe
import garment as g
import strip
from costume_shell import _edge


def skirt_band(w, name, on, high=.022, gap=.020, colour='6A6460', tile='Brocade', lift=.0018, rows=5, seed=88):
    """A woven band sewn round a pleated skirt. high: its width, gap: metres above the hem."""
    made = next(q for q in w.pieces if q.name == on)
    m, cols, _ = made.notes['ring']
    q = made.near[:m * cols].reshape(m, cols, 3)
    run = g.lengths(q).mean(axis=1)
    at = np.interp(run[-1] - gap - np.linspace(high, 0., rows), run, np.arange(m))
    w.add(costume_robe._ring_band(name, tile, q, made.w[:m * cols].reshape(m, cols, -1), at, lift, colour, seed))


def pleats_behind(w, gusset, **skirt):
    """pleats() with the slit and its inner fold only in the back. In front a long apron lies over the skirt: two halves that
    part there would come out through it. gusset: see costume_cloth._gusset()."""
    import costume
    import costume_cloth as cloth
    both = cloth._gusset

    def behind(b, p, dye, table, *rules, **more):
        rows, cols = p.shape[:2]
        q, d, t = both(b, p, dye, table, *rules, **more)
        extra = (q.shape[1] - cols) // 2                                              # columns of one fold
        x, y = p[..., 0].mean(axis=0), (p - p.mean(axis=1)[:, None])[..., 1].mean(axis=0)
        middle = (b.joint('thigh_l')[0] + b.joint('thigh_r')[0]) / 2.
        cuts = [next(k for k in range(cols) if (y[k] < 0.) == front and (x[k] - middle) * (x[(k + 1) % cols] - middle) <= 0.
                     and abs(x[k] - middle) < .03) for front in (True, False)]        # as in _gusset()
        d, t = d.reshape(rows, -1, 4).copy(), t.reshape(rows, q.shape[1], -1).copy()
        dye, table, q = dye.reshape(rows, cols, 4), np.asarray(table, 'd').reshape(rows, cols, -1), q.copy()
        keep = []
        for k in range(cols):
            at = k + extra * sum(c < k for c in cuts)
            if y[k] < 0.:                                                             # the front half stays as it was
                q[:, at], d[:, at], t[:, at] = p[:, k], dye[:, k], table[:, k]
            keep.append(at)
            if k == cuts[1]:
                keep += range(at + 1, at + 1 + extra)
        print(f'PLEATS BEHIND: fold of {extra} columns behind column {cuts[1]} of {cols}, none in front', flush=True)
        return q[:, keep], d[:, keep].reshape(-1, 4), t[:, keep].reshape(-1, t.shape[2])

    cloth._gusset = behind
    try:
        costume.kinds()['pleats'](w, gusset=gusset, **skirt)
    finally:
        cloth._gusset = both


def shell_whole(w, **cut):
    """shell() whose neck line cuts the neck alone. The plane that ends the cloth above the neck leans with her neck and
    ran on out over the raised right arm: it took the top of that sleeve away, 15 cm up from its end, and the cuff sewn along the cut
    stood open there."""
    import costume
    import costume_shell
    plain = costume_shell._outline

    def outline(w, low, sleeves, neck, opening, start, rise):
        ends, longest, field = plain(w, low, sleeves, neck, opening, start, rise)
        free = plain(w, low, sleeves, neck, opening, start, (9., 0.))[2]

        def whole(p, arm):
            a, c = field(p, arm), free(p, arm)
            on = g.step(.02, .10, costume_shell._arm(w, p)[0])
            print(f'SHELL WHOLE: {int(((a <= 0.) & (g.lerp(a, c, on) > 0.)).sum())} points of the sleeves kept', flush=True)
            return g.lerp(a, c, on)

        return ends, longest, whole

    costume_shell._outline = outline
    try:
        costume.kinds()['shell'](w, **cut)
    finally:
        costume_shell._outline = plain


def line_cuffs(w, name, colour, deep=.026, seed=71):
    """Give the edge and the inside of both sleeve ends the cloth of the turned cuffs. Beside the hand the edge of the jacket
    looked out from under them in dark points."""
    made = w.shells[name]
    piece = made['piece']
    for part in ('arm_l', 'arm_r'):
        rim = made['v'][_edge(w, made, part)[0]]
        near = np.linalg.norm(piece.v[:, None] - rim[None], axis=2).min(axis=1) < deep
        piece.dye[near] = g.paint(piece.v[near], colour, seed, mottle=.06)
        print(f'LINE CUFFS {part}: {int(near.sum())} points', flush=True)


def swing_out(w, group, ring, stay, much):
    """Let what hangs from the ring of a belt prop swing out a little further, over the end of the sash that hangs beside and behind it.
    That end came through its lower edge. much: degrees."""
    gear = w.ctx.gear
    v = core.vertices(gear)
    pick = lambda *names: strip.pick(w.ctx, [f'{group}/{n}' for n in names])
    hang, eye = pick('*') & ~pick(*stay), v[pick(ring)].mean(axis=0)
    way = g.unit((eye - w.spine(eye[2:3])[0]) * [1., 1., 0.])
    q, a = v[hang] - eye, np.radians(much)
    x, z = q @ way, q[:, 2]
    moved = q + way * (x * (np.cos(a) - 1.) - z * np.sin(a))[:, None]
    moved[:, 2] = z * np.cos(a) + x * np.sin(a)
    v[hang] = eye + moved
    gear.data.vertices.foreach_set('co', v.astype('f').ravel())
    gear.data.update()
    print(f'SWING OUT {group}: {much} degrees, its foot {1000. * np.linalg.norm(moved - q, axis=1).max():.0f} mm', flush=True)


OWN = {'shell_whole': shell_whole, 'skirt_band': skirt_band, 'pleats_behind': pleats_behind, 'line_cuffs': line_cuffs, 'swing_out': swing_out, 'loop_over': core.hook(22, 'costume').loop_over}
