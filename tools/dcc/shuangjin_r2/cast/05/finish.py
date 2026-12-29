"""Fit the tea factor's sample tin and sash ends in her packed working stance."""

import numpy as np

import rig_gear
import rig_skin
import rig_weights
from pose_rig import Rig, turn


def _loop(x):
    """Inside and outside edges of the seven sections of the turned sash loop, in mm.

    The thin return slips between sash and skirt. The face widens over the two
    sash cords, then thickens at the foot to take the stud.
    """
    rows = [
        # half width, inner (depth, height), outer (depth, height), slope across the sash
        (6, 211.6, 979, 210.7, 978, .245),
        (5, 205.4, 1029, 204.8, 1029, .15),
        (5, 202.55, 1083.65, 202.1, 1085.8, .15),
        (12, 210, 1083.45, 214, 1087, .09),
        (11, 219, 984, 227, 982, .12),
        (9, 216, 977, 219, 972, .18),
        (7, 213, 977, 212, 975, .235),
    ]
    return np.array([(x + side, -d - side * slope, z)
                     for w, di, zi, do, zo, slope in rows
                     for side, d, z in ((-w, di, zi), (w, di, zi), (w, do, zo), (-w, do, zo))])


def _stud(x, z):
    """Turn the peened stud into a peg with a flared lip to trap both turns."""
    a = np.arange(8) * (np.pi / 4)
    rings = [(225, 7), (261.5, 5.2), (265, 8.8)]
    points = [(x + r * np.cos(t), -d, z + r * np.sin(t)) for d, r in rings for t in a]
    return np.array([(x, -223, z), *points, (x, -267.5, z)])


def _cord(path, radius, closed=False):
    """Use the sling's original six-sided sections, caps and winding."""
    import garment
    return 1000 * garment.tube('Caddy cord', 'Rope', np.asarray(path) / 1000, radius / 1000,
                               '2F5A54', 6, closed=closed).v


def _net(net):
    """Keep the vertical ribs above both cross ties and the brass knob."""
    # Each of the four ribs has 30 six-point sections and two cap vertices.
    # Move the two sections straddling each tie out to the tied radius.
    rows = net.reshape(4, 182, 3)[:, :-2].reshape(4, 30, 6, 3)
    for at in (9, 18):
        rings = rows[:, at:at + 2, :, :2]
        centre = rings.mean(axis=2, keepdims=True)
        rings += centre * (35.1 / np.linalg.norm(centre, axis=-1, keepdims=True) - 1)
    net[:, 2] += 5 * np.clip(1 + net[:, 2] / 17, 0, 1)
    return net


def _sash(points, labels):
    """Shorten the two gold drops above the knee fold, keeping the original fluted ends."""
    cords = np.flatnonzero(labels == 'Sash cord tail')
    ends = np.flatnonzero(labels == 'Sash cord tassel')
    if (len(cords), len(ends)) != (116 + 98, 2 * 145):
        raise ValueError('Unexpected tea factor sash topology')
    # Head in stance mm, bow across and away from the skirt, and outward
    # slope through the fringe. The longer end passes beside the tin.
    drops = [((3, -237.5, 804), 2, 1.7, .08), ((-14.5, -227, 847), -2, -1.45, 0)]
    for cord, end, (head, across, bow, slope) in zip(np.split(cords, [116]), ends.reshape(2, 145), drops):
        # Leave the first ring and cap in the knot. Seat the last section
        # 4.2 mm inside the head as the cord and tassel flex independently.
        rings = cord[:-2].reshape(-1, 6)
        centres = points[rings].mean(axis=1)
        path = np.linspace(centres[0], np.array(head) - [0, 0, 4.2], len(rings))
        phase = np.linspace(0, np.pi, len(rings))
        path[:, 0] += across * np.sin(phase)
        path[:, 1] += bow * np.sin(2 * phase)
        points[rings] += (path - centres)[:, None]
        points[cord[-1]] += path[-1] - centres[-1]
        fringe = points[end] - points[end[:18]].mean(axis=0)
        fringe[:, 1] += slope * fringe[:, 2]
        points[end] = head + fringe
    return np.concatenate((cords, ends))


def apply(ctx):
    """Refit the hanging tin and gold sash ends, then open the sample on the left palm."""
    if ctx.p.i != 5:
        raise ValueError('Expected the packed R2 tea factor')
    rig = Rig.of(ctx.arm).read(ctx.arm)
    gear, cloth = rig_skin.gather(ctx, rig.names, ['Equipment', 'Garments'])
    names = rig_gear.piece_names(gear)
    hanging = np.char.startswith(names, 'belt_l/')
    loop = names == 'belt_l/Turned belt loop'
    stud = names == 'belt_l/Peened stud'
    tin = hanging & ~loop & ~stud
    labels = rig_weights.names_of(cloth)
    sling = np.char.startswith(labels, 'Caddy cord ')
    hanger = labels == 'Caddy cord hanger'
    knot = labels == 'Caddy cord knot'
    tails = labels == 'Caddy cord knot end'
    ties = labels == 'Caddy cord tie'
    ribs = np.char.startswith(labels, 'Caddy cord rib ')

    # Tin and sling share one rigid placement. Draw in stance millimetres and undo
    # exactly that skin matrix when putting the edited points back in bind.
    sizes = tuple(m.sum() for m in (loop, stud, tin, ribs, ties, hanger, knot, tails, sling))
    if sizes != (28, 26, 780, 728, 192, 50, 130, 52, 1152):
        raise ValueError('Unexpected tea tin or cord topology')
    world = rig.world()
    joints, weights = gear.ids[loop][0], gear.w[loop][0]
    for part, mask in ((gear, hanging), (cloth, sling)):
        if not ((part.ids[mask] == joints).all() and (part.w[mask] == weights).all()):
            raise ValueError('The tea tin and its cords must share the belt weights')
    mount = np.average(world[joints], axis=0, weights=weights)
    g, c = (part.posed(world) * 1000 for part in (gear, cloth))
    x, z = -49.5, 992
    g[loop] = _loop(x)
    g[stud] = _stud(x, z)
    a = np.arange(16) * (2 * np.pi / 16)
    for ids, d in zip(np.flatnonzero(ties).reshape(2, -1), (254.5, 259)):
        r = 7.16 + (261.5 - d) * .05
        ring = np.column_stack((x + r * np.cos(a), np.full_like(a, -d), z + r * np.sin(a)))
        c[ids] = _cord(ring, 2.28, closed=True)

    # The short drop clears the skirt as the knee lifts. Keep the lacquer,
    # brass and the four ribs together, with the foot tipped slightly out.
    old = c[hanger][:-2].reshape(8, 6, 3)[-1].mean(axis=0)
    if np.linalg.norm(old - (-39.78, -268.72, 890.34)) > .1:
        raise ValueError('Expected the original hanging tin in the packed stance')
    top = np.array([x, -263, 920])
    tilt = turn((1, 0, 0), -2.5)
    g[tin] = (g[tin] - old) @ tilt.T + top
    c[ribs] = _net(c[ribs] - old) @ tilt.T + top
    # Separate the three crossings of the original flattened trefoil. Cinch
    # the five-sided sections to the diameter of the loose ends.
    braid = c[knot].reshape(26, 5, 3)
    braid += .16 * (braid.mean(axis=1, keepdims=True) - braid)
    braid[:, :, 1] += 1.5 * np.sin(np.arange(26)[:, None] * (6 * np.pi / 26))
    c[knot] = braid.reshape(-1, 3) + top - old + [0, -2.8, 6]
    c[hanger] = _cord(np.linspace([x, -259, z - 7.5], top + [0, -1.2, 4.5], 8), 2.85)
    # One end a little longer than the other, both over the shoulder of the lid.
    for ids, side in zip(np.flatnonzero(tails).reshape(2, -1), (-1, 1)):
        path = np.array([(4 * side, -7, 6), (6 * side, -11, -10),
                         (8 * side, -17, -16), (10 * side, -26 + side * 2, -18.38 + side * .38)])
        c[ids] = _cord(top + path @ tilt.T, 1.9)

    # The gold cords follow the thighs as well as the waist. Undo each
    # point's own skin transform so the packed walk retains that movement.
    gold = _sash(c, labels)
    skin = np.einsum('ij,ijkl->ikl', cloth.w[gold], world[cloth.ids[gold]])
    offset = c[gold] / 1000 - skin[:, :3, 3]
    cloth.v[gold] = np.linalg.solve(skin[:, :3, :3], offset[..., None])[:, :, 0]
    inverse = np.linalg.inv(mount[:3, :3])
    for part, points, mask in ((gear, g, hanging), (cloth, c, sling)):
        part.v[mask] = (points[mask] / 1000 - mount[:3, 3]) @ inverse.T
        part.obj.data.vertices.foreach_set('co', part.v.astype('f').ravel())
        part.obj.data.update()
    ctx.hook('caddy').apply(ctx)
    ctx.hook('lining').apply(ctx)
