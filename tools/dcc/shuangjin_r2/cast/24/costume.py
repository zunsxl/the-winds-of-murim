"""Steps of 24's own: slits in a coat whose hem is torn, and the slit behind stays closed while the person stands."""
import numpy as np

import garment as g


def remember_hang(w, names, pose='stance'):
    """Keep how these panels hang in `pose`, before their weights change. hang_again() brings them back to it."""
    b = w.body
    w.hung = {p.name: b.move(p.v, g.dense(p.w), pose) for p in w.pieces if p.name.startswith(tuple(names))}


def hang_again(w, pose='stance', below=None):
    """The panels of remember_hang() hang in `pose` as they did, with their new weights. A half that follows its own leg would
    leave a slit open there, because the person stands with one leg aside.
    below: [low, high], only the cloth under the armour's edge does it, between these heights it fades out.
    """
    b = w.body
    for piece in w.pieces:
        if piece.name in w.hung:
            move = b.unpose(w.hung[piece.name], g.dense(piece.w), pose) - piece.v
            if below:
                move = move * g.step(below[1], below[0], piece.v[:, 2])[:, None]
            piece.v = piece.v + move
            if piece.near is not None:
                piece.near = piece.near + move
            print(f'HANG AGAIN {piece.name}: by at most {1000. * np.linalg.norm(move, axis=1).max():.0f} mm', flush=True)


def under_armour(w, names, much, seam, low, high):
    """Draw a coat in where armour lies over it. The plates follow the thigh less than the cloth, most of all at the side.

    much, seam: metres in front and behind, and how much more at the side seam. low, high: [begin, full] and [full, end] heights.
    """
    for piece in w.pieces:
        if not piece.name.startswith(tuple(names)):
            continue
        z = piece.v[:, 2]
        out = g.unit((piece.v - w.spine(z)) * [1., 1., 0.])
        size = (much + seam * np.abs(out[:, 0]) ** 3) * g.step(low[0], low[1], z) * g.step(high[1], high[0], z)
        move = -out * size[:, None]
        piece.v = piece.v + move
        if piece.near is not None:
            piece.near = piece.near + move
        print(f'UNDER ARMOUR {piece.name}: by at most {1000. * size.max():.0f} mm', flush=True)


def front_fold(body, piece, name):
    """Carry the two front edges across the knees together. Let each side fall back to its own leg towards the side seam.

    The wider sweep at the hem lets either foot pass. At the top the tassets need the cloth to fall against the thigh.
    Use the same changeover height for the pelvis and calf so that four joints always suffice, including on the fringe.
    """
    x, _, z = piece.v.T
    left = 'left' in name
    across = (x - .014) * (1. if left else -1.)
    span = g.lerp(.225, .135, g.step(.32, .65, z))
    other = .5 * np.clip(1. - across / span, 0., 2.) * g.step(.89, .685, z)
    leg = g.step(.99, .643, z)
    shin = g.step(.643, .08, z)
    weights = np.zeros((len(z), len(body.names)))
    weights[:, body.col['pelvis']] = 1. - leg
    for side, share in zip('lr' if left else 'rl', (1. - other, other)):
        weights[:, body.col['thigh_' + side]] = leg * share * (1. - shin)
        weights[:, body.col['calf_' + side]] = leg * share * shin
    piece.w = weights

    move = np.zeros_like(piece.v)
    move[:, 1] = -.041 * g.step(.245, .024, abs(across)) * g.step(.595, .445, z)
    edge = g.step(.16, .045, abs(x))
    tuck = g.step(.45, .605, z) * g.step(.825, .71, z) * edge
    move[:, 1] += (.005 if name.startswith('Under') else .020) * tuck
    if name == 'Coat left front':
        move[:, 0] += .015 * g.step(.67, .74, z) * g.step(.96, .86, z) * edge
    elif name == 'Coat right front':
        hip = g.step(.13, .04, np.linalg.norm(piece.v - [-.203, -.109, .63], axis=1))
        move += hip[:, None] * [.014, .007, 0.]
    return move


def dress(w):
    """Fit the walking coat under the scales and carry the cord over their new lower arc."""
    for piece in w.pieces:
        name = piece.name.removesuffix(' fray')
        x, y, z = piece.v.T
        if name in ('Under coat left front', 'Under coat right front', 'Coat left front', 'Coat right front'):
            move = front_fold(w.body, piece, name)
        elif name in ('Under coat left back', 'Under coat right back'):
            # Turn the exposed inner corners away from the returning heel, with their torn ends.
            if name == 'Under coat right back':
                at, reach, shift = [.006, .269, .363], [.14, .145, .175], [-.033, -.005, 0.]
            else:
                at, reach, shift = [.045, .174, .332], [.145, .145, .211], [.020, .014, 0.]
            move = g.step(1., .3, np.linalg.norm((piece.v - at) / reach, axis=1))[:, None] * shift
        elif name.startswith(('Left tasset', 'Right tasset')) or name in ('Belt tongue', 'Oxblood cord tail', 'Oxblood cord tassel'):
            # Carry the backing, lacing, drilled holes and bound edge with the plates. Keep the hinge and knot in place.
            move = np.zeros_like(piece.v)
            move[:, 1] = -.052 * g.step(.875, .682, z) * g.step(-.02, -.17, y) * g.step(.22, .045, abs(x))
            if name.startswith('Oxblood cord'):
                move[:, 1] -= .028 * g.step(1.066, .978, z) + .030 * g.step(.90, .75, z)
        else:
            continue
        piece.v = piece.v + move
        if piece.near is not None:
            piece.near = piece.near + move


OWN = {'remember_hang': remember_hang, 'hang_again': hang_again, 'under_armour': under_armour}
