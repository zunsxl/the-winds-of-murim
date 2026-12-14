"""ART-025 • Shuangjin compounds. See build_shuangjin_kits.py for CLI.

Every part registers on the lot, including BOTH parts of the beacon. Static
fittings here are built-ins; movable contents belong to the room register.
"""
from pathlib import Path
import math
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shuangjin_common import TOWER_RETURN_CM
from build_shuangjin_kits import (DRY, LIME, PI, ROUGH_HALF, ROUGH_HEAD, STONE, TILE, WOOD,
    boards, bracket, flight, lattice, portal, post, rail, reveals, roof, run, wall)

# First gallery, loading/stair hand, roof hip, gate canopy width, front motif.
HALLS = {
    'BlackMarketDen': (340, 1, .24, 365, 'scarf'),
    'CanalWarehouse': (400, -1, .33, 720, 'tenon'),
    'PortGuildhall': (420, -1, .61, 580, 'key'),
    'CustomsHouse': (380, 1, .47, 455, 'wave'),
    'GrandTeahouse': (380, 1, .39, 635, 'vine'),
    'MartialHall': (440, 1, .72, 520, 'pine'),
    'HarborShrine': (460, -1, .67, 472, 'lotus'),
}
CLOTH = ('HouseholdClamp', .773, .268, .98, .473)
PAPER = ('HouseholdClamp', .018, .267, .233, .48)
BAMBOO = ('HouseholdClamp', .27, .517, .48, .735)


def compound_offset(kind):
    """Both envelopes already include the offset to the stair tower."""
    return (0, 0, 0)


def perimeter(m, x, y, peak, style):
    """Front gate and open court flanked by masonry wings, not a solid foyer."""
    pitch, hand, hip, gate, motif = style
    with m.at(0, -y):
        portal(m, ROUGH_HALF, ROUGH_HEAD, 356)
        rule = m.entrance
        for u, v, z, w, d, h, mat in reveals({'hingeSign':1},rule):
            m.box(mat, u, v, z, w, d, h, hit=True)
        for s in (-1,1):
            length = x-176
            with m.at(s*(x-length/2),12):
                wall(m, length, 356, round(length/215), int(hip*10))
            for u in (s*207, s*(gate-59)):
                post(m,u,-33,0,363,14)
                bracket(m,u,-33,361,2)
            m.box(STONE, s*(x+160)/2, -24,-40,x-160,70,40,hit=True)
            m.box(motif, s*207,-49,305,21,3,29)
        m.box(WOOD, 0,-27,346,gate*2-42,24,20,hit=True)
        m.box('key',0,-40,347,gate*2-68,4,15)
        m.box(STONE, 0,-36,-40,320,72,35,hit=True)
        m.box(STONE, 0,-45,-5,320,54,5)
        with m.at(y=92):
            roof(m,gate,159,379,526,hip,32)
    for s in (-1,1):
        with m.at(s*(x-8),-(y+200)/2,0,s*PI/2):
            wall(m,y-200,355,round((y-200)/198),int(hip*10),True)
            m.box(TILE,0,0,355,y-200,52,17,hit=True)
            for i in range(1,4):
                a = (y-200)*(i/4-.5)
                post(m, a, 106,0,346)
                m.beam(WOOD,(a,0,354),(a,118,346),16,13)
            m.box(TILE,0,73,350,y-200,138,12,hit=True)
    # Seat the dry inner footing in a rebate instead of overlapping the slabs.
    m.box(STONE,0,0,-40,x*2-76,y*2,11,hit=True)
    for sign in (-1,1):
        m.box(STONE,sign*(x-2.5),0,-40,15,y*2,11,hit=True)


def hall_shell(m, x, y, peak, style):
    pitch, _, hip, _, motif = style
    shrine = m.row['category'] == 'HarborShrine'
    # Keep the tower entirely outside the sanctuary roof and its collision.
    right = 115 if shrine else x
    left = -x
    mid = (left+right)/2
    half = (right-left)/2
    zmax = peak-240
    levels = [0,pitch] + ([740] if m.row['category']=='GrandTeahouse' else [])
    if shrine:
        levels = [0]
    for i, z in enumerate(levels):
        height = (levels+[zmax])[i+1]-z
        with m.at(mid,y-8,z,PI):
            wall(m, half*2,height,round(half/112),i+2,True)
        for sign, xx in ((-1,left+8),(1,right-8)):
            begin = 79 if shrine and sign>0 else -200
            if begin>0:
                # Enter the east stair directly from the offering court. A
                # continuous side wall here would seal the first tread.
                m.box(DRY,xx,(begin-200)/2,365,17,begin+200,95,hit=True)
                m.box('wave',xx-10,-46,379,4,184,28)
            with m.at(xx,(y+begin)/2,z,sign*PI/2):
                wall(m,y-begin,height,round((y-begin)/213),i+1,True)
        if z:
            with m.at(mid,-200,z):
                wall(m,half*2,height,round(half/104),3,True)
        if z and i==1:
            for j in (-5,-3,-1,1,3,5):
                u = mid+half*j*.17
                post(m,u,-300,0,z-14,13)
                bracket(m,u,-300,z-17,2)
            boards(m,left,right,-326,-203,z)
            rail(m,mid,-317,z,half*2-20)
    for s in (-1,1):
        for j in range(-3,4):
            u = mid+half*j*.31
            v = y-10 if s>0 else -205
            bracket(m,u,v,zmax+6,3)
            m.box(motif,u,v+s*13,zmax-20,37,5,15)
    m.box(DRY,mid,(y-200)/2,zmax,half*2,y+200,22,hit=True)
    with m.at(mid,(y-200)/2):
        roof(m,half+67,(y+200)/2+67,zmax+31,peak,hip,47)
    if shrine:
        with m.at(0,-y):
            for s in (-1,1):
                m.box(STONE,s*(x+40),48,-40,70,92,72,hit=True)
                m.turned(STONE,s*(x+40),48,32,[(29,0),(20,9),(20,53),(25,60),(6,75)])


def interior_gate(m, x, pitch, motif):
    # Sleeve around the translated leaf. The return against the far jamb is
    # double-skinned, so its interior face never crosses the 165 cm track.
    with m.at(0,-200):
        portal(m,87.5,251,pitch-16,True)
        for s in (-1,1):
            length = x-114
            mid = s*(103.5+length/2)
            for side in (-1,1):
                with m.at(mid,side*21):
                    wall(m,length,pitch-16,round(length/190),2)
            m.box(motif,s*126,-31,244,37,3,19)
        m.box(DRY,0,0,pitch-16,2*x-20,51,16,hit=True)


def gallery(m, x, y, pitch, hand):
    """U gallery. Visible stair to the rear bridge, inner void facing the stage."""
    kind = m.row['category']
    x -= 25
    y -= 25
    start = 38
    end = y-232
    stair = x-141
    void = {'BlackMarketDen':132,'GrandTeahouse':468,'MartialHall':481,
            'CanalWarehouse':295,'PortGuildhall':235,'CustomsHouse':220}[kind]
    # Rear access is above the bridge for the den and the customs offices;
    # the warehouse loft and council dais also cross the central line.
    edge = {'BlackMarketDen':-25,'GrandTeahouse':654,'MartialHall':28,
            'CanalWarehouse':-22,'PortGuildhall':-14,'CustomsHouse':-25}[kind]
    far = stair-125
    boards(m,-x,x,-188,start,pitch)
    boards(m,-x,x,end,y,pitch)
    for s in (-1,1):
        a,b = sorted((s*void, s*(far if s==hand else x)))
        boards(m,a,b,start,end,pitch)
        if edge>start:
            with m.at(s*(void+6),(edge+start)/2,pitch,PI/2):
                rail(m,0,0,0,edge-start)
        for v in (start+22,end-22):
            post(m,s*(void+19),v,0,pitch-16,12,DRY)
    if edge>start:
        rail(m,0,start-6,pitch,2*void)
        rail(m,0,edge+6,pitch,2*void)
    boards(m,-void,void,max(start,edge),end,pitch)
    with m.at(hand*stair,start,0,PI/2):
        flight(m,end-start,pitch,220)
    with m.at(hand*(far-8),(start+end)/2,pitch,PI/2):
        rail(m,0,0,0,end-start)
    if kind=='GrandTeahouse':
        # The second ascent is opposite the first; keep the atrium open to 7.2 m.
        with m.at(-stair,start,pitch,PI/2):
            flight(m,end-start,740-pitch,220)
        boards(m,-x,x,-188,start,740)
        boards(m,-x,x,end,y,740)
        boards(m,-far,x,start,end,740)
        with m.at(-far+8,(start+end)/2,740,PI/2):
            rail(m,0,0,0,end-start)
        for u in (-517,517):
            m.box(LIME,u,311,740,14,612,340,hit=True)
            lattice(m,u,810,184,189,0,6)


def dais(m, x, y, z, half, motif):
    for i in range(3):
        m.box(STONE,x,y,z+i*8,half*2-16*i,148-i*15,8,hit=True)
    for s in (-1,1):
        post(m,x+s*(half-36),y,z+24,258,10,DRY)
        bracket(m,x+s*(half-36),y,z+272,2)
    m.box(DRY,x,y,z+278,half*2-21,45,14,hit=True)
    m.box(motif,x,y-24,z+279,half*2-44,3,12)
    m.box(DRY,x,y+26,z+24,half*2-95,16,254,hit=True)
    with m.at(x,y,z+24):
        if motif=='key':
            guild_relief(m)
        elif motif=='pine':
            ancestral_screen(m)
        else:
            for i in range(-2,3):
                h = 117-13*abs(i)
                m.box(STONE,i*39,0,0,35,41,37)
                m.box('lacquer',i*39,0,37,28,38,h)
                m.box('lotus',i*39,-20,25+h,17,3,11)
    m.box('key',x,y-49,z+21,half*2-53,6,10)


def guild_relief(m):
    """Gilded river junk in stepped relief above the clerks' ledger shelf."""
    for i in range(11):
        half = 100+5*i
        m.box('wave' if i%4==0 else DRY,0,4,79+3*i,half*2,24,3)
    for mast, height in ((-94,71),(-13,112),(78,88)):
        m.box('stock',mast,3,112,5,16,height+7)
        for j in range(7):
            m.box(PAPER,mast+6-j,-6,113+height*j/7,69-j*3,6,height/7-1)
            m.box('stock',mast+6-j,-10,112+height*j/7,70-j*3,3,2)
    for sign in (-1,1):
        m.box(DRY,sign*142,-5,0,19,42,51)
        m.box('key',sign*142,-27,6,14,3,39)
    m.box(DRY,0,-5,51,351,51,9,hit=True)
    for i in range(5):
        m.box(PAPER,53*i-106,-6,60,40,29,5+i%3)
        m.box(CLOTH,53*i-106,-6,65+i%3,42,30,1)


def ancestral_screen(m):
    """Inset round pine medallion between two suspended silk registers."""
    m.turned('stock',0,18,132,[(73,0),(76,4),(75,9),(68,13)],32,True)
    m.turned('pine',0,6,132,[(66,0),(65,5)],32,True)
    for s in (-1,1):
        m.box(CLOTH,s*102,10,39,32,9,181)
        for bottom in (36,218):
            m.box('stock',s*102,9,bottom,40,14,6)
        m.turned(STONE,s*78,-26,0,[(17,0),(17,6),(11,12),(8,43),(17,50)],12)
        m.turned('lotus',s*78,-26,49,[(13,0),(20,7),(19,12)],16)


def stage(m):
    """Pleated architectural valance, paired tied wings and carved proscenium."""
    for i in range(3):
        m.box(DRY,0,437,13*i,588-15*i,365-22*i,13,hit=True)
    for sign in (-1,1):
        post(m,sign*258,314,39,443,15,DRY)
        bracket(m,sign*258,314,468,3)
        for i in range(11):
            x = sign*(143+9*i)
            mid = sign*(200+3.5*i)
            y = 345+7*math.cos(i*1.8)
            for a,b in (((x,y,39),(mid,y,179)),((mid,y,179),(x,y,426))):
                m.beam(CLOTH,a,b,11,10)
        m.box('key',sign*218,344,174,60,32,14)
        m.hull(sign*194,345,39,106,24,390)
    m.box(DRY,0,314,465,598,53,20,hit=True)
    for i in range(-27,28):
        m.box(CLOTH,10*i,325+5*math.sin(i*1.5),373+5*math.cos(i*.46),10.5,19,86)
    m.box('vine',0,308,390,552,7,12)
    for i in range(-4,5):
        lattice(m,i*61,414,61,52,1,300)
    m.box(CLOTH,0,595,39,514,14,417,hit=True)
    m.box(DRY,0,594,453,539,23,17)


def customs(m):
    # Counter returns flank the route from declaration desk to suspended balance.
    for sign in (-1,1):
        m.box(DRY,sign*323,-59,0,266,61,97,hit=True)
        m.box('key',sign*323,-91,68,256,5,18)
        m.box(DRY,sign*323,-59,97,280,71,9)
        for i in range(-2,3):
            m.box(PAPER,sign*323+i*39,-59,106,30,39,2+i%2)
    with m.at(-480,401):
        post(m,0,0,0,256,9,DRY)
        m.beam('stock',(-140,0,209),(140,0,225),9,12,hit=True)
        for s in (-1,1):
            z = 100+s*8
            m.turned('stock',s*117,0,z,[(19,0),(34,12),(35,15)])
            for j in range(3):
                a = j*2*PI/3
                m.beam('stock',(s*117+32*math.cos(a),32*math.sin(a),z+14),(s*117,0,z+117),2,2)
            m.hull(s*117,0,z,68,68,113)


def warehouse(m):
    for x in (-477,-223,321):
        for u in (-96,96):
            post(m,x+u,633,0,384,10,DRY)
        for z in (43,162,281):
            m.box(DRY,x,633,z,206,112,10,hit=True)
            m.box(BAMBOO,x,575,z,133,7,15)
    with m.at(520,260):
        post(m,0,0,0,384,15,DRY)
        m.box(DRY,0,-115,308,33,290,28,hit=True)
        m.beam(DRY,(0,0,156),(0,-189,313),24,25,hit=True)
        m.turned('stock',0,-244,281,[(32,-23),(37,-18),(37,18),(32,23)],24,True)
        for x in (-30,30):
            m.box(BAMBOO,x,-244,96,4,4,190)
        m.box(DRY,0,-244,85,127,86,12,hit=True)
        m.hull(0,-244,97,78,40,202)


def alcoves(m):
    for x in (-669,-403,-137):
        for s in (-1,1):
            post(m,x+s*117,476,0,324,10,DRY)
        for i in range(15):
            a, b = PI*i/15, PI*(i+1)/15
            def point(t):
                return x+117*math.cos(t),476,191+109*math.sin(t)
            m.beam(STONE,point(a),point(b),43,21,hit=True)
        m.box(BAMBOO,x,603,0,216,81,113,hit=True)
        m.box('scarf',x,561,37,204,5,17)
    m.box(LIME,80,345,340,14,589,340,hit=True)
    m.box(DRY,80,51,340,22,22,340,hit=True)


def hall_inside(m, x, y, style):
    pitch, hand, _, _, motif = style
    kind = m.row['category']
    # Separate finish bed from the exterior base; cut out both threshold strips.
    x, y = x-10,y-10
    m.box(STONE,0,0,-29,2*x,2*y,14,hit=True)
    for s in (-1,1):
        m.box(STONE,s*(x-14),0,-40,28,2*y,11)
        m.box(STONE,s*(x+160)/2,-y+4,-15,x-160,8,15)
    m.box(STONE,0,(-y-210)/2,-15,2*x,y-226,15,hit=True)
    for s in (-1,1):
        m.box(DRY,s*(x+87.5)/2,-200,-15,x-87.5,36,15)
    if kind == 'HarborShrine':
        boards(m,-x,300,-182,y,0,15)
        boards(m,820,x,-182,y,0,15)
        boards(m,300,820,-182,80,0,15)
        boards(m,300,820,600,y,0,15)
    else:
        boards(m,-x,x,-182,y,0,15)
    interior_gate(m,x,pitch,motif)
    if kind != 'HarborShrine':
        gallery(m,x,y,pitch,hand)
    top = m.row['boundsCm'][5]
    for s in (-1,1):
        m.box(DRY,s*(x-20),20,top-18,27,372,18,hit=True)
    if kind=='GrandTeahouse':
        stage(m)
    elif kind=='CanalWarehouse':
        warehouse(m)
    elif kind=='CustomsHouse':
        customs(m)
    elif kind=='BlackMarketDen':
        alcoves(m)
    elif kind=='HarborShrine':
        dais(m,-76,601,0,189,motif)
        m.box(PAPER,-76,571,204,116,12,45)
    elif kind=='PortGuildhall':
        dais(m,0,481,pitch,270,motif)
        for x0 in (335,773):
            lattice(m,x0,509,170,198,1,202)
            m.box(LIME,x0,202,pitch,170,14,89,hit=True)
            m.box(PAPER,x0,192,448,100,6,37)
    else:
        dais(m,0,619,pitch,196,motif)
        for u in (-790,-539):
            lattice(m,u,105,235,209,2,384)
            m.box(LIME,u,384,0,235,13,105,hit=True)
            m.box(CLOTH,u,374,58,196,8,30)


def tower_inside(m):
    """Wind to the west landing, then turn outside the deck's bearing area.

    Capping the old last circuit would leave only 80 cm over its last turn.
    The new pitch is 424 cm; the highest covered landing has 358 cm clear.
    """
    m.box(STONE,0,0,-40,520,520,40,hit=True)
    rise = 460
    for i in range(11):
        delta = 106
        with m.at(z=rise,angle=(i+1)*PI/2):
            boards(m,-260,-58,-260,-58,0)
            with m.at(-58,-159):
                flight(m,116,delta,202,(1,),flush=True)
            if i%4 == 0:
                m.box('key',-150,-59,-15,160,5,11)
        rise += delta
    # North return: 8 + 6 + 8 risers, two full turns and a clear
    # 202 x 202 arrival on the east side of the exposed stone platform.
    north = -TOWER_RETURN_CM
    turn = north+202
    boards(m,-260,-58,-260,-58,rise)
    with m.at(-159,-260,rise,-PI/2):
        flight(m,-260-turn,136,202,(1,),flush=True)
    boards(m,-260,-58,north,turn,rise+136)
    with m.at(-58,north+101,rise+136):
        flight(m,116,102,202,(1,),flush=True)
    boards(m,58,260,north,turn,rise+238)
    with m.at(159,turn,rise+238,PI/2):
        flight(m,-260-turn,136,202,(1,),flush=True)
    for x in (-212,212):
        m.box(DRY,x,213,2359,13,13,41)
        m.box(LIME,x,213,2290,46,30,72)
        m.box(PAPER,x,197,2299,32,4,54)
        bracket(m,x,213,2394,2)


def stair_return(m):
    """Bracketed bay over the approach, open to the lookout at the top."""
    north = -TOWER_RETURN_CM
    center = (north-260)/2
    for sign in (-1,1):
        x = sign*277
        # Knee braces carry the transverse landing girder back to the tower.
        m.beam(WOOD,(x,-274,1220),(x,north+38,1580),30,32,hit=True)
        m.box(WOOD,x,center,1576,34,-260-north,39,hit=True)
        post(m,x,north+36,1615,775,13)
        bracket(m,x,north+36,1576,3)
        bracket(m,x,north+36,2390,2)
        with m.at(x,center,1615,sign*PI/2):
            wall(m,-260-north,775,2,1,sill=390)
    # Closed soffit, fascia and cross ties below both turning platforms.
    m.box(WOOD,0,center,1590,526,-260-north,16,hit=True)
    m.box(WOOD,0,north-10,1590,552,20,156,hit=True)
    for y in (north+36,center,-290):
        m.box(WOOD,0,y,1556,586,30,34,hit=True)
    m.box(WOOD,0,north+36,1733,582,33,13,hit=True)
    m.box(WOOD,159,north+36,1746,202,33,102,hit=True)
    with m.at(0,north-10,1746):
        wall(m,552,644,3,2,sill=235)
    with m.at(y=center):
        roof(m,337,-center-192,2410,2590,.47,34)


def tower_shell(m):
    for s in (-1,1):
        for t in (-1,1):
            # Set the approach posts back behind the first flight's clear line.
            post(m, s*277,277 if t>0 else -252,-40,2450,15)
    for i,z in enumerate((0,460,845,1230,1615)):
        height = 460 if not i else 385
        for side in range(4):
            with m.at(z=z,angle=side*PI/2):
                if side==0 and i==4:
                    # Both stair runs cross this face; neither lintel nor
                    # the original skirt collision may seal the return.
                    continue
                if side==0 and i==1:
                    with m.at(-114,-272):
                        wall(m,310,height,2,i,True)
                    m.box(WOOD,155,-272,331,230,20,54,hit=True)
                elif side or i:
                    with m.at(y=-272):
                        wall(m,542,height,3,i,True)
                else:
                    m.box(WOOD,0,-272,340,552,18,120,hit=True)
                if not side and not i:
                    continue
                # The bottom west verge returns short at the court stair.
                cut = side==3 and i==0
                for x in (-260,0,211 if cut else 260):
                    bracket(m,x,-278,height-33,2)
                m.box(WOOD,-17 if cut else 0,-287,height-39,549 if cut else 583,42,21,hit=True)
                for k in range(-14,11 if cut else 15):
                    x = k*23
                    flare = 21*(k/14)**6
                    m.beam(TILE,(x,-275,height+15+flare),(x,-338,height-18+flare),23.2,11)
                    m.turned(TILE,x,-338,height-18+flare,[(7,-4),(7,5),(5,7)],10,True)
                m.hull(-29 if cut else 0,-311,height-28,552 if cut else 610,61,48)
    stair_return(m)
    # Finished weather deck is one continuous bearing surface on the outer
    # shell, not dry floorboards. Do not run a curb across the stair exit.
    with m.at(z=m.row['sockets']['LM_BeaconDeck'][2]):
        m.box(STONE,0,0,-16,520,520,16,hit=True)
        rail(m,-105,-252,0,308,timber=WOOD)
        for side in range(4):
            with m.at(angle=side*PI/2):
                if side:
                    rail(m,0,-276,0,534,timber=WOOD)
                    m.box(STONE,0,-282,-40,570,44,40,hit=True)
                m.box(WOOD,0,-273,372,560,31,37,hit=True)
                m.box('lotus',0,-291,374,95,6,31)
    with m.at(y=206):
        roof(m,337,131,2420,2640,.57,43)


def landmark(m, layout):
    kind = m.row['category']
    if kind=='SignalTower':
        x,y,_ = m.row['sockets']['LM_BeaconDeck']
        with m.at(x,y):
            (tower_inside if m.dry else tower_shell)(m)
        return
    lot, = [r for r in layout['Lots'] if r['design']=='SM_Landmark_'+kind]
    x,y = map(max,zip(*lot['footprintCm']))
    if m.dry:
        hall_inside(m,x,y,HALLS[kind])
    else:
        door, = [d for d in layout['Doors'] if d['buildingId']==lot['id'] and d['doorId'].endswith('01')]
        m.entrance = layout['DoorsIndex']['variants'][door['variant']]
        peak = m.row['boundsCm'][5]
        perimeter(m,x,y,peak,HALLS[kind])
        hall_shell(m,x,y,peak,HALLS[kind])
        if kind=='HarborShrine':
            # Court to the tower's south-east landing. The first turn is
            # entirely outside the inner door's swept path.
            with m.at(124,-46):
                flight(m,494,460,202,(-1,))
            boards(m,618,820,-147,80,460)
            with m.at(825,-32,460,PI/2):
                rail(m,0,0,0,217)


def ascent(m):
    kind = m.row['category']
    if kind=='SignalTower':
        return (706,143,635),(704,521,696),17
    if kind=='HarborShrine':
        return (8,-117,175),(-38,533,161),22
    if kind=='GrandTeahouse':
        return (-263,-127,175),(309,449,267),15
    if kind=='BlackMarketDen':
        return (110,-105,175),(-146,491,156),19
    hand = HALLS[kind][1]
    return (-hand*176,-128,175),(hand*432,395,216),16


def beacon_preview(layout, samples):
    """Inspect the last climb and lookout with both registered meshes present."""
    from build_shuangjin_kits import Joinery, render, sj
    inside = Joinery(sj.load_catalog()['SM_Landmark_SignalTower_Int'])
    landmark(inside,layout)
    inside.bake()
    render(inside,samples,prefix='BeaconDeck',poses=[
        ((719,-90,2040),(709,380,2080),20), ((1700,-1090,2650),(560,180,1590),27),
        ((60,1570,175),(560,300,1400),17), ((749,156,2175),(472,353,2005),16),
        ((447,15,3060),(560,145,2000),28), ((2500,200,1300),(560,200,1300),-3100)])


def junctions():
    """Blender -- --junctions: assembled checks, no extra shipping meshes."""
    import bpy
    from common_fbx import reset_scene_cm
    from build_shuangjin_kits import Joinery, render, sj
    reset_scene_cm()
    layout, catalog = sj.load_layout(), sj.load_catalog()
    for kind in HALLS:
        bpy.data.batch_remove([o for o in bpy.data.objects if o.type=='MESH']+list(bpy.data.meshes))
        names = [kind,'SignalTower'] if kind=='HarborShrine' else [kind]
        for name in names:
            for part in ('Ext','Int'):
                m = Joinery(catalog[f'SM_Landmark_{name}_{part}'])
                landmark(m,layout)
                m.bake()
                if name == kind and part == 'Int':
                    hall = m
        pitch, hand = HALLS[kind][:2]
        frames = [ascent(hall), ((0,-502,175),(0,0,158),22),
                  ((-hand*208,111,pitch+175),(0,534,pitch+154),19),
                  ((0,-105,175),(hand*761,418,255),16)]
        if kind=='HarborShrine':
            frames[2:] = [ascent(m),((716,195,2175),(553,-239,2142),19)]
        render(hall,3,poses=frames,prefix='Joined_'+kind)


if __name__ == '__main__':
    if '--junctions' in sys.argv:
        junctions()
    else:
        run('Landmarks',landmark)
