"""Bare skin under and beside the clothes: which points of the sculpt it is, so that no step takes it away, and the guard that looks for a hole in the neck."""
import bpy
import numpy as np

import core
import garment as g
import strip


def bare_points(ctx, count):
    """How much of the skin mask's bare skin every point of the body has, from 0 to 1."""
    mesh = ctx.body.data
    image = bpy.data.images.load(str(core.map_path(ctx.p, 'MSK')), check_existing=True)
    wide, high = image.size
    pixels = np.empty(wide * high * 4, 'f')
    image.pixels.foreach_get(pixels)
    pixels = pixels.reshape(high, wide, 4)
    uv, corner = np.empty(2 * len(mesh.loops), 'f'), np.empty(len(mesh.loops), 'i')
    mesh.uv_layers['UVMap'].uv.foreach_get('vector', uv)
    mesh.loops.foreach_get('vertex_index', corner)
    slot, sides = np.empty(len(mesh.polygons), 'i'), np.empty(len(mesh.polygons), 'i')
    mesh.polygons.foreach_get('material_index', slot)
    mesh.polygons.foreach_get('loop_total', sides)
    on_body = np.repeat(slot, sides) == 0                       # the face has a chart of its own
    x, y = np.minimum(((uv.reshape(-1, 2) % 1.) * [wide, high]).astype(int), [wide - 1, high - 1]).T
    skin = (pixels[y, x, 0] > .4) & (pixels[y, x, 2] < .4)
    return np.bincount(corner[on_body], skin[on_body], count) / np.maximum(np.bincount(corner[on_body], minlength=count), 1)


def painted(ctx, count):
    """How much of bare skin and of hair the skin mask gives every point of the body, from 0 to 1.

    The mask of the first pass leaves out most napes. What it does not call skin may be skin all the same.
    """
    mesh = ctx.body.data
    image = bpy.data.images.load(str(core.map_path(ctx.p, 'MSK')), check_existing=True)
    wide, high = image.size
    pixels = np.empty(wide * high * 4, 'f')
    image.pixels.foreach_get(pixels)
    pixels = pixels.reshape(high, wide, 4)
    uv, corner = np.empty(2 * len(mesh.loops), 'f'), np.empty(len(mesh.loops), 'i')
    mesh.uv_layers['UVMap'].uv.foreach_get('vector', uv)
    mesh.loops.foreach_get('vertex_index', corner)
    slot, sides = np.empty(len(mesh.polygons), 'i'), np.empty(len(mesh.polygons), 'i')
    mesh.polygons.foreach_get('material_index', slot)
    mesh.polygons.foreach_get('loop_total', sides)
    on_body = np.repeat(slot, sides) == 0                       # the face has a chart of its own
    x, y = np.minimum(((uv.reshape(-1, 2) % 1.) * [wide, high]).astype(int), [wide - 1, high - 1]).T
    hair = pixels[y, x, 2] > .4
    many = np.maximum(np.bincount(corner[on_body], minlength=count), 1)
    return [np.bincount(corner[on_body], q[on_body], count) / many for q in ((pixels[y, x, 0] > .4) & ~hair, hair)]


def _grow(m):
    """A mask and its neighbours up, down and to the sides."""
    out = m.copy()
    out[1:] |= m[:-1]
    out[:-1] |= m[1:]
    out[:, 1:] |= m[:, :-1]
    out[:, :-1] |= m[:, 1:]
    return out


def _spots(m):
    """The connected spots of a mask, each as a mask."""
    number = np.arange(m.size).reshape(m.shape)
    beside, below = m[:, 1:] & m[:, :-1], m[1:] & m[:-1]
    pairs = np.concatenate((np.stack((number[:, :-1][beside], number[:, 1:][beside]), axis=1), np.stack((number[:-1][below], number[1:][below]), axis=1)))
    label = strip.islands(m.size, np.c_[pairs, pairs[:, 1]]).reshape(m.shape) if len(pairs) else number
    return [(label == k) & m for k in np.unique(label[m])]


def open_neck(b, cloth, mask, first, pose='bind', reach=.15, px=.0025):
    """The largest hole in the neck that a camera could meet from outside: square metres, its place, the view.

    b: the wearer after conceal(). cloth: the finished garments. mask: from painted(). first: the points and weights of the body
    before anybody was dressed, when it was closed. pose: a leaning or turned head can open a gap between collar and neck.
    45 views round the neck compare every pixel with the closed body. It is a hole
      where one looks at the inside of the body; that needs no mask,
      where the mask says skin and what one meets lies more than 12 mm further in, or there is nothing,
      where one meets clothes or nothing more than 40 mm further in and most of what surrounds the spot is untouched body.
    The body must have an open edge beside it. A hair lock that only became slimmer has none. Painted hair and the face are left out.
    """
    skin, hair = mask
    v0, w0 = first
    body, worn, old = b.v, core.vertices(cloth), v0
    middle = np.array([b.joint('neck_01'), b.joint('head')])
    if pose != 'bind':
        body, worn, old = b.move(b.v, b.w, pose), b.move(worn, g.weights_of(cloth, b.names), pose), b.move(v0, w0, pose)
        middle = b.move(middle, np.eye(len(b.names))[[b.col['neck_01'], b.col['head']]], pose)
    middle = middle.mean(axis=0)
    close = lambda v, t: t[np.linalg.norm(v[t].mean(axis=1) - middle, axis=1) < .75]
    which = np.flatnonzero(np.linalg.norm(old[b.tri].mean(axis=1) - middle, axis=1) < .75)
    was, kept, cover = b.tri[which], close(body, b.tri[~b.gone]), close(worn, strip.triangles(cloth.data))
    before, now = g.Skin(old, was).bvh, g.Skin(np.concatenate((body, worn)), np.concatenate((kept, cover + len(body)))).bvh
    bare = (skin[b.tri[which]] > .5).all(axis=1)
    out = (hair[b.tri[which]] > .5).any(axis=1) | b.face[which]
    side, count = np.unique(np.sort(np.concatenate((kept[:, :2], kept[:, 1:], kept[:, [2, 0]])), axis=1), axis=0, return_counts=True)
    torn = body[side[count == 1]].mean(axis=1)
    torn = torn[np.linalg.norm(torn - middle, axis=1) < reach + .02]
    n = int(np.ceil(reach / px))
    across = np.arange(-n, n + 1) * px
    best = 0., middle, (0, 0)
    for up in (-20, 0, 25):
        for turn in range(0, 360, 24):
            a, e = np.radians(turn), np.radians(up)
            way = np.array([np.sin(a) * np.cos(e), -np.cos(a) * np.cos(e), np.sin(e)])
            right = np.array([np.cos(a), np.sin(a), 0.])
            high = np.cross(way, right)
            high = high if high[2] > 0. else -high
            start = middle + way * .8 + across[None, :, None] * right + across[:, None, None] * high
            size = start.shape[:2]
            at, deep = np.zeros(start.shape), np.full(size, np.nan)
            isbare, isout, outside, within = (np.zeros(size, bool) for _ in range(4))
            back = (-way).tolist()
            for i, j in np.argwhere(across[:, None] ** 2 + across[None] ** 2 < reach * reach):
                o = start[i, j].tolist()
                hit, normal, face, far = before.ray_cast(o, back, 1.6)
                if hit is None or np.dot(normal, way) <= 0.:
                    continue
                at[i, j] = hit
                if np.linalg.norm(at[i, j] - middle) > reach:
                    continue
                isbare[i, j], isout[i, j] = bare[face], out[face]
                got, normal, face, further = now.ray_cast(o, back, 1.6)
                deep[i, j] = 9. if got is None else further - far
                if got is not None and face < len(kept):
                    front = np.dot(normal, way) > 0.
                    outside[i, j], within[i, j] = front, not front
            looked = ~np.isnan(deep) & ~isout
            deep = np.nan_to_num(deep)
            whole = outside & (abs(deep) < .004)
            opened = lambda m: _grow(~_grow(~m)) & m
            through = opened(looked & (deep > .040) & ~within & ~outside)
            for spot in _spots(through):
                ring = _grow(_grow(spot)) & ~spot
                if whole[ring].mean() < .5:
                    through &= ~spot
            hole = through | opened(looked & (within | isbare & (deep > .012)))
            for spot in _spots(hole):
                area = spot.sum() * px * px
                if area <= max(best[0], 20e-6) or not len(torn):
                    continue
                rim = at[spot & _grow(~spot)]
                gap = np.sqrt(((rim[:, None] - torn[None]) ** 2).sum(axis=2).min(axis=1))
                if (gap < .008).mean() >= .35:
                    best = float(area), at[spot].mean(axis=0), (turn, up)
    return best


def same_neck(ctx, b, cloth, mask, first, most=25e-6):
    """Stop the build when a hole in the neck can be seen. Under a collar skin may go.

    It looks in the bind pose, and in the stance of everybody who has a "stance" table in costume.json.
    """
    for pose in ('bind', 'stance') if ctx.settings('costume').get('stance') else ('bind',):
        area, at, (turn, up) = open_neck(b, cloth, mask, first, pose)
        if area > most:
            raise ValueError(f'{ctx.p.i:02d} {ctx.p.key}: the costume left a hole in the neck, {area * 1e6:.0f} mm2 at {np.round(at, 3).tolist()} '
                             f'in the {pose} pose, seen from {turn} degrees, {up} up. A step took skin away that no garment covers')
    print(f'NECK {ctx.p.i:02d} closed', flush=True)
