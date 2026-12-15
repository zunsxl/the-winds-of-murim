"""ART-027/031. Waterline-rooted, moored Shuangjin craft; +X is the bow.

Run with Blender 5.2 -b --factory-startup --python-exit-code 1 -P this.py.
Pass -- --render for CPU Cycles sheets. No placement or legacy prop exports.
"""
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from build_shuangjin_world_infra import PortMesh, SIDES, WOOD, cell, port, run, sj

CANVAS = 'VesselsCanvasClamp'
SAIL = (CANVAS, (.012,.512,.488,.988))
BAMBOO = (CANVAS, (.512,.512,.988,.735))
CORD = (CANVAS, (.512,.886,.988,.988))
PLANK = (CANVAS, (.012,.012,.988,.488))
BRAID = cell('TradeClamp',2,3)
CHEST = cell('TradeClamp',0,3)
BUNDLE = cell('TradeClamp',1,3)
SACK = cell('TradeClamp',3,2)


def spiral(m,x,y,z,r,turns=3):
    """A working coil, laid flat with a free tail rather than a stack of hoops."""
    path = []
    for i in range(turns*24+1):
        angle = i*math.tau/24
        radius = r*(.32+.68*i/(turns*24))
        path.append((x+radius*math.cos(angle),y+radius*math.sin(angle),z))
    path.append((x+r*.91,y+r*.67,z))
    m.tube(CORD,path,.077*r,6)


def line(m,a,b,sag,radius=1.25):
    path = []
    for i in range(11):
        t = i/10
        x,y,z = (u+(v-u)*t for u,v in zip(a,b))
        path.append((x,y,z-4*sag*t*(1-t)))
    m.tube(CORD,path,radius,6)


def bollard(m,x,z,deck,b):
    radius = b*.027
    m.tube(WOOD,[(x,0,deck-2),(x,0,z+radius),(x,0,z+1.8*radius)],
           (radius*1.25,radius,radius*.86),12)
    m.tube(WOOD,[(x,-radius*2,z-radius*1.6),(x,radius*2,z-radius*1.6)],radius*.36,9)
    # Three continuous turns centred on the catalog's LineA/B pin.
    turns = [(x+1.1*radius*math.cos(t),1.1*radius*math.sin(t),z+radius*(i-24)/38)
             for i in range(49) for t in (i*math.pi/8,)]
    m.tube(BRAID,turns,.205*radius,7)
    m.block((x,0,(z+deck)/2),(radius*2,radius*2,z-deck+radius*2))


class Hull:
    """One continuous keel-to-gunwale shell with a recessed, returned inner face.

    The transverse frame is concave at the open hold. Two end caps close the
    transoms; all the raised rubbing strakes ride outside a watertight skin.
    """
    def __init__(self,m):
        self.m = m
        self.kind = m.row['category']
        self.n = m.variant
        self.length,self.beam,_ = m.row['spanCm']
        self.draft = -m.row['boundsCm'][2]
        self.top = m.row['boundsCm'][5]
        self.large = self.kind in ('Merchant','Junk')
        self.deck = self.beam*(.137 if self.large else .058)
        self.half = self.length/2
        # Distinct working profiles: squared scow, fine fishing bow, bluff stern.
        self.stern,self.bow,self.lift = {
            'Merchant':(.56,.17,.28), 'Junk':(.62,.22,.32), 'Fishing':(.42,.13,.19),
            'Sampan':(.34,.19,.16), 'Utility':(.58,.46,.13)}[self.kind]

    def breadth(self,t):
        end = self.bow if t>0 else self.stern
        return self.beam*(.5-(.5-end*.5)*abs(t)**(2.1+.34*self.n))

    def rail(self,t):
        rake = self.lift if t<0 else self.lift*(.55+.085*self.n)
        return self.beam*((.258 if self.large else .213)+rake*abs(t)**3)

    def frame(self,t):
        x = t*self.half
        w = self.breadth(t)
        top = self.rail(t)
        z = -self.draft*(1-.65*t**4)
        # Starboard half from broad flat bottom to the inner foot of the ribs.
        profile = [(.26*w,z),(.53*w,z+.1*abs(z)),(.73*w,z*.66),(.885*w,0),
                   (.975*w,top*.82),(w,top),(.899*w,top),(.816*w,self.deck-2)]
        return [(x,side*y,h) for side in (1,-1) for y,h in profile[::side]]

    def build(self):
        m,b = self.m,self.beam
        ts = [i/20 for i in range(-20,21)]
        rings = [self.frame(t) for t in ts]
        rows = [m.points(r) for r in rings]
        m.face(rows[0][::-1],PLANK)
        m.face(rows[-1],PLANK)
        for i,(a,c) in enumerate(zip(rows,rows[1:])):
            # Follow the sheer with horizontal strakes, not vertical end grain.
            # Four butt-jointed plank lengths sample only the upper atlas half.
            for j in range(16):
                face = [a[j-1],a[j],c[j],c[j-1]]
                if 1<=j<=5 or 11<=j<=15:
                    uv = []
                    for k,idx in enumerate(face):
                        p = m.verts[idx]
                        t = p.x/self.half
                        v = (p.z+self.draft)/(self.rail(t)+self.draft)
                        uv.append((.015+.097*(i%10+(k>=2)),.514+.468*v))
                    m.face(face,PLANK,uv)
                else:
                    m.face(face,WOOD)
        for i in range(0,40,10):
            # Four tapered envelopes follow the waterline instead of blocking
            # empty space beside the narrowing ends with a single large box.
            # Keep only the hard chines: near-coplanar sheer points can make
            # the FBX convex triangulation fold at float precision.
            m.hulls.append([row[j] for row in (rings[i],rings[i+10]) for j in (0,2,5,10,13,15)])
        for s in SIDES:
            for j in range(3 if self.large else 2):
                # The rail cap is inset to the catalog beam. A thinner wale
                # and a contrasting caulk strip mark the loaded waterline.
                f = (1,.38,.075)[j]
                # Carry the wale just outside the planks rather than burying
                # the seam in the flare. Keep it inside the maximum beam.
                path = [(t*self.half*.988,s*self.breadth(t)*(.96,.94,.9)[j],self.rail(t)*f) for t in ts]
                m.tube(WOOD if j==0 else BRAID,path,b*(.019,.014,.008)[j],9)
            for i in range(2,40,3 if self.large else 4):
                t = ts[i]
                w = self.breadth(t)
                m.beam(WOOD,(self.half*t,s*w*.795,self.deck),(self.half*t,s*w*.904,self.rail(t)),b*.032)
            x = self.half*s
            w = self.breadth(s)
            m.box(WOOD,(x-s*b*.025,0,self.rail(s)*.66),(b*.05,w*1.74,self.rail(s)*.68),1.2)
        # Rib battens on both transoms and standing strakes at the waterline.
        for side in SIDES:
            w = self.breadth(side)
            for j in (-1,0,1):
                x = side*(self.half-2.5)
                m.beam(WOOD,(x,j*w*.41,-self.draft*.22),
                       (x,j*w*.72,self.rail(side)),(4, min(w*.25,9)))
        # Individual deck boards fitted to the flaring frame; no through gaps.
        count = 2*round(self.length/46)
        for i in range(count):
            a = self.length*(i/count-.5)+.12
            c = self.length*((i+1)/count-.5)-.12
            w = self.breadth(max(abs(a),abs(c))/self.half if a>=0 else a/self.half)
            m.box(WOOD,((a+c)/2,0,self.deck-1),(c-a,1.65*w,4),.42)
        self.shell_end = len(m.verts)
        for key in ('LineA','LineB'):
            x,_,z = m.row['sockets'][key]
            bollard(m,x,z,self.deck,b)
        for t in (-.82,.83):
            w = self.breadth(t+math.copysign(b*.062/self.half,t))
            m.box(PLANK,(self.half*t,0,self.rail(t)*.68),(b*.124,1.74*w,b*.035),1.2)
        m.eye = ((self.half*.52,-b/2-364,175),(self.half*.17,0,self.deck+48))
        m.inside = ((self.half*.63,b*.18,self.deck+175),(-self.half*.15,0,self.deck+20))


def cargo(h,x,y,w,d,style):
    m = h.m
    z = h.deck+1
    height = min(w,d)*(.67 if style%2 else .85)
    mat = (CHEST,SACK,BUNDLE,cell('TradeClamp',1,2))[style%4]
    m.box(mat,(x,y,z+height/2),(w,d,height),min(8,height*.21),solid=True)
    for s in SIDES:
        u = x+s*w*.31
        m.box(BRAID,(u,y,z+height/2),(2.5,d+1.2,height+1.4),.6)
    if style%2==0:
        m.box(WOOD,(x,y,z+.84*height),(w+1.7,d+1.8,3.5),.7)
    else:
        m.box(CORD,(x,y,z+height),(w,2.5,2.4),.6)


def cabin(h,center,span,width,height,arched):
    m,z = h.m,h.deck
    # Open-sided awning/cuddy. Bows are laminated above the woven panels;
    # the underside is finished and the fore and aft faces remain open.
    bays = 3+h.n%2
    for s in SIDES:
        y = s*width/2
        for j in range(bays+1):
            x = center+span*(j/bays-.5)
            m.box(WOOD,(x,y,z+height/2),(7,7,height+3),1)
        m.box(WOOD,(center,y,z+height-3),(span+16,9,11),1)
        for k in range(2 if arched else 4):
            m.box(PLANK,(center,y,z+9+14*k),(span,5,13.75),.8)
        m.block((center,y,z+height/2),(span,8,height))
    def bow(x):
        for i in range(17):
            t = i/8-1
            rise = height*(.34*(1-t*t) if arched else .18*(1-abs(t))**1.5)
            rise += (5+2*h.n)*(2*(x-center)/span)**4
            yield (x,width*t*.555,z+height+rise)
    for j in range(bays+1):
        x = center+span*(j/bays-.5)
        m.tube(WOOD,list(bow(x)),4,8)
        for s in SIDES:
            y = s*width/2
            # Stepped knees and open clerestory, with the middle bay left open.
            m.box(WOOD,(x,y,z+height-9),(15,10,7),1)
            if j<bays and (j==0 or (not arched and j==bays-1)):
                for i in range(1,6):
                    m.box(BAMBOO,(x+span*i/(bays*6),y,z+height*.61),(3,4,height*.78))
    for index in (0,4,8,12,16):
        m.tube(WOOD if index in (0,16) else CORD,
               [list(bow(center+span*(j/bays-.5)))[index] for j in range(bays+1)],2.7,7)
    for j in range(bays):
        a = center+span*(j/bays-.5)
        b = a+span/bays
        m.loft([[(a,y,va),(a,y,va+3),(b,y,vb+3),(b,y,vb)]
                for (_,y,va),(_,_,vb) in zip(bow(a),bow(b))],
               BAMBOO if arched else PLANK)
    m.block((center,0,z+height+height*.12),(span,width,height*.25))


def creel(h,x,y,r):
    z,m = h.deck+1,h.m
    m.tube(BRAID,[(x,y,z),(x,y,z+r*.55),(x,y,z+r*1.4),(x,y,z+r*1.65)],
           (r*.72,r,r*.83,r*.5),14)
    for i in range(8):
        t = i*math.pi/4
        m.tube(BAMBOO,[(x+v*r*math.cos(t),y+v*r*math.sin(t),z+k*r)
                       for v,k in ((.72,0),(1,.55),(.83,1.4),(.5,1.65))],1.1,5)
    m.tube(CORD,[(x,y,z+r*1.63),(x,y,z+r*1.73)],r*.56,12)


def sail(h,x,foot,width,offset,peak,bays):
    """Reefed fore-and-aft lug. Packed lower battens fan into working panels.

    Each batten is its own stay; only the cloth between them can breathe.
    Split the bolt at the sewn seams instead of stretching one atlas across it.
    """
    m = h.m
    hand = math.copysign(1,offset)
    radius = min(5,width*.009)
    def spar(t,j):
        fan = max(0,(j-2)/(bays-2))
        rake = .07+.022*h.n
        u = x+width*((t-.55)*(1-.19*fan)-.065*fan)
        z = foot+j*radius*2.5+width*rake*(t-.5)
        z += fan*(peak-foot-bays*radius*2.5)*(.72+.28*t)
        return u,offset,z
    for j in range(bays+1):
        r = radius if j in (0,bays) else radius*.57
        m.tube(BAMBOO,[spar(t,j) for t in (-.023,1.023)],r,10)
        for t in (0,.28,.68,1):
            m.tube(BRAID,[spar(t-.005,j),spar(t+.005,j)],r*1.23,8)
        if j==bays:
            break
        rows = []
        for k in range(7):
            v = k/6
            coords = []
            for i in range(33):
                t = i/32
                a,_,b = spar(t,j)
                c,_,d = spar(t,j+1)
                sag = math.sin(math.pi*v)*(1+.14*math.cos(16*t+j))
                fold = (1 if j%2 else -1)*radius*3.1 if j<2 else width*.019
                coords.append((a+(c-a)*v,offset+hand*fold*sag,b+(d-b)*v-sag*radius*(3 if j<2 else .6)))
            row = m.points(coords)
            rows.append(row)
            for i,p in enumerate(row):
                weight = .55*math.sin(math.pi*v)*math.sin(math.pi*i/32) if 0<k<6 and 0<i<32 else 0
                m.wind[p] = (weight,h.n/5,.92,.84)
        back = [m.points((m.verts[p].x,m.verts[p].y+.24,m.verts[p].z) for p in row) for row in rows]
        reverse = {p:q for front,rear in zip(rows,back) for p,q in zip(front,rear)}
        m.wind.update({q:m.wind[p] for p,q in reverse.items()})
        for k,(a,b) in enumerate(zip(rows,rows[1:])):
            for i in range(32):
                ids = [a[i],a[i+1],b[i+1],b[i]]
                uv = [(.016+.47*(i%8+u)/8,.02+.45*(k+v)/6) for u,v in ((0,0),(1,0),(1,1),(0,1))]
                m.face(ids,SAIL,uv)
                m.face([reverse[p] for p in ids[::-1]],SAIL,uv[::-1])
    for t in (0,1):
        m.tube(CORD,[spar(t,j) for j in range(bays+1)],1.15,6)
        line(m,(x,0,peak+width*.135),spar(t,bays),3)
        line(m,spar(t,0),(x,0,foot-width*.12),6,.95)
    for t in (.28,.68):
        line(m,spar(t,0),spar(t,2),1,1.2)


def mast(h,x,top,primary):
    m,b = h.m,h.beam
    radius = b*(.03 if primary else .021)
    m.tube(WOOD,[(x,0,h.deck),(x,0,h.deck+16),(x,0,top-9),(x,0,top)],
           (radius*1.37,radius,radius*.49,radius*.44),14)
    m.block((x,0,(top+h.deck)/2),(2*radius,2*radius,top-h.deck))
    for z in (h.deck+17,top-35,top-27):
        m.tube(BRAID,[(x,0,z),(x,0,z+6)],radius*(1.13 if z<top-50 else .7),12)
    for s in SIDES:
        # Paired shrouds lead to belaying pins on the inner rail.
        feet = []
        for sign in SIDES:
            u = x+b*sign*.18
            t = u/h.half
            y = s*h.breadth(t)*.93
            foot = (u,y,h.rail(t))
            feet.append(foot)
            m.tube(WOOD,[(u,y,foot[2]-10),(u,y,foot[2]+10)],3.2,8)
            line(m,(x,0,top-32),foot,0,1.6)
        if primary and (s==1 or h.kind=='Junk'):
            for j in range(1,int((top-feet[0][2])*.017)):
                f = 38*j/(top-feet[0][2])
                rung = [tuple(v+(u-v)*f for v,u in zip(foot,(x,0,top-32))) for foot in feet]
                m.tube(CORD,rung,.9,5)
    if primary:
        for sign in SIDES:
            # Stays lead to inboard deck eyes. Reserve the outboard pair of
            # bollards exclusively for the live LineA/LineB moorings.
            u = sign*h.half*.55
            y = sign*h.breadth(sign*.55)*.9
            z = h.rail(sign*.55)
            m.tube(WOOD,[(u,y,z-12),(u,y,z+16)],3.2,8)
            line(m,(x,0,top-28),(u,y,z+13),14,1.45)


def windlass(h):
    """Deck-mounted hauling drum with bored cheeks, rope and radial handles (2A)."""
    m,b = h.m,h.beam
    x,z = h.length*.297,h.deck+b*.192
    for side in SIDES:
        y = side*b*.095
        m.box(WOOD,(x,y,h.deck+5),(.135*b,15,10),1.5)
        m.box(WOOD,(x,y,(z+h.deck)/2),(.068*b,12,z-h.deck+18),1.4,solid=True)
        for d in SIDES:
            m.beam(WOOD,(x+d*b*.06,y,h.deck+6),(x,y,z-9),7)
    m.tube(WOOD,[(x,-b*.17,z),(x,b*.17,z)],.021*b,12)
    for i in range(-5,6):
        m.tube(CORD,[(x,i*4-1.9,z),(x,i*4+1.9,z)],b*.035,12)
    for i in range(4):
        dx,dz = b*.081*math.cos(i*math.pi/4),b*.081*math.sin(i*math.pi/4)
        m.tube(WOOD,[(x-dx,b*.136,z-dz),(x+dx,b*.136,z+dz)],2.3,8)


def trading(h):
    m,n,b,l = h.m,h.n,h.beam,h.length
    junk = h.kind=='Junk'
    mast(h,0,h.top,True)
    twin = (junk and n!=1) or n==4
    if n==1:
        windlass(h)
    peak = (.77,.63,.81,.67)[n-1] if junk else (.61,.76,.56,.71)[n-1]
    if junk and n==1:
        # Dockside rig: leave the freight edge visible below a tightly reefed lug.
        sail(h,0,h.top*.34,l*.56,-b*.055,h.top*.42,4)
    else:
        sail(h,0,h.top*(.36,.43,.34,.4)[n-1],l*(.45 if twin else .58),-b*.055,
             h.top*peak,4+n%3)
    if twin:
        x = l*(.26 if n in (1,3) else -.19)
        alt = h.top*(.62 if n==1 else .72)
        mast(h,x,alt,False)
        sail(h,x,alt*.48,l*.27,b*.052,alt*.76,4)
    if n in (1,3) or not junk and n==2:
        cabin(h,-l*.191,l*(.24 if n==1 else .17),b*.58,b*(.395 if junk else .35),n!=3)
    if not junk and n==4:
        cabin(h,l*.194,l*.21,b*.61,b*.32,True)
    if junk and n in (2,4):
        # Raised stern galleries, distinct from the merchant canopy.
        z = h.deck+b*.31
        x = -l*.189
        m.box(WOOD,(x,0,z),(l*.252,b*.68,12),1.3,solid=True)
        for s in SIDES:
            y = s*b*.314
            for j in range(5):
                m.box(WOOD,(x+l*(j-2)*.055,y,(z+h.deck)/2+26),(12,12,z-h.deck+52),1)
            m.box(WOOD,(x,y,z+48),(l*.24,11,12),1)
    for s in SIDES:
        # Gaps at ±.70 for live moorings; never thread a line through a rail.
        for t0,t1 in ((-.63,-.34),(.34,.63)):
            points = []
            for i in range(7):
                t = t0+(t1-t0)*i/6
                x,y,z = h.half*t,s*h.breadth(t)*.88,h.rail(t)
                points.append((x,y,z+b*.14))
                if i%2==0:
                    m.box(WOOD,(x,y,z+b*.065),(10,10,b*.18),1.3)
            m.tube(PLANK,points,5.4,8)
    for j in range(1 if not junk and n==4 else 1+n%3):
        x = l*(.089+j*.073)
        for s in SIDES:
            cargo(h,x,s*b*.177,l*.064,b*.19,n+j+(s>0))
    spiral(m,-b*.22,-b*.28,h.deck+3.4,b*.08)


def working(h):
    m,n,b,l = h.m,h.n,h.beam,h.length
    if h.kind=='Fishing':
        mast(h,0,h.top,True)
        if n in (1,4):
            sail(h,0,h.top*.5,l*.37,-b*.06,h.top*.79,4)
        else:
            x = l*(.23 if n%2 else -.23)
            m.tube(BAMBOO,[(x,0,h.top*.55),(0,0,h.top*.62),(-x,0,h.top*.69)],4,10)
            line(m,(x,0,h.top*.55),(0,0,h.top-10),6)
        if n in (1,2):
            cabin(h,-l*.18,l*.24,b*.61,b*.47,n==1)
        if n==3:
            for side in SIDES:
                m.beam(BAMBOO,(-l*.26,side*b*.23,h.deck),(-l*.31,side*b*.34,h.top*.66),7)
            line(m,(-l*.31,-b*.34,h.top*.66),(-l*.31,b*.34,h.top*.66),12)
        for i in range(n+1):
            creel(h,l*(.11+.087*(i//2)),b*.17*(-1)**i,b*.101)
    else:
        # A short, stayed hauling crutch is the small craft rig, not a sail.
        root = m.row['sockets']['RigRoot'][2]
        m.tube(WOOD,[(0,0,h.deck),(0,0,root+5)],4.6,10)
        m.tube(BAMBOO,[(0,-18,root),(0,18,root)],3,8)
        utility = h.kind=='Utility'
        station = -.49 if n%2 and not utility else .5
        # Finely notched fork and a stowed quant, wholly inside the swept berth.
        x = station*h.half
        y = -.24*b
        m.box(WOOD,(x,y,(h.top+h.deck-8)/2),(8,8,h.top-h.deck-8),.8)
        for side in SIDES:
            m.box(WOOD,(x,y+side*5,h.top-6),(7,4,12),.7)
        tail = root-1 if utility or n==2 else h.rail(-station)+1
        m.tube(BAMBOO,[(x,y,h.top-6),(0,0,root+2),(-x,-y,tail)],2.4,8)
        line(m,(x,y,h.top-11),(0,0,root),8,.85)
        if utility:
            cargo(h,-.164*l,.08*b,l*.23,b*.44,n)
            if n==2:
                creel(h,l*.16,b*.12,b*.16)
        elif n==2:
            cabin(h,-l*.18,l*.22,b*.58,b*.22,True)
        elif n==4:
            for i in range(2):
                creel(h,-l*.17,(-1)**i*b*.16,b*.14)
    for t in (-.51,-.19,.21,.55):
        if (t<0 and (n in (1,2) or h.kind=='Utility')) or (t>0 and h.kind=='Fishing'):
            continue
        z = h.rail(t)*.85
        w = h.breadth(t)*1.8
        m.box(PLANK,(t*h.half,0,z),(b*.12,w,5),.8)
        for s in SIDES:
            m.box(WOOD,(t*h.half,s*w*.39,(z+h.deck)/2),(9,6,z-h.deck),.6)
    spiral(m,l*.28,-b*.09,h.deck+2,b*.096)
    # Stowed scull blades run along a gunwale, seated on the thwarts.
    for s in ((1,-1) if n==3 else (1,)):
        a,bow = (-l*.29,s*b*.31,h.rail(-.58)),(l*.34,s*b*.25,h.rail(.68)+6)
        m.tube(BAMBOO,[a,bow],2.3,9)
        m.beam(PLANK,a,(-l*.19,s*b*.302,a[2]+1),(11,3))


def vessel(mesh,layout,heights):
    hull = Hull(mesh)
    hull.build()
    if hull.large:
        trading(hull)
    else:
        working(hull)
    # Check the actual tapered sheer, not just the midship AABB. The hull
    # shell itself defines that envelope; accessories must not increase it.
    for p in mesh.verts[hull.shell_end:]:
        if abs(p.x)>hull.half or abs(p.y)>=hull.breadth(p.x/hull.half):
            raise ValueError(f'{mesh.name}: outboard rig or load {p}')


def berth_audit():
    """Optional --audit-berths: inspect the frozen placement separately from FBX export.

    Keep the full rig in the clearance volume. A separating axis between the
    boat and every port triangle proves clearance, even for passes under an
    arch. Distinguish unresolved close passes from actual mesh intersections.
    """
    import numpy as np
    layout,catalog = sj.load_layout(),sj.load_catalog()
    obstacles = []
    for r in layout['Links']:
        if not r['design'].startswith('SM_Port_'):
            continue
        a,b = map(Vector,r['pointsCm'])
        delta = b-a
        count = catalog[r['design']]['repeats']
        for j in range(count):
            obstacles.append((r['design'],a+delta*(j/count),math.atan2(delta.y,delta.x)))
    obstacles.extend((r['design'],Vector(r['centerCm']),math.radians(r['yawDeg']))
                     for r in layout['Lots'] if r['kind']=='OpenAir')
    meshes = {}
    failures = []
    for berth in layout['Berths']:
        boat = catalog[berth['design']]
        center = Vector(berth['centerCm'])
        inv = Matrix.Rotation(-math.radians(berth['yawDeg']),3,'Z')
        lo,hi = np.reshape(boat['boundsCm'],(2,3))
        for name,pos,yaw in obstacles:
            row = catalog[name]
            mid = pos+Matrix.Rotation(yaw,3,'Z') @ Vector((row['boundsCm'][3]-row['spanCm'][0]/2,0,0))
            if (mid-center).length > (math.hypot(*row['spanCm'][:2])+math.hypot(*boat['spanCm'][:2]))/2+45:
                continue
            if name not in meshes:
                mesh = PortMesh(row)
                port(mesh)
                meshes[name] = mesh
            mesh = meshes[name]
            rot = inv @ Matrix.Rotation(yaw,3,'Z')
            offset = inv @ (pos-center)
            verts = np.array(mesh.verts) @ np.array(rot).T+np.array(offset)
            polygons = [face for face in mesh.faces if all(
                min(verts[k,i] for k in face)<hi[i]+45 and max(verts[k,i] for k in face)>lo[i]-45
                for i in range(3))]
            if not polygons:
                continue
            craft = PortMesh(boat)
            vessel(craft,layout,None)
            hull = BVHTree.FromPolygons(craft.verts,craft.faces)
            bank = BVHTree.FromPolygons(verts.tolist(),polygons)
            state = 'intersection' if hull.overlap(bank) else 'inside 45 cm safety envelope; review required'
            failures.append((berth['id'],boat['id'],name,state))
    for issue in failures:
        print(' | '.join(issue),flush=True)
    print(f"Berths: {len(layout['Berths'])}; unresolved: {len({r[0] for r in failures})}",flush=True)
    if failures:
        raise ValueError('ART-027: revise frozen berth/link placement before assembly')


if __name__=='__main__':
    if '--audit-berths' in sys.argv:
        berth_audit()
    else:
        run(vessel,('Vessels',))
