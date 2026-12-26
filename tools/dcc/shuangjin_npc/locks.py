"""Restore pigment on loose hair and beard tips in the original UVs.

The artist's marks are in thousandths of fitted height relative to each nose.
Grow along the measured surface, never across gaps to a cheek underneath.
"""
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree

from figure import step
from finish import raster


# (x, depth, height, distance along the mesh). Each disconnected wisp
# needs its own anchor even where both project to the same point.
MARKS = {
    4: [(-27,11,8,18),(-30,12,22,14),
        (40,46,-16,23),(-39,45,-22,20),(-43,48,-14,19)],
    5: [(-42,72,-29,22),(-48,73,-9,16),(50,74,-10,19)],
    7: [(-60,64,-16,30),(-60,53,-9,18),(-55,51,0,13),(-37,24,-19,20),(-42,25,-11,19),
        (38,53,-26,19),(40,51,-16,21),(36,41,-17,21)],
    10: [(-34,39,-28,27),(-40,38,-18,27),(-42,36,-6,22),
         (-34,53,-9,13),(27,38,-27,22),(34,35,-12,17),
         (36,40,-21,25),(44,42,-8,22),(42,38,-1,15),(37,54,-13,20),
         (38,45,-26,23),(-41,51,7,11),(41,55,-8,15)],
    16: [(-37,44,-12,21),(-36,57,0,18),(-29,32,-4,14)],
    17: [(48,66,-21,19),(52,66,-8,18)],
    18: [(-47,31,-30,27),(-44,28,-21,30),(39,58,-15,30),(38,49,-13,28)],
    19: [(-42,58,-5,12),(-40,60,-16,8),(37,56,-4,11),(34,54,-13,8)],
    23: [(-54,52,-16,24),(-57,46,-7,19),(33,51,-23,25),(44,51,-15,23)],
    24: [(-29,27,-28,11),(25,22,-22,11),(1,17,-65,24),(4,28,-65,22)],
}
PIGMENT = {
    4: (52,49,49), 5:(59,51,50), 7:(39,36,34), 10:(42,37,34),
    16:(37,33,33), 17:(65,66,65), 18:(73,68,65), 19:(155,142,128),
    23:(47,45,46), 24:(56,48,43),
}


def weights(i, v, tri):
    x,y,z = v.T
    if i == 6:
        # Follow the jaw from the sideburn around to the underside. The
        # posterior edge must stop short of the ear and shirt collar.
        edge = y - .64*z
        stripe = step(23.,40.,edge)*step(85.,70.,edge)
        stripe *= step(-45.,-32.,z)*step(28.,17.,z)*step(12.,25.,x)
        left = step(35.,57.,edge)*step(83.,65.,edge)
        left *= step(-47.,-33.,z)*step(16.,2.,z)*step(-12.,-28.,x)
        return np.maximum(stripe, left) * step(73.,65.,y)
    inside = (np.abs(x) < 79.) & (z > -80.) & (z < 80.) & (y < 94.)
    t = tri[inside[tri].all(axis=1)]
    links = np.unique(np.sort(np.stack((t.ravel(), np.roll(t, 1, axis=1).ravel()),1),axis=1),axis=0)
    a,b = links.T
    graph = csr_matrix((np.linalg.norm(v[a]-v[b],axis=1),(a,b)),shape=(len(v),len(v)))
    seeds = np.array(MARKS[i])
    idx = cKDTree(v).query(seeds[:,:3])[1]
    dist = dijkstra(graph, directed=False, indices=idx, limit=seeds[:,3].max())
    alpha = step(1., .56, dist/seeds[:,3,None]).max(axis=0)
    if i == 4:
        # A distinct corkscrew crosses a brow. It touches the brow ridge
        # so follow its measured path rather than flooding attached skin.
        path = np.interp(z,[26,28,30,33,36,40,44,49,55,63,71],
                        [-30,-28,-25,-22,-21,-19.5,-20,-21.5,-22.5,-25,-30])
        limit = np.interp(z,[28,31,34,40,46,55,71],[17.,12.,8.,10.,12.,14.,19.])
        strand = step(3.2,1.3,abs(x-path))*step(limit+1.,limit-1.,y)
        alpha = np.maximum(alpha, strand*step(25.,29.,z)*step(71.,60.,z))
    if i == 10:
        alpha *= np.where(x>0,step(31.6,34.,x-.24*z),1.)
    if i == 16:
        alpha *= step(-27.,-30.,x-.22*z)
    if i == 23:
        alpha *= np.where(x>0,step(45.,51.,y),1.)
    if i == 17:
        alpha = np.maximum(alpha,step(32.,41.,x)*step(61.,65.,y)*step(88.,77.,y)*
                           step(-34.,-25.,z)*step(7.,0.,z))
    if i == 19:
        alpha *= .71*step(49.,57.,y)
    return alpha


def recolour(i, tag, rgb, xyz, alpha):
    x,y,z = xyz.T
    if i == 6:
        # Warm skin beneath irregular short stubble. A 3D field keeps
        # the dabs aligned across the seams on the underside of the jaw.
        if tag == 'D':
            tone = step(-28.,18.,z)
            target = np.array([115.,77.,65.]) + tone[:,None]*[15.,6.,3.]
            target += (x<0)[:,None]*[48.,43.,34.]
            stubble = np.sin(6.1*y + 1.23*z + 4.*np.sin(x*3.1)) * np.sin(4.2*z - y + 2.*np.sin(3.4*y))
            target += (3.*np.sin(.85*x+.27*z) - 32.*np.maximum(0.,stubble-.26))[:,None]
        elif tag == 'MSK':
            target = np.array([183.,0.,32.])
        elif tag == 'ORM':
            target = np.array([239.,149.,0.])
        else:
            target = np.array([128.,128.,255.])
            alpha *= .82
    elif tag == 'D':
        tone = rgb.mean(1)
        fibres = 3.8*np.sin(x*5.2 + .42*y + .73*z) + 2.6*np.cos(3.6*y - .39*z)
        if i == 19:
            fibres *= 3.
        value = np.clip(.145*(tone-90.), -7., 11.) + fibres
        target = np.array(PIGMENT[i]) + value[:,None]
    elif tag == 'MSK':
        target = np.array([0.,0.,238.])
    elif tag == 'ORM':
        target = rgb.copy()
        target[:,1:] = [152.,0.]
    else:
        target = np.array([128.,128.,255.])
        alpha *= .32
    return np.clip(np.rint(rgb + (target-rgb)*alpha[:,None]), 0,255).astype('uint8')


def retouch(i, f, hands, base):
    """Modify only the selected locks on the clean base and return vertex protection."""
    if i not in MARKS and i != 6:
        return None
    v = (hands['v'] - f.nose)*1000.
    tri = hands['tri']
    protect = weights(i, v, tri)
    area = np.any(protect[tri]>0.,axis=1)
    faces, uv = tri[area], hands['uv'][area]
    for size in {len(im) for im in base.values()}:
        pix = uv * [size, -size] + [-.5, size-.5]
        active = np.zeros((size,size), bool)
        for j,r,c,w in raster(pix, size):
            points = np.einsum('ijk,ij->ik', v[faces[j]], w)
            alpha = (protect[faces[j]]*w).sum(1)
            active[r,c] = alpha > .55
            for tag,im in base.items():
                if len(im) == size:
                    im[r,c] = recolour(i, tag, im[r,c].astype('f'), points, alpha.copy())
        # Extend the colour across a texel at UV splits. Thin locks may
        # otherwise show the old white edge through bilinear filtering.
        r,c = np.nonzero(active)
        for dr,dc in ((1,1),(-1,1),(-1,-1),(1,-1),(1,0),(0,1),(-1,0),(0,-1)):
            rr,cc = np.clip(r+dr,0,size-1),np.clip(c+dc,0,size-1)
            pad = ~active[rr,cc]
            for im in base.values():
                if len(im) == size:
                    im[rr[pad],cc[pad]] = im[r[pad],c[pad]]
    return protect
