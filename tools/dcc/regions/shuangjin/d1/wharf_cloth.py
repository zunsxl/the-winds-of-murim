"""Tailored cloth, built as two stitched skins with a bound selvedge."""

from mathutils import Vector


def bolt(m, cuts, point, swatch, *, free=None, gauge=.82, rim=None, repeats=(1,1)):
    """Tessellate the cut before hemming, with the same wind on both faces.

    point takes normalized coordinates across and along the bolt. swatch
    selects a clamped chart per quad, free a fabric weight per stitch.
    A rolled cuff, split fly or a scalloped edge can all follow the cut.
    """
    width, length = cuts
    panels,gores = repeats
    if width%panels or length%gores:
        raise ValueError('Cut the bolt on a whole number of weave repeats')
    cols,rows_per = width//panels, length//gores
    cloth = [[Vector(point(i/width,j/length)) for i in range(width+1)]
             for j in range(length+1)]
    front, back = [], []
    for j in range(length+1):
        mid = cloth[j]
        offsets = []
        for i in range(width+1):
            along = cloth[min(j+1,length)][i]-cloth[max(j-1,0)][i]
            across = mid[min(i+1,width)]-mid[max(i-1,0)]
            normal = across.cross(along).normalized()
            offsets.append(normal*(gauge/2))
        for side, rows in ((1,front),(-1,back)):
            ids = m.points(p+side*d for p,d in zip(mid,offsets))
            rows.append(ids)
            if free:
                for i, index in enumerate(ids):
                    m.weights[index] = free(i/width,j/length)

    for j in range(length):
        for i in range(width):
            p = [(i,j),(i+1,j),(i+1,j+1),(i,j+1)]
            mat = swatch(i,j)
            l,t,r,b = mat[1]
            for grid in (front,back):
                m.face(mat,[grid[y][x] for x,y in p],
                       [(l+(r-l)*(x-i//cols*cols)/cols,
                         1-t-(b-t)*(y-j//rows_per*rows_per)/rows_per) for x,y in p])
                p.reverse()

    edges = ([(i,0) for i in range(width)]+[(width,j) for j in range(length)]
             +[(i,length) for i in range(width,0,-1)]+[(0,j) for j in range(length,0,-1)])
    for (x,y),(u,v) in zip(edges,edges[1:]+edges[:1]):
        mat = rim or swatch(min(x,width-1),min(y,length-1))
        m.face(mat,[front[y][x],back[y][x],back[v][u],front[v][u]])
