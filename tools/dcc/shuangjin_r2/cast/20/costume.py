"""A step of 20's own: neighbouring layers that run through each other get their order back."""
import numpy as np

import core
from costume_press import order, smooth_rim
import garment as g


def calm_sculpt(w, at, reach, passes=300, arms=.25, neck=.3):
    """Even out relief that the old sculpt carries on the trunk, such as cords that hold nothing. at: its middle in the bind pose, reach: metres.
    Points that move with the arms by more than `arms` stay, so the armhole keeps its edge, and those
    of the collar, that move with the neck by more than `neck`.
    """
    b = w.body
    e = g.edges_of(b.tri[~b.gone])
    k = (g.step(reach, .6 * reach, np.linalg.norm(b.v - np.asarray(at), axis=1)) * g.step(arms, .3 * arms, b.arm) * ~b.head * g.step(neck, .8 * neck, b.neck))[:, None]
    count = np.maximum(np.bincount(e.ravel(), minlength=len(b.v)), 1)[:, None]
    v, n = b.v.copy(), b.vertex_normals(b.v, b.tri[~b.gone])
    level = lambda p: np.stack([np.bincount(e[:, 0], p[e[:, 1], q], len(p)) + np.bincount(e[:, 1], p[e[:, 0], q], len(p)) for q in range(3)], axis=1) / count
    for _ in range(25):
        n = g.unit(n + level(n))
    for _ in range(passes):                                     # only in and out: an edge between two cloths keeps its line
        v += .5 * k * n * g.dot(level(v) - v, n)[:, None]
    far = np.linalg.norm(v - b.v, axis=1)
    b.reshape(v)
    print(f'CALM SCULPT: {(far > .0005).sum()} points, at most {1000. * far.max():.1f} mm', flush=True)


def tuck_legs(w, legs, bands, high, gap=.003, pose='stance'):
    """Tuck the end of finished trouser legs into the wraps: below the wrap tops, and further down inside the sculpted wrap, where they
    came through in teeth. high: only below this height in the bind pose."""
    b = w.body
    own = b.leg[b.tri].min(axis=1) > .5
    low = b.tri[own & ~b.gone & (b.v[b.tri][..., 2].max(axis=1) < high)]
    covers = [g.Skin(b.move(b.v, b.w, pose), low)]
    for name in bands:
        band = w.named(name)[0]
        rows, cols, _ = band.notes['ring']
        q = g.grid_faces(rows, cols, closed=True)
        tri = np.concatenate((q[:, :3], q[:, [0, 2, 3]]))
        v = b.move(band.v[:rows * cols], g.dense(band.w)[:rows * cols], pose)
        if g.dot(b.vertex_normals(v, tri), v - v.mean(axis=0)).sum() < 0.:
            tri = tri[:, ::-1]
        covers.append(g.Skin(v, tri))
    for name in legs:
        leg = w.named(name)[0]
        table = g.dense(leg.w)
        p = b.move(leg.v, table, pose)
        old = p.copy()
        look = np.flatnonzero(leg.v[:, 2] < high + .03)
        middle = np.array([p[look[np.abs(p[look, 2] - z) < .015]].mean(axis=0) for z in p[look, 2]]) * [1., 1., 0.]
        flat = p[look] * [1., 1., 0.] - middle
        far = np.linalg.norm(flat, axis=1)
        way = flat / np.maximum(far, 1e-6)[:, None]
        for skin in covers:
            hit = skin.ray(p[look] + way * .06, -way, .12)[0]
            over = g.dot(p[look] - hit, way) + gap
            inwards = np.where(over > 0., over * g.step(.030, .020, over), 0.)      # what stands out further belongs to another part
            p[look] -= way * np.minimum(inwards, .8 * far)[:, None]
        leg.v = b.unpose(p, table, pose)
        if leg.near is not None and len(leg.near) == len(leg.v):
            leg.near = leg.near + b.unpose(p, table, pose) - b.unpose(old, table, pose)
        much = np.linalg.norm(p - old, axis=1)
        print(f'TUCK LEGS {name}: {int((much > 5e-4).sum())} points, at most {1000. * much.max():.0f} mm', flush=True)


def fresh_normals(w, places):
    """Work the shading normals of the body out anew where its relief was evened out. The stored ones still follow the old relief.
    places: [x, y, z, reach] in the bind pose. After every step that moves the body."""
    b, mesh = w.body, w.ctx.body.data
    _, vertex, normal = core.corners(mesh)
    tri = b.tri[~b.gone]
    a, c, d = b.v[tri].transpose(1, 0, 2)
    _, same = np.unique(b.v.round(6), axis=0, return_inverse=True)
    same = same.ravel()
    total = np.zeros((same.max() + 1, 3))
    face = np.cross(c - a, d - a)
    for k in range(3):
        np.add.at(total, same[tri[:, k]], face)
    fresh = g.unit(total)[same]
    k = np.max([g.step(q[3], .75 * q[3], np.linalg.norm(b.v - np.asarray(q[:3]), axis=1)) for q in places], axis=0) * ~b.head
    k = np.where(np.linalg.norm(total[same], axis=1) > 1e-12, k, 0.)[vertex][:, None]
    mesh.normals_split_custom_set(g.unit(g.lerp(normal, fresh[vertex], k)).tolist())
    mesh.update()
    turned = np.degrees(np.arccos(np.clip(g.dot(normal, fresh[vertex]), -1., 1.)))[k[:, 0] > .5]
    print(f'FRESH NORMALS: {len(turned)} corners, they were off by {np.median(turned):.1f} degrees at the median, {np.quantile(turned, .95):.1f} at p95', flush=True)


OWN = {'tuck_legs': tuck_legs, 'fresh_normals': fresh_normals, 'calm_hem': core.hook(16, 'costume').calm_hem, 'calm_sculpt': calm_sculpt, 'smooth_rim': smooth_rim, 'order': order}
