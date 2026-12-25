"""D1 net loft. A deep hip with a ventilated lantern carried above the hall."""
from mathutils import Vector


def _point(upper, side, u, t, dz=0):
    """Run from the eave at t=0 up to the lantern or the rolled ridge."""
    if upper:
        a, b = 654-128*t, 241-231*t
        z = 716 + 116*t**1.6
        kick = 40-26*t
    else:
        a, b = 880-330*t, 480-330*t
        z = 466 + 159*t**1.58
        kick = 56-51*t
    reach = (a,b)[side%2]
    # Lift only the last few rafters. Keep a common profile at each hip.
    turn = max(0,1-(1-abs(u))*reach/247)
    z += turn**2.4*kick
    x, y = ((a*u,-b), (a,b*u), (-a*u,b), (-a,-b*u))[side]
    return x,y,z+dz


def _deck(m, k, upper, tiers, span):
    """One closed mitred bed. Align the tile charts down each fall line."""
    count = span*4
    def ring(t,fall):
        return m.points(_point(upper,i,2*j/span-1,t,fall) for i in range(4) for j in range(span))
    up, down = [], []
    for row in range(tiers+1):
        up.append(ring(row/tiers,0))
        down.append(ring(row/tiers,-13))
    scale = 384/204800
    for i in range(count):
        j = (i+1)%count
        side = i//span
        across = side%2
        m.face([up[0][j],up[0][i],down[0][i],down[0][j]],k.TILE)
        m.face([up[-1][i],up[-1][j],down[-1][j],down[-1][i]],k.TILE)
        for r in range(tiers):
            top = [up[r][i],up[r][j],up[r+1][j],up[r+1][i]]
            back = [down[r][i],down[r][j],down[r+1][j],down[r+1][i]]
            uv = [(m.verts[v][across]*scale*(1 if side<2 else -1),
                   (r+off)*scale*(257 if upper else 369)/tiers)
                  for v,off in zip(top,(0,0,1,1))]
            m.face(top,k.TILE,uv)
            m.face(back[::-1],k.WOOD)


def _roll(m, k, upper, side, x, end, tiers, rafter):
    # Keep the gauge parallel all the way up. Trim the outside rows at the hip.
    def pos(t, dz):
        a,b,_ = _point(upper,side,1,t)
        u = x/abs((a,b)[side%2])
        return _point(upper,side,u,t,dz)
    levels = [.018]+[j/tiers for j in range(1,tiers) if j/tiers<end-.035]+[end]
    path = [pos(t,1.8) for t in levels]
    m.tube(k.TILE,path,5.85,7)
    if rafter:
        # Exposed lengths of squared rafter. Stop just inside the edge,
        # where they butt up to the continuous barge board.
        start = .055
        if end < start+.04:
            return
        points = [pos(t,-16.5) for t in [start]+[p for p in levels if p>start+.02]]
        for a,b in zip(points,points[1:]):
            m.beam(k.WOOD,a,b,(9,10))


def _edge(m, k, upper, side, tiers):
    long = not side%2
    x0, y0, _ = _point(upper,side,1,0)
    x1, y1, _ = _point(upper,side,1,1)
    half = abs(x0 if long else y0)
    taper = half-abs(x1 if long else y1)
    cols = round(half/20)*2
    for j in range(1,cols):
        x = (2*j/cols-1)*half
        stop = min(1,(half-abs(x))/taper)
        _roll(m,k,upper,side,x,stop,tiers,j%2 == 0)
    # A second roll saddles the diagonal seam. Socket it into the raised tail.
    arris = [_point(upper,side,1,j/tiers,4) for j in range(tiers+1)]
    first = _point(upper,side,1,.038,4)
    m.tube(k.TILE,[first,*arris[1:]],11.5,10)
    m.tube(k.WOOD,[_point(upper,side,1,t,-21) for t in
                   (.045,*(j/tiers for j in range(1,tiers+1)))],11,10)
    for p,dz,r in ((.048,-16,9.5),(.155,-19,9)):
        m.tube(k.WOOD,[_point(upper,side,u,p,dz) for u in k.series(-1,1,26)],r,10)


def build(m, kit):
    for upper, tiers, span in ((False,7,26),(True,6,20)):
        _deck(m,kit,upper,tiers,span)
        for side in range(4):
            _edge(m,kit,upper,side,tiers)
    _ridge(m,kit)
    _shell_collision(m)


def _ridge(m, k):
    """Turned tile at the ends of the short ridge, iron strapping below."""
    def point(u,dz):
        return u, 0, 834+16*max(0,(abs(u)-267)/268)**2.4+dz
    m.tube(k.TILE,[point(u,0) for u in k.series(-535,535,34)],16,12)
    m.tube(k.TILE,[point(u,14) for u in k.series(-535,535,34)],10,10)
    for s in k.SIDES:
        m.tube(k.TILE,[(s*x,0,z) for x,z in ((477,854),(513,862),(537,869),(551,879))],
               (15,17,12,7),12)
        m.box(k.TILE,(s*550,0,882),(17,20,12),1.8)
        for i in (485,509,531):
            m.tube(k.TILE,[(s*i,y,849) for y in (-9,9)],14,10)


def _shell_collision(m):
    # Separate sloped boxes at the four falls on each level. The high
    # opening between the two eaves remains legible from underneath.
    for upper in (False,True):
        for side in range(4):
            for j in range(4):
                start, end = max(.013,j/4), (j+1)/4
                a = Vector(_point(upper,side,0,start,-5))
                b = Vector(_point(upper,side,0,end,-5))
                half = abs(_point(upper,side,1,(start+end)/2)[side%2])
                along = (b-a).normalized()
                cross = Vector((along.y,-along.x,0)).normalized()
                up = along.cross(cross)
                m.hulls.append([p+i*half*cross+j*8*up for p in (a,b)
                                for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))])
    m.block((0,0,835),(1064,28,34))
