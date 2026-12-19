"""SJ022 ART-033. X along the street; Y across it. Dimensions in cm.

Blender -b -t 2 --factory-startup --python-exit-code 1 -P this.py
Use -- --preview-only for the CPU contact-sheet pass.
"""
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shuangjin_common as sj
from build_shuangjin_world_infra import SIDES, TILE, PortMesh, cell, run, section

WOOD = 'TimberWrap'
STONE = 'ConnectiveStoneClamp'
PLASTER = 'WeatheredPlasterClamp'
CLOTH = 'BazaarClothClamp'
PLAIN = (STONE, (.01, .259, .99, .491))
SCROLL = (STONE, (.01, .009, .99, .241))
BED = (STONE, (.01, .509, .99, .99))
LIME = (PLASTER, (.01, .134, .99, .991))
COPING = (PLASTER, (.01, .009, .99, .115))
FLAG = ('CurvedFlagstoneClamp', (.197, .39, .803, .473))
BRASS = cell('JoineryClamp', 3, 1)


def series(start, end, count):
    return [start+(end-start)*j/count for j in range(count+1)]


def shrine_post(m, x, y, radius, height):
    """Five bedded stones. Chart the long face along the dressed atlas band."""
    m.box(PLAIN, (x,y,(height+39)/2), (2*radius-3,2*radius-3,height-40))
    levels = series(39,height,5)
    for k,(base,head) in enumerate(zip(levels, levels[1:])):
        rings = []
        for z,cut in ((base+.14,.56),(base+.70,0),(head-.70,0),(head-.14,.56)):
            r = radius-cut
            s = r-1.7+cut*.5
            rings.append(m.points((x+a,y+b,z) for a,b in (
                (-s,-r),(s,-r),(r,-s),(r,s),(s,r),(-s,r),(-r,s),(-r,-s))))
        m.face(rings[0][::-1], PLAIN)
        m.face(rings[-1], PLAIN)
        for layer,(low,high) in enumerate(zip(rings,rings[1:])):
            for i in range(8):
                ids = [low[i-1],low[i],high[i],high[i-1]]
                uv = None
                if layer==1:
                    # A long uncut shaft would stretch the 0.23-wide strip
                    # over eight metres. V runs back along each tangent.
                    u = .35+.075*((k+3*i+int(y>0)+radius//3)%5)
                    v = .592+.033*((2*k+i+radius//4)%3)
                    dx = (m.verts[ids[1]]-m.verts[ids[0]]).length*.0016
                    dz = (head-base-1.4)*.0016
                    if (k+int(y>0)+radius//4)%2:
                        dz,dx = -dz,-dx
                    uv = [(u-dz,v+dx),(u-dz,v-dx),(u+dz,v-dx),(u+dz,v+dx)]
                m.face(ids, PLAIN, uv)


def column(m,x,y,r,height,stone=False):
    for z,a,b in ((0,1.55,1.55),(10,1.5,1.31),(20,1.25,1.25),(33,1.45,1.45)):
        m.box(PLAIN if z!=20 else SCROLL,(x,y,z+6),(2*r*a,2*r*b,12),1.7)
    if stone and m.name in ('SM_Conn_Paifang_06', 'SM_Conn_Paifang_03'):
        shrine_post(m,x,y,r,height)
    elif stone:
        m.box(PLAIN,(x,y,(height+39)/2),(2*r,2*r,height-39),1.7)
    else:
        m.tube(WOOD,[(x,y,z) for z in (40,46,55,height-24,height)],
               [r*1.18,r*1.2,r,r*.89,r],20)
    m.block((x,y,21),(r*3,r*3,42))
    m.block((x,y,height/2),(r*2,r*2,height))


def bracket(m,x,y,z,scale=1):
    """Crosswise bearing arms, alternating saddles and projecting lower knees."""
    for level in range(3):
        arm = (43+level*28)*scale
        base = z+level*16*scale
        for a,b in ((arm,15*scale),(15*scale,arm)):
            m.box(WOOD,(x,y,base+6*scale),(a,b,12*scale),1.3)
            for side in SIDES:
                m.box(WOOD,(x+side*(a-b if a>b else 0)*.44,y+side*(b-a if b>a else 0)*.44,
                            base+14*scale),(17*scale,17*scale,9*scale),1)


def roof(m,width,depth,eave,peak,*,offset=0,across=False,hip=0,shop_cut=0):
    """Paired concave tile beds with kicked corners and individually seated drip rolls."""
    half = width/2
    rise = peak-eave-26
    def point(u,v,dz=0):
        x = u*half*(1-hip*(1-abs(v)))
        y = v*(depth/2-(shop_cut if v<0 else 0))
        z = eave+rise*(1-abs(v))**1.65+(12+rise*.26*abs(v))*u**6+dz
        return (-y,x+offset,z) if across else (x,y,z)
    for side in SIDES:
        vs = series(0,side,6)
        for v,w in zip(vs,vs[1:]):
            a,b = sorted((v,w))
            m.loft([[point(u,t,dz) for t,dz in ((a,-8),(b,-8),(b,0),(a,0))]
                    for u in series(-1,1,20)], TILE)
        for j,u in enumerate(series(-.978,.978,math.ceil(width/15))):
            m.tube(TILE,[point(u,v*.979) for v in vs],4.2,10)
            m.tube(TILE,[point(u,v) for v in (side*.94,side*.985)],5.1,12)
            if not j%2:
                m.tube(WOOD,[point(u,v*.975,-13) for v in vs],6.5,8)
        m.tube(WOOD,[point(u,side*.91,-13) for u in series(-.99,.99,24)],7,8)
        m.tube(TILE,[point(side*.973,v,3) for v in series(-.97,.97,24)],6,10)
    m.tube(TILE,[point(u,0,-3) for u in series(-.98,.98,32)],8,12)
    for side in SIDES:
        m.tube(TILE,[point(side*u,0,dz) for u,dz in ((.84,0),(.93,3),(.97,8),(.98,15))],
               (9,9,6,3),10)
    # True oriented boxes, never a wedge spanning the walkable void.
    for a,b in zip(series(-1,1,8),series(-1,1,8)[1:]):
        m.beam(WOOD,point(0,a,-11),point(0,b,-11),(width*.78,9),solid=True)


def wish_tablet(m, y, rail, index, empty):
    """Cord, pin and shoulder cut. Tilt the hanging part from its peg."""
    top = rail-6-index%3
    m.tube(WOOD, [(8,y,rail),(15,y,rail),(16,y,rail)], (1,1,1.5), 8)
    if empty:
        # One tie stays on its peg while the tablet is on the writing shelf.
        m.tube(WOOD, [(14,y,rail),(14,y-2,top-3),(12,y-1,top-15)], .58, 6)
        return
    first = len(m.verts)
    half = 5.2+index%2*.35
    height = 19+index%4
    for s in SIDES:
        m.beam(WOOD, (14,y,rail), (15,y+s*1.8,top-2.5), 1)
    def outline(x, inset):
        a = half-inset
        return [(x,y+u,top-z) for u,z in ((-a,height-inset),(a,height-inset),
                (a,3+inset),(a-2,inset),(2-a,inset),(-a,3+inset))]
    face = WOOD if index%3==0 else LIME
    m.loft([outline(12,0),outline(14.3,0),outline(14.8,.5)], WOOD, top=face)
    m.tube(WOOD, [(14.4,y,top-3),(15.6,y,top-3)], 1, 8)
    mark = LIME if face==WOOD else WOOD
    # Press a sprig or lotus near the foot, leaving the writing field clear.
    # The tapered leaves are solid, not floating two-sided cut-outs.
    def leaf(a, b, width):
        dy,dz = b[0]-a[0],b[1]-a[1]
        r = width/math.hypot(dy,dz)
        def shape(x):
            return [(x,y+a[0]+t*dy-u*dz*r,top-height+a[1]+t*dz+u*dy*r)
                    for t,u in ((0,0),(.42,-1),(.78,-.64),(1,0),(.58,1),(.28,.7))]
        m.loft([shape(14.6),shape(15.03)], mark)
    if index in (1,3,8,10):
        hand = -1 if index<5 else 1
        end = 1.7*hand
        m.beam(mark, (14.81,y-end,top-height+2.8), (14.81,y+end*.4,top-height+8.4), .46)
        leaf((-.7*hand,4.8),(2.9*hand,6.8),.53)
        leaf((-.13*hand,6.3),(-2.8*hand,9),.46)
        leaf((.35*hand,7.4),(2.1*hand,10.5),.44)
    elif index in (2,5,6,12):
        for s in SIDES:
            leaf((0,3.2),(s*2.98,5.8),.65)
        leaf((0,3.2),(0,7.5),.81)
    angle = math.radians((1.9,-1.4,0,.6,-2.1,1)[index%6])
    c,s = math.cos(angle),math.sin(angle)
    for v in m.verts[first:]:
        a,b = v.y-y,v.z-rail
        v.y,v.z = y+c*a-s*b,rail+s*a+c*b


def tablet_shelf(m, writing):
    """A shallow counter on housed brackets. Faces +X towards the visitor."""
    for s in SIDES:
        m.beam(WOOD, (11,s*29,62), (39,s*29,94), 7)
        m.box(WOOD, (27,s*29,93), (41,7,7), .7)
    m.box(WOOD, (27,0,99), (43,76,6), .8, solid=True)
    m.box(WOOD, (29,0,103), (31,60,2), .35)
    for y in (-28,28):
        m.box(WOOD, (29,y,105), (31,2,3), .3)
    if writing:
        # One tablet has been set down at an angle next to the brush pot.
        with m.frame((31,-7,104),-13):
            m.box(WOOD, (0,0,1.3), (21,11,2.6), .4, cap=LIME)
            m.tube(WOOD, [(8,0,2),(8,0,3.4)], 1.1, 8)
            m.tube(WOOD, [(8,0,3),(12,-3,2),(13,-7,.6),(11,-10,.6)], .53, 6)
        m.tube(WOOD, [(31,16,z) for z in (104,107,117,120)], (6,5,5.6,6), 12)
        for j in range(-2,3):
            m.beam(WOOD, (31+j,16,119), (30+j*2.8,16+j,138-abs(j)*3), 1.4)
    else:
        for i in range(3):
            with m.frame((27,-10,104+i*2.7), i*6-5):
                m.box(WOOD, (0,0,1.35), (21,11,2.7), .42, cap=LIME)
        m.box(WOOD, (27,-10,113), (2,14,2), .3)
        for y in (-16,-4):
            m.box(WOOD, (27,y,108.5), (2,1,8.5))
        m.tube(PLAIN, [(35,14,z) for z in (104,105,108,110)], (5,5,8,8), 12)


def tide_register(m, side, inner, outer):
    """A roofed tablet rail between the two gate piers, beyond the full opening."""
    center = (inner+22+outer-16)/2
    with m.frame((0,side*center,0),0):
        # Bridge the 69 cm gap between the runners. Fit the last arris
        # to their bevels, giving the visitor a continuous writing step.
        half = (outer-22-inner-28)/2
        run = m.row['spanCm'][0]/2
        rings = []
        for z,cut,lip in ((0,2.4,0),(2.4,0,0),(17.6,0,0),(20,2.4,2.4)):
            rings.append([(i*(run-cut),j*(half+lip),z)
                          for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))])
        m.loft(rings, PLAIN)
        m.block((0,0,10), (run*2,half*2,20))
        m.box(PLAIN, (0,0,38.5), (35,84,39), 1.6, solid=True)
        m.box(SCROLL, (0,0,64), (39,79,12), 1.1, solid=True)
        m.box(WOOD, (0,0,84), (26,79,30), 1.4, solid=True)
        for s in SIDES:
            m.box(WOOD, (0,s*35,164), (22,10,190), 1)
            m.box(WOOD, (0,s*35,238), (31,12,7), 1)
            m.box(WOOD, (0,s*35,248), (98,10,9), 1)
            for face in SIDES:
                m.beam(WOOD, (face*8,s*35,211), (face*43,s*35,245), 6)
        # Four edge rails meet the uprights. The centre stays open behind the slips.
        m.block((0,0,178), (20,79,159))
        for row, z in enumerate((151,182,213,244)):
            m.box(WOOD, (0,0,z), (18,70,5), .7)
            for face in SIDES:
                with m.frame((0,0,0),180 if face<0 else 0):
                    for j in range(4):
                        code = (row*7+j*3+side+2*face)%13
                        empty = (row==1 and j==2 and face==side) or (row==3 and j==0 and side<0)
                        wish_tablet(m, (j-1.5)*14, z, code, empty)
        for face in SIDES:
            with m.frame((0,0,0),180 if face<0 else 0):
                tablet_shelf(m, face==side)
        m.box(WOOD, (0,0,258), (26,83,12), 1.2)
        for y in (-31,31):
            m.box(WOOD, (0,y,273), (11,11,29), .8)
        m.box(WOOD, (0,0,287), (12,86,10), 1.1)
        for face in SIDES:
            # Short rafters and a tiled hood sit below the existing lamp brackets.
            m.box(WOOD, (face*43,0,255), (12,86,8), .7)
            for y in (-33,0,33):
                m.beam(WOOD, (0,y,286), (face*55,y,251), 7)
            for i in range(6):
                y = (i-2.5)*15
                m.beam(TILE, (0,y,292), (face*57,y,256), (15.2,6))
                m.tube(TILE, [(face*2,y,295),(face*58,y,260)], 3.6, 9)
                m.tube(TILE, [(face*54,y,258),(face*60,y,258)], 4.2, 10)
        m.tube(TILE, [(0,y,z) for y,z in ((-48,302),(-42,298),(42,298),(48,302))],
               (5,6,6,5), 12)


def shrine_lintel(m,inner,outer):
    """A pale, pierced tide gate. The tower rises through the upper lights."""
    def course(mat, center, size, bevel, solid=False):
        # Build along U, then lay the stone across the opening. In the
        # unturned chart its soffit takes the short edge of the atlas.
        thick,span,high = size
        if solid:
            m.block(center,size)
        with m.frame(center,90):
            m.box(mat,(0,0,0),(span,thick,high),bevel)

    def bar(y,z,span,high,thick):
        course(PLAIN,(0,y,z),(thick,span,high),1.7,solid=True)
        for s in SIDES:
            course(SCROLL,(s*thick/2,y,z),(5,span-12,high-8),.7)

    def opening(lo,hi,y,w):
        # Pierced diamonds seated into the shoulders, front and back open.
        z = (lo+hi)/2
        for s in SIDES:
            for t in SIDES:
                m.beam(PLAIN,(0,y+s*(w/2-4),z),(0,y,(lo if t<0 else hi)),(13,10))
        for tip in (lo,hi):
            m.box(SCROLL,(0,y,tip),(18,24,22),1.6)

    bar(0,609,2*inner+85,36,51)
    bar(0,872,2*inner+91,34,59)
    # Stepped cloud knees, with a clear central sight line from the market.
    for s in SIDES:
        y = s*(inner+outer)/2
        span = outer-inner
        bar(y,479,span+70,31,44)
        bar(y,788,span+76,32,48)
        for a,b in ((494,632),(632,772)):
            opening(a,b,y,span-20)
        bar(y,632,span,20,32)
        for j,length in enumerate((142,109,74,37)):
            course(PLAIN,(0,s*(inner-length/2),583-j*15),(37,length,17),1.7)
        for u in (inner,outer):
            z = 935 if u==inner else 857
            m.tube(PLAIN,[(0,s*u,z+i) for i in (-1,5,10,14,15)],
                   (16,14,11,6,3),16)
        # Short timber lamp arms on the inner piers. The lanterns hang
        # outside the processional span, in front of the stone drums.
        for face in SIDES:
            x = face*103
            m.box(WOOD,(face*57,s*inner,375),(120,13,13),1.3)
            m.beam(WOOD,(face*19,s*inner,320),(face*73,s*inner,372),10)
            m.box(SCROLL,(face*24,s*inner,371),(12,30,30),1.2)
            m.tube(WOOD,[(x,s*inner,z) for z in (369,362,358)],(3,2,3),10)
            m.box(WOOD,(x,s*inner,357),(48,11,6),.65)
    # A carved tide frieze below the tracery. Turn every other curl back
    # to the next wave so the relief continues across the centre seam.
    course(PLAIN,(0,0,670),(26,inner*2,87),1.8,solid=True)
    bar(0,719,inner*2,19,42)
    for face in SIDES:
        for y in series(-246,246,6):
            for s in SIDES:
                path = [(face*16,y+s*(20+r*math.cos(t)),669+r*math.sin(t))
                        for t in series(0,math.tau*1.46,24) for r in (19-1.78*t,)]
                m.tube(SCROLL,path,3.8,8)
        course(SCROLL,(face*14,0,641),(6,inner*2-32,16),.7)
    # Flank a raised lotus roundel with three open lights to either side.
    course(PLAIN,(0,0,793),(29,202,140),1.8,solid=True)
    for s in SIDES:
        for j in range(4):
            y = s*(102+j*68)
            m.box(PLAIN,(0,y,792),(23,12,136),1.2,solid=True)
            if j<3:
                opening(726,856,y+s*34,68)
        m.tube(SCROLL,[(s*x,0,793) for x in (14,19,22)],(65,63,59),40)
        m.tube(PLAIN,[(s*x,0,793) for x in (21,24,31)],(20,18,13),20)
        for i in range(12):
            a = i*math.tau/12
            # Low-relief stone petals with a raised spine.
            def pt(x,r,b):
                return (s*x,r*math.cos(a)-b*math.sin(a),793+r*math.sin(a)+b*math.cos(a))
            # The end points turn straight out of the stone. Projecting
            # a whole twisted quad onto YZ would collapse its tip edge.
            # Run U radially and V along each of the four rising ribs.
            rows, chart = [], {}
            for x,w in ((21,9),(25,7),(28,1.5)):
                rib = ((17,0),(39,-s*w),(58,0),(39,s*w))
                row = m.points(pt(x,r,b) for r,b in rib)
                rows.append(row)
                for j,(r,b) in zip(row,rib):
                    rise = math.hypot(x-21,9-abs(b)) if b else x-21
                    chart[j] = (.5+.0036*(r-39), .605+.0036*rise)
            m.face(rows[0][::-1], PLAIN)
            m.face(rows[-1], PLAIN)
            for lo,hi in zip(rows,rows[1:]):
                for j in range(4):
                    ids = [lo[j-1],lo[j],hi[j],hi[j-1]]
                    m.face(ids, PLAIN, [chart[k] for k in ids])
    course(PLAIN,(0,0,903),(49,438,33),1.8,solid=True)
    bar(0,929,479,25,66)
    course(PLAIN,(0,0,945),(76,492,10),1.2)


def customs_paifang(m, d, w, h, clear, inner, outer):
    """Song Maritime Customs stone-and-timber civic archway (CONN_D3_003 / SM_Conn_Paifang_03).

    Coursed octagonal limestone piers & drum buttresses, pierced stone cloud-scroll frieze,
    framed central Customs plaque, stepped timber dougong brackets carrying multi-tier upturned
    concave clay-tile eaves, and outer-pier lantern hanger arms (100% clear below z=420 cm).
    """
    def course(mat, center, size, bevel, solid=False):
        thick, span, high = size
        if solid:
            m.block(center, size)
        with m.frame(center, 90):
            m.box(mat, (0, 0, 0), (span, thick, high), bevel)

    # 1. Four coursed beveled octagonal limestone piers + drum buttresses
    for side in SIDES:
        for y, r, top in ((inner, 22, 650), (outer, 16, 565)):
            yy = side * y
            column(m, 0, yy, r, top, True)
            for z in (clear + 28, top - 22):
                m.box(SCROLL, (0, yy, z), (2 * r + 8, 2 * r + 8, 18), 1.2)
            # Stepped base runner hitting exact X=[-140..140] and outer Y=[-540..540]
            m.box(PLAIN, (0, yy, 10), (d, 2 * r + 12, 20), 2.2, solid=True)
            for s in SIDES:
                x = s * r * 2.15
                m.box(PLAIN, (x, yy, 47), (2 * r + 3, 2 * r, 58), 2.8, solid=True)
                m.beam(PLAIN, (x, yy, 65), (0, yy, 137), 2 * r - 3)
                m.tube(SCROLL, [(x, yy + q * (r + 3), 70) for q in SIDES], r * 1.10, 24)
        # Side-bay lintels & carved stone frieze between inner & outer piers
        ym = side * (inner + outer) / 2
        span_s = outer - inner
        for z in (clear + 36, 548):
            course(PLAIN, (0, ym, z), (40, span_s + 64, 24), 1.6, solid=True)
            for face in SIDES:
                course(SCROLL, (face * 21.5, ym, z), (3, span_s + 46, 17), 0.5)
        course(LIME, (0, ym, (clear + 48 + 536) / 2), (18, span_s - 24, 536 - clear - 48), 0.8, solid=True)
        for face in SIDES:
            course(SCROLL, (face * 10.5, ym, (clear + 48 + 536) / 2), (3, span_s - 34, 46), 0.5)
        # Stepped timber dougong & upturned clay-tile side wing roofs (Y <= 536, X <= 134, clear of inner pier)
        for u in (-30, 30):
            bracket(m, 0, ym + u, 560, 0.78)
        roof(m, span_s + 72, 218, 608, 712, across=True, offset=ym, hip=0.16)
        # Projecting timber lantern hanger arms on BOTH street faces of inner piers (strictly outside |y|<100!)
        for face in SIDES:
            m.box(WOOD, (face * 58, side * inner, 386), (118, 12, 12), 1.0)
            m.beam(WOOD, (face * 20, side * inner, 332), (face * 76, side * inner, 383), 9)
            m.box(SCROLL, (face * 24, side * inner, 382), (10, 28, 28), 1.0)
            m.tube(WOOD, [(face * 102, side * inner, z) for z in (380, 372, 368)], (3, 2, 3), 10)
            m.box(WOOD, (face * 102, side * inner, 366), (42, 10, 5), 0.5)

    # 2. Central Ceremonial Architrave (span = 2*inner = 758 cm, 100% clear below z = 420 cm!)
    span_c = inner * 2
    course(PLAIN, (0, 0, 476), (48, span_c + 76, 30), 1.8, solid=True)
    course(PLAIN, (0, 0, 626), (52, span_c + 82, 30), 1.8, solid=True)
    for face in SIDES:
        course(SCROLL, (face * 25.5, 0, 476), (3, span_c + 56, 20), 0.5)
        course(SCROLL, (face * 27.5, 0, 626), (3, span_c + 62, 20), 0.5)
    # Stepped stone cloud-bracket knees at inner corners (strictly |y| >= 230 > 100!)
    for side in SIDES:
        for j, ln in enumerate((128, 96, 64, 34)):
            course(PLAIN, (0, side * (inner - ln / 2), 452 - j * 11), (34, ln, 12), 1.4)
    # Framed central Customs inscription plaque seated into both architraves + pierced stone open fretwork bays
    course(PLAIN, (0, 0, 551), (30, 252, 124), 1.6, solid=True)
    for face in SIDES:
        course(SCROLL, (face * 16.5, 0, 551), (3.5, 224, 92), 0.6)
        course(PLAIN, (face * 18.5, 0, 551), (2.5, 196, 68), 0.5)
    for side in SIDES:
        # Three open pierced stone lattice bays per side between central plaque (|y|=126) & inner pier (|y|=357)
        for k in range(3):
            yc = side * (164 + k * 74)
            m.box(PLAIN, (0, yc + side * 37, 551), (22, 10, 118), 1.0, solid=True)
            for s1 in SIDES:
                for s2 in SIDES:
                    m.beam(PLAIN, (0, yc + s1 * 28, 551), (0, yc, 551 + s2 * 52), (12, 9))
            m.box(SCROLL, (0, yc, 551), (18, 22, 22), 1.2)
    # 3. Grand central Song timber dougong & concave upturned clay-tile crown roof (peak <= 845 exact!)
    for u in series(-inner + 42, inner - 42, 6):
        bracket(m, 0, u, 642, 0.88)
    m.box(WOOD, (0, 0, 694), (44, span_c + 36, 22), 1.2, solid=True)
    # Subtle plaster frieze backing between brackets (uses WeatheredPlasterClamp cleanly)
    m.box(LIME, (0, 0, 666), (18, span_c - 30, 44), 0.8)
    roof(m, span_c + 124, d - 16, 704, h - 1, across=True, offset=0, hip=0.16)
    m.eye = ((-820, 45, 175), (0, 0, h * 0.43))
    m.inside = ((-205, 0, 175), (0, 45, clear + 125))


def paifang(m):
    d,w,h = m.row['spanCm']
    n = m.variant
    clear = m.row['headroomClearCm']
    pale = n in (3,6)
    mat = PLAIN if pale else WOOD
    inner,outer = w/2-161,w/2-42
    if n==3:
        customs_paifang(m, d, w, h, clear, inner, outer)
        return
    for side in SIDES:
        for y,r in ((inner,22),(outer,16)):
            y *= side
            top = h-(36 if pale else 170)-(78 if abs(y)==outer else 0)
            column(m,0,y,r,top,pale)
            for z in (clear+30,top-26):
                m.box(SCROLL,(0,y,z),(2*r+8,2*r+8,20),1.3)
            # Drum-shaped stone buttresses on a stepped runner.
            m.box(PLAIN,(0,y,10),(d if pale else d*.74,2*r+12,20),2.4,solid=True)
            for s in SIDES:
                x = s*r*2.15
                m.box(PLAIN,(x,y,47),(2*r+3,2*r,58),3,solid=True)
                m.beam(PLAIN,(x,y,65),(0,y,137),2*r-3)
                m.tube(SCROLL,[(x,y+q*(r+3),70) for q in SIDES],r*1.12,24)
            if pale:
                m.box(PLAIN,(0,y,top+10),(r*2.6,r*2.6,21),2)
    if n==6:
        shrine_lintel(m,inner,outer)
        for side in SIDES:
            tide_register(m,side,inner,outer)
        m.eye = ((-1080,51,175),(0,0,472))
        m.inside = ((-270,20,175),(0,45,clear+125))
        return
    for s in (-1,0,1):
        y = s*(inner+outer)/2
        span = outer-inner if s else inner*2
        base = clear+(29 if s else 52+5*n)
        top = h-(123 if s else 0)
        lintel = top-(70 if pale else 173)
        for z in (base+18,lintel-12):
            m.box(mat,(0,y,z),(42,span+74,27),2)
        m.box(mat,(0,y,(base+lintel)/2),(20,span,lintel-base),1.5,solid=True)
        for j in range(3):
            size = min(125,span*.23)*(1-j*.22)
            for end in SIDES:
                m.box(mat,(0,y+end*(span-size)/2,base-5-j*9),(24,size,10),1)
        for face in SIDES:
            for z in (base+18,lintel-12):
                m.box(SCROLL,(face*22,y,z),(4,span+56,22),.6)
            if not s:
                for end in SIDES:
                    m.box(SCROLL,(face*12,end*span*.35,(base+lintel)/2),(6,span*.23,41),1)
                m.box(PLAIN,(face*13,0,(base+lintel)/2),(9,span*.38,56),1.3)
        if not pale:
            for u in series(-span*.4,span*.4,1 if s else 3+n%3):
                bracket(m,0,y+u,lintel,.86)
            roof(m,span+(84 if s else 130),d*(.72 if s else 1),lintel+59,top,
                 across=True,offset=y,hip=.14)
        elif s:
            m.box(PLAIN,(0,y,lintel+8),(47,span+84,18),2)
        else:
            # Seat the tablet into the lintel. The processional gate has
            # projecting cloud scrolls and a recessed central inscription bed.
            m.box(PLAIN,(0,0,h-38),(38,span*.65,76),2)
            m.box(SCROLL,(0,0,h-7),(47,span*.71,14),2)
            for face in SIDES:
                for z in (base+53,lintel-53):
                    m.box(PLAIN,(face*14,0,z),(12,span-32,10),1.2)
                for k in series(-span*.38,span*.38,4):
                    for end in SIDES:
                        path = [(face*16,k+end*(22+r*math.cos(t)),base+89+r*math.sin(t))
                                for t in series(0,math.tau*1.45,26) for r in (21-1.92*t,)]
                        m.tube(SCROLL,path,3.6,7)
                for end in SIDES:
                    m.box(PLAIN,(face*14,end*span*.205,(base+lintel)/2),(17,8,91),1)
    m.eye = ((-820,45,175),(0,0,h*.43))
    m.inside = ((-205,0,175),(0,45,clear+125))


def tailor_gate(m,depth):
    """D5 upper court. Seat the circular reveal on the turn to the tailor."""
    # A full ring would bury its foot in the uphill pad. Cut the two
    # springers on the threshold and wrap the lime return on both faces.
    center,inner,outer = 158,174,188
    start = math.asin((30-center)/inner)
    angles = series(start,math.pi-start,43)
    for i,(a,b) in enumerate(zip(angles,angles[1:])):
        joint = .0017
        def stone(r0,r1,y0,y1,mat):
            m.loft([[(r*math.cos(t),y,center+r*math.sin(t)) for t,r in
                     ((a+joint,r0),(b-joint,r0),(b-joint,r1),(a+joint,r1))]
                    for y in (y0,y1)],mat)
        stone(inner,outer+.35,-depth/2-6,depth/2+6,PLAIN)
        for side in SIDES:
            y = side*(depth/2+6)
            stone(inner+2,outer+1,y-1.7,y+1.7,SCROLL if i==21 else PLAIN)
            stone(outer-2,outer+2,y-2.2,y+2.2,BED)

    # A 236 cm opening at foot level grows towards the spring line.
    # Box the reveals in courses, leaving the centre open up to 332 cm.
    stops = (22,30,48,68,90,116,139,158,181,207,231,255,277,292,309,317,325,332)
    m.block((0,0,11),(2*outer,depth,22))
    m.block((0,0,341),(156,depth,18))
    for s in SIDES:
        for lo,hi in zip(stops,stops[1:]):
            t = max(abs(lo-center),abs(hi-center))
            x = math.sqrt(max(0,inner**2-t*t))
            if hi==332:
                x = 47
            m.block((s*(x+outer)/2,0,(lo+hi)/2),(outer-x,depth+13,hi-lo))
        # Tapered pier shoes, a carved inset tablet and drip cap.
        x = s*242
        m.box(BED,(x,0,36),(108,depth+14,72),1.6)
        m.box(PLAIN,(x,0,73),(109,depth+18,8),1.4)
        for side in SIDES:
            y = side*(depth/2+3)
            m.box(PLAIN,(x,y,190),(39,7,110),1.3)
            m.box(SCROLL,(x,y+side*4,190),(28,4,94),.8)
            m.box(COPING,(x,y,247),(46,13,6),1)
            for h in (156,224):
                m.tube(TILE,[(x,y+side*j,h) for j in (4,9,11)],(6,5,3),12)


def courtyard(m):
    w,d,h = m.row['spanCm']
    n = m.variant
    moon = n in (3,5,9,11,12)
    door = n in (1,4,6,8)
    half = 188 if n==5 else 157 if moon else 111 if door else 0
    depth = d*.53
    def crest(x):
        t = 2*x/w
        return h-29-(28+3*(n%5))*math.sin(t*math.pi*.86)**2
    def dressed(a,b,base):
        # Register continuous limewash across segments, including its damp toe.
        ids = m.loft([section(x,0,depth,z,crest(x)) for x,z in ((a,base[0]),(b,base[1]))],LIME)
        for p in (ids[0],ids[1]):
            for idx in p:
                uv[idx] = (.5+.978*m.verts[idx].x/w,.009+.854*m.verts[idx].z/(h-29))
    uv = {}
    xs = series(-w/2,w/2,60)
    if half:
        xs = sorted({x for x in xs if abs(x)>half}|set(series(-half,half,32)))
    for a,b in zip(xs,xs[1:]):
        if abs((a+b)/2)>half or not half:
            dressed(a,b,[0,0])
        elif moon:
            # Continuous circular intrados, truncated just above paving level.
            delta = [math.sqrt(max(0,half**2-x*x)) for x in (a,b)]
            dressed(a,b,[158+r for r in delta])
            floor = 22 if n==5 else 0
            m.loft([section(x,0,depth,0,max(floor,158-r)) for x,r in zip((a,b),delta)],LIME)
        else:
            dressed(a,b,[275,275])
    cursor = 0
    for ids in m.faces:
        if ids[0] in uv:
            # Continue the wash onto the exposed returns. Projecting an
            # end cap from the street collapses its width to one texel.
            x = m.verts[ids[0]].x
            if n==5 and abs(x)==w/2 and all(m.verts[i].x==x for i in ids):
                inner = 1 if x<0 else -1
                m.uvs[cursor:cursor+len(ids)] = [
                    (uv[i][0]+inner*(m.verts[i].y+depth/2)/w,uv[i][1]) for i in ids]
            else:
                m.uvs[cursor:cursor+len(ids)] = [uv[i] for i in ids]
        cursor += len(ids)
    for s in SIDES:
        span = w/2-half
        x = s*(half+span/2)
        m.block((x,0,(h-56)/2),(span,depth,h-56))
        if n!=5:
            m.box(BED,(x,0,20),(span,depth+9,40),1.8)
            m.box(PLAIN,(x,0,42),(span,depth+11,6),1)
        if door:
            m.box(WOOD,(s*half,0,142),(21,depth+15,284),1,solid=True)
            m.box(PLAIN,(s*half,0,22),(32,depth+22,44),2)
        elif not moon:
            # Recessed yingbi with a patterned inset and a projecting brow.
            m.box(PLAIN,(0,s*depth/2,171),(w*.72,9,167),2)
            for z in (96,246):
                m.box(SCROLL,(0,s*(depth/2+6),z),(w*.71,9,19),1)
            for end in SIDES:
                m.box(PLAIN,(end*w*.345,s*(depth/2+6),172),(12,10,156),1)
            m.tube(SCROLL,[(0,s*y,171) for y in (depth/2+4,depth/2+10)],48+2*n,32)
    if n==5:
        tailor_gate(m,depth)
    elif moon:
        for i in range(36):
            ends = [(i+j)*math.tau/36 for j in (.009,.991)]
            m.loft([[(r*math.cos(t),y,158+r*math.sin(t))
                     for t,r in ((ends[0],142),(ends[1],142),(ends[1],158),(ends[0],158))]
                    for y in (-depth/2-7,depth/2+7)],PLAIN)
        for s in SIDES:
            for j in range(5):
                x = 142*math.sqrt(1-((j+1)/6)**2)
                for direction in SIDES:
                    m.block((s*(x+half)/2,0,158+direction*(j+.5)*24),(half-x,depth+12,24))
        m.block((0,0,314),(2*half,depth,28))
        m.block((0,0,8),(2*half,depth,16))
        m.box(SCROLL,(0,0,326),(93,depth+7,18),2)
    elif door:
        m.box(WOOD,(0,0,279),(276,depth+18,26),2,solid=True)
        m.box(SCROLL,(0,0,303),(158,depth+8,18),1)
    # Wave wall cap. Stacked verge rolls overhanging both faces.
    for s in SIDES:
        m.loft([section(x,s*d*.2,d*.4,crest(x)-3,crest(x)+6) for x in xs],COPING)
        m.tube(TILE,[(x,s*d*.36,crest(x)) for x in xs],4,8)
        for x in series(-w/2+7,w/2-7,round(w/15)):
            m.tube(TILE,[(x,s*d*v,crest(x)+19*(1-2*v)**2+4) for v in (0,.2,.36,.46)],6,10)
            m.tube(TILE,[(x,s*y,crest(x)+4) for y in (.41*d,.5*d)],6.8,12)
    m.tube(TILE,[(x,0,crest(x)+21) for x in xs],8,12)
    m.eye = ((-w*.25,-w*.83,175),(0,0,162))
    m.inside = ((-87,d+114,175),(10,0,232))


# Twin-Ford, CONN_D1_019. The quay turns past this roof. Leave the flags
# continuous through the middle and put the raised work on opposite edges.
CANE = cell('TradeClamp', 2, 2)
OAK = cell('TradeClamp', 0, 3)
HAWSER = cell('StreetDressingClamp', 2, 2)
FERRULE = cell('StreetDressingClamp', 2, 3)
STRAP = cell('StreetDressingClamp', 3, 3)


def quay_rail(m, center, size, bevel=.65):
    """Turn the timber grain along the member's long axis."""
    start = len(m.uvs)
    m.box(WOOD, center, size, bevel)
    if size[0] > max(size[1:]):
        m.uvs[start:] = [(-v,u) for u,v in m.uvs[start:]]


def wharf_column(m,x,y,head):
    # The bed keys into the three courses at +3.0, +3.78 and +4.56 cm.
    m.box(PLAIN,(x,y,6),(52,52,12),1.5,solid=True)
    m.box(BED,(x,y,14),(47,47,6),1.1)
    m.box(SCROLL,(x,y,24),(40,40,15),1.8)
    m.box(PLAIN,(x,y,34),(44,44,7),1.2)
    m.block((x,y,24.75),(44,44,25.5))
    m.tube(WOOD,[(x,y,z) for z in (37,43,56,head-24,head)],
           [17,17,14,12.5,14],20)
    m.block((x,y,(head+37)/2),(29,29,head-37))
    for z,r in ((41,17.4),(53,15.2)):
        m.tube(STRAP,[(x,y,z-1.6),(x,y,z+1.6)],r,20)
    # Two curved ears carry the longitudinal beam. Keep them in the
    # post planes so the whole centre aisle has the published clearance.
    for hand in SIDES:
        if x*hand>0:
            continue
        ribs = []
        for t in series(0,1,8):
            z = head-69+56*t
            cheek = section(x+hand*(10+69*t),y,12,z-10-24*(1-t)**3,z+3)
            ribs.append(cheek if hand>0 else cheek[::-1])
        m.loft(ribs,WOOD)
        m.tube(FERRULE,[(x+hand*66,y+v,head-28) for v in (-7,7)],2,10)


def quay_tables(m):
    # Receiving skids on the water side. The short bearers run across
    # the deck so a wet load sits clear of the paving.
    for x in (52,159,286):
        m.box(PLAIN,(x,180,8),(24,94,16),1.5)
        m.box(WOOD,(x,180,23),(18,96,14),1)
    for i in range(5):
        quay_rail(m,(169,140+20*i,33),(278,19.6,6))
    m.block((169,180,18),(278,100,36))

    # The road side has a lowered chest rest beside the wrapping desk.
    # The two work heights and lower shelf are used by Plan.wharf_goods.
    for x in (-292,-194,-153,-47):
        m.box(PLAIN,(x,-180,9),(22,94,18),1.6)
        top = 52 if x < -170 else 87
        for y in (-213,-147):
            m.box(WOOD,(x,y,(18+top)/2),(12,12,top-18),1)
            m.box(STRAP,(x,y,22),(13,13,4),.48)
        m.box(WOOD,(x,-180,top-4),(12,78,8),.8)
    for x,w,z in ((-243,130,58),(-101,150,93)):
        for j in range(4):
            quay_rail(m,(x,-216+24*j,z-3),(w,23.9,6))
        for y in (-214,-146):
            quay_rail(m,(x,y,z-11),(w-15,7,10))
        m.block((x,-180,z/2),(w,94,z))
    quay_rail(m,(-100,-180,34),(99,75,6))
    quay_rail(m,(-100,-180,59),(99,74,4))
    for j in range(3):
        x = -131+j*31
        m.box(OAK,(x,-180,69),(30,74,16),.8)
        for y in (-217,-143):
            m.tube(FERRULE,[(x,y+t,69) for t in (-2.5,2.5)],2.3,10)
    for x in (-243,-100):
        for y in (-229,-131):
            for side in SIDES:
                if (x,y,side)==(-100,-229,-1):
                    continue  # The apron covers this flush fastening.
                m.tube(FERRULE,[(x+side*48,y+t,55 if x==-243 else 90)
                                for t in (-1.5,1.5)],1.4,10)


def quay_panel(m,material,grid):
    """Join the two faces along the perimeter. Keep the weave continuous."""
    front,back,uv = [],[],{}
    for row in grid:
        a = m.points(p for p,_,_ in row)
        b = m.points(q for _,q,_ in row)
        for u,v,(_,_,st) in zip(a,b,row):
            uv[u] = uv[v] = st
        front.append(a)
        back.append(b)
    for surface in (front,back):
        for a,b in zip(surface,surface[1:]):
            for j in range(len(a)-1):
                ids = [a[j],a[j+1],b[j+1],b[j]]
                if surface is back:
                    ids.reverse()
                m.face(ids,material,[uv[k] for k in ids])

    def border(rows):
        return (rows[0]+[r[-1] for r in rows[1:]]+rows[-1][-2::-1]
                +[r[0] for r in rows[-2::-1]])

    a,b = border(front),border(back)
    for j in range(len(a)-1):
        m.face([a[j+1],a[j],b[j],b[j+1]],material)


def quay_blind(m,x,side,drop):
    """Four woven reed mats, stitched across the roller at the seams."""
    y = side*187
    quay_rail(m,(x,y,346),(316,15,15),1)
    for hand in SIDES:
        u = x+hand*123
        m.box(WOOD,(u,y,324),(8,9,45),.6)
        m.beam(WOOD,(u,y,343),(u,side*237,drop),6)
        m.beam(WOOD,(u,y,307),(u,side*227,drop+11),5)
        for v,z in ((187,308),(235,drop+3)):
            m.tube(FERRULE,[(u-5,side*v,z),(u+5,side*v,z)],2.1,8)

    def edge(t):
        return side*(194+43*t+3*math.sin(math.pi*t)),341-(341-drop)*t

    # The stitch lines cover the panel edges. Use a shallow ridge at each
    # course of reeds and run the UVs all the way from header to hem.
    for k in range(4):
        grid = []
        for j,t in enumerate(series(0,1,32)):
            v,z = edge(t)
            row = []
            for i in (0,1):
                u = x+side*((k+i)*70-140)
                face = (u,v+side*(1.1+.55*(j%2)),z)
                back = (u,v-side*1.4,z)
                row.append((face,back,(.516+.218*i,.489-.228*t)))
            grid.append(row)
        quay_panel(m,CANE,grid)
    m.tube(WOOD,[(x+hand*149,side*237,drop) for hand in SIDES],10,20)
    for hand in SIDES:
        m.tube(FERRULE,[(x+hand*t,side*237,drop) for t in (140,143,146)],(11,11,10),18)
    for j in range(14):
        t = j*math.tau/14
        v,z = side*(237+9.9*math.cos(t)),drop+9.9*math.sin(t)
        m.tube(OAK,[(x+offset,v,z) for offset in (-140,-70,0,70,140)],2.2,7)
    for u in (x-136,x-70,x,x+70,x+136):
        m.tube(HAWSER,[(u,v+side*2.1,z) for v,z in map(edge,series(0,1,10))],.82,6)
        for off in (-1.3,1.3):
            turns = [(u+off,237*side+12*math.cos(t),drop+12*math.sin(t))
                     for t in series(0,math.tau,18)[:-1]]
            rope_turn(m,turns,(1,0,0),1.25,6)
    m.block((x,side*218,(drop+338)/2),(286,62,338-drop+20))


def tea_tablet(m):
    """A rigid shop marker, pinned to the inner face of the blind rail."""
    x,y,z = -61,-174,205
    m.box(WOOD,(x,y,z),(57,6,105),1,solid=True)
    for hand in SIDES:
        # The existing indigo tea pictogram has its own fine border.
        pts = m.points((x+a*hand*24,y-hand*3.1,z+b*48)
                       for a,b in ((-1,-1),(1,-1),(1,1),(-1,1)))
        m.face(pts,'StreetDressingClamp',[(.006,.529),(.244,.529),(.244,.993),(.006,.993)])
        m.box(OAK,(x+hand*25.8,y,z),(3.5,8,104),.55)
        quay_rail(m,(x,y,z+hand*49.6),(61,9,4),.6)
        u = x+hand*18
        m.box(WOOD,(u,y,298),(4,4,90),.4)
        m.box(WOOD,(u,-181,343),(6,18,8),.65)
        for v in (257,339):
            m.tube(FERRULE,[(u,y+d,v) for d in (-5,5)],1.75,9)
        m.box(STRAP,(u,y,261),(5,5,7),.3)


def rope_turn(m,path,axis,radius,sides=8):
    """Closed hemp turn with continuous grain along the lay and no end caps."""
    from mathutils import Vector
    points = list(map(Vector,path))
    rings = []
    for i,p in enumerate(points):
        t = (points[(i+1)%len(points)]-points[i-1]).normalized()
        v = t.cross(Vector(axis)).normalized()
        u = v.cross(t)
        rings.append(m.points(p+radius*(u*math.cos(a)+v*math.sin(a))
                              for a in series(0,math.tau,sides)[:-1]))
    start = .519
    for i,b in enumerate(rings):
        a = rings[i-1]
        length = .0036*(points[i]-points[i-1]).length
        if start+length>.733:
            start = .519
        for j in range(sides):
            k = (j+1)%sides
            v = .435-.0036*radius*math.tau*j/sides
            w = v-.0036*radius*math.tau/sides
            m.face([a[j],a[k],b[k],b[j]],HAWSER,
                   [(start,v),(start,w),(start+length,w),(start+length,v)])
        start += length


def wharf_line(m,x,side,z,loops):
    """Hemp stowed on a headed cleat. Bind one side of the hank."""
    y = 187*side
    m.tube(WOOD,[(x,y+side*v,z) for v in (11,18,22,22+5*loops,25+5*loops)],
           (5,5,3.8,3.8,6),12)
    m.tube(FERRULE,[(x,y+side*v,z) for v in (22+5*loops,25+5*loops)],6.2,12)
    for j in range(loops):
        path = [(x+(18+.4*j-3*math.cos(a))*math.sin(a),
                 y+side*(20+4.5*j+.7*math.sin(a)),
                 z+5.95-(37+j*1.4)*(1-math.cos(a)))
                for a in series(0,math.tau,40)[:-1]]
        rope_turn(m,path,(0,1,0),2.25)
    for k in range(4):
        v = 20.7+2.25*(loops-1)
        length = 2.25*(loops-1)
        path = [(x+18.5+3.2*math.cos(a),y+side*(v+end+3.2*math.sin(a)),
                 z-29-1.9*k)
                for start,end in ((0,length),(math.pi,-length))
                for a in series(start,start+math.pi,10)]
        rope_turn(m,path,(0,0,1),.94,6)


def skid_rail(m):
    """Keep the load off the passage. Fold the rain cover over the back rail."""
    for x in (109,304):
        m.box(WOOD,(x,130,72),(6,8,88),.8)
        m.box(STRAP,(x,130,41),(7,9,5),.5)
        m.tube(FERRULE,[(x,y,113) for y in (125,135)],1.4,10)
    quay_rail(m,(206,130,113),(210,6,6),.95)
    m.block((206,130,76),(210,8,80))
    for x in (118,295):
        for dx in (-1.7,0,1.7):
            turns = [(x+dx,130+4.2*math.sin(a),113+4.2*math.cos(a))
                     for a in series(0,math.tau,16)[:-1]]
            rope_turn(m,turns,(1,0,0),.86,6)

    # The short side clears the crate. The loose side gathers towards
    # the end of the skid and exposes the boarded stack from the water.
    cloth = cell('TradeClamp',3,3)
    grid = []
    path = [(134,104,math.pi),(133.55,113,math.pi)]
    for center,start in ((132,math.pi),(128,math.pi/2)):
        for angle in series(start,start-math.pi/2,4):
            path.append((center-1.55*math.cos(angle),115+1.55*math.sin(angle),angle))
    path.extend((126.45-t*2.8,115-50*t,0) for t in series(0,1,14)[1:])
    length = 0
    for i,(y,z,angle) in enumerate(path):
        if i:
            length += math.dist(path[i-1][:2],(y,z))
        t = max(0,(113-z)/48) if y<130 else 0
        row = []
        for s in series(0,1,28):
            u = 285-63*s+t*3.6*math.sin(4*s+1)
            v = y-t*(2.2*math.sin(17*s)+1.25*math.sin(32*s))
            h = z+t*(9*s+2.1*math.sin(8*s)+.95*math.sin(19*s))
            back = (u,v+.55*math.cos(angle),h-.55*math.sin(angle))
            row.append(((u,v,h),back,(.972-.196*s,.238-.00285*length)))
        grid.append(row)
    quay_panel(m,cloth,grid)
    m.tube(cloth,[p for p,_,_ in grid[-1]],.82,8)


def packing_apron(m):
    """Fold the linen over the eased desk lip. Keep the parcel bed level."""
    linen = ('StreetDressingClamp',(.267,.034,.482,.46))
    path = [(-138,93.45,0),(-186,93.45,0)]
    for angle in series(0,math.pi/2,5):
        path.append((-227.4-1.05*math.sin(angle),92.4+1.05*math.cos(angle),angle))
    path.extend((y,z,math.pi/2) for y,z in
                ((-228.7,89),(-229.3,86),(-230,80),(-231.5,72),(-233,65),(-233.4,58)))
    grid = []
    length = 0
    for i,(y,z,angle) in enumerate(path):
        if i:
            length += math.dist(path[i-1][:2],(y,z))
        t = max(0,(86-z)/28)
        row = []
        for a in series(0,1,24):
            u = -104-59*a+t*1.4*math.sin(a*7)
            v = y+t*(math.sin(a*23)+.7*math.sin(a*15))
            h = z+t*(math.sin(a*17)+a*2)
            back = (u,v+.45*math.sin(angle),h-.45*math.cos(angle))
            row.append(((u,v,h),back,(.475-.20*a,.966-.00335*length)))
        grid.append(row)
    quay_panel(m,linen,grid)
    m.tube(linen,[p for p,_,_ in grid[-1]],.66,8)
    # The loose end meets the wound core of Trace_Personal_07.
    m.tube(HAWSER,[(-130.50,-202,98.15),(-132,-202,98.15),(-134,-201,96.6),
                   (-137,-197,94.25),(-142,-191,93.9),(-146,-188,93.9),
                   (-146,-184,93.9),(-142,-182,93.9),(-135,-183,93.9),
                   (-131,-180,93.9),(-132,-175,93.9),(-136,-173,93.9)],.45,8)


def wharf_bays(m):
    quay_tables(m)
    skid_rail(m)
    quay_blind(m,-169,-1,261)
    quay_blind(m,169,1,282)
    tea_tablet(m)
    wharf_line(m,-338,-1,206,3)
    wharf_line(m,338,1,182,4)
    packing_apron(m)
    # Narrow splined transoms mark the two unobstructed side entrances.
    for side in SIDES:
        x,y = -side*169,side*187
        quay_rail(m,(x,y,334),(314,12,8),1)
        for j in range(-6,7):
            m.box(WOOD,(x+22*j,y,351),(4,6,27))
        for j in range(-3,4):
            u = x+44*j
            for hand in SIDES:
                m.beam(OAK,(u,y+side*4,361),(u+hand*16,y+side*4,351),3)
                m.beam(OAK,(u,y+side*4,341),(u+hand*16,y+side*4,351),3)
        # Plaster panels and housed timbers close the gable above the tie.
        u = side*342
        m.box(LIME,(u,0,410),(9,269,34),1)
        for v in (-126,-76,-31,31,76,126):
            m.box(WOOD,(u,v,411),(13,7,38),.6)
        m.box(WOOD,(u,0,428),(15,276,8),.8)
        m.box(WOOD,(u,0,439),(17,14,26),.8)
        for hand in SIDES:
            m.beam(WOOD,(u,0,448),(u,hand*113,429),(8,7))


def waterside_blind(m,x,drop):
    """Cant the split-wood shade out over the drip course, clear of the path."""
    m.box(WOOD,(x,189,349),(212,17,14),1.1)
    for side in SIDES:
        u = x+side*74
        m.box(WOOD,(u,190,326),(8,7,38),.5)
        m.beam(WOOD,(u,194,346),(u,236,drop),6)
        m.beam(WOOD,(u,191,303),(u,227,drop+12),5)
        m.tube(WOOD,[(u-6,235,drop),(u+6,235,drop)],3,10)
    # Hem rail, cords, and individual laths. Stagger the hems between bays.
    steps = math.ceil((344-drop)/5)
    for j in range(steps):
        t = (j+.5)/steps
        m.box(WOOD,(x,201+38*t,344-(344-drop)*t),(196,2.4,(344-drop)/steps-.45))
    for j in (-3,-1,1,3):
        u = x+25*j
        m.beam(WOOD,(u,203,345),(u,241,drop),1.4)
        m.beam(WOOD,(u,199,345),(u,237,drop),1.4)
    m.tube(WOOD,[(x-101,239,drop),(x+101,239,drop)],4,12)


def tea_veranda(m):
    # The road edge and the low quay have independent foundations. Start
    # the column bases on the two caps; the walk has 369.5 cm to the tie.
    for y,depth,rise in ((-167,110,22),(189,58,16)):
        m.box(BED,(0,y,(rise-6)/2),(744,depth,rise-6),solid=True)
        for j in range(-4,5):
            span = 744/9
            m.box(PLAIN,(span*j,y,rise-3),(span-.09,depth,6),.5)
        m.block((0,y,rise-3),(744,depth,6))
    m.box(WOOD,(0,24,.9),(744,272,1.8))
    for j in range(16):
        # Stagger the scarf joints so the grain changes across the walk.
        seam = (-151,42,192,-61)[j%4]
        for a,b in ((-361,seam),(seam,361)):
            m.box(WOOD,((a+b)/2,24+(j-7.5)*17,2.9),(b-a-.12,16.85,2.2),.28)
    for side in SIDES:
        m.box(WOOD,(side*366.5,24,2.9),(11,272,2.2),.38)

    # Half-closed service hatch, returns and drawers. The third span
    # remains a side entrance from the upper street.
    bay = 676/3
    for x in (-bay,0):
        m.box(WOOD,(x,-167,58),(184,72,72),1.1,solid=True)
        m.box(WOOD,(x,-167,98),(192,82,8),1.4,solid=True)
        for side in SIDES:
            y = -167+side*37
            m.box(WOOD,(x,y,30),(184,6,10),.7)
            for u in (-86,-29,29,86):
                m.box(WOOD,(x+u,y,62),(6,5,64),.7)
            for u in (-57,0,57):
                m.box(WOOD,(x+u,y,77),(47,4,19),.65)
                m.tube(WOOD,[(x+u,y,77),(x+u,y+side*6,77)],[2,3.5],10)
                for j in (-1,0,1):
                    m.box(WOOD,(x+u+j*16,y,50),(15,3,29),.35)
        for u in (-68,68):
            m.box(WOOD,(x+u,-196,220),(5,8,236),.55)
        m.box(WOOD,(x,-196,333),(148,12,13),.9)
        m.box(WOOD,(x,-196,302),(144,10,7),.8)
        for j in range(-5,6):
            u = x+11.7*j
            for hand in SIDES:
                m.beam(WOOD,(u,-195,305),(u+hand*5.85,-195,316),2)
                m.beam(WOOD,(u,-195,327),(u+hand*5.85,-195,316),2)

    # Seat with a view through the middle bay. Both end bays keep their
    # view of the water. A narrow rail and an arched leg brace frame it.
    for side in SIDES:
        u = 71*side
        m.box(WOOD,(u,187,32),(14,42,32),.95)
        m.beam(WOOD,(u,187,25),(u-side*29,187,48),8)
        m.box(WOOD,(u,208,64),(9,7,96),.85)
    m.box(WOOD,(0,184,51),(182,53,8),1.)
    m.box(WOOD,(0,208,103),(165,8,13),1.)
    m.box(WOOD,(0,208,75),(152,7,6),.65)
    for j in range(-5,6):
        m.box(WOOD,(j*12,208,87),(5,5,19))
    m.block((0,184,35.5),(182,53,39))
    m.block((0,208,82),(165,8,56))
    for side in SIDES:
        waterside_blind(m,side*bay,273+side*20)
        x = side*bay
        # The two hanging lamps clip to their own projecting timber rails.
        m.box(WOOD,(x,158,338),(73,18,12),.8)
        for u in (x-30,x+30):
            m.box(WOOD,(u,179,350),(8,62,12),.7)
            m.beam(WOOD,(u,184,312),(u,158,336),6)


def gallery_seat(m, a, b, y):
    """Two hewn feet, a housed stretcher and boards between adjacent shafts."""
    x = (a+b)/2
    length = b-a-47
    m.box(BED,(x,y,7),(length+9,47,14),1.1,solid=True)
    for side in SIDES:
        foot = x+side*(length/2-17)
        m.box(PLAIN,(foot,y,28),(16,36,30),1.4,solid=True)
        m.box(SCROLL,(foot,y,41),(21,39,7),.9)
        m.box(WOOD,(x,y+side*10.6,48),(length,20.8,8),.98,solid=True)
        for sign in SIDES:
            m.tube(WOOD,[(foot,y+sign*12,z) for z in (51,52.1)],1.38,8)
    m.box(WOOD,(x,y,34),(length-13,9,9),.9,solid=True)


def gallery_drain(m):
    """Collect the close eave over 047 and discharge past the last jamb."""
    def fall(x):
        return 411-.01*x
    for y,z,w,h in ((-243,0,15,3),(-249,5,3,9),(-237,5,3,9)):
        m.beam(WOOD,(-357,y,fall(-357)+z),(308,y,fall(308)+z),(w,h))
    for x in (-345,-210,-75,60,195,296):
        m.box(WOOD,(x,-217,fall(x)-3),(6,72,4),.65)
        m.box(WOOD,(x,-185,fall(x)+5),(6,5,19),.72)
    m.box(WOOD,(-355,-243,419),(4,15,10),.45)
    # A timber lip below the outlet throws the drip clear of the columns.
    m.box(WOOD,(317,-248,404.5),(27,24,4),.75)
    for x in (305,329):
        m.box(WOOD,(x,-248,409),(3,24,7),.45)


def lantern_gallery(m):
    """A shop opening opposite a clear bay, with seats on the flanking bays."""
    w,d,h = m.row['spanCm']
    ridge = m.variant==6
    # Signed distances along the gallery. The two door axes are at
    # -257.4 and +131.2. Keep the full two metres clear of the plinths.
    posts = (-382,-122,108,338) if ridge else (-338,-154,6,338)
    y0 = 181 if ridge else 193
    open_bay = 0 if ridge else 2

    # Carry the paved lane through to both ends. Recess the oak toe
    # boards into either side of the walk on continuous sleepers.
    # At the high end the stone rises 5.5 cm above the surveyed foot.
    for side in SIDES:
        foot = side*135
        m.box(WOOD,(0,foot,3),(716,54,6))
        m.block((0,foot,4),(736,54,8))
        for j in (-1,0,1):
            m.box(WOOD,(0,foot+j*18,6.8),(715,17.7,2.4),.35)
        for end in SIDES:
            m.box(WOOD,(end*363,foot,4),(10,54,8),.58)
        y = side*y0
        for x in posts:
            column(m,x,y,14,390)
            bracket(m,x,y,385,.73 if x==-382 else .84)
        for i,(a,b) in enumerate(zip(posts,posts[1:])):
            if i!=open_bay:
                gallery_seat(m,a,b,y)
            for x in series(a,b,round((b-a)/17))[1:-1]:
                m.box(WOOD,(x,y,401),(5,7,29),.65)
        for z in (384,420):
            m.box(WOOD,(0,y,z),(790,17,18),1.5)
        # The crosswise threshold continues through the bays to the lane.
        x = (posts[open_bay]+posts[open_bay+1])/2
        width = posts[open_bay+1]-posts[open_bay]-45
        m.box(BED,(x,side*189,4),(width,54,8),.72,solid=True)

    # Project the gables over their ties rather than leaving the last
    # truss uncovered. The sheltered end panel is lime over a timber frame.
    for x in posts:
        m.box(WOOD,(x,0,395),(22,437,19),1.3)
        for side in SIDES:
            m.beam(WOOD,(x,0,h-54),(x,side*152,402),13)
    for side in SIDES:
        x = side*366
        m.box(WOOD,(x,0,418),(20,420,22),1.45)
        m.box(LIME,(x,0,437),(10,334,24),.75)
        for y in range(-156,157,39):
            m.box(WOOD,(x,y,437),(14,6,27),.54)
        m.box(WOOD,(x,0,451),(15,353,8),.8)
        m.box(WOOD,(x,0,(451+h-39)/2),(18,16,h-39-451),1.4)
        for sign in SIDES:
            m.beam(WOOD,(x,0,h-44),(x,sign*128,453),10)
    # The Ridge Lane balcony projects to within 257 cm of our axis.
    roof(m,w,d,439,h,hip=.07,shop_cut=16 if ridge else 0)
    if ridge:
        gallery_drain(m)


def arcade(m):
    m.eye = ((-710,-167,175),(40,0,228))
    m.inside = ((-316,0,175),(172,114,352))
    if m.variant in (6,8):
        lantern_gallery(m)
        return
    w, d, _ = m.row['spanCm']
    h = m.row['boundsCm'][5]
    low_z = m.row['boundsCm'][2]
    n = m.variant
    if low_z < 0:
        # Dressed Song retaining plinth skirt strictly at z <= 0 below the walk plane.
        m.box(BED, (0, 0, low_z / 2), (w - 40, d - 40, -low_z), 2.0, solid=True)
    bays = 3 if n==4 else 2+(n-1)%4
    eave = 427 if n<=4 else 439
    for s in SIDES:
        y = s*(181+6*(n%3))
        for x in series(-338,338,bays):
            if n==1:
                wharf_column(m,x,y,eave-49)
            elif n==4:
                rise = 16 if s>0 else 22
                with m.frame((0,0,rise),0):
                    column(m,x,y,14,eave-49-rise)
            else:
                column(m,x,y,14,eave-49)
            bracket(m,x,y,eave-54,.84)
            if s==1:
                m.box(WOOD,(x,0,eave-44),(22,437,19),1.3)
                for sign in SIDES:
                    m.beam(WOOD,(x,0,h-43),(x,sign*152,eave-28),12)
        for z in (eave-55,eave-19):
            m.box(WOOD,(0,y,z),(785,17,18),1.5)
        for x in series(-335,335,bays*9):
            m.box(WOOD,(x,y,eave-38),(5,7,29),.65)
        if n not in (1,4) and (n%2 or s==1):
            m.box(BED,(0,y,8),(732,53,16),1.4,solid=True)
        if n>4:
            for x in (-234,234):
                m.box(WOOD,(x,y,56),(202,43,10),1.4,solid=True)
                for end in SIDES:
                    m.box(PLAIN,(x+end*68,y,32),(16,36,50),1)
    if n==1:
        wharf_bays(m)
    elif n==4:
        tea_veranda(m)
    else:
        # Quarter-sawn veranda: closed bed, longitudinal boards and a dark
        # perpendicular edge rail. The four-centimetre crown stays below sill
        # clearance; the service bay is outside the full two-metre walk lane.
        m.box(WOOD,(0,0,1),(730,366,2))
        for j in range(17):
            m.box(WOOD,(0,(j-8)*20,3),(727,19.7,2),.32)
        for side in SIDES:
            m.box(WOOD,(side*368,0,2),(9,368,4),.48)
    roof(m,w,d,eave,h,hip=.34 if n>4 else .06)


def cloth(m,fn,phase,formal,*,horizontal=False,along_x=False,rolled=False):
    """A doubled, pleated panel. t=1 is always the turned hem in atlas space."""
    rows = []
    for j,t in enumerate(series(0,1,12)):
        row = m.points(fn(s,t) for s in series(0,1,20))
        for i,p in enumerate(row):
            weight = (math.sin(math.pi*t) if 0<j<12 else 0) if horizontal or rolled else t
            if rolled:
                # Small movement between the tie tapes, none at either rod.
                weight *= .22*math.sin(math.pi*i/20)**2
            m.wind[p] = (weight,phase,.72,.86+.14*t)
        rows.append(row)
    offset = (0,0,.23) if horizontal else (0,-.23,0) if along_x else (.23,0,0)
    back = {}
    for row in rows:
        for p in row:
            q = m.points([tuple(x+y for x,y in zip(m.verts[p],offset))])[0]
            back[p] = q
            m.wind[q] = m.wind[p]
    def uv(i,j):
        return (.014+.972*i/20,1-((1040.5 if formal else 16.5)+991*j/12)/2048)
    for j,(a,b) in enumerate(zip(rows,rows[1:])):
        for i in range(20):
            ids = [a[i],a[i+1],b[i+1],b[i]]
            coords = [uv(i,j),uv(i+1,j),uv(i+1,j+1),uv(i,j+1)]
            m.face(ids,CLOTH,coords)
            m.face([back[k] for k in reversed(ids)],CLOTH,coords[::-1])
    hem = rows[0]+[r[-1] for r in rows[1:]]+rows[-1][-2::-1]+[r[0] for r in rows[-2::-1]]
    for a,b in zip(hem,hem[1:]):
        m.face([b,a,back[a],back[b]],(CLOTH,(.02,.42,.98,.49)))


def bazaar_trestle(m, y, d, h, cable):
    """Foot shoe, housed knee braces and pinned ends of a demountable shade."""
    # Keep the three original collision boxes. The timber tapers in from
    # the foot of the post and the tenon passes up through the head block.
    m.block((0,y,h/2),(16,19,h))
    m.block((0,y,17),(29,27,34))
    m.block((0,y,h-6),(d,28,12))
    def ring(z,a,b,r):
        return [(x,y+v,z) for x,v in ((r-a,-b),(a-r,-b),(a,r-b),(a,b-r),
                                      (a-r,b),(r-a,b),(-a,b-r),(-a,r-b))]
    def grain(start,run=1,rise=0):
        # TimberWrap fibres run up V. Turn the header and the long cheek of
        # each knee into their working directions at the stock texel density.
        length = math.hypot(run,rise)
        c,s = run/length,rise/length
        m.uvs[start:] = [(s*u-c*v,c*u+s*v) for u,v in m.uvs[start:]]
    m.loft([ring(z,a,b,1.8) for z,a,b in (
        (0,14,13),(3,14.5,13.5),(7,14.5,13.5),(9,13,12),
        (25,11,11),(27,13,13),(31,13,13),(34,10,10))],WOOD)
    m.loft([ring(z,a,b,1.2) for z,a,b in (
        (33,8,9.5),(57,8,9.5),(h-90,7,8.5),(h-12,7,8.5))],WOOD)
    header = len(m.uvs)
    m.box(WOOD,(0,y,h-20),(47,24,16),1.4)
    m.box(WOOD,(0,y,h-6),(d,28,12),1.2)
    grain(header)
    m.box(WOOD,(0,y,h-80),(21,22,13),1.3)
    flax = (CLOTH,(.08,.14,.91,.41))
    for side in SIDES:
        # Taper the underside of the knee, keeping the upper edge straight.
        # Sections run along X. Reverse the ring on the opposite shoulder.
        ribs = []
        for t in (0,.14,.32,.54,.76,.9,1):
            z = h-69+60*t
            depth = 12+14*(2*t-1)**2
            rib = section(side*(6+(cable-15)*t),y,11,z-depth,z)
            ribs.append(rib if side==1 else rib[::-1])
        knee = len(m.uvs)
        m.loft(ribs,WOOD)
        grain(knee,side*(cable-15),60)
        end = side*(cable-13)
        foot = len(m.uvs)
        m.box(WOOD,(end,y,h-15),(31,17,8),1.2)
        grain(foot)
        for x,z in ((side*13,h-20),(end,h-6)):
            m.tube(WOOD,[(x,y+v,z) for v in (-14,-11,11,13)],(1.6,2.5,2.5,1.6),8)
        # Wrap the rope around a recessed cleat on the inboard face.
        x = side*cable
        inner = y-math.copysign(14,y)
        m.tube(WOOD,[(x,inner-math.copysign(v,y),h-8) for v in (-2,5,6,8)],
               (2.6,2.6,3.6,3),10)
        for v in (1.3,3.8):
            m.tube(flax,[(x+3.6*math.cos(a),inner-math.copysign(v,y),h-8+3.6*math.sin(a))
                         for a in series(0,math.tau,12)],1.35,6)
    # One hank of spare line on the aisle face, within the shoe's width.
    if y<0:
        m.tube(WOOD,[(0,y+v,163) for v in (8,16,17,18)],(2,2,3.3,3),10)
        for j in range(3):
            m.tube(flax,[((7+j-2*math.cos(a))*math.sin(a),y+11+1.95*j,
                          142+(24-j)*math.cos(a)) for a in series(0,math.tau,24)],1.12,6)
        for z in (151,153,155):
            m.tube(flax,[(7.4*math.cos(a),y+13+3.7*math.sin(a),z)
                         for a in series(0,math.tau,14)],1.05,6)


def bazaar_sun_drop(m,side,cable,h):
    """Split flax blinds under the side rail, clear of the four-metre aisle."""
    reach = cable-20
    y,z = side*244,h-41
    for x in (-reach,reach):
        m.beam(WOOD,(x,y+side*18,h-9),(x,y,z-3),5)
    m.tube(WOOD,[(x,y,z) for x in (-reach-7,reach+7)],2.9,10)
    # One half pulled up lets the morning light onto the counter.
    drops = (54,29) if side<0 else (36,63)
    if m.variant==8:
        drops = (61,69) if side<0 else (33,42)
    for j,drop in enumerate(drops):
        start = -reach+4 if j==0 else 3
        width = reach-7
        rolled = drop<=36
        def shade(s,t):
            x = start+width*s
            ripple = math.sin(17*s+j)+.45*math.sin(29*s)
            if rolled:
                return x,y-side*(6*t+math.sin(t*math.pi)*(3+ripple)),z-1-t*drop
            return x,y-side*t*(6+3*ripple),z-1-t*(drop+5*math.sin(math.pi*s)+2*ripple)
        cloth(m,shade,(m.variant+2*j+side)/16,False,along_x=True,rolled=rolled)
        if rolled:
            flax = (CLOTH,(.04,.09,.91,.44))
            ry,rz = y-side*6,z-drop-4
            m.tube(WOOD,[(start+u,ry,rz) for u in (-3,width+3)],2.4,9)
            m.tube(flax,[(start+u,ry,rz) for u in (0,4,width/2,width-4,width)],
                   (4.3,5,5.5,5,4.3),12)
            for x in (start+10,start+width-10):
                m.tube(WOOD,[(x,y+side*3,z),(x,ry+side*5,rz),(x,ry+side*4,rz-4),
                             (x,ry,rz-5.3),(x,ry-side*4,rz-4),(x,ry-side*5,rz),
                             (x,y-side*3,z),(x,y,z+3),(x,y+side*3,z)],1.05,6)


# Plain fields of the LD2 cloth atlas. The dye stops short of the formal border.
SACK = 'Undyed flax'
INDIGO = 'Indigo flax'


class MarketStock(PortMesh):
    """Chart the cloth and cane in the rack frame, including the twisted splints."""

    def face(self,ids,material,uv=None):
        pts = [self.verts[i] for i in ids]
        normal = (pts[1]-pts[0]).cross(pts[2]-pts[0])
        axis = max(range(3),key=lambda i:abs(normal[i]))
        if len(ids)==4:
            # A warped strip can turn edge-on to the projection of its first
            # triangle. Split only those quads, choosing the flatter diagonal.
            normals = [(pts[j-1]-pts[j-2]).cross(pts[j]-pts[j-1]).normalized()
                       for j in range(4)]
            sign = math.copysign(1,normal[axis])
            if any(sign*n[axis]<.5 for n in normals):
                if normals[0].dot(normals[2]) < normals[1].dot(normals[3]):
                    ids = ids[1:]+ids[:1]
                self.face(ids[:3],material)
                self.face([ids[0],ids[2],ids[3]],material)
                return
        if material in (SACK,INDIGO):
            # Keep adjacent cuts on one bolt. Use the plain field of each
            # dye, with V running up the sides and across the folded caps.
            u,v = ((1,2),(0,2),(0,1))[axis]
            start = .74 if material==SACK else .31
            def bolt(p):
                q = p.x,abs(p.y)-237,p.z-200
                return .5+q[u]*.0025,start+q[v]*.0025
            uv = [bolt(p) for p in pts]
            material = CLOTH
        elif material==WOOD:
            u,v = ((1,2),(0,2),(0,1))[axis]
            def extent(i):
                return max(p[i] for p in pts)-min(p[i] for p in pts)
            if extent(u)>extent(v):
                u,v = v,u
            uv = [(p[u]*.0024,p[v]*.0024) for p in pts]
        super().face(ids,material,uv)

    def binding(self,mat,path,radius,sides=7,*,vertical=False):
        """Join the ends of a loop around the pole, without overlapping caps."""
        from mathutils import Vector
        pts = [Vector(p) for p in path]
        rings = []
        for j,p in enumerate(pts):
            axis = (pts[(j+1)%len(pts)]-pts[j-1]).normalized()
            u = axis.cross(Vector((0,0,1) if vertical else (1,0,0))).normalized()
            v = axis.cross(u)
            rings.append(self.points(p+radius*(u*math.cos(t)+v*math.sin(t))
                                     for t in series(0,math.tau,sides)[:-1]))
        for j,b in enumerate(rings):
            a = rings[j-1]
            for i in range(sides):
                self.face([a[i-1],a[i],b[i],b[i-1]],mat)

    def mount(self,shade):
        start = len(shade.verts)
        shade.verts.extend(self.verts)
        shade.faces.extend([start+i for i in face] for face in self.faces)
        shade.indices.extend(self.indices)
        shade.uvs.extend(self.uvs)


def sample_bag(m,x,y,z,r,blue):
    """Gather the mouth back into the bag. z is the height of the drawstring."""
    # The neck and turned lip have separate folds from the loaded body.
    profile = ((.58,-2.55),(.87,-2.44),(.99,-2.17),(1.,-1.66),(.91,-1.08),
               (.66,-.58),(.31,-.14),(.29,.1),(.57,.46),(.5,.49),(.19,.14))
    rings = []
    for j,(width,height) in enumerate(profile):
        ring = []
        for i in range(24):
            t = i*math.tau/24
            fold = math.sin(7*t+.19*min(j,8))
            pleat = .064*fold+.04*math.cos(4*t-.3)
            a = r*(width+(0 if j in (0,10) else pleat))
            lift = .09*fold+.06*math.cos(3*t) if j in (8,9) else 0
            ring.append((x+a*math.cos(t),y+.84*a*math.sin(t),z+r*(height+lift)))
        rings.append(ring)
    m.loft(rings,INDIGO if blue else SACK)
    tie = SACK if blue else INDIGO
    m.tube(tie,[(x,y,z+r*t) for t in (-.18,-.11,.01,.09)],
           tuple(r*v for v in (.4,.44,.42,.37)),16)
    # Short uneven tails, with a tally slip caught under one end.
    m.tube(tie,[(x,y,z),(x+r*.4,y-3,z-2),(x+r*.77,y-6,z-r*.82)],.95,6)
    m.tube(tie,[(x,y,z),(x-r*.39,y-3,z-1),(x-r*.58,y-6,z-r*.39)],.95,6)
    m.beam(SACK,(x-r*.49,y-5,z-r*.2),(x-r*.86,y-8,z-r*.92),(3.9,1))


def winnowing_tray(m,x,y,z,r,turn,angle):
    """Two lapped hoops around an open split-cane weave. z is the centre."""
    def point(u,v,w):
        return (x+math.cos(turn)*u+math.sin(turn)*w,
                y+math.sin(turn)*u-math.cos(turn)*w,z+v)

    def rim(mat,section):
        # Each annulus closes on itself, without coincident end caps.
        rows = [m.points(point(a*math.cos(t),a*math.sin(t),b) for a,b in section)
                for t in series(0,math.tau,32)[:-1]]
        for k,row in enumerate(rows):
            prev = rows[k-1]
            for j in range(len(row)):
                m.face([prev[j-1],row[j-1],row[j],prev[j]],mat)

    rim(WOOD,((r-3,-4),(r-1,-4),(r,3.5),(r-2,3.5)))
    for w in (-3,3):
        rim(SACK,((r-1.8,w-1),(r+.6,w-1),(r+.6,w+1),(r-1.8,w+1)))
    for t in series(0,math.tau,8)[:-1]:
        m.tube(WOOD,[point(a*math.sin(t),a*math.cos(t),b)
                     for a,b in ((r-3,-2),(r-3,-5),(r+1,-5),(r+2,0),
                                 (r+1,5),(r-3,5),(r-3,2))],1.05,6)

    # The two sets of strips alternately rise over their neighbours.
    # Cut both edges of each strip to the inside of the curved rim.
    pitch = (r-2)/8
    for direction in (0,1):
        phi = angle+direction*math.pi/2
        c,s = math.cos(phi),math.sin(phi)
        for j in range(-7,8):
            rows = []
            across = j*pitch
            half = math.sqrt((r-1.7)**2-across**2)
            n = math.floor(half/pitch-.24)
            for k in range(-n-1,n+2):
                ring = []
                for a,b in ((-.29,-.22),(.29,-.22),(.29,.22),(-.29,.22)):
                    v = across+a*pitch
                    u = k*pitch
                    if abs(k)>n:
                        u = math.copysign(math.sqrt((r-1.7)**2-v*v),k)
                    w = -.8+.62*(-1)**(j+k+direction)+b
                    ring.append(point(c*u-s*v,s*u+c*v,w))
                rows.append(ring)
            m.loft(rows,WOOD if (j+direction)%3==0 else SACK)


def tea_measure(m,x,y,grip,r,angle):
    """Hollow wooden scoop, hung by the pinned end of its handle."""
    z = grip-r-39
    def point(u,v,d):
        return (x+u*math.cos(angle)+d*math.sin(angle),
                y-u*math.sin(angle)+d*math.cos(angle),z+v)
    # Open toward the lane (+Y). Reverse the section winding for that axis.
    profile = ((.55,-9),(.73,-8),(.97,1),(1,6),(.89,6),(.83,1),(.59,-5))
    m.loft([[point(a*r*math.cos(t),-a*r*math.sin(t),d)
             for t in series(0,math.tau,24)[:-1]] for a,d in profile],WOOD)
    m.tube(WOOD,[point(0,h,-5) for h in (r*.52,r+4,r+29,r+37,r+41)],
           (4,3.7,2.6,4.2,3),10)
    for h in (r+5,r+8,r+32):
        m.tube(SACK,[point(0,h+j,-5) for j in (-1.3,1.3)],4.3,10)
    m.tube(INDIGO,[point(0,r+38,d) for d in (-9,3)],2.6,9)


def weighing_beam(m,y,top):
    """The last parcel is still in the slung pan, opposite a sliding weight."""
    def height(x):
        return top-43-.055*(x-21)
    m.binding(SACK,[(21,y-5,top),(21,y-3,top+5),(21,y+3,top+5),
                 (21,y+5,top),(21,y+4,height(21)),(21,y,height(21)-5),
                 (21,y-4,height(21))],1.32,7)
    m.tube(WOOD,[(u,y,height(u)) for u in (-94,-90,21,72,77)],(3,3.4,4,4,3),12)
    for x in range(-88,17,6):
        length = 1.8 if (x+88)%24==0 else .9
        m.tube(SACK,[(u,y,height(u)) for u in (x,x+length)],4.1,9)
    # Collar around the load end. The sling passes through this binding.
    for x in (62,65,68):
        m.binding(SACK,[(x,y+4.6*math.cos(t),height(x)+4.6*math.sin(t))
                     for t in series(0,math.tau,12)[:-1]],1.32,6)
    # Pinned weight with an indigo loop.
    x = -60
    z = height(x)
    m.binding(INDIGO,[(x,y-5,z-31),(x,y-5,z),(x,y,z+6),(x,y+5,z),
                   (x,y+5,z-31),(x,y,z-36)],1.35,7)
    m.tube(WOOD,[(x,y,z-d) for d in (29,33,38,58,60)],(5,5,10,13,11),12)
    m.tube(SACK,[(x,y,z-d) for d in (40,42)],11,12)
    # A shallow pan with the cord seated at three points on the rim.
    x = 65
    base = height(x)-88
    profile = ((14,0),(17,1),(24,10),(24,12),(22,12),(15,3))
    m.loft([[(x+r*math.cos(t),y+r*math.sin(t),base+h)
             for t in series(0,math.tau,28)[:-1]] for r,h in profile],WOOD,top=SACK)
    for h,r in ((4,19.5),(10,24)):
        m.binding(SACK,[(x+r*math.cos(t),y+r*math.sin(t),base+h)
                        for t in series(0,math.tau,28)[:-1]],.91,6,vertical=True)
    for j in range(3):
        t = math.tau*j/3+.36
        m.tube(SACK,[(x+rad*math.cos(t),y+rad*math.sin(t),base+h)
                     for rad,h in ((23,10),(23,15),(2,80),(2,89))],1.05,7)
    # Seat the flat base one millimetre into the lining.
    sample_bag(m,x,y,base+3+2.55*10-.1,10,True)


def market_samples(shade,side,depth):
    """Keep all rigid display pieces outside the through lane, below moving cloth."""
    # Local X follows the stall. Opposite placements turn the same rack
    # through 180 degrees. Only the taller bridge-end bay takes the scale.
    m = MarketStock(shade.row)
    east = m.variant==8
    top = 267 if east else 251
    y = side*237
    end = depth/2-14
    m.box(WOOD,(0,side*250,top-6),(15,44,13),1.1)
    m.beam(WOOD,(0,side*263,top-46),(0,y,top-8),9)
    m.tube(WOOD,[(x,y,top) for x in (-end,-end+4,0,end-4,end)],(4,5,4.6,4.4,3.8),12)
    for hand in SIDES:
        m.beam(WOOD,(0,side*264,top+27),(hand*(end-10),y,top),5.3)
        for x in (hand*9,hand*(end-9)):
            m.binding(SACK,[(x,y+5.5*math.cos(t),top+5.5*math.sin(t))
                         for t in series(0,math.tau,14)[:-1]],1.16,6)

    def loop(x,drop):
        m.binding(SACK,[(x,y-5,top-drop),(x,y-5,top),(x,y-3,top+5),
                     (x,y+2,top+5),(x,y+5,top),(x,y+5,top-drop),
                     (x,y,top-drop-5)],1.12,7)
        return top-drop-3

    if side<0 and east:
        winnowing_tray(m,-69,y,loop(-69,35)-38,38,-.18,.43)
        tea_measure(m,40,y,loop(40,27),19,-.34)
        tea_measure(m,93,y,loop(93,52),14,.24)
    elif side<0:
        winnowing_tray(m,-63,y,loop(-63,23)-32,32,-.29,.13)
        winnowing_tray(m,60,y,loop(60,38)-39,39,.26,.74)
    elif east:
        weighing_beam(m,y,top)
    else:
        bags = ((-83,13,35,False),(-45,11,69,True),(32,15,51,False),(79,16,24,True))
        for x,r,drop,blue in bags:
            sample_bag(m,x,y,loop(x,drop),r,blue)
        # Leave one sling empty above the counter. Turn the bight sideways.
        m.binding(SACK,[(-21,y-5,top),(-21,y-3,top+5),(-21,y+3,top+5),
                     (-21,y+5,top),(-16,y+2,top-39),(-16,y+3,top-47),
                     (-21,y,top-51),(-26,y-3,top-47),(-26,y-2,top-39)],1.1,7)
    m.mount(shade)


def bazaar_shade(m,d,w,h):
    """Plain LD2 work flax. Cut each width separately and lace it to two stays."""
    cable = d*.43
    for side in SIDES:
        bazaar_trestle(m,side*(w/2-14),d,h,cable)
        bazaar_sun_drop(m,side,cable,h)
        market_samples(m,side,d)
    def level(y):
        return h-8-20*(1-(y/(w/2-18))**2)
    flax = (CLOTH,(.08,.14,.91,.41))
    for side in SIDES:
        m.tube(flax,[(side*cable,y,level(y)) for y in series(18-w/2,w/2-18,36)],1.6,8)
    # Cut endpoints at the two stays, then belly depth. The broader east
    # bay leaves one diagonal slot of light above the weighing benches.
    panels = ((-241,-96,-230,-68,24),(-74,73,-47,104,39),(94,233,126,243,19))
    if m.variant==8:
        panels = ((-238,16,-242,-34,42),(41,245,-6,227,28))
    for j,(a,b,c,dest,belly) in enumerate(panels):
        def canvas(s,t):
            tension = math.sin(math.pi*t)
            y = (a+s*(b-a))*(1-t)+(c+s*(dest-c))*t
            y += 8*(1-2*s)*tension
            pleat = 3.2*math.cos(13*s+j)+1.7*math.sin(30*s+3*t)
            sag = belly+pleat-8*(2*s-1)**2
            return (2*t-1)*(cable-6),y,level(y)-2-tension*sag
        cloth(m,canvas,(m.variant+j)/17,False,horizontal=True)
        for edge,side in enumerate(SIDES):
            # The lath, eyelets and cable stay fixed. Both cloth skins
            # have zero wind weight at these two stitched edges.
            m.tube(WOOD,[canvas(s,edge) for s in series(0,1,20)],1.25,7)
            for s in (.015,.5,.985):
                x,y,z = canvas(s,edge)
                u = side*cable
                m.tube(flax,[(x,y-1.3,z-1),(u,y-1.3,z+.6),(u+side*1.9,y,z+2),
                             (u,y+1.3,z+3.5),(x,y+1.3,z+1)],1,6)
    m.block((0,0,h-43),(d*.86,w-60,68))


def overhead(m):
    d,w,h = m.row['spanCm']
    n = m.variant
    clear = m.row['headroomClearCm']
    if n in (2,8):
        bazaar_shade(m,d,w,h)
        m.eye = ((-475,37,175),(0,0,h*.69))
        m.inside = ((-165,45,175),(0,0,h-25))
        return
    for sign in SIDES:
        y = sign*(w/2-14)
        m.box(WOOD,(0,y,h/2),(16,19,h),1.3,solid=True)
        m.box(WOOD,(0,y,17),(29,27,34),1.6,solid=True)
        m.box(WOOD,(0,y,h-6),(d,28,12),1,solid=True)
        for direction in SIDES:
            m.beam(WOOD,(0,y,h-62),(direction*(d/2-14),y,h-9),8)
        if n==4:
            # A low tier of shop lamps inside the edge of the suncloth.
            # Turn the crosspieces with the lane to take the full end caps.
            m.box(WOOD,(0,y,315),(22,28,27),1.3)
            m.box(WOOD,(0,sign*315,323),(13,148,13),1.2)
            m.beam(WOOD,(0,y,268),(0,sign*310,321),9)
            m.box(WOOD,(0,sign*269,316),(208,12,12),1)
            for s in SIDES:
                m.beam(WOOD,(0,sign*269,326),(s*76,sign*269,316),6)
                m.tube(WOOD,[(s*83,sign*269,z) for z in (311,298,291)],2.4)
                m.box(WOOD,(s*83,sign*269,290),(48,10,6),.7)
    def line(x,y):
        return (x,y,h-7-24*(1-(y/(w/2-12))**2))
    def rope(x):
        m.tube(WOOD,[line(x,y) for y in series(-w/2+12,w/2-12,36)],1.85,8)
    if n in (1,3,4,6):
        for x in SIDES:
            rope(x*d*.43)
        count = {1:2,3:2,4:3,6:1}[n]
        for j in range(count):
            def canvas(s,t):
                x,y = (t-.5)*d*.86,(w-62)*((j+.026+.948*s)/count-.5)
                # Staggered flax islands let strips of sun reach the stalls.
                # Both seams stay on the cables; wind acts only between them.
                fold = math.sin(math.pi*t)*(28+9*((j+n)%2)+6*math.sin(s*19+n))
                return x,y,line(x,y)[2]-fold
            cloth(m,canvas,(n+j)/17,n in (4,6),horizontal=True)
        m.block((0,0,h-43),(d*.86,w-60,68))
    else:
        laundry = n in (5,11,12)
        rig = n in (7,10)
        for row,x in enumerate((-d*.38,d*.38) if n%2 else (0,)):
            rope(x)
            count = 5+n%3 if laundry else 8+n%5
            for j in range(count):
                size = (w-73)/count
                length = (h-clear-42)*(.61+.38*math.sin(3*j+n)**2)
                y = (j+.5-count/2)*size
                if rig:
                    z = line(x,y)[2]
                    m.tube(WOOD,[(x,y,z),(x,y,z-16)],2,6)
                    m.tube(WOOD,[(x,y+6*math.sin(t),z-21+6*math.cos(t))
                                 for t in series(0,math.tau,16)],1.6,6)
                if rig and j%3:
                    continue
                def pennant(s,t):
                    width = size*(.85 if laundry else .78-.74*t)
                    v = y+(s-.5)*width
                    u = x+t*(5*math.sin(s*18+j)+9*math.sin(j+n))
                    return u,v,line(x,v)[2]-length*t
                cloth(m,pennant,((j+row*3+n)%16)/16,(j+n)%3==1)
            m.block((x,0,h-24),(5,w-30,38))
    m.eye = ((-475,37,175),(0,0,h*.69))
    m.inside = ((-165,45,175),(0,0,h-25))


def shrine_course(m, x, run, d, bottom, z, j):
    """Bond the two D6 stair flights. Keep the square heel under every arris."""
    corners = ((-1,-1),(1,-1),(1,1),(-1,1))

    def slab(y, width, bed, level, finish, uv=None):
        rings = [[(x+i*(run/2-cut), y+k*(width/2-cut), h) for i,k in corners]
                 for h,cut in ((bed,0), (level-1,0), (level,1))]
        m.loft(rings, PLAIN, top=finish, top_uv=uv)

    # The original full-width UBX sections meet the same dressed datum.
    half = d/2-14
    m.block((x,0,(bottom+z)/2), (run,d-26,z-bottom))
    m.box(BED, (x,0,(bottom+z-8)/2), (run,2*half,z-8-bottom))
    joint = (-29,19,-18,28,-24,12)[j%6]
    m.box(BED, (x,joint,z-4.5), (run,.36,7))
    for side,(a,b) in enumerate(((-half,joint-.18),(joint+.18,half))):
        # Turn the long grain of the unbroken flag chart across the flight.
        # Keep each sample inside the single stone, clear of printed joints.
        u = .37+.26*((5*j+3*side)%11)/10
        uv = [(u+k*((b-a)/2-1)*.00185, .5685-i*(run/2-1)*.00185)
              for i,k in corners]
        slab((a+b)/2, b-a, z-8, z, FLAG, uv)
    for s in SIDES:
        y = s*(d/2-7)
        m.block((x,y,(bottom+z+10)/2), (run,14,z+10-bottom))
        m.box(BED, (x,s*(d/2-8.5),(bottom+z-3)/2), (run,11,z-3-bottom))
        if 7 <= j <= 10:
            # Pair the tide-scroll coping stones only on the level landing.
            uv = [(.015+.485*((j-7)%2+(i+1)/2), .862+s*k*.069) for i,k in corners]
            slab(y, 14, z-3, z+10, SCROLL, uv)
        else:
            slab(y, 14, z-3, z+10, PLAIN)


def shrine_facing(m, w, d):
    """Lay the outer veneer in level, bonded courses beneath the edge caps."""
    heights = sj.STAIR_LEVELS[6]
    run = w/len(heights)
    low = -5
    for i,level in enumerate(sorted(set(heights))):
        top = level-3
        extent = w/2-run*heights.index(level)
        n = max(2, round(2*extent/69))
        cuts = series(-extent, extent, n)
        if i%2 and n>2:
            cuts = [-extent, *series(-extent+29,extent-31,n-1), extent]
        for a,b in zip(cuts,cuts[1:]):
            for sign in SIDES:
                m.box(PLAIN, ((a+b)/2, sign*(d/2-2), (top+low)/2),
                      (b-a-.34, 3.6, top-low-.24), .55)
        low = top


def customs_causeway(m, w, d):
    """Ceremonial Song Maritime Customs stone causeway & carved balustrade (CONN_D3_041).

    Replaces the abrupt 52 cm hump-bridge with a broad 216 cm clear stepped stone
    approach (<= 8 cm risers) flanked by cloud-scroll cheek balustrades and sculpted
    lotus-finial newel piers hitting exact catalog bounds [-315,-123,-48..315,123,62].
    """
    corners = ((-1, -1), (1, -1), (1, 1), (-1, 1))
    bottom = m.row['boundsCm'][2]  # -48
    half_walk = d / 2 - 15  # 108 cm -> 216 cm clear walking deck

    def flag_slab(x0, x1, y0, y1, bed, top, idx):
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        rw, rd = x1 - x0, y1 - y0
        rings = [[(cx + i * (rw / 2 - cut), cy + k * (rd / 2 - cut), h) for i, k in corners]
                 for h, cut in ((bed, 0), (top - 1.0, 0), (top, 0.9))]
        u = 0.37 + 0.26 * ((5 * idx) % 11) / 10
        uv = [(u + k * (rd / 2 - 1) * 0.00185, 0.5685 - i * (rw / 2 - 1) * 0.00185) for i, k in corners]
        m.loft(rings, PLAIN, top=FLAG, top_uv=uv)

    # 1. Stepped ceremonial walking deck (+X = north HUB_D3_01, -X = south LM_CustomsHouse)
    # Segments: (x0, x1, top_z)
    segments = (
        (-315, -255, -20.0),  # South step 3 -> meets 480.0 forecourt apron (world 481.0)
        (-255, -195, -12.0),  # South step 2 (world 489.0)
        (-195, -135,  -4.0),  # South step 1 (world 497.0)
        (-135,   45,   4.0),  # Central ceremonial deck A (world 505.0)
        (  45,  225,   4.0),  # Central ceremonial deck B (world 505.0)
        ( 225,  315,  -4.0),  # North entry step -> meets HUB_D3_01 (world 497.0)
    )
    for idx, (x0, x1, top) in enumerate(segments):
        cx, rw = (x0 + x1) / 2, x1 - x0
        m.block((cx, 0, (bottom + top) / 2), (rw + 0.04, 2 * half_walk, top - bottom))
        m.box(BED, (cx, 0, (bottom + top - 7) / 2), (rw, 2 * half_walk, top - 7 - bottom))
        joint = (-26, 22, -14, 30, -20, 16)[idx % 6]
        m.box(BED, (cx, joint, top - 4.0), (rw, 0.36, 6.0))
        flag_slab(x0, x1, -half_walk, joint - 0.18, top - 7, top, idx * 2)
        flag_slab(x0, x1, joint + 0.18, half_walk, top - 7, top, idx * 2 + 1)

    # 2. Flanking carved limestone balustrade cheek walls & lotus-finial newel piers
    # Outer face strictly at +/-123.0, X strictly in [-315, +315], peak strictly at +62.0.
    # Cheek wall segments stop cleanly at pier faces (zero coplanar pier/wall overlap!).
    for s in SIDES:
        y_wall = s * (d / 2 - 7.5)  # +/-115.5, outer face at +/-123.0
        # Cheek segments strictly between pier bodies (pier bodies occupy +/-11 cm around nx)
        for x0, x1, rail_top, has_scroll in (
            (-292, -255, 16.0, False),
            (-255, -195, 24.0, False),
            (-195, -146, 32.0, False),
            (-124,   48, 40.0, True),
            (  70,  225, 40.0, True),
            ( 225,  292, 32.0, False),
        ):
            cx, rw = (x0 + x1) / 2, x1 - x0
            m.block((cx, y_wall, (bottom + rail_top) / 2), (rw, 14.4, rail_top - bottom))
            m.box(BED, (cx, y_wall, (bottom + rail_top - 9.0) / 2), (rw - 0.2, 13.0, rail_top - 9.0 - bottom))
            m.box(PLAIN, (cx, y_wall, rail_top - 4.5), (rw, 14.2, 9.0), 0.9)
            if has_scroll:
                # Raised scroll-relief frieze proud of 13.0 cm dado (zero coplanar faces!)
                for side_f in SIDES:
                    m.box(SCROLL, (cx, y_wall + side_f * 6.9, 19.5), (rw - 4.0, 0.8, 16.0), 0.25)
        # Four pairs of sculpted Song square newel piers with proud neck collars & lotus finials
        # End piers at +/-303 with 24.0 cm cap -> exact +/-315.0 catalog X bound!
        for nx in (-303, -135, 59, 303):
            pier_top = 48.0 if abs(nx) > 200 else 50.0
            # Pier body: 22.0 x 14.0 (strictly inset inside collar & cap -> zero z-fighting!)
            m.box(PLAIN, (nx, y_wall, (bottom + pier_top) / 2), (22.0, 14.0, pier_top - bottom), 0.9, solid=True)
            # Proud carved scroll neck collar: 23.2 x 14.8 (projects 0.4 cm proud on all 4 sides!)
            m.box(SCROLL, (nx, y_wall, pier_top - 6.0), (23.2, 14.8, 7.6), 0.4)
            # Moulded square cap: 24.0 x 15.0 (hits exact +/-123.0 Y and +/-315.0 X!)
            m.box(PLAIN, (nx, y_wall, pier_top + 2.4), (24.0, 15.0, 4.8), 0.7)
            # Turned lotus bud finial reaching exact Z = +62.0 on mid piers (58.0 on ends)
            fin_top = 62.0 if abs(nx) < 200 else 58.0
            fin_z0 = pier_top + 4.8
            fh = fin_top - fin_z0
            m.tube(PLAIN, [(nx, y_wall, fin_z0 + fh * t) for t in (0.0, 0.25, 0.55, 0.82, 1.0)],
                   (5.8, 6.6, 5.4, 3.0, 1.2), 12)
    m.eye = ((-w / 2 - 315, 28, 175), (0, 0, 32))


def masonry(m):
    w,d,h = m.row['spanCm']
    n = m.variant
    if n == 3:
        customs_causeway(m, w, d)
        return
    if n in (7,8,9):
        # Raised, inset soil covers the paving at every curb (including the
        # three hub returns). The open centre is bridged by neither coping
        # nor a collision lid. Keep the root flare above the soil surface.
        m.box('SoilWrap',(0,0,(h-13)/2),(242,242,h-13))
        for s in SIDES:
            for axis in range(2):
                count = n-4+axis
                for j in range(count):
                    step = (240 if axis else 280)/count
                    t = step*(j+.5-count/2)
                    x,y = (130*s,t) if axis else (t,130*s)
                    for z,dz,depth,mat in ((0,h-10,16,BED),(h-10,10,20,PLAIN)):
                        a,b = (depth,step-.35) if axis else (step-.35,depth)
                        m.box(mat,(x,y,z+dz/2),(a,b,dz),1.2,solid=True)
    elif n in sj.STAIR_LEVELS:
        # The substrate laps the landscape on both ends. Never terminate a
        # flight in midair at a nominal height unrelated to its upper street.
        bottom = m.row['boundsCm'][2]
        if n == 6:
            shrine_facing(m, w, d)
        run = w/len(sj.STAIR_LEVELS[n])
        for j,z in enumerate(sj.STAIR_LEVELS[n]):
            x = run*(j+.5)-w/2
            if n == 6:
                shrine_course(m, x, run, d, bottom, z, j)
                continue
            curb = 10
            if n==10:
                left,right = sj.FORK_EDGES[j:j+2]
                x,run,curb = (left+right)/2,right-left,sj.FORK_CURB
            m.box(BED,(x,0,(bottom+z-10)/2),(run,d-26,z-10-bottom))
            m.block((x,0,(bottom+z)/2),(run,d-26,z-bottom))
            cuts = series(13-d/2,d/2-13,2+n%3)
            if n==10:
                # Break the joints across long treads. Recess the bed a
                # little below the arris so the hill never shows between.
                cuts[1] -= 22 if j%2 else -24
                cuts[2] -= 26 if j%2 else -18
                m.box(PLAIN,(x,0,z-7),(run,d-26,11))
            for a,b in zip(cuts,cuts[1:]):
                m.box(FLAG,(x,(a+b)/2,z-6),(run,b-a-.25,12),1.1)
            for s in SIDES:
                m.box(PLAIN,(x,s*(d/2-7),(bottom+z+curb)/2),(run,14,z+curb-bottom),1.2,solid=True)
        m.eye = ((-w/2-315,28,175),(0,0,max(sj.STAIR_LEVELS[n])*.65))
    else:
        # Battered retaining courses above a recessed low-side runnel.
        m.block((0,d*.20,h/2),(w,d*.6,h))
        count = math.ceil(h/40)
        for j in range(count):
            dz = (h-17)/count
            depth = d*(.69-.11*j/count)
            edges = [-w/2,*range(96+42*(j%2)-int(w/2),int(w/2)-23,139),w/2]
            for a,b in zip(edges,edges[1:]):
                m.box(PLAIN,((a+b)/2,d/2-depth/2,dz*(j+.5)),(b-a-.3,depth,dz-.32),1.4)
        m.box(SCROLL,(0,d*.16,h-9),(w,d*.68,18),1.8)
        m.box(BED,(0,-d*.32,5),(w,.36*d,10),1,solid=True)
        for t in (.46,.25):
            m.box(PLAIN,(0,-d*t,12),(w,d*.08,21),1,solid=True)
        for x in series(-w/2+29,w/2-29,13+3*n):
            m.box(FLAG,(x,-d*.35,21),(10,d*.24,7),1)
    m.eye = m.eye or ((-.31*w,-d/2-315,175),(0,0,h*.53))
    m.inside = ((.44*w,d/2+265,175),(0,0,h*.4))


def drum(m,x,y,base,r,height,mat=PLAIN):
    profile = ((0,.93),(.06,1),(.13,1),(.19,.86),(.31,.74),(.47,.73),
               (.63,.84),(.71,.95),(.83,.95),(.92,1),(1,.94))
    m.tube(mat,[(x,y,base+t*height) for t,_ in profile],[r*f for _,f in profile],24)
    m.tube(SCROLL,[(x,y,base+t*height) for t in (.71,.84)],r*.97,24)
    m.block((x,y,base+height/2),(1.6*r,1.6*r,height))


def lion(m,w,d,h):
    """Seated gate guardian: curled mane, ridged brows, whisker pads and pearl."""
    def ovoid(x,y,z,a,b,c,mat=PLAIN):
        rings = [[(x+a*math.cos(t)*math.cos(u),y+b*math.cos(t)*math.sin(u),z+c*math.sin(t))
                  for u in series(0,math.tau,14)[:-1]] for t in series(-1.49,1.49,10)]
        m.loft(rings,mat)
    m.box(PLAIN,(0,0,13),(w,d,26),3,solid=True)
    m.box(SCROLL,(0,0,19),(w-3,d-3,11),1)
    m.block((0,0,h*.47),(w*.68,d*.72,h*.85))
    face = -min(d*.18,d/2-43)
    ovoid(0,d*.09,h*.43,w*.35,d*.31,h*.31)
    ovoid(0,face,h*.73,w*.39,d*.23,h*.21)
    ovoid(0,face-25,h*.68,23,14,10)
    ovoid(0,face-34,h*.726,9,8,5,BRASS)
    # Curl the tail round one haunch and carry the mane down onto the
    # shoulder rather than leaving the back of the carving featureless.
    hand = 1 if m.variant==4 else -1
    m.tube(PLAIN,[(hand*x,d*.34+y,z) for x,y,z in
                  ((0,-9,43),(12,0,52),(27,2,62),(26,1,75),(17,3,79),(12,6,70),(17,7,65))],
           (7,7,6,6,6,5,4),10)
    for j in range(9):
        t = j*math.pi/8
        ovoid(w*.32*math.cos(t),face+17+22*math.sin(t),h*.72,10,12,17)
    for j in range(17):
        t = math.tau*j/17
        x,z = w*.38*math.cos(t),h*(.73+.212*math.sin(t))
        ovoid(x,face+4,z,9,14,h*.058)
        m.tube(SCROLL,[(x+r*math.cos(u),face-10,z+r*math.sin(u))
                       for u in series(0,8,18) for r in (1+.65*u,)],1.6,6)
    for s in SIDES:
        ovoid(s*23,19,51,19,26,28)
        ovoid(s*28,face,64,10,14,37)
        ovoid(s*28,face-8,35,12,19,10)
        ovoid(s*12,face-29,h*.698,12,10,8)
        ovoid(s*14,face-27,h*.78,6,5,5,BRASS)
        ovoid(s*23,face,h*.87,8,9,12,SCROLL)
        for j in range(3):
            m.tube(PLAIN,[(s*x,face-y,h*.68-4*j+dz) for x,y,dz in
                          ((9,35,0),(22,32,2),(28,25,7),(31,20,13))],2.2,7)
        m.tube(PLAIN,[(s*x,face-28,h*.78+z) for x,z in ((4,3),(16,11),(28,9))],4.6,10)
        for k in range(3):
            ovoid(s*(22+6*k),face-22,31,3.3,8,5)
    ovoid(0,face-12,40,15,15,15,SCROLL)


def customs_balance(m,w,d,h):
    """Two-sided weighing desk. Receipts face the avenue, tariffs the yard."""
    # A continuous shoe disappears slightly into the sloping flags.
    m.box(PLAIN,(0,0,6),(206,70,12),2.2,solid=True)
    for s in SIDES:
        column(m,s*89,3,10,211)
        m.box(WOOD,(s*89,2,210),(24,40,16),1)
        m.beam(WOOD,(s*89,0,183),(s*61,0,209),(9,9))
        m.beam(WOOD,(0,0,h-4),(0,s*(d/2-1.8),h-24),(w,8),solid=True)
        # Individual verge boards on the little timber hood.
        for j in range(11):
            x = 20*(j-5)
            m.beam(WOOD,(x,0,h-1),(x,s*37,h-20),(19.6,2))
    m.box(WOOD,(0,1,212),(205,29,13),1.3,solid=True)
    m.box(SCROLL,(0,-14,212),(141,3,9),.45)
    m.box(WOOD,(0,24,121),(176,9,166),1,solid=True)
    for z in (95,196):
        m.box(WOOD,(0,30,z),(180,10,7),.8)
    for i in range(5):
        x = 31*(i-2)
        z = 146+4*math.sin(i*5)
        m.box(PLAIN,(x,30,z),(26,4,75+2*i),.8)
        for j in range(6):
            m.box(WOOD,(x,32,z+20-j*8),(10+6*math.sin(j+i),1,1.5))
        m.box(BRASS,(x,33,z+31),(4,2,4))
    # Low slatted case with a recessed goods shelf and dovetailed drawers.
    for s in SIDES:
        m.box(WOOD,(s*72,-6,47),(9,59,72),1)
        m.box(WOOD,(s*33,-10,68),(65,51,19),1.3)
        m.box(BRASS,(s*33,-36,69),(9,2,7),.7)
        m.tube(BRASS,[(s*33,y,69) for y in (-36,-39)],2.3,12)
        for i in range(4):
            m.box(WOOD,(s*(9+i*16.5),-13,20),(16,41,16),1)
    m.box(WOOD,(0,-6,30),(152,59,6),1)
    m.box(WOOD,(0,-10,82),(161,60,8),1.2)
    m.block((0,-5,49),(159,67,74))
    # A single suspended beam pitches very slightly to the sample side.
    def axis(x):
        return (x,-13,181-x*.05)
    m.tube(BRASS,[(0,-13,z) for z in (178,190,202,208)],(3,2,1.6,4),12)
    m.beam(WOOD,axis(-59),axis(59),(6,6))
    m.tube(BRASS,[(0,y,181) for y in (-6,-17,-21)],(8,7,4),20)
    m.beam(BRASS,(0,-19,181),(-1.4,-19,153),(1.4,1.4))
    for s in SIDES:
        for j in range(1,10):
            x,y,z = axis(s*(5+j*5))
            m.box(BRASS,(x,y-3,z),(1,.8,3 if j%2 else 5))
        x,y,z = axis(s*54)
        m.tube(BRASS,[axis(x+i) for i in (-4,4)],4.6,12)
        z -= 72
        # Dished pan, rolled edge and three individually seated stays.
        # Keep the same winding on the return to preserve the hollow.
        profile = ((0,11),(1,14),(6,21),(7,21.5),(8,20.7),(7.4,19.5),(2,12))
        m.loft([[(x+r*math.cos(t),y+r*math.sin(t),z+u)
                 for t in series(0,math.tau,32)[:-1]] for u,r in profile],BRASS)
        for j in range(3):
            a = (j/3+.25)*math.tau
            u,v = math.cos(a),math.sin(a)
            m.tube(BRASS,[(x+u*r,y+v*r,z+t) for r,t in
                          ((20.3,7),(3,65),(1.8,70))],.64,7)
    # Standard weights at the left. Each has a handle set into the crown.
    for x,y,r in ((-60,-14,4.6),(-50,-17,3.3),(-52,-8,3.7)):
        z = 111+54*.05
        m.tube(BRASS,[(x,y,z+t*r) for t in (0,.3,1.3,1.6,1.8,2.3)],
               [r*t for t in (1,1,.8,.45,.34,.54)],12)


def civic(m):
    w,d,h = m.row['spanCm']
    n = m.variant
    if n in (1,8):
        # Open well with staggered radial joints and a timber windlass.
        for course in range(3):
            for i in range(12):
                a,b = [(i+course*.5+t)*math.pi/6 for t in (.006,.994)]
                m.loft([[(r*math.cos(t),r*math.sin(t),z) for r,t in
                         ((50,a),(77,a),(77,b),(50,b))] for z in (course*24,course*24+23.8)],
                       SCROLL if course==2 else PLAIN)
                if not course:
                    mid = (a+b)/2
                    m.block((64*math.cos(mid),64*math.sin(mid),36),(27,27,72))
        for s in SIDES:
            m.box(WOOD,(s*(w/2-9),0,h*.5),(18,23,h),1.3,solid=True)
            m.box(PLAIN,(0,s*(d/2-9),6),(104,18,12),1.7,solid=True)
        m.tube(WOOD,[(s*w/2,0,h-25) for s in SIDES],7,14)
        for i in range(-6,7):
            m.tube(WOOD,[(i*4,0,h-25),(i*4+3.8,0,h-25)],12,12)
        m.tube(WOOD,[(0,-11,h-25),(0,-11,5)],1.5,7)
        if n==1:
            m.beam(WOOD,(0,0,h-10),(0,-d*.4,h-48),(w-6,10))
            m.beam(WOOD,(0,0,h-10),(0,d*.4,h-48),(w-6,10))
            m.tube(WOOD,[(x,0,h-7) for x in (-w/2,w/2)],7,12)
        else:
            m.tube(BRASS,[(w/2-9,0,h-25),(w/2-9,42,h-25)],4,10)
    elif n==9:
        customs_balance(m,w,d,h)
    elif n==2:
        for s in SIDES:
            column(m,s*w*.36,0,13,h-28)
            reach = d/2-1.8
            m.beam(WOOD,(0,0,h-4),(0,s*reach,h-24),(w,8),solid=True)
        m.box(WOOD,(0,0,h*.54),(w*.8,13,h*.61),2,solid=True)
        for i in range(4+n%2):
            x = w*.135*(i-1.5-.5*(n%2))
            z = h*.54+10*math.sin(i*5)
            m.box(PLAIN,(x,-8,z),(w*.115,3,78+i*4),1)
            for j in range(6):
                m.box(WOOD,(x,-10,z+24-j*8),(10+6*math.sin(j+i),1,2))
            m.box(BRASS,(x,-10,z+32),(4,2,4))
    elif n in (3,10):
        m.box(PLAIN,(0,0,18),(w,d,36),3,solid=True)
        m.box(SCROLL,(0,6,62),(w*.86,d*.71,55),2,solid=True)
        m.box(WOOD,(0,d*.28,129),(w*.75,10,96),1,solid=True)
        for s in SIDES:
            m.tube(WOOD,[(s*w*.33,-d*.25,z) for z in (82,169)],6,12)
            drum(m,s*23,-d*.14,89,8,24,BRASS)
            m.beam(PLAIN,(0,0,h-7),(s*(w/2-4),0,164),(d,13),solid=True)
        m.box(SCROLL,(0,0,128),(32,13,82),2)
        m.tube(PLAIN,[(0,s*d*.48,h-8) for s in SIDES],8,12)
        if n==10:
            for s in SIDES:
                m.box(WOOD,(s*w*.33,0,94),(8,d*.55,10),1.2)
                for j in range(7):
                    m.box(WOOD,(s*w*.33,j*8-24,128),(3,3,73),.6)
        drum(m,0,-d*.19,89,12,18,BRASS)
    elif n in (4,11):
        lion(m,w,d,h)
    elif n==6:
        drum(m,0,0,0,w/2,57)
        m.box(WOOD,(0,0,91),(26,26,92),2,solid=True)
        m.tube(BRASS,[(-29,0,118),(29,0,118)],6,10)
    elif n==7:
        for x in (-83,83):
            drum(m,x,0,0,39,h-14)
        m.box(PLAIN,(0,0,h-8),(w,d,16),2.4,solid=True)
        m.box(SCROLL,(0,0,h-17),(w-8,d-5,11),1.5)
    else:
        drum(m,0,0,0,w/2,h-12)
        m.tube(PLAIN,[(0,0,h-12),(0,0,h)],w/2,24,cap=SCROLL)
        if n==12:
            for j in range(9):
                t = (j-4)*9
                m.box(WOOD,(t,0,h),(1,84,.45))
                m.box(WOOD,(0,t,h),(84,1,.45))
    m.eye = ((w*.41,-d/2-265,175),(0,0,h*.54))
    m.inside = ((-135,162,175),(0,0,h*.58))


def build(m,layout,heights):
    from regions.shuangjin import d2 as d2_hooks, d5 as d5_hooks
    if d2_hooks.dispatch_mesh_hook(m, layout, heights, family='Connectives'):
        return
    if d5_hooks.dispatch_mesh_hook(m, layout, heights, family='Connectives'):
        return
    builders = {'Paifang':paifang,'MarketArcade':arcade,'CourtyardWall':courtyard,
                'OverheadSpan':overhead,'MasonryRetain':masonry,'CivicFocal':civic}
    builders[m.row['category']](m)


if __name__=='__main__':
    from regions.shuangjin import d2 as d2_hooks, d5 as d5_hooks
    sys.argv[:] = d5_hooks.translate_subzone_argv(sys.argv, 'Connectives')
    sys.argv[:] = d2_hooks.translate_subzone_argv(sys.argv, 'Connectives')
    run(build,('Connectives',))
