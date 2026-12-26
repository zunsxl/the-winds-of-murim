"""Remove baked light flecks below the ears on the original 4K opaque hair."""
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt, maximum_filter
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve


# Measured contours on the two nape locks. Separate small remnants occur
# where the same strands were split across the texture sheet.
FLECKS = (
    [(544,1547),(569,1532),(586,1536),(604,1574),(594,1578),(582,1563),
     (578,1574),(563,1588),(544,1588)],
    [(559,1619),(570,1602),(596,1606),(597,1626)],
    [(614,1591),(624,1591),(632,1606),(625,1614)],
    [(2091,2036),(2101,2029),(2105,2026),(2115,2034),(2108,2047),(2091,2046)],
    [(2821,2961),(2847,2952),(2874,2972),(2872,3002),(2857,3002),
     (2865,3015),(2857,3019),(2832,3002),(2824,2983)],
    [(3488,514),(3507,514),(3506,526),(3487,526)],
    [(3460,523),(3497,529),(3500,546),(3470,556),(3461,547)],
    [(2741,537),(2757,517),(2777,539),(2766,558),(2743,568)],
    [(3330,3357),(3356,3350),(3362,3379),(3331,3387)],
    [(2899,2978),(2908,2979),(2911,2986),(2904,2991),(2899,2986)],
)


def _fill(values,mask):
    # Dirichlet interpolation from the undamaged perimeter. No sampling
    # from the bright patch itself or from distant locks.
    row,col = np.where(mask)
    index = np.full(mask.shape,-1)
    index[row,col] = np.arange(len(row))
    r = row[:,None]+[-1,1,0,0]
    c = col[:,None]+[0,0,-1,1]
    adjacent = index[r,c]
    known = adjacent < 0
    rhs = (values[r,c]*known[...,None]).sum(1)
    a,b = np.where(~known)
    order = len(row)
    lhs = coo_matrix((-np.ones(len(a)), (a,adjacent[a,b])),shape=(order,order)).tocsc()
    lhs.setdiag(4.)
    return row,col,spsolve(lhs,rhs)


def repair(v, tri, uv, mat, pixels, key):
    """Apply after fibres and groom, before staging the RGB texture."""
    result = pixels.copy()
    if key not in ('D','N','ORM'):
        return result
    if pixels.shape != (4096,4096,3):
        raise ValueError('Expected a 4096 RGB body map')
    xyz = v[tri].mean(1)
    hair = ((mat==2) & (abs(xyz[:,0])>.047) & (xyz[:,1]>-.022) &
            (xyz[:,2]>1.405) & (xyz[:,2]<1.466))
    coords = uv*[4096,-4096]+[-.5,4095.5]
    # Only material 2 can be painted. Protect other islands plus a margin
    # for bilinear sampling. Cards and jewellery use separate maps.
    keep = Image.new('L',(4096,4096))
    draw = ImageDraw.Draw(keep)
    short = np.ptp(coords,1).max(1)<300
    for flag in (True,False):
        sel = (mat<4) & (hair==flag) & ((mat!=2)|short)
        for p in coords[sel].round().astype(int).reshape(-1,6).tolist():
            draw.polygon(p,fill=int(flag))
    keep = np.asarray(keep)
    protected = Image.new('L',(4096,4096))
    draw = ImageDraw.Draw(protected)
    for p in coords[np.isin(mat,[0,1,3])].round().astype(int).reshape(-1,6).tolist():
        draw.polygon(p,fill=1)
    protected = np.asarray(protected)
    # Shadow colours sampled beside the splits. Guide the separate charts
    # toward one another along the seam, especially on the innermost lock.
    shadows = [(108,63,57),(140,92,86),(150,106,101),(138,92,87),(105,63,59),
               (89,47,42),(94,54,46),(86,48,43),(78,43,40),(140,93,88)]
    for points, shadow in zip(FLECKS,shadows):
        lo,top = np.min(points,axis=0)-8
        hi,end = np.max(points,axis=0)+9
        patch = np.s_[top:end,lo:hi]
        path = Image.new('L',(hi-lo,end-top))
        ImageDraw.Draw(path).polygon([(x-lo,y-top) for x,y in points],fill=1)
        mask = np.asarray(path)>0
        weight = np.clip(distance_transform_edt(mask)/4.,0.,1.)
        weight *= keep[patch] * (1-maximum_filter(protected[patch],size=5))
        values = pixels[patch].astype(float)
        y,x,clean = _fill(values,mask)
        if key=='D':
            guide = .18 if len(points)>7 else .59
            clean += guide*(np.asarray(shadow)-clean)
        old = values[y,x]
        rgb = old + weight[y,x,None]*(clean-old)
        if key=='N':
            vec = rgb-127.5
            rgb = 127.5+127.5*vec/np.maximum(np.linalg.norm(vec,axis=1,keepdims=True),1.)
        active = weight[y,x]>0
        result[patch][y[active],x[active]] = np.rint(rgb[active].clip(0,255))
    return result
