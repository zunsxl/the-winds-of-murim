"""Weather side of the wharf shops, in cm from the storefront sill.

The shutter and arcade columns overlap only from 176 to 200 cm on
each side. Rebate the knee into the tapered column between the
rolled blind and the post of the neighbouring bay. Leave
both folding leaves, lamp, serving ledge and 240 cm opening in place.
"""
from math import cos, pi, sin, tau

from build_shuangjin_doors_props import BRASS, IRON, LINEN, SIDES, WOOD
from .quay_freight import FRESH_CUT, _binding, _timber
from .shipyard_stocks import CEDAR, RED
from .stocks_lifting import INDIGO, _axis
from .stocks_work import OILSKIN, PATCH
from .wharf_cloth import bolt


# The russet warp in the first selvedge of the striped cloth. Binding
# an edge to rigid joinery would split the seam in moving air.
RUSSET = (2, (.52994,.062,.53264,.297))


def iron_shoe(m, x, h, length):
    """A rounded shoe at the common chord of the two tapered shafts."""
    m.box(IRON,(x,-14.65,h),(7.4,13.5,length),.7)
    for s in SIDES:
        z = h+s*(length/2-4.7)
        m.line(BRASS,[(x,-21,z),(x,-22.3,z),(x,-23.6,z)],(2.48,2.5,1.75),10)


def _spar(m, y, z, reach, binding):
    m.line(WOOD,[(-reach-12,y,z),(reach+12,y,z)],5.4,12)
    m.block((0,y,z),(2*reach+21,10,10))
    for sign in SIDES:
        a = sign*(reach+5)
        m.line(binding,[(a-4,y,z),(a+4,y,z)],6.17,12)
        m.line(BRASS,[(a+sign*6,y,z),(a+sign*8,y,z)],4.7,12)
        # The eye passes over the cloth and round the spar. The standing
        # part is turned back round the neighbouring wrap.
        for turn in range(2):
            x = sign*(reach-9+turn*2.6)
            _binding(m,[(x,y+6.3*cos(k*tau/14),z+6.3*sin(k*tau/14))
                        for k in range(15)],1.23,7)


def _knees(m, high, reach, edge, stripe):
    for hand in SIDES:
        x = hand*187.25
        iron_shoe(m,x,254,49)
        rear = (x,-61,high)
        nose = (x,-reach,edge)
        root = (x,-20,245)
        elbow = (x,-61,274)
        _timber(m,root,elbow,11,6.8,mat=FRESH_CUT,across=(1,0,0))
        _timber(m,(x,-20,264),elbow,9,6.8,across=(1,0,0))
        _timber(m,elbow,rear,11.5,12,mat=CEDAR,across=(1,0,0))
        _timber(m,elbow,nose,10.8,11,across=(1,0,0),tip=.72)
        # Two short rafters and a scarf beneath the fall of the cloth.
        # A straight spar would show through the valley in the middle.
        mid = (x,-(reach+61)*.5,(high+edge)*.5-10)
        _timber(m,(x,-61,high-5),mid,7,8,across=(1,0,0))
        _timber(m,mid,(x,-reach,edge-4),7,8,across=(1,0,0))
        _axis(m,root,elbow,6.9,3)
        _axis(m,elbow,rear,11,1)
        _axis(m,elbow,nose,10,5)
        for y,z in ((-61,280),(-61,high-11),(-reach,edge-5)):
            m.line(IRON,[(x-6.5,y,z),(x+6.5,y,z)],3.6,12)
            m.line(BRASS,[(x-7.5,y,z),(x+7.5,y,z)],1.86,8)
    # Line of shelter. Caps outboard of the cloth are in the house colour.
    _spar(m,-61,high,215,stripe)
    _spar(m,-reach,edge,215,stripe)


def _field(m, high, reach, edge, style):
    fabric, border, inset = (
        (INDIGO, LINEN, OILSKIN), (OILSKIN, INDIGO, PATCH),
        (LINEN, RUSSET, INDIGO), (OILSKIN, PATCH, INDIGO),
    )[style]
    _knees(m,high,reach,edge,RED if style==2 else border)

    def panel(u,v):
        x = 430*u-215
        y = -61-(reach-61)*v
        valley = sin(pi*v)
        width = 8 if style!=3 else 3
        pleat = 1.9*sin(tau*(7*u+.24*v))+.92*cos(tau*(17*u-.39*v))
        z = high+5.78-(high-edge)*v+valley*(pleat-width*(.5+sin(pi*u)**2*.88))
        return x,y,z

    def cloth(i,j):
        if i in (1,46) or j in (1,14):
            return border
        if (i==3 or i==44) and style in (0,2):
            return inset
        if style in (1,3) and i in (9,21,33):
            return PATCH
        if style==1 and (14<=i<18 and 7<=j<10 or 36<=i<39 and 4<=j<6):
            return LINEN
        if style==0 and 22<=i<26 and 6<=j<9:
            return OILSKIN
        return fabric

    bolt(m,(48,16),panel,cloth,repeats=(12,4),gauge=1,
         free=lambda u,v:.26*sin(u*pi)*sin(v*pi)**2)

    # The first row of every hanging lap rests on the forward roller.
    # Leave a break over the passage at the small reed shops.
    pieces = (5,3,7,6)[style]
    for index in range(pieces):
        if style==3 and index in (2,3):
            continue
        def lap(u,v):
            w = (index+u*.989)/pieces
            fold = sin(tau*(1.7*u+.18*v+.071*index))
            lobe = sin(pi*u)**2
            drop = (33+12*lobe, 14+4*lobe, 24+17*lobe,
                    18+13*(index in (0,5))+6*lobe)[style]
            return (428*w-214+.4*v*sin(pi*u),
                    -reach-5-v*(5+2*fold+2*v*cos(tau*2*w)),edge+1-v*drop)

        def hem(i,j):
            if j==6 or style==0 and i in (1,10):
                return border
            if style==2 and index%2 and 4<=i<=7 and j in (2,3,4):
                return inset
            return fabric
        bolt(m,(12,8),lap,hem,gauge=.82,repeats=(2,2),rim=border,
             free=lambda u,v:v**1.35*(.82+.18*sin(u*pi)))
    # A fan of hand-tied strands at each projecting tip.
    for sign in SIDES:
        x,y = sign*220,-reach
        length = (34,42,39,17)[style]
        z = edge-length
        _binding(m,[(x,y,edge),(x,y-6,edge-4),(x,y-4,z+8),(x,y-5,z-1)],1.5)
        for i in range(5):
            t = tau*i/5
            m.line(border if not i%2 else inset,[(x,y-5,z+8),
                   (x+2*cos(t),y-5+2*sin(t),z+1),
                   (x+5*cos(t),y-5+4*sin(t),z-8-2*sin(t))],(1.37,1.69,2.16),6)
        m.turn(BRASS,(x,y-5),[(z+4,3.4),(z+8,4.8),(z+12,2.6)],12)

    for j in range(4):
        v = (j+.5)/4
        z = high-(high-edge)*v-2
        m.block((0,-61-(reach-61)*v,z),(429,(reach-61)/4,13+(high-edge)/4))
    m.block((0,-reach-6,edge-6),(428,10,17))


def awning(m):
    high, reach, edge = (
        (426,214,374), (408,184,349), (430,228,377), (370,138,350),
    )[m.number]
    _field(m,high,reach,edge,m.number)
