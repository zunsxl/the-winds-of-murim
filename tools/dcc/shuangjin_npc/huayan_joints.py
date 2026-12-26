"""Round Hua Yan's knees and elbows in flexion, in Blender metres.

Each source knee has 54 vertices, and the skin on the point of each elbow
follows the upper arm for 7 cm past the hinge. Split the bare skin round the
knee, then lay one smooth transition from parent to child bones across each
joint. All original vertices keep their index, position, normal and UVs.
"""
import numpy as np

from huayan_weights import ease, limit

# Bend centre and half width of the transition along the limb, in metres.
# Each pair is the flexor side and the outside of the bend.
JOINTS = {
    'knee_l': dict(parent=('thigh_l', 'thigh_twist_01_l', 'thigh_twist_02_l'),
                   child=('calf_l', 'calf_twist_02_l', 'calf_twist_01_l'), end='foot_l',
                   out=(0., -1., 0.), radius=.052, centre=(.002, .016), width=(.032, .060),
                   fade=(-.125, -.085, .200, .245)),
    'elbow_l': dict(parent=('upperarm_l', 'upperarm_twist_01_l', 'upperarm_twist_02_l'),
                    child=('lowerarm_l', 'lowerarm_twist_02_l', 'lowerarm_twist_01_l'), end='hand_l',
                    out=(0., 1., 0.), radius=.036, centre=(0., .004), width=(.022, .050),
                    fade=(-.100, -.060, .130, .165)),
}
for _name in ('knee', 'elbow'):
    _j = dict(JOINTS[_name+'_l'])
    for _k in ('parent', 'child'):
        _j[_k] = tuple(b[:-1]+'r' for b in _j[_k])
    JOINTS[_name+'_r'] = dict(_j, end=_j['end'][:-1]+'r')
SPLIT = (.290, .610)    # height of the refined knee skin
ROUND = .62             # share of the smooth curve added to a split edge


def split(points, tri, uv, normal, mat, weights, main):
    """Bisect knee edges once. Return arrays with new vertices and faces appended.

    The first face of each split keeps its index, so untouched faces and all
    source corners can still be compared by position in the arrays.
    """
    n = len(points)
    free = np.ones(n, dtype=bool)
    free[tri[mat != 0]] = False
    free &= main & (points[:, 2] > SPLIT[0]) & (points[:, 2] < SPLIT[1]) & (abs(points[:, 0]) < .2)
    edge = np.stack([tri, np.roll(tri, -1, axis=1)], axis=2)
    marked = free[edge].all(2)
    pairs = np.sort(edge[marked], axis=1)
    pairs, inverse = np.unique(pairs, axis=0, return_inverse=True)
    middle = np.full(tri.shape, -1)
    middle[marked] = n+inverse.ravel()
    # Bend each half edge towards the tangent planes at its two ends.
    smooth = np.zeros((n, 3))
    np.add.at(smooth, tri.ravel(), normal.reshape(-1, 3))
    smooth /= np.maximum(np.linalg.norm(smooth, axis=1, keepdims=True), 1.e-9)
    a, b = points[pairs[:, 0]], points[pairs[:, 1]]
    na, nb = smooth[pairs[:, 0]], smooth[pairs[:, 1]]
    mid = .5*(a+b)
    lift = -.5*(((mid-a)*na).sum(1, keepdims=True)*na + ((mid-b)*nb).sum(1, keepdims=True)*nb)
    mid += ROUND*lift
    faces, coords, normals, slots = tri.copy(), uv.copy(), normal.copy(), [mat]
    extra = [[], [], []]
    for f in np.flatnonzero(marked.any(1)):
        # Rotate each face to one of three standard patterns.
        corner = [(tri[f, i], uv[f, i], normal[f, i]) for i in range(3)]
        half = [None if middle[f, i] < 0 else
                (middle[f, i], .5*(uv[f, i]+uv[f, (i+1) % 3]), normal[f, i]+normal[f, (i+1) % 3])
                for i in range(3)]
        ring = [q for i in range(3) for q in (corner[i], half[i]) if q is not None]
        if len(ring) == 6:
            c0, m0, c1, m1, c2, m2 = ring
            parts = [(c0, m0, m2), (m0, c1, m1), (m2, m1, c2), (m0, m1, m2)]
        elif len(ring) == 5:
            k = next(i for i in range(3) if half[i] is None)
            c0, c1, m1, c2, m2 = (corner[k], corner[(k+1) % 3], half[(k+1) % 3],
                                  corner[(k+2) % 3], half[(k+2) % 3])
            parts = [(m2, m1, c2), (c0, c1, m1), (c0, m1, m2)]
        else:
            k = next(i for i in range(3) if half[i] is not None)
            c0, m0, c1, c2 = corner[k], half[k], corner[(k+1) % 3], corner[(k+2) % 3]
            parts = [(c0, m0, c2), (m0, c1, c2)]
        for j, part in enumerate(parts):
            rows = [np.array([q[i] for q in part]) for i in range(3)]
            if j == 0:
                faces[f], coords[f], normals[f] = rows
            else:
                for store, row in zip(extra, rows):
                    store.append(row)
    faces = np.concatenate([faces, extra[0]])
    coords = np.concatenate([coords, np.asarray(extra[1], dtype=coords.dtype)])
    normals = np.concatenate([normals, extra[2]])
    normals = normals/np.maximum(np.linalg.norm(normals, axis=2, keepdims=True), 1.e-9)
    slots = np.concatenate([mat, np.zeros(len(extra[0]), dtype=mat.dtype)])
    return (np.concatenate([points, mid.astype(points.dtype)]), faces, coords, normals, slots,
            np.concatenate([weights, .5*(weights[pairs[:, 0]]+weights[pairs[:, 1]])]),
            np.concatenate([main, np.ones(len(pairs), dtype=bool)]))


def refine(points, tri, uv, normal, mat, weights, main, levels=2):
    for _ in range(levels):
        points, tri, uv, normal, mat, weights, main = split(points, tri, uv, normal, mat, weights, main)
    return points, tri, uv, normal, mat, weights, main


def bend(v, weights, names, heads, main, joints=JOINTS):
    """Replace the parent to child transition across all four hinges."""
    result = weights.copy()
    for joint in joints.values():
        parent = [names.index(b) for b in joint['parent']]
        child = [names.index(b) for b in joint['child']]
        hinge = heads[child[0]]
        along = heads[names.index(joint['end'])]-heads[parent[0]]
        along /= np.linalg.norm(along)
        out = np.array(joint['out'])
        out -= (out@along)*along
        out /= np.linalg.norm(out)
        d = v-hinge
        s, r = d@along, d@out
        lateral = np.linalg.norm(d-s[:, None]*along, axis=1)
        a, b, c, e = joint['fade']
        amount = ease(a, b, s)*ease(e, c, s)*(main & (lateral < .105))
        # Hands and the other leg can pass near a joint. Require its own bones.
        amount *= weights[:, parent+child].sum(1) > .98
        ids = np.flatnonzero(amount > 0.)
        side = np.clip(r[ids]/joint['radius'], -1., 1.)*.5+.5
        middle = joint['centre'][0]+(joint['centre'][1]-joint['centre'][0])*side
        half = joint['width'][0]+(joint['width'][1]-joint['width'][0])*side
        f = ease(-1., 1., (s[ids]-middle)/half)

        def shares(bones):
            # Twist bones keep their share at each distance along the limb.
            w = weights[ids][:, bones]
            k = np.exp(-.5*((s[ids][:, None]-knots)/.010)**2)
            table = k.T@w+1.e-9*np.eye(1, len(bones), 2 if bones is parent else 0)
            table /= table.sum(1, keepdims=True)
            return np.stack([np.interp(s[ids], knots, col) for col in table.T], axis=1)
        knots = np.linspace(a, e, 45)
        target = np.zeros((len(ids), weights.shape[1]))
        target[:, parent] = shares(parent)*(1.-f)[:, None]
        target[:, child] += shares(child)*f[:, None]
        old = weights[ids]
        result[ids] = limit(old+(target-old)*amount[ids, None])
    return result
