"""Seat the mender's tool roll and continue the linen around his left shin."""
from math import cos, pi

import numpy as np

import finish_carry
import pose_clips

CLIPS = ('Walk',)
RING = 'aux_gear_a_01'


def angle(t):
    # The right knee lifts highest just before the heel lands. Turn the
    # broad back of the roll along the fold so its inner corner clears it.
    return 7. + 3.5 * (.5 + .5 * cos(2. * pi * (t - .4))) ** 2


def walk(w, t):
    # Start from the normal thigh follow. Solve this pose with the roll
    # free to pivot at the ring, then restore the rule for the next pose.
    w.world()
    follow = w.follow.pop(RING)
    try:
        twist = angle(t)
        pose_clips.bend(w, RING, (0., 1., 3.), twist)
        pose_clips.bend(w, RING, (1., 0., 0.), twist - 7.)
        w.world()
    finally:
        w.follow[RING] = follow


def wrap_uv(points):
    """Map the lowest turn to the intact stitched edge on his own body atlas."""
    # Bind millimetres. The fold runs all the way around the shin at 164 mm,
    # but the old skin touch-up rises to 197 mm on the front and outside.
    x, y, z = points.transpose(2, 0, 1)
    band = (x.min(axis=1) > 0.) & (z.min(axis=1) < 198.) & (z.max(axis=1) > 164.)
    x, y, z = x[band] - 154., 42. - y[band], z[band]

    # Repeat the clean stitch along the circumference. Choose one sector per
    # face so a triangle straddling the seam never samples across the atlas.
    sector = pi / 6.
    centre = np.arctan2(x.mean(axis=1), y.mean(axis=1))
    start = np.round(centre / sector)[:, None] * sector
    along = (np.arctan2(x, y) - start + pi) % (2. * pi) - pi
    u = 1295. + 1.8 * (z - 164.)
    v = 4096. - (3616. + 20. * along)
    return band, np.stack((u, v), axis=-1) / 4096.


def apply(ctx):
    import core
    import rig_skin

    mesh = ctx.body.data
    tri = rig_skin.triangles(ctx.body)
    band, patch = wrap_uv(core.vertices(ctx.body)[tri] * 1000.)
    loops = np.empty((len(tri), 3), 'i')
    mesh.loop_triangles.foreach_get('loops', loops.ravel())
    uv = np.empty((len(mesh.loops), 2), 'f')
    layer = mesh.uv_layers['UVMap'].uv
    layer.foreach_get('vector', uv.ravel())
    uv[loops[band]] = patch
    layer.foreach_set('vector', uv.ravel())
    mesh.update()
    finish_carry.key_walk(ctx, RING, angle)
