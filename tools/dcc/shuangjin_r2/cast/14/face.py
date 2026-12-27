"""The neck of 14: one narrow triangle below the right ear stood 55 degrees against the skin around it and read as a nick.

face.py calls adjust() after the face shapes are built. These points of the bind pose move a little along the normal of
the skin there, at most 0.62 mm. No point, face, UV or weight changes, and every face shape keeps its offsets.
The numbers come from Saved/ShuangjinR2/face/nick.py. It looks for the smallest move that takes the step out,
in the shape and in the shading.
"""
import numpy as np

import core
import face_keys

OUT = np.array((-0.8108, -0.5717, -0.1257))     # away from the neck
POINTS = np.array((                     # place in the bind pose and way outward, all in mm
    (-52.52, -24.58, 1416.40, -0.21),
    (-51.87, -25.66, 1430.65, -0.09),
    (-50.04, -29.46, 1426.43, -0.40),
    (-49.07, -31.08, 1442.11, +0.08),
    (-48.19, -32.25, 1423.68, -0.62),
    (-47.55, -32.53, 1418.45, -0.21),
    (-46.34, -36.73, 1444.22, -0.04),
    (-46.23, -39.06, 1446.44, +0.08),
    (-44.45, -37.57, 1435.72, +0.52),
    (-44.25, -36.63, 1418.98, -0.25),
    (-44.17, -43.82, 1444.96, -0.09),
    (-43.76, -39.61, 1440.38, +0.33),
    (-43.15, -42.41, 1442.79, -0.43),
    (-41.50, -40.44, 1431.97, +0.62),
    (-35.67, -48.04, 1434.99, +0.16),
))


def adjust(ctx, work):
    v = core.vertices(ctx.body)
    far = np.linalg.norm(v[None]*1000. - POINTS[:, None, :3], axis=2)
    ids = far.argmin(axis=1)
    if far.min(axis=1).max() > .05 or len(set(ids)) < len(ids):
        raise ValueError('cast/14/face.py: the neck of 14 has other points now, so its table no longer fits')
    v[ids] += POINTS[:, 3:]*OUT*.001
    work.skin.v[ids] = v[ids]
    ctx.body.data.vertices.foreach_set('co', v.astype('f').ravel())
    ctx.body.data.update()
    face_keys.sync(ctx.body)
