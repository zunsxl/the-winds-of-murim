"""Skin colour and microrelief in the resident's own frontal projection."""
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

from cornea import LANDMARKS
from figure import step


# Existing crease depth and sun exposure, in roster order. Keep the mender's
# and maker's weathering, the dyer's freckles and the runner's scar.
WEAR = (
    (.54, .86), (.19, .62), (.96, .87), (.21, .32),
    (.36, .22), (.65, .91), (.16, .85), (.69, .46),
    (.53, .36), (.14, .15), (.24, .47), (.52, .27),
    (.23, .14), (.97, .64), (.67, .56), (.41, .81),
    (.92, .93), (.71, .47), (.98, .77), (.27, .87),
    (.12, .51), (.59, .27), (.65, .94), (.56, .61),
)


def refine(i, rgb, skin, reference):
    """Return float sRGB (0..255), height in metres and additive roughness.

    Apply before eye and lip painting. All distances except relief are in
    face_sample coordinates, so changing atlas resolution keeps the marks.
    """
    age, sun = WEAR[i - 1]
    size = len(skin)
    coord = (np.arange(size, dtype='f') + .5) * (256. / size)
    x, y = coord[None, :], coord[:, None]
    rng = np.random.default_rng(34819 * i)

    def field(n):
        # Independent pigment and relief fields, each sampled on its own
        # physical grid. Bicubic filtering integrates sub-texel detail.
        knots = rng.standard_normal((n, n), dtype='f')
        return np.asarray(Image.fromarray(knots).resize((size, size), Image.Resampling.BICUBIC))

    def oval(cx, cy, w, h):
        return np.exp(-(((x - cx) / w) ** 2 + ((y - cy) / h) ** 2))

    r, g, b = rgb.transpose(2, 0, 1)
    lum = .27 * r + .64 * g + .09 * b
    # Neutral hair and bright threads sometimes share the source skin mask.
    mask = skin * step(29., 69., lum) * step(4., 34., r - b)
    mask *= step(126., 93., abs(x - 128)) * step(0., 28., y) * step(253., 192., y)
    cheek = np.zeros_like(mask)
    trough = np.zeros_like(mask)
    for side, (lx, ly, rx, ry) in enumerate(LANDMARKS[i][:2]):
        cx, cy = (lx + rx) / 2, (ly + ry) / 2
        outward = 2 * side - 1
        u = (x - cx) * outward
        cheek += oval(cx + outward * 9, cy + 37 - .19 * u, 39, 24)
        trough += oval(cx - outward * 6, cy + 17 - .0038 * u ** 2, 22, 6.8)
        mask *= 1. - step(1.8, .75, ((x - cx) / ((rx - lx) * .59)) ** 2 +
                          ((y - cy) / 11.) ** 2)

    # Remove the broad directional key baked into the two cheek planes.
    # Preserve the original local contrast, especially in shadowed stubble.
    left, right = [np.median(reference[103:132, k:k + 25], axis=(0, 1)).astype('f')
                   for k in (49, 171)]
    balance = np.clip((left - right) * .398, -39., 39.)
    sweep = np.tanh((x - 125.) / 40.) * (.42 + .58 * oval(128, 112, 160, 82))
    result = rgb + (sweep * step(24., 90., lum))[..., None] * balance
    tip = oval(128, 119, 20, 17)
    bridge = oval(128, 86, 14, 45)
    # Bright source highlights have lost much of the adjacent pigment.
    hot = step(153., 222., lum) * (.46 + .54 * step(84., 32., r - b))
    local = gaussian_filter(lum, size * (3.8 / 256.))
    contrast = np.clip(lum - local, -16., 12.) * (.27 - .19 * age)
    result += (contrast - hot * (22. if i == 17 else 11.))[..., None]
    # Roll off desaturated reflections using this resident's cheek chroma.
    skin_tone = .5 * (left + right)
    lost_red = np.maximum(0., skin_tone[0] - skin_tone[1] - (r - g))
    tint = hot * lost_red * (.28 + .4 * cheek)
    result[..., 0] += .47 * tint
    result[..., 1] -= .53 * tint
    result[..., 2] -= .76 * tint + hot * 3.

    flush = field(20)
    mottle = field(79)
    # Cluster pigment across the cheekbones and nose, with sparse sun spots
    # on the temples. Keep the older residents' existing lines legible.
    freckles = step(1.32, 2.4, field(139) + .22 * mottle)
    freckles *= (.18 + .82 * cheek + .37 * tip) * (4. + 17. * sun)
    blood = (.75 * cheek + .83 * tip) * (1. + .26 * flush)
    blood *= step(92., 41., r - g)
    result += blood[..., None] * np.array([2., -4.7, -3.2], 'f')
    result -= (trough * (.52 + age))[..., None] * np.array([5., 7., 3.], 'f')
    result += ((1.13 * mottle + .82 * flush) * (.78 + .63 * age) - freckles)[..., None]
    # Match the body dye correction, including the fish seller's red cast.
    neutral = .096 if i in (5, 7, 8, 13, 17, 18, 19, 21, 23) else .032
    neutral = {6: .25, 24: .073}.get(i, neutral)
    value = .299 * result[..., 0] + .587 * result[..., 1] + .114 * result[..., 2]
    result += neutral * (value[..., None] - result)

    oil = tip + .68 * bridge + .34 * oval(128, 32, 58, 29)
    relief = (.66 + .45 * age) * (.72 + .42 * cheek + .51 * oil)
    grain = field(286)
    pits = step(.58, 2.1, field(588))
    height = relief * (5. * grain - 27. * pits + 6. * mottle)
    roughness = .022 + .021 * age - .079 * oil + .022 * mottle + .047 * pits
    result -= (3.8 * pits * relief)[..., None]
    if i == 7:
        # Warm the exposed planes, keeping the cooler shade of her scarf.
        # Ease into the existing neck tone and leave the lip colour alone.
        exposed = step(24., 74., y) * step(233., 186., y)
        exposed = exposed * (1. - oval(126., 171., 39., 13.))
        tan = (.42 + .58 * exposed) * step(65., 170., lum)
        result -= tan[..., None] * np.array([14., 26., 33.], 'f')
        # Smaller ginger specks between the larger source freckles.
        dust = step(1.28, 2.34, field(190) + .32 * flush)
        dust *= exposed * (cheek + .48 * tip + .33 * bridge)
        result -= dust[..., None] * np.array([24., 29., 22.], 'f')

    colour = rgb + mask[..., None] * (result - rgb)
    if i == 17:
        # A desaturated stripe below the grower's temple misses the usual
        # warm skin gate. Restore cheek chroma only in the shaded strip.
        band = oval(35. + .24 * (y - 142.), 142., 21., 39.)
        band *= step(39., 12., r - b) * step(56., 89., lum) * step(12., 26., x)
        band *= step(88., 109., y) * step(204., 182., y) * step(74., 58., x)
        colour += band[..., None] * np.array([13., -11., -21.], 'f')
    return colour.clip(0., 255.), height * mask * 1.e-6, roughness * mask
