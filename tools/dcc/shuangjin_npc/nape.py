"""Short hair under caps and headcloths. Inward rays follow the packed sculpt."""
from math import cos, pi, sin
from random import Random

from mathutils import Vector

import topknot
import upsweep

# Rear orthographic measurements, in thousandths of standing height. The
# first and last rows stay on the hair side of the rim and collar seams.
# centre, half span, start, end, side rise, colour, sweep.
NECK = {
    1: (130, 35, 137, 149, 2, '413127',  1.2),
    3: (129, 36, 115, 142, 2, 'C7C1B6', 1.6),
    6: (130, 30, 142, 161, 8, '312724', -1.2),
    7: (131, 17, 153, 161, 3, '221E1C', -2.0),
    8: (129, 39, 131, 161, 4, '51483F', 2.5),
    9: (136, 30, 132, 157, 8, '332522', 2.8),
    11:(130, 25, 134, 147, 2, '302827', -1.1),
    19:(131, 37, 137, 163, 5, 'A09787', -1.1),
    20:(130, 37, 129, 161, 6, '59433C', -2.3),
    23:(134, 39, 154, 187, 5, '332D2C', 3.3),
    24:(130, 35, 135, 168, 7, '40332D', 2.9),
}


def _trace(g, guide, width, dye, lane, drift=0., follow=False):
    # Each strip has its own width profile. Evaluate the root, centre and
    # edges in the same depth layer so the tips never jump onto a collar.
    centres = []
    for u,v in guide:
        start = Vector((g.origin[0] + (130.-u)*g.unit, .5,
                        g.origin[2] + (150.-v)*g.unit))
        point = g.tree.ray_cast(start,(0.,-1.,0.),1.)[0]
        if point is None or (centres and abs(point.y-centres[-1].y)>.011):
            return
        centres.append(point)
    rows = []
    for idx,pt in enumerate(centres):
        t = idx / (len(centres)-1)
        tangent = centres[min(len(centres)-1,idx+1)] - centres[max(0,idx-1)]
        axis = Vector((tangent.z,0.,-tangent.x)).normalized()
        if axis.length < .8:
            return
        row = []
        for side in (-1,0,1):
            q = pt + axis * (side * width*g.unit*(.39+.61*sin(pi*t)-.24*t*t))
            edge = g.tree.ray_cast((q.x,pt.y+.009,q.z),(0.,-1.,0.),.018)[0]
            if edge is not None:
                q.y += max(-.0028,min(.0028,edge.y-pt.y))
            q.y += .00013 + (.00122-.00021*abs(side))*sin(pi*t) + drift*t*t
            row.append(q)
        rows.append(row)
    start = len(g.verts)
    g.ribbon(rows,dye,lane)
    if follow:
        g.follow.update(range(start,len(g.verts)))


def _tie(g,rng):
    # Exposed twists on the far side of a scarf. Do not bridge the edge
    # of the knot onto the cloth behind it.
    u,v,w,h,dye = {
        3:(131,30,21,13,'D6CEBA'), 7:(149,51,22,19,'292727'),

    }[g.i]
    for j in range(30):
        d = (j + rng.random()) / 15. - 1.
        sign = -1 if g.i in (7,23) else 1
        guide=[]
        shift=rng.uniform(-.07,.07)
        for k in range(12):
            t = k/11.
            x = u + d*w*(.78+.21*sin(pi*t)) + sign*(t-.5)*w*.47
            y = v + h*(2*t-1.)*(1.-.45*d*d) + h*shift
            guide.append((x, y+sin(t*pi)*d*3.))
        _trace(g,guide,rng.uniform(1.4,3.1),dye,1 if j%3 else 0,
               rng.uniform(.0003,.0023))


def add(g):
    if g.i not in NECK:
        topknot.add(g)
        return
    if g.i in upsweep.NAPE:
        upsweep.add(g)
        _knots(g)
        return
    rng=Random(9281+g.i*9)
    mid,w,root,tip,rise,dye,sweep=NECK[g.i]
    n=49 if tip-root>20 else 29
    for j in range(n):
        d = (j + rng.uniform(.1,.9)) * 2./n - 1.
        a = mid + d*w
        b = root + rng.uniform(-.65,3.8) - 2.*d*d
        end = tip - rise*abs(d)**2.2 + rng.uniform(-1.,2.1)
        bend = rng.uniform(-1.75,1.75)
        shade = ''.join(f'{min(240,int(dye[i:i+2],16)+17):02x}' for i in (0,2,4)) if j%3 else dye
        guide=[]
        for k in range(10):
            t=k/9.
            guide.append((a + sweep*t + bend*sin(pi*t) - 2.5*d*t, b+(end-b)*t))
        _trace(g,guide,rng.uniform(1.23,2.12),shade,1 if j%4==2 else 0,
               rng.uniform(.0001,.0014),follow=True)
    _knots(g)


def _knots(g):
    rng=Random(9281+g.i*9)
    if g.i in (3,7):
        _tie(g,rng)
    topknot.add(g)
    if g.i == 3:
        for j in range(-8,9):
            guide = [(130+j*(3.+1.4*t),56.+8.*(j/8)**2+17.*t)
                     for t in [n/9. for n in range(10)]]
            _trace(g,guide,2.45,'BCB3AA',1)
