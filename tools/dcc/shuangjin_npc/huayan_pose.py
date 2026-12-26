"""Test poses for Hua Yan's skinning, measured with NumPy linear blend skinning.

Angles compare each triangle with the rotation its own weights ask for, so a
limb may swing freely and only torn or folded skin is counted.
"""
import numpy as np

# Triangles that may turn over 60 degrees against their neighbours' motion,
# and the least the original weights must score for the check to mean anything.
TORSO = dict(walk=(0, 20), stride=(5, 100), twist=(2, 100))
# The 99th percentile angle between neighbouring faces of the bent knee, in
# degrees, and how far past the hinge the skin on the point of the elbow still
# follows the upper arm, in millimetres.
JOINTS = dict(knee=(62., 100.), elbow=(20., 40.))
FOLD = 60.


def turn(axis, degrees):
    axis = np.asarray(axis, dtype=float)
    k = np.cross(np.eye(3), -axis/np.linalg.norm(axis)).T
    a = np.radians(degrees)
    return np.eye(3)+np.sin(a)*k+(1.-np.cos(a))*k@k


def between(a, b):
    a, b = a/np.linalg.norm(a), b/np.linalg.norm(b)
    c = np.cross(a, b)
    s = np.linalg.norm(c)
    return turn(c, np.degrees(np.arctan2(s, a@b))) if s > 1.e-9 else np.eye(3)


def pose(name, names, parents, heads, mirror=False):
    """Skinning matrices for one pose. Parents come before children."""
    index = {b: i for i, b in enumerate(names)}
    left, right = ('r', 'l') if mirror else ('l', 'r')
    sign = -1. if mirror else 1.
    spin = {}

    def leg(side, thigh, calf, foot):
        for bone, angle in (('thigh_', -thigh), ('calf_', calf), ('foot_', foot)):
            spin[bone+side] = turn((1., 0., 0.), angle)

    def arm(side, upper, lower):
        x = 1. if side == 'l' else -1.
        shoulder, elbow, wrist = (heads[index[b+side]] for b in ('upperarm_', 'lowerarm_', 'hand_'))
        q = between(elbow-shoulder, np.array(upper)*[x, 1., 1.])
        spin['upperarm_'+side] = q
        spin['lowerarm_'+side] = between(wrist-elbow, q.T@(np.array(lower)*[x, 1., 1.]))
    if name == 'walk':
        leg(left, 14., 4., 10.)
        leg(right, -14., 19., 5.)
    elif name == 'stride':
        leg(left, 32., 8., 24.)
        leg(right, -22., 18., 20.)
        arm(left, (.25, .45, -1.), (.25, .45, -1.))
        arm(right, (.25, -.45, -1.), (.25, -.45, -1.))
    elif name == 'twist':
        for i in range(1, 5):
            spin[f'spine_0{i}'] = turn((0., 0., 1.), 11.*sign)
        spin['neck_01'] = spin['neck_02'] = turn((0., 0., 1.), 15.*sign)
        spin['head'] = turn((0., 0., 1.), 25.*sign)
    elif name == 'knee':
        for side in 'lr':
            leg(side, 85., 105., -20.)
    elif name == 'elbow':
        for side in 'lr':
            arm(side, (.35, 0., -1.), (.1, -.9, .45))
    result = np.zeros((len(names), 4, 4))
    for i, bone in enumerate(names):
        local = np.eye(4)
        if bone in spin:
            local[:3, :3] = spin[bone]
            local[:3, 3] = heads[i]-spin[bone]@heads[i]
        result[i] = local if parents[i] < 0 else result[parents[i]]@local
    return result


def deform(v, weights, matrices):
    h = np.column_stack((v, np.ones(len(v))))
    blend = np.tensordot(weights, matrices[:, :3], axes=(1, 0))
    return np.einsum('vij,vj->vi', blend, h)


def normals(v, tri):
    a, b, c = v[tri].transpose(1, 0, 2)
    n = np.cross(b-a, c-a)
    return n/np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1.e-20)


def folded(v, tri, weights, matrices):
    """Angle of each posed triangle away from its own blended rotation."""
    mean = np.tensordot(weights[tri].mean(1), matrices[:, :3, :3], axes=(1, 0))
    u, _, w = np.linalg.svd(mean)
    want = np.einsum('fij,fj->fi', u@w, normals(v, tri))
    have = normals(deform(v, weights, matrices), tri)
    return np.degrees(np.arccos(np.clip((want*have).sum(1), -1., 1.)))


def creases(v, tri):
    """Angle between the two faces at every shared edge, and the edge pairs."""
    edges = np.sort(np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]]), axis=1)
    owner = np.tile(np.arange(len(tri)), 3)
    key = edges[:, 0].astype('i8')*len(v)+edges[:, 1]
    order = np.argsort(key, kind='stable')
    same = np.flatnonzero(key[order][1:] == key[order][:-1])
    a, b = owner[order[same]], owner[order[same+1]]
    n = normals(v, tri)
    return np.degrees(np.arccos(np.clip((n[a]*n[b]).sum(1), -1., 1.)))


def measure(v, tri, mat, weights, main, names, parents, heads):
    """All pose scores for one version of the fused body surface."""
    face = main[tri[:, 0]]
    c = v[tri].mean(1)
    torso = face & (mat != 2) & (abs(c[:, 0]) < .21) & (c[:, 2] > .80) & (c[:, 2] < 1.32)
    # Work on the used vertices only. The surface has 100,000 triangles.
    def part(select):
        ids, local = np.unique(tri[select], return_inverse=True)
        return v[ids], local.reshape(-1, 3), weights[ids]
    score = {}
    p, t, w = part(torso)
    for name in TORSO:
        score[name] = max(int((folded(p, t, w, pose(name, names, parents, heads, m)) > FOLD).sum())
                          for m in (False, True))
    matrices = pose('knee', names, parents, heads)
    values = []
    for side in 'lr':
        hinge = heads[names.index('calf_'+side)]
        p, t, w = part(face & (mat != 2) & (np.linalg.norm(c-hinge, axis=1) < .085))
        values.append(np.percentile(creases(deform(p, w, matrices), t), 99.))
    score['knee'] = round(float(max(values)), 2)
    values = []
    ids = np.unique(tri[face & (mat != 2)])
    for side in 'lr':
        hinge, wrist = heads[names.index('lowerarm_'+side)], heads[names.index('hand_'+side)]
        along = (wrist-hinge)/np.linalg.norm(wrist-hinge)
        d = v[ids]-hinge
        s = d@along
        point = (np.linalg.norm(d-s[:, None]*along, axis=1) < .06) & (d[:, 1] > .012) & (abs(s) < .12)
        lower = [i for i, b in enumerate(names) if b.startswith(('lowerarm', 'hand')) and b.endswith(side)]
        late = point & (weights[ids][:, lower].sum(1) < .5)
        values.append(s[late].max()*1000.)
    score['elbow'] = round(float(max(values)), 2)
    return score


def faults(score):
    """Names of the checks one set of scores fails."""
    limits = {**TORSO, **JOINTS}
    return [name for name in limits if score[name] > limits[name][0]]


def control(score):
    """The original must fail every check by its stated margin."""
    limits = {**TORSO, **JOINTS}
    return all(score[name] >= limits[name][1] for name in limits)
