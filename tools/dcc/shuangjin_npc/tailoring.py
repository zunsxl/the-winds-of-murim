"""Relax high-strain seams in skin space. No corrective shapes or extra joints."""
import numpy as np


def under_load(arm, figure, pose):
    """Sample relative bone deformations in a height-normalized rest frame."""
    from mathutils import Matrix
    def sample(stride):
        pose(arm, figure, stride)
        transforms = {}
        for name in figure.names:
            joint = arm.pose.bones[name]
            m = np.array(joint.matrix @ joint.bone.matrix_local.inverted())
            m[:3, 3] /= figure.p.height
            transforms[name] = m
        for joint in arm.pose.bones:
            joint.matrix_basis = Matrix.Identity(4)
        return transforms
    frames = sample(0.)
    frames['stride'] = [sample(t) for t in (-.75, .75)]
    return frames


def relax(points, edges, start, end, initial, active, passes):
    """Solve bounded scalar blend coordinates on the triangle edge graph.

    Moving a weight by one translates its vertex by end-start. Project the
    excess extension of each edge onto those two endpoint derivatives. A small
    positional anchor keeps a relaxed panel from drifting along a sleeve.
    """
    chosen = np.flatnonzero(active[edges].any(axis=1))
    if not len(chosen):
        return initial
    region, local = np.unique(edges[chosen].ravel(), return_inverse=True)
    a, b = local.reshape(-1, 2).T
    x = points[region]
    extent = np.linalg.norm(x[a] - x[b], axis=1)
    fixed = start[region]
    direction = end[region] - fixed
    t = initial[region].copy()
    target = t.copy()
    mobile = active[region]
    grad = direction * mobile[:, None]
    inv = 1. / np.maximum(1., np.bincount(local.ravel()))
    da, db = grad[a], grad[b]
    def dot(u, w):
        return np.einsum('ij,ij->i', u, w)
    for _ in range(passes):
        v = fixed + t[:, None] * direction
        edge = v[a] - v[b]
        distance = np.sqrt(dot(edge, edge) + 1e-16)
        normal = edge / distance[:, None]
        lo, hi = .62 * extent, 1.073 * extent + .00035
        extra = distance - np.clip(distance, lo, hi)
        ga, gb = dot(da, normal), -dot(db, normal)
        delta = -extra / (ga * ga + gb * gb + .000037)
        update = np.bincount(a, weights=ga * delta, minlength=len(region))
        update += np.bincount(b, weights=gb * delta, minlength=len(region))
        t = np.clip(t + 1.19 * update * inv + (.00051 if passes > 65 else .0014) * (target - t), 0., 1.)
    output = initial.copy()
    output[region] = t
    return output


def sleeve(frames, v, edges, tail, side, full, arm, elbow, hand, cap, h):
    def at(key):
        f = frames[key]
        return v @ f[:3, :3].T + f[:3, 3]

    chest, upper, lower = at('spine_05'), at('upperarm' + tail), at('lowerarm' + tail)
    upper = upper + cap[:, None] * (chest - upper)
    z = v[:, 2]
    if full:
        region = ((side > .012) & (side < .246) & (z > .292) & (z < h + .02) &
                  (hand < .012) & (arm > .12))
        a = chest + arm[:, None] * (upper - chest)
        b = chest + arm[:, None] * (lower - chest)
        elbow = relax(v, edges, a, b, elbow, region, 243)
    region = ((side > -.051) & (side < .106) & (z > h - .174) &
              (z < h + .066) & (hand < .01) & (arm > .002))
    blend = upper + elbow[:, None] * (lower - upper)
    arm = relax(v, edges, chest, blend, arm, region, 32)
    return arm, elbow


def redistribute(figure, points, edges, frames, ids, weights):
    """Resolve residual strain after limiting the mesh to four influences.

    Project rest-length constraints on the skinned edge vectors back onto the
    existing blend weights. Each correction conserves total weight and leaves
    single-joint vertices fixed. Never introduce a new bone into a vertex.
    """
    x, y, z = points.T
    active = np.zeros(len(x),dtype=bool)
    for side in (1,-1):
        shoulder, elbow, wrist, tip = figure.arms[side]
        lower = .284 if figure.p.i in (12,22) else .473
        region = ((side*(x-shoulder[0]) > -.085) & (z > lower) &
                  (z<shoulder[2]+.064) & (side*(x-wrist[0]) < -.041))
        active |= region
    active &= (weights > .003).sum(axis=1) > 1
    project(figure, points, edges, frames, ids, weights, active, 76)
    # Keep the shared lower panels broad through a step while leaving the
    # individual feet free. Centre weights must work on both opposing strides.
    count = np.array([1 if k.endswith('_l') else -1 if k.endswith('_r') else 0
                      for k in figure.names])
    chain = count[ids] * (weights > .002)
    bridge = (z < .497) & (chain.max(axis=1)>0) & (chain.min(axis=1)<0)
    if bridge.any():
        for other in frames['stride']:
            project(figure, points, edges, other, ids, weights, bridge, 36)


def project(figure, points, edges, frames, ids, weights, active, passes):
    influence = np.stack([frames[name] for name in figure.names])
    possible = np.flatnonzero(active[edges].any(axis=1))
    region, pair = np.unique(edges[possible].reshape(-1), return_inverse=True)
    a,b = pair.reshape(-1,2).T
    point = points[region]
    joints = influence[ids[region]]
    targets = np.einsum('nkij,nj->nki',joints[:,:,:3,:3],point) + joints[:,:,:3,3]
    original = weights[region].astype('d')
    rest = np.linalg.norm(point[a]-point[b],axis=1)
    start = np.einsum('nk,nkj->nj',original,targets)
    initial = np.linalg.norm(start[a]-start[b],axis=1)
    # Confine the solve to a narrow neighbourhood of the strained triangles.
    problem = initial > np.minimum(rest*1.254 + .001, rest+.006)
    if not problem.any():
        return
    movable = np.zeros(len(region),dtype=bool)
    movable[a[problem]] = movable[b[problem]] = True
    for _ in range(3):
        near = movable[a] | movable[b]
        movable[a[near]] = movable[b[near]] = True
    movable &= active[region]
    keep = movable[a] | movable[b]
    a,b,rest = a[keep],b[keep],rest[keep]
    count = len(region)
    degree = np.maximum(np.bincount(np.r_[a,b], minlength=count),1)
    mobility = original * movable[:,None]
    load = original.copy()
    direct = targets - start[:,None,:]
    delta = np.zeros_like(load)
    low = np.maximum(.0, original-.154)
    high = np.minimum(1., original+.154)
    for _ in range(passes):
        v = start + np.einsum('nk,nkj->nj',delta,direct)
        edge = v[a]-v[b]
        length = np.sqrt(np.einsum('ij,ij->i',edge,edge)+1.e-15)
        normal = edge/length[:,None]
        error = length-np.clip(length,.59*rest,np.minimum(1.123*rest+.0004,rest+.0048))
        ga = np.einsum('ijk,ik->ij',direct[a],normal)
        gb = -np.einsum('ijk,ik->ij',direct[b],normal)
        da, db = mobility[a]*ga, mobility[b]*gb
        denom = np.einsum('ij,ij->i',da,ga)+np.einsum('ij,ij->i',db,gb)+.000009
        alpha = -error/denom
        for k in range(4):
            grad = np.bincount(a,weights=alpha*da[:,k],minlength=count)
            grad += np.bincount(b,weights=alpha*db[:,k],minlength=count)
            delta[:,k] = .999*delta[:,k] + 1.521*grad/degree
        load = np.clip(original+delta, low, high)
        load /= load.sum(axis=1,keepdims=True)
        delta = load-original
    weights[region] = load
