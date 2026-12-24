"""Tools that travel with the work in the five Keel Lane shops."""

from math import cos, pi, sin, tau

from build_shuangjin_details import BLUE, BRASS, CLAY, DISK, IRON, LINEN, WOOD
from regions.shuangjin.d1.keel_trades import HIDE, OAK, SIDES, TOW, _beam, _thread
from regions.shuangjin.d2.cartway_goods import _pin, _turn


def _board(m, w, d, h, *, rim=True):
    """A flat-bottomed salver with pegged mitres."""
    m.block((0,0,0),(w,d,h),WOOD,.67)
    if rim:
        for side in SIDES:
            x = side*(w/2-1.3)
            m.block((x,0,h-.21),(2.6,d,2.5),OAK,.39)
            m.block((0,side*(d/2-1.3),h-.21),(w-5,2.6,2.5),WOOD,.34)
            for hand in SIDES:
                m.spin((x,hand*(d/2-4),h+2),(.96,.96,.54),DISK,BRASS,8)
    m.hulls.append(((0,0,0),(w,d,h)))


def _coil(m, x, y, z, r, turns, color):
    """Run a single line up the stack. Lash it in two places."""
    def winding(u, lay=0, offset=0):
        a = tau*u
        b = a*7+lay
        radius = r+sin(2.6*a)*.31+offset*cos(b)
        return (x+radius*cos(a),y+(radius-.8)*sin(a),
                z+1.26+2.24*u+offset*sin(b))

    path = [winding(i/36) for i in range(36*turns+1)]
    m.cord(path,1.07,color)
    # Two raised strands. Walk the lay around the moving normal of each turn.
    for lay in (0,pi):
        m.cord([winding(i/48,lay,.88) for i in range(48*turns+1)],.45,color,6)
    for side in SIDES:
        cy = y+side*(r-.8)
        for dx in (-.75,.75):
            m.cord([(x+dx,cy+b,z+c) for b,c in (
                (-1.65,.3),(1.66,.3),(1.93,turns*2.17+2),
                (-1.83,turns*2.17+2),(-1.65,.3),
            )],.57,HIDE,6)
    return path[-1]


def splicing(m):
    """Hawser in a tray, standing bobbin, an awl and long tapered wooden fid."""
    _board(m,70,37,3)
    end = _coil(m,-14,1,2.9,12,5,TOW)
    m.cord([end,(-2,3.1,14.9),(-1,4.9,14),(1,6.2,11),(4,7,7),
            (7,7.3,4.8),(9,7.1,4.3),(12,6.7,4.2),(15,5.4,4.15),
            (17,3.2,4.15),(18,.6,4.15),(17.8,-1.4,4.15),(16.6,-3.6,4.13),
            (14.4,-5.3,4.1),(12,-6.2,4.1),(8.6,-6.9,4.1),(5,-6.9,4.1)],1.2,TOW)
    _thread(m,23,5,2.96,4.9,37,LINEN)
    m.spin((23,5,37.8),(11,11,2.9),DISK,HIDE)
    _turn(m,(23,5,40.2),(23,5,43),[(0,2.1),(1,1.4)],BRASS)
    _turn(m,(-31,-12,17.2),(12,1,17.2),
          [(0,2.7),(.04,3.3),(.13,3.2),(.19,4),(.31,3.31),(.79,1.52),(1,.28)],WOOD)
    _turn(m,(-27,-10.79,17.2),(-25,-10.18,17.2),[(0,3.49),(1,3.5)],BRASS)
    _turn(m,(30,-12,5.3),(14,-12,5.3),
          [(0,1.4),(.06,2.4),(.45,2.1),(.81,2.3),(.98,2.4),(1,1.35)],OAK)
    m.cord([(14.3,-12,5.3),(5,-12,5.3),(-4,-11,6)],.61,IRON)
    m.hulls.extend([((-14,0,3),(26,24,14)), ((23,5,3),(14,14,40))])


def adze(m):
    """The loose blade and scarf sample share the same caulking board."""
    _board(m,117,58,4,rim=False)
    for side in SIDES:
        x = side*35
        m.block((x,11,3.75),(43,22,10),WOOD,.63)
        m.block((side*13.5,11,3.8 if side<0 else 9.14),(27.7,22,4.8),OAK,.37)
        for a in (-1,1):
            m.spin((x+a*13,11,13.35),(3,3,1),DISK,IRON,10)
    # Scarf keys fanned on the bare heel of the board.
    for j in range(4):
        y = -22+j*6.4
        _beam(m,(-53,y,6.4),(-33,y-1,5.2),4.7,4.6,HIDE,taper=.48)
    # Hewing adze, its socket drifted through a forged raised cheek.
    _turn(m,(50,-18,7.5),(-18,0,11.7),
          [(0,2.7),(.033,3.8),(.12,3.3),(.53,2.68),(.86,3.25),(1,3.64)],WOOD,16)
    _turn(m,(47,-17.2,7.7),(39,-15.1,8.2),
          [(0,3.54),(.15,3.8),(.85,3.47),(1,3.34)],HIDE)
    # Turn the iron from the edge at the table up to the butt.
    rings = []
    for y,z,w,d in ((-21,4.15,21,1.2),(-17,6.5,20,3.7),
                    (-10,11,10.9,5.7),(-3,13,10.3,7.8),(2,14,8.7,8.3)):
        x = -13-.15*y
        rings.append([(x+u,y,z+v) for u,v in (
            (-w/2,-d/2),(-w/2,d/2),(w/2,d/2),(w/2,-d/2),
        )])
    m.loft(rings,IRON)
    _beam(m,(-14,1,13),(-15,7,30.4),7.5,8.5,IRON,taper=.76)
    _turn(m,(-18,-2,14),(-20,-2,14),[(0,2.3),(1,2)],BRASS)
    # Thin curls above the planed edge of the joint.
    for j in range(4):
        length = 2+(j%3)
        path = []
        for i in range(25):
            a = 1.52*tau*i/24
            path.append((20+5*j+length*sin(a),5+j+length*cos(a),14+i*.28))
        m.cord(path,.46,TOW,6)
    m.hulls.extend([((0,11,4),(112,22,10)),((-13,-5,4),(18,23,27)),
                    ((22,-14,4),(60,9,10))])


def _needle(m, a, b):
    """A blunt sail needle, flattened at the eye, with thread still in it."""
    x,y,z = a
    _turn(m,a,b,[(0,.68),(.11,.78),(.2,.59),(.82,.51),(1,.13)],IRON,8)
    m.cord([(x,y,z),(x-1.9,y,z+.7),(x-4,y,z+.3),(x-4.6,y,z-.4),
            (x-3,y,z-1),(x,y,z-.2)],.26,BRASS,6)


def patch_kit(m):
    """A sailmaker's leather palm. Seat the dimpled iron in the broad strap."""
    _board(m,80,48,3.4)
    for j in range(3):
        m.block((-12,-1,3.2+j*1.8),(45-j,32-2*j,2.1),LINEN if j%2==0 else BLUE,.38)
    for i in range(14):
        m.block((-31.8+2.7*i,-12,8.68),(1.36,.59,.62),TOW,.12)
    # Worn thumb loop with high edges, and the recessed thimble which
    # drives the eye of the needle through a double thickness of sail.
    m.block((-16,0,8.73),(19,16,3),HIDE,.6)
    for dx in (-3,0,3):
        m.hoop((-18+dx,0,12.41),(10,6.8),1.74,HIDE)
    for side in SIDES:
        m.cord([(-24,side*5,10),(-27,side*5,14),(-27,side*3,17.5),
                (-22,side*2,20),(-18,side*2,17.2),(-19,side*5,11)],1.44,OAK)
    m.spin((-9,-1,11.45),(10,10,1.9),DISK,BRASS,18)
    m.spin((-9,-1,12.84),(7.6,7.6,1.34),DISK,IRON,16)
    for i in range(7):
        t = tau*i/7
        m.spin((-9+2.35*cos(t),-1+2.35*sin(t),14.05),(.62,.62,.28),DISK,BRASS,7)
    _needle(m,(-21,-9,9.36),(6,-6,9.38))
    m.cord([(-25,-9,9.34),(-28,-4,9.4),(-29,4,9.5),(-26,10,10),
            (-17,12,9.32),(-4,13,9.4),(5,10,9.6),(8,8,10.2),
            (18,9,9.1),(25,8,9.4)],.32,LINEN,6)
    _thread(m,25,8,3.32,5.8,16.93,BLUE)
    m.spin((19,-10,3.2),(12,12,3.8),DISK,CLAY,16)
    m.spin((19,-10,6.5),(10,10,4.5),DISK,TOW,16)
    m.cord([(18,-11,10.3),(19,-9,13.8),(18,-8,15.6)],.7,LINEN,8)
    m.hulls.extend([((-11,0,3.4),(44,30,15)),((25,8,3.4),(17,17,17)),
                    ((19,-10,3.4),(12,12,7.5))])


def _shuttle(m, x, y, z):
    # A forked toe to let out the line and an eye at the opposite end.
    _beam(m,(x-15,y,z),(x+16,y,z),2.6,5.7,WOOD)
    for side in SIDES:
        _beam(m,(x-14,y+side*1.7,z),(x-23,y+side*3,z),2.4,2.4,OAK,taper=.63)
        _beam(m,(x+14,y+side*1.9,z),(x+23,y,z),2.6,2.43,WOOD,taper=.47)
    for i in range(13):
        u = x-9.5+i*1.55
        m.cord([(u,y+4*cos(tau*j/10),z+2.4*sin(tau*j/10))
                for j in range(11)],.85,LINEN if i%6 else TOW,7)


def bobbers(m):
    _board(m,86,42,3.7)
    end = _coil(m,23,1,3.5,12.4,5,TOW)
    # Marker wands are threaded through the corks.
    for i in range(3):
        x,y = 16+7*i,-2+4*(i%2)
        _turn(m,(x,y,3.5),(x+1.7*i,y,35.7-i),
              [(0,1.06),(.22,1),(.3,2.8),(.48,3.6),(.67,3.1),(.8,1.23),(1,.82)],
              (OAK,LINEN,CLAY)[i],12)
        _turn(m,(x+i*.76,y,17),(x+i*.91,y,19),[(0,3.77),(1,3.76)],BLUE,12)
    m.cord([end,(33,7,14),(29,12,14),(20,13,14),
            (14,10,14),(4,6,7),(-6,6,6.8)],1,TOW,6)
    _shuttle(m,-15,-9,6.8)
    _shuttle(m,-15,5.6,6.8)
    for i in range(4):
        u = -30+8*i
        m.spin((u,13,3.5),(7.5,7.5,5.5),DISK,IRON,10)
        m.spin((u,13,8.7),(2.6,2.6,.6),DISK,OAK,9)
    m.hulls.extend([((-16,0,3.7),(45,26,7)),((23,0,3.7),(26,25,14)),
                    ((23,0,17.7),(20,10,17))])


def blocks(m):
    """A purchase set up on its bight, with cheeks and moving sheaves."""
    _board(m,66,44,3)
    _coil(m,-15,2,2.9,12,5,TOW)
    m.block((13,0,2.9),(28,25,2.8),HIDE,.5)
    for x,z in ((8,14),(17,36)):
        for hand in SIDES:
            y = hand*6
            _turn(m,(x,y-1.9,z),(x,y+1.9,z),
                  [(0,7.3),(.14,8.3),(.86,8.3),(1,7.3)],WOOD,18)
            m.block((x,y,z-6.8),(14,3.4,13.6),OAK,.6)
        _turn(m,(x,-4.5,z),(x,4.5,z),[(0,7),(.12,7.2),(.24,5.2),
              (.76,5.2),(.88,7.2),(1,7)],BRASS,20)
        _turn(m,(x,-9.5,z),(x,9.5,z),[(0,2.2),(.04,2.6),(.96,2.6),(1,2.2)],IRON,12)
        _pin(m,x,-9.12,z,1.2)
        m.cord([(x+9.3*cos(i*tau/18),-2.3,z+9.3*sin(i*tau/18)) for i in range(19)],1.48,HIDE)
    m.cord([(-7,-6,14),(-4,-9,12),(1,-2,9),(3,0,9),
            (10,0,8),(14,0,12),(24,0,34),(23,0,39),
            (21,0,42),(17,0,43),(13,0,41),(10,0,38),
            (1,0,15),(2,0,11),(5,0,8),(7,0,7.7)],1.43,TOW,8)
    m.cord([(8,0,19),(6,0,23),(6,0,27),(11,0,32)],1.86,TOW)
    m.cord([(18,-2,44),(21,-2,49),(17,-2,52),(13,-2,50),(15,-2,47)],1.85,IRON,10)
    m.hulls.extend([((-15,2,3),(27,25,13)),((12,0,3),(26,19,43))])


def needle_case(m):
    """An open sewing box from the sail loft. One spool is out on the cloth."""
    _board(m,74,42,3.22)
    for hand in SIDES:
        m.block((hand*24-8,1,3),(3,32,12),OAK,.34)
        m.block((-8,1+hand*14.5,3),(47,3,12),WOOD,.38)
        m.block((hand*14-8,15,13.23),(7,6,2.7),BRASS,.54)
        _pin(m,hand*14-8,-14.77,9,1.31)
    m.block((-8,0,4),(44,26,4),HIDE,.53)
    m.block((-4,1,7),(2,26,6.7),WOOD,.32)
    m.block((-8,-15.3,9),(6.1,1.45,7.2),BRASS,.25)
    _pin(m,-8,-16,12,.88,IRON)
    # Back of the lid lies against the brass stays. A small split of
    # paper behind the two ties carries the household's unfinished note.
    _beam(m,(-8,15,14),(-8,19,39),50,3.5,WOOD)
    _beam(m,(-8,12.4,16),(-8,16.1,36),43,2.1,BLUE)
    _beam(m,(-10,11.54,18),(-10,14.14,33),18,1.12,6)
    _pin(m,-10,13.5,31.7,.94)
    for i in range(5):
        _beam(m,(-16+3*i,11,20+i%2),(-16+3*i,12.78,30-i%3),.47,1.12,IRON)
    for x,color in ((-22,LINEN),(-11,CLAY)):
        _thread(m,x,2,7.85,3.1,12,color)
    for j in range(3):
        m.block((6,0,7.7+j*2),(15,18,2.15),LINEN if j%2 else TOW)
    _needle(m,(3,-8,14.3),(10,6,14))
    m.block((25,-2,3.1),(16,25,3.7),LINEN)
    _thread(m,25,-2,6.76,4.1,13,BLUE)
    m.cord([(25,-6,13),(23,-9,8),(21,-11,7),(12,-17,6),
            (3,-18,6),(-8,-15,10)],.42,LINEN,6)
    m.hulls.extend([((-8,1,3.22),(50,31,13)),((-8,16,16),(49,5,22)),
                    ((25,0,3.22),(15,24,15))])


BUILDERS = {
    "SM_Int_Decor_57": splicing,
    "SM_Int_Decor_58": adze,
    "SM_Int_Decor_59": patch_kit,
    "SM_Int_Decor_60": bobbers,
    "SM_Int_Decor_61": blocks,
    "SM_Int_Decor_62": needle_case,
}
