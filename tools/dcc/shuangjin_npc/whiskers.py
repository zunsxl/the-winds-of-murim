"""Directional hair detail confined to traced regions in the nose projection."""
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter

# Upper and lower edges in 256-unit face_sample coordinates. Preserve the
# negative space around nostrils and the separate planes of lips and chin.
MOUSTACHE = {
    6: [(64,151),(81,142),(98,140),(128,148),(149,140),(169,141),(189,150),
        (189,163),(180,168),(155,162),(127,162),(94,162),(70,160),(64,165)],
    8: [(61,165),(75,155),(95,144),(110,143),(124,148),(143,144),(163,148),
        (190,163),(198,177),(192,182),(168,170),(131,168),(76,170),(59,179)],
    9: [(69,166),(88,153),(103,142),(119,145),(130,144),(155,156),(165,168),
        (168,187),(151,164),(134,159),(94,159),(69,176)],
    14: [(43,194),(65,160),(83,148),(102,143),(122,149),(145,145),(169,152),
         (196,170),(180,211),(179,184),(161,167),(132,165),(80,167),(66,195)],
    19: [(51,202),(67,175),(90,147),(103,144),(123,146),(148,144),(177,165),
         (194,204),(170,181),(150,170),(88,170),(63,205)],
    22: [(75,189),(76,175),(90,163),(113,146),(129,151),(137,146),(167,167),
         (175,177),(174,206),(160,203),(159,179),(146,170),(99,170),(88,184),
         (88,210),(76,210)],
    24: [(59,174),(76,148),(98,136),(123,141),(145,135),(175,151),(190,173),
         (183,181),(155,160),(137,154),(98,155),(74,167),(59,189)],
}

# Separate polygons where the cheek and chin are divided by bare skin.
BEARD = {
    3: [[(101,219),(115,199),(130,196),(152,203),(170,211),(165,238),(153,253),(110,253)],
        [(57,167),(72,180),(92,207),(99,246),(81,230)],
        [(163,228),(177,198),(188,192),(204,173),(181,238),(165,244)]],
    6: [[(110,184),(142,183),(135,196),(157,222),(139,236),(117,238),(120,203)]],
    8: [[(51,226),(100,229),(123,220),(170,228),(191,226),(177,253),(70,253)]],
    9: [[(95,205),(110,193),(114,182),(120,183),(123,194),(148,205),(139,253),(103,253)]],
    14: [[(78,218),(96,205),(123,196),(156,211),(158,253),(84,253)]],
    16: [[(118,195),(141,191),(144,196),(132,201),(120,201)]],
    19: [[(82,253),(96,230),(114,212),(122,193),(131,209),(159,237),(166,253)]],
    22: [[(76,205),(102,211),(126,203),(154,211),(174,202),(167,241),(155,253),(84,253)]],
    24: [[(68,204),(94,210),(114,188),(133,189),(145,204),(177,206),(162,251),(98,253)]],
}


def _mask(polygons, scale, shape):
    image = Image.new('L', shape[::-1])
    for poly in polygons:
        ImageDraw.Draw(image).polygon([(x*scale, (y-128)*scale) for x, y in poly], 1)
    return gaussian_filter(np.asarray(image, dtype='f'), 1.3*scale)


def _stubble(x, y):
    # Sparse follicles at the corners, denser on the chin, fading into
    # the porter's existing shadow. Leave the crease under the lip clear.
    dx = abs(x - 129)
    chin = np.exp(-((dx / 38)**4 + ((y-224) / 14)**4))
    jaw = np.exp(-(((dx + .78*(y-198) - 53) / 15)**2 + ((y-199) / 22)**4))
    lip = np.exp(-((dx / 44)**4 + ((y-159) / 6)**4))
    return np.maximum.reduce((chin, .45*jaw, .57*lip))


def refine(i, rgb, reference):
    """Introduce tapered fibres while retaining each beard's original colour."""
    if i != 1 and i not in BEARD:
        return rgb
    out = rgb.copy()
    patch = out[len(out)//2:]
    scale = len(out) / 256
    rng = np.random.default_rng(88421 + i)
    shape = patch.shape[:2]
    yy, xx = np.indices(shape, dtype='f') / scale
    yy += 128
    regions = {}
    if i == 1:
        regions['stubble'] = _stubble(xx, yy)
    else:
        regions['chin'] = _mask(BEARD[i], scale, shape)
        if i in MOUSTACHE:
            regions['lip'] = _mask([MOUSTACHE[i]], scale, shape)
    for kind, mask in regions.items():
        short = kind == 'stubble' or i == 16
        count = int(mask.sum() / scale**2 * (.28 if short else .17))
        picks = rng.choice(mask.size, count, p=(mask / mask.sum()).ravel())
        x = xx.ravel()[picks, None]
        y = yy.ravel()[picks, None]
        dx = x - {9: 115, 14: 122, 19: 122, 24: 122}.get(i, 128)
        if kind == 'lip':
            angle = np.tanh(dx / 22) * (1.18 - .94*np.clip((y-156)/28, 0, 1))
        else:
            angle = -.004 * dx
        # Coherent local curls and independent strand splay.
        angle += .11*np.sin(.23*x + .059*y) + rng.normal(0, .24 if short else .13, x.shape)
        reach = rng.uniform(.8, 2.1, x.shape) if short else rng.uniform(6, 17, x.shape)
        t = np.linspace(0, 1, int(scale * (3 if short else 21)))
        bend = rng.normal(0, .34, x.shape) * t * (1-t)
        along = t - .45
        u = (x + reach * (along*np.sin(angle) + bend*np.cos(angle))) * scale
        v = (y - 128 + reach * (along*np.cos(angle) - bend*np.sin(angle))) * scale
        ink = np.zeros(shape, dtype='f')
        pigment = rng.uniform(.32, 1., x.shape) * np.sin(np.pi*t)**.55
        for a in (0, 1):
            for b in (0, 1):
                ix, iy = u.astype(int)+a, v.astype(int)+b
                weight = pigment * (1-abs(u-ix)) * (1-abs(v-iy))
                np.add.at(ink, (iy.clip(0, shape[0]-1), ix.clip(0, shape[1]-1)), weight)
        hairs = np.tanh(gaussian_filter(ink * (.64*scale), .205*scale))
        if kind == 'stubble':
            variation = -13*hairs - 1.5
        else:
            variation = hairs - gaussian_filter(hairs, 1.25*scale)
            variation *= 17 if i in (3, 8, 14, 19) else 13
        patch += (variation * mask)[..., None]
    return out.clip(0, 255)
