"""The narrow woven band above the hem of the loom keeper's skirt and the slit in its back, steps only she needs."""
import numpy as np

import costume_robe
import garment as g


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


OWN = {'skirt_band': skirt_band, 'pleats_behind': pleats_behind}
