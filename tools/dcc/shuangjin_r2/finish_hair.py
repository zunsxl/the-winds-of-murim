"""Finish the cards of an open, delivered Shuangjin R2 resident in place.

Call apply(ctx) once on the packed rig. Work in bind space, before building
the reduced meshes. No solver cache, scene reset, map bake or file writes.
"""
import numpy as np


def _ease(x):
    x = np.clip(x, 0., 1.)
    return x*x*(3. - 2.*x)


def _unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-10)


def _kind(uv):
    """hair_atlas.LAYOUT in Blender UVs. The last four families share U.

    Blender has no Pillow to import the atlas painter. The test checks the
    boundaries here against every lane of the painter, including flipped U.
    """
    u, v = uv.T
    return np.select((u < 1520/4096, u < 2560/4096, u < 3104/4096,
                      v > .5, v > .25, v > .125),
                     ('base', 'lock', 'fine', 'beard', 'lip', 'baby'), 'brow')


def _rows(t):
    """hair.mesh_of writes complete rows across each card, root first."""
    first = np.r_[0, np.flatnonzero(np.diff(t)) + 1]
    rails = np.diff(np.r_[first, len(t)])
    at = t[first]
    start = np.flatnonzero(at == 0.)
    last = np.r_[start[1:], len(at)] - 1
    if (not len(start) or start[0] or not np.all(at[last] == 1.) or
            np.any((rails < 2) | (rails > 3)) or np.any((np.diff(at) < 0) & (at[1:] != 0))):
        raise ValueError('Expected complete root-to-tip rows from the packed R2 groom')
    card = np.cumsum(at == 0.) - 1
    if np.any(rails != rails[start[card]]):
        raise ValueError('Missing rail on a hair card')
    return first, rails, at, start, last, card


def _sweep(kind, at, width, length, drop, gap):
    """Shape a single flowing arc within each lock. Distances in mm.

    Tied locks converge under the band. Only hanging locks well clear of the
    body can open out. A narrower wisp separates sooner than a heavy lock.
    """
    base, lock, fine = kind == 'base', kind == 'lock', kind == 'fine'
    beard, lip, baby = kind == 'beard', kind == 'lip', kind == 'baby'
    loose = _ease((gap - 5.)/8.) * _ease((drop - 20.)/50.)
    whisker = _ease((gap - 1.)/4.) * _ease((length - 12.)/20.)
    # The lip lane also covers close-shaved temples. Some of these ribbons
    # meet the skin only along one edge. Leave their width alone there.
    lip = lip * _ease((gap - .25)/1.25)
    thin = 1. - _ease((width - 3.)/6.)
    # The underlying scalp cards must keep their full coverage.
    taper = (base * loose * .59 + lock * (.38 + .25*thin) + fine * .36
             + beard * (.48 + .2*thin) + lip * .53 + baby * .42)
    gather = _ease((at - .50 + .23*thin)/(.50 + .23*thin))
    bow = 4.*at*(1. - at)
    reach = _ease((at - .1)/.9)
    narrow = taper * (gather + .16*bow)
    # Follow the mirrored strand pattern across the ribbon. Open the ends of
    # the curtain and let the finest whiskers carry past the solid chin.
    arc = (base*loose*1.05 + lock*1.85 + fine*2.3 + beard*.85 + lip*.48 + baby*.42)
    fan = loose*(base*1.8 + lock*2.4 + fine*2.9) + whisker*(beard*2.75 + lip*.95)
    # A long lock sways back into the comb. Stagger the bend by weight.
    turn = _ease(length/95.) * (lock | fine) * _ease((at - .24 - .18*thin)/.43)
    side = arc*bow*_ease(length/30.)*(1. - 2.*turn) + fan*reach
    extend = (whisker*(beard*(3.8 + 3.4*thin) + lip*1.9) + fine*loose*2.6)
    # Lift just the fine edge hairs through the skin earlier in their run.
    lift = baby * (.47*bow + .20*reach)
    return narrow, side, extend*reach, lift


def _fair(center, across, at, length):
    """Soften angular guide bends across the comb without sinking into the skull.

    Translate each row as one piece. Only the component along its width
    changes, so the ribbon keeps its thickness, crown and planted ends.
    """
    curve = center.copy()
    weight = .72*_ease((length - 30.)/45.) * (at > 0.) * (at < 1.)
    for _ in range(2):
        mid = (np.roll(curve, 1, axis=0) + np.roll(curve, -1, axis=0))*.5
        lateral = np.sum((mid - curve)*across, axis=1)
        curve += across*(weight*np.clip(lateral, -.001, .001))[:, None]
    return curve - center


def _folds(points, delta, normals, tri, owner):
    """Return the cards where a tight bend would fold a triangle."""
    def cross(v):
        a, b, c = v[tri].transpose(1, 0, 2)
        return np.cross(b - a, c - a)

    old = cross(points)
    new = cross((points + delta).astype('f').astype('d'))
    facing = normals[tri].mean(1)
    unsafe = ((new*facing).sum(1) <= .12*(old*facing).sum(1)) | ((new*old).sum(1) <= 0.)
    return np.unique(owner[tri[unsafe, 0]])


def _turned(points, first, start):
    """Detect a turn back along the centreline, even on a twisted ribbon."""
    rails = np.diff(np.r_[first, len(points)])
    center = np.add.reduceat(points, first, axis=0)/rails[:, None]
    step = np.diff(center, axis=0, prepend=center[:1])
    step[start] = 0.  # Never measure the jump between two separate cards.
    direction = _unit(step)
    cosine = np.sum(direction*np.roll(direction, 1, axis=0), axis=1)
    return np.minimum.reduceat(cosine, start) < np.cos(np.radians(124.))


def _protect(points, delta, normals, tri, first, start, last, owner, clearance):
    """Keep original cards at tight bends and touches against the skin.

    Narrowing a strip that only emerges along one edge can bury it, or
    expose a gap under a plait that returns to the skin. Measure the new
    edges too, leaving a small margin to check_hair's signed distances.
    """
    end = np.arange(len(points)) >= first[last[owner]]
    gap = clearance(points + delta, end)*1000.
    nearest = np.minimum.reduceat(gap, first)
    arch = np.maximum.reduceat(nearest, start)
    buried = np.maximum.reduceat(gap, first[start]) < -.1
    hold = buried | ((nearest[last] < 4.25) & (arch > 11.75))
    hold |= _turned(points + delta, first, start)
    hold[_folds(points, delta, normals, tri, owner)] = True
    delta[hold[owner]] = 0.
    return int(hold.sum())


def comb(points, normals, uv, t, dye, tri, clearance):
    """Return position changes in metres, point dye and a diagnostic record.

    clearance measures signed distances to the bind body in metres, with
    an optional mask for tips. root_t identifies the planted end. Some
    ribbons have fine tips at *both* ends on the atlas.
    """
    first, rails, at, start, last, card = _rows(t)
    row = np.repeat(np.arange(len(at)), rails)
    edge = first + rails - 1
    center = np.add.reduceat(points, first, axis=0)/rails[:, None]
    across = points[edge] - points[first]
    width = np.maximum.reduceat(np.linalg.norm(across, axis=1), start)*1000.
    step = np.diff(center, axis=0, prepend=center[:1])
    step[start] = 0.
    length = np.add.reduceat(np.linalg.norm(step, axis=1), start)*1000.
    drop = (center[start, 2] - center[last, 2])*1000.
    gap = clearance(center[last])*1000.
    kind = _kind(uv[first[start]])
    narrow, side, extend, lift = _sweep(kind[card], at, width[card], length[card], drop[card], gap[card])
    flip = np.sign(uv[edge, 0] - uv[first, 0])
    along = _unit(center[last] - center[last - 1])
    # Where the lower beard wraps back round the chin, let loose tips fall
    # under their own weight instead of continuing around the moulded form.
    fall = (kind == 'beard') * _ease((drop - 7.)/17.)
    along = _unit(along*(1. - .72*fall[:, None]) - np.array([0., 0., .72])*fall[:, None])
    up = _unit(normals[first] + normals[edge])
    axis = _unit(across)
    move = (axis*(side*flip)[:, None] + along[card]*extend[:, None] + up*lift[:, None])
    move += 1000.*_fair(center, axis, at, length[card])
    delta = move[row]*.001 - (points - center[row])*narrow[row, None]
    held = _protect(points, delta, normals, tri, first, start, last, card[row], clearance)

    # Give fibres on either side of the same lock different values. Change
    # neither hue nor the share of silver (Dye.a). Balance across each row.
    rail = (np.arange(len(t)) - first[row]) * 2./(rails[row] - 1) - 1.
    strength = np.where(kind == 'base', .11, np.where(kind == 'brow', 0., .19))
    # A nearly white beard has less headroom before FBX colours clip.
    peak = np.maximum.reduceat(dye[:, :3].max(axis=1), first)
    gain = np.minimum(strength[card], np.maximum(0., 1./np.maximum(peak, .01) - 1.))
    value = rail*flip[row]*gain[row]*_ease(t*4.)*(1. - .45*t)
    colour = dye.copy()
    colour[:, :3] *= 1. + value[:, None]
    return delta, colour, dict(cards=len(start), held=held, moved=int(np.any(delta, axis=1).sum()),
                               max_mm=round(float(np.linalg.norm(delta, axis=1).max()*1000), 3))


def _read(data, field, size=1, dtype='f'):
    out = np.empty(len(data)*size, dtype)
    data.foreach_get(field, out)
    return out.reshape(-1, size) if size > 1 else out


def _clearance(body):
    from mathutils.bvhtree import BVHTree

    body.calc_loop_triangles()
    tree = BVHTree.FromPolygons(_read(body.vertices, 'co', 3).tolist(),
                                _read(body.loop_triangles, 'vertices', 3, 'i').tolist(), all_triangles=True)

    def distance(points, end=None):
        gaps = []
        for i, point in enumerate(points):
            near, normal, _, gap = tree.find_nearest(point)
            outside = np.dot(point - near, normal) >= 0.
            if outside and gap > .004 and end is not None and end[i]:
                # At a sharp edge either adjacent face can win the export
                # check. Only consider a tip clear on both outward sides.
                outside = all(np.dot(point - foot, axis) >= 0.
                              for foot, axis, _, _ in tree.find_nearest_range(point, gap + 1e-6))
            gaps.append(gap if outside else -gap)
        return np.array(gaps)

    return distance


def apply(ctx):
    """Apply exactly the same bind-space offset to every hair expression."""
    obj = ctx.object('Hair')
    if obj is None or obj.data.materials[0].name != 'M_SJ2_Hair':
        raise ValueError('Expected a packed R2 resident with card hair')
    mesh = obj.data
    mesh.calc_loop_triangles()
    tri = _read(mesh.loop_triangles, 'vertices', 3, 'i')
    points = _read(mesh.vertices, 'co', 3).astype('d')
    loops = _read(mesh.loops, 'vertex_index', dtype='i')
    shading = _read(mesh.corner_normals, 'vector', 3)
    normal = np.empty_like(points)
    normal[loops] = shading
    uv = np.empty((len(points), 2))
    uv[loops] = _read(mesh.uv_layers['UVMap'].uv, 'vector', 2)
    dye = mesh.color_attributes['Dye'].data
    delta, colour, report = comb(points, normal, uv, _read(mesh.attributes['root_t'].data, 'value'),
                                 _read(dye, 'color', 4), tri, _clearance(ctx.body.data))
    if mesh.shape_keys:
        for block in mesh.shape_keys.key_blocks:
            changed = _read(block.data, 'co', 3) + delta
            block.data.foreach_set('co', changed.astype('f').ravel())
    mesh.vertices.foreach_set('co', (points + delta).astype('f').ravel())
    dye.foreach_set('color', colour.ravel())
    mesh.update()
    # Custom normals are encoded relative to the geometry Blender just changed.
    mesh.normals_split_custom_set(shading.tolist())
    mesh.update()
    ctx.notes['finish_hair'] = report
    return report
