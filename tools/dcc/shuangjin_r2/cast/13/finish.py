"""Ease the two linen cuffs above the host's left thumb in the tray stance.

Both are garment.ring_sheet grids with twelve rows on each side, then
two rolled edges. Work in posed millimetres, keeping the existing skinning.
"""
import numpy as np


def _unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def _smooth(p, rounds):
    """Follow the weft around the closed ring, never across the turn."""
    for _ in range(rounds):
        p = .5 * p + .25 * (np.roll(p, 1, axis=-2) + np.roll(p, -1, axis=-2))
    return p


def _normal(p):
    weft = np.roll(p, -1, axis=1) - np.roll(p, 1, axis=1)
    return _unit(np.cross(weft, np.gradient(p, axis=0)))


def _layers(rows):
    face, back = rows[:12], rows[12:24]
    return .5 * (face + back), .5 * (face - back)


def _turned(rows):
    """Keep the jacket end and its lining fixed. Re-form the turn at row 3."""
    p, half = _layers(rows)
    col = np.arange(72)
    # Fade across the thumb side, including the wrap through column zero.
    t = np.clip((np.cos((col - 55) * np.pi / 36) + .22) * 2.3, 0., 1.)
    side = (t * t * (3. - 2. * t))[:, None]
    fade = side * np.array([0, 1, 1, 1, 1, .8, .4, .1, 0, 0, 0, 0])[:, None, None]
    q = p + fade * (_smooth(p, 12) - p)

    def roll(centre, width):
        return np.exp(-(((col - centre + 36) % 72 - 36) / width)**2)[:, None]

    # The cloth at the lip has doubled back on itself. Take the direction
    # from the sound row behind it and give the wrist cuff room underneath.
    outward = _unit(_smooth(half[5], 8))
    ease = 6 * roll(46, 4) + 6 * roll(53, 4) + 5 * roll(59, 5) + 3 * roll(66, 7)
    lift = np.array([0, .65, 1, 1, 1.14, 1.5, 1.6, 1, 0, 0, 0, 0])[:, None, None]
    q += fade * lift * ease * outward
    # Draw the turn towards the thumb to cover the cut end of the forearm.
    q += fade * roll(49, 4) * np.array([-3., -1., 1.5])

    along = np.roll(q[3], -1, axis=0) - np.roll(q[3], 1, axis=0)
    front = _unit(np.cross(along, outward))
    centre = .5 * (q[2] + q[4])
    bend = side * roll(54, 9)
    for row, offset in ((2, -5 * outward), (3, 4 * front), (4, 5 * outward)):
        q[row] += bend * (centre + offset - q[row])
    half += fade * (1.2 * _normal(q) - half)
    rows[:12], rows[12:24] = q + half, q - half


def _wrist(rows):
    """Unfold the small pinch at the inner opening, leaving the wrist covered."""
    p, half = _layers(rows)
    side = np.clip((4. - abs(np.arange(44) - 37)) / 2., 0., 1.)[:, None]
    fade = side * np.array([0] * 8 + [.65, 1, 1, 1])[:, None, None]
    q = p + fade * (_smooth(p, 4) - p)
    q[8:11] += fade[8:11] * (.5 * (q[7:10] + q[9:12]) - q[8:11])
    normal = _normal(q)
    q += 1.4 * fade * normal
    half += fade * (1.15 * normal - half)
    rows[:12], rows[12:24] = q + half, q - half
    # Carry the narrow rolled edge with its two neighbours.
    rows[25] += side * (q[-1] + _unit(q[-1] - q[-2]) - rows[25])


def apply(ctx):
    import rig_skin
    import rig_weights
    from pose_rig import Rig

    rig = Rig.of(ctx.arm).read(ctx.arm)
    cloth, = rig_skin.gather(ctx, rig.names, ('Garments',))
    names = rig_weights.names_of(cloth)
    mesh = cloth.obj.data
    for name, columns, shape in (('Left cuff', 72, _turned), ('Left wrist cuff', 44, _wrist)):
        ids = np.flatnonzero(names == name)
        if len(ids) != 26 * columns or mesh.shape_keys:
            raise ValueError(f'Expected the packed {name} grid')
        pose = np.einsum('nk,nkij->nij', cloth.w[ids], rig.world()[cloth.ids[ids]])
        start = rig.skin(cloth.v[ids], cloth.ids[ids], cloth.w[ids]) * 1000.
        rows = start.reshape(26, columns, 3).copy()
        shape(rows)
        delta = (rows.reshape(-1, 3) - start) * .001
        cloth.v[ids] += np.linalg.solve(pose[:, :3, :3], delta[..., None])[..., 0]
    mesh.vertices.foreach_set('co', cloth.v.astype('f').ravel())
    mesh.update()
