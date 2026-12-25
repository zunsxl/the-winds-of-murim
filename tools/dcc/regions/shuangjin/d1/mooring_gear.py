"""Capstan, hawsers and the shipwright's supply of spar timber.

Keep the gang to the inner side of the capstan. The loose line is flaked
on the plinth, and a second hauling part runs round the two timber bits.
"""

from math import cos, pi, sin, tau

from build_shuangjin_doors_props import (
    BLUE, BRASS, CORD, IRON, SEAM, SIDES, WOOD,
)
from .quay_freight import FRESH_CUT, _binding, _timber
from .shipyard_stocks import CEDAR, RED
from .stocks_lifting import _axis, _seize


def _coil(m,x,y,z,r,n,radius):
    """Continuous turns, climbing half a turn into each new layer."""
    path = []
    for j in range(n*28+1):
        t = j*tau/28
        u = r+sin(t*3+.3*t)*radius*.14
        path.append((x+u*cos(t),y+u*sin(t),z+radius*(1.97*j/28+.11*sin(t))))
    _binding(m,path,radius,8)
    return path[-1]


def capstan(m):
    # Bolts through the grating down to a framed curb. Leave the
    # return plank long enough for the tails and the standing bits.
    for y in (-72,0,72):
        m.box(WOOD,(0,y,6),(335,19,12),1.7)
    for i in range(15):
        m.box(WOOD if i%6 else FRESH_CUT,((i-7)*22,0,15.5),(21.55,185,8),1)
    m.block((0,0,10),(333,185,20))
    x,y = -52,0
    m.turn(IRON,(x,y),[(19,52),(21,55),(27,53),(29,41)],24)
    m.turn(WOOD,(x,y),[(26,42),(33,46),(40,46),(49,31),(91,30),
                       (97,43),(112,43),(119,46),(125,45),(128,37)],24)
    for i in range(12):
        t = i*tau/12
        def ray(r,h):
            return x+r*cos(t),y+r*sin(t),h
        _timber(m,ray(37,34),ray(29,88),11,9,mat=CEDAR if i%3 else WOOD,
                across=(sin(t),-cos(t),0),tip=.82)
        m.turn(BRASS,ray(49,0)[:2],[(26,2.7),(29,2.5)],8)
        m.turn(BRASS,ray(31,0)[:2],[(126,2.6),(130,2.4)],8)
    for h,r,mat in ((37,46,IRON),(93,42,IRON),(117,45,RED),(126,43,IRON)):
        m.turn(mat,(x,y),[(h-3,r-3),(h-2,r+1),(h+2,r+1),(h+3,r-2)],24)
    m.turn(BRASS,(x,y),[(126,17),(130,15),(133,11),(135,7)],16)
    for j in range(2):
        t = (j+.5)*pi/2
        for sign in SIDES:
            def reach(r):
                return x+sign*r*cos(t),y+sign*r*sin(t),105
            _timber(m,reach(34),reach(145),11,11,tip=.59,
                    across=(sin(t),-cos(t),0))
            _timber(m,reach(40),reach(50),13,12,mat=IRON,
                    across=(sin(t),-cos(t),0))
            _axis(m,reach(39),reach(141),8.2,5)
            for d in range(5):
                _timber(m,reach(126+d*2.8),reach(128.7+d*2.8),8.6,8.6,
                        mat=CORD,across=(sin(t),-cos(t),0))
    m.block((x,y,75),(84,84,113))
    # Wrap the drum in a level winding. Lead off tangent to the bit,
    # through the standing four and down into the cut end of the flake.
    path = []
    for i in range(141):
        t = -pi*.5+i*tau/28
        radius = 42-.034*i
        path.append((x+radius*cos(t),y+radius*sin(t),48+i*.275))
    path += [(27,-32,84),(83,-47,73),(105,-55,72),(121,-59,72),
             (134,-53,69),(136,-34,66),(131,-24,63),(113,-22,62),
             (105,-29,60),(103,-47,58),(109,-60,55),(123,-63,54),
             (134,-54,51),(137,-32,47),(124,-19,44),(100,-15,37),
             (79,-13,29),(73,-8,24)]
    _binding(m,path,4,9)
    for a in SIDES:
        p,q = (120,a*41,12),(120,a*41,105)
        _timber(m,p,q,23,23)
        m.box(IRON,(120,41*a,92),(25,25,9),1)
        _seize(m,p,q,67,11.5,3,1.52)
        m.block((120,41*a,59),(24,24,95))
    m.box(WOOD,(120,0,91),(17,126,13),1.7)
    m.block((120,0,91),(17,126,13))
    tip = _coil(m,58,13,23.8,26,4,4.1)
    _binding(m,[tip,(84,33,55),(75,49,52),(52,51,41),
                (33,59,32),(24,69,24),(8,71,23)],4.1,9)
    m.block((58,13,37),(58,60,36))


def spar_cradle(m):
    """Six peeled mast sections under iron dogs on three braced saddles."""
    for x in (-198,-22,179):
        m.box(WOOD,(x,0,10),(26,225,20),2)
        for s in SIDES:
            _timber(m,(x,s*81,9),(x,s*95,124),18,18,across=(1,0,0))
            _timber(m,(x,s*109,16),(x,s*87,63),14,15,mat=CEDAR,across=(1,0,0))
            m.box(IRON,(x,94*s,115),(20,20,9),1)
            m.line(BRASS,[(x-12,s*94,115),(x+12,s*94,115)],2.4,8)
        m.block((x,0,11),(26,224,22))
    for i,(y,z,l,u,r,mat) in enumerate((
            (-55,46,544,6,26,WOOD),(0,48,583,3,28,FRESH_CUT),
            (56,47,551,-20,27,WOOD),(-29,94,574,19,28,CEDAR),
            (29,94,533,-15,26,FRESH_CUT),(0,142,579,-8,28,WOOD))):
        start,end = u-l*.5,u+l*.5
        m.line(mat,[(start,y,z),(start+8,y,z),(u,y,z),(end-4,y,z),(end,y,z)],
               (r-.78,r,r+.48,r,r-1),16)
        for s in SIDES:
            x = end if s>0 else start
            m.line(FRESH_CUT,[(x-s,y,z),(x+s*.49,y,z)],r-1.6,16)
            for f in (.28,.53,.78):
                m.line(SEAM,[(x+s*.61,y+r*f*cos(t),z+r*f*sin(t))
                             for t in (j*tau/21 for j in range(22))],.48,5)
            # Hewer's cross cut, plus the wharf's red or indigo tally.
            m.line(BLUE if i%2 else RED,[(x-25*s,y,z),(x-18*s,y,z)],r+.78,16)
            m.line(IRON,[(x+s*.64,y+.4*r,z+.6*r),(x+s*.64,y+.83*r,z+.38*r)],.93,5)
        m.block((u,y,z),(l,r*1.86,r*1.85))
    for station in (-138,115):
        path = []
        ring = [(-81,43),(-79,32),(-68,21),(-54,17),(54,17),(68,21),(79,32),(82,47),
                (80,59),(25,155),(17,165),(5,171),(-8,171),(-20,164),(-27,154),(-79,59)]
        for j in range(3):
            path += [(station+6.6*(j+i/len(ring)),y,z) for i,(y,z) in enumerate(ring)]
        _binding(m,path,3.4)



def cleat(m):
    """Tarred bollard with a double flake and a loose crossing turn."""
    for v in SIDES:
        m.box(WOOD,(0,v*35,5),(213,16,10),1.2)
    for j in range(5):
        m.box(WOOD if j!=3 else FRESH_CUT,(0,21*(j-2),14),(216,20.7,9),1.1)
    m.block((0,0,9),(216,105,18))
    x = 52
    m.turn(IRON,(x,0),[(18,41),(21,43),(25,42),(28,31),(33,27),
                       (45,24),(71,23),(80,27),(88,37),(94,39),
                       (99,37),(103,31),(105,19)],28)
    for i in range(8):
        t = i*tau/8+pi/8
        m.turn(BRASS,(x+36*cos(t),36*sin(t)),[(23,3.1),(28,2.7)],8)
    m.block((x,0,62),(64,64,88))
    # One line lies against the throat, takes two turns, then drops
    # to the flat winding on the bed. The last bight crosses both
    # turns before the whipped end comes to rest on the near plank.
    path = [(x+24,-8,72)]
    for j in range(57):
        t = -j*tau/28
        path.append((x+28.6*cos(t),28.6*sin(t),70-j*.324))
    path += [(x+28,-12,49),(x+18,-28,45),(x-5,-34,41),
             (x-37,-40,35),(-10,-41,25),(-28,-36,23)]
    for i in range(97):
        t = i*tau/48
        r = 50-1.4*sin(3*t)-.027*i
        rise = max(0,min(1,(i-32)/13))+max(0,min(1,(i-80)/14))
        path.append((-41-r*sin(t),-(r*.65)*cos(t),23+9*rise))
    path += [(-64,-27,41),(-87,-14,42),(-91,4,42),(-78,24,43),
             (-48,30,43),(-18,26,43),(3,13,44),(7,-3,45),(-4,-19,47),
             (-19,-22,46),(-41,-12,41),(-76,6,46),(-92,4,51),
             (-101,-7,41),(-98,-24,25),(-81,-41,23)]
    _binding(m,path,4.56,9)
    m.line(BLUE,[(-95,-27,24.7),(-87,-35,23.8)],5.11,12)
    m.block((-42,0,37),(123,83,37))
    for a in SIDES:
        m.box(RED,(a*91,44,18),(7,13,4),.65)
        m.turn(BRASS,(a*91,44),[(19,2.3),(21,2)],8)
