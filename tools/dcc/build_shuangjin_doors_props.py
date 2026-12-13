"""ARCH-004: Shuangjin mirrored leaf joinery, freight, street life and lights.

See build_shuangjin_world_infra.py for build, CPU preview and sheet commands.
All ship lengths are measured over the stems. Waterline and deck are distinct;
Z=0 is never moved to the keel during export.
"""
import json
import math
import sys
from pathlib import Path

from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_shuangjin_world_infra import ROOT, WOOD, WHARF, PortMesh, region, run

# Inner gutters and image-space regions from ArtSource/ART_README.md.
HARDWARE = 'Door_HardwareTrim_Clamp'
BRONZE = region(HARDWARE,.766,.78,.86,.98)
IRON = region(HARDWARE,.89,.78,.98,.98)
PULL = region(HARDWARE,.066,.066,.184,.934)
HINGE = region(HARDWARE,.322,.067,.428,.935)
LACQUER = 'Arch_TimberLacquered_Wrap'
PAPER = region('Arch_LatticeScreen_Clamp',.005,.005,.995,.995)
VESSEL = 'Props_VesselsCanvas_Clamp'
PLANK = region(VESSEL,.015,.015,.985,.48)
SAIL = region(VESSEL,.012,.515,.46,.98)
BAMBOO = region(VESSEL,.516,.515,.985,.86)
LINE = region(VESSEL,.515,.889,.98,.988)
STREET = 'Props_StreetDressing_Clamp'
BANNER = region(STREET,.005,.004,.245,.495)
WASH = region(STREET,.257,.005,.492,.495)
AWNING = region(STREET,.508,.006,.992,.496)
PLINTH = region(STREET,.01,.516,.49,.98)
CORD = region(STREET,.515,.52,.73,.735)
WICKER = region(STREET,.76,.51,.984,.74)
PATINA = region(STREET,.51,.76,.74,.985)
CHAR = region(STREET,.765,.765,.985,.985)
FIXTURE = 'Light_LanternFixtures_Clamp'
GLOW = FIXTURE + '_Emissive'
FRAME = region(FIXTURE,.836,.02,.986,.477)
BANDING = region(FIXTURE,.51,.02,.67,.48)
PARCHMENT = region(GLOW,.012,.007,.488,.993)
COALS = region(GLOW,.515,.52,.983,.98)


def hoop(m, mat, center, radius, wire):
    x,y,z = center
    path = [(x+radius*math.cos(t*math.pi/10), y, z+radius*math.sin(t*math.pi/10)) for t in range(21)]
    m.tube(mat, path, wire)


def hardware(m, variant, width, height):
    """Decorate both sides so +180 yaw paired leaves retain their outer pulls."""
    sliding = variant == 'SlidingLattice'
    x = -width*.5+.102 if sliding else width-.101
    z = 1.13 if sliding else height*.45
    for side in (-1,1):
        m.box(PULL,(x,.049*side,z),(.113,.009,.52))
        # Recess the ring into the thickness of the stile, inside the 12cm UBX.
        hoop(m,BRONZE,(x,.054*side,z+.023),.029,.006)
        for dz in (-.207,.18):
            m.tube(BRONZE,[(x,.05*side,z+dz),(x,.059*side,z+dz)],.011)
        if sliding:
            continue
        for anchor in (.21,height-.21):
            m.box(HINGE,(.074,side*.05,anchor),(.093,.013,.36))
            m.box(BRONZE,(.23,side*.049,anchor),(.23,.01,.038),.003)
        n = 7 if variant == 'CourtyardGate' else 5
        for row in (.072,height*.34,height*.68,height-.072):
            for i in range(n):
                px = .19+i*(width-.38)/(n-1)
                # Forged lenticular cap seated on the rail, 9 mm proud.
                profile = ((.043,.026),(.048,.026),(.052,.021),(.055,.011),(.056,.004))
                m.tube(IRON,[(px,side*d,row) for d,_ in profile],[r for _,r in profile],12)


def door(variant, settings):
    width = settings['clearWidthCm']/(200 if variant in ('DoubleHinged','CourtyardGate') else 100)
    height = settings['clearHeightCm']/100
    m = PortMesh('Doors', f'SM_Door_{variant}_01', 'UBX')
    m.scale = .48  # 983 px/m on both 2K timber sheets at interaction range.
    sliding = variant == 'SlidingLattice'
    cx = 0 if sliding else width*.5
    m.block((cx,0,height/2),(width,.12,height))
    rail = WOOD if sliding else LACQUER
    for side in (-1,1):
        m.box(rail,(cx+side*(width/2-.067),0,height/2),(.134,.092,height),.006)
    for z in (.072,height-.072):
        m.box(rail,(cx,0,z),(width-.266,.094,.144),.005)
    if sliding:
        m.box(PAPER,(0,0,1.41),(width-.26,.032,1.94))
        m.box(WOOD,(0,0,.27),(width-.26,.055,.34),.007)
        for i in range(-7,8):
            m.box(WOOD,(i*(width-.26)/16,0,1.41),(.017,.055,1.94),.003)
        for z in (.43,.655,2.155):
            m.box(WOOD,(0,0,z),(width-.26,.065,.037),.004)
    else:
        n = {'SingleHinged':7,'DoubleHinged':5,'CourtyardGate':6}[variant]
        pitch = (width-.26)/n
        low = .141
        for middle in (height*.34,height*.68,height-.06):
            high = middle-.081
            for i in range(n):
                m.box(WOOD,(.13+(i+.5)*pitch,0,(low+high)/2),(pitch,.068,high-low),.004)
            if middle < height-.1:
                m.box(rail,(cx,0,middle),(width-.266,.094,.168),.005)
            low = middle+.081
    hardware(m,variant,width,height)
    return m


def cloth(m, mat, cuts, surface, moving=False):
    """Continuous image registration over folds; fixed seam and free hem."""
    u0,v0,u1,v1 = mat[1]
    nx,ny = cuts
    rows = []
    for j in range(ny+1):
        row = m.points(surface(i/nx,j/ny) for i in range(nx+1))
        rows.append(row)
        if moving:
            m.wind.update({k:(j/ny)**1.5 for k in row})
    for j in range(ny):
        for i in range(nx):
            corners = [(i,j),(i,j+1),(i+1,j+1),(i+1,j)]
            m.face([rows[y][x] for x,y in corners],mat,
                   [(u0+(u1-u0)*x/nx,1-v0-(v1-v0)*y/ny) for x,y in corners])


def bale(m, pos, size):
    x,y,z = pos
    w,d,h = size
    m.box(SAIL,(x,y,z+h/2),size,.055)
    for s in (-.27,.27):
        m.box(WOOD,(x+s*w,y,z+h/2),(.034,d+.012,h+.012),.004)
    m.box(WOOD,(x,y,z+h/2),(w+.013,.034,h+.018),.004)
    for side in (-1,1):
        m.box(WOOD,(x,y+side*(d/2+.005),z+h*.48),(w-.074,.016,.027),.004)
        m.box(WOOD,(x+side*(w/2+.004),y,z+h*.48),(.014,d-.074,.027),.004)


def freight(m, pos, size, linen):
    """Pale plank tea chests and folded linen with narrow hemp lashings."""
    x,y,z = pos
    w,d,h = size
    m.box(SAIL if linen else PLANK,(x,y,z+h/2),size,.048 if linen else .013)
    if not linen:
        m.box(PLANK,(x,y,z+h-.032),(w+.012,d+.012,.069),.008)
    for s in (-.29,.29):
        m.box(LINE,(x+s*w,y,z+h/2),(.023,d+.02,h+.014),.004)
    if linen:
        m.box(LINE,(x,y,z+h*.44),(w+.015,d+.014,.022),.003)
    else:
        for s in (-1,1):
            m.box(PLANK,(x,y+s*d*.5,z+.042),(w,.026,.06),.004)


def cargo(m, origin, count, size, aboard=False):
    x,y,z = origin
    nx,ny,nz = count
    w,d,h = size
    for i in range(nx):
        for j in range(ny):
            for k in range(nz):
                pos = (x+(i-(nx-1)/2)*(w+.034),y+(j-(ny-1)/2)*(d+.03),z+.009+k*(h+.019))
                if aboard:
                    freight(m,pos,size,(i+2*j+k)%3==0)
                else:
                    bale(m,pos,size)
    m.block((x,y,z+nz*(h+.015)/2),((w+.034)*nx,(d+.03)*ny,(h+.015)*nz))


def coil(m, center):
    x,y,z = center
    path = []
    for i in range(83):
        r = .113+.0026*i
        path.append((x+r*math.cos(i*.32),y+r*math.sin(i*.32),z+.021))
    m.tube(LINE,path,.022,6)


def sheathing(m, rings):
    """Unroll along each strake instead of cutting across the grain at the bow."""
    rows = [m.points(ring) for ring in rings]
    m.face(rows[0][::-1],PLANK)
    m.face(rows[-1],PLANK)
    for j in range(8):
        for a,b in zip(rows,rows[1:]):
            ids = [a[j-1],a[j],b[j],b[j-1]]
            if j in (0,4):
                m.face(ids,WHARF)
                continue
            uv = [(.137*j + m.verts[i].z*.26, m.verts[i].x*.262) for i in ids]
            m.face(ids,WHARF,uv)
    # Proud rubbing strakes keep the pale boards legible above the waterline.
    for side in (-1,1):
        for j in range(3):
            path = []
            for ring in rings:
                top, chine = Vector(ring[0]), Vector(ring[1])
                x,y,z = top.lerp(chine,.08+.366*j)
                path.append((x*.981,-y*side,z))
            for a,b in zip(path,path[1:]):
                m.beam(WOOD if j==0 else PLANK,a,b,.054 if j else .079)


def hull(m, length, beam, depth, deck):
    # Doubly curved, flared sides with square transoms, rubbing strakes,
    # individual thwarts and gunwales. Use continuous grain along the sheer.
    count = 32 if length>10 else 22
    stations = []
    for i in range(count+1):
        t = 2*i/count-1
        stations.append((length*t/2,beam*(1-.53*t*t-.06*t**4)/2,deck*(1+.48*t**4)))
    rings = []
    for x,y,z in stations:
        ring = [(-y,z),(-y*.95,z*.3),(-y*.79,-depth*.65),(-y*.44,-depth),
                (y*.44,-depth),(y*.79,-depth*.65),(y*.95,z*.3),(y,z)]
        # Pull the keel back from each transom; the sheer retains the exact LOA.
        rings.append([(x*(1-.18*(2*x/length)**4*(z-b)/(z+depth)),a,b) for a,b in ring])
    sheathing(m,rings)
    for i in range(count):
        ends = stations[i:i+2]
        for side in (-1,1):
            for dz,stock in ((.055,.095),(.31,.11)):
                m.beam(PLANK,*[(x*.985,side*y,z+dz) for x,y,z in ends],stock)
            if i%2==0:
                x,y,z = ends[0]
                m.box(WOOD,(x+.06,side*y,z+.15),(.107,.098,.46),.008)
        x,y,z = ends[0]
        if length > 10:
            # Match the flared sheer exactly at both ends of each thwart.
            m.loft([[(u,v*(r-.04),h+dz) for v,dz in
                     ((-1,-.018),(1,-.018),(1,.037),(-1,.037))] for u,r,h in ends],PLANK)
        else:
            m.box(PLANK,(x+length/count/2,0,z+.008),(length/count-.004,2*y-.094,.048),.005)
    for x,y,z in stations[::count]:
        m.box(WOOD,(math.copysign(abs(x)-.07,x),0,z+.146),(.14,y*2+.1,.31),.008)
        for side in (-1,1):
            m.beam(WOOD,(x*.977,side*y,z+.18),(x*.82,side*y*.44,-depth+.07),.101)
            m.box(WOOD,(x*.912,side*y*.87,z+.207),(.119,.122,.59),.01)
    for i in range(0,count,2):
        m.hulls.append(rings[i]+rings[i+1]+rings[i+2]+[(x,s*y,z+.37) for x,y,z in stations[i:i+3] for s in (-1,1)])


def rig(m, x, peak, span):
    m.tube(WOOD,[(x,0,.6),(x,0,peak-.2),(x,0,peak)],[.135,.085,.075],12)
    m.block((x,0,(peak+.6)/2),(.22,.22,peak-.6))
    z = peak*.53
    m.tube(PLANK,[(x-span/2,-.17,z),(x+span/2,-.17,z)],.081)
    for side in (-1,1):
        for sy in (-1,1):
            px = x+side*2.3
            t = px/8
            y = sy*2.175*(1-.53*t*t-.06*t**4)
            z0 = .82*(1+.48*t**4)
            anchor = (px,y,z0+.31)
            m.tube(LINE,[anchor,(x,0,peak-.29)],.023,6)
            m.box(WOOD,(px,y,z0+.162),(.104,.125,.424),.009)
            for dz in (.021,.055,.089):
                m.box(LINE,(px,y,z0+.18+dz),(.129,.154,.03),.004)
        m.tube(LINE,[(x+side*(span/2-.21),-.17,z),(x,0,peak-.32)],.019)
    # A single fluted roll on the yard. Ties share its exact cross section;
    # pinching at a tie changes thickness, never the axis of the bundle.
    bays = round(span/.86)
    def fold(u, angle, band=0):
        fullness = .88+.12*math.sin(math.pi*u*bays)**2
        r = fullness*(.168+.009*math.cos(7*angle+.48*math.sin(9*u)))+band
        return (x+(span-.24)*(u-.5),-.226+r*math.cos(angle),z-.102+.94*r*math.sin(angle))
    angles = [math.tau*i/28 for i in range(28)]
    m.loft([[fold(j/(8*bays),a) for a in angles] for j in range(8*bays+1)],SAIL)
    for j in range(bays+1):
        u = j/bays
        # Two narrow turns tucked into the reef, no loose rope hoops.
        for dx in (-.012,.012):
            path = [fold(u+dx/span,a,.003) for a in angles+[0]]
            m.tube(LINE,path,.011,6)
    m.block((x,-.216,z-.1),(span,.35,.34))


def junk():
    m = PortMesh('Props','SM_Vessel_CargoJunk_01','UCX')
    hull(m,16,4.35,1.4,.82)
    rig(m,-3.8,6.51,4.8)
    rig(m,2.44,8.1,6.7)
    cargo(m,(-1.15,.15,.862),(4,3,2),(.77,.65,.48),aboard=True)
    cargo(m,(4.25,.17,.922),(2,2,1),(.85,.69,.53),aboard=True)
    for x in (-5.3,5.6):
        m.box(WOOD,(x,0,1.104),(.25,3.26,.17),.017)
    coil(m,(1.47,-.75,.86))
    return m


def sampan():
    m = PortMesh('Props','SM_Vessel_CanalSampan_01','UCX')
    hull(m,6.2,1.72,.4,.31)
    for x in (-1.78,1.52,2.23):
        m.box(PLANK,(x,0,.605),(.27,1.24,.067),.01)
    # Arched bamboo mat with hoops and two long retaining rails.
    def cover(u,v):
        return -1.41+2.34*u,.79*math.cos(math.pi*v),.67+.997*math.sin(math.pi*v)
    cloth(m,BAMBOO,(10,24),cover)
    for i in range(5):
        m.tube(WOOD,[cover(i/4,j/24) for j in range(25)],.033)
    for s in (-1,1):
        m.box(WOOD,(-.24,s*.788,.638),(2.53,.066,.094),.009)
    m.hulls.append([cover(i,j/10) for i in (0,1) for j in range(11)])
    coil(m,(1.004,0,.37))
    return m


def crane():
    m = PortMesh('Props','SM_Prop_D1_WharfCraneCargo_01','UCX')
    m.box(WOOD,(.54,0,3.2),(.37,.37,6.4),.023)
    m.block((.54,0,3.2),(.37,.37,6.4))
    m.box(WHARF,(-.52,0,5.84),(5.82,.31,.34),.013)
    m.block((-.52,0,5.84),(5.82,.31,.34))
    for side in (-1,1):
        m.beam(WOOD,(.54,0,3.12),(.54+side*1.78,0,5.74),.2)
        m.beam(WOOD,(.54,side*1.26,.08),(.54,0,2.08),.16)
        m.box(WHARF,(.54,side*.45,.105),(1.43,.26,.21),.014)
        x = -.5+side*2.58
        m.tube(WOOD,[(x,-.123,5.38),(x,.123,5.38)],.235,14)
        m.tube(LINE,[(x,-.223,5.94),(x,-.19,5.37),(x+side*.19,-.13,5.18),(x+side*.19,-.13,2.11)],.033)
        m.tube(LINE,[(x,-.07,5.19),(.54,-.17,1.5)],.026)
        hoop(m,WOOD,(x+side*.19,-.13,2.02),.095,.023)
    m.box(WOOD,(.54,0,.1),(.3,2.77,.2),.016)
    m.tube(WHARF,[(.54,-.65,1.47),(.54,.52,1.47)],.24,12)
    for i in range(8):
        hoop(m,LINE,(.54,-.24-.048*i,1.47),.24,.026)
    m.block((.54,0,.29),(1.42,2.7,.58))
    cargo(m,(-1.06,.33,0),(2,2,2),(.73,.63,.48))
    cargo(m,(2.18,.63,0),(2,2,1),(.64,.68,.52))
    coil(m,(-.57,-.98,0))
    return m


def stall():
    m = PortMesh('Props','SM_Prop_D2_MarketStallAwning_01','UBX')
    for side in (-1,1):
        for back in (-1,1):
            x,y,z = side*1.76,back*.93,2.78+back*.32
            m.box(WOOD,(x,y,z/2),(.095,.095,z),.007)
            m.block((x,y,z/2),(.095,.095,z))
            m.beam(WOOD,(x,y,z-.56),(x-side*.37,y,z-.13),.076)
        m.box(WOOD,(0,side*.93,2.715+side*.32),(3.88,.085,.092),.006)
        m.beam(WOOD,(side*1.76,-1.15,2.34),(side*1.76,1.15,3.04),.088)
    def canopy(u,v):
        return 3.89*(u-.5),1.14-2.4*v,3.089-.745*v-.14*math.sin(math.pi*v)+.01*math.cos(72*u)
    cloth(m,region(STREET,.508,.006,.992,.44),(40,12),canopy)
    cloth(m,AWNING,(40,4),lambda u,v: (3.89*(u-.5),-1.26+.012*v*math.sin(61*u),2.36-.28*v))
    m.block((0,0,2.59),(3.87,2.34,.22))
    m.box(WOOD,(0,-.47,.84),(3.45,.94,.12),.011)
    m.block((0,-.47,.55),(3.45,.94,1.1))
    for i in range(14):
        m.box(WHARF,((i-6.5)*.237,-.885,.405),(.232,.065,.81),.007)
    for x in (-1.5,1.5):
        m.box(WOOD,(x,-.41,.4),(.1,.82,.8),.008)
    for z in (.103,.725):
        m.box(WOOD,(0,-.933,z),(3.35,.06,.076),.006)
    for i in range(4):
        x = (i-1.74)*.608
        h = 1.128+.035*math.cos(3*i)
        m.tube(WICKER,[(x,-.54,.9),(x,-.54,h)],[.202,.27],18)
        for dz in (0,-.047):
            m.tube(CORD,[(x,-.54,h+dz-.016),(x,-.54,h+dz+.009)],.278,18)
        m.tube((SAIL,WOOD,CHAR)[i%3],[(x,-.54,h-.008),(x,-.54,h+.095)],[.263,.086],18)
    for x,y,z in ((1.217,-.49,.91),(-1.48,-.6,.91),(1.23,-1.01,0),(1.61,-.97,0)):
        r = .158 if z else .21
        m.tube(PATINA,[(x,y,z+f*r) for f in (0,.14,1.18,1.84,2.06,2.27)],
               [r*f for f in (.7,.74,1,.84,.46,.46)],18)
        m.tube(CORD,[(x,y,z+r*2.19),(x,y,z+r*2.31)],r*.52,18)
        m.tube(WOOD,[(x,y,z+r*2.3),(x,y,z+r*2.405)],r*.406,18)
    for i in range(3):
        m.tube(SAIL,[(-1.55,.38,.12+i*.24),(-.59,.38,.12+i*.24)],.119,14)
    cargo(m,(-1.32,-1.07,0),(1,1,2),(.57,.39,.343))
    return m


def planter():
    m = PortMesh('Props','SM_Prop_D3_CourtyardPlanter_01','UCX')
    for side in (-1,1):
        m.box(PLINTH,(side*.78,0,.093),(.35,.87,.186),.029)
    m.box(PLINTH,(0,0,.36),(2.36,.97,.41),.033)
    m.box(PLINTH,(0,0,.565),(2.49,1.075,.128),.019)
    m.box(CHAR,(0,0,.632),(2.26,.861,.028))
    m.block((0,0,.315),(2.49,1.075,.63))
    # Compact bamboo garden and three asymmetric scholar stones. Leaves are
    # cut from the inherited original 2x2 botanical sheet, never painted here.
    for x,r in ((.7,.31),(.32,.24),(-.03,.14)):
        m.tube('Rock_Mountain_Wrap',[(x,0,.61),(x+.048,.04,.71+r),(x-.02,.02,.66+1.8*r)], [r,r*.92,r*.44],9)
    for i in range(18):
        t = math.tau*i/18
        x,y = 1.02*math.cos(t),.35*math.sin(t)
        m.tube('Rock_Mountain_Wrap',[(x,y,.64),(x,y,.675),(x+.015,y,.728+.022*math.cos(7*t))],[.087,.092,.062])
    for i in range(8):
        x,y,z = -.82+i*.134,.18*math.cos(i*2.5),1.226+.243*math.sin(i*2.2)
        m.tube(WICKER,[(x,y,.63),(x-.083,y,z)],.019)
        for j in range(9):
            angle = i+j*2.4
            u0,v0 = j%2*.5,j//2%2*.5
            mat = region('Leaf_Bamboo_Clamp',u0+.012,v0+.012,u0+.488,v0+.488)
            base = Vector((x-.069,y,z-.483+j*.046))
            along = Vector((.313*math.cos(angle),.313*math.sin(angle),.237))
            across = Vector((-.209*math.sin(angle),.209*math.cos(angle),0))
            cloth(m,mat,(2,3),lambda u,v: base+along*(1-v)+across*(2*u-1))
    return m


def sign():
    m = PortMesh('Props','SM_Prop_D4_ShopBannerSign_01','UBX')
    m.box(WOOD,(.48,0,1.7),(.142,.142,3.4),.009)
    m.box(WOOD,(-.14,0,3.18),(1.94,.125,.12),.008)
    m.beam(WOOD,(.48,0,2.59),(-.053,0,3.18),.08)
    m.box(WOOD,(.48,0,.16),(.32,.32,.32),.024)
    for x in (-.91,-.21):
        hoop(m,PATINA,(x,0,3.11),.092,.012)
    m.box(WOOD,(-.56,0,2.89),(1.02,.098,.36),.011)
    m.box(region('Landmark_CarvedRelief_Clamp',.01,.51,.99,.74),(-.56,0,2.89),(.942,.11,.284))
    cloth(m,BANNER,(22,28),lambda u,v: (-.993+.866*u,.043*math.sin(19*u+v)*(.27+v),2.739-1.81*v),True)
    m.block((.48,0,1.7),(.21,.21,3.4))
    return m


def laundry():
    m = PortMesh('Props','SM_Prop_D5_LaneLaundryProp_01','UBX')
    for x in (-2.07,2.07):
        m.box(WOOD,(x,0,1.6),(.117,.117,3.2),.006)
        m.box(WOOD,(x,0,.08),(.36,1.23,.16),.016)
        m.block((x,0,1.6),(.14,.14,3.2))
        for side in (-1,1):
            m.beam(WOOD,(x,side*.52,.11),(x,0,.92),.07)
    def line(x):
        return 2.774+.061*x*x
    m.tube(CORD,[(x/10,0,line(x/10)) for x in range(-21,22)],.024)
    for i in range(4):
        start = -1.87+.96*i
        def drape(u,v):
            x = start+.83*u
            return x, .052*math.sin(16*u+i+v)*(.34+v), line(x)-v*(1.37+.35*(i%2))
        cloth(m,WASH,(18,18),drape,True)
        for x in (start+.077,start+.75):
            m.box(WOOD,(x,0,line(x)),(.034,.081,.135),.006)
    for z,r in ((0,.41),(.36,.327)):
        m.tube(WICKER,[(1.32,0,z),(1.32,0,z+.36)],[r*.86,r],16)
        m.tube(CHAR,[(1.32,0,z+.36),(1.32,0,z+.362)],r*.951,16)
        for dz in (.046,.292,.345):
            radius = r*(.878+dz*.415)
            m.tube(CORD,[(1.32,0,z+dz),(1.32,0,z+dz+.014)],radius,16)
    for i in (-1,0,1):
        m.tube(WASH,[(1.32+i*.171,-.196,.711),(1.32+i*.171,.198,.709)],.077,12)
    m.block((1.32,0,.36),(.74,.74,.72))
    return m


def stele():
    m = PortMesh('Props','SM_Prop_D6_ShrineBrazierTablet_01','UCX')
    stone = 'Arch_PaleShrineStone_Wrap'
    m.box(stone,(.51,0,.21),(1.58,1.16,.42),.04)
    m.box(PLINTH,(.51,0,.53),(1.31,.85,.24),.014)
    m.box(stone,(.51,0,1.695),(1.1,.36,2.21),.04)
    m.box(stone,(.51,0,2.79),(1.32,.54,.22),.034)
    m.box(region('Landmark_CarvedRelief_Clamp',.01,.266,.99,.49),(.51,0,2.395),(.98,.418,.419))
    m.block((.51,0,.32),(1.58,1.16,.64))
    m.block((.51,0,1.75),(1.13,.426,2.3))
    # Inlaid 山水 (mountain / water) beneath the tide carving.
    for side in (-1,1):
        m.box(PATINA,(.51+side*.384,-.189,1.4),(.015,.022,1.35))
        m.box(PATINA,(.51,-.189,1.4+side*.675),(.784,.022,.015))
    strokes = [((0,1.973),(0,1.537)),((-.202,1.826),(-.202,1.534)),
               ((.202,1.826),(.202,1.534)),((-.21,1.544),(.21,1.544)),
               ((0,1.337),(0,.875)),((0,.875),(-.077,.91)),
               ((-.212,1.212),(-.082,1.212)),((-.082,1.212),(-.236,.936)),
               ((.216,1.246),(.03,1.108)),((.018,1.18),(.222,.954))]
    for (x,z),(u,v) in strokes:
        m.beam(PATINA,(.51+x,-.185,z),(.51+u,-.185,v),.032)
    for i in range(3):
        t = i*math.tau/3
        x,y = .33*math.cos(t),.33*math.sin(t)
        m.tube(PATINA,[(x-.947,y,.009),(.77*x-.947,.77*y,.73)],[.06,.083])
    m.tube(PATINA,[(-.947,0,z) for z in (.61,.68,.96,1.01,1.08)],[.24,.32,.49,.524,.524],24)
    m.tube(CHAR,[(-.947,0,1.067),(-.947,0,1.09)],.469,24)
    for s in (-1,1):
        hoop(m,PATINA,(-.947+s*.49,0,1.083),.106,.027)
    m.block((-.947,0,.55),(.92,.92,1.1))
    return m


def lantern(street):
    kind = 'StreetLantern' if street else 'InteriorLamp'
    m = PortMesh('Lighting',f'SM_Light_{kind}_01')
    r,z0,z1 = (.238,.111,.94) if street else (.155,.073,.619)
    w = r*.139
    for i in (-1,1):
        for j in (-1,1):
            m.box(FRAME,(i*r,j*r,(z1+.031)/2),(w,w,z1+.031),.003)
            m.box(BANDING,(i*r,j*r,.031),(w*1.16,w*1.16,.026),.003)
    # Independent luminous stock is always slot 1. Let the atlas frame and
    # raised dark ribs coincide rather than stretching a separate paper card.
    m.box(PARCHMENT,(0,0,(z0+z1)/2),(r*2,r*2,z1-z0))
    for z in (z0,z1):
        m.box(FRAME,(0,0,z),(2*r+w,2*r+w,w),.003)
        m.box(BANDING,(0,0,z+.007),(2*r+w+.003,2*r+w+.003,.005))
    if street:
        hoop(m,BANDING,(0,0,1.026),.063,.011)
        m.box(FRAME,(0,0,.963),(.113,.113,.044),.005)
    return m


def embers(m, width, bottom):
    m.box(COALS,(0,0,bottom),(width,width,.054))
    for i in range(-2,3):
        for j in range(-2,3):
            p = width*.185
            x,y = i*p,j*p
            z = bottom+.041+.05*math.cos(i*j+.1*i)
            m.tube(COALS,[(x,y,bottom),(x+.025,y-.01,z+.061)],[p*.64,p*.38],7)


def hearth():
    m = PortMesh('Lighting','SM_Light_HearthEmbers_01')
    m.box(FRAME,(0,0,.068),(.89,.84,.136),.013)
    embers(m,.77,.14)
    for i in (-1,1):
        m.tube(FRAME,[(-.39,i*.235,.304),(.395,i*.087,.367)],.083,9)
        for j in range(5):
            t = .115+j*.186
            p = Vector((-.39+.785*t, i*(.235-.148*t),.304+.063*t))
            m.tube(COALS,[p,p+Vector((.024,-i*.004,.002))],.087,9)
        m.box(FRAME,(0,i*.392,.178),(.878,.054,.106),.006)
        m.box(FRAME,(i*.411,0,.178),(.054,.769,.106),.006)
    return m


def beacon():
    m = PortMesh('Lighting','SM_Light_SignalBeacon_01','UCX')
    for i in (-1,1):
        for j in (-1,1):
            m.box(FRAME,(i*.39,j*.39,.066),(.145,.145,.132),.013)
            m.box(BANDING,(i*.452,j*.452,.684),(.058,.058,.866),.009)
    for width,z,h,stock in ((1.03,.132,.076,BANDING),(.914,.225,.132,FRAME),
                            (.959,.236,.026,BANDING),(.995,.316,.079,BANDING)):
        m.box(stock,(0,0,z),(width,width,h),.011)
    embers(m,.83,.373)
    for axis in (0,1):
        def point(x,y,z):
            return (x,y,z) if axis else (y,x,z)
        for i in (-1,1):
            for j in range(-3,4):
                m.box(BANDING,point(j*.113,i*.452,.715),(.033,.033,.78),.006)
            for z,w,h in ((.393,.055,.076),(.464,.046,.024),(1.024,.05,.024),(1.09,.079,.073)):
                m.box(BANDING,point(0,i*.452,z),point(.906,w,h),.008)
        for j in range(-1,2):
            z = .521+axis*.122
            m.tube(FRAME,[point(-.373,j*.226,z),point(.37,j*.184,z+.045)],.068,9)
    # Slender lifting bail keeps the 2.60 m fixture height without putting a
    # tall screen of bars across the lookout. Flame socket remains at +.80 m.
    bail = [(.496*math.cos(i*math.pi/32),0,1.79+.653*math.sin(i*math.pi/32)) for i in range(33)]
    m.tube(BANDING,[(.496,0,1.07),*bail,(-.496,0,1.07)],.016)
    hoop(m,BANDING,(0,0,2.509),.077,.014)
    m.hulls.append([(x*r,y*r,z) for r,z in ((.515,0),(.515,1.13),(.09,2.6)) for x in (-1,1) for y in (-1,1)])
    return m


def props():
    manifest = json.loads((ROOT / 'Content/Data/ShuangjinDoors.json').read_text(encoding='utf8'))
    if manifest['schemaVersion'] != 1 or len(manifest['variants']) != 4:
        raise ValueError('Unexpected door manifest')
    for name, settings in manifest['variants'].items():
        yield door(name, settings)
    yield junk()
    yield sampan()
    yield crane()
    yield stall()
    yield planter()
    yield sign()
    yield laundry()
    yield stele()
    yield lantern(True)
    yield lantern(False)
    yield hearth()
    yield beacon()


if __name__ == '__main__':
    run(props)
