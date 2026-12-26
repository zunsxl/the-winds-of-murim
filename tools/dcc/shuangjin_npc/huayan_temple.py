"""Re-seat Hua Yan's right-hand temple lock on clean hair-coloured texels."""
import numpy as np


def repair(v, tri, uv, mat):
    """Copy loop UVs, changing only the two tiny skin-material temple charts."""
    fixed = uv.copy()
    centre = v[tri].mean(axis=1)
    x, y, z = centre.T
    temple = (mat == 0) & (x > .037) & (x < .05) & (y < -.035) & (z > 1.505) & (z < 1.545)
    # Texel centres on the 4K source sheet, measured from upper left.
    scale = np.array((4096., -4096.))
    offset = np.array((-.5, 4095.5))
    px = uv*scale + offset

    def chart(lo, hi):
        return temple & ((px > lo) & (px < hi)).all(axis=(1, 2))

    lock = chart((10, 3712), (53, 3890))
    tip = chart((3786, 3748), (3803, 3756))
    # Preserve winding and continuity within each island. The centre of the
    # same strand, above the blown-out diagonal, is clear across all four maps.
    strand = px[lock]
    weight = np.clip((strand[..., 1:2] - 3718.) / 16., 0., 1.)
    target = (strand - (31, 3780)) * (.43, .36) + (32, 3770)
    px[lock] = strand + weight * (target - strand)
    px[tip] = (px[tip] - (3793, 3752)) + (33, 3809)
    changed = lock | tip
    fixed[changed] = (px[changed] - offset) / scale
    return fixed
