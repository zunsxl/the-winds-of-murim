"""ART-027/031. Waterline-rooted, moored Shuangjin craft; +X is the bow.

Run with Blender 5.2 -b --factory-startup --python-exit-code 1 -P this.py.
Pass -- --render for CPU Cycles sheets. No placement or legacy prop exports.
"""
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_shuangjin_world_infra import SIDES, WOOD, cell, run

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
    for i in (-1,0,1):
        h = z+i*.41*radius
        m.tube(BRAID,[(x,0,h-radius*.19),(x,0,h+radius*.19)],1.19*radius,12)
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
                path = [(t*self.half*.988,s*self.breadth(t)*(.885+f*.076),self.rail(t)*f) for t in ts]
                m.tube(PLANK if j==1 else WOOD,path,b*(.019,.009,.005)[j],9)
            for i in range(2,40,3 if self.large else 4):
                t = ts[i]
                w = self.breadth(t)
                m.beam(WOOD,(self.half*t,s*w*.795,self.deck),(self.half*t,s*w*.904,self.rail(t)),b*.032)
            x = self.half*s
            w = self.breadth(s)
            m.box(WOOD,(x-s*b*.025,0,self.rail(s)*.66),(b*.05,w*1.74,self.rail(s)*.68),1.2)
        # Individual deck boards fitted to the flaring frame; no through gaps.
        count = 2*round(self.length/46)
        for i in range(count):
            a = self.length*(i/count-.5)+.12
            c = self.length*((i+1)/count-.5)-.12
            w = self.breadth(max(abs(a),abs(c))/self.half if a>=0 else a/self.half)
            m.box(WOOD,((a+c)/2,0,self.deck-1),(c-a,1.65*w,4),.42)
        for key in ('LineA','LineB'):
            x,_,z = m.row['sockets'][key]
            bollard(m,x,z,self.deck,b)
        for t in (-.82,.83):
            m.box(PLANK,(self.half*t,0,self.rail(t)*.68),(b*.124,1.77*self.breadth(t),b*.035),1.2)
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
            rise = height*(.34*(1-t*t) if arched else .18*(1-abs(t)))
            yield (x,width*t*.555,z+height+rise)
    for j in range(bays+1):
        x = center+span*(j/bays-.5)
        m.tube(WOOD,list(bow(x)),4,8)
    for j in range(bays):
        a = center+span*(j/bays-.5)
        b = a+span/bays
        m.loft([[(x,y,v+dz) for x,dz in ((a,0),(a,3),(b,3),(b,0))] for _,y,v in bow(a)],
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


def sail(h,x,head,width,offset):
    """A single gathered bolt around an inclined yard, pinned at every tie.

    Alternating folds share vertices along X, with independent seam stitches
    and a rising clew. Only the loose gathers respond to material wind.
    """
    m = h.m
    left = x-width*(.43+.025*h.n)
    y = offset
    ties = 5+h.n
    radius = width*.026
    def yard(t):
        return left+width*t,y,head+width*(.12*t-.03)
    m.tube(BAMBOO,[yard(-.04),yard(.04),yard(.96),yard(1.04)],(4,6,6,4),10)
    rows = []
    for i in range(ties*8+1):
        t = i/(ties*8)
        u,v,z = yard(t)
        loose = abs(math.sin(math.pi*i/8)) if i%8 else 0
        ring = []
        for j in range(20):
            a = math.tau*j/20
            r = radius*(.79+.18*loose+.11*math.cos(5*a+3*t)+.042*math.sin(11*a+23*t))
            ring.append((u,v+r*math.cos(a),z-4-radius*.43*loose+r*math.sin(a)*(1+.71*loose)))
        ids = m.points(ring)
        for j,k in enumerate(ids):
            m.wind[k] = (loose*(.5-.5*math.sin(math.tau*j/20)),t,.92,.84)
        rows.append(ids)
        if i%8==0:
            for dx in (-1.7,1.7):
                m.tube(CORD,[(u+dx,v+radius*math.cos(a),z-4+radius*math.sin(a))
                              for a in (math.tau*k/16 for k in range(17))],1.45,6)
    m.face(rows[0][::-1],SAIL)
    m.face(rows[-1],SAIL)
    for i,(a,b) in enumerate(zip(rows,rows[1:])):
        for j in range(20):
            ids = [a[j-1],a[j],b[j],b[j-1]]
            uv = [(.014+.472*u/(len(rows)-1),.013+.47*v/20) for u,v in ((i,j),(i,j+1),(i+1,j+1),(i+1,j))]
            m.face(ids,SAIL,uv)
    for t in (.06,.94):
        line(m,(x,0,head+(h.top-head)*.71),yard(t),5)
        line(m,yard(t),(x,0,h.deck+43),17,.95)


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
        for key in ('LineA','LineB'):
            line(m,(x,0,top-28),m.row['sockets'][key],14,1.45)


def trading(h):
    m,n,b,l = h.m,h.n,h.beam,h.length
    junk = h.kind=='Junk'
    mast(h,0,h.top,True)
    sail(h,0,h.top*(.47,.57,.42,.51)[n-1],l*(.52 if junk else .61),-b*.05)
    if junk or n==4:
        x = l*(.234 if n in (1,3) else -.239)
        alt = h.top*(.62 if n==1 else .72)
        mast(h,x,alt,False)
        sail(h,x,alt*.58,l*.31,b*.047)
    if n in (1,3) or not junk and n==2:
        cabin(h,-l*.191,l*(.24 if n==1 else .17),b*.58,b*(.395 if junk else .35),n!=3)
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
        for t0,t1 in ((-.87,-.42),(.43,.84)):
            points = []
            for i in range(7):
                t = t0+(t1-t0)*i/6
                x,y,z = h.half*t,s*h.breadth(t)*.94,h.rail(t)
                points.append((x,y,z+b*.14))
                if i%2==0:
                    m.box(WOOD,(x,y,z+b*.065),(10,10,b*.18),1.3)
            m.tube(PLANK,points,5.4,8)
    for j in range(1+n%3):
        x = l*(.089+j*.073)
        for s in SIDES:
            cargo(h,x,s*b*.177,l*.064,b*.19,n+j+(s>0))
    spiral(m,-b*.22,-b*.28,h.deck+3.4,b*.08)


def working(h):
    m,n,b,l = h.m,h.n,h.beam,h.length
    if h.kind=='Fishing':
        mast(h,0,h.top,True)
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
        station = -.49 if n%2 else .5
        # Finely notched fork and a stowed quant, wholly inside the swept berth.
        x = station*h.half
        y = -.24*b
        m.box(WOOD,(x,y,(h.top+h.deck-8)/2),(8,8,h.top-h.deck-8),.8)
        for side in SIDES:
            m.box(WOOD,(x,y+side*5,h.top-6),(7,4,12),.7)
        m.tube(BAMBOO,[(x,y,h.top-6),(0,0,root+2),(-x,-y,h.rail(-station)+1)],2.4,8)
        line(m,(x,y,h.top-11),(0,0,root),8,.85)
        if utility:
            cargo(h,-.164*l,.08*b,l*.23,b*.44,n)
            if n==2:
                creel(h,l*.16,b*.12,b*.16)
        elif n==2:
            cabin(h,-l*.18,l*.22,b*.58,b*.39,True)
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


if __name__=='__main__':
    run(vessel,('Vessels',))
