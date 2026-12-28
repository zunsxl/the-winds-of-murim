"""A step of 19's own: neighbouring layers that run through each other get their order back, and the weave of the jacket is even."""
import numpy as np

from costume_press import Weave, cut_slivers, lay_out, order, place as _place, region_of, triangles as _triangles
import garment as g


def even_weave(w, name, least=.5, most=2., rings=6, rounds=60, near=None):
    """Relax the weave where the cut has drawn it out: the UVs of a small region find their true size again. No point moves.

    A triangle whose weave runs below `least` or above `most` times the median of its piece starts a region, `rings` of neighbours
    take a share. Only the outer cloth counts, not turned hems. near: [x, y, z, reach] in the bind pose, only there. The rim of the region keeps its UVs, so no seam opens.
    """
    cloth = Weave(w, name, near)
    p, outer = cloth.p, cloth.outer
    drawn, wide, fine, real = cloth.scale(p)
    true = np.median(np.sqrt(wide * fine)[outer & (real > 1e-7)])
    bad = ((fine < least * true) | (wide > most * true)) & (real > 1e-7) & outer
    count = int(bad.sum())
    if not count:
        return print(f'EVEN WEAVE {name}: nothing to do', flush=True)
    bad = cloth.grown(bad, rings)
    region = np.flatnonzero(bad & (real > 1e-9))
    ids, t, free = region_of(cloth.corner, region, bad, len(p))
    p[ids], side = lay_out(p[ids], t, free, cloth.v[cloth.tri[region]], drawn[region], true, rounds)
    now, wide2, fine2, _ = cloth.scale(p)
    flipped = int((now[region] * side < 0.).sum()) - int((drawn[region] * side < 0.).sum())
    off = lambda x, y: float(((y[region] < least * true) | (x[region] > most * true)) @ real[region]) * 5e3      # cm2
    if flipped > 0 or off(wide2, fine2) > off(wide, fine):
        return print(f'EVEN WEAVE {name}: no better, left as it is ({flipped} turned, {off(wide, fine):.2f} to {off(wide2, fine2):.2f} cm2)', flush=True)
    cloth.wear(p)
    print(f'EVEN WEAVE {name}: {count} triangles off, {len(region)} relaxed. Off scale {off(wide, fine):.2f} cm2 before, {off(wide2, fine2):.2f} now, '
          f'finest {fine[region].min() / true:.2f} to {fine2[region].min() / true:.2f}', flush=True)


def under_scarf(w, name, scarf, along=(), deep=.007, reach=.028, behind=.03, pose='stance'):
    """Draw the neck edge of a fitted garment in under a scarf where it stands out through the scarf's lower edge.

    along: what is sewn on it there. deep: metres behind the scarf's outside. reach: what stands
    out further is the shoulder beside the scarf and stays. behind: only this far behind the middle of the scarf.
    """
    b, cover = w.body, w.named(scarf)[0]
    q = b.move(cover.v, g.dense(cover.w), pose)
    skin, middle = g.Skin(q, _triangles(cover)), .5 * (q.min(axis=0) + q.max(axis=0))
    for piece in [w.named(name)[0], *(p for p in w.pieces if p.name in along)]:
        table = g.dense(piece.w)
        p = b.move(piece.v, table, pose)
        flat = (p - middle) * [1., 1., 0.]
        far = np.linalg.norm(flat, axis=1)
        out = flat / np.maximum(far, 1e-6)[:, None]
        look = np.flatnonzero((p[:, 2] > q[:, 2].min()) & (flat[:, 1] > behind) & (far < .20))
        hit = skin.ray(p[look] + out[look] * .12, -out[look], .30)[0]
        there = g.dot(p[look] - hit, out[look]) + deep           # how far it stands out through the scarf, no hit gives nan
        much = np.zeros(len(p))
        much[look] = np.where(there > 0., there * g.step(reach, .7 * reach, there), 0.)
        v = np.where((much > 0.)[:, None], b.unpose(p - out * much[:, None], table, pose), piece.v)
        print(f'UNDER SCARF {piece.name}: {int((much > 1e-4).sum())} points, by at most {1000. * much.max():.0f} mm', flush=True)
        _place(piece, v)


def hang_tools(w, group, facing, tilt):
    """Pivot the tool roll on its sling ring. The roll, pockets and tools hang as one, clear of the folded belt."""
    import core
    import strip

    def pick(*labels):
        return strip.pick(w.ctx, [f'{group}/{label}' for label in labels])

    b, gear = w.body, w.ctx.gear
    v = core.vertices(gear)
    weights = g.weights_of(gear, b.names)
    p = b.move(v, weights, 'stance')
    roll = p[pick('Leather tool roll')]
    ring = p[pick('Sling ring')]
    pockets = p[pick('Tool pocket')]
    if not len(roll) or not len(ring) or not len(pockets):
        raise ValueError(f'Expected a tool roll, ring and pockets on {group}')
    pivot = ring.mean(axis=0)
    # Longest and thinnest directions of the hide, with the pocket side facing out.
    up, _, out = np.linalg.svd(roll - roll.mean(axis=0), full_matrices=False)[2]
    up *= np.sign(up[2])
    out *= np.sign(out @ (pockets.mean(axis=0) - roll.mean(axis=0)))
    old = np.stack((np.cross(up, out), up, out))

    # Measure the hang on the wearer stooped over his work. A vertical roll in
    # the bind pose would swing out in front when he bends.
    a, t = np.radians([facing, tilt])
    front, vertical = np.array([np.sin(a), -np.cos(a), 0.]), np.array([0., 0., 1.])
    new = np.stack((np.cross(vertical, front), np.cos(t) * vertical - np.sin(t) * front,
                    np.cos(t) * front + np.sin(t) * vertical))
    swing = pick('*') & ~pick('Belt keeper', 'Turned tab', 'Peened stud', 'Ring lashing', 'Sling ring')
    goal = pivot + (p[swing] - pivot) @ old.T @ new
    v[swing] = b.unpose(goal, weights[swing], 'stance')
    gear.data.vertices.foreach_set('co', v.astype('f').ravel())
    gear.data.update()


def shift_gear(w, group, by):
    """Move old equipment by a few millimetres, where two pieces of it stand in each other. by: metres [x, y, z] in the bind pose."""
    import core
    import strip
    gear = w.ctx.gear
    pick = strip.pick(w.ctx, [group])
    v = core.vertices(gear)
    v[pick] += np.asarray(by, 'd')
    gear.data.vertices.foreach_set('co', v.astype('f').ravel())
    gear.data.update()
    print(f'SHIFT {group}: {int(pick.sum())} points by {1000. * np.linalg.norm(by):.0f} mm', flush=True)


OWN = {'under_scarf': under_scarf, 'cut_slivers': cut_slivers, 'shift_gear': shift_gear, 'hang_tools': hang_tools,
       'order': order, 'even_weave': even_weave}
