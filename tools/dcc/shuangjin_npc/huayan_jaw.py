"""Repair the short raised seam between Hua Yan's ear and jaw in Blender metres."""
import numpy as np


def ease(x):
    x = np.clip(x, 0., 1.)
    return x*x*(3.-2.*x)


def sculpt(points, tri, mat):
    """Fit the side of the jaw to the intact surfaces flanking the old ridge.

    In this region the side of the head is a single-valued surface over YZ.
    Keep the original triangulation and move only along X, so even narrow
    triangles retain their projected area. Work in millimetres for the fit.
    """
    v = points.astype(float)*1000.
    x,y,z = v.T
    tissue = (x < -34.) & (x > -63.) & (y < -16.) & (y > -83.) & (z > 1409.) & (z < 1464.)
    tissue[tri[mat > 2]] = False
    amount = ease((26.-abs(y+48.))/11.) * ease((22.-abs(z-1438.))/10.)
    # Taper above the neck crease, which turns away from the patch.
    amount *= 1.-ease((y+44.)/11.)*ease((1436.-z)/11.)
    ids = np.flatnonzero(tissue & (amount > 0.))
    anchors = np.flatnonzero(tissue)
    if not 32 <= len(ids) <= 162:
        raise ValueError('Unexpected jaw patch')
    target = []
    for i in ids:
        a,b = ((v[anchors,1:]-v[i,1:]) / (10.,8.)).T
        basis = np.stack((np.ones_like(a), a, b, a*a, a*b, b*b),axis=1)
        # De-emphasise the thin folds and uneven vertex density at the seam.
        w = np.exp(-.5*(a*a+b*b)) * (1.-.98*amount[anchors])
        w = np.sqrt(w)
        fit = np.linalg.lstsq(w[:,None]*basis, w*x[anchors], rcond=None)[0]
        target.append(fit[0])
    move = (target-x[ids])*amount[ids]
    result = points.copy()
    result[ids,0] += move*.001
    touched = np.isin(tri,ids).any(axis=1)
    def normals(q):
        a,b,c = q[tri[touched]].transpose(1,0,2)
        return np.cross(b-a,c-a)
    old, new = normals(points), normals(result)
    if (np.max(abs(move)) > 4. or (old[:,0] >= 0.).any() or
            ((old*new).sum(axis=1) <= 0.).any() or not np.array_equal(old[:,0],new[:,0])):
        raise ValueError('Fold or unexpected displacement on the jaw')
    # A narrow triangle just below the jaw turns back into the neck.
    # Relax its apex into the centre of its one-ring before shading.
    apex, = np.flatnonzero(np.linalg.norm(v-[-41.11,-30.22,1420.88],axis=1)<.04)
    fan = tri[(tri==apex).any(axis=1)]
    if len(fan)!=5 or np.any(mat[(tri==apex).any(axis=1)] != 0):
        raise ValueError('Unexpected neck triangle fan')
    result[apex] = points[np.unique(fan)].mean(axis=0)
    a,b,c = result[fan].transpose(1,0,2)
    n = np.cross(b-a,c-a)
    if np.any(n[:,0] > -.8*np.linalg.norm(n,axis=1)):
        raise ValueError('Unresolved neck fold')
    return result


def neck_uv(v, tri, uv, mat):
    """Extend the neighbouring neck chart over the folded triangle.

    Its original wedge was less than a texel across and sampled a dark
    ornament. Reuse the two vertices on the neighbouring island's edge.
    """
    px = uv*[4096.,-4096.] + [-.5,4095.5]
    fold, = np.flatnonzero((mat==0) & (abs(px[:,:,0]-262.)<.4).all(1)
                           & (abs(px[:,:,1]-80.)<5.).all(1))
    ids = tri[fold]
    if np.linalg.norm(v[ids].mean(0)*1000.-[-41.4,-29.7,1420.]) > .08:
        raise ValueError('Unexpected wedge below the jaw')
    adjacent, = np.flatnonzero((abs(px[:,:,0]-3957.)<7.).all(1)
                               & (np.isin(tri,ids).sum(axis=1)==2))
    edge = dict(zip(tri[adjacent],uv[adjacent]))
    apex = np.array([3960.5,4095.5-289.1])/4096.
    fixed = uv.copy()
    fixed[fold] = [edge.get(i,apex) for i in ids]
    return fixed


def chart(v, tri, uv, mat):
    """Reproject a narrow skin band across its separate ear and neck islands."""
    from PIL import Image, ImageDraw
    import huayan_seam
    uv = neck_uv(v, tri, huayan_seam.repair(v, tri, uv, mat), mat)
    coords = uv*[4096.,-4096.] + [-.5,4095.5]
    p = v[tri]*1.e3
    x,y,z = p.mean(1).T
    patch = (x < -32.) & (x > -66.) & (y > -87.) & (y < -16.)
    patch &= (z > 1406.) & (z < 1469.) & (mat <= 2)
    protect = Image.new('L', (4096,4096))
    draw = ImageDraw.Draw(protect)
    for face in coords[~patch & (mat <= 3)].round().astype(int).reshape(-1,6).tolist():
        draw.polygon(face, fill=1)
    locked = np.asarray(protect)
    cloud, quality = {}, {}
    for t, verts in zip(coords[patch], p[patch]):
        edges = t[1:]-t[0]
        if abs(np.linalg.det(edges)) < 1.e-6:
            continue
        low = np.maximum(0, np.floor(t.min(0)).astype(int))
        high = np.minimum(4095, np.ceil(t.max(0)).astype(int))
        if max(high-low) > 100:
            raise ValueError('Check ear chart boundaries')
        yy,xx = np.mgrid[low[1]:high[1]+1,low[0]:high[0]+1]
        xy = np.column_stack((xx.ravel(),yy.ravel()))
        a,b = ((xy-t[0]) @ np.linalg.inv(edges)).T
        bary = np.column_stack((1.-a-b,a,b))
        inside = bary.min(1) >= -1.e-5
        for (u,w), point, score in zip(xy[inside],bary[inside]@verts,bary[inside].min(1)):
            key = (w,u)
            if score > quality.get(key,-1.):
                cloud[key], quality[key] = point, score
    # Pad each island into unclaimed space only. Clamp the bleed to three
    # pixels to keep independent charts apart under anisotropic filtering.
    from scipy.spatial import cKDTree
    keys = np.array(list(cloud))
    near = np.array(list(cloud.values()))
    candidates = np.zeros_like(locked, dtype=bool)
    for i in range(-3,4):
        for j in range(-3,4):
            if i*i+j*j <= 10:
                candidates[(keys[:,0]+i).clip(0,4095),(keys[:,1]+j).clip(0,4095)] = True
    ij = np.argwhere(candidates & (locked==0))
    _, source = cKDTree(keys).query(ij)
    return ij, near[source]


def blend(tile, pixels, tag):
    """Carry local skin tone and relief through the old fold and its UV border."""
    ij, xyz = tile
    x,y,z = xyz.T
    band = ease((15.-abs(y+55.))/7.) * ease((24.-abs(z-1439.))/9.)
    # A second, much shorter fragment of baked ornament behind the ridge.
    rear = ease((15.-abs(y+38.))/6.) * ease((17.-abs(z-1434.))/8.)
    fold = .84*ease((12.-abs(y+35.))/7.)*ease((12.-abs(z-1452.))/7.)
    mask = np.maximum(np.maximum(band,rear),fold) * ease((x+65.)/7.) * ease((-33.-x)/7.)
    use = mask > .0001
    u,w = ij[use].T
    src = pixels[u,w,:3].astype(float)
    weight = mask[use,None]
    if tag == 'D':
        # Interpolate the flanking skin on either side in surface coordinates
        # so fragments on different UV islands get the same target shade.
        def ramp(knots, rgb):
            return np.stack([np.interp(z[use],knots,c) for c in zip(*rgb)],axis=1)
        front = ramp([1418,1425,1433,1441,1453,1463],
                     [(199,126,99),(193,126,102),(183,126,104),(187,130,107),(192,134,110),(193,137,115)])
        back = ramp([1418,1427,1439,1453,1462],
                    [(224,151,122),(211,142,115),(195,132,109),(182,121,102),(161,103,88)])
        across = ease((y[use]+66.)/27.)[:,None]
        target = front + (back-front)*across
        target += np.clip(src-target,-12.,12.)*.09
        # Subtle, continuous variation across islands in surface coordinates.
        a,b = y[use],z[use]
        grain = np.sin(6.91*a+3.84*b)*np.sin(1.74*a-5.48*b) + .54*np.sin(3.55*a-2.41*b)
        target += grain[:,None]*[1.38,1.46,1.18]
    elif tag == 'N':
        target = np.array([127.5,127.5,255.])
        weight *= .965
    elif tag == 'ORM':
        target = np.array([232.,122.,0.])
    elif tag == 'MSK':
        target = np.array([209.,0.,0.])
    else:
        raise ValueError(tag)
    result = src + weight*(target-src)
    if tag == 'N':
        n = result - 127.5
        result = 127.5 + 127.5*n/np.maximum(1.,np.linalg.norm(n,axis=1,keepdims=True))
    pixels[u,w,:3] = np.clip(np.rint(result),0,255).astype('uint8')
    return pixels
