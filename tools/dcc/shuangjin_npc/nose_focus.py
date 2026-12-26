"""Measured nasal folds in each resident's frontal portrait chart."""
import numpy as np
from scipy.ndimage import gaussian_filter

from figure import step


# Left and right naris in the 256-unit portrait frame. Each entry gives
# centre x, centre y, half span and inward slope. The alar wings on these
# residents differ in width and height, even on the same face.
_NARES = (
    ((106.5,140,8.0,.20), (147,140,7.0,.31)),
    ((116,133,6.2,.29), (148,134,6.0,.28)),
    ((106,135,7.6,.35), (154,135,7.1,.43)),
    ((111,133,5.6,.36), (135,134,5.7,.36)),
    ((116,134,6.1,.31), (145,134,6.5,.20)),
    ((105,132,6.5,.31), (150,131,6.2,.54)),
    ((117,142,5.9,.17), (135,141,5.4,.47)),
    ((106,136,7.1,.28), (144,135,6.9,.45)),
    ((103,135,6.7,.34), (136,134,6.6,.45)),
    ((113,134,5.3,.49), (135,133,5.7,.14)),
    ((115,131,5.0,.28), (140,131,6.1,.43)),
    ((116,144,6.4,.17), (141,145,5.4,.41)),
    ((113,139,5.6,.24), (138,139,5.0,.28)),
    ((105,139,6.7,.45), (141,139,7.1,.52)),
    ((116,140,6.2,.38), (141,141,6.5,.18)),
    ((114,131,5.7,.57), (138,131,6.2,.52)),
    ((119,139,6.7,.15), (149,136,6.3,.55)),
    ((112,136,5.3,.14), (134,136,5.8,.69)),
    ((109,136,6.4,.25), (143,136,7.0,.32)),
    ((107,138,7.3,.38), (151,139,7.3,.12)),
    ((111,131,6.8,.25), (138,129,6.9,.23)),
    ((115,138,6.2,.30), (137,139,6.5,.56)),
    ((112,140,5.1,.27), (139,141,6.4,.32)),
    ((102,128,6.6,.23), (151,128,6.9,.39)),
)


# Shallow upturned noses expose less of the lower fold. Keep the tiny
# highlight at the rim while reducing occlusion on the lighter wings.
_OCCLUSION = (
    .91,.83,.78,.69, .77,.85,.71,.76, .76,.78,.71,.71,
    .65,.80,.67,.69, .83,.79,.78,.92, .65,.85,.82,.76,
)


def apply(i, rgb, h, rough):
    """Shape the aperture, curled alar rim and surrounding skin in place."""
    # Confine the normal and pigment changes to two small patches. Work in
    # portrait units for consistent dimensions between bake resolutions.
    size = len(rgb)
    scale = size/256.
    grid = (np.arange(size, dtype='f')+.5)/scale
    rows = np.flatnonzero((grid >= 103.) & (grid < 155.))
    cols = np.flatnonzero((grid >= 72.) & (grid < 181.))
    roi = np.s_[rows[0]:rows[-1]+1, cols[0]:cols[-1]+1]
    x, y = grid[cols][None,:], grid[rows][:,None]
    base = rgb[roi]
    light = base @ np.array([.28,.63,.09], dtype='f')
    clean = gaussian_filter(light, .62*scale)
    roll = gaussian_filter(clean, 2.4*scale)
    surface = gaussian_filter(clean, 5.7*scale)
    shift = np.zeros_like(light)
    depth = np.zeros_like(light)
    gloss = np.zeros_like(light)
    for side, (cx, cy, width, slope) in enumerate(_NARES[i-1]):
        # Let the source shading control the strength across the opening.
        # This also protects the bright skin under shallow or closed rims.
        u = (1.-2*side)*(x-cx)/width
        arc = cy + width*(slope*u+.23*u*u)
        v = (y-arc)/(1.47+.11*width)
        darkness = step(-1.,24.,surface-clean)
        skin = step(20.,58.,clean)
        arch = step(1.2,.34,abs(u-.03))
        lumen = np.exp(-((v+.15)/(.66+.21*arch))**2)
        lumen *= 1.+.12*np.sin(i*.79+u*2.9+side*.31)
        aperture = arch*lumen*(.32+.68*darkness)
        rim = arch*np.exp(-((v+1.37)/.52)**2)
        # Resolve the occluded inner edge of the opening. Modulate the
        # contrast with measured shadow so faint creases stay faint.
        inner = arch*darkness*np.exp(-((v+.79)/.34)**2)
        shift -= 15.*inner
        depth -= 33.*inner
        rim *= .48+.52*step(.08,-.79,u)
        lower = arch*np.exp(-((v-1.)/.67)**2)
        lower *= step(1.,-.2,u)
        # Curl the shading round the alar crease only where a matching
        # valley exists on the original skin. Avoid inventing a dark line.
        wing = np.exp(-((u+.84)/1.32)**2 - ((y-cy+4.)/7.3)**2)
        wing *= step(1.55,0.,v)
        fold = np.clip((clean-roll)*.52+(roll-surface)*.14,-8.,6.)*wing
        weight = step(14.,46.,clean)
        shift += weight*(fold + skin*(rim*10. + lower*8.))
        shift -= aperture*np.minimum(clean*.37,30.)*_OCCLUSION[i-1]
        depth += weight*(rim*35.+lower*31.+fold*1.9)
        depth -= aperture*75.
        gloss += aperture*.061 - skin*(rim*.023+lower*.016)
    # Keep the warmth of the original pigment even inside a deep shadow.
    base *= (1.+shift/np.maximum(light,39.))[...,None]
    np.clip(base,0.,255.,out=base)
    h[roi] += depth*1.e-6
    rough[roi] += gloss
