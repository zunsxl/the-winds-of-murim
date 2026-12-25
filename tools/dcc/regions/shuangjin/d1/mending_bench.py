"""Knotting table, winding jack and trap makers' work on Rib Walk."""
from math import cos, pi, sin, tau

from build_shuangjin_doors_props import BRASS, CORD, IRON, LINEN, SACK, SIDES, WOOD
from .drying_racks import cork, diamond_mesh
from .hanging_work import _shuttle
from .quay_freight import FRESH_CUT, _binding, _timber
from .shipyard_stocks import CEDAR, RED
from .stocks_lifting import INDIGO
from .stocks_work import _hank


def _bobbin(m, x, y, z, colour):
    m.turn(CEDAR,(x,y),[(z,9.2),(z+2,10),(z+4,10),(z+5,6),
                         (z+24,6),(z+25,10),(z+28,10),(z+29,8)],14)
    m.turn(colour,(x,y),[(z+3.75,7.9),(z+7,8.5),(z+23,8.5),(z+24.5,7.3)],16)
    m.turn(BRASS,(x,y),[(z+28,3.4),(z+30,3.4)],10)
    m.turn(IRON,(x,y),[(z+29.5,2),(z+30.2,1.9)],10)
    for i in (8,11,18,21):
        m.line(colour,[(x+8.32*cos(tau*j/16),y+8.32*sin(tau*j/16),z+i+j/23)
                       for j in range(17)],.74,5)


def _apron(m):
    """Follow a strip of seine from the pin rail over the edge to the lead line."""
    def knot(i,j):
        u = i/16
        x = -93 + 106*u + 1.42*sin(j*.3)*sin(pi*u)
        if j<7:
            # Relax the web as it lands on the table.
            y = -31+3.47*j
            z = 149-5.4*sin(tau*2*u)**2*(1-j/7)-j*7.3
        elif j<=14:
            y = -8+7.22*(j-7)
            z = 96.65+.75*cos(6*pi*u+j)
        else:
            y = 45+sin(pi*u)*2.3+cos(.5*j)*2
            z = 92-(j-15)*(5.7+sin(u*pi)*2)
        return x,y,z
    diamond_mesh(m,knot,16,20,.81,LINEN)
    for i in range(0,17,4):
        x,y,z = knot(i,0)
        _binding(m,[(x-1,y,z),(x-2,-37,155),(x,-36,165),(x,-29,165),
                    (x+2,-28,159),(x+1,y,z)],1.1,6)
        a,b,c = knot(i,20)
        m.turn(IRON,(a,b),[(c-8,2.3),(c-5,4.3),(c,3.5),(c+3,2.1)],10)
    m.block((-40,-19,121),(106,31,54))
    m.block((-40,41,76),(107,8,41))


def bench(m):
    for hand in SIDES:
        x = hand*86
        m.box(WOOD,(x,0,5.5),(17,94,11),1)
        m.block((x,0,5.5),(17,94,11))
        for s in SIDES:
            _timber(m,(x,s*36,8),(x,s*26,78),12,10,across=(1,0,0))
            m.block((x,s*31,42),(10,19,68))
        m.box(WOOD,(x,0,81),(14,87,12))
        _timber(m,(x,0,31),(x-hand*34,0,86),11,8)
        m.box(IRON,(x,0,35),(15,77,6.3),.45)
        for s in SIDES:
            m.line(BRASS,[(x,s*38,35),(x,s*40,35)],2,8)
    m.box(WOOD,(0,0,37),(196,15,13))
    m.block((0,0,37),(192,14,13))
    for i in range(5):
        y = (i-2)*16.9
        _timber(m,(-112,y,90.25),(112,y,90.25),8.5,16.78,mat=CEDAR if i==2 else FRESH_CUT)
        for x in (-86,86):
            m.turn(IRON,(x,y),[(94,1.45),(94.83,1.3)],8)
    m.block((0,0,90),(224,84,9))
    for x in (-103,24,99):
        _timber(m,(x,-33,91),(x,-33,169),7,7,edge=.61)
        m.block((x,-33,131),(7,7,76))
    m.line(WOOD,[(-111,-33,159),(111,-33,159)],5.3,14)
    m.block((0,-33,159),(222,10,11))
    _apron(m)
    for x,shade in ((43,RED),(65,INDIGO),(87,SACK)):
        _binding(m,[(x-2,-26,144),(x-2,-26,163),(x,-34,165),
                    (x+2,-39,161),(x+3,-26,144)],1.09,6)
        _shuttle(m,x,-26,153,46,shade)
    m.block((65,-26,131),(59,11,54))
    for x,y,tint in ((32,0,INDIGO),(54,4,SACK),(81,18,RED)):
        _bobbin(m,x,y,94.42,tint)
        m.block((x,y,108.5),(17,17,28))
    # The brass rule is pinned flush, with every fifth tooth longer.
    m.box(CEDAR,(49,31,96.2),(55,9,3.6),.5)
    for i in range(19):
        x = 25+i*2.6
        m.line(BRASS if i%5 else IRON,[(x,34.5,97.91),
               (x,31 if i%5 else 27.5,97.91)],.51,5)
    # A loose coil rests on a short board across the stretcher.
    m.box(CEDAR,(-49,0,45.5),(54,46,4.6),.8)
    m.block((-49,0,45.5),(54,46,4.6))
    _hank(m,-49,0,47.68,19,3)


def _reel_end(m,x,z):
    """Six pegged spokes. A crossing bar takes the free end of the hand crank."""
    for i in range(6):
        y,h = cos(i*pi/3),sin(i*pi/3)
        _timber(m,(x,y*6,z+h*6),(x,y*49,z+h*49),7,8,
                mat=FRESH_CUT,across=(1,0,0),tip=.83)
        m.line(BRASS,[(x-5,y*42,z+h*42),(x+5,y*42,z+h*42)],1.6,8)
    m.line(CEDAR,[(x-7,0,z),(x+7,0,z)],13,16)


def reel(m):
    # Stand on long feet with the axle over the lap of the two stays.
    for s in SIDES:
        x = s*65
        m.box(WOOD,(x,0,5),(18,118,10))
        m.block((x,0,5),(18,118,10))
        for hand in SIDES:
            _timber(m,(x,hand*47,6),(x,0,97),10,11,across=(1,0,0))
            m.block((x,hand*33,27),(11,31,38))
            m.block((x,hand*14,62),(11,32,31))
        m.box(CEDAR,(x,0,90),(16,32,19),1.4)
        m.block((x,0,90),(16,32,19))
        m.line(IRON,[(x-s*8,0,94),(x+s*10,0,94)],10,12)
        _reel_end(m,s*47,94)
    m.box(WOOD,(0,0,11),(137,14,11))
    m.block((0,0,11),(137,14,11))
    m.line(WOOD,[(-81,0,94),(88,0,94)],7,18)
    for i in range(6):
        y,z = 42*cos(i*pi/3),94+42*sin(i*pi/3)
        m.line(CEDAR,[(-48,y,z),(48,y,z)],4.3,12)
    for base,count,thread in ((-38,6,CORD),(-5,4,INDIGO),(21,4,CORD)):
        points = []
        for i in range(count*6+1):
            a = i*pi/3
            x = base+5.04*i/6
            points.append((x,47*cos(a),94+47*sin(a)))
        if thread==CORD:
            _binding(m,points,2.6,7)
        else:
            m.line(thread,points,2.69,7)
    m.block((0,0,94),(103,94,83))
    m.block((0,0,94),(164,19,18))
    _timber(m,(81,0,94),(81,-14,126),7,8,mat=RED,across=(1,0,0))
    m.line(FRESH_CUT,[(77,-14,126),(108,-14,126)],4.4,12)
    m.line(BRASS,[(103,-14,126),(109,-14,126)],5.1,10)
    m.block((90,-8,111),(30,20,33))



def _trap(m,x,y,z,scale,finished):
    """Bamboo weirs with an inward-pointing mouth woven round a removable hoop."""
    def point(t,r,h):
        return x+scale*r*cos(t),y+scale*r*sin(t),z+scale*h
    rings = ((25,2),(35,9),(38,27),(33,61),(17,85),(17,94))
    for i in range(24):
        angle = i*tau/24
        top = 94 if finished else 99+7*cos(i*5)
        path = [point(angle,r,h) for r,h in rings[:-1]]+[point(angle,18,top)]
        m.line(FRESH_CUT if i%2 else CEDAR,path,scale*1.36,6)
        if finished and not i%2:
            m.line(FRESH_CUT,[point(angle,17,94),point(angle,7,73)],(scale,scale*.48),5)
    def hoop(r,h,mat,thickness):
        path = [point(tau*j/24,r,h) for j in range(25)]
        m.line(mat,path,scale*thickness,6)
    for r,h in rings[:-1]:
        hoop(r,h,WOOD,2.9)
    if finished:
        hoop(17,94,RED,2.3)
        hoop(7,73,CORD,1.42)
    for layer,((r,h),(s,t)) in enumerate(zip(rings,rings[1:])):
        if not finished and layer>2:
            break
        rows = 1+int((t-h)/5.2)
        for i in range(rows):
            p = (i+.5)/rows
            path = [point(tau*j/24,r+(s-r)*p+(-1)**(i+j)*1.24,h+(t-h)*p)
                    for j in range(25)]
            m.line(CORD if i%2 else FRESH_CUT,path,1.64*scale,5)
    m.turn(WOOD,(x,y),[(z,23*scale),(z+5*scale,29*scale)],18)
    m.block((x,y,z+34*scale),(65*scale,65*scale,68*scale))
    m.block((x,y,z+81*scale),(36*scale,36*scale,28*scale))


def frames(m):
    """Two creels in different stages of winding. Spare corks hang from a hook."""
    for s in SIDES:
        x = s*63
        m.box(WOOD,(x,0,7),(19,94,14),1.25)
        m.block((x,0,7),(19,94,14))
    for i in (-1,0,1):
        y = i*25
        _timber(m,(-95,y,17),(95,y,17),7,24.74,mat=CEDAR)
    m.block((0,0,17),(190,75,7))
    _trap(m,-39,-1,20.48,1.18,True)
    _trap(m,48,4,20.48,.93,False)
    m.line(WOOD,[(85,-30,15),(85,-32,156)],5.5,12)
    m.line(CEDAR,[(81,-32,151),(91,19,151)],4.85,12)
    m.block((85,-31,87),(9,12,138))
    m.block((86,-6,151),(12,52,11))
    for x,y,drop in ((89,13,48),(88,-3,82)):
        line = [(x,y,148),(x+3,y,155),(x+6,y,154),(x+8,y,137),(x+3,y,138-drop)]
        _binding(m,line,1.22)
        for j in range(2):
            z = 153-drop+20*j
            cork(m,(x+3+(j+1)*1.9,y,z),.71,INDIGO if j else RED)
        m.block((x+6,y,148-drop*.5),(11,11,drop+4))
