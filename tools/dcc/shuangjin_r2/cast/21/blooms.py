"""Round the two existing whorls of each offering peony in the packed florist rig."""

import numpy as np


# The peony in the right hand, then the five on the hip in stalk order.
# A tighter flower turns its lip upward and exposes less of the pollen.
OPEN = (.87, .68, .96, .72, .91, .80)
MADDER = ('88454B', '743844', '914D4D', '814048', '743D48', '854043')


def _whorl(points, flower, inner):
    """Shape the cup between its fixed base and heart. Rows run up the outside and back down."""
    import surface_palette

    base, heart = points[-2:]
    axis = heart - base
    axis /= np.linalg.norm(axis)
    rings = points[:-2].reshape(6, -1, 3)
    count = rings.shape[1]
    # Measure the flower in its own plane. Keep the stagger and tilt fitted
    # to each stalk, including the flower leaned away from the arm.
    spoke = rings[2] - base
    spoke -= (spoke @ axis)[:, None] * axis
    radius = np.median(np.linalg.norm(spoke, axis=1))
    side = spoke[0] / np.linalg.norm(spoke[0])
    across = np.cross(axis, side)
    phase = np.arange(2 * count) * np.pi / count
    roll = phase * (count // 3)
    # A tucked edge, a broad rounded lobe and a higher trailing edge.
    tuck = (.5 + .5 * np.cos(roll))**1.45
    wave = np.sin(phase * 3 + flower) + .65 * np.sin(phase * 2 - flower)
    spread = OPEN[flower] - .07 * inner
    lip = .76 + .24 * spread - .13 * tuck + .039 * np.sin(roll) + .031 * wave
    rise = .73 + .44 * (1 - spread) - .18 * tuck + .072 * wave
    if inner:
        # On the narrower inner whorl the same rise takes more of its radius.
        rise *= 1.62
    width = np.array([.11 + 0 * lip, .69 * lip, lip, lip - .047, .61 * lip, .19 + 0 * lip])
    height = np.array([0 * rise, .19 * rise, rise, rise + .032, .46 * rise, 0 * rise])
    turn = phase + np.array([-.22, -.15, 0., .012, -.10, -.17])[:, None]
    radial = np.cos(turn)[..., None] * side + np.sin(turn)[..., None] * across
    shape = base + radius * (width[..., None] * radial + height[..., None] * axis)
    for row in (0, 5):
        shape[row, ::2] = rings[row]
        shape[row, 1::2] = (rings[row] + np.roll(rings[row], -1, axis=0)) * .5

    # Madder deep at the foot, fading to dusty rose at the turned lip.
    strength = np.array([.56, .78, 1.15, 1.23, .84, .68])[:, None]
    shade = strength * (1 + .18 * inner + .057 * wave - .17 * tuck)
    rgb = shade[..., None] * surface_palette.linear(MADDER[flower])
    rgb[2:4] *= (1., 1.19, 1.12)
    return shape, rgb


def _petal_cuts(points, petals):
    """Pair each original ring edge with the shape and dye for its two samples."""
    # Each whorl has six rows and two cap centres. Subdivision interpolates
    # both UV sets, hand ownership, bone weights and the piece IDs.
    cuts, diagonals = [], []
    for flower, pair in enumerate(petals.reshape(6, 202)):
        for inner, ids in enumerate((pair[:110], pair[110:])):
            shape, rgb = _whorl(points[ids], flower, inner)
            rings = ids[:-2].reshape(6, -1)
            for lower, upper in zip(rings, rings[1:]):
                diagonals.extend(zip(lower.tolist(), np.roll(upper, -1).tolist()))
            for row, xyz, colour in zip(rings, shape, rgb):
                for j, k in enumerate(row):
                    a, b = int(k), int(row[(j + 1) % len(row)])
                    cuts.append((a, b, xyz[2*j:2*j+2], colour[2*j:2*j+2]))
    return cuts, diagonals


def apply(ctx):
    """Split only the circumferential edges. Keep the caps, materials, UV seams and rig."""
    import bmesh
    import core
    import surface

    obj = ctx.gear
    names, piece = surface.pieces(obj)
    labels = np.asarray(names)[piece]
    petals = np.flatnonzero(labels == 'back/Offering blossom')
    leaves = np.flatnonzero(labels == 'back/Bouquet greens')
    if ctx.p.i != 21 or (len(petals), len(leaves)) != (1212, 220):
        raise ValueError('Expected the six packed florist peonies and ten leaves')
    points = core.vertices(obj)
    cuts, diagonals = _petal_cuts(points, petals)
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    # Restore the original loft quads before cutting. A split on just one
    # side of a long triangle would turn the new lip back over itself.
    diagonals = [bm.edges.get((bm.verts[a], bm.verts[b])) for a, b in diagonals]
    bmesh.ops.dissolve_edges(bm, edges=diagonals, use_verts=False)
    bm.verts.ensure_lookup_table()
    edges = [bm.edges.get((bm.verts[a], bm.verts[b])) for a, b, _, _ in cuts]
    if None in edges:
        raise ValueError('Peony ring order differs from the packed florist')
    bmesh.ops.subdivide_edges(bm, edges=edges, cuts=1, use_grid_fill=True)
    bm.verts.ensure_lookup_table()
    bm.verts.index_update()
    dye = bm.verts.layers.float_color['Dye']
    for first, last, xyz, colour in cuts:
        a, b = bm.verts[first], bm.verts[last]
        mid, = (e.other_vert(a) for e in a.link_edges if e.other_vert(a).index >= len(points)
                and bm.edges.get((e.other_vert(a), b)))
        for vert, co, rgb in zip((a, mid), xyz, colour):
            vert.co = co
            vert[dye] = (*rgb, vert[dye][3])
            for edge in vert.link_edges:
                edge.smooth = True
            for face in vert.link_faces:
                face.smooth = True
    # The folded blades already have a midrib. Round the planes into it
    # without smoothing across the knife edges or moving the fitted ends.
    for i, leaf in enumerate(leaves.reshape(10, 22)):
        for j, row in enumerate(leaf[:-2].reshape(5, 4)):
            ridge = points[row[1]] - points[row[3]]
            for k, index in enumerate(row):
                vert = bm.verts[int(index)]
                tint = (.75, .88, 1.05, 1.22, 1.08)[j] * (1.32 if k == 1 else 1.)
                vert[dye] = (*(np.array(vert[dye][:3]) * tint), vert[dye][3])
                if 0 < j < 4:
                    vert.co = points[index] + ridge * (.28 * np.sin(i + j) * (1 - k) if k % 2 == 0 else .33)
                    # Keep the tiny end caps flat and separate from the blade.
                    for face in vert.link_faces:
                        face.smooth = True
                for edge in vert.link_edges:
                    edge.smooth = k % 2 == 1 or edge.other_vert(vert).index not in leaf[k:20:4]
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    # Discard the old split normals only on the reshaped surfaces.
    _, corner, _ = core.corners(mesh)
    layer = mesh.attributes['custom_normal'].data
    values = np.empty((len(corner), 2), 'i')
    layer.foreach_get('value', values.ravel())
    values[np.isin(corner, np.r_[petals, leaves]) | (corner >= len(points))] = 0
    layer.foreach_set('value', values.ravel())
    mesh.update()
