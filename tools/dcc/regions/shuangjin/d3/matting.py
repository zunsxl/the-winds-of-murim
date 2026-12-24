"""Thin bound floor coverings for working rooms, on the ART-030 contact plane."""
from math import ceil

from build_shuangjin_details import region


def _band(m, x, y, z, w, d, h, tile):
    """Run the woven edge along its long axis. Crop the atlas to one band."""
    vertical = d > w
    length = max(w, d)
    pieces = ceil(length/73)
    step = length/pieces
    u0, v0, u1, v1 = region(tile)
    pad = 18/2048
    u0, u1 = u0+pad, u1-pad
    across = min(.11, .125*min(w, d)/step)
    vc = 1-(v0+v1)*.5
    for j in range(pieces):
        off = (j+.5)*step-length/2
        cx, cy = (x, y+off) if vertical else (x+off, y)
        dw, dd = (w, step) if vertical else (step, d)
        m.block((cx, cy, z), (dw, dd, h), tile, .09)
        _, _, start, stop = m.parts[-1]
        for i in range(start, stop):
            positions = [m.verts[k] for k in m.faces[i]]
            # Only the horizontal cloth. Preserve the normal builder
            # projection and padding around the end grain and bevels.
            if len({p[2] for p in positions}) == 1:
                uv = []
                for px, py, _ in positions:
                    a, b = (px-cx)/dw, (py-cy)/dd
                    if vertical:
                        a, b = b, -a
                    uv.append((u0+(a+.5)*(u1-u0), vc+2*b*across))
                m.face_uvs[i] = uv


def _fitted_panel(m, centre, border, accent, seam, strips, widths=1):
    """Layers meet at their cut edges and stay under a centimetre overall."""
    w, d, _ = m.size
    m.block((0, 0, 0), (w, d, .32), border, .18)
    width = w-18
    depth = d-22
    for j in range(strips):
        y = depth*((j+.5)/strips-.5)
        for k in range(widths):
            x = width*((k+.5)/widths-.5)
            m.block((x, y, .3), (width/widths, depth/strips, .21), centre, .08)
    for side in (-1, 1):
        _band(m, side*(w/2-4.51), 0, .29, 8.96, d-.34, .3, border)
        _band(m, side*(w/2-8.3), 0, .58, 1.12, d-1.4, .115, seam)
        _band(m, 0, side*(d/2-5.53), .29, width, 10.96, .3, accent)
        _band(m, 0, side*(d/2-2.3), .58, width, 2.12, .115, seam)
        _band(m, 0, side*(d/2-14.45), .49, width, 3.83, .115, border)


def _seal(m, y, scale, tile):
    """Enlarge the little two-bank impression on the guild seal tray."""
    for side in (-1, 1):
        for x, dy, w, d in ((2.26, 0, .47, 4.98), (0, 2.26, 4.03, .47),
                            (1.17, .36, .42, 2.7), (.76, -.79, .86, .45)):
            m.block((side*x*scale, y+side*dy*scale, .5), (w*scale, d*scale, .13), tile, .08)
    m.block((0, y, .5), (.4*scale, 3.57*scale, .13), tile, .08)


def make(m, number):
    if number == 33:
        # Indigo dispatch walk. Its mark is at the signing end, a second
        # pair of bars marks the place to wait for a returned packet.
        _fitted_panel(m, 4, 13, 12, 5, 4)
        _seal(m, -104, 8.7, 6)
        for y in (126, 133):
            _band(m, 0, y, .49, 174, 2.96, .126, 6)
    elif number == 34:
        # Sage sample cloth with a red stitched return and a darker field.
        _fitted_panel(m, 6, 4, 14, 7, 2)
        for y in (-72, 72):
            m.block((0, y, .49), (116, 57.54, .12), 10, .08)
            for side in (-1, 1):
                m.block((side*59.37, y, .49), (2.71, 57.53, .12), 5, .08)
    elif number == 35:
        # The annex has reed panels. The dark transverse stitches sit at
        # the seams so the mat can fold up along the boards.
        _fitted_panel(m, 9, 10, 7, 5, 5, widths=4)
        w, d, _ = m.size
        for j in range(1, 5):
            _band(m, 0, (d-22)*(j/5-.5), .49, w-18, 1.9, .105, 10)
    elif number == 36:
        # Crosswise twill at the dyeing end of the printing table. A narrow
        # pairing in plain linen repeats the tally on the clerk's slips.
        _fitted_panel(m, 6, 4, 8, 5, 3)
        for sign in (-1, 1):
            for i, width in enumerate((6, 2.4, 1.6)):
                _band(m, 0, sign*(134-8*i), .5, 168, width, .13, 5 if i else 8)
            for j in (-1, 1):
                m.block((sign*64, j*96, .5), (12, 15, .13), 14, .09)
    elif number == 37:
        # Stand behind the paired gold bars until the pans are still.
        _fitted_panel(m, 4, 12, 13, 5, 6, widths=2)
        for y in (-167, 86):
            for dx in (-1, 1):
                m.block((dx*69, y, .5), (26, 28, .12), 10, .09)
                m.block((dx*69, y, .61), (14, 16, .08), 5, .08)
            for dy in (-6, 6):
                _band(m, 0, y+dy, .49, 112, 4.22, .13, 13)
    elif number == 38:
        # A softer red piece in the meeting room. Leave the long field
        # unbroken between two inlaid corner keys.
        _fitted_panel(m, 7, 11, 9, 6, 4)
        for i in (-1, 1):
            for j in (-1, 1):
                for u, v, w, d in ((51, 194, 48, 4), (55, 168, 4, 48),
                                   (46, 162, 14, 4), (41, 173, 4, 18),
                                   (31, 184, 24, 4), (21, 190, 4, 8)):
                    m.block((i*u, j*v, .49), (w, d, .14), 5, .08)
    else:
        raise ValueError(m.row['id'])
