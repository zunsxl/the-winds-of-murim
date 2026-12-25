"""Drying at the door. A ropemaker, a net mender and a fish curer."""
from math import cos, pi, sin, tau

from build_shuangjin_doors_props import BRASS, CORD, IRON, PAPER, SIDES, WOOD
from .quay_awnings import iron_shoe
from .quay_freight import FRESH_CUT, _binding, _timber
from .rigging_bench import _shroud
from .shipyard_stocks import CEDAR, RED
from .stocks_lifting import INDIGO


def _rail(m, hand, radius):
    """A fork brace and a removable cross stick, pinned from above."""
    x = hand*187.25
    iron_shoe(m,x,182,50)
    _timber(m,(x,-20,173),(x,-70,198),10,6.8,mat=FRESH_CUT,across=(1,0,0))
    _timber(m,(x,-20,197),(x,-76,197),7,6.8,mat=CEDAR,across=(1,0,0))
    m.block((x,-45,187),(6.8,50,22))
    m.line(WOOD,[(hand*136,-70,208),(hand*283,-70,208)],radius,16)
    m.block((hand*209.5,-70,208),(146,2*radius,2*radius))
    m.turn(IRON,(x,-70),[(193,2.57),(218,2.33),(219,3.8),(221,3.5)],10)
    for u in (hand*142,hand*275):
        m.line(RED,[(u-3.6,-70,208),(u+3.6,-70,208)],radius+.49,14)
        m.line(BRASS,[(u-.8,-70,208),(u+.8,-70,208)],radius+.85,14)


def hawsers(m):
    """Three grades of line, sold in unequal lengths. Tie on the cut sample."""
    _rail(m,-1,8.95)
    for j,(x,l,r,turns) in enumerate(((-161,119,2.45,6),(-211,174,2.74,7),(-259,133,2.31,5))):
        _shroud(m,x,-70,208,l,r,j==0,turns)
    _binding(m,[(-145,-70,213),(-140,-76,216),(-141,-81,187),
                (-147,-86,183),(-152,-90,162),(-148,-91,154)],1.19)
    _timber(m,(-153,-91,145),(-148,-89,167),6.5,1.8,mat=FRESH_CUT,edge=.4)
    m.line(BRASS,[(-149,-88,163),(-149,-92,163)],1.3)


def _loop(m,x,drop,tie):
    _binding(m,[(x-3,-71,drop),(x-3,-78,208),(x-2,-76,214),(x,-70,216),
                (x+2,-64,214),(x+3,-62,208),(x+2,-70,drop),(x-3,-71,drop)],
             1.11,7)
    m.turn(tie,(x,-70),[(drop,4),(drop+2.5,4.24),(drop+4,3.27)],10)


def _float(m,x,y,z,scale,tint):
    m.turn(FRESH_CUT,(x,y),[(z+scale*dz,scale*r) for dz,r in
                            ((-14,2),(-11,5),(-4,7),(4,7),(11,5),(14,2))],12)
    m.turn(tint,(x,y),[(z-4*scale,7.27*scale),(z+2*scale,7.27*scale)],12)
    m.turn(CORD,(x,y),[(z+5*scale,7.05*scale),(z+6.5*scale,6.84*scale)],12)


def mending(m):
    """A wet cast net over the mender's threshold, with a heavy reef below."""
    _rail(m,1,7.54)
    # A diamond courses from knot to knot. Bow the bottom away from
    # the house and gather the sides onto the corners of the header.
    def knot(i,j):
        u,v = i/20,j/22
        a = .5*(1-cos(tau*4*u))
        d = sin(pi*u)
        gather = 1-.16*v-.096*sin(pi*v)
        x = 207+(u-.5)*116*gather+6*v*sin(pi*v)
        y = -70-d*v*(10+6*sin(5*pi*u))+5*v*cos(tau*(u*3+v*.64))
        z = 187-v*(98+37*d)+d*7*sin(2*pi*v)-7*a*(1-v)
        return x,y,z

    for start in range(0,21,2):
        for step in SIDES:
            # Start at the top or enter along one side and continue until
            # the next edge. Every knot belongs to both passes.
            path = [knot(start+j*step,j) for j in range(23) if 0<=start+j*step<=20]
            if len(path)>1:
                _binding(m,path,.64,5)
    for start in range(2,22,2):
        for step in SIDES:
            path = [knot((0 if step==1 else 20)+j*step,start+j)
                    for j in range(min(23-start,21))]
            _binding(m,path,.64,5)
    for j in (0,22):
        _binding(m,[knot(i,j) for i in range(21)],1.71,7)
    for i in (0,20):
        _binding(m,[knot(i,j) for j in range(23)],1.49,7)
    for i in range(0,21,5):
        x,y,z = knot(i,0)
        _loop(m,x,z,RED)
        _float(m,x,y,z-6,.82,INDIGO if i in (5,15) else RED)
    for i in range(1,21,3):
        x,y,z = knot(i,22)
        m.line(CORD,[(x,y,z+1),(x+1,y,z-5)],1.43,7)
        m.turn(IRON,(x+1,y),[(z-11,1.56),(z-8,3.14),(z-4,2.24)],9)
    # Two wooden needles rest through the cord at the end of the spar.
    _binding(m,[(277,-68,210),(277,-74,216),(277,-78,151),
                (277,-74,152),(276,-66,203)],1.2,6)
    for j in range(2):
        x,y = 275+4*j,-76-3*j
        _timber(m,(x+3,-77,131-8*j),(x-4,y,174-6*j),5.7,3,
                mat=FRESH_CUT,edge=.58,tip=.49)
    m.block((210,-74,138),(124,18,115))
    m.block((210,-79,76),(86,19,42))


# Reuse the mottled tin, warm metal and pale salt fields of the street
# plate. Keep the darker bands along the spine and the pale flesh below.
SALT = (2,(.071,.704,.43,.97))
AMBER = (2,(.556,.786,.727,.958))
ASH = (2,(.788,.79,.969,.935))


def _fish(m,x,height,length,width,skew,warm):
    """A fish hung by the narrow part of the tail, head down."""
    y = -70
    def at(u,t,d=0):
        return (x+width*u+skew*(.32+sin(pi*(t-.33))),
                y+d+3.7*skew*sin(3*t-1.17),height-length*t)
    # One closed skin from the snout to the cut between the two lobes.
    stock = ((1,-.23,.065),(.982,-.15,.25),(.94,-.04,.41),
             (.884,.04,.60),(.807,.09,.86),(.765,.107,.88),
             (.673,.155,1.02),(.577,.105,.984),(.481,.071,.82),
             (.393,-.061,.609),(.316,-.085,.428),(.239,-.097,.303),
             (.183,-.07,.22),(.136,-.026,.23),(.087,0,.34))
    rings = []
    for t,c,r in stock:
        rings.append(m.points(at(c+r*cos(k*tau/16),t,3.8*r*sin(k*tau/16))
                              for k in range(16)))
    m.face(ASH,rings[0][::-1])
    m.face(AMBER,rings[-1])
    for i,(a,b) in enumerate(zip(rings,rings[1:])):
        for j in range(16):
            edge = min((j-.5)%16,(.5-j)%16)
            mat = (ASH if edge>=7 else AMBER if edge>4 or warm and edge>3
                   else PAPER if edge>1 else SALT)
            m.face(mat,[a[j-1],a[j],b[j],b[j-1]])
    # The tail forks into two thin, creased fins. Use lofts with a
    # separate shoulder so the tips can dry at slightly different angles.
    for s in SIDES:
        m.loft(AMBER if s<0 else ASH,[[at((c+r*cos(k*tau/8))*s,t,
                    .6*sin(k*tau/8)*s) for k in range(8)] for t,c,r in
                    ((.165,.023,.1),(.11,.19,.31),(.065,.476,.34),
                     (.037,.61,.258),(.005+.009*s,.82,.075))])
        # Gill cover, a small iris, short ventral fins and drying cuts.
        m.line(AMBER,[at(-.19,.889,s*1.2),at(-.19,.889,s*2.69)],1.17,12)
        m.line(IRON,[at(-.19,.889,s*2.6),at(-.19,.889,s*2.84)],.7,10)
        m.line(ASH,[at(-.58,.782,s*1.94),at(-.24,.801,s*3.1),
                    at(.18,.799,s*3.32),at(.61,.779,s*2.5)],.29,6)
        m.line(AMBER,[at(.19,.763,s*3.1),at(.36,.726,s*3.78),
                      at(.51,.647,s*4.6)],(.87,1.39,.18),7)
        for j in range(3):
            t = .67-.067*j
            reach = 3.86-.19*j
            m.line(AMBER,[at(-.36,t-.039,s*(reach-.71)),at(.08,t,s*reach),
                          at(.53,t+.037,s*(reach-.3))],(.18,.3,.21),6)
    # Lead the end around the tail and back up to the peg.
    u,v,z = at(-.07,.184)
    _binding(m,[(x,y,189),(u,v-1.6,z+6),(u,v-1.6,z),(u+2.48,v,z),
                (u,v+1.7,z),(u-2.48,v,z),(u,v-1.6,z)],.91,7)


def curing(m):
    _rail(m,1,7.54)
    for i,(height,length,width,skew) in enumerate((
        (174,66,7.84,1.34),(162,57,6.86,-1.55),(149,73,7.87,.48),
        (169,64,7.1,-1.09),(151,69,8.47,1.51),(166,60,6.52,-.8),
    )):
        x = 154+21.45*i
        _loop(m,x,186,INDIGO)
        _fish(m,x,height,length,width,skew,i in (0,2,3,5))
    m.block((208,-70,139),(128,17,107))
