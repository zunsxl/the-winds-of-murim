"""Resolve native skin detail on the residents' upright frontal charts.

Called after complexion.refine and before feature work. Never replace a
nostril with a drawn opening: the original shading determines its shape.
"""
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates

from complexion import WEAR
from cornea import LANDMARKS
from figure import step
from mouth import LIPS


# Left and right alar folds (x, y), and extent of the nasal base in the
# 256-unit frame. These control local contrast and relief, not pigment.
ALAR = (
    (104, 139, 147, 139, 30), (116, 134, 148, 134, 27),
    (105, 135, 155, 136, 34), (112, 134, 135, 134, 22),
    (116, 134, 145, 134, 25), (106, 131, 151, 130, 34),
    (116, 142, 135, 141, 23), (106, 136, 148, 134, 35),
    (103, 134, 137, 134, 28), (113, 133, 135, 133, 21),
    (110, 132, 144, 131, 26), (114, 140, 142, 142, 26),
    (111, 139, 139, 139, 22), (105, 138, 141, 138, 31),
    (114, 139, 143, 141, 24), (114, 130, 139, 131, 25),
    (119, 138, 149, 137, 28), (112, 137, 137, 137, 27),
    (108, 136, 145, 136, 32), (105, 137, 152, 137, 32),
    (110, 130, 139, 130, 27), (114, 139, 141, 138, 24),
    (112, 140, 139, 140, 23), (102, 128, 150, 128, 32),
)


def _rebalance_tip(i, rgb, skin, x, y):
    """Lift duplicated shadows on the wing and tip using adjacent skin.

    The watchman's upper duplicate lies almost at the surface apex. Its
    black centre also dropped out of the colour-keyed skin mask. Restrict
    this repair by measured chart position instead of that key.
    """
    duplicates = {
        9: ((147., 133., 6., 4., -.16),),
        11: ((107., 131.8, 7., 3.6, .22), (147., 130.4, 6., 3.4, -.27)),
        17: ((153., 138.7, 7., 3.8, -.48),),
        24: ((107., 122., 4., 3.9, .33), (138.6, 124.1, 11.6, 7.9, -.25)),
    }
    if i not in duplicates:
        return rgb, skin
    result = rgb.copy()
    coverage = skin.copy()
    scale = len(rgb) / 256.
    for cx, cy, w, radius, tilt in duplicates[i]:
        dy = y - cy - tilt*(x-cx)
        support = step(1.46, .16, ((x-cx)/w)**2 + (dy/radius)**2)
        if i == 9:
            support *= .76
        if i == 11:
            # Preserve the actual fold under the flared wings. Only reduce
            # the hard additional shadow crossing the island edge.
            support *= .46
        rows, cols = np.where(support > 0.)
        # Sample either side along the short axis of the false shadow.
        offsets = dy[rows, cols]
        centre = rows - offsets*scale
        t = np.clip(.5 + .5*offsets/radius, 0., 1.)
        weight = support[rows, cols]
        for channel in (coverage, *result.transpose(2, 0, 1)):
            top = map_coordinates(channel, (centre-radius*scale, cols), order=1)
            base = map_coordinates(channel, (centre+radius*scale, cols), order=1)
            fill = top + (base-top)*t**1.35
            channel[rows, cols] += weight * np.maximum(0., fill-channel[rows, cols])
    return result, coverage


def refine(i, rgb, skin, h, rough):
    """Return revised sRGB, total height in metres, and roughness offset."""
    size = len(skin)
    scale = size / 256.
    grid = (np.arange(size, dtype='f') + .5) / scale
    x, y = grid[None, :], grid[:, None]
    age, sun = WEAR[i-1]

    def oval(cx, cy, w, r):
        return np.exp(-(((x-cx)/w)**2 + ((y-cy)/r)**2))

    def blur(field, radius):
        # Work on a compact, antialiased proxy for larger physical radii.
        sigma = scale * radius
        if sigma <= 5.:
            return gaussian_filter(field, sigma)
        n = round(768. / radius)
        small = Image.fromarray(field).resize((n, n), Image.Resampling.BILINEAR)
        soft = gaussian_filter(np.asarray(small), sigma*n/size)
        return np.asarray(Image.fromarray(soft).resize((size, size), Image.Resampling.BICUBIC))

    rgb, skin = _rebalance_tip(i, rgb, skin, x, y)
    r, g, b = rgb.transpose(2, 0, 1)
    lum = .27*r + .64*g + .09*b
    active = skin * step(36., 86., lum) * step(6., 32., r-b)
    active *= step(1., .77, ((x-128.)/107.)**2 + ((y-119.)/110.)**2)
    for lx, ly, rx, ry in LANDMARKS[i][:2]:
        cx, cy = (lx+rx)*.5, (ly+ry)*.5
        active *= step(1., 1.78, ((x-cx)/36.)**2 + ((y-cy+11.)/31.)**2)
    left, right, seam = LIPS[i][:3]
    active *= step(1., 1.48, ((x-(left+right)*.5)/((right-left)*.5+11.))**2 +
                   ((y-sum(seam)/len(seam))/22.)**2)
    # Keep moustache fibres and stubble independent of the dermal relief.
    if i in (1, 3, 6, 8, 9, 14, 16, 19, 22, 24):
        active *= step(154., 138., y)

    lx, ly, rx, ry, width = ALAR[i-1]
    cx, cy = (lx+rx)*.5, (ly+ry)*.5
    ala = np.maximum(oval(lx, ly, 10, 6), oval(rx, ry, 10, 6))
    nose = np.maximum(oval(cx, cy-8, width*1.12, 16), oval(cx, 102, 16, 35))
    cheek = np.maximum(oval(lx-34, ly-14, 35, 31), oval(rx+34, ry-14, 35, 31))

    # Suppress the one-texel steps where albedo islands meet under the tip.
    # Enhance the existing fold only after filtering out those discontinuities.
    clean = blur(lum, .61)
    split = step(2.1, 6., abs(lum-clean))
    repair = np.maximum(nose*.67, split)
    out = rgb.copy()
    for channel in out.transpose(2, 0, 1):
        channel += active * repair * (blur(channel, .61)-channel)
    fold = blur(clean, .66) - blur(clean, 2.85)
    contrast = 12. * np.tanh(fold/13.)
    sharpen = contrast * (.14 + .25*nose + .55*ala)

    # Broad desaturated reflections in the source cheeks and on the bridge
    # are already lit. Soften these without flattening a real scar or wrinkle.
    broad = blur(clean, 7.8)
    glare = step(3., 18., clean-broad) * step(104., 174., lum)
    flare = glare * (cheek + .65*nose) * step(100., 44., r-b)
    glare_cut = flare * (10. if i in (14, 17, 23) else 6.)
    blotch = np.clip(blur(clean, 1.8)-broad, -12., 12.) * cheek
    out += (active*(sharpen - glare_cut - .30*blotch))[..., None]
    if i == 18:
        # Ease the dark streak below the right nasal wing, sampling across
        # the streak while keeping the nostril and lip edge clear.
        patch = oval(141., 144., 6.4, 6.8) * step(134., 140., y) * step(155., 149., y)
        patch *= skin * step(17., 9., abs(x-141.))
        width = round(7.*scale)
        mean = .5*(np.roll(rgb, width, axis=1) + np.roll(rgb, -width, axis=1))
        out += (.89*patch)[..., None] * np.clip(mean-rgb, 0., 53.)

    # Pigment and bump share the same pore centres. Use a separate softer
    # scale of tiny skin ridges, with stronger relief over the nasal wings.
    rng = np.random.default_rng(124319*i)
    knots = rng.standard_normal((432, 432), dtype='f')
    texture = np.asarray(Image.fromarray(knots).resize((size, size), Image.Resampling.BICUBIC))
    ridges = texture - blur(texture, .96)
    texture_weight = (.65 + .38*age + .12*sun) * (.63 + .54*nose + .4*cheek)
    micro = (h - blur(h, .9))*1.e6
    pigment = (.15*micro + 1.34*ridges) * texture_weight
    out += (active * np.clip(pigment, -6., 4.))[..., None]
    height = h + active * 1.e-6 * (texture_weight*(.37*micro + 5.*ridges)
                                    + (2.7*nose + 3.2*ala)*contrast)
    roughness = rough + active * (.013*ridges + .027*ala)
    return out.clip(0., 255.), height, roughness
