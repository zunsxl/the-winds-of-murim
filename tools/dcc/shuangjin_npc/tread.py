"""Plant raised heels in rest space without changing the calf or the hem."""
import numpy as np

from figure import step


# Start of the rise along each last, toe=0 and heel=1. Straight soles can
# pitch as a unit. The curved lasts bend mostly behind the ball of the foot.
# The pilot, cook and florist only need one shoe reset.
RISE = {
    2: (None, 0.), 8: (0., None), 11: (0., 0.), 12: (.46, .49),
    15: (0., 0.), 20: (.15, .08), 21: (0., None), 22: (.44, .44),
    23: (.21, .21), 24: (.20, .20),
}


def _foot(v, edges, side, ceiling):
    # Follow the welded shoe. The broker's low skirt overlaps the entire
    # foot in projection and joins the ankle just above the cutoff.
    x, _, z = v.T
    seeds = (side * x > 0.) & (z < .010)
    a, b = edges[(z[edges] < ceiling).all(axis=1)].T
    while True:
        count = seeds.sum()
        seeds[a[seeds[b]]] = True
        seeds[b[seeds[a]]] = True
        if seeds.sum() == count:
            return seeds


def _settle(points, start, ceiling, arch):
    # Estimate heading from the sole, not the flared cuff or the hips.
    xy, z = points[:, :2], points[:, 2]
    low = z < .075
    axis = np.linalg.eigh(np.cov(xy[low].T))[1][:, 1]
    axis *= np.sign(axis[1])
    along = xy @ axis
    length = np.ptp(along[low])
    t = (along - along[low].min()) / length
    arm = length * (t - start)
    if start:
        radius = np.hypot(arm, .12 * length)
        gain = .5 * (1. + arm / radius)
        arm = .5 * (arm + radius)
    else:
        gain = 1.

    # Solve the common supporting line of the two contact patches. The
    # native toe curl and the arch survive the correction.
    fore, heel = t < .50, t > .70
    # Both of the carrier's soft soles sag slightly at the waist.
    base = z + arch * step(.41, .59, t) * step(.81, .64, t)
    a, b = 0., .55
    for _ in range(28):
        slope = (a + b) * .5
        level = base - slope * arm
        if level[fore].min() < level[heel].min():
            a = slope
        else:
            b = slope
    pitch = slope * gain
    cosine = 1. / np.sqrt(1. + pitch**2)
    floor = (level - level.min()) * cosine
    # Leave a little compliance in the last millimetre of the tread.
    floor *= .2 + .8 * step(0., .0015, floor)
    blend = step(ceiling, .050, z)
    shift = (cosine - 1.) * arm + pitch * cosine * (z - .035)
    points[:, :2] += (blend * shift)[:, None] * axis
    points[:, 2] = z + blend * (floor - z)
    return points


def plant(f, vertices, edges):
    """Return normalized vertices in the original survey order."""
    result = vertices.copy()
    i = f.p.i
    if i not in RISE:
        return result
    ceiling = .087 if i == 12 else .145
    v = np.asarray(vertices, dtype=float) * f.p.height
    for side, start in zip((1, -1), RISE[i]):
        if start is not None:
            shoe = _foot(v, edges, side, ceiling)
            arch = .0017 if i == 20 else 0.
            result[shoe] = _settle(v[shoe], start, ceiling, arch) / f.p.height
    return result
