"""Limb girth in motion against the rest pose. Finds joints that turn about the wrong axis, which positions cannot show.

Takes the joint transforms Unreal reports, skins the approved vertices with the rig's weights and measures the outline
around the middle of each upper arm, forearm, thigh and calf.
"""
import json

import numpy as np
from scipy.spatial import ConvexHull

from regions import WORK, load

LIMBS = {'upper arm': ('upperarm', 'lowerarm'), 'forearm': ('lowerarm', 'hand'), 'thigh': ('thigh', 'calf'),
         'calf': ('calf', 'foot')}
SLAB = 1.6  # cm either side of the middle


def matrices(rows):
    """4 x 4 matrices (column vectors) from x, y, z and a quaternion."""
    rows = np.asarray(rows, float)
    x, y, z, w = (rows[:, 3:] / np.linalg.norm(rows[:, 3:], axis=1, keepdims=True)).T
    out = np.zeros((len(rows), 4, 4))
    out[:, :3, :3] = np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y),
                               2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x),
                               2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)], 1).reshape(-1, 3, 3)
    out[:, :3, 3], out[:, 3, 3] = rows[:, :3], 1.
    return out


def outline(points, axis):
    """Length of the hull around points seen along the limb."""
    axis = axis / np.linalg.norm(axis)
    side = np.cross(axis, np.eye(3)[np.argmin(np.abs(axis))])
    side /= np.linalg.norm(side)
    return ConvexHull(points @ np.stack([side, np.cross(axis, side)], 1)).area


def measure(path):
    data = json.loads(path.read_text(encoding='utf8'))
    body = load('BodyClean')
    with np.load(WORK / 'weights.npz') as stored:
        weights, names = stored['body'].astype('f8'), [str(n) for n in stored['names']]
    v = np.c_[-body['v'][:, 1], -body['v'][:, 0], body['v'][:, 2]].astype('f8') * 100.  # facing +X, left is -Y
    rest = matrices([data['rest'][n] for n in names])
    inverse, at = np.linalg.inv(rest), {n: rest[i, :3, 3] for i, n in enumerate(names)}
    main = np.zeros(len(v), bool)
    main[np.unique(body['t'][body['m'] == 0])] = True
    slabs = {}
    for limb, (a, b) in LIMBS.items():
        for side in 'lr':
            start, end = at[f'{a}_{side}'], at[f'{b}_{side}']
            way = end - start
            along = (v - start) @ way / np.linalg.norm(way)
            off = np.linalg.norm(v - start - np.outer(along, way / np.linalg.norm(way)), axis=1)
            near = main & (np.abs(along - np.linalg.norm(way) / 2.) < SLAB) & (off < 13.)
            owned = weights[:, [i for i, n in enumerate(names) if n.endswith('_' + side) and n.split('_')[0] in (a, b)]].sum(1)
            slabs[f'{limb} {side}'] = (np.nonzero(near & (owned > .6))[0], f'{a}_{side}', f'{b}_{side}')
    rows = []
    for clip, joints in data['clips'].items():
        now = matrices([joints[n] for n in names])
        skin = now @ inverse
        for limb, (index, a, b) in slabs.items():
            blend = np.einsum('vb,bij->vij', weights[index], skin)
            posed = np.einsum('vij,vj->vi', blend[:, :3, :3], v[index]) + blend[:, :3, 3]
            here = now[names.index(b), :3, 3] - now[names.index(a), :3, 3]
            rows.append(dict(clip=clip, limb=limb, vertices=len(index),
                             ratio=round(float(outline(posed, here) / outline(v[index], at[b] - at[a])), 4)))
    return rows
