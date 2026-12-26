"""Round isolated points at the ends of two residents' facial hair."""
import numpy as np

from figure import step


def refine(f, tri, vertices):
    """Compress only the protruding ends in the nose-relative portrait frame."""
    result = vertices.copy()
    if f.p.i not in (1, 24):
        return result

    scale = .11 / 256.
    x, depth, y = ((vertices - f.nose) / scale).T
    x = 128. + x
    y = 128. - y
    if f.p.i == 1:
        # Ten vertices protrude below the rounded chin at the stubble line.
        cap = step(95, 80, depth) * step(30, 15, abs(x - 129))
        lift = .82 * np.maximum(y - 245, 0.) * cap * step(290, 255, y)
    else:
        # Keep the watchman's tapered beard, rounding its three lower spikes.
        cap = step(79, 70, depth) * step(40, 20, abs(x - 130))
        lift = .75 * np.maximum(y - 269, 0.) * cap * step(286, 282, y)
    result[:, 2] += lift * scale
    return result
