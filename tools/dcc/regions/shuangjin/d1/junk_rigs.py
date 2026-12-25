"""Unstayed working lugs, running rigging and house colours on the D1 junks.

Two different states are important at sea level. A reef collects whole
panels at the boom. The open battens above pivot into a fan around the
mast. A top and bottom block keep the sail under control at the berth.
The gaskets, battens and their parrels are fixed. The panel edges share
their cut and their wind weights on the lining and weather face.
"""
from math import ceil, cos, pi, sin, tau

from mathutils import Vector

from build_shuangjin_vessels import CORD, SAIL
from build_shuangjin_world_infra import SIDES
from .junk_hulls import BLACK, CEDAR, GOLD, INDIGO, IVORY, TEAK, VERMILION
from .wharf_cloth import bolt

REED = ('StreetDressingClamp',(.762,.515,.982,.737))
BAST = ('StreetDressingClamp',(.517,.52,.726,.736))
PATCH = ('StreetDressingClamp',(.276,.053,.461,.45))


class _Sailcloth:
    """Share the shore loft's two-sided, hemmed sail cut with PortMesh."""
    def __init__(self,mesh):
        self.mesh = mesh
        self.points = mesh.points
        self.weights = mesh.wind

    def face(self,mat,ids,uv=None):
        self.mesh.face(ids,mat,uv)


def _line(m,path,radius,sides=7):
    """Keep the three strands on the long axis of the rope at every turn."""
    start = len(m.uvs)+2*sides
    rings = m.tube(BAST,path,radius,sides)
    along = .52
    across = tau*radius*.0036/sides
    for i,(a,b) in enumerate(zip(rings,rings[1:])):
        length = (m.verts[a[0]]-m.verts[b[0]]).length
        du = min(.205,length*.0036)
        if along+du>.729:
            along = .52
        for k in range(sides):
            v = .377+across*(k-sides*.5)
            p = start+4*(i*sides+k)
            m.uvs[p:p+4] = [(along,v),(along,v+across),
                              (along+du,v+across),(along+du,v)]
        along += du


def _lift(m,a,b,drop,r=1.69,steps=6):
    steps = max(steps,ceil((Vector(b)-Vector(a)).length/153))
    path = []
    for j in range(steps+1):
        t = j/steps
        x,y,z = (u+(v-u)*t for u,v in zip(a,b))
        path.append((x,y,z-4*drop*t*(1-t)))
    _line(m,path,r)


def _knot(m,x,y,z,r,mat=BAST):
    m.tube(mat,[(x,y,z-4),(x,y,z+4)],r,10)


def _flag(h,x,top,hand,second):
    """Two flying streamers from a bound hoist with a split fly."""
    m = h.m
    second = int(second)
    wide = (198,150,213,168)[h.n-1]*(.63 if second else 1)
    tall = wide*(.28 if second else .37)
    z = top-18
    # The jack and the second mast take the same quartering breeze.
    # Keep both tails on the same side even when the short lug is forward.
    for i in range(2):
        depth = tall*(.51 if i==0 else .41)
        def point(u,v):
            wave = 2.06*pi*u+.58*(v+i)
            reach = wide*u*(1-.126*abs(v-i)*u*u-.048*i)
            return (x-6-.64*reach, hand*5-.727*reach+u*15*sin(wave),
                    z-i*tall*.55-depth*v-u*(11-13*cos(.79*wave)))
        def cloth(a,b):
            if a<2 or b==0 and i==0 or b==5 and i==1:
                return PATCH
            if a in (6,7) and b==(2+i):
                return REED
            return INDIGO if h.n!=2 or not second else REED
        def free(u,v):
            return .79*u**1.52,h.n*.18,.81,.89
        bolt(_Sailcloth(m),(18,6),point,cloth,free=free,gauge=.64)
        # Stitch the hoist to the jack by two grommets per streamer.
        a,b = point(0,0),point(0,1)
        m.tube(CORD,[a,b],1.5,6)
        for p in (a,b):
            m.tube(BAST,[(x,0,p[2]),p],2.4,7)


def _standing(h,x,top,side,second):
    m,b = h.m,h.beam
    radius = b*(.023 if second else .033)
    # Taper the mast from a reinforced foot, above which sit the
    # hoops carrying the basket blocks and the topmast pennants.
    m.tube(TEAK,[(x,0,h.deck),(x,0,h.deck+28),(x,0,top-67),(x,0,top-9)],
           [radius*1.18,radius,radius*.54,radius*.49],14)
    m.block((x,0,(top+h.deck)/2),(2*radius,2*radius,top-h.deck))
    m.tube(GOLD,[(x,0,top-13),(x,0,top-8),(x,0,top)],
           (radius*.64,radius*.58,radius*.15),12)
    for dz in (19,33,52):
        _knot(m,x,0,h.deck+dz,radius*1.19,BLACK if dz==33 else BAST)
    for dz in (28,77,125):
        _knot(m,x,0,top-dz,radius*.72,VERMILION if dz!=77 else GOLD)
    for s in SIDES:
        y = s*radius*1.37
        m.box(TEAK,(x,y,h.deck+25),(32,12,55),1.)
        for sign in SIDES:
            m.beam(TEAK,(x+sign*43,y,h.deck+1),(x+sign*7,y,h.deck+42),10)
        m.tube(GOLD,[(x,y,h.deck+32),(x,s*(abs(y)+8),h.deck+32)],3.4,9)
    # On the side away from the lug, serve two shrouds from the
    # hounds to a pair of pins. Ratlines stop short of the last taper.
    _flag(h,x,top,side,second)
    if second:
        # The small spar is free standing. A side shroud here cuts the
        # main lug when the short sail is carried aft of the working mast.
        _lift(m,(x,0,top-83),(0,0,h.top-106),22,1.78,9)
        return
    head = Vector((x,0,top-116))
    feet = []
    for sign in SIDES:
        u = x+sign*b*.236
        t = u/h.half
        y = -side*h.breadth(t)*.906
        z = h.rail(t)
        low = Vector((u,y,z))
        feet.append(low)
        m.tube(TEAK,[(u,y,z-26),(u,y,z+25)],5.3,9)
        _knot(m,u,y,z+15,7.1)
        _lift(m,head,low,0,1.85,1)
    for j in range(int((top-h.deck-326)/41)):
        t = (45+j*41)/(top-116-feet[0].z)
        _line(m,[p.lerp(head,t) for p in feet],1.18,6)


def _basket(m,centre,r):
    """Twin cheeks with a visible sheave between, and iron journals."""
    x,y,z = centre
    m.tube(GOLD,[(x,y-r*.37,z),(x,y+r*.37,z)],r*.92,14)
    for s in SIDES:
        m.tube(TEAK,[(x,y+s*r*.32,z),(x,y+s*r*.65,z)],r*1.14,14)
    m.tube(BLACK,[(x,y-r*.8,z),(x,y+r*.8,z)],r*.32,9)


class _Lug:
    def __init__(self,h,x,top,width,foot,high,panels,packed,hand):
        self.h,self.m,self.x = h,h.m,x
        self.top,self.width,self.foot = top,width,foot
        self.high,self.panels,self.packed = high,panels,packed
        self.hand = hand
        self.second = x!=0
        self.radius = 3.88 if self.second else 5.24
        self.y = hand*h.beam*(.046 if self.second else .065)
        self.pitch = self.radius*2.46

    def spar(self,t,j):
        """Keep the foot long. Swing the peak in towards the jack."""
        p,n,w = self.packed,self.panels,self.width
        f = max(0,j-p)/(n-p)
        # The head tapers at both ends. The belly is broadest above
        # the third batten, where the outer curve changes direction.
        tail = -.613+.122*f*f-.054*sin(pi*f)
        head = .387-.138*f*f+.042*sin(pi*f)
        if self.second:
            tail += .123
            head += .123
        a = self.x+w*((1-t)*tail+t*head)
        z = self.foot+min(j,p)*self.pitch
        z += (self.high-self.foot-p*self.pitch)*f*(.697+.303*t)
        z += w*(.049+.009*self.h.n)*(t-.51)
        return Vector((a,self.y,z))

    def _batten(self,j):
        m = self.m
        at = lambda u:self.spar(u,j)
        r = self.radius if j in (0,self.panels) else self.radius*.702
        m.tube(TEAK if j%3 else CEDAR,[at(-.022),at(1.022)],r,10)
        for t in (0,.264,.735,1):
            w = 4.6/self.width
            m.tube(BAST,[at(t-w),at(t+w)],r*1.28,8)
        for t in (-.013,1.013):
            m.tube(VERMILION if j%2 else BLACK,[at(t-.004),at(t+.004)],r*1.12,8)
        a,b = at(0),at(1)
        t = (self.x-a.x)/(b.x-a.x)
        v = self.h.beam*(.036 if self.second else .047)
        around = [at(t-v/self.width)]
        for i in range(9):
            theta = pi*i/8
            around.append((self.x-v*cos(theta),-self.hand*v*sin(theta),at(t).z+.8))
        around.append(at(t+v/self.width))
        _line(m,around,1.82)

    def _panel(self,j):
        n = self.h.n
        short = j<self.packed
        cols = 16 if self.second else 28
        rows = 5 if short else 6
        width = self.width
        hand = self.hand
        def point(t,v):
            p = self.spar(t,j).lerp(self.spar(t,j+1),v)
            belly = sin(pi*v)
            ripple = cos(3*pi*t+.33*j)*.14+.073*sin(14*pi*t+.74*j+v)
            if short:
                # Reef to the outside. The bundle must clear the bamboo,
                # the loops of cord and the jaws of the parrel behind it.
                belly = belly**.71
                depth = self.radius*(4.18 if j%2 else 4.53)
                fall = self.radius*3.23
            else:
                depth = width*(.025 if self.second else .023)
                fall = width*.006
            p.y += hand*depth*belly*(.822+.178*sin(pi*t)+ripple)
            p.z -= fall*belly*(1+ripple)
            return p
        def swatch(i,k):
            # Woven lower panels, replaced bolt, a seam picked out at
            # each leech. The second sail is often in lighter new cloth.
            hue = (REED,REED,REED,SAIL)[n-1]
            if self.second:
                hue = (SAIL,SAIL,REED,REED)[n-1]
            if i in (0,cols-1):
                return INDIGO if n in (1,4) else IVORY
            if k==0 and j in (0,self.packed):
                return INDIGO if n==4 else PATCH
            if not self.second and j==max(1,self.panels-3):
                if 3+n<=i<=4+n and k in (1,2,3):
                    return SAIL if n!=4 else REED
            if short and j==0:
                return REED
            return hue
        def free(t,v):
            strength = .115 if short else .54
            strength *= sin(pi*t)*sin(pi*v) if 0<v<1 and 0<t<1 else 0
            return strength,n*.18,.92,.84
        bolt(_Sailcloth(self.m),(cols,rows),point,swatch,free=free,
             gauge=.54,repeats=(4 if self.second else 7,1 if short else 2))

    def raise_sail(self):
        h,m,x = self.h,self.m,self.x
        _standing(h,x,self.top,self.hand,self.second)
        for j in range(self.panels+1):
            self._batten(j)
            if j < self.panels:
                self._panel(j)
        # Peak lift, tack and running sheets. Keep the thread of the
        # block outside the cloth while the upper battens fan open.
        head = (x,self.hand*10,self.top-86)
        _basket(m,head,9 if self.second else 12.5)
        m.beam(TEAK,(x,0,head[2]),(x,head[1],head[2]),11)
        for t in (0,1):
            _line(m,[self.spar(t,j) for j in range(self.panels+1)],1.83)
            _lift(m,self.spar(t,self.panels),head,4,1.53)
            _lift(m,self.spar(t,0),(x,0,self.foot-.128*self.width),6,1.75)
        for t in (.264,.735):
            _lift(m,self.spar(t,0),self.spar(t,self.packed),1,1.5)
        for t in (-.016,1.016):
            # The tensioned line abaft each end gathers the creasing
            # bays, and forks out to the end of every working batten.
            v = self.spar(t,0)
            reach,throw = (1.12,3.18) if self.second else (1.173,4.19)
            point = (x+(v.x-x)*reach,self.y*throw,self.foot-57)
            _lift(m,v,point,2,1.26)
            for j in range(self.packed+1,self.panels+1,2):
                _lift(m,self.spar(t,j),point,6,1.18)
            _lift(m,point,(x,0,self.foot-142),7,1.55)


def set_rig(h):
    l,z = h.length,h.top
    # width, height of the boom and head, panels and reefs taken in
    width,foot,peak,rows,folds = (
        (.592,.338,.504,7,5),
        (.513,.359,.855,7,1),
        (.567,.301,.874,8,1),
        (.524,.372,.753,7,3),
    )[h.n-1]
    _Lug(h,0,z,width*l,foot*z,peak*z,rows,folds,-1).raise_sail()
    if h.n!=1:
        s,width,top,foot,peak,rows,folds = (
            (-.245,.276,.788,.505,.802,4,2),
            (.301,.281,.714,.346,.792,5,1),
            (-.257,.283,.769,.448,.84,5,1),
        )[h.n-2]
        alt = top*z
        _Lug(h,l*s,alt,l*width,foot*alt,peak*alt,rows,folds,1).raise_sail()
