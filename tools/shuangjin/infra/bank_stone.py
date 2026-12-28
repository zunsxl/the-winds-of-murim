"""Long dressed courses facing the beacon walk and the turn from Lantern Street."""
import numpy as np

from tools.shuangjin.infra import stone as st


def seepage(u, below, caps):
    """Measure the gaps between the laid caps. Their exposed corners are chipped."""
    if len(caps) < 2:
        return np.zeros_like(u)
    caps = caps[np.argsort(caps.mean(1))]
    left, right = caps[:-1].max(1), caps[1:].min(1)
    source = .5 * (left + right)
    loose = st.smooth(.0135, .017, right - left)
    width = .10 + .13 * np.minimum(below, 1.5)
    trails = loose * np.exp(-((u[..., None] - source) / width[..., None]) ** 2)
    return trails.max(-1) * np.exp(-below / 1.45)


def facing(points, colours, cells, caps, run, top, height):
    """Colour only the block fronts and arrises. General weather and splash follow."""
    origin = np.array(run.xy(0.))
    along = (np.array(run.xy(run.len)) - origin) / run.len
    u, z = (points[..., :2] - origin) @ along, points[..., 2]
    drip = seepage(u, np.maximum(0., top - .16 - z), (caps[..., :2] - origin) @ along)
    above_ground = z - height(points[..., 0] + 225., 275. - points[..., 1])

    # The position of each dressed edge survives in the source quadrilateral.
    # Larger missing corners collect dirt just behind their rubbed bright edges.
    delta = np.stack([u, z], -1)[:, :, None] - cells[:, None]
    distance = np.linalg.norm(delta, axis=-1)
    broken = st.smooth(.021, .052, distance.min(1))
    notch = (broken[:, None] * (1 - st.smooth(.05, .17, distance))).max(2)
    r, g, b = np.moveaxis(colours[..., :3], -1, 0)
    joint = st.smooth(.02, .16, r - r[:, -1:])
    lip = st.smooth(.04, .18, g - g[:, -1:])

    # Keep the original variation between stones. Darken the foot of the
    # wall at the surveyed grade and let rain through wider gaps overhead.
    age = np.clip(.75 * (r[:, -1:] - .28), -.11, .11)
    damp = (1 - st.smooth(.10, .68, above_ground)) * (.6 + .4 * st.noise(points, 1.15, 290))
    wear = lip * notch * (1 - damp)
    # The lower return of an older block has lost more polish than the broken corner.
    under = 1 - st.smooth(-.08, .09, z - z[:, -1:])
    dull = lip * (1 - notch) * (.31 + 2 * age + .23 * under + .2 * damp)
    r += age * (1 - .65 * joint) + .25 * drip + .075 * damp + .13 * joint * notch - .065 * wear
    g += .23 * wear - .12 * dull - .06 * drip
    b += .09 * drip + .09 * damp * joint + .055 * notch * joint
    np.clip(colours[..., :3], 0., 1., out=colours[..., :3])
