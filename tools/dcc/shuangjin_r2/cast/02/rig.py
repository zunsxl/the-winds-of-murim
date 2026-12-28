"""Let the pilot's coil and sash ends clear the swinging limbs once their weights have settled, and keep the cape whole."""
import numpy as np

from garment import step
from rig import place
import rig_skin as skins
from rig_weights import names_of


def _coil(rig, cloth, rows):
    """Spread the pull of the arm along the rope, keeping the binding and the top of the shoulder in place."""
    # coil() winds one six-sided tube and closes it with a point at either end.
    rings = rows[:-2].reshape(-1, 6)
    y, z = cloth.v[rings].mean(axis=1)[:, 1:].T
    strand = rings.ravel()
    table = skins.dense(cloth.ids[strand], cloth.w[strand], len(rig.names))
    along = table.reshape(len(rings), 6, -1).mean(axis=1)
    for _ in range(16):
        along[1:-1] = .25 * (along[:-2] + 2. * along[1:-1] + along[2:])

    # Leave room for the arm and collar bone in the four weights. Otherwise a change of
    # spine joint halfway up the back pulls all five turns into a sharp corner.
    for name in ('pelvis', 'spine_01', 'spine_02', 'spine_04'):
        along[:, rig.ids['spine_03']] += along[:, rig.ids[name]]
        along[:, rig.ids[name]] = 0.
    share = step(1.01, 1.11, z) * step(1.37, 1.28, z) * step(.08, .178, abs(y))
    table += np.repeat(share, 6)[:, None] * (np.repeat(along, 6, axis=0) - table)
    cloth.ids[strand], cloth.w[strand] = skins.sparse(table)

    # Bow the front of the loop forward where the cuff passes through it on a step.
    room = step(.96, 1.04, z) * step(1.26, 1.105, z) * step(-.065, -.12, y)
    cloth.v[rings, 1] -= .027 * room[:, None]


def _cape(rig, cloth, rows):
    """Leave the hidden base of the cape at most the arm, the chest and two hanging bones to follow.

    Beside the armpits it also followed the collar bone. The three hanging bones then made five or six joints for four places, and
    neighbours lost a different one each: the base tore there in the crouch.
    """
    table = skins.dense(cloth.ids[rows], cloth.w[rows], len(rig.names))
    place = np.full(len(cloth.v), -1)
    place[rows] = np.arange(len(rows))
    a, b = place[skins.edges(cloth.tri[(place[cloth.tri] >= 0).all(axis=1)])].T
    count = np.maximum(np.bincount(np.r_[a, b], minlength=len(rows)), 1)[:, None]
    for _ in range(6):
        total = np.zeros_like(table)
        np.add.at(total, a, table[b])
        np.add.at(total, b, table[a])
        table = .5 * table + .5 * total / count
    for side in 'lr':
        arm, collar = rig.ids['upperarm_' + side], rig.ids['clavicle_' + side]
        give = table[:, collar] * step(0., .16, table[:, arm])
        table[:, collar] -= give
        table[:, arm] += .5 * give
        table[:, rig.ids['spine_05']] += .5 * give
    cloth.ids[rows], cloth.w[rows] = skins.sparse(table)


def weigh(ctx, rig, parts):
    """Fit the two ends over the moving tunic before Rig hangs their helper bones."""
    cloth = next(p for p in parts if p.name == 'Garments')
    names = names_of(cloth)
    _coil(rig, cloth, np.flatnonzero(names == 'Shoulder coil'))
    _cape(rig, cloth, np.flatnonzero(names == 'Cape base'))
    # A short bundle at the small of the back stood 8 mm off everything when she reaches out.
    straw = np.flatnonzero(names == 'Straw cape').reshape(-1, 15)
    short = straw[np.linalg.norm(cloth.v[straw].mean(axis=1) - (-.031, .096, 1.112), axis=1).argmin()]
    cloth.v[short, 1] -= .010
    for name, gap in (('Madder knot tail 1', .015), ('Madder knot tail 2', .009)):
        rows = np.flatnonzero(np.isin(names, (name, name + ' fray')))
        z = cloth.v[rows, 2]
        cloth.v[rows, 1] -= gap * step(.795, .89, z) * step(1.002, .958, z)
        if name == 'Madder knot tail 1':
            # The long end passes beside the rope spike tied to the sash.
            cloth.v[rows, 0] -= .01 * step(.98, .845, z)
    place(cloth)
