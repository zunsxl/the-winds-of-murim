"""Break up smooth brow masses with short, overlapping tapered hairs."""
import numpy as np
from scipy.ndimage import gaussian_filter


# Traced on each 256-unit nose projection. For each side, from bridge to
# temple: x endpoints, half thickness, then five equally spaced y samples.
TRACES = {
    1: ((109, 49, 6, 51, 47, 45, 44, 46), (148, 207, 7, 55, 51, 46, 45, 47)),
    2: ((116, 60, 3, 57, 53, 48, 46, 50), (156, 216, 3, 53, 48, 46, 46, 52)),
    3: ((116, 66, 7, 77, 68, 59, 52, 48), (146, 203, 8, 78, 71, 64, 57, 50)),
    4: ((112, 49, 3, 65, 62, 58, 54, 52), (141, 206, 3, 64, 60, 55, 50, 51)),
    5: ((110, 53, 4, 54, 51, 47, 46, 50), (144, 202, 4, 52, 49, 46, 45, 51)),
    6: ((113, 49, 9, 51, 47, 44, 41, 43), (152, 206, 9, 48, 45, 40, 38, 43)),
    7: ((99, 54, 4, 56, 53, 52, 52, 54), (151, 186, 4, 55, 53, 52, 51, 51)),
    8: ((102, 37, 9, 23, 29, 31, 32, 44), (151, 213, 9, 24, 29, 31, 35, 45)),
    9: ((101, 44, 6, 61, 57, 55, 53, 53), (129, 194, 7, 61, 59, 56, 54, 55)),
    10: ((111, 55, 2.6, 55, 53, 52, 52, 53), (144, 201, 2.7, 55, 53, 51, 49, 51)),
    11: ((119, 60, 5, 65, 62, 58, 53, 55), (136, 198, 5, 66, 63, 58, 52, 49)),
    12: ((113, 42, 4, 66, 61, 59, 60, 71), (151, 206, 5, 66, 61, 58, 58, 65)),
    13: ((106, 49, 3, 63, 60, 58, 58, 64), (141, 193, 3, 63, 60, 59, 58, 61)),
    14: ((96, 39, 8, 35, 38, 37, 37, 45), (139, 207, 9, 41, 39, 38, 37, 45)),
    15: ((111, 52, 4, 66, 61, 57, 56, 62), (141, 201, 4, 65, 61, 57, 55, 60)),
    16: ((115, 53, 4, 64, 57, 50, 44, 41), (137, 203, 4, 62, 56, 51, 44, 41)),
    17: ((113, 54, 4, 51, 46, 44, 46, 50), (154, 215, 4, 50, 45, 43, 45, 55)),
    18: ((101, 46, 3, 49, 48, 46, 45, 50), (143, 194, 4, 51, 46, 41, 39, 41)),
    19: ((99, 41, 7, 27, 26, 28, 32, 41), (142, 209, 8, 31, 27, 28, 32, 43)),
    20: ((118, 51, 9, 64, 58, 55, 53, 54), (145, 210, 9, 63, 58, 54, 52, 51)),
    21: ((105, 42, 4, 41, 37, 35, 35, 38), (141, 202, 4, 42, 39, 36, 36, 41)),
    22: ((105, 51, 7, 65, 63, 63, 63, 62), (142, 195, 7, 70, 66, 62, 62, 65)),
    23: ((116, 58, 4, 66, 63, 60, 58, 57), (140, 193, 5, 68, 63, 59, 57, 58)),
    24: ((109, 51, 7, 50, 47, 44, 40, 42), (134, 204, 9, 50, 46, 41, 37, 38)),
}


def refine(i, rgb, reference):
    """Return float sRGB with local hair contrast and original pigment."""
    result = rgb.copy()
    scale = len(rgb) / 256
    rng = np.random.default_rng(7319 + i)
    for start, end, radius, *arc in TRACES[i]:
        left = int((min(start, end) - 5) * scale)
        right = int((max(start, end) + 5) * scale)
        patch = result[:int((max(arc) + radius + 6) * scale), left:right]
        density = np.zeros(patch.shape[:2], dtype='f')
        length = abs(end - start)
        count = int(length * radius * .48)

        def random(low, high):
            return rng.uniform(low, high, (count, 1))

        # The roots at the bridge grow upwards. Along the arch, the two
        # margins comb towards one another and narrow through the tail.
        root = random(0, .98)
        offset = random(-1, 1) * (.67 + .33 * np.sin(root * np.pi))
        upright = np.exp(-root * 8)
        t = np.linspace(0, 1, int(scale * 13))[None, :]
        run = random(5, 12) * (1 - .64 * upright) / length
        u = root + run * t
        x = (start + u * (end - start)) * scale - left
        rise = -.53 * offset - .79 * upright + random(-.28, .21)
        y = np.interp(u, np.linspace(0, 1, 5), arc)
        y += radius * (offset + rise * t - .46 * t * (1 - t))
        y *= scale
        # Bilinear splat keeps subpixel hairs continuous across resolutions.
        weight = random(.45, 1) * np.sin(np.pi * t) ** .64
        weight *= np.clip((1 - u) * 24, 0, 1)
        for a in (0, 1):
            for b in (0, 1):
                ix, iy = x.astype(int) + a, y.astype(int) + b
                ink = weight * (1 - abs(ix - x)) * (1 - abs(iy - y))
                np.add.at(density, (iy.clip(0, len(patch) - 1), ix.clip(0, right - left - 1)), ink)
        ink = gaussian_filter(density * scale, .24 * scale)
        # Redistribute existing tone between shafts and the spaces between
        # them. Pale brows catch the light along the shafts.
        contrast = gaussian_filter(ink, 1.16 * scale) - ink
        gain = -12 if i in (8, 14, 19) else 11
        if gain > 0:
            gain = gain * np.clip(patch[..., 0] / 92., .42, 1.)
        patch += (gain * np.tanh(contrast))[..., None]
    return result.clip(0, 255)
