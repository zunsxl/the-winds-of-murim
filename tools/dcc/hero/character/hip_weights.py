"""Repaint the playable hip from the pinned study. Run after hair_weights.py and sandal_weights.py.

  python -B tools/dcc/hero/character/hip_weights.py

Only the pelvis, thighs and their first twists trade weight. The second twists, spine and all other
influences keep their original float values. Nothing here writes the study or reads an animation.
"""
import numpy as np

from regions import WORK, load, smooth

JOINTS = ('pelvis', 'thigh_l', 'thigh_twist_01_l', 'thigh_r', 'thigh_twist_01_r')
MIN_CHANGE = .0001  # ignore changes smaller than the existing Unreal proof tolerance


def profile(x, y, z):
    """Thigh share and brush strength in centimetres, +X her left, -Y forward."""
    side = np.abs(x)
    # The first triangles bridging the legs start at 77.59 cm. Hand the centre to the pelvis
    # just below that line. Round off the slope there so the two sides meet without a crease.
    rise = np.clip((z - 66.) / (77.5 - 66.), 0., 1.)
    lateral = np.minimum((np.sqrt(side * side + 1.) - 1.) / 12., 1.)
    # Carry the front of the thigh farther through flexion and let the back yield sooner.
    outer = lateral * (.94 - .141 * np.clip(y / 8., -1., 1.)) * smooth(101., 77., z)
    # Ease the handover at the long edges halfway up the inner thigh, away from the socket.
    handover = rise / (1. + .7 * (1. - rise))
    thigh = 1. - handover * (1. - outer)
    # Keep the short inner folds from closing against one another on the forward swing.
    inner = smooth(0., 2., side) * smooth(8., 3., side) * smooth(0., -6., y)
    thigh += .07 * inner * smooth(66., 74., z) * smooth(85., 76., z)
    # Ease back into the study at the waist. Keep the cloth directly under the front clasp with it.
    clasp = smooth(82., 86., z) * smooth(-6., -10., y) * smooth(6., 1., side)
    return thigh, smooth(98., 86., z) * (1. - clasp)


def repair(body):
    """Return changed vertex indices and their rows in the study's joint order."""
    names = list(body['names'])
    columns = [names.index(joint) for joint in JOINTS]
    distal = [names.index('thigh_twist_02_' + side) for side in 'lr']
    x, y, z = body['v'].astype('f8').T * 100.
    surface = np.zeros(len(z), bool)
    surface[body['t'][body['m'] == 0]] = True
    surface[body['t'][body['m'] != 0]] = False
    rows = np.flatnonzero(surface & (np.abs(x) < 18.) & (z > 66.) & (z < 98.))
    weights = body['w'][rows].copy()
    locked = np.delete(weights, columns, axis=1)
    budget = 1. - locked.sum(1, dtype='f8')
    thigh, strength = profile(x[rows], y[rows], z[rows])
    thigh = np.clip(thigh - weights[:, distal].sum(1, dtype='f8'), 0., budget)
    upper = smooth(73., 83., z[rows])
    left = np.where(x[rows] > 0., thigh, 0.)
    right = thigh - left
    target = np.column_stack((budget - thigh, left * upper, left * (1. - upper), right * upper, right * (1. - upper)))
    paint = strength[:, None] * target + (1. - strength[:, None]) * weights[:, columns]

    # Reserve a slot for every protected joint before pruning this brush alone.
    slots = 4 - (locked > 0.).sum(1)
    order = np.argsort(-paint, axis=1, kind='stable')
    rank = np.argsort(order, axis=1)
    paint[(rank >= slots[:, None]) | (paint < MIN_CHANGE)] = 0.
    total = paint.sum(1)
    if (total <= 0.).any() or (budget <= 0.).any():
        raise ValueError('No room for a hip influence on the selected surface')
    weights[:, columns] = paint * (budget / total)[:, None]
    changed = (strength > 0.) & (np.abs(weights - body['w'][rows]).max(1) > MIN_CHANGE)
    return rows[changed], weights[changed]


def main():
    body, data = load('BodyClean'), load('weights')
    if not np.array_equal(data['names'][:len(body['names'])], body['names']):
        raise ValueError('Study and working joint orders differ')
    rows, weights = repair(body)
    if data['body_loose'][rows].any() or ('body_sandal' in data and data['body_sandal'][rows].any()):
        raise ValueError('The hips overlap the loose hair or sandals')
    names = list(body['names'])
    columns = [names.index(joint) for joint in JOINTS]
    data['body'][np.ix_(rows, columns)] = weights[:, columns]
    mask = np.zeros(len(body['v']), bool)
    mask[rows] = True
    data['body_hip'] = mask
    np.savez(WORK / 'weights.npz', **data)
    print('HERO hips', len(rows), 'vertices')


if __name__ == '__main__':
    main()
