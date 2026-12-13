"""ART-025 • Stepped brocade, paired weather shells and sheltered fittings.

World-aligned, same sill origin for each pair. The headland compound has two
pivots (see compound_offset); mount the centre gate in the covered link.
The beacon socket is clear at the tower pivot + (2.75, 0, 20 m) on Ext.
See build_shuangjin_kits.py for Blender CLI and door mount convention.
"""
import math
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from build_shuangjin_kits import (CUBE, FLOOR, LIME, PALE, PI, STONE, TILE, WOOD,
    Joinery, arch, bent_slab, bracket, divider, entrance, floor_opening, manifest, plan,
    portal, post, rail, roof, run, stairs, wall)
from build_shuangjin_interiors import chest, curtain, jar, table, tea


# Ext ridge, Int top, occupied storeys, envelope wall, carved register.
HALLS = {
    'BlackMarketDen': (8.5,6.8,1,STONE,None),
    'CanalWarehouse': (12.2,10.5,2,STONE,None),
    'PortGuildhall': (14.5,12,2,LIME,'junk'),
    'CustomsHouse': (13,11,2,LIME,'junk'),
    'GrandTeahouse': (18.5,16.5,3,LIME,None),
    'MartialHall': (13.8,11.5,2,STONE,'pine'),
    'HarborShrine': (13.5,11,2,PALE,'tide'),
}


def compound_offset(kind):
    return {'HarborShrine':(-7,0,0),'SignalTower':(7,0,0)}.get(kind,(0,0,0))


def frieze(m, name, x, y, z, width, h):
    """Applied picture rail, proud border and recessed plaque."""
    m.box(WOOD,x,y,z,width+.24,.155,h+.14)
    m.box(name,x,y-.086,z+.07,width,.041,h)
    for i in (-1,1):
        m.box(WOOD,x+i*width/2,y-.12,z+.02,.064,.052,h+.104)
    for t in (z+.038,z+h+.07):
        m.box(WOOD,x,y-.12,t,width+.14,.052,.04)


def crest(m, x, y, eave, ridge, timber):
    """Close the gable ends and pick out the verge in a second course."""
    for s in (-1,1):
        for i in range(14):
            a,b = i/7-1,(i+1)/7-1
            def gable(u):
                return eave+.155+(ridge-eave-.29)*(1-abs(u))**1.64
            end = [(x*a,0,eave-.14),(x*b,0,eave-.14),(x*b,0,gable(b)),(x*a,0,gable(a))]
            pts = [(u,s*(y-.32)+v,z) for v in (.08,-.08) for u,_,z in end]
            m.solid(timber,pts,CUBE)
            m.hull(x*(a+b)/2,s*(y-.32),eave-.14,x/7,.16,gable((a+b)/2)-eave+.14)
        for t in (-1,1):
            m.beam(TILE,(0,s*(y-.19),ridge-.1),(t*.28,s*(y-.02),ridge+.12),.22,.19)


def relief_base(m, depth, span, gap):
    """Stepped limestone courses and recessed tide panels flanking a clear sill."""
    for s in (-1,1):
        width = span-gap
        mid = s*(span+gap)/2
        for z,d,h in ((0,.84,.19),(.19,.727,.13),(.32,.59,.66),(.98,.715,.098),(1.078,.77,.067)):
            m.box(PALE,-depth,mid,z,d,width,h)
        m.hull(-depth,mid,0,.776,width,1.145)
        n = max(1,round(width/2.36))
        for i in range(n):
            u = mid+width*((i+.5)/n-.5)
            m.box('tide',-depth-.322,u,.377,.072,width/n-.147,.538)
            for side in (-1,1):
                m.box(PALE,-depth-.359,u+side*(width/n-.08)/2,.32,.096,.069,.66)
            for z in (.327,.913):
                m.box('key',-depth-.364,u,z,.071,width/n-.084,.059)


def belt(m, x, y, z, timber, radius=1.18, sweep=.39):
    """Four separate lean-to runs; no invisible floor across the atrium."""
    for side in range(4):
        a,b = (x,y) if side%2==0 else (y,x)
        with m.at(z=z,angle=side*PI/2):
            def point(t,r):
                return (a+radius*r,t*(b+radius*r),.08+.53*(1-r)**1.72+sweep*t**6*(.24+.76*r))
            count = round(b*8)
            sections = []
            for j in range(count+1):
                t = 2*j/count-1
                line = [point(t,i/5) for i in range(6)]
                for p,q in zip(line,line[1:]):
                    m.beam(TILE,(*p[:2],p[2]+.034),(*q[:2],q[2]+.034),.086,.086)
                if sections:
                    p,q = sections[-1][-1],line[-1]
                    m.beam(timber,(*p[:2],p[2]-.17),(*q[:2],q[2]-.17),.15,.19)
                sections.append(line)
            for j in range(5):
                bent_slab(m,TILE,[[(*p[:2],p[2]+dz) for p,dz in
                                   ((line[j],0),(line[j+1],0),(line[j+1],-.13),(line[j],-.13))]
                                  for line in sections])
            m.hull(a+radius/2,0,0,radius,2*(b+radius),.34)
            for j in range(-2,3):
                bracket(m,a+.15,j*b*.4,.04,timber,3)


def arcade(m, x, y, z, height, pillar, fill, register):
    with m.at(x,0,z,-PI/2):
        for u in (-y+.5,-y*.56,-2.13,2.13,y*.56,y-.5):
            post(m,u,0,0,height-.29,pillar,fill,.218)
            bracket(m,u,0,height-.19,WOOD,4)
            for sign in (-1,1):
                m.beam(WOOD,(u,0,height-1.16),(u+sign*.66,0,height-.45),.175,.184)
        m.box('honey',0,0,height-.46,2*y,.36,.316)
        m.box(WOOD,0,0,height-.14,2*y,.47,.18)
        if register:
            frieze(m,register,0,-.19,3.46,3.77,.79)
        for s in (-1,1):
            m.box(fill,s*(y+1.87)/2,0,0,y-1.87,.7,.31,hit=True)
            m.box(WOOD,s*(y+1.87)/2,0,.31,y-1.87,.8,.09)


def hall_shell(m, kind, dx, dy, sockets):
    peak, top, levels, fill, register = HALLS[kind]
    shrine = kind=='HarborShrine'
    civic = kind in ('PortGuildhall','CustomsHouse')
    tea_house = kind=='GrandTeahouse'
    court = 5.5 if kind=='MartialHall' else 0
    pitch = top/levels
    # The sill is the manifest extremum. Court walls stay outside the hall.
    x = dx-court/2
    y = dy-.44
    if shrine:
        y = 8.13
    with m.at(court/2):
        for i in range(levels):
            with m.at(z=i*pitch):
                recess = 0
                if court and not i:
                    entrance(m,-x-court,y,sockets[-1],4.24,fill,WOOD)
                    with m.at(-x-court):
                        roof(m,1.52,y+.5,4.23,5.48,lift=.35)
                    for s in (-1,1):
                        m.box(fill,-x-court/2,s*y,0,court,.38,4.07,hit=True)
                        m.box(TILE,-x-court/2,s*y,4.07,court,.66,.28,hit=True)
                        for j in (-1,0,1):
                            post(m,-x-court/2+j*2,s*(y-.39),0,4.28,WOOD,STONE)
                    m.box(STONE,-x-court/2,0,0,court,y*2,FLOOR,hit=True)
                if not i or tea_house:
                    opening = (4.84,3.71,False) if court else ((3.42,3.42,False) if i else sockets[-1])
                    entrance(m,-x+recess,y,opening,pitch,fill,WOOD)
                else:
                    with m.at(-x):
                        wall(m,2*y,pitch,fill,WOOD,bays=8)
                with m.at(x,angle=PI):
                    if i:
                        wall(m,2*y,pitch,fill,WOOD,bays=8)
                    else:
                        entrance(m,0,y,(3.25,3.55,False) if shrine else sockets[1],pitch,fill,WOOD)
                for s in (-1,1):
                    with m.at(recess/2,s*y,angle=-s*PI/2):
                        wall(m,2*x-recess,pitch,fill,WOOD,bays=6 if shrine else 9,windows=kind!='BlackMarketDen')
                if tea_house and i:
                    m.box(WOOD,-x-1.23,0,-.205,2.46,2*y,.213,hit=True)
                    with m.at(-x-2.41,angle=PI/2):
                        rail(m,0,0,.01,2*y)
                    for s in (-1,1):
                        rail(m,-x-1.23,s*y,0,2.46)
                    for j in (-3,-2,-1,1,2,3):
                        post(m,-x-2.31,j*2.96,0,pitch,WOOD,LIME)
                        bracket(m,-x-2.31,j*2.96,pitch)
                if not i:
                    arcade(m,-x-.55,y,0,pitch,'red' if civic or shrine else WOOD,fill,
                           None if civic or shrine else register)
                    if kind in ('BlackMarketDen','CanalWarehouse'):
                        with m.at(-x-.78):
                            arch(m,4.12,3.12,1.48,STONE,.56)
                    if shrine:
                        relief_base(m,x+.72,y,1.89)
                        for s in (-1,1):
                            with m.at(angle=s*PI/2):
                                relief_base(m,y,x,.02)
        if civic or shrine or kind=='MartialHall':
            belt(m,x,y,pitch,'red' if shrine or civic else WOOD,1.64 if shrine else 1.24,.74 if shrine else .47)
        if civic or shrine:
            # Set the carved lintel proud of the arcade and pick out the
            # stepped corbel ends under the broad lower eave.
            with m.at(-x-.97,angle=-PI/2):
                m.box('red',0,0,pitch-.55,2*y,.29,.174)
                for j in range(-5,6):
                    u = j*(y-.46)/5
                    bracket(m,u,0,pitch-.07,WOOD,3)
                    m.box('honey',u,-.57,pitch-.32,.232,.132,.139)
                frieze(m,register,0,-.23,pitch-1.47,3.74,.738)
        if tea_house:
            for z in (pitch,2*pitch):
                with m.at(-x-2.98,z=z-.09):
                    roof(m,.57,y+.66,-.17,.23,lift=.13,courses=False)
        m.inside = False
        a,b = x+1.31,y+1.38
        if tea_house:
            a = x+3.14
        elif kind=='PortGuildhall':
            a,b = x+2.29,y+2.05
        # Express the upper truss line instead of a flat plaster parapet.
        for face in range(4):
            depth,span = (x,y) if face%2==0 else (y,x)
            with m.at(z=top,angle=face*PI/2):
                m.box('smoked',-depth-.135,0,-1.21,.17,span*2,.305)
                m.box(WOOD,-depth-.326,0,-.37,.41,span*2,.29)
                for j in range(-5,6):
                    v = j*span/5.18
                    bracket(m,-depth-.37,v,-.33,WOOD,4)
                    if not (j==0 and ((tea_house and face==0) or levels==1)):
                        m.box(WOOD,-depth-.12,v,-pitch,.23,.22,pitch-.81,hit=True)
        if kind in ('PortGuildhall','CustomsHouse','HarborShrine'):
            for s in (-1,1):
                for j in range(1,5):
                    u = s*(1.73+j*(y-2)/4)
                    post(m,-x-.72,u,pitch+.45,pitch-1.29,WOOD,fill,.159,hit=False)
        m.box(WOOD,0,0,top-.18,a*2-.51,b*2-.51,.18,hit=True)
        roof(m,a,b,top,peak-.24,lift=1.04 if shrine else .79,lined=shrine or civic)
        crest(m,a,b,top,peak-.24,WOOD)
        if shrine:
            # Covered transverse gate between hall and tower; shared world centre.
            with m.at(7,0,0,PI/2):
                portal(m,0,*sockets[0][:2],3.86,PALE,2)
                roof(m,1.32,2.17,3.82,4.91,lift=.26,courses=False)


def barrel(m, span, spring, rise, depth, thickness):
    """Elliptic intrados and extrados. Share every spring-to-crown joint.

    Collision remains oriented rectangular chord boxes, not a filled arch.
    """
    sections = []
    centre = []
    for j in range(49):
        angle = j*PI/48
        c,s = math.cos(angle),math.sin(angle)
        centre.append((0,span*c/2,spring+rise*s))
        sections.append([(x*depth/2,(span/2+dr)*c,spring+(rise+dr)*s) for x,dr in
                         ((-1,-thickness/2),(1,-thickness/2),(1,thickness/2),(-1,thickness/2))])
    bent_slab(m,STONE,sections)
    for p,q in zip(centre[::3],centre[3::3]):
        m.hulls.append(list(map(m.world,m.beam_points(p,q,depth,thickness))))


def vault(m, dx, dy):
    # The stone barrel turns across the freight bays, leaving a central lane.
    for j in range(-3,4):
        with m.at(j*2.69):
            barrel(m,dy*2-.55,3.66,2.81,.38,.34)
            for s in (-1,1):
                m.box(STONE,0,s*(dy-.27),FLOOR,.45,.57,3.67,hit=True)
    barrel(m,2*dy-.54,3.87,2.78,2*dx,.18)
    table(m,0,3.73,FLOOR,3.36,1.05,.91,WOOD,.116)
    m.box('ledger',0,3.66,.926,.67,.48,.047)
    frieze(m,'dais',0,3.27,.39,2.95,.35)
    for s in (-1,1):
        for i in range(3):
            chest(m,s*(4.2+i*1.17),-4.56,FLOOR,1.06,.87,.79)
            if i != 1:
                chest(m,s*(4.2+i*1.17),-4.56,.81,.97,.82,.68)
        with m.at(s*5.45,4.84,angle=PI/2):
            barrel(m,3.15,2.78,.98,.5,.33)
            for t in (-1,1):
                m.box(STONE,0,t*1.56,0,.45,.39,2.8,hit=True)


def freight_bay(m, x, y, index):
    """A braced, stocked rack, open on the aisle side."""
    m.hull(x,y,FLOOR,1.55,1.19,3.25)
    for s in (-1,1):
        for t in (-1,1):
            m.box(WOOD,x+s*.72,y+t*.53,FLOOR,.106,.105,3.25)
        m.beam(WOOD,(x+s*.71,y+.51,.13),(x-s*.71,y+.51,3.16),.065,.095)
    for i in range(4):
        z = FLOOR+.08+i*1.01
        m.box(WOOD,x,y,z,1.55,1.19,.098)
        m.box('honey',x,y-.6,z+.008,1.53,.022,.076)
        if i == 3:
            continue
        if (index+i)%2:
            chest(m,x,y,z+.098,1.28,.97,.766)
        else:
            for k in range(3):
                m.box('linen' if (i+k)%2 else 'blue',x,y,z+.098+k*.25,1.19,.947,.248)
            for s in (-1,1):
                m.box('smoked',x+s*.383,y,z+.098,.041,.96,.756)


def hoist(m, y, pitch):
    m.box(WOOD,0,1.58,pitch+2.07,13.93,.55,.59,hit=True)
    for s in (-1,1):
        post(m,s*6.33,1.58,FLOOR,pitch+2.44,WOOD,STONE,.27)
        bracket(m,s*6.33,1.58,pitch+2.06)
        m.box('smoked',s*3.94,1.275,pitch+2.14,4.17,.082,.37)
        for j in range(4):
            u = s*(1.42+j*1.57)
            freight_bay(m,u,y-1.74,j)
            for k in range(3):
                m.box('linen' if j%2 else 'blue',u,y-3,FLOOR+k*.35,1.28,.88,.35)
            m.hull(u,y-3,FLOOR,1.28,.88,1.05)
        m.box('linen',s*.41,1.56,3.51,.048,.048,pitch-1.07)
    m.box('brass',0,1.56,3.48,.99,.2,.24)
    for i in range(8):
        m.turned('iron',0,1.56,3.7+i*.061,[(.176,0),(.178,.05)],12)


def dais(m, kind, y):
    shrine = kind=='HarborShrine'
    civic = kind=='PortGuildhall'
    martial = kind=='MartialHall'
    mat = PALE if shrine else WOOD
    name = 'tide' if shrine else ('pine' if martial else 'junk')
    with m.at(0,y-2.55,FLOOR):
        m.box(mat,0,0,0,7.55,4,.48,hit=True)
        with m.at(0,-2.99,angle=PI/2):
            stairs(m,0,0,0,.48,.99,3.23,mat,False)
        frieze(m,name,0,1.66,2.32,5.72,1.31)
        for s in (-1,1):
            m.box(mat,s*3.36,1.62,.48,.38,.37,4.26,hit=True)
            bracket(m,s*3.36,1.62,4.76)
            m.box('key' if shrine else 'dais',s*2.71,-2.01,.036,1.96,.07,.37)
        m.box(mat,0,1.63,4.67,7.23,.41,.35)
        table(m,0,-.175,.48,4.92,1.13,.971,mat,.16)
        frieze(m,'key' if shrine else 'dais',0,-.697,.86,4.59,.42)
        if civic:
            for j in range(-2,3):
                m.box('ledger',j*.628,-.175,1.451,.46,.51,.038)
            for s in (-1,1):
                jar(m,s*2,-.175,1.451,.232,.562)
        else:
            for j in range(-2,3):
                m.box('bronze',j*.53,-.24,1.451,.392,.295,.116)
                m.box(mat,j*.53,-.24,1.566,.24,.098,.92-.12*abs(j))
    if martial:
        # Freestanding training stands line the edge, away from the sparring court.
        for s in (-1,1):
            for j in range(3):
                u = s*(4.72+j*1.86)
                m.box(WOOD,u,3.96,0,1.62,.69,.16,hit=True)
                for t in (-1,1):
                    m.box(WOOD,u+t*.68,3.96,.16,.127,.14,1.63)
                for h in (.49,1.38):
                    m.box(WOOD,u,3.96,h,1.5,.15,.123)
                for i in range(5):
                    m.turned(WOOD,u+(i-2)*.218,3.82,.16,[(.041,0),(.035,2.03)],8)
                m.hull(u,3.91,.16,1.49,.32,2.01)


def customs(m,y):
    # Leave the gallery lamp at (-4.4,3.1) on the visitor side.
    with m.at(-2.14,4.27,FLOOR):
        table(m,0,0,0,4.49,1.33,1,WOOD,.124)
        frieze(m,'dais',0,-.67,.225,3.93,.61)
        m.box('ledger',-.91,0,1,.68,.49,.047)
        m.turned('bronze',.53,0,1,[(.28,0),(.28,.086),(.12,.164),(.039,.24),(.032,1.14)])
        m.box('bronze',.53,0,2.05,1.44,.059,.063)
        for s in (-1,1):
            x = .53+s*.623
            for a in (-1,1):
                m.beam('bronze',(x,0,2.05),(x+a*.16,0,1.382),.016,.016)
            m.turned('bronze',x,0,1.32,[(.1,0),(.231,.057),(.205,.065),(.11,.024)])
    with m.at(4.37,4.57,angle=PI/2):
        barrel(m,3.63,2.82,1.39,.56,.35)
        for s in (-1,1):
            m.box(STONE,0,s*2.51,0,.59,1.52,4.43,hit=True)
    table(m,4.31,y-1.19,FLOOR,3.35,1,.86,WOOD)
    for i in range(4):
        m.box('ledger',3.25+i*.58,y-1.19,.872,.414,.423,.052)


def valance(m,z,drop):
    """Draped brocade; carry one continuous UV chart around the folds."""
    pts,faces,charts = [],[],{}
    for i in range(65):
        u = i/64
        x = 7.7*(u-.5)
        sag = 4*u*(1-u)
        y = -2.19-.23*sag+.027*math.sin(19*PI*u)
        for dy,v in ((0,0),(.036,0),(.036,1),(0,1)):
            pts.append((x,y+dy,z-.42-drop*sag+(.22+.22*sag)*(v-1)))
        if i:
            for a in range(4):
                k,l = 4*i+a,4*i+(a+1)%4
                faces.append((k-4,l-4,l,k))
                charts[len(faces)-1] = [(u-1/64,0),(u-1/64,1),(u,1),(u,0)]
    m.solid('brocade',pts,faces+[(3,2,1,0),(256,257,258,259)],charts)


def stage(m, y, pitch):
    with m.at(0,y-3.83,FLOOR):
        m.box(WOOD,0,0,0,8.2,4.65,.54,hit=True)
        with m.at(0,-3.28,angle=PI/2):
            stairs(m,0,0,0,.54,.955,2.61,WOOD,False)
        for side in (-1,1):
            frieze(m,'dais',side*2.66,-2.31,.034,2.62,.354)
            for h in (.68,1.02):
                m.box(WOOD,side*2.77,-2.13,h,2.44,.085,.075)
            for i in range(10):
                m.box(WOOD,side*(1.6+i*.263),-2.13,.54,.058,.061,.59 if i%3 else .735)
            for v in (-2.06,1.86):
                post(m,side*3.97,v,.54,2*pitch,WOOD,WOOD,.195)
                bracket(m,side*3.97,v,pitch)
            curtain(m,side*3.75,-1.96,.62,1.34,pitch-.91,-side,'brocade')
            curtain(m,side*3.75,-1.96,pitch+.13,1.21,pitch-.38,-side,'brocade')
        for z in (pitch,2*pitch):
            m.box('honey',0,-2.09,z-.34,8.62,.39,.38)
            valance(m,z,.92)
            if z > pitch:
                valance(m,z-.46,1.53)
            for side in (-1,1):
                bracket(m,side*3.48,-2.13,z-.23,WOOD,3)
                m.box('dais',side*2.68,-2.298,z-.319,1.93,.067,.303)
            frieze(m,'dais',0,-2.24,z-.56,2.86,.54)
        for i in range(-3,4):
            m.box(WOOD,i*1.06,1.67,.55,.082,.19,4.4)
        m.box('smoked',0,1.65,2.72,7.54,.24,.214)
        with m.at(0,1.96,.54,-PI/2):
            wall(m,7.54,4.71,WOOD,WOOD,bays=5)
        table(m,0,-.07,.54,2.07,1.04,.52,WOOD)
        with m.at(0,-.07):
            tea(m,1.06)
        for i in (-1,1):
            m.turned('linen',i*.749,-1.11,.54,[(.339,0),(.38,.057),(.333,.104)],20)


def gallery(m, kind, x, y, pitch, levels):
    """Continuous side galleries; flights along the back avoid both sill axes."""
    tea_house = kind=='GrandTeahouse'
    length = 8.56 if pitch > 5 else 7.95
    for i in range(1,levels):
        z = i*pitch+FLOOR
        v = -y+1.696
        # Stack parallel flights in the same direction, returning via the gallery.
        with m.at(0,v,z-pitch):
            stairs(m,-length/2,0,0,pitch,length,2.54,WOOD)
        # Split the back strip either side of the stair well. In the warehouse
        # the high aisle stays open all the way through to the hoist.
        for s in (-1,1):
            m.box(WOOD,s*(x+length/2)/2,v,z-.226,x-length/2,3.39,.226,hit=True)
        m.box(WOOD,0,v+1.54,z-.226,length,.305,.226,hit=True)
        rail(m,0,v+1.52,z,length)
        if kind=='CanalWarehouse':
            for s in (-1,1):
                m.box(WOOD,s*(x-length/2+.14),v+1.64,z,.14,.14,1.16)
                rail(m,s*(x+length/2)/2,v+1.62,z,x-length/2)
            continue
        apron = 5.25 if tea_house else 3.42
        end = y-3.02
        for s in (-1,1):
            with m.at(s*(x-apron/2),.183,z):
                m.box(WOOD,0,0,-.226,apron,2*y-6.397,.226,hit=True)
            with m.at(s*(x-apron),.183,z,PI/2):
                rail(m,0,0,0,2*y-6.397)
            for j in (-1,0,1):
                post(m,s*(x-apron+.19),j*(y-3.84),z-pitch,pitch,WOOD,WOOD,.189)
                bracket(m,s*(x-apron+.19),j*(y-3.84),z-.22)
        m.box(WOOD,0,end+1.51,z-.226,2*x,3.02,.226,hit=True)
        rail(m,0,end,z,2*(x-apron))
        if tea_house:
            # Quiet private bays beside the circulation strip on each level.
            for sign in (-1,1):
                with m.at(sign*(x-2.83),0,z,PI if sign<0 else 0):
                    entrance(m,0,4.22,(2.31,3.12,False),pitch,WOOD,WOOD)
                    for t in (-1,1):
                        m.box(WOOD,1.416,t*4.22,0,2.83,.139,pitch,hit=True)
                    table(m,1.35,-2.96,0,1.25,.93,.68,WOOD)
                    with m.at(1.35,-2.96):
                        tea(m,.68)
                    m.box(WOOD,1.54,2.33,0,1.41,2.26,.4,hit=True)
                    m.box('blue',1.54,2.33,.4,1.42,2.16,.14)
                    m.box('linen',1.54,3.12,.54,.86,.4,.119)


def hall_inside(m,kind,x,y,sockets):
    _,top,levels,fill,_ = HALLS[kind]
    y -= .44
    if kind=='HarborShrine':
        y = 8.13
    elif kind=='MartialHall':
        divider(m,sockets[0],WOOD)
        for s in (-1,1):
            post(m,s*3,0,FLOOR,3.68,WOOD,WOOD,.151)
            bracket(m,s*3,0,3.64,WOOD,2)
    else:
        # Keep the manifest's working centre leaves and their exact reveal,
        # but open both sides of the frame to the galleries and freight bays.
        width,height,_ = sockets[0]
        for s in (-1,1):
            u = s*(width/2+.085)
            m.box(WOOD,u,0,FLOOR,.17,.29,height-FLOOR,hit=True)
            bracket(m,u,0,height+.47,WOOD,2)
        m.box(WOOD,0,0,height,width+.56,.32,.182)
        m.box('honey',0,0,height+.182,width+.83,.31,.171)
        m.hull(0,0,height,width+.83,.32,.353)
    cx = 2.75 if kind=='MartialHall' else 0
    x -= cx
    with m.at(cx):
        mat = PALE if kind=='HarborShrine' else (STONE if kind in ('CanalWarehouse','BlackMarketDen','CustomsHouse') else WOOD)
        m.box(mat,0,0,0,2*x,2*y,FLOOR,hit=True)
        if kind=='BlackMarketDen':
            vault(m,x,y)
            return
        pitch = top/levels
        if kind!='HarborShrine':
            gallery(m,kind,x,y,pitch,levels)
        for j in range(-3,4):
            m.box(WOOD,j*x/3.26,0,top-.49,.31,2*y,.49,hit=True)
        if kind=='GrandTeahouse':
            stage(m,y,pitch)
        elif kind=='CanalWarehouse':
            hoist(m,y,pitch)
        elif kind=='CustomsHouse':
            customs(m,y)
        else:
            dais(m,kind,y)


# The five-metre rise is repeated four times with full-depth return landings.
# Only the higher portion of the last run needs a hole through the deck.
TOWER_X, TOWER_Y = 5, 7.31
RUN, FLIGHT = 7.24, 2.42


def lookout(m,sockets):
    x,y = TOWER_X,TOWER_Y
    for i in range(4):
        with m.at(z=i*5):
            fill = PALE if i < 2 else WOOD
            for s in (-1,1):
                with m.at(s*x,angle=PI if s==1 else 0):
                    if not i:
                        entrance(m,0,y,sockets[1] if s==1 else (3.24,3.55,False),5,fill,WOOD)
                    else:
                        wall(m,2*y,5,fill,WOOD,bays=6,windows=i>=2)
                with m.at(0,s*y,angle=-s*PI/2):
                    wall(m,2*x,5,fill,WOOD,bays=4,windows=i>=2)
                for t in (-1,1):
                    m.box(WOOD if i>=2 else PALE,s*x,t*y,0,.47,.51,5,hit=True)
                if i<2:
                    for j in range(6):
                        for t in (-1,1):
                            m.box(PALE,s*x,t*(y-.31),j*.804,.59,.68+(.35 if j%2 else 0),.769)
            if i in (1,2,3):
                belt(m,x,y,0,'red',1.76 if i==3 else 1.48,.76)
            if i == 0:
                for face in range(4):
                    with m.at(angle=face*PI/2):
                        depth,span,gap = (x,y,1.9) if face%2==0 else (y,x,.02)
                        relief_base(m,depth,span,gap)
            # Deep limestone returns at the base, lighter timber above. Keep
            # the foot of the shaft and the two entrance sweeps unobstructed.
            for face in range(4):
                depth,span = (x,y) if face%2==0 else (y,x)
                with m.at(angle=face*PI/2):
                    if i < 2:
                        for s in (-1,1):
                            m.box('key',-depth-.21,s*(span+2)/2,3.71,.149,span-2,.63)
                            m.box(PALE,-depth-.206,s*(span+2)/2,3.55,.22,span-2,.134)
                    else:
                        with m.at(-depth-.61,angle=PI/2):
                            rail(m,0,0,.61,span*2+1.22,WOOD,WOOD)
                            m.box(WOOD,0,.3,.43,span*2+1.29,.74,.18,hit=True)
                        for j in range(-2,3):
                            v = j*span*.49
                            post(m,-depth-.38,v,.58,4.33,WOOD,PALE,.153)
                            bracket(m,-depth-.39,v,4.84,WOOD,3)
    floor_opening(m,5.67,7.99,20,(-2.73,.09,-RUN/2,1.92),PALE)
    for s in (-1,1):
        rail(m,0,s*7.79,20,10.94,PALE,WOOD,True)
        with m.at(s*5.47,angle=PI/2):
            rail(m,0,0,20,15.16,PALE,WOOD,True)
    m.inside = False
    # Small offset headhouse shelters the opening, never the beacon or view.
    with m.at(-1.32,-.94,20):
        for s in (-1,1):
            for t in (-1,1):
                post(m,s*1.72,t*3.25,0,3.48,WOOD,PALE,.137)
                bracket(m,s*1.72,t*3.25,3.43,WOOD,3)
            with m.at(s*1.72,0,angle=PI/2):
                rail(m,0,0,0,6.12,WOOD,'red')
        rail(m,0,3.25,0,3.08,WOOD,'red')
        m.box(WOOD,0,0,3.29,4.15,7.16,.19,hit=True)
        for j in range(-4,5):
            m.box('red' if abs(j)==4 else WOOD,0,j*.81,3.213,4.36,.136,.126)
        roof(m,2.68,4.27,3.51,4.52,lift=.65,lined=True)


def stairwell(m):
    m.box(PALE,0,0,0,TOWER_X*2,TOWER_Y*2,FLOOR,hit=True)
    for i in range(4):
        rise = 5-FLOOR if i==0 else 5
        lower = 5*(i+1)-rise
        sign = (-1)**i
        with m.at(sign*1.32,0,lower,sign*PI/2):
            stairs(m,-RUN/2,0,0,rise,RUN,FLIGHT,WOOD)
        if i<3:
            m.box(WOOD,0,sign*(RUN/2+1.69),5*(i+1)-.24,5.38,3.38,.24,hit=True)
            for s in (-1,1):
                with m.at(s*2.66,sign*(RUN/2+1.69),5*(i+1),PI/2):
                    rail(m,0,0,0,3.38,WOOD,WOOD)
            with m.at(0,sign*(TOWER_Y-.17),5*(i+1),PI if sign<0 else 0):
                frieze(m,'tide',0,0,.82,4.26,1.26)
    for s in (-1,1):
        post(m,s*2.82,2.81,0,19.82,WOOD,PALE,.135)


def landmarks():
    rows,doors,variants = manifest()
    for row in rows:
        if row['kind']!='Landmark':
            continue
        dx,dy,sockets = plan([row],doors,variants)
        kind = row['id'][3:].removesuffix('SignalTower')
        if kind=='HarborShrine':
            dx -= abs(compound_offset(kind)[0])
        for part,build in (('extMesh',hall_shell),('intMesh',hall_inside)):
            m = Joinery(row[part].split('.')[-1])
            build(m,kind,dx,dy,sockets)
            yield m
        if kind=='HarborShrine':
            tower = Joinery(row['secondaryExtMesh'].split('.')[-1])
            lookout(tower,sockets)
            yield tower
            inside = Joinery(row['secondaryIntMesh'].split('.')[-1])
            stairwell(inside)
            yield inside


if __name__ == '__main__':
    run('Landmarks',landmarks)
