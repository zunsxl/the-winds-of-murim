"""Fine edges on the 24 existing eye studies, in the measured lid projection."""
import numpy as np
from scipy.ndimage import gaussian_filter

import brow_detail
import cornea
from figure import step


def _fringe(i, side, x, y, top, bottom, scale):
    """Short staggered hairs between the longer curls in brow_detail."""
    lx, _, rx, _ = cornea.LANDMARKS[i][side]
    rng = np.random.default_rng(40097 + 37*i + side)
    length, absorption = brow_detail._LASHES[i-1]
    direction = 1. if side else -1.
    q = np.linspace(0., 1., max(16, round(6*scale)))
    result = np.zeros_like(top)
    for lower in (False, True):
        count = round((rx-lx)*(.23 if lower else .58))
        s = (np.arange(count) + rng.uniform(.04, .96, count))[:, None]/count
        s = .038 + (.6 if lower else .79)*s
        root = .5*(lx+rx) - direction*(s-.5)*(rx-lx)*.932
        _, _, a, b, _, _ = cornea.contours(i, side, root, 0.)
        span = length*rng.uniform(.48, 1.11, s.shape)*(1.-.48*s)
        drift = 1.08-1.24*s+rng.uniform(-.28, .25, s.shape)
        u = root + direction*span*q*(drift+.26*(1.-q))*(.51 if lower else 1.)
        if lower:
            v = b + 1.10 + .52*span*q*(1.25-.4*q)
        else:
            v = -a - .72 - span*q*(.58+.36*s+.26*q)
        gain = rng.uniform(.55, 1.25, s.shape)*(1.-q)**.7*step(.84, .56, s)
        fibre = brow_detail._strands(u-x[0,0]+.5/scale, v-y[0,0]+.5/scale,
                                     gain, top.shape, scale, .14)
        if lower:
            result += .32*absorption*fibre*step(-.77,-1.48,bottom)
        else:
            result += .92*absorption*fibre*step(-.3,-.97,top)
    return result


def apply(i, rgb, h, rough, wet):
    """Add lid relief in metres, sRGB detail and local tear response in place."""
    scale = len(h)/256.
    for side,(lx,ly,rx,ry) in enumerate(cornea.LANDMARKS[i][:2]):
        x0, x1 = int((lx-9)*scale), int((rx+9)*scale)
        y0, y1 = int((min(ly,ry)-18)*scale), int((max(ly,ry)+14)*scale)
        area = np.s_[y0:y1,x0:x1]
        patch = rgb[area]
        y, x = np.indices(patch.shape[:2], dtype='f')
        x, y = (x+x0+.5)/scale, (y+y0+.5)/scale
        t, _, top, bottom, u, v = cornea.contours(i, side, x, y)
        rim = np.minimum(top, bottom)
        visible = step(.09, 1.12, rim)
        gate = step(0., .18, t)*step(1., .8, t)
        phase = side*2.31 + i*1.64

        # Use the existing iris fibres, limbus and single catchlight. Preserve
        # the pupil and the exact gaze, including the offset on the loom keeper.
        radius = np.hypot(u, v)
        light = patch @ np.array([.27,.65,.08], dtype='f')
        contrast = light - gaussian_filter(light, .66*scale)
        detail = visible*step(.27,.46,radius)*step(1.28,1.05,radius)
        gain = .79*detail*np.tanh(contrast/13.)*13.
        gain += visible*step(51.,115.,light)*step(.57,.32,radius)*22.
        patch += gain[...,None]

        # Thin, intermittent reflections from the lower meniscus and the
        # moist inner corner. Let the material carry most of the highlight.
        drift = .058*np.sin(1.02*x+phase) + .047*np.sin(2.29*x-phase)
        line = bottom + .61 + drift
        glisten = .51 + .22*np.sin(.62*x+phase) + .14*np.cos(1.93*x-phase)
        glisten += .11*np.cos(3.62*x+phase)
        tear = np.exp(-(line/.34)**2)*gate
        duct = np.exp(-((t-.904)/.056)**2-((bottom-.29)/.47)**2)
        water = tear*glisten + .53*duct
        patch += water[...,None]*[39.,38.,35.]
        wet[area] = np.maximum(wet[area], .42*water)
        rough[area] -= .056*tear
        h[area] += 38.e-6*tear + 19.e-6*duct

        # Keep the contact shadows under the lashes and above the tear
        # film. The superior fold belongs to the orbital skin pass.
        upper = np.exp(-((top+.15)/.61)**2)*gate
        lower = np.exp(-((bottom-.09)/.43)**2)*gate
        root = _fringe(i, side, x, y, top, bottom, scale)
        patch -= (patch - [14.,9.,8.]).clip(0.)*(root+.19*upper+.094*lower)[...,None]
        h[area] += (18.*root - 31.*upper - 18.*lower)*1.e-6
        rough[area] += .035*root
        np.clip(patch, 0., 255., out=patch)
