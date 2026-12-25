"""Tile and plaster at the Twin-Ford workshops. All dimensions are local cm.

The front is -Y. The eaves drain 47 cm beyond the sill, less a setback
over the high gallery. The sides have only 8 cm to spare for tile noses.
"""
from math import ceil, pi

from build_shuangjin_kits import DRY, LIME, TILE, WOOD, barrel, eave_trim, flight_setback, roof, skin

HANDS = (-1, 1)


def _gable_skin(m, point, half, span, count, depth, raised):
    """Two mitred leaves. Keep tile gauge constant over the kicked corners."""
    lanes = 18
    scale = 384/204800
    for hand in HANDS:
        def at(i, j):
            return point(hand*half*(2*i/lanes-1), hand*span*j/depth)

        # One closed volume on each fall. Start at the ridge pole.
        verts, faces, charts = [], [], {}
        for j in range(depth+1):
            for i in range(lanes+1):
                x,y,z = at(i,j)
                verts.extend(((x,y,z),(x,y,z-12)))
        for j in range(depth):
            for i in range(lanes):
                a = (j*(lanes+1)+i)*2
                b = a+2
                c,d = (idx+2*(lanes+1) for idx in (a,b))
                top = (a,b,d,c)
                uv = [(verts[k][0]*scale*hand, (j+dv)*span*scale*1.12/depth)
                      for k,dv in zip(top,(0,0,1,1))]
                charts[len(faces)] = uv
                charts[len(faces)+1] = uv[::-1]
                faces.extend((top,tuple(k+1 for k in top[::-1])))
                if i==0:
                    faces.append((a,c,c+1,a+1))
                if i==lanes-1:
                    faces.append((b,b+1,d+1,d))
                if j==0:
                    faces.append((a,a+1,b+1,b))
                if j==depth-1:
                    faces.append((c,d,d+1,c+1))
        m.solid(TILE,verts,faces,charts=charts)
        for j in range(depth):
            y = hand*span*j/depth
            end = hand*span*(j+1)/depth
            for i in range(count+1):
                x = half*(2*i/count-1)
                p,q = point(x,y),point(x,end)
                if i in (0,count):
                    # Thick edge tiles over the timber bargeboards.
                    m.beam(TILE,p,q,15,12,hit=raised)
                    m.beam(WOOD,(*p[:2],p[2]-18),(*q[:2],q[2]-18),15,16)
                else:
                    barrel(m,p,q,6.8)
                    if i%2==0:
                        m.beam(DRY,(*p[:2],p[2]-16),(*q[:2],q[2]-16),8,11)
            # Keep the boxes normal to the pitch and tight at the ends.
            bays = ceil(2*half/58)
            for i in range(bays):
                x = half*((2*i+1)/bays-1)
                p,q = point(x,y),point(x,end)
                m.beam(None,(*p[:2],p[2]-6),(*q[:2],q[2]-6),2*half/bays+.2,15)
        side = 0 if hand<0 else 2
        eave_trim(m,lambda _t,_s,u:point(-hand*half*u,hand*span),side,count,
                  raised=raised)


def _ridge(m, point, half, peak, rise):
    """Bedded coping, lifted cheeks and a shell finial at either end."""
    steps = 18
    for i in range(steps):
        a,b = (point(half*(j*2/steps-1),0) for j in (i,i+1))
        m.beam(TILE,(*a[:2],a[2]+5),(*b[:2],b[2]+5),36,18)
        m.beam(None,(*a[:2],a[2]+9),(*b[:2],b[2]+9),34,21)
        m.beam(TILE,(*a[:2],a[2]+15),(*b[:2],b[2]+15),19,9)
        barrel(m,(*a[:2],a[2]+18),(*b[:2],b[2]+18),8.2)
    for s in HANDS:
        x = s*(half-13)
        z = point(x,0)[2]+8
        delta = peak-z
        m.turned(TILE,x,0,z,[(13,0),(16,5),(15,10),(9,delta-8),
                             (7,delta-3),(3,delta)],12)
        m.hull(x,0,z,19,16,delta-5)
        # A shallow hook, well below the ceremonial ridges of the shrine.
        a = point(s*(half-89),0)
        m.beam(TILE,(*a[:2],a[2]+21),(x,0,peak-12),14,10)
        for t in HANDS:
            m.beam(TILE,(x-s*rise,t*11,z+3),(x,t*10,z+13),6,8)


def _return(m, point, half, wall, bottom, wide):
    """Housed lime panels, a recessed high vent and through-purlin ends."""
    h = half-(18 if wide else 9)
    gap = 75 if wide else 55
    start = bottom+(41 if wide else 34)
    end = start+(89 if wide else 53)
    positions = [0,gap]
    positions.extend(gap+(wall-gap)*i/6 for i in range(1,7))
    for side in HANDS:
        with m.at(side*h,0,0,side*pi/2):
            def bearing(u):
                return point(h,u)[2]-7

            for sign in HANDS:
                for i,(a,b) in enumerate(zip(positions,positions[1:])):
                    # Let the first panel bridge the hole, with a sill beneath.
                    left,right = sorted((sign*a,sign*b))
                    base = bottom if i else end-2
                    z0,z1 = bearing(left),bearing(right)
                    verts = [(x,y,z) for top in (False,True)
                             for x,y,z in ((left,0,z0 if top else base),
                                           (right,0,z1 if top else base),
                                           (right,17,z1 if top else base),
                                           (left,17,z0 if top else base))]
                    m.solid(LIME,verts)
                    m.beam(WOOD,(left,-2,z0-12),(right,-2,z1-12),9,13)
                # Stub ends carry a pair of outside rafter boards.
                for j in (0,2,4):
                    x = sign*positions[j+1]
                    z = bearing(x)-23
                    m.turned(WOOD,x,6,z,[(9,0),(9,10),(7,14)],10,True)
                    m.turned(DRY,x,-6,z,[(3.8,0),(3.6,2.9)],8,True)
                m.box(WOOD,sign*(gap+4),0,bottom,10,15,bearing(gap)-bottom)
                m.beam(WOOD,(sign*(gap+4),-3,start+29),
                       (sign*(gap+53),-3,start-4),7,8)
                m.beam(WOOD,(sign*(gap+5),-4,end-13),
                       (sign*(gap+52),-4,end-13),7,7)
            m.box(LIME,0,8,bottom,2*gap,16,start-bottom)
            m.box(WOOD,0,-2,bottom-5,2*wall,17,23)
            for z in (start-6,end-5):
                m.box(WOOD,0,1,z,2*gap+28,15,10)
            # Deep slats and an outer grille keep the vent in shade.
            m.box(DRY,0,18,start-1,2*gap,6,end-start+2)
            for j in range(1,7):
                z = start+(end-start)*j/7
                m.box(WOOD,0,8,z,2*gap+2,13,4)
            for j in range(-3,4):
                m.box(WOOD,gap*j/4,-1,start-3,4,7,end-start+6)
            if wide:
                for sign in HANDS:
                    m.beam(WOOD,(0,-5,start),(sign*39,-5,(start+end)/2),6,5)
                    m.beam(WOOD,(0,-5,end),(sign*39,-5,(start+end)/2),6,5)
            m.box(WOOD,0,0,end,13,14,bearing(0)-end)
            # No opening is traversable. Follow the fall of the gable in
            # short lengths and terminate inside the tile beds.
            for i in range(12):
                u = wall*((2*i+1)/12-1)
                m.hull(u,7,bottom,2*wall/12,19,bearing(u)-bottom)


def _pitched(m, half, span, wall, bottom, edge, peak, lift, wide=False):
    def point(x,y):
        t = abs(y)/span
        end = lift*abs(x/half)**5
        z = edge+(peak-edge-47)*(1-t)**1.38+end*(.245+.755*t)
        return x,y,z

    count = round(2*half/23.5)
    _gable_skin(m,point,half,span,count,8 if wide else 9,raised=wide)
    _ridge(m,point,half,peak,44 if wide else 35)
    _return(m,point,half,wall,bottom,wide)
    _eave_band(m,point,half,wall,bottom,wide)


def _eave_band(m, point, half, wall, bottom, wide):
    """Board up the curved gap between the flat tie beam and the tile bed."""
    width = half-(19 if wide else 10)
    depth = wall-8
    for s in HANDS:
        with m.at(angle=pi if s>0 else 0):
            for i in range(18):
                a,b = (width*(j/9-1) for j in (i,i+1))
                high = [point(x,depth)[2]-7 for x in (a,b)]
                m.solid(WOOD,[(x,y,z) for top in (False,True)
                            for x,y,z in ((a,-depth-6,high[0] if top else bottom),
                                          (b,-depth-6,high[1] if top else bottom),
                                          (b,-depth+6,high[1] if top else bottom),
                                          (a,-depth+6,high[0] if top else bottom))])
            m.box(WOOD,0,-depth-5,bottom+1,2*width+6,14,13,hit=True)
            for sign in HANDS:
                for reach in (.32,.78):
                    pos = sign*width*reach
                    z = point(pos,wall)[2]-13
                    m.box(WOOD,pos,-depth-5,bottom+7,13,18,z-bottom)
                    m.box(WOOD,pos,-depth-9,z-4,43,23,9)
                    if wide:
                        m.beam(WOOD,(pos,-depth-9,bottom+16),
                               (pos,-depth-28,z-3),9,8)


def _vent(m):
    """Six vent bays above the hipped workshop. The old hip beds the lower sill."""
    for sign in HANDS:
        with m.at(angle=pi if sign>0 else 0):
            m.box(DRY,0,-51,457,254,12,49)
            for x in (-123,-82,-41,0,41,82,123):
                m.box(WOOD,x,-53,461,10,13,95)
                m.box(WOOD,x,-56,539,19,19,9)
            for z in (491,540):
                m.box(WOOD,0,-54,z,276,19,10)
            for z in range(505,541,9):
                m.box(WOOD,0,-52,z,243,8,3.7)
            for n in range(-14,15):
                m.box(WOOD,n*8.1,-56,498,2.7,4,46)
            m.box(LIME,120,0,454,12,106,94)
            m.box(WOOD,125,0,493,10,113,7)
            m.box(WOOD,127,0,537,10,112,10)
            m.box(WOOD,126,0,501,6,7,39)
    m.hull(0,0,457,256,113,91)


def _skirt(m, half, span):
    """Four shallow hips under the much steeper two-faced upper pitch."""
    def point(t, side, u):
        a = 248+(half-248)*t
        b = 184+(span-184)*t
        x,y = ((u*a,-b),(a,u*b),(-u*a,b),(-a,-u*b))[side]
        if side==0:
            # Recess the rain edge over the flight link. Fade the cut
            # before the outer run of rafters turns up at either hip.
            y += 2.25*flight_setback(x)*max(0,2*t-1)
        crown = 1108+95*(1-t)**1.55
        curl = max(0,1-(1-abs(u))*(a,b)[side%2]/165)
        return x,y,crown+(6+56*t)*curl**2.3

    steps, div = 6, 20
    rings = [[point(j/steps,side,2*i/div-1) for side in range(4) for i in range(div)]
             for j in range(steps+1)]
    skin(m,rings)
    for side in range(4):
        length = (half,span)[side%2]*2
        count = round(length/23)
        for j in range(steps):
            a,b = j/steps,(j+1)/steps
            m.beam(TILE,point(a,side,-1),point(b,side,-1),16 if j==steps-1 else 23,18,hit=True)
            lo,hi = (abs(point(t,side,1)[side%2]) for t in (a,b))
            for i in range(1,count):
                run = length*(i/count-.5)
                start = max(abs(run),lo)
                if hi-start<.75:
                    continue
                t = a+(b-a)*(start-lo)/(hi-lo)
                p,q = point(t,side,run/start),point(b,side,run/hi)
                barrel(m,p,q)
                if not i%2:
                    m.beam(DRY,(*p[:2],p[2]-17),(*q[:2],q[2]-17),7,12)
            lanes = ceil(2*hi/67)
            for lane in range(lanes):
                u = (lane*2+1)/lanes-1
                p,q = list(point(a,side,u)),point(b,side,u)
                p[side%2] = q[side%2]
                m.beam(None,(*p[:2],p[2]-6),(*q[:2],q[2]-6),2*hi/lanes+1,15)
        eave_trim(m,point,side,count)
    # Continuous ring below the raised gable. The ends frame the loft
    # opening and overlap the seat on the four hips.
    for hand in HANDS:
        m.box(WOOD,0,hand*185,1185,516,25,24,hit=True)
        m.box(WOOD,hand*249,0,1182,21,389,28,hit=True)
        for x in (-214,-111,0,111,214):
            m.box(WOOD,x,hand*199,1201,32,32,12)
            m.box(WOOD,x,hand*200,1210,15,48,13)
            m.box(WOOD,x,hand*217,1221,48,13,12)
        m.box(WOOD,0,hand*215,1231,512,13,14)
        m.box(WOOD,0,hand*196,1239,519,46,13)
        for i in range(-15,16):
            m.box(WOOD,i*15,hand*195,1211,4,11,31)


def screens(m, half):
    """Reed screens on the upper veranda. One drawn low against sea glare."""
    width = half-182
    for hand, height in ((-1,138),(1,73)):
        with m.at(hand*(half+94)/2,-21):
            top = 330
            low = top-height
            m.box(WOOD,0,0,top-10,width+16,14,12)
            count = round((height-15)/5.2)
            pitch = (height-15)/count
            for j in range(count):
                z = low+6+pitch*j
                m.box(DRY,0,0,z,width,3,pitch-.65)
            for i in (-5,-2,2,5):
                m.box(WOOD,i*width/12,0,low,2.7,4.8,height)
            m.hull(0,0,low-7,width,9,height+7)
            # Wind the spare length around the spindle. Lash the ends.
            with m.at(angle=pi/2):
                r = 8 if hand<0 else 11
                w = width/2
                m.turned(WOOD,0,0,low,[(4,-w-11),(4,w+11)],10,True)
                m.turned(DRY,0,0,low,[(r,-w),(r,w)],14,True)
                for sign in HANDS:
                    u = sign*width*5/12
                    m.turned(WOOD,0,0,low,[(r+.9,u-2.2),(r+.9,u+2.2)],14,True)


def build(m, x, y, peak):
    if m.stem=='SM_Kit_D1_01':
        _pitched(m,x,y+47,y,370,388,peak,38)
    elif m.stem=='SM_Kit_D1_02':
        roof(m,x,y+47,388,525,.65,40,fitted=True)
        _vent(m)
        roof(m,174,92,551,peak,1-115.5/174,14,fitted=True,raised=True)
    elif m.stem=='SM_Kit_D1_07':
        _skirt(m,x,y+47)
        _pitched(m,277,232,191,1197,1257,peak,60,wide=True)
    else:
        raise ValueError(m.stem)
