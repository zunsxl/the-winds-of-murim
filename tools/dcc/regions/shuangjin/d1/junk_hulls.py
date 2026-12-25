"""Strakes, quarter galleries and carved eyes of the four D1 cargo junks.

Measure stations from the centre, with -1 at the wide transom and +1 at
the stem. The outside of a fitted plank, including its edge rounds, stays
inside the original beam. Keep the fore and aft fairleads on both sides.
"""
from math import cos, sin, tau

from build_shuangjin_world_infra import SIDES, cell

TEAK = 'TimberWrap'
VERMILION = cell('JoineryClamp',0,2)
BLACK = cell('StreetDressingClamp',3,3)
GOLD = cell('StreetDressingClamp',2,3)
INDIGO = ('StreetDressingClamp',(.043,.019,.211,.155))
IVORY = ('StreetDressingClamp',(.273,.021,.47,.436))
PINE = ('TradeClamp',(.015,.835,.239,.914))
CEDAR = ('JoineryClamp',(.902,.177,.982,.235))
SLATE = ('TradeClamp',(.28,.785,.463,.96))


def colours(h):
    """Broad bulwark, narrow water stripe and scarf of the stem."""
    return ((INDIGO,VERMILION,VERMILION), (VERMILION,BLACK,INDIGO),
            (BLACK,VERMILION,VERMILION), (SLATE,INDIGO,IVORY))[h.n-1]


def _course(m, mat, rings, phase):
    """Plane each board along the hull, turning the grain at the transom.

    Wrap on measured lengths. On an atlas, take one uninterrupted strip
    between ribs and set the cut end at a different point on each plank.
    """
    rows = [m.points(ring) for ring in rings]
    m.face(rows[0][::-1],mat)
    m.face(rows[-1],mat)
    along = phase
    for i,(a,b) in enumerate(zip(rows,rows[1:])):
        points = m.verts
        run = (points[a[0]]-points[b[0]]).length
        for j in range(len(a)):
            across = (points[a[j]]-points[a[j-1]]).length
            if isinstance(mat,tuple):
                l,t,r,d = mat[1]
                width = min(.0038*run,.996*(r-l))
                edge = min(.0019*across,.496*(d-t))
                u = l+(r-l-width)*((phase+i*.34549+j*.65)%1)
                v = 1-.5*(t+d)
                uv = [(u,v-edge),(u,v+edge),(u+width,v+edge),(u+width,v-edge)]
            else:
                u,v = phase+.418*j,along*.0042
                edge,length = across*.0042,run*.0042
                uv = [(u,v),(u+edge,v),(u+edge,v+length),(u,v+length)]
            m.face([a[j-1],a[j],b[j],b[j-1]],mat,uv)
        along += run


def _point(h,side,t,v,depth):
    """v is a fraction of freeboard, depth a fraction of the local half beam."""
    return (t*h.half-(t*5 if abs(t)==1 else 0),
            side*h.breadth(t)*(.885+.051*v+depth), h.rail(t)*v)


def _plank(h,side,ts,low,high,outer,mat,*,inset=-.013,edge=.004):
    # Start the edge round just inside the outside corner. Reverse
    # the sections on the port side to keep both long faces outward.
    section = ((low,inset),(low,outer-edge),(low+.005,outer),
               (high-.005,outer),(high,outer-edge),(high,inset))[::side]
    rings = [[_point(h,side,t,v,d) for v,d in section] for t in ts]
    _course(h.m,mat,rings,low*77+side)


def strakes(h,side,ts):
    """The gunwale, wale, tar line and seven courses on one side."""
    m = h.m
    body,water,_ = colours(h)
    mats = (
        (TEAK,TEAK,CEDAR,TEAK,TEAK,body,body),
        (TEAK,CEDAR,TEAK,CEDAR,TEAK,body,body),
        (TEAK,TEAK,TEAK,TEAK,TEAK,INDIGO,body),
        (TEAK,TEAK,CEDAR,CEDAR,TEAK,body,body),
    )[h.n-1]
    for j,mat in enumerate(mats):
        _plank(h,side,ts,(j+.014)/7,(j+.986)/7,.034+.003*(j%2),mat)
    for l,r,d,mat in ((.042,.093,.046,BLACK),(.291,.342,.056,TEAK),
                      (.57,.629,.049,water),(.672,.695,.043,GOLD),
                      (.933,.952,.043,GOLD),(.954,1.038,.062317,TEAK)):
        _plank(h,side,ts,l,r,d,mat,inset=-.052 if r>1 else .02)
    # Nails on the through frames are on the battens. The deck nails
    # are upturned at the raised scarf beyond each line socket.
    for i in range(2,len(ts)-1,2):
        t = ts[i]
        for v,d,mat in ((.316,.056,BLACK),(.833,.035,GOLD)):
            a,b = (_point(h,side,t,v,d+offset) for offset in (-.017,.006))
            m.tube(mat,[a,b],1.64 if v>.5 else 1.9,7)
    for t in (-.923,-.53,-.35,-.16,.16,.35,.53):
        a,b = (_point(h,side,t,v,d) for v,d in ((.37,.033),(.961,.044)))
        m.beam(TEAK,a,b,(6.7,7.4))


def _eye(h,side):
    """A sighting eye let into the painted cheek in front of the fairlead."""
    m = h.m
    t = .887
    z = h.rail(t)*.62
    x = h.half*t
    def point(dx,dz,depth):
        s = (x+dx)/h.half
        base = (z+dz)/h.rail(s)
        return _point(h,side,s,base,depth)
    # Lay the boss and its two concentric rims along the raked planks.
    # Project every vertex separately to avoid a flat disc at the stem.
    r = h.beam*.058
    def boss(radius,d1,d2,mat,du=0,dv=0):
        rings = []
        for scale,d in ((1,d1),(1,d2-.009),(.94,d2)):
            ring = [point(du+cos(a)*radius*scale,dv+sin(a)*radius*scale,d)
                    for a in (k*tau/24 for k in range(24))]
            rings.append(ring[::-side])
        m.loft(rings,mat)
    boss(r*1.35,.018,.061,colours(h)[2])
    boss(r*1.21,.054,.083,TEAK)
    boss(r*1.09,.074,.095,GOLD)
    ivory_paint = ('StreetDressingClamp',(.051,.845,.442,.939))
    boss(r,.086,.105,ivory_paint)
    boss(r*.71,.096,.114,BLACK,2,-1)
    boss(r*.19,.105,.128,ivory_paint,6,4)
    # Tapered carved brow and tail, with a narrow second line below.
    for s in (-1,1):
        curve = [point(dx*r,s*dy*r,.056) for dx,dy in
                 ((-2.49,.38),(-1.9,.66),(-1.2,1.18),(-.38,1.38),
                  (.25,1.36),(1.08,1.17),(1.34,.98))]
        m.tube(VERMILION if s>0 else GOLD,curve,[1.0,2.4,3.7,3.4,3.5,2.5,1.4],8)


def _transom(h):
    """Stern fascia, inset cassettes, raised timber ends and tiller head."""
    b,m = h.beam,h.m
    height = h.rail(-1)
    width = h.breadth(-1)
    x = -h.half
    paint,_,edge = colours(h)
    # A framed fan rising towards the two ends of the transom.
    def at(u,v,back):
        return (x+back,width*u,height*(.998+v)+29*u*u)
    for j in range(7):
        left,right = (j-3.5)/3.82,(j-2.5)/3.82
        c = (left+right)*.5
        y = c*width
        z = height*1.085+29*c*c
        m.box(paint,(x+12,y,z-11),(16,(right-left)*width-.48,height*.34),1.2)
        m.box(edge if j==3 else TEAK,(x+4,y,z),(4,(right-left)*width-5,height*.142),.9)
        m.box(GOLD,(x+1.78,y,z),(1.9,6,6),.41)
        if j in (0,6):
            m.box(TEAK,(x+17,y,height*.99),(17,17,height*.76),2)
            m.box(edge,(x+17,y,height*1.365),(20,20,8),1.1)
    for v,mat,r in ((.005,TEAK,6.5),(.167,GOLD,2.8),(.218,TEAK,7)):
        m.tube(mat,[at(i/10,v,10) for i in range(-9,10)],r,9)
    # One hinged stock inside the transom. The mooring bit at -.7
    # stays clear of the raised tiller, including on the shorter hull.
    m.tube(TEAK,[(x+42,0,h.deck),(x+42,0,height+13),(x+42,0,height+22)],
           [b*.037,b*.029,b*.022],12)
    m.tube(BLACK,[(x+42,0,height-10),(x+42,0,height+4)],b*.034,12)
    m.beam(TEAK,(x+43,0,height+11),(x+130,21,height+41),(11,13))
    m.tube(GOLD,[(x+98,13,height+30),(x+126,20,height+40)],7.9,10)
    m.block((x+12,0,height*1.073),(22,width*1.8,height*.389))


def _stem(h):
    """Turn a solid prow over the two sheers. The forefoot stays in the keel."""
    m = h.m
    paint = colours(h)[2]
    end = h.rail(1)
    w = h.breadth(1)
    spine = [(h.half-14,0,6),(h.half-13,0,end*.82),
             (h.half-12,0,end+24),(h.half-28,0,end+63)]
    m.tube(TEAK,spine,[12,11,10,9],10)
    m.beam(paint,(h.half-27,0,end+51),(h.half-34,0,end+71),(15,15))
    m.box(GOLD,(h.half-34,0,end+72),(17,17,5),1.5)
    for side in SIDES:
        curve = []
        for i in range(12):
            f = i/11
            t = .819+.154*f
            y = h.breadth(t)*(.94-.79*f**5)
            curve.append((t*h.half,side*y,h.rail(t)-2+58*f**2))
        for dz,r,mat in ((-12,7,paint),(0,5,TEAK),(5,1.8,GOLD)):
            m.tube(mat,[(x,y,z+dz) for x,y,z in curve],r,9)
        m.beam(TEAK,(h.half-36,side*w*.62,end*.9),
               (h.half-32,side*w*.62,end+29),(12,10))
    m.block((h.half-21,0,end+26),(30,26,81))


def finish(h):
    for s in SIDES:
        _eye(h,s)
    _transom(h)
    _stem(h)

def end_board(h,sign):
    """Board the open end of the hold before placing the transverse rails."""
    m = h.m
    height,w = h.rail(sign),h.breadth(sign)
    paint,_,trim = colours(h)
    rows = (TEAK,TEAK,CEDAR,TEAK,paint,TEAK,paint,CEDAR)
    bottom = -h.draft*.32
    step = (height-bottom)/len(rows)
    x = sign*(h.half-11)
    m.box(TEAK,(x-7*sign,0,(bottom+height)/2),(16,w*1.54,height-bottom))
    for j,mat in enumerate(rows):
        z = bottom+(j+.5)*step
        width = w*(.855+.1*(j+.5)/len(rows))
        # The long grain of each board runs athwartships. The end
        # paint is on timber, so use the blue board rather than linen.
        corners = ((-6.2,-step*.5),(-6.2,step*.5),(6.2,step*.5),(6.2,-step*.5))
        rings = [[(x+dx,y,z+dz) for dx,dz in corners] for y in (-width,width)]
        stock = SLATE if mat==INDIGO else PINE if mat==CEDAR else mat
        _course(m,stock,rings,.37*j)
        if j in (0,4,6):
            m.box(BLACK if not j else GOLD,(x+sign*6.2,0,z-step*.428),
                  (2,width*1.96,3),.46)
    for y in (-w*.82,0,w*.82):
        outer = sign*(h.half-4.5)
        m.box(TEAK if y else trim,(outer,y,height*.465),(8.8,12,height*1.07),1)
        for i in range(4):
            z = height*(.09+i*.239)
            m.tube(GOLD,[(outer,y,z),(outer+sign*4.5,y,z)],1.8,8)


def thwart(h,sign):
    """Low bench with two sawn knees in the last space aft of a fairlead."""
    t = sign*.84
    x = h.half*t
    w = h.breadth(t+sign*.046)*.80
    z = h.deck+39
    m = h.m
    for s in SIDES:
        m.box(TEAK,(x,w*s*.72,h.deck+20),(28,13,40),1.4)
    for i in (-1,1):
        m.box(CEDAR,(x+i*10,0,z),(19.4,w*2,6),1.2)
    m.block((x,0,h.deck+21),(37,w*1.8,42))
