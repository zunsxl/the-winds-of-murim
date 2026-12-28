"""A step of 07's own: folds that start at the armpits, the elbows, the yoke rope and the sash."""
import numpy as np

import core
import costume_ties as ties
from costume_press import Held, order, triangles as _triangles
import garment as g


def _bowed(q, rng, at, d, sign, long, facing):
    """A round ridge for Held.ridges(), with one flank steeper than the other and a shallow hollow on both sides."""
    wide = q.get('wide', .014) * (.75 + .7 * at) * np.where(sign * rng.choice((-1., 1.)) > 0., .75, 1.2)
    env = q.get('high', .006) * rng.uniform(.65, 1.) * g.step(0., min(.18, .02 / max(long, .02)), at) * g.step(1., .35, at)
    return env * np.exp(-(d / wide) ** 2) * facing, .6 * env * np.exp(-((d / wide - 1.75) / .75) ** 2) * facing


def pulled(w, name, pulls, along=(), over=(), pose='stance', shade=.20, most=.016, soft=()):
    """The folds of costume_press.pulled(), rounder and with softer hollows. The settings are the same, without `still` and `wide_soft`."""
    cloth = Held(w, name, pose)
    cloth.soften(soft, straight=True)                               # straight in or out, or the seam would run in a zigzag
    up, down = cloth.ridges(pulls, _bowed)
    cloth.hold_down(over, up, down)
    high = np.clip(up - down * g.step(0., .5, 1. - up / np.maximum(down, 1e-6)), -most, most)
    for _ in range(3):
        high = np.maximum(high, cloth.mean(high[:, None])[:, 0] - .0015)    # no pit where two folds meet
    for _ in range(2):
        high = .6 * high + .4 * cloth.mean(high[:, None])[:, 0]
    cloth.press(high, along, shade)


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


def round_skeins(w, group, rows=17, sides=6):
    """Round each closed loop without moving the turns at the bar or the narrow waist under the ties."""
    import bmesh
    import strip

    mesh = w.ctx.gear.data
    # The pinned hanks are grids of rings, in path order. Split only the long edges,
    # keeping the wrap, dye and skin weights on both sides of each UV seam.
    at = np.flatnonzero(strip.pick(w.ctx, [group])).reshape(-1, rows, sides)
    points = core.vertices(w.ctx.gear)[at]
    run = np.roll(points, -1, axis=1) - points
    size = np.linalg.norm(run, axis=-1, keepdims=True)
    direction = g.unit(run)
    tangent = g.unit(direction + np.roll(direction, 1, axis=1))

    # Sample each cubic Hermite segment at one and two thirds. Tangents scaled by chord length
    # keep a long hanging side from pulling the short turn beside it out of shape.
    def between(t):
        bend = (1. - t) * tangent - t * np.roll(tangent, -1, axis=1)
        return points + t * t * (3. - 2. * t) * run + t * (1. - t) * size * bend

    before = np.roll(between(2. / 3.), 1, axis=1)
    after = between(1. / 3.)
    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        bm.verts.ensure_lookup_table()
        edges = [bm.edges.get((bm.verts[a], bm.verts[b])) for a, b in zip(at.ravel(), np.roll(at, -1, axis=1).ravel())]
        if not edges or None in edges:
            raise ValueError(f'Expected closed {rows} by {sides} loops for {group}')
        bmesh.ops.subdivide_edges(bm, edges=edges, cuts=2, use_grid_fill=True)
        bm.verts.index_update()
        bm.verts.ensure_lookup_table()
        # Each old point now has one new neighbour in each direction along the yarn.
        count = len(mesh.vertices)
        for index, along, a, b in zip(at.ravel(), tangent.reshape(-1, 3), before.reshape(-1, 3), after.reshape(-1, 3)):
            v = bm.verts[index]
            near = [e.other_vert(v) for e in v.link_edges if e.other_vert(v).index >= count]
            left, right = sorted(near, key=lambda q: (q.co - v.co).dot(along))
            left.co, right.co = a, b
        bm.to_mesh(mesh)
    finally:
        bm.free()
    mesh.update()


def tilt_paddles(w, height, tilt, spread):
    """Fan the two paddles about the lash so the broad ends rest clear of each other and the yarn."""
    import pose_props
    from pose_rig import turn
    import strip

    gear = w.ctx.gear
    v = core.vertices(gear)
    islands = pose_props.islands(gear)

    def pair(name):
        # The two shafts and their bands occur in the same order in the pinned mesh.
        first, second = np.unique(islands[strip.pick(w.ctx, ['back/' + name])])
        return first, second

    for shaft, band, angle in zip(pair('Stirring paddle'), pair('Madder stain'), (spread, -spread)):
        wood = v[islands == shaft]
        centre = wood.mean(axis=0)
        axis = np.linalg.svd(wood - centre, full_matrices=False)[2][0]
        pivot = centre + axis * ((height - centre[2]) / axis[2])
        move = (islands == shaft) | (islands == band)
        rotation = turn((1, 0, 0), tilt) @ turn((0, 1, 0), angle)
        v[move] = pivot + (v[move] - pivot) @ rotation.T
    gear.data.vertices.foreach_set('co', v.astype('f').ravel())
    gear.data.update()


def round_hem(w, name, top, low, passes):
    """Let a skirt's hem pass from one leg to the other in a bow. Its weights follow a leg from one column on, and there the hem had a
    corner with a notch in the long step. top, low: heights in the bind pose between which this sets in."""
    piece = w.named(name)[0]
    rows, cols, ring = piece.notes['grid']
    size, table = rows * cols, g.dense(piece.w)
    old = table[:size].reshape(rows, cols, -1)
    soft = old.copy()
    for _ in range(passes):
        soft[:, 1:-1] = .25 * soft[:, :-2] + .5 * soft[:, 1:-1] + .25 * soft[:, 2:]
    k = g.step(top, low, piece.v[:size, 2]).reshape(rows, cols, 1)
    new = g.lerp(old, soft, k).reshape(size, -1)
    piece.w = np.concatenate((new, new, new[ring]))
    print(f'ROUND HEM {name}: {int((np.abs(new - table[:size]).max(axis=1) > .02).sum())} points', flush=True)


def lay_rope(w, name, on, low, high, sides, gap=.0004, most=.03, pose='stance'):
    """Let a finished rope down on the shoulder where the cloth under it has sunk. low, high: heights in the bind pose where that
    may happen. sides: points round the rope."""
    b, piece = w.body, w.named(name)[0]
    cloth = [w.named(n)[0] for n in on]
    base = np.cumsum([0] + [len(q.v) for q in cloth])
    skin = g.Skin(np.concatenate([b.move(q.v, g.dense(q.w), pose) for q in cloth]), np.concatenate([_triangles(q) + k for q, k in zip(cloth, base)]))
    table, count = g.dense(piece.w), (len(piece.v) - 2) // sides
    p = b.move(piece.v, table, pose)
    ring = p[:count * sides].reshape(count, sides, 3)
    line, home = ring.mean(axis=1), piece.v[:count * sides].reshape(count, sides, 3).mean(axis=1)[:, 2]
    thick = np.linalg.norm(ring - line[:, None], axis=2).mean()
    co, n, _, far = skin.nearest(line)
    air = np.where((home > low) & (home < high), np.clip(far - thick - gap, 0., most), 0.)
    for _ in range(6):                                           # a rope bends softly
        wide = np.pad(air, 1, 'edge')
        air = np.minimum(air, .25 * wide[:-2] + .5 * air + .25 * wide[2:] + .001)
    way = g.unit(co - line)
    move = way * air[:, None]
    piece.v = b.unpose(p + np.concatenate((np.repeat(move, sides, axis=0), move[[0, -1]])), table, pose)
    print(f'LAY ROPE {name}: {int((air > 5e-4).sum())} of {count} rings, by at most {1000. * air.max():.0f} mm, {thick * 1000.:.1f} mm thick', flush=True)


def lash(w, name, prop, across, behind, pole, colour, radius=.0027, rise=.0095, turns=2):
    """Bind upright sticks to a cross pole with turns of cord that cross over the sticks. All of it is one hard thing with the prop.

    across: [from, to] in x that the sticks take up. behind: y of their far side. pole: its y, z and radius. Bind pose, metres.
    """
    held = ties._anchor(w, ['prop', prop])[1]
    y, z, thick = pole
    left, right = across[0] - radius - .0006, across[1] + radius + .0006
    back, front, reach = behind + radius + .0003, y - thick - radius, thick + radius + .0006
    for side in (1., -1.):
        for k in range(turns):
            lift = (k - .5 * (turns - 1)) * 2.1 * radius
            a, b = (left, right) if side > 0. else (right, left)
            far = back + (0. if side > 0. else 1.5 * radius)     # the second pair lies on the first
            path = [(a, far - .004, z - rise + lift), (g.lerp(a, b, .18), far, z - .64 * rise + lift), (g.lerp(a, b, .82), far, z + .64 * rise + lift),
                    (b, far - .004, z + rise + lift), (b, y + .008, z + reach), (g.lerp(b, a, .1), y - .004, z + reach), (g.lerp(b, a, .5), front, z),
                    (g.lerp(b, a, .9), y - .004, z - reach), (a, y + .008, z - reach)]
            line = g.curve(np.array(path), 40, closed=True)
            piece = g.tube(name, 'Rope', line, radius, colour, 6, closed=True, seed=41 + k + int(side), kind='cord')
            w.add(g.rigid(piece, held))
    print(f'LASH {name}: {2 * turns} turns round {prop}', flush=True)


OWN = {'lash': lash, 'round_skeins': round_skeins, 'tilt_paddles': tilt_paddles, 'round_hem': round_hem, 'lay_rope': lay_rope,
       'calm_hem': core.hook(16, 'costume').calm_hem, 'shift_gear': shift_gear, 'pulled': pulled, 'order': order}
