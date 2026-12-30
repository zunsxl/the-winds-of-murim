"""Legs drawn in under a long closed skirt, where nobody can see them, so that they do not come through it in a crouch.

    slim(person)        moves the bind points of trousers and leg skin of the people in HEM, in place

The surfaces do the same in the game: a point goes in along its own normal by a share of its distance from the leg's axis.
The share is full from a hand's width above the hem up to the middle of the thigh and fades out towards both ends. Coats
that open in front are left out, because thin legs would show in the opening.
"""
import numpy as np

SHARE = .85
HEM = {5: .28, 10: .17, 12: .24, 13: .20, 16: .31, 18: .17, 21: .33, 22: .24}         # resident: height of the hem in the bind pose, metres


def axis(rig, t, z):
    """Where the middle of a leg is at each height."""
    hip, knee, ankle = (rig.at(f'{k}_{t}') for k in ('thigh', 'calf', 'foot'))
    up = np.clip((z - knee[2]) / (hip[2] - knee[2]), 0., 1.2)[:, None]
    low = np.clip((z - ankle[2]) / (knee[2] - ankle[2]), 0., 1.)[:, None]
    return np.where((z > knee[2])[:, None], knee + (hip - knee) * up, ankle + (knee - ankle) * low)


def drawn_in(v, normals, rig, high, share=SHARE):
    """How far each point goes in, as a vector in the bind pose."""
    t = np.where(v[:, 0] > 0., 'l', 'r')
    out = np.zeros_like(v)
    top = rig.at('thigh_l')[2]
    for s in 'lr':
        mine = t == s
        x = v[mine]
        off = (x - axis(rig, s, x[:, 2])) * (1., 1., 0.)
        fade = np.clip((x[:, 2] - high - .02) / .08, 0., 1.) * np.clip((top - .08 - x[:, 2]) / .15, 0., 1.)
        deep = share * fade * np.clip((off * normals[mine]).sum(axis=1), 0., None)
        out[mine] = -normals[mine] * deep[:, None]
    return out


def point_normals(v, tri):
    face = np.cross(v[tri[:, 1]] - v[tri[:, 0]], v[tri[:, 2]] - v[tri[:, 0]])
    _, weld = np.unique(np.round(v, 5), axis=0, return_inverse=True)
    weld = weld.reshape(-1)
    n = np.stack([sum(np.bincount(weld[tri[:, k]], face[:, d], weld.max() + 1) for k in range(3)) for d in range(3)], axis=1)
    return (n / np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None])[weld]


def legs(person, part):
    """The points that are trousers or skin of a leg."""
    q, rig = person.parts[part], person.rig
    if part == 'Garments':
        return np.isin(q.piece, [k for k, n in enumerate(q.pieces) if n.startswith('Trouser leg')])
    joints = [rig.ids[n] for n in rig.names if n.split('_')[0] in ('thigh', 'calf')]
    return (np.isin(q.ids, joints) * q.w).sum(axis=1) > .5


def slim(person, share=SHARE):
    high = HEM.get(person.i)
    if high is None:
        return
    for part in ('Garments', 'Body'):
        q, mine = person.parts[part], legs(person, part)
        move = drawn_in(q.v, point_normals(q.v, q.tri), person.rig, high, share)
        q.v = np.where(mine[:, None], q.v + move, q.v)
