"""Skin response over the residents' existing pigment and relief.

Operate in the upright chart before any eye, lip or hair work. Height
is in metres and roughness is an offset from the material's dry base.
"""
import numpy as np
from scipy.ndimage import gaussian_filter

from complexion import WEAR
from cornea import LANDMARKS
from figure import step
from mouth import LIPS
from skin_detail import ALAR


def apply(i, rgb, h, rough, skin):
    """Define existing folds and pores without adding a second grain pattern."""
    age, sun = WEAR[i-1]
    scale = len(h)/256.
    coord = (np.arange(len(h), dtype='f') + .5)/scale
    x, y = coord[None, :], coord[:, None]

    def oval(cx, cy, rx, ry):
        return ((x-cx)/rx)**2 + ((y-cy)/ry)**2

    def soften(a, width):
        return gaussian_filter(a, width*scale, truncate=3.)

    # Limit the treatment to the exposed brow plane, upper cheeks, and
    # the transition below the orbits. Keep the moustache and hair clear.
    left, ly, right, ry, span = ALAR[i-1]
    cx = .5*(left+right)
    forehead = np.exp(-oval(cx, 28., 59., 25.))
    cheek = np.zeros_like(h)
    lid_base = np.zeros_like(h)
    avoid = np.ones_like(h)
    for side, (lx, top, rx, bottom) in enumerate(LANDMARKS[i][:2]):
        ex, ey = .5*(lx+rx), .5*(top+bottom)
        outer = (x-ex)*(2*side-1)
        cheek += np.exp(-oval(ex, ey+42.-.18*outer, 36., 34.))
        lid_base += np.exp(-oval(ex, ey+19.-.006*outer**2, 33., 11.))
        avoid *= step(.94, 1.55, oval(ex, ey-8., .5*(rx-lx)+9., 20.))
        avoid *= step(.86, 1.67, oval(ex, ey-30., 38., 12.))
    avoid *= step(.68, 1.41, oval(cx, .5*(ly+ry)-4., span+3., 20.))
    a, b, seam = LIPS[i][:3]
    avoid *= step(.88, 1.58, oval(.5*(a+b), np.mean(seam), .5*(b-a)+9., 26.))
    if i in (1, 3, 6, 8, 9, 14, 16, 19, 22, 24):
        avoid *= step(160., 133., y)
    r, g, b = rgb.transpose(2, 0, 1)
    luma = .27*r + .64*g + .09*b
    gate = step(.15, .89, skin)*step(48., 94., luma)*step(10., 32., r-b)
    mask = avoid*step(.988, .56, oval(cx, 110., 105., 121.))
    mask *= gate*soften(gate, 1.1)
    zone = mask*np.minimum(1., .12 + cheek + forehead + .62*lid_base)

    # Preserve pigment through the high points of the cheek. Derive the
    # troughs from this resident's existing shading at two physical widths.
    # A bounded shoulder keeps broad baked highlights out of the relief.
    fine = soften(luma, .59)
    medium = soften(luma, 2.02)
    broad = soften(luma, 5.4)
    fold = 9.*np.tanh((fine-medium)/9.)
    plane = 12.*np.tanh((medium-broad)/12.)
    slope = (.42+.31*age)*fold + (.21+.15*age)*plane
    crease = step(1.5, 9., -(fold+.56*plane))
    wear = (.19+.81*age)*(.59+.39*forehead+.65*lid_base)

    # Keep the pore centres already present in the physical height field.
    # The narrow depression and low rolled rim have different oil response.
    micro = (h-soften(h, 1.06))*1.e6
    pores = step(5., 21., -micro)
    collar = soften(pores, .51)
    pit = soften(pores, .20)
    groups = soften(pores, 1.95)
    roll = collar - groups
    variation = 1.98*pit - .92*collar - .74*groups
    # The outer cheeks and the soft skin beneath the eye have less visible
    # pores than the planes alongside the bridge.
    medial = step(86., 20., abs(x-cx))
    density = (.74+.25*age+.10*sun)*(.57+.43*medial+.22*forehead)
    density *= 1.-.55*lid_base
    relief = density*(7.*roll-12.*variation)
    h += zone*1.e-6*(relief+wear*(4.35*fold+3.1*plane-9.*crease**2))

    # A softer sheen across the raised planes breaks up the diffuse
    # highlight. Dry creases and individual pits stay relatively matte.
    sheen = (.034*forehead+.041*cheek)*(1.-.30*age)
    rough += zone*(density*(.049*variation-.028*roll) + .037*wear*crease-sheen)
    pigment = density*(2.3*roll-5.4*variation)
    colour = zone*(slope+pigment-2.9*wear*crease**2)
    rgb += colour[..., None]*np.array([.94, 1., .93], dtype='f')
    np.clip(rgb, 0., 255., out=rgb)
