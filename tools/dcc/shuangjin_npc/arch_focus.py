"""Trace individual brow fibres and the skin fold above each upper lid.

All guides use the same 256-unit nose projection as brows.TRACES. Relief
is in metres, before conversion into the tangent basis of each UV island.
"""
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter

from brow_detail import _strands
from brows import TRACES
from cornea import LANDMARKS, LIDS, contours
from figure import step


# Fraction of silver hairs, density and apparent fold depth. Keep very
# different profiles for the wiry brows of elders and the thin arches of
# younger residents. Values follow the projection of each individual.
_PROFILE = (
    (.04,1.10,.86), (.02,.74,.78), (.54,1.01,.51), (.01,.69,.62),
    (.03,.72,.82), (.03,1.03,.73), (.02,.72,.77), (.73,1.19,.98),
    (.16,.97,.80), (.01,.71,.73), (.04,.97,.55), (.14,.83,.87),
    (.02,.70,.68), (.87,1.21,1.07), (.18,.87,.96), (.02,.87,.58),
    (.31,.91,1.01), (.15,.82,.83), (.96,1.12,1.04), (.02,1.01,.80),
    (.01,.75,.77), (.38,1.08,.86), (.06,.84,.85), (.14,1.04,.81),
)


def _shafts(i, side, x0, y0, scale, shape, arc, profile):
    """Sparse longer guard hairs and small clumps tapering into the tail."""
    silver, density, _ = profile
    start, end, radius, *_ = TRACES[i][side]
    rng = np.random.default_rng(87087 + 2*i + side)
    span = abs(end - start)
    count = round(span * (.28 + .067*radius) * density)
    u = (np.arange(count) + rng.uniform(.03,.95,count))/count * .938
    # Separate some neighbouring roots into pairs that share a broad sweep.
    n = rng.integers(1,4,count)
    def bundle(value):
        return np.repeat(value,n)[:,None]
    count = int(n.sum())
    def vary(lo, hi):
        return rng.uniform(lo,hi,(count,1))
    root = bundle(u) + vary(-.018,.018)
    distance = bundle(rng.uniform(-1.07,1.13,len(u))) + vary(-.17,.17)
    vertical = np.exp(-root * 9.)
    travel = vary(7.,17.)*(1.-.67*vertical)/span
    travel = np.minimum(travel,1.02-root)
    t = np.linspace(0.,1.,int(19*scale))
    u = root + t * travel
    x = start + (end - start)*u
    width = radius * (.77+.26*np.sin(np.pi*root)) * (1.-.43*step(.76,1.,root))
    lift = .44*distance + .89*vertical + vary(-.25,.28)
    # The tails turn away from the orbital rim. Keep tips off the nearby
    # headcloth even when the traced arch itself runs up against the cloth.
    curve = vary(.21,1.1)*t*(1.-t)
    y = arc(u.clip(0.,1.)) + width*(distance-lift*t-curve)
    pale = rng.random((count,1)) < silver
    thickness = vary(.69,1.84)*step(-.005,.17,t)*step(1.,.38,t)
    thickness *= step(1.02,.94,u)
    def field(strength):
        return _strands(x-x0,y-y0,strength,shape,scale,.223)
    return field(thickness * pale), field(thickness * ~pale)


def apply(i, rgb, h, rough, wet):
    """Modify the projection in place after brow_detail.refine."""
    scale = len(h)/256.
    profile = _PROFILE[i-1]
    silver,density,depth = profile
    for side in (0,1):
        start,end,radius,*knots = TRACES[i][side]
        left,top,right,bottom = LANDMARKS[i][side]
        x0 = int((min(start,end,left)-6.)*scale)
        x1 = int((max(start,end,right)+6.)*scale)
        y0 = max(0,int((min(knots)-radius*2.-5.)*scale))
        y1 = int((max(top,bottom)+1.)*scale)
        area = np.s_[y0:y1,x0:x1]
        patch = rgb[area]
        y,x = np.indices(h[area].shape,dtype='f')
        x = (x+x0+.5)/scale
        y = (y+y0+.5)/scale
        t,arch,lid,_,_,_ = contours(i,side,x,y)
        dry = (wet[area] <= 0.) * step(-3.,-4.,lid)
        along = (x-start)/(end-start)
        arc = PchipInterpolator(np.linspace(0.,1.,len(knots)),knots)
        width = radius * (.77+.26*np.sin(np.pi*along)) * (1.-.43*step(.76,1.,along))
        dist = abs(y-arc(along.clip(0.,1.)))
        brow = step(1.47,.66,dist/width)*step(-.02,.08,along)*step(1.03,.89,along)
        light,dark = _shafts(i,side,x0/scale,y0/scale,scale,lid.shape,arc,profile)
        # Two scales of contrast. Emphasize the individual traced tapered
        # hairs without darkening the complete arch or outlining its edges.
        lum = patch @ np.array([.30,.59,.11],dtype='f')
        band = gaussian_filter(lum,.14*scale) - gaussian_filter(lum,.91*scale)
        shafts = light+dark
        ridge = light * (56.-18.*silver) - dark*42.
        color = ridge - .75*gaussian_filter(ridge,1.06*scale)
        color += (1.08+.24*density)*brow*band.clip(-14.,14.)
        # Light from the forehead catches one side of the guard hairs.
        color -= 15.*scale*np.gradient(gaussian_filter(shafts,.17*scale),axis=0)
        # Thin and pale brows need less separation than dark dense ones.
        strength = .69 + .19*step(3.,7.,radius) - .08*silver
        color *= strength * step(-4.,-7.,lid)
        height = 39.e-6*shafts + 15.e-6*gaussian_filter(shafts,1.03*scale)
        gloss = .022*gaussian_filter(shafts,.73*scale)-.034*shafts

        # Sharpen the existing crease at the arc apex, easing out before the
        # lashes and corners. A fine warm transition rolls into the brow pad.
        z = lid + 1. + LIDS[i][1]*arch
        crease = arch * step(.12,.32,t) * step(.88,.68,t) * depth * (1.-brow)
        groove = np.exp(-(z/.61)**2)
        rim = np.exp(-((z+1.1)/.93)**2)
        color += crease * (8.*rim-17.*groove)
        height += crease * (31.e-6*rim-43.e-6*groove)
        gloss += .013*crease*groove
        # Preserve the pigment's hue in very dark brows. Reduce the
        # negative luminance offset where any channel approaches black.
        tone = np.clip(color, -.51*lum, np.maximum(0.,255.-patch.max(axis=2)))*dry
        tint = np.clip((patch+3.)/np.maximum(3.,lum[...,None]+3.), .35, 1.55)
        patch += np.maximum(-np.maximum(patch,0.),
                            np.where(tone[...,None]<0., tone[...,None]*tint, tone[...,None]))
        h[area] += height*dry
        rough[area] += gloss*dry
