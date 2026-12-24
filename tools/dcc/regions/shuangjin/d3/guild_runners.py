"""Trade emblems woven into the six runners on the customs walk.

The strips run into the room along +Y. Keep the figure at each end
visible past the stool or counter, even from a low view at the opening.
"""

from math import cos, pi, sin

from .matting import _band, _fitted_panel, _seal


def _leaf(m, centre, angle, length, width, tile, z=.49):
    """Tapered silk inlay with the grain along its midrib."""
    c, s = cos(angle), sin(angle)
    rings = []
    for height, scale in ((z, 1), (z+.12, .94)):
        ring = []
        for x, y in ((-.5, 0), (-.22, -.38), (.06, -.5), (.32, -.29),
                     (.5, 0), (.32, .29), (.06, .5), (-.22, .38)):
            u, v = x*length*scale, y*width*scale
            ring.append((centre[0]+u*c-v*s, centre[1]+v*c+u*s, height))
        rings.append(ring)
    m.loft(rings, tile)


def _river(m):
    # Three small ripples at the entry. A larger crest at the collection end.
    _fitted_panel(m, 6, 4, 12, 5, 5)
    for y, side in ((-195, 1), (176, -1)):
        for k in range(3):
            for j in range(4):
                x = -37.5+j*25
                s = (-1)**j*side
                _leaf(m, (x, y+k*15), s*.4, 27.3, 7, (5, 4, 5)[k])
        for s in (-1, 1):
            _band(m, s*47, y+15, .49, 3, 69, .16, 8)


def _coin(m, y, diameter):
    m.spin((0, y, .49), (diameter, diameter, .12), ((1, 0), (.984, 1)), 5, 24)
    bore = diameter*.32
    m.block((0, y, .6), (bore, bore, .08), 4, .24)
    for j in range(4):
        a = j*pi/2
        r = diameter*.344
        _leaf(m, (r*cos(a), y+r*sin(a)), a+pi/2, r*.64, 3.7, 13, .56)


def _currency(m):
    _fitted_panel(m, 4, 7, 13, 5, 5)
    for side in (-1, 1):
        _coin(m, 173*side, 44)
        _coin(m, 225*side, 34)
        _band(m, 0, 202*side, .49, 5, 10, .11, 13)
        for x in (-41, 41):
            _band(m, x, 199*side, .49, 3.6, 91, .12, 5)


def _tea(m):
    _fitted_panel(m, 4, 6, 14, 5, 6)
    for side in (-1, 1):
        for x in (-1, 1):
            _leaf(m, (x*20, side*205), -x*side*.73, 56, 20, 6)
            _leaf(m, (x*15, side*170), -x*side*.97, 39, 13, 5)
            _leaf(m, (x*23, side*245), .07*x, 38, 4.5, 5)
        _band(m, 0, 198*side, .49, 1.8, 56, .14, 8)


def _swatches(m):
    _fitted_panel(m, 7, 4, 13, 5, 5)
    for side in (-1, 1):
        for j, tile in enumerate((5, 4, 6, 8, 13)):
            x = j*22-44
            end = 270-j*7
            m.block((x, side*(end-32), .49), (16, 64, .12), tile, .11)
            _band(m, x, side*(end-9), .6, 14, 3.2, .08, 8 if j == 0 else 5)
        for offset in (125, 131):
            _band(m, 0, offset*side, .49, 122, 2.24, .13, 5)


def _dispatch(m):
    _fitted_panel(m, 4, 5, 7, 6, 3)
    for y in (-75, 75):
        for sign in (-1, 1):
            for j in range(4):
                x = 37-j*5
                _leaf(m, (x*sign, y+19-j*10), .36*sign, x*1.44, 7.9, 5 if j < 3 else 6)
        _leaf(m, (0, y-7), pi/2, 57, 15, 13)
        _leaf(m, (0, y+20), pi/2, 21, 7, 8, .56)


def _office(m):
    _fitted_panel(m, 6, 7, 13, 4, 3, widths=2)
    _seal(m, 52, 10, 7)
    for side in (-1, 1):
        for x in (-1, 1):
            _band(m, 43*x, 118*side, .49, 63, 5.1, .13, 4)
            _band(m, 71.65*x, 96*side, .49, 5.7, 38.8, .13, 4)
            _band(m, 59*x, 79*side, .49, 19.5, 4.8, .13, 4)
        _band(m, 0, -87+8*side, .49, 60, 5.1, .13, 8)


def make(m, number):
    styles = {45: _river, 46: _currency, 47: _tea, 48: _swatches, 49: _dispatch, 50: _office}
    styles[number](m)
