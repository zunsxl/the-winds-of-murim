"""Fine brow fibres and tapered lashes on the residents' existing face charts.

Work in the same 256-unit nose projection as brows and cornea. Changes to
the height field are in metres and are baked through the existing tangents.
"""
import numpy as np
from scipy.ndimage import gaussian_filter
from scipy.interpolate import PchipInterpolator

from brows import TRACES
from cornea import LANDMARKS, contours
from figure import step


# Partial remnants of outer corners from the original lower-resolution eyes.
# Centres and radii traced in the nose projection, clear of the new apertures.
_REMNANTS = {
    12: (49., 84.4, 6.2, 5.6),
    16: (60., 60.6, 3.7, 4.6),
    21: (202., 64.3, 7.1, 7.4),
}



# Apparent length in projected units, and absorption at the roots. Nearly
# closed and deep-set eyes reveal less of the curl than the open ones.
_LASHES = (
    (3.3,.41), (3.7,.43), (3.1,.35), (4.9,.58),
    (4.1,.46), (3.1,.41), (4.8,.51), (3.2,.38),
    (3.6,.41), (5.1,.56), (3.2,.34), (4.4,.48),
    (4.7,.54), (3.4,.35), (3.9,.45), (3.3,.39),
    (3.9,.41), (4.1,.42), (3.1,.32), (3.5,.41),
    (4.9,.51), (3.6,.42), (3.9,.43), (3.2,.34),
)


def _clean(i, rgb, scale, wet):
    cx, cy, rx, ry = _REMNANTS[i]
    x0, y0 = int((cx-2*rx)*scale), int((cy-2*ry)*scale)
    area = np.s_[y0:int((cy+2*ry)*scale), x0:int((cx+2*rx)*scale)]
    crop = rgb[area]
    y, x = np.indices(crop.shape[:2], dtype='f')
    x = ((x+x0+.5)/scale-cx)/rx
    y = ((y+y0+.5)/scale-cy)/ry
    radius = np.hypot(x, y)
    # Continue the temple's existing lighting gradient through the old
    # corner. Restrict the fit to the immediate skin above and below it.
    fit = (radius > 1.) & (radius < 1.43) & (np.abs(y) > .62)
    terms = np.stack((np.ones_like(x), x, y, x*y), axis=2)
    plane = np.linalg.lstsq(terms[fit], crop[fit], rcond=None)[0]
    amount = step(1.18, .50, radius) * (wet[area] <= 0.)
    crop += (terms @ plane - crop)*amount[...,None]


def _strands(x, y, strength, shape, scale, sigma):
    """Antialias the fibres with their sampled arc length as opacity weight."""
    x = x*scale-.5
    y = y*scale-.5
    weight = strength * np.hypot(np.gradient(x,axis=1), np.gradient(y,axis=1))
    field = np.zeros(shape, dtype='f')
    inside = (x>=0.) & (x<shape[1]-1) & (y>=0.) & (y<shape[0]-1)
    x,y,weight = x[inside], y[inside], weight[inside]
    for u in (0,1):
        for v in (0,1):
            col = np.floor(x).astype(int)+u
            row = np.floor(y).astype(int)+v
            ink = weight * (1-np.abs(x-col)) * (1-np.abs(y-row))
            np.add.at(field,(row,col),ink)
    field = gaussian_filter(field, sigma*scale)
    return -np.expm1(-field*(2.5*sigma*scale))


def _brow(i, side, patch, h, rough, x0, y0, scale):
    start,end,radius,*arc = TRACES[i][side]
    rng = np.random.default_rng(840019+2*i+side)
    span = abs(start-end)
    arc = PchipInterpolator(np.linspace(0.,1.,len(arc)),arc)
    n = round(span*(.65+.18*radius))
    root = rng.uniform(.002,.96,(n,1))
    upright = np.exp(-8.*root)
    # Finer hairs emerge from both edges. Gradually flatten the rising
    # medial hairs into the swept outer tail of the existing brow.
    across = rng.uniform(-1.16,1.16,(n,1))
    width = radius*(.71+.29*np.sin(np.pi*root))
    reach = rng.uniform(5.,14.,(n,1))*(1.-.66*upright)
    t = np.linspace(0.,1.,int(18*scale))
    u = root + t*reach/span
    x = start+(end-start)*u
    bend = rng.uniform(.1,.6,(n,1))*t*(1-t)
    rise = .52*across + .84*upright + rng.normal(.04,.19,(n,1))
    y = arc(u.clip(0.,1.)) + width*(across - rise*t - bend)
    # Trim the fibres where the tail meets a scarf or the edge of a cap.
    strength = rng.uniform(.55,1.6,(n,1))*np.sin(np.pi*t)**.68*step(1.026,.94,u)
    fibres = _strands(x-x0,y-y0,strength,h.shape,scale,.185)
    yp,xp = np.indices(h.shape,dtype='f')
    _,_,top,_,_,_ = contours(i,side,x0+(xp+.5)/scale,y0+(yp+.5)/scale)
    fibres *= step(-1.75,-5.,top)
    soft = gaussian_filter(fibres,1.15*scale)
    ridge = fibres - soft
    # Retain each resident's brow colour, including the pale and mixed
    # grey brows. Recover the local tonal range without a solid dark outline.
    pale = i in (8,14,19)
    gain = 32. if pale else -28.*np.clip(patch[...,0]/95.,.42,1.)
    if i == 8:
        # This chart carries a strong baked highlight on the right arch.
        # Deepen the spaces between silver tips only in the dense fibres.
        density = np.minimum(3.*soft,1.)
        # Hairs that leave the brow are dark, or they would outline it.
        gain = (-22.+(72. if side else 64.)*step(.35,.9,density))[...,None]
        ridge = ridge[...,None]
        patch -= density[...,None]*([22.,19.,17.] if side else [5.,4.,4.])
        rough += .032*density
        h += fibres*9.e-6
    patch += gain*ridge if i == 8 else (gain*ridge)[...,None]
    h += fibres*42.e-6
    rough += .029*soft - .018*(fibres-soft)


def _lashes(i, side, lower, patch, height, rough, x0, y0, scale):
    lx,_,rx,_ = LANDMARKS[i][side]
    rng = np.random.default_rng(92171+4*i+2*side+int(lower))
    # Space irregular pairs along the authored lid. The lower fringe is
    # short and sparse and stops well short of the inner tear duct.
    count = round((rx-lx)*(.17 if lower else .52))
    groups = rng.integers(1,4,count) if not lower else np.ones(count,int)
    along = (.01+(np.arange(count)+rng.uniform(.1,.85,count))/count*(.61 if lower else .84))
    f = np.repeat(along,groups)[:,None]
    f += rng.uniform(-.01,.01,f.shape)
    outward = 1. if side else -1.
    # Invert the lateral parameter from contours so these follow future
    # changes to the aperture width as well as the current traced corners.
    ends = contours(i,side,np.array([lx,rx]),0.)[0]
    x = lx + (rx-lx)*(f-ends[0])/(ends[1]-ends[0])
    _,_,top,bottom,_,_ = contours(i,side,x,np.zeros_like(x))
    y = bottom+.79 if lower else -top-.37
    # Shorter, finer lashes towards the nose. The apparent length is
    # foreshortened as the hairs curl forward towards the viewer.
    reach = rng.uniform(.51,1.32,f.shape)*(1.-.58*f)
    extent, absorption = _LASHES[i-1]
    reach *= extent*(.51 if lower else 1.)*(.63+.37*step(0.,.14,f))
    tilt = .92-1.06*f+rng.normal(0.,.17,f.shape)
    t = np.linspace(0.,1.,int(9*scale))
    x = x + outward*reach*t*(tilt+.21*(1.-t))
    y = y + (1. if lower else -1.)*reach*t*(.48+.75*f+.22*t)
    strength = rng.uniform(.37,1.69,f.shape)*(1.-t)**.75*step(.86,.63,f)
    ink = _strands(x-x0,y-y0,strength,height.shape,scale,.18 if lower else .205)
    # Keep painted hairs outside the eyeball even on strongly angled lids.
    yp,xp = np.indices(height.shape,dtype='f')
    _,_,top,bottom,_,_ = contours(i,side,x0+(xp+.5)/scale,y0+(yp+.5)/scale)
    ink *= step(-.18,-1.1,bottom if lower else top)
    attenuation = absorption*(.31 if lower else 1.)
    patch -= (patch-[15.,10.,9.]).clip(0.)*(attenuation*ink[...,None])
    height += ink*(9.e-6 if lower else 27.e-6)
    rough += .024*ink


def refine(i, rgb, h, rough, wet):
    """Apply after the lid and cornea passes, before tangent generation."""
    scale = len(h)/256.
    rgb,h,rough = rgb.copy(),h.copy(),rough.copy()
    if i in _REMNANTS:
        _clean(i,rgb,scale,wet)
    for side in (0,1):
        start,end,radius,*arc = TRACES[i][side]
        left,top,right,bottom = LANDMARKS[i][side]
        x0 = int((min(start,end,left)-11)*scale)
        x1 = int((max(start,end,right)+11)*scale)
        y0 = max(0,int((min(arc)-radius-10)*scale))
        y1 = int((max(top,bottom)+20)*scale)
        region = np.s_[y0:y1,x0:x1]
        colour = rgb[region].copy()
        dh = np.zeros_like(h[region])
        dr = np.zeros_like(dh)
        args = colour,dh,dr,x0/scale,y0/scale,scale
        _brow(i,side,*args)
        _lashes(i,side,False,*args)
        _lashes(i,side,True,*args)
        dry = wet[region] <= 0.
        rgb[region][dry] = colour[dry].clip(0.,255.)
        h[region] += dh*dry
        rough[region] += dr*dry
    return rgb,h,rough
