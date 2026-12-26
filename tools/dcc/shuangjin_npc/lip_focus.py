"""Resolve the lip contact and skin transition in the 256-unit face projection."""
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter1d, map_coordinates

from complexion import WEAR
from figure import step
from mouth import LIPS, contact
from mouth_detail import BORDER
from whiskers import MOUSTACHE


def _ridge_field(i, x, d, span, side):
    """Broken radial grooves follow the two rolls in opposite directions."""
    rng = np.random.default_rng(896143 + 73*i)
    seed = rng.standard_normal((3, 56, 192), dtype='f')

    def sample(k, u, v):
        return map_coordinates(seed[k], (v, u), order=3, mode='reflect')

    curl = sample(0, x*.32, d*.22+20.)
    along = x - side*.28*abs(d) + .24*curl
    f = sample(1, along*.96, d*.27+20.)
    small = sample(2, along*1.86, d*.46+20.)
    split = step(.10, 1.8, f + .34*small)
    shadow = split*(.65 + .35*span)
    return shadow, small


def apply(i, rgb, h, rough):
    """Reprofile local albedo and add matched relief in metres and roughness."""
    left, right, levels, _, bottom, pressure = LIPS[i]
    scale = len(rgb)/256.
    bounds = np.s_[int((min(levels)-21)*scale):int((max(levels)+28)*scale),
                   int((left-8)*scale):int((right+8)*scale)]
    patch = rgb[bounds]
    rows, cols = np.indices(patch.shape[:2], dtype='f')
    x = (cols+bounds[1].start+.5)/scale
    y = (rows+bounds[0].start+.5)/scale
    t = (x-left)/(right-left)
    side = t*2.-1.
    radius = abs(side)
    age = WEAR[i-1][0]
    line = contact(levels, t[0]).astype('f')[None, :]
    d = y-line
    # Locate the existing dark seam locally. The landmarks constrain the
    # search so a moustache, beauty mark or tooth cannot become the contact.
    dark = np.exp(-patch[...,1]/10. - .5*(d/1.03)**2)
    shift = (d*dark).sum(0) / np.maximum(dark.sum(0),1.e-14)
    d -= gaussian_filter1d(shift.clip(-.62,.62), .57*scale)
    visible = step(1.035,.90,radius)
    gap = 7.2*step(.67,.32,abs(2*t-1.18)) if i == 17 else 0.
    depth = d-gap
    taper = step(1.02,.22,radius)
    lower = bottom*(.12+.88*taper)
    lower += taper*(gaussian_filter1d(line,6.8*scale,axis=1)-line)
    masked = i in MOUSTACHE
    if masked:
        visible *= step(.92,.72,radius)*step(-.48,.86,d)
        upper = np.zeros_like(d)
    else:
        # The border and the seam have different landmark counts.
        profile = (.6, *BORDER[i], .6)
        curve = PchipInterpolator(np.linspace(0.,1.,len(profile)),profile)
        upper = curve(t[0].clip(0.,1.)).astype('f')[None,:]
    roll = d+upper
    rim = depth-lower
    sides = step(.47,.89,radius)
    middle = step(.85,.19,radius)
    up = step(-.75,1.35,roll)*step(.02,-.63,d)*visible
    low = step(-.70,2.55,-rim)*step(.04,1.14,depth)*visible
    if masked:
        up *= 0.
    lip = up+low

    # Narrow each baked colour transition by redistributing existing
    # pigment on either side. Vary the pressure along the contact.
    under = step(-1.4,1.4,d)
    distance = d-gap*under
    lip_width = 1.45-.40*sides+.19*np.cos(side*9.)
    dy = .59*distance*np.exp(-(distance/lip_width)**2)
    dy += .44*rim*np.exp(-(rim/2.3)**2)*step(3.,8.,lower)
    if not masked:
        dy += .74*roll*np.exp(-(roll/1.94)**2)*step(1.7,4.,upper)
    else:
        dy *= .67
    if i == 17:
        dy *= 1.-step(.1,1.1,d)*step(-.2,1.1,-depth)
    at = rows+scale*dy
    for channel in patch.transpose(2,0,1):
        sample = map_coordinates(channel,(at,cols),order=1,mode='nearest')
        channel += (sample-channel)*visible

    # Resolve corners and the upper third of the philtrum-facing rim.
    # Keep the chin shadow broad, taper the two columns out below the nose.
    peaks = np.exp(-((radius-.22)/.107)**2)
    margin = visible*step(1.2,4.2,upper)
    skin = np.exp(-((roll+.52)/.69)**2)*margin
    philtrum = (peaks-.52*np.exp(-(radius/.13)**2))*margin
    philtrum *= step(-10.,-4.,roll)*step(.14,-1.7,roll)
    corner = np.exp(-((radius-.943)/.065)**2 - (d/1.38)**2)
    if masked:
        corner *= 0.
    seam = visible*np.exp(-(d/(.41+.17*peaks+.095*sides))**2)
    split, grain = _ridge_field(i,x,np.where(d<0,d,depth),middle,side)
    shade = step(14.,81.,patch[...,1])
    cut = (.08+.19*pressure)*seam*(1.-.27*split) + .11*corner
    patch -= np.maximum(0.,patch-[27.,11.,10.])*cut[...,None]
    patch += (skin*(5.4+4.*peaks) + 4.6*philtrum)[...,None]
    patch -= (up*np.exp(-((roll-.53)/1.07)**2)*shade)[...,None]*[3.,5.,4.]
    # Fine furrows and a discontinuous return on the fuller bottom roll.
    turn = low*middle*np.exp(-((depth-.38*lower)/1.42)**2)*(1.-split)
    grain *= lip
    pigment = lip*(2.9-(10.+3.*age)*split)+1.41*grain+5.3*turn
    patch += (pigment*shade)[...,None]
    np.clip(patch,0.,255.,out=patch)
    relief = 42.*skin+78.*philtrum-53.*seam-77.*corner
    relief += 29.*turn-(21.+9.*age)*split*lip+3.3*grain
    h[bounds] += relief*1.e-6
    rough[bounds] += .027*seam+.046*lip*split-.023*turn+.006*grain
