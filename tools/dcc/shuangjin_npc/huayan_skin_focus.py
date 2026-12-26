"""Finish the brows and skin on Hua Yan's upright 1024 px face chart."""
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter


def _fade(a, b, x):
    t = np.clip((x-a)/(b-a), 0., 1.)
    return t*t*(3.-2.*t)


def _relief(n, height, area):
    # The face island is turned a quarter turn on the body sheet.
    gy, gx = np.gradient(gaussian_filter(height, .58))
    v = n[area] / 127.5 - 1.
    v[:, 0] += gy[area]
    v[:, 1] += gx[area]
    v /= np.maximum(1.e-6, np.linalg.norm(v, axis=-1, keepdims=True))
    n[area] = (v+1.)*127.5


def _arch(d, n, orm, sign):
    # Both arches run from the bridge to the temples in chart space.
    # The inner hairs stand up, then the longer bodies follow the arch.
    if sign < 0:
        roots = [438, 410, 369, 322, 273, 232, 197, 170]
        row = [126, 121, 109, 94, 85, 81, 86, 94]
        width = [5, 15, 18, 20, 20, 16, 10, 4]
    else:
        roots = [594, 622, 668, 711, 748, 782, 816, 859]
        row = [126, 124, 112, 98, 91, 88, 93, 99]
        width = [4, 14, 18, 19, 17, 15, 11, 6]
    u = (np.asarray(roots)-roots[0])*sign
    reach = u[-1]
    curve = PchipInterpolator(u, row)
    envelope = PchipInterpolator(u, width)
    y, x = np.indices(d.shape[:2], dtype='f')
    x += min(roots)
    y += 46.
    s = sign*(x-roots[0])
    mid = curve(s).astype('f')
    half = envelope(s).astype('f')
    band = _fade(0., 17., s)*_fade(reach, reach-23., s)
    band *= _fade(145., 132., y)*_fade(48., 62., y)
    ink = np.zeros_like(x)
    sheen = np.zeros_like(x)
    rng = np.random.default_rng(92713 + sign)
    for i in range(116):
        base = (i+rng.random()) * (reach-18.) / 116.
        upright = _fade(72., 0., base)
        lean = rng.uniform(-.8, 1.06)
        length = rng.uniform(21., 47.) * (1.-.65*upright)
        rise = 17.*upright + 10.*lean + rng.uniform(-4., 4.)
        bend = rng.uniform(1.5, 6.5)
        weight = rng.uniform(.41, 1.)
        # Tails approaching the outer corner curl back down.
        u0 = s[0] - base
        active = (u0 >= 0.) & (u0 < length)
        t = u0[active] / length
        roll = np.sin(np.pi*t)
        dy = y[:,active] - mid[:,active] - lean*half[:,active]
        dy += rise*t + bend*roll - upright*6.
        span = (.54+.55*roll-.26*t)*rng.uniform(.83, 1.22)
        amount = weight*_fade(0., .2, t)*(1.-t**2)
        ink[:,active] += amount*np.exp(-.5*(dy/span)**2)
        sheen[:,active] += amount*np.exp(-.5*((dy+1.32)/span)**2)
    ink = (1.-np.exp(-ink))*band
    sheen = (1.-np.exp(-sheen))*band
    # Lift the diffuse base between hairs, preserving the overall shade
    # of the original warm pigment and some variation in translucency.
    shadow = gaussian_filter(ink, (2.5, 3.6))
    change = 31.*(shadow-ink)+12.*(sheen-ink)
    d += (change*band)[..., None]*[1., .86, .78]
    orm[..., 1] += (11.*ink - 16.*sheen)*band
    _relief(n, .18*ink + .09*shadow, band>0.)


def _skin(d, n, orm):
    y, x = np.indices(d.shape[:2], dtype='f')
    y += 333.
    x += 144.
    side = abs(x-514.)
    # Exclude both the philtrum and the entire vermilion border.
    cheek = _fade(96., 147., side)*_fade(352., 289., side)
    cheek *= _fade(338., 380., y)*_fade(646., 515., y)
    cheek *= 1. - _fade(200., 144., side)*_fade(434., 556., y)
    jaw = _fade(711., 747., y)*_fade(819., 780., y)*_fade(164., 112., side)
    skin = (cheek+.55*jaw)*_fade(127., 182., d[...,0])
    # Reuse the locations of the pores and mottling already present.
    # Preserve local colour while defining each pore and its raised rim.
    value = d[...,0]*.30 + d[...,1]*.59 + d[...,2]*.11
    core = gaussian_filter(value, .62)
    local = gaussian_filter(value, 1.92)
    region = gaussian_filter(value, 6.5)
    pore = _fade(1.25, 6.9, local-core)
    ridge = gaussian_filter(pore, 1.65)-pore
    texture = np.clip((local-region)*.48, -3., 3.)
    contrast = 6.8*ridge + texture
    d += (skin*contrast)[..., None]
    orm[...,1] += skin*(6.*pore - 2.1*texture)
    _relief(n, skin*(.106*ridge+.029*texture), skin>0.)


def apply(maps):
    """In-place RGB float maps, after the source makeup pigment is set."""
    d, n, orm = (maps[k] for k in ('D', 'N', 'ORM'))
    for sign, a, b in ((-1, 170, 439), (1, 594, 860)):
        box = np.s_[46:146, a:b]
        _arch(d[box], n[box], orm[box], sign)
    box = np.s_[333:825, 144:878]
    _skin(d[box], n[box], orm[box])
