"""Smooth the pruned skin weights on Hua Yan's torso, knees and elbows.

The source keeps the four largest of five or more near-equal influences, so
a bone can drop from .17 to nothing across one edge and fold the skin. Work
on the dense weights in metres, using NumPy only so Blender can run it. No
position, normal, UV or bone changes. Outside REGIONS every weight is kept.
"""
import numpy as np

# Where weights may change, in rest-pose metres, most specific box first. Only
# the bones starting with these names may gain or lose weight there, and no
# vertex may exchange more than the limit (half the L1 distance, 1 is all).
REGIONS = {
    'elbow_l': dict(low=(.19, -.09, .93), high=(.41, .11, 1.20), limit=1.,
                    bones=('upperarm', 'lowerarm')),
    'elbow_r': dict(low=(-.41, -.09, .93), high=(-.19, .11, 1.20), limit=1.,
                    bones=('upperarm', 'lowerarm')),
    'knee_l': dict(low=(0., -.13, .21), high=(.20, .13, .64), limit=.86,
                   bones=('thigh', 'calf')),
    'knee_r': dict(low=(-.20, -.13, .21), high=(0., .13, .64), limit=.86,
                   bones=('thigh', 'calf')),
    'torso': dict(low=(-.27, -.20, .74), high=(.27, .20, 1.34), limit=.90,
                  bones=('pelvis', 'spine', 'thigh', 'clavicle', 'upperarm', 'neck')),
}
SPINE = ('pelvis', 'spine_01', 'spine_02', 'spine_03', 'spine_04', 'spine_05')
BLUR = .016     # diffusion length on the torso in metres
HAIR = .035     # locks fused to the back follow the skin this far from the root


def ease(a, b, x):
    t = np.clip((x-a)/(b-a), 0., 1.)
    return t*t*(3.-2.*t)


def inside(name, v):
    box = REGIONS[name]
    return ((v >= box['low']) & (v <= box['high'])).all(1)


def islands(tri, count):
    """Label connected components by repeated minimum propagation."""
    label = np.arange(count)
    edges = np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]]])
    while True:
        low = np.minimum(label[edges[:, 0]], label[edges[:, 1]])
        new = label.copy()
        np.minimum.at(new, edges[:, 0], low)
        np.minimum.at(new, edges[:, 1], low)
        np.minimum.at(new, label[edges[:, 0]], low)
        np.minimum.at(new, label[edges[:, 1]], low)
        new = new[new]
        if np.array_equal(new, label):
            return label
        label = new


def links(v, tri):
    """Cotangent edge weights and vertex areas, clamped to stay positive."""
    p = v[tri]
    a, b, w = [], [], []
    for i in range(3):
        j, k = (i+1) % 3, (i+2) % 3
        u, s = p[:, j]-p[:, i], p[:, k]-p[:, i]
        area = np.maximum(np.linalg.norm(np.cross(u, s), axis=1), 1.e-12)
        a.append(tri[:, j])
        b.append(tri[:, k])
        w.append(np.clip((u*s).sum(1)/area, .02, 20.)*.5)
    third = np.linalg.norm(np.cross(p[:, 1]-p[:, 0], p[:, 2]-p[:, 0]), axis=1)/6.
    mass = np.bincount(tri.ravel(), np.repeat(third, 3), len(v))+1.e-10
    return np.concatenate(a), np.concatenate(b), np.concatenate(w), mass


def reach(v, tri, seeds, limit):
    """Edge-path distance from the seed vertices, up to the limit."""
    edges = np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]])
    span = np.linalg.norm(v[edges[:, 0]]-v[edges[:, 1]], axis=1)
    dist = np.where(seeds, 0., np.inf)
    while True:
        new = dist.copy()
        np.minimum.at(new, edges[:, 0], dist[edges[:, 1]]+span)
        np.minimum.at(new, edges[:, 1], dist[edges[:, 0]]+span)
        new[new > limit] = np.inf
        if np.array_equal(new, dist):
            return dist
        dist = new


def diffuse(v, tri, weights, length, steps=2):
    """Implicit heat flow along the surface. Zero length leaves a vertex fixed."""
    a, b, cot, mass = links(v, tri)
    flow = cot*np.minimum(length[a], length[b])**2*.5/steps
    use = flow > 0.
    active = np.zeros(len(v), dtype=bool)
    active[a[use]] = active[b[use]] = True
    ids = np.flatnonzero(active)
    order = np.full(len(v), -1)
    order[ids] = np.arange(len(ids))
    a, b, flow, mass = order[a[use]], order[b[use]], flow[use], mass[ids]
    n = len(ids)
    diagonal = mass+np.bincount(a, flow, n)+np.bincount(b, flow, n)
    result = weights.copy()
    for bone in np.flatnonzero(weights[ids].max(0) > 0.):
        x = weights[ids, bone].copy()
        for _ in range(steps):
            # Conjugate gradients with a diagonal preconditioner.
            rhs = mass*x

            def apply(q):
                return diagonal*q-np.bincount(a, flow*q[b], n)-np.bincount(b, flow*q[a], n)
            r = rhs-apply(x)
            z = r/diagonal
            p, rz = z.copy(), r@z
            goal = 1.e-14*max(rhs@(rhs/diagonal), 1.e-20)
            for _ in range(400):
                if rz <= goal:
                    break
                q = apply(p)
                step = rz/(p@q)
                x += step*p
                r -= step*q
                z = r/diagonal
                old, rz = rz, r@z
                p = z+rz/old*p
        result[ids, bone] = x
    result = np.maximum(result, 0.)
    return result/result.sum(1, keepdims=True)


def two_spines(weights, spine, amount):
    """Carry the same mean spine rotation on the two nearest vertebrae.

    Five neighbouring spine bones with similar shares use up every slot. The
    mean position along the chain gives the same bend and twist from two, and
    varies smoothly, leaving room for both thighs or an arm.
    """
    chain = weights[:, spine]
    total = chain.sum(1)
    mean = chain@np.arange(len(spine))/np.maximum(total, 1.e-9)
    hat = np.maximum(0., 1.-abs(mean[:, None]-np.arange(len(spine))))*total[:, None]
    result = weights.copy()
    result[:, spine] = chain+(hat-chain)*amount[:, None]
    return result


def limit(weights):
    """Keep four influences. Subtract the fifth so a dropped bone reaches zero."""
    fifth = np.partition(weights, -5, axis=1)[:, -5:-4]
    result = np.maximum(weights-fifth, 0.)
    result[result < 1.e-4] = 0.
    return result/result.sum(1, keepdims=True)


def torso(v, tri, mat, weights, names, main):
    hair = np.zeros(len(v), dtype=bool)
    hair[tri[mat == 2]] = True
    skin = np.zeros(len(v), dtype=bool)
    skin[tri[(mat <= 1) | (mat == 3)]] = True
    x, z = abs(v[:, 0]), v[:, 2]
    amount = ease(.74, .82, z)*ease(1.34, 1.28, z)*ease(.27, .21, x)
    # Long locks swing with the neck. Only their fused roots join the skin.
    near = reach(v, tri[(mat == 2) & main[tri[:, 0]]], hair & skin & (amount > 0.), HAIR)
    share = np.where(skin, 1., ease(HAIR, .3*HAIR, np.where(np.isfinite(near), near, HAIR)))
    amount = amount*share*(main & (hair | skin))
    result = diffuse(v, tri, weights, BLUR*amount)
    spine = [names.index(b) for b in SPINE]
    blend = ease(.80, .88, z)*ease(1.20, 1.12, z)*(amount > 0.)
    result = limit(two_spines(result, spine, blend))
    result[amount == 0.] = weights[amount == 0.]
    return result


def pendants(v, tri, label, main, old, new):
    """Keep the two hanging drops rigid on the chain link above each one."""
    for part in np.unique(label[~main & (v[:, 2] < 1.2)]):
        ids = np.flatnonzero(label == part)
        if len(ids) != 72 or np.ptp(old[ids], axis=0).max() > 1.e-6:
            continue
        top = v[ids[v[ids, 2].argmax()]]
        link = main & (np.linalg.norm(v-top, axis=1) < .008)
        if not link.any():
            raise ValueError('Pendant has no chain link')
        new[ids] = limit(new[link].mean(0, keepdims=True))
    return new
