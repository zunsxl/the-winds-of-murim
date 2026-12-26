"""Local grooming for the pot mender's hanging silver beard only.

Distances below are in thousandths of normalized body height, relative to
the nose on the rest mesh. Preserve the existing facial chart and groom.
"""
import numpy as np

from figure import step


def refine(f, vertices):
    """Comb the isolated left spur inward; soften the opposite abrupt shoulder."""
    if f.p.i != 19:
        return vertices
    out = vertices.copy()
    x, y, z = ((f.v-f.nose)*1000.).T
    # Below -66 this lock has no connection to the body of the beard.
    # Shear only its free length, leaving an air gap and an asymmetric tip.
    tail = np.clip((-z-58.)/20.4, 0., 1.)
    reach = step(-13., -19.1, x) * step(9., 3., abs(y-22.))
    reach *= step(-30., -27., x) * step(-87., -80., z)
    sweep = reach * tail * (.62 + .38*tail)
    out[:,0] += .0115*sweep
    out[:,1] -= .0021*sweep
    # Ease the hard silhouette break on the other side without affecting
    # the chin or the painted strands on the front.
    edge = step(4., 14., x)*step(19., 16., x)*step(42., 35., y)
    edge *= step(2., 6., y) * np.exp(-((z+80.)/5.9)**2)
    out[:,0] -= .00193*edge
    return out


def retouch(f, hands, base):
    """Repaint the side and underside of the lower beard on its body UVs."""
    if f.p.i != 19:
        return
    from finish import raster
    v = (hands['v']-f.nose)*1000.
    tri = hands['tri']
    x, y, z = v.T
    weight = step(-51.,-63.,z)*step(-109.,-104.,z)
    weight *= step(29.,26.5,abs(x))*step(44.,40.,y)
    keep = (weight[tri] > 0.).any(axis=1)
    points, uv = v[tri[keep]], hands['uv'][keep]
    for size in {len(im) for im in base.values()}:
        active = np.zeros((size,size),bool)
        for j,row,col,bary in raster(uv*[size,-size] + [-.5,size-.5], size):
            x,y,z = np.einsum('ijk,ij->ik',points[j],bary).T
            w = (weight[tri[keep][j]]*bary).sum(1)
            active[row,col] = w>.64
            # Bundle coordinates follow the beard's measured taper and
            # broad forward curve. The flow continues across the UV seams.
            height = np.clip((-z-50.)/54., 0., 1.)
            u = (x+3.*height**3)/(1.-.56*height**2)
            v0 = (y-20.+2.*height)/(1.-.54*height**2)
            theta = np.arctan2(v0,u)
            angle = theta+.033*np.sin(4.*theta+.088*z)+.014*np.cos(21.*theta+.076*z)
            fibres = (5.*np.sin(19.*angle+.13*z) + 5.*np.cos(53.*angle-.079*z)
                      + 4.*np.cos(97.*angle+.045*z) + 3.*np.sin(147.*angle))
            shade = step(9.,34.,y)
            for key,im in base.items():
                if len(im) != size:
                    continue
                old = im[row,col].astype('f')
                if key == 'D':
                    silver = np.array([146.,137.,125.]) - shade[:,None]*[30.,29.,27.]
                    target = silver + fibres[:,None]
                    strength = w*(.49+.4*shade)
                elif key == 'MSK':
                    target = np.array([0.,0.,235.])
                    strength = w
                elif key == 'ORM':
                    target = old.copy()
                    target[:,0] = np.maximum(old[:,0], 191.-36.*shade)
                    target[:,1] = 151. - .36*fibres
                    target[:,2] = 0.
                    strength = w*.82
                else:
                    continue
                adjusted = old + strength[:,None]*(target-old)
                im[row,col] = np.clip(adjusted.round(),0,255).astype('uint8')
        # Keep thin UV seams from sampling the original brown underside.
        row,col = np.nonzero(active)
        for dy,dx in ((1,1),(-1,1),(1,-1),(-1,-1),(1,0),(-1,0),(0,1),(0,-1)):
            y,x = (row+dy).clip(0,size-1), (col+dx).clip(0,size-1)
            pad = ~active[y,x]
            for tag,im in base.items():
                if len(im)==size and tag in ('D','ORM','MSK'):
                    im[y[pad],x[pad]] = im[row[pad],col[pad]]
