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
    barrel, boards, bracket, flight, lattice, portal, post, rail, reveals, roof, run, wall)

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
LANTERN_GLOW = ('LatticeClamp', 1/16, .04, 3/16, .96)


def framed_lantern(m, x, y, z, w, h, timber, paper_mat=None, inset_core=False):
    """Open timber-framed Song lantern cage with translucent paper glow core."""
    stile = 2.6 if w >= 20 else 2.2
    core_w = w - 4.0 if paper_mat is None else w - 3.0
    cz = z + 0.5 if inset_core else z
    ch = h - 1.0 if inset_core else h
    if paper_mat is None:
        m.box(timber, x, y, cz, core_w, core_w, ch,
              finishes={2: LANTERN_GLOW, 3: LANTERN_GLOW, 4: LANTERN_GLOW, 5: LANTERN_GLOW})
    else:
        m.box(paper_mat, x, y, cz, core_w, core_w, ch)
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.box(timber, x + sx * (w / 2 - stile / 2), y + sy * (w / 2 - stile / 2), z, stile, stile, h)
    m.box(timber, x, y, z + h, w + 5, w + 5, 4)
    m.box(timber, x, y, z + h + 4, w - 2, w - 2, 2.5)
    m.box(timber, x, y, z - 4, w + 4, w + 4, 4)


def customs_wing_eaves(m, x, y, gate):
    """Pitched Song upturned barrel-tile coping roofs & exposed rafters on CustomsHouse court wings."""
    # Front outer masonry wings (strictly outside gatehouse roof |x| > gate)
    for s in (-1, 1):
        x_in = gate + 4
        x_out = x + 22
        span = x_out - x_in
        n_ribs = 22
        y_ridge = -y + 12
        y_front = -y - 54
        y_back = -y + 64
        z_plate = 356.0
        z_ridge = 414.0
        z_eave = 360.0
        # Timber wall plate & central ridge beam
        m.box(WOOD, s * (x_in + x_out) / 2, y_ridge, z_plate + 1, span, 36, 10)
        m.box(TILE, s * (x_in + x_out) / 2, y_ridge, z_ridge, span + 8, 18, 12)
        for k in range(n_ribs + 1):
            t = k / n_ribs
            ux = s * (x_in + t * span)
            edge_f = max(0.0, (t - 0.78) / 0.22)
            lift = 16.0 * (edge_f ** 2)
            p_r = (ux, y_ridge, z_ridge + lift * 0.35)
            p_f = (ux, y_front, z_eave + lift)
            p_b = (ux, y_back, z_eave + 4 + lift * 0.5)
            if k < n_ribs:
                t2 = (k + 1) / n_ribs
                ux2 = s * (x_in + t2 * span)
                edge_f2 = max(0.0, (t2 - 0.78) / 0.22)
                lift2 = 16.0 * (edge_f2 ** 2)
                p_r2 = (ux2, y_ridge, z_ridge + lift2 * 0.35)
                p_f2 = (ux2, y_front, z_eave + lift2)
                p_b2 = (ux2, y_back, z_eave + 4 + lift2 * 0.5)
                # Front slope top ring CCW from +Z
                top_f = [p_f, p_f2, p_r2, p_r] if s > 0 else [p_f2, p_f, p_r, p_r2]
                m.solid(TILE, [(u, v, h - 6) for u, v, h in top_f] + top_f)
                # Court slope top ring CCW from +Z
                top_b = [p_r, p_r2, p_b2, p_b] if s > 0 else [p_r2, p_r, p_b, p_b2]
                m.solid(TILE, [(u, v, h - 6) for u, v, h in top_b] + top_b)
            barrel(m, p_r, p_f, 4.4)
            barrel(m, p_r, p_b, 4.4)
            if k % 2 == 0:
                m.beam(WOOD, (ux, y_ridge - 4, z_plate + 4), (ux, y_front + 6, z_eave - 6 + lift), 6, 7)
                m.beam(WOOD, (ux, y_ridge + 4, z_plate + 4), (ux, y_back - 6, z_eave - 2 + lift * 0.5), 6, 7)
        # Outer gable timber verge board closing the side under the pitched coping
        m.box(WOOD, s * (x_out - 12), y_ridge, z_plate + 10, 12, 56, 30)
        # Side court walls & colonnade pitched barrel-tile roof (|x| = x-8, y in [-y+48..-206])
        x_wall = s * (x - 8)
        x_outer = s * (x + 38)
        x_inner = s * (x - 144)
        y0, y1 = -y + 44, -206
        n_side = 24
        m.box(TILE, x_wall, (y0 + y1) / 2, 398, 16, y1 - y0 + 12, 11)
        for k in range(n_side + 1):
            t = k / n_side
            uy = y0 + t * (y1 - y0)
            p_r = (x_wall, uy, 398.0)
            p_o = (x_outer, uy, 358.0)
            p_i = (x_inner, uy, 349.0)
            if k < n_side:
                t2 = (k + 1) / n_side
                uy2 = y0 + t2 * (y1 - y0)
                p_r2 = (x_wall, uy2, 398.0)
                p_o2 = (x_outer, uy2, 358.0)
                p_i2 = (x_inner, uy2, 349.0)
                # Ensure top ring is CCW from +Z for both s=-1 and s=+1
                top_o = [p_r, p_o, p_o2, p_r2] if s > 0 else [p_o, p_r, p_r2, p_o2]
                m.solid(TILE, [(u, v, h - 6) for u, v, h in top_o] + top_o)
                top_i = [p_i, p_r, p_r2, p_i2] if s > 0 else [p_r, p_i, p_i2, p_r2]
                m.solid(TILE, [(u, v, h - 6) for u, v, h in top_i] + top_i)
            barrel(m, p_r, p_o, 4.2)
            barrel(m, p_r, p_i, 4.4)
            if k % 2 == 0:
                m.beam(WOOD, (x_wall, uy, 362), (x_outer - s * 4, uy, 352), 6, 7)
                m.beam(WOOD, (x_wall, uy, 362), (x_inner + s * 6, uy, 343), 7, 8)


def compound_offset(kind):
    """Both envelopes already include the offset to the stair tower."""
    return (0, 0, 0)


def perimeter(m, x, y, peak, style):
    """Front gate and open court flanked by masonry wings, not a solid foyer."""
    pitch, hand, hip, gate, motif = style
    shrine = m.row['category']=='HarborShrine'
    civic = m.row['category'] in ('PortGuildhall','CustomsHouse')
    cust = m.row['category']=='CustomsHouse'
    if shrine or civic:
        # Broad dressed landing below the fixed sill; risers stop flush at 0.
        for i in range(3):
            m.box(STONE,0,-y-63+22*i,-40,2*gate+120-21*i,23,14+12*i,hit=True)
        for sign in (-1,1):
            for i in range(3):
                width = x-gate-55-i*12
                m.box(STONE,sign*(x-width/2),-y-16,18*i,width,91-i*16,18,hit=True)
    # Leave the full 120 cm overhead link clear outside the shrine.
    # Recess the supports with the canopy and keep a projecting drip line.
    setback = 16 if shrine else 0
    with m.at(0, -y):
        portal(m, ROUGH_HALF, ROUGH_HEAD, 356)
        if shrine:
            # The two timber finish strips meet at the pivot line.
            m.hull(0,0,-32,2*ROUGH_HALF,36,32)
        rule = m.entrance
        for u, v, z, w, d, h, mat in reveals({'hingeSign':1},rule):
            m.box(mat, u, v, z, w, d, h, hit=True)
        for s in (-1,1):
            length = x-176
            with m.at(s*(x-length/2),12):
                wall(m,length,356,round(length/215),int(hip*10),sill=159 if shrine else 94)
                if not cust:
                    # Cap the court returns on both faces, even beyond the gate roof.
                    m.box(TILE,0,0,356,length+12,76,12,hit=True)
                    m.box(TILE,0,0,368,length+15,33,10)
                else:
                    # Collision plate beneath pitched Song wing coping
                    m.box(WOOD,0,0,350,length+8,32,6,hit=True)
                if shrine:
                    stone_frieze(m,0,-17,55,length,73)
            for u in (s*207, s*(gate-59)):
                if cust:
                    # Dressed octagonal stone drum column shoe + raised timber post + Lock B knee braces
                    m.turned(STONE,u,setback-33,0,[(22,0),(22,12),(18,18),(18,34),(15,40)])
                    post(m,u,setback-33,34,329,14)
                    bracket(m,u,setback-33,361,2)
                    m.beam(WOOD,(u,setback-33,296),(u-s*46,setback-33,346),8,9)
                    # Bracketed timber lantern hanger arm + glowing open-cage Song lantern (Y >= -1021)
                    m.box(WOOD,u,-48,304,10,30,9)
                    m.beam(WOOD,(u,-34,272),(u,-57,304),7,7)
                    m.box(WOOD,u,-57,294,4,4,12)
                    framed_lantern(m,u,-57,260,22,34,WOOD)
                else:
                    post(m,u,setback-33,0,363,14)
                    bracket(m,u,setback-33,361,2)
            if not (shrine or civic):
                m.box(STONE,s*(x+160)/2,-24,-40,x-160,70,40,hit=True)
            else:
                m.box(STONE,s*(x+160)/2,0,-40,x-160,20,40,hit=True)
            m.box(motif, s*207,setback-49,305,21,3,29)
        m.box(WOOD, 0,setback-27,346,gate*2-42,24,20,hit=True)
        m.box('key',0,setback-40,347,gate*2-68,4,15)
        if cust:
            # Lock B Stepped-brocade civic gatehouse signboard plaque + dense dougong & exposed rafters
            m.box(WOOD, 0, -48, 312, 250, 10, 48)
            m.box(WOOD, 0, -51, 358, 268, 16, 7)
            m.box(WOOD, 0, -51, 308, 268, 16, 7)
            m.box('key', 0, -54.5, 320, 224, 3, 32)
            for s in (-1, 1):
                m.box(WOOD, s*130, -49, 310, 10, 16, 52)
                m.box('wave', s*98, -56.5, 328, 22, 2, 16)
                m.box(STONE, s*178, -24, 0, 30, 26, 42)
            for u in (-104, 0, 104):
                bracket(m, u, -24, 361, 2)
            for u in range(-gate + 36, gate - 35, 52):
                m.beam(WOOD, (u, -24, 374), (u, -64, 362), 6, 8)
        if shrine:
            stone_frieze(m,0,setback-41,318,gate*2-38,55)
            for hand in (-1,1):
                for u in (207,gate-59):
                    m.box(STONE,hand*u,setback-33,-40,39,39,359,hit=True)
                    for z in (0,63,295):
                        m.box(STONE,hand*u,setback-33,z,49,49,18)
        if civic:
            for hand in (-1,1):
                stone_frieze(m,hand*(x+gate)/2,-18,28,x-gate-16,52)
        if not (shrine or civic):
            m.box(STONE,0,-36,-40,320,72,35,hit=True)
            m.box(STONE,0,-45,-5,320,54,5)
            if m.row['category'] == 'GrandTeahouse':
                # Grand Teahouse west entrance portal craft (1B / 5B):
                # Formal carved signboard plaque under gatehouse eave + flanking bracketed lantern arms + stone shoes
                m.box(WOOD, 0, -48, 286, 258, 12, 54)
                m.box(WOOD, 0, -54, 336, 272, 16, 8)
                m.box(WOOD, 0, -54, 282, 272, 16, 8)
                m.box('key', 0, -55, 294, 232, 3, 38)
                for s in (-1, 1):
                    # Carved side brackets supporting signboard & stone drum shoes at gate jambs
                    m.box(WOOD, s*132, -48, 286, 10, 18, 56)
                    m.box(STONE, s*178, -28, -40, 42, 46, 56)
                    # Bracketed timber lantern hanger arms flanking Door_01 (strictly inside Y >= -1125)
                    m.box(WOOD, s*207, -46, 294, 10, 34, 10)
                    m.beam(WOOD, (s*207, -34, 262), (s*207, -58, 294), 7, 7)
                    framed_lantern(m, s*207, -58, 258, 22, 34, WOOD)
        else:
            m.box(STONE,0,-6,-40,320,12,35,hit=True)
        with m.at(y=112 if shrine else 92):
            roof(m,gate,159,379,526,hip,32)
    for s in (-1,1):
        with m.at(s*(x-8),-(y+200)/2,0,s*PI/2):
            wall(m,y-200,355,round((y-200)/198),int(hip*10),True)
            if not cust:
                m.box(TILE,0,0,355,y-200,52,17,hit=True)
            for i in range(1,4):
                a = (y-200)*(i/4-.5)
                if cust:
                    m.turned(STONE,a,106,0,[(18,0),(18,12),(15,18),(15,30)])
                    post(m, a, 106,28,318)
                    m.beam(WOOD,(a,106,294),(a,32,344),8,9)
                else:
                    post(m, a, 106,0,346)
                m.beam(WOOD,(a,0,354),(a,118,346),16,13)
            if not cust:
                m.box(TILE,0,73,350,y-200,138,12,hit=True)
            else:
                # Hit plate for side colonnade roof & timber eaves purlin
                m.box(WOOD,0,106,336,y-200,18,14,hit=True)
    if cust:
        customs_wing_eaves(m, x, y, gate)
    # Key the shell 26 cm into the finish bed on every exposed edge.
    m.box(STONE,0,0,-40,x*2,y*2,26,hit=True)
    for sign in (-1,1):
        m.box(STONE,sign*(x-9),0,-40,29,y*2,48,hit=True)
        m.box(STONE,0,sign*(y-9),-40,x*2,26,39,hit=True)
        # Raised returns stop short of the fixed door sweep. The continuous
        # subsill below them overlaps both the interior bed and the gate.
        m.box(STONE,sign*(x+179)/2,-y+11,-35,x-179,31,47)
    if shrine:
        # Pale tide-stone terraces rise beside the processional threshold.
        # The central door and the paifang share a fixed level approach.
        for side in (-1,1):
            for j in range(5):
                m.box(STONE,side*793,-y-66+14*j,0,625-25*j,17,13*(j+1))
            stone_frieze(m,side*786,-y-16,68,519,41)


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
    tea = m.row['category'] == 'GrandTeahouse'
    cust = m.row['category'] == 'CustomsHouse'
    glazed = tea or cust
    for i, z in enumerate(levels):
        height = (levels+[zmax])[i+1]-z
        with m.at(mid,y-8,z,PI):
            if tea:
                # Close blank sky-hole on rear wall with refined fanlight lattice
                wall(m, half*2,height,round(half/112),i+2,False,shutters=True,fanlight=True)
            elif cust:
                # Lock C full translucent Song oiled-paper screens with folded shutters
                wall(m, half*2,height,round(half/112),i+2,False,shutters=True,fanlight=False)
            else:
                wall(m, half*2,height,round(half/112),i+2,True,shutters=True)
        for sign, xx in ((-1,left+8),(1,right-8)):
            begin = 79 if shrine and sign>0 else -200
            if begin>0:
                # Enter the east stair directly from the offering court. A
                # continuous side wall here would seal the first tread.
                m.box(DRY,xx,(begin-200)/2,365,17,begin+200,95,hit=True)
                m.box('wave',xx-10,-46,379,4,184,28)
            with m.at(xx,(y+begin)/2,z,sign*PI/2):
                if tea:
                    # Enclose all floors of side walls with framed Song fanlight lattice
                    wall(m,y-begin,height,round((y-begin)/213),i+1,False,fanlight=True)
                elif cust:
                    # Full translucent Song oiled-paper screens (zero grey ground bleeding into PT-17!)
                    wall(m,y-begin,height,round((y-begin)/213),i+1,False,fanlight=False)
                else:
                    wall(m,y-begin,height,round((y-begin)/213),i+1,True)
        if z:
            with m.at(mid,-200,z):
                if i==1:
                    # The projecting street gallery is entered, not glazed off.
                    for sign in (-1,1):
                        width = half-154
                        with m.at(sign*(154+width/2)):
                            wall(m,width,height,round(width/210),3,fanlight=tea)
                        post(m,sign*144,0,0,height,12)
                    m.box(WOOD,0,0,height-56,314,23,56,hit=True)
                    m.box(DRY,0,-.5,-16,320,5,16,hit=True)
                    if cust:
                        # Framed transom, slender jamb trim & flanking lanterns over enterable Floor 1 veranda portal
                        m.box(WOOD,0,0,height-88,308,16,12)
                        lattice(m,0,height-76,288,20,1,y=0)
                        for s in (-1, 1):
                            m.box(WOOD, s*158, -14, height-130, 8, 28, 8)
                            m.beam(WOOD, (s*158, -4, height-156), (s*158, -22, height-130), 6, 6)
                            framed_lantern(m, s*158, -22, height-166, 20, 30, WOOD)
                else:
                    if tea:
                        # Floor 3 west facade: warm glazed fanlight lattice with folded shutters (no gaping black hole!)
                        wall(m,half*2,height,round(half/112),3,False,shutters=True,fanlight=True)
                    else:
                        wall(m,half*2,height,round(half/104),3,True)
        if z and i==1:
            for j in (-5,-3,-1,1,3,5):
                u = mid+half*j*.17
                if cust:
                    m.turned(STONE,u,-300,0,[(20,0),(20,12),(16,18),(16,32)])
                    post(m,u,-300,30,z-44,13)
                    bracket(m,u,-300,z-17,3)
                    m.beam(WOOD,(u,-300,z-68),(u,-246,z-18),8,9)
                else:
                    post(m,u,-300,0,z-14,13)
                    bracket(m,u,-300,z-17,2)
            boards(m,left,right,-326,-203,z)
            if tea or cust:
                teahouse_rail(m,mid,-317,z,half*2-20,WOOD)
                if cust:
                    # Corbelled balcony fascia & joists (Lock B Stepped brocade)
                    m.box(WOOD,mid,-323,z-22,half*2-14,14,20)
                    for u in range(int(left+48),int(right-47),80):
                        m.box(WOOD,u,-308,z-28,10,42,10)
            else:
                rail(m,mid,-317,z,half*2-20)
        if tea and z and i==2:
            # Grand Teahouse Floor 3 overhanging west balcony + upturned intermediate Song barrel-tile eave canopy (1B!)
            # Floor 2 veranda columns carrying Floor 3 balcony & intermediate eave
            for j in (-5,-3,-1,1,3,5):
                u = mid + half*j*0.17
                post(m, u, -300, pitch, z - pitch - 14, 12, WOOD)
                bracket(m, u, -300, z - 16, 2)
                # Knee braces from veranda posts up to balcony fascia
                m.beam(WOOD, (u, -300, z - 68), (u, -245, z - 18), 9, 10)
            # Floor 3 cantilevered balcony deck & corbelled fascia joists
            boards(m, left + 12, right - 12, -322, -203, z)
            m.box(WOOD, mid, -322, z - 22, half*2 - 20, 18, 22)
            for u in range(int(left + 48), int(right - 47), 76):
                m.box(WOOD, u, -310, z - 28, 10, 44, 10)
            teahouse_rail(m, mid, -314, z, half*2 - 36, WOOD)
            # Continuous timber eave ledger beam mounted on fascia above veranda brackets (z=728..740 > bracket top 725)
            m.box(WOOD, mid, -333.5, z - 12, half*2 - 20, 5, 12)
            # Intermediate upturned curved Song barrel-tile eave skirt projecting west from eave ledger
            # Starts strictly west of fascia (-331), joists (-332), and veranda brackets (-336) -> ZERO intersection!
            eave_span = half - 14
            n_ribs = 44
            y_eave_back, y_eave_front = -336.5, -428.0
            for k in range(n_ribs + 1):
                t = k / n_ribs
                ux = mid + (2*t - 1) * eave_span
                # Subtle corner upturn at outer 22% of span (Song flying eaves!)
                edge_f = max(0.0, (abs(2*t - 1) - 0.78) / 0.22)
                lift_z = 24.0 * (edge_f ** 2)
                p_back = (ux, y_eave_back, z - 2)
                p_front = (ux, y_eave_front, z - 38 + lift_z)
                if k < n_ribs:
                    # Curved clay tile deck segment
                    t2 = (k + 1) / n_ribs
                    ux2 = mid + (2*t2 - 1) * eave_span
                    edge_f2 = max(0.0, (abs(2*t2 - 1) - 0.78) / 0.22)
                    lift_z2 = 24.0 * (edge_f2 ** 2)
                    p_b2 = (ux2, y_eave_back, z - 2)
                    p_f2 = (ux2, y_eave_front, z - 38 + lift_z2)
                    # Joinery.solid winds the upper ring counterclockwise from +Z.
                    # Start at the street edge (negative Y) and advance along +X.
                    top = [p_front, p_f2, p_b2, p_back]
                    m.solid(TILE, [(u, v, h - 6) for u, v, h in top] + top)
                # Individual Song barrel-tile rib + drip roll
                barrel(m, p_back, p_front, 5.2)
                # Exposed eave rafter tail directly beneath every 2nd rib (z >= 725 at y=-332, clear of brackets <= 724)
                if k % 2 == 0:
                    m.beam(WOOD, (ux, y_eave_back, z - 11.5), (ux, y_eave_front + 8.0, z - 46 + lift_z), 7, 7)
            # Decorative framed glowing corner lanterns hanging cleanly from the upturned Floor 3 eave corners
            for s in (-1, 1):
                lx = mid + s * (eave_span - 24)
                ly = -404.0
                edge_l = max(0.0, ((eave_span - 24) / eave_span - 0.78) / 0.22)
                lift_l = 24.0 * (edge_l ** 2)
                frac_l = (ly - y_eave_back) / (y_eave_front - y_eave_back)
                z_soffit = (z - 8.0) + frac_l * ((z - 44.0 + lift_l) - (z - 8.0))
                m.box(WOOD, lx, ly, z_soffit - 18, 4, 4, 20)
                framed_lantern(m, lx, ly, z_soffit - 52, 24, 32, WOOD)
    for s in (-1,1):
        if tea and s < 0:
            count_b, step_b = range(-5, 6), 0.17
        elif cust and s < 0:
            count_b, step_b = range(-4, 5), 0.22
        else:
            count_b, step_b = range(-3, 4), 0.31
        for j in count_b:
            u = mid+half*j*step_b
            v = y-10 if s>0 else -205
            bracket(m,u,v,zmax+6,3)
            m.box(motif,u,v+s*13,zmax-20,37,5,15)
    if tea or cust:
        # Dense exposed rafter tails along the main front roof eave cornice (1B craft!)
        step_r = 52 if tea else 56
        for u in range(int(left + 32), int(right - 31), step_r):
            m.beam(WOOD, (u, -205, zmax + 22), (u, -278, zmax + 4), 7, 9)
        if cust:
            # Lock B stepped eave fascia & paired outer hanging eave lanterns
            m.box(WOOD, mid, -214, zmax - 12, half*2 - 12, 14, 16)
            for s in (-1, 1):
                lx = mid + s * (half - 180)
                m.box(WOOD, lx, -250, zmax - 18, 4, 4, 44)
                framed_lantern(m, lx, -250, zmax - 52, 24, 32, WOOD, inset_core=True)
    m.box(DRY,mid,(y-200)/2,zmax,half*2,y+200,22,hit=True)
    with m.at(mid,(y-200)/2):
        roof(m,half+67,(y+200)/2+67,zmax+31,peak,hip,47)
    if shrine:
        # Projecting three-tiered bracket fans carry the sanctuary roof.
        for u in (-1120,-795,-474,-223,156):
            post(m,u,-247,0,zmax-5,18)
            bracket(m,u,-237,zmax+10,4)
        m.box(WOOD,mid,-243,zmax-34,half*2+37,34,45,hit=True)
        m.box(STONE,mid,-262,zmax-29,half*2-10,6,8)
        with m.at(0,-y):
            for s in (-1,1):
                m.box(STONE,s*(x+40),48,-40,70,92,72,hit=True)
                m.turned(STONE,s*(x+40),48,32,[(29,0),(20,9),(20,53),(25,60),(6,75)])


def stone_frieze(m,x,y,z,width,height):
    """Hand-cut paired tide scrolls between projecting limestone courses."""
    m.box(STONE,x,y,z,width,22,height,hit=True)
    for level in (z,z+height-7):
        m.box(STONE,x,y-2,level,width+4,28,8)
    count = max(1,round(width/110))
    r = min(width/count*.215,height*.31)
    for i in range(count):
        cx = x+width*((i+.5)/count-.5)
        for hand in (-1,1):
            def curl(k):
                a = PI*(.78+k/10)
                radius = r*(1-k/32)
                return cx+hand*(r+radius*math.cos(a)),y-12,z+height*.5+radius*math.sin(a)
            for k in range(20):
                m.beam(STONE,curl(k),curl(k+1),5,5)


def interior_gate(m, x, pitch, motif):
    """The slider stows to the left in a lined pocket, not a double grille."""
    shrine = m.row['category']=='HarborShrine'
    tea = m.row['category']=='GrandTeahouse'
    cust = m.row['category']=='CustomsHouse'
    if tea or cust:
        # Keep interior gate trim strictly inside catalog X bounds
        x -= 2
    with m.at(0,-200):
        portal(m,87.5,251,pitch-16,True)
        if shrine:
            # Cover the track sleeper up to the flush walking face.
            m.hull(0,0,-32,175,36,32)
        if tea:
            # Grand Teahouse inner portal craft (AtriumReverse):
            # Carved architrave cornice, framed Song lattice transom above Door_02 & wainscot trim
            m.box(DRY, 0, 26, 250, 206, 12, 12)
            m.box(DRY, 0, 26, 342, 206, 12, 12)
            lattice(m, 0, 262, 168, 78, 1, y=24)
            for s in (-1, 1):
                # Fluted pilasters & moulded wainscot dado molding on flanking plaster bays
                m.box(DRY, s*98, 25, 0, 14, 12, pitch-16)
                m.box(DRY, s*184, 29, 0, 162, 10, 22)
                m.box(DRY, s*184, 30, 88, 162, 10, 10)
                m.box(DRY, s*184, 30, 250, 162, 10, 10)
                m.box(DRY, s*184, 30, 344, 162, 10, 12)
                # Bracketed decorative wall-lamp corbels flanking Door_02 (framed with slender corner timber stiles)
                m.box(DRY, s*118, 38, 224, 10, 28, 10)
                m.beam(DRY, (s*118, 26, 198), (s*118, 48, 224), 7, 7)
                framed_lantern(m, s*118, 48, 196, 19, 24, DRY, PAPER)
        if cust:
            # CustomsHouse dual-face Door_02 craft (InspectionCourt + HallReverse):
            # Carved Lock B stepped architrave, Song lattice transom & paired sconces on BOTH faces!
            for side in (-1, 1):
                m.box(DRY, 0, side*26, 250, 210, 10, 12)
                m.box(DRY, 0, side*26, 344, 210, 10, 12)
                m.box(PAPER, 0, side*20.5, 263, 172, 1.6, 80)
                lattice(m, 0, 262, 168, 82, 1, y=side*24)
                for s in (-1, 1):
                    # Fluted jamb pilasters & framed wainscot dado on flanking plaster piers
                    m.box(DRY, s*98, side*26, 0, 14, 12, pitch-16)
                    m.box(DRY, s*184, side*29.5, 0, 162, 9, 24)
                    m.box(DRY, s*184, side*30, 88, 162, 9, 10)
                    m.box(DRY, s*184, side*30, 250, 162, 9, 10)
                    m.box(DRY, s*184, side*30, 344, 162, 9, 12)
                    # Paired open-cage wall sconces flanking Door_02 (strictly clear of pocket |y|<=16)
                    m.box(DRY, s*124, side*38, 226, 10, 28, 9)
                    m.beam(DRY, (s*124, side*26, 200), (s*124, side*48, 226), 7, 7)
                    framed_lantern(m, s*124, side*48, 196, 19, 26, DRY, PAPER, inset_core=True)
            # Centered carved civic inner tablet on the InspectionYard court face (Lock B framed border)
            m.box(DRY, 0, -29.5, 284, 108, 6, 38)
            m.box(DRY, 0, -32.2, 287, 98, 2.5, 32)
            m.box('key', 0, -33.8, 291, 86, 2.0, 24)
        right = 114 if shrine else x
        for s in (-1,1):
            end = right if s>0 else x
            if end<160:
                continue
            # Back the track with solid framed panels. Beyond its travel,
            # high transoms and broad recessed lights open the sight lines.
            for side in (-1,1):
                m.box(LIME,s*184,side*21,-16,162,14,pitch,hit=True)
                for level in (8,92,251):
                    m.box(DRY,s*184,side*25,level,162,16,11)
            m.box(DRY,s*275,0,-18,20,52,pitch+4,hit=True)
            length = end-284
            with m.at(s*(284+length/2),0):
                wall(m,length,pitch-16,max(1,round(length/305)),2,not (tea or cust),sill=108,fanlight=(tea or cust))
            if not cust:
                m.box(motif,s*169,-34,244,96,4,19)
        m.box(DRY,(right-x)/2,0,pitch-16,x+right,51,16,hit=True)


def teahouse_boards(m, x0, x1, y0, y1, z, thick=16):
    """Tight-jointed Grand Teahouse floorboards with 0.4 cm chamfer grooves (zero 3.5 cm leg drops)."""
    w, d = x1 - x0, y1 - y0
    x, y = (x0 + x1) / 2, (y0 + y1) / 2
    n = max(1, round(w / 24))
    # Continuous flush subfloor at z - 0.4 so no furniture leg ever drops > 0.4 cm
    m.box(DRY, x, y, z - thick, w, d, thick - 0.4, hit=False)
    for i in range(n):
        m.box(DRY, x0 + w * (i + 0.5) / n, y, z - 0.4, w / n - 0.16, d, 0.4)
    m.hull(x, y, z - thick, w, d, thick)


def teahouse_post(m, x, y, z, h, radius=14, timber=DRY, shoe=True):
    """Refined Song column with chamfered octagonal stone drum shoe, shaft & bracketed capital."""
    r = radius
    if shoe:
        # Beveled square masonry plinth + octagonal carved drum shoe (LD1)
        m.box(STONE, x, y, z - 2, 3.1 * r, 3.1 * r, 10)
        m.turned(STONE, x, y, z + 8, [
            (1.48 * r, 0), (1.52 * r, 5), (1.42 * r, 11), (1.18 * r, 17), (1.06 * r, 22)
        ], 12)
        shaft_z = z + 28
    else:
        # Upper-story column rests on a moulded timber pedestal collar
        m.box(timber, x, y, z, 2.3 * r, 2.3 * r, 8)
        shaft_z = z + 8
    shaft_h = max(40, h - (shaft_z - z) - 22)
    m.turned(timber, x, y, shaft_z, [
        (r * 1.02, 0), (r * 1.04, 8), (r, shaft_h * 0.45), (r * 0.93, shaft_h)
    ], 16)
    # Moulded timber collar + bearing block capital
    cap_z = z + h - 22
    m.box(timber, x, y, cap_z, 2.4 * r, 2.4 * r, 8)
    m.box(timber, x, y, cap_z + 8, 2.85 * r, 2.85 * r, 14)
    m.hull(x, y, z, r * 2.2, r * 2.2, h)


def teahouse_rail(m, x, y, z, length, timber=DRY, accent=False):
    """Cohesive dark-timber Song balustrade (ART-025-B 3B): mortised pickets, fret frieze, turned finials."""
    depth = 10
    count = max(1, round(length / 155))
    # Main newel / intermediate posts with chamfered lotus finials
    for i in range(count + 1):
        u = x + length * (i / count - 0.5)
        m.box(timber, u, y, z, 11, 11, 106)
        m.box(timber, u, y, z + 106, 13.5, 13.5, 4)
        m.turned(timber, u, y, z + 110, [(5.5, 0), (6.2, 3), (4.8, 7), (2.2, 11)], 8)
    # Moulded sill rail, mid rail, top rail (dark timber, NOT salmon-orange!)
    m.box(timber, x, y, z, length, 9, 9)
    m.box(timber, x, y, z + 14, length, 6.5, 6)
    m.box(timber, x, y, z + 76, length, 6.5, 6)
    m.box(timber, x, y, z + 96, length, 10, 7)
    m.box(timber, x, y, z + 103, length, 12, 3.5)
    # Dense vertical balusters + upper geometric fret frieze
    n = max(2, round(length / 13.5))
    for i in range(n):
        u = x + length * ((i + 0.5) / n - 0.5)
        m.box(timber, u, y, z + 20, 3.6, 4.2, 56)
        if i % 2 == 0:
            m.box(timber, u, y, z + 82, 3.8, 4.2, 14)
        elif accent and i % 4 == 1:
            # Subtle restrained carved medallion mounted on a vertical frieze muntin
            m.box(timber, u, y, z + 82, 3.2, 3.6, 14)
            m.box('diamond', u, y - 2.2, z + 84, 7.5, 2.0, 9.5)
    m.hull(x, y, z, length + 10, depth, 106)


def teahouse_grand_stair(m, run, rise, width=224):
    """Grand Teahouse staircase (ART-025-B 3B): >= 216 cm clear width, <= 18 cm rise,
    housed stringers with UV-aligned grain, chamfered newels, dense dark-timber balusters.
    """
    n = max(21, math.ceil(rise / 17.5))
    d, h = run / n, rise / n
    if width < 216 or d < 24 or h > 18.0:
        raise ValueError(f'GrandTeahouse stair invalid: width={width}, d={d:.2f}, h={h:.2f}')
    half_w = width / 2.0
    # Treads with solid risers & subtle beveled nosing (stair_cap)
    for i in range(n):
        x, z = (i + 0.5) * d, i * h
        # Riser backing + solid step body
        m.box(DRY, x + 0.5, 0, z - 6, d - 1.0, width - 2, h + 2.5)
        stair_cap(m, DRY, i * d - 1.5, d + 1.5, z + h, -half_w, half_w, 4.0, 0.6)
        m.hull(x, 0, z, d, width, h)
    # Recessed boarded soffit under the flight for clean underside from below
    soffit_drop = 15.0
    m.beam(DRY, (6, 0, -soffit_drop), (run - 4, 0, rise - soffit_drop), width - 16, 8)
    # Heavy outer & inner housed stringers (UV grain runs along beam!) + dark-timber balustrades
    # Keep inner handrail faces at +/-(half_w + 4) so clear width = width + 8 >= 224 cm!
    rail_y_off = half_w + 6.0
    for side in (-1, 1):
        sy = side * (half_w + 1.0)
        # Main sloped structural stringer (subdivided UBX hulls so under-stair stays open!)
        segs = 6
        for k in range(segs):
            t0, t1 = k / segs, (k + 1) / segs
            p0 = (run * t0, sy, rise * t0 - 10)
            p1 = (run * t1, sy, rise * t1 - 10)
            m.beam(DRY, p0, p1, 10, 26, hit=True)
        # Moulded outer trim rail along stringer
        ry = side * rail_y_off
        m.beam(DRY, (0, ry, 14), (run, ry, rise + 14), 6.5, 7)
        m.beam(DRY, (0, ry, 76), (run, ry, rise + 76), 6.5, 6)
        # Sculpted dark-timber handrail (m.beam keeps grain along handrail!)
        m.beam(DRY, (-4, ry, 97), (run + 4, ry, rise + 97), 9.5, 8, hit=True)
        m.beam(DRY, (-4, ry, 102.5), (run + 4, ry, rise + 102.5), 11.5, 3.5)
        # Dense mortised balusters (2 per tread!)
        for i in range(n * 2):
            bx = (i + 0.5) * (d * 0.5)
            bz = bx * rise / run
            m.box(DRY, bx, ry, bz + 12, 3.8, 4.4, 84)
        # Heavy chamfered newel posts at foot, mid-span, and head
        for frac in (0.0, 0.5, 1.0):
            nx = run * frac
            nz = rise * frac
            m.box(DRY, nx, ry, nz - 4, 13, 13, 114, hit=True)
            m.box(DRY, nx, ry, nz + 110, 15.5, 15.5, 4.5)
            m.turned(DRY, nx, ry, nz + 114.5, [(6.5, 0), (7.2, 4), (5.5, 9), (2.5, 14)], 8)


def teahouse_atrium_ceiling_and_rim(m, x, y, pitch, void, edge, far):
    """Deep Song timber ceiling coffers/joists at Z=740 and corbelled gallery rim at Z=380."""
    # 1. Moulded gallery rim fascia + exposed corbelled joists along Z=380 atrium opening
    # West gallery edge (y = -62, x in [-void, void])
    m.box(DRY, 0, -63, pitch - 22, 2 * void + 24, 24, 22)
    m.box(DRY, 0, -51, pitch - 14, 2 * void + 16, 6, 6)
    for u in range(-360, 361, 72):
        m.box(DRY, u, -62, pitch - 30, 10, 36, 12)
    # East rear gallery edge (y = edge = 654, x in [-void, void])
    m.box(DRY, 0, edge + 2, pitch - 22, 2 * void + 24, 24, 22)
    for u in range(-360, 361, 72):
        m.box(DRY, u, edge + 2, pitch - 30, 10, 36, 12)
    # North & South gallery side edges (x = +/-void, y in [-62, edge])
    rim_len = edge + 62
    rim_mid = (edge - 62) / 2.0
    for s in (-1, 1):
        m.box(DRY, s * (void + 4), rim_mid, pitch - 24, 24, rim_len + 16, 24)
        m.box(DRY, s * (void - 8), rim_mid, pitch - 14, 6, rim_len, 6)
        # Corbelled cantilever joist tails projecting slightly into atrium rim
        for v in range(-40, int(edge) + 1, 78):
            m.box(DRY, s * (void + 2), v, pitch - 32, 34, 11, 12)
        # House each knee brace in its post and the 16 cm deck above it.
        for v in (-60, 60, 628):
            for dv in (-1, 1):
                if (v == -60 and dv < 0) or (v == 628 and dv > 0):
                    continue
                # The facing braces in the 120 cm bay must stop short of
                # the centerline or their coplanar sides cross in the reveal.
                reach = 54 if v * dv == -60 else 74
                for level, drop in ((pitch, 90), (740, 94)):
                    m.beam(DRY, (s * (void + 19), v + dv * 11, level - drop),
                           (s * (void + 19), v + dv * reach, level - 13), 9.5, 10.5)
    # 2. Exposed double-height ceiling timber girders & transverse joists below Z=740
    # The three inner beams carry the paired LM_Atrium lanterns placed by
    # import_shuangjin_assets.py. Their suspension rims meet the trim at Z=703.
    for v in (-45, 80, 346, 630):
        m.beam(DRY, (-far + 8, v, 715), (far - 8, v, 715), 24, 22)
        m.box(DRY, 0, v, 703, 2 * (far - 12), 18, 6)
    # Transverse girders (E-W at x = -void-12, 0, void+12)
    for u in (-void - 10, -195, 0, 195, void + 10):
        m.beam(DRY, (u, -190, 740 - 22), (u, edge + 20, 740 - 22), 16, 20)
    # Secondary coffer rafters across the double-height ceiling
    for v in range(-140, 680, 68):
        m.beam(DRY, (-void - 10, v, 740 - 12), (void + 10, v, 740 - 12), 10, 12)


def gallery(m, x, y, pitch, hand):
    """U gallery. Visible stair to the rear bridge, inner void facing the stage."""
    kind = m.row['category']
    # Seat each gallery in the perimeter rebates, not 19 cm short of
    # the outer wall. The central bridge stays over the named upper rooms.
    x -= 3
    y -= 3
    start = 38
    end = y-232
    tea = kind=='GrandTeahouse'
    cust = kind=='CustomsHouse'
    stair = 602 if tea else x-158
    void = {'BlackMarketDen':255,'GrandTeahouse':396,'MartialHall':525,
            'CanalWarehouse':295,'PortGuildhall':318,'CustomsHouse':220}[kind]
    # Rear access is above the bridge for the den and the customs offices;
    # the warehouse loft and council dais also cross the central line.
    edge = {'BlackMarketDen':38,'GrandTeahouse':654,'MartialHall':28,
            'CanalWarehouse':-22,'PortGuildhall':-14,'CustomsHouse':-25}[kind]
    far = stair-134 if tea else stair-125
    deck = teahouse_boards if (tea or cust) else boards
    if tea:
        deck(m,-x,-void,-198,start,pitch)
        deck(m,void,x,-198,start,pitch)
        deck(m,-void,void,-198,-62,pitch)
    else:
        deck(m,-x,x,-198,start,pitch)
    deck(m,-x,x,end,y,pitch)
    for s in (-1,1):
        a,b = sorted((s*void, s*(far if s==hand else x)))
        well = (kind=='CanalWarehouse' and s>0) or (kind=='CustomsHouse' and s<0)
        if well:
            # Open the hauling and weighing wells to the timber trusses.
            gap = 702 if kind=='CanalWarehouse' else 731
            stop = end-90
            deck(m,a,b,stop,end,pitch)
            lo,hi = sorted((s*gap,s*x))
            deck(m,lo,hi,start,stop,pitch)
            for side in (void-6,gap+6):
                with m.at(s*side,(start+stop)/2,pitch,PI/2):
                    if cust:
                        teahouse_rail(m,0,0,0,stop-start,DRY,accent=True)
                    else:
                        rail(m,0,0,0,stop-start)
            for v in (start-6,stop+6):
                if cust:
                    teahouse_rail(m,s*(gap+void)/2,v,pitch,gap-void,DRY,accent=True)
                else:
                    rail(m,s*(gap+void)/2,v,pitch,gap-void)
        else:
            deck(m,a,b,start,end,pitch)
        if edge>start:
            lip = -62 if tea else start
            with m.at(s*(void+6),(edge+lip)/2,pitch,PI/2):
                if tea:
                    teahouse_rail(m,0,0,0,edge-lip,DRY,accent=True)
                else:
                    rail(m,0,0,0,edge-lip,1)
            if not tea:
                m.box(DRY,s*(void+5),(edge+lip)/2,pitch-36,18,edge-lip,21)
        if tea:
            # Keep mid-span (y=320) 100% open between ClothStage and Grand Staircase (ART-025-B 3B!)
            for v in (-60, 60, 628):
                teahouse_post(m, s*(void+19), v, 0, pitch-16, 14, DRY, shoe=True)
                bracket(m, s*(void+19), v, pitch-15, 2)
                teahouse_post(m, s*(void+19), v, pitch, 740-pitch-16, 13, DRY, shoe=False)
                bracket(m, s*(void+19), v, 740-18, 2)
        elif cust:
            # Refined octagonal stone-shoe civic hall columns carrying upper gallery & trusses
            for v in (start+22, end-22):
                teahouse_post(m, s*(void+19), v, 0, pitch-16, 14, DRY, shoe=True)
                bracket(m, s*(void+19), v, pitch-15, 2)
            # Upper-floor columns framing the WeighingScales double-height open well & RecordsArchive
            if s < 0:
                for v in (start+22, end-112):
                    for ux in (-void+6, -745):
                        teahouse_post(m, ux, v, pitch, 740-pitch-22, 12, DRY, shoe=False)
                        bracket(m, ux, v, 740-24, 2)
            else:
                for v in (start+22, end-22):
                    teahouse_post(m, s*(void+19), v, pitch, 740-pitch-22, 12, DRY, shoe=False)
                    bracket(m, s*(void+19), v, 740-24, 2)
        else:
            for v in (start+22,end-22):
                post(m,s*(void+19),v,0,pitch-16,12,DRY)
                if pitch>360:
                    bracket(m,s*(void+19),v,pitch-15,1)
    if edge>start:
        if tea:
            teahouse_rail(m,0,-68,pitch,2*void,DRY,accent=True)
            teahouse_rail(m,0,edge+6,pitch,2*void,DRY,accent=True)
        else:
            rail(m,0,start-6,pitch,2*void,1)
            rail(m,0,edge+6,pitch,2*void,1)
    deck(m,-void,void,max(start,edge),end,pitch)
    if tea:
        with m.at(hand*stair,start,0,PI/2):
            teahouse_grand_stair(m,end-start,pitch,224)
        with m.at(hand*(far-8),(start+end)/2,pitch,PI/2):
            teahouse_rail(m,0,0,0,end-start,DRY)
        # The second ascent is opposite the first; keep the atrium open to 7.2 m.
        with m.at(-stair,start,pitch,PI/2):
            teahouse_grand_stair(m,end-start,740-pitch,224)
        deck(m,stair+134,x,start,end,pitch)
        deck(m,-x,x,-198,start,740)
        deck(m,-x,x,end,y,740)
        deck(m,-far,x,start,end,740)
        deck(m,-x,-stair-134,start,end,740)
        for u in (-far+8,-stair-140):
            with m.at(u,(start+end)/2,740,PI/2):
                teahouse_rail(m,0,0,0,end-start,DRY)
        for u in (-874,874):
            with m.at(u,372,740,PI/2):
                wall(m,580,340,3,1,True)
        teahouse_atrium_ceiling_and_rim(m, x, y, pitch, void, edge, far)
        with m.at(stair+140,(start+end)/2,pitch,PI/2):
            teahouse_rail(m,0,0,0,end-start,DRY)
    elif cust:
        with m.at(hand*stair,start,0,PI/2):
            teahouse_grand_stair(m,end-start,pitch,220)
        with m.at(hand*(far-8),(start+end)/2,pitch,PI/2):
            teahouse_rail(m,0,0,0,end-start,DRY)
        customs_ceiling_and_trusses(m, x, y, pitch, void, start, end, far)
    else:
        with m.at(hand*stair,start,0,PI/2):
            flight(m,end-start,pitch,220)
        with m.at(hand*(far-8),(start+end)/2,pitch,PI/2):
            rail(m,0,0,0,end-start)


def customs_ceiling_and_trusses(m, x, y, pitch, void, start, end, far):
    """Exposed Song coffered ceilings (Z=380 & Z=740) and double-height weighing-well trusses.

    Strictly staggered Z layers (zero coplanar overlaps) and >= 325 cm headroom everywhere.
    """
    gap, stop = 731, end - 90  # WeighingScales open well: x in [-731,-220], y in [38, 615]
    # 1. Ground-floor DeclarationCounters ceiling coffers (Z=346..364.5 seated into Z=380 deck & walls)
    # Primary transverse girders across front hall (y = -132, -46, 38) and rear hall (y = 635, 785)
    for v in (-132, -46, 38):
        m.beam(DRY, (-x + 4, v, pitch - 24.5), (x - 4, v, pitch - 24.5), 18, 18)
    for v in (635, 785):
        m.beam(DRY, (-x + 4, v, pitch - 24.5), (far - 10, v, pitch - 24.5), 18, 18)
    # Transverse girders across center & east-of-well DeclarationCounters (x = -215..far-10)
    for v in (235, 435):
        m.beam(DRY, (-void + 6, v, pitch - 24.5), (far - 10, v, pitch - 24.5), 18, 18)
    # Longitudinal floor joists mortised into transverse girders and seated into Z=364 deck underside
    for u in (-640, -420, -200, 0, 200, 420, 640):
        for y0, y1 in ((-192, -140), (-124, -54), (-38, 30)):
            m.beam(DRY, (u, y0, pitch - 20.5), (u, y1, pitch - 20.5), 11, 10)
    for u in (-120, 40, 220, 420, 620):
        for y0, y1 in ((46, 227), (243, 427), (443, 627), (643, 777), (793, 924)):
            m.beam(DRY, (u, y0, pitch - 20.5), (u, y1, pitch - 20.5), 11, 10)
    # Moulded rim fascia & corbelled joist tails framing the WeighingScales open well (Z=380 opening)
    well_cx, well_cy = -(gap + void) / 2, (start + stop) / 2
    well_w, well_d = gap - void, stop - start
    for v in (start - 4, stop + 4):
        m.box(DRY, well_cx, v, pitch - 24, well_w + 24, 22, 22)
    for u in (-void + 4, -gap - 4):
        m.box(DRY, u, well_cy, pitch - 24, 22, well_d + 24, 22)
        for v in range(int(start + 36), int(stop - 20), 76):
            m.box(DRY, u, v, pitch - 32, 32, 10, 10)

    # 2. Upper-floor RecordsArchive & Double-Height Weighing Well roof framing (Z=708..738 <= 740)
    # Heavy tie-beams spanning the hall and seating into both exterior walls (headroom = 328 cm >= 320 cm!)
    for v in (-60, 140, 348, 560, 760):
        m.beam(DRY, (-x + 4, v, 718), (x - 4, v, 718), 20, 20)
    # Longitudinal purlins mortised into tie-beams (z = 725..737 overlapping tie-beam top 728, zero coplanar!)
    for u in (-880, -640, -465, -260, -40, 200, 440, 680, 920):
        for y0, y1 in ((-192, -68), (-52, 132), (148, 340), (356, 552), (568, 752), (768, 926)):
            m.beam(DRY, (u, y0, 731), (u, y1, 731), 11, 12)
    # Diagonal Song knee braces inside the double-height WeighingScales well framing the upper truss span
    for v in (140, 348, 560):
        m.beam(DRY, (-gap - 12, v, 650), (-gap + 68, v, 714), 10, 12)
        m.beam(DRY, (-void + 12, v, 650), (-void - 68, v, 714), 10, 12)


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


def drape(m,x,y,z,width,height,folds,hand=0):
    """Backed indigo silk. The side drops gather into a bronze knot."""
    def point(i,t):
        u = i/(folds*6)
        gather = max(0,1-abs(t-.34)/(.66 if t>.34 else .34)) if hand else 0
        xx = x+width*((u-.5)*(1-.62*gather)+hand*.22*gather)
        wave = math.cos(u*folds*2*PI)
        return xx,y+wave*(7-4*gather),z+t*height+(1-t)*(2+wave*2)
    for i in range(folds*6):
        for a,b in ((0,.34),(.34,1)):
            edge = [point(j,t) for t in (a,b) for j in (i,i+1)]
            pts = [(u,v+d,w) for j in (0,2) for k,d in ((j,-1),(j+1,-1),(j+1,1),(j,1))
                   for u,v,w in [edge[k]]]
            m.solid(CLOTH,pts)
            if a==0:
                m.beam('vine',edge[0],edge[1],3,6)


def teahouse_stage_fret_rail(m, x, y, z, length):
    """Low carved Song geometric fretwork waist-railing for ClothStage (ART-025-B 3B)."""
    h_rail = 54
    # Moulded base plinth + dark timber bottom/top rails
    m.box(DRY, x, y, z, length + 8, 12, 8)
    m.box(DRY, x, y, z + 10, length, 7, 5)
    m.box(DRY, x, y, z + h_rail - 5, length + 6, 11, 6, hit=True)
    m.box(DRY, x, y, z + h_rail + 1, length + 10, 13, 3.5)
    # Corner & intermediate chamfered posts with lotus finials
    n_bays = max(1, round(length / 56))
    for i in range(n_bays + 1):
        u = x + length * (i / n_bays - 0.5)
        m.box(DRY, u, y, z, 9.5, 9.5, h_rail + 5)
        m.turned(DRY, u, y, z + h_rail + 5, [(4.8, 0), (5.2, 2.5), (3.8, 5.5), (1.8, 8.5)], 8)
    # Geometric ice-ray / key-fret inner muntins per bay (half-lap depths 4.8 vs 3.4 cm: zero coplanar z-fighting!)
    bay_w = length / n_bays
    for i in range(n_bays):
        cx = x + length * ((i + 0.5) / n_bays - 0.5)
        iw = bay_w - 14
        # Inner rectangular key-fret frame + cross bars
        m.box(DRY, cx, y, z + 21, iw, 3.4, 3.6)
        m.box(DRY, cx, y, z + 41, iw, 3.4, 3.6)
        for s in (-1, 1):
            m.box(DRY, cx + s * (iw * 0.32), y, z + 14, 3.6, 4.8, 36)
        m.box(DRY, cx, y, z + 21, 3.6, 4.8, 24)
        m.box(DRY, cx, y, z + 31, iw * 0.64, 3.4, 3.6)


def stage(m):
    """Handcrafted Song performance stage (ART-025-B 3B): indigo-backed carved fretwork valance,
    coffered canopy roof, continuous geometric waist-railings, parted indigo silk wings & clean rear vista.
    """
    # Three inset platform courses. The stairs meet the front of the upper course.
    deck_depth = 326
    for i in range(3):
        m.box(DRY, 0, 437, 13 * i, 594 - 16 * i, deck_depth + 22 * (2 - i), 13, hit=True)
    deck_front = 437 - deck_depth / 2
    for j in range(3):
        top_z = (j + 1) * 13
        front = 171 + j * 30
        depth = 30 if j < 2 else deck_front - front
        m.box(DRY, 0, front + depth / 2, 0, 240, depth, top_z - 3.5)
        with m.at(0, front, 0, PI / 2):
            stair_cap(m, DRY, 0, depth, top_z, -120, 120, 3.5, 0.5)
        # Include the dressed cap in the walking surface.
        m.hull(0, front + depth / 2, 0, 240, depth, top_z)

    # 2. Continuous carved fretwork waist-railings on front wings & side flanks (ZERO crude stubs!)
    for sign in (-1, 1):
        # Front left & right waist-railings flanking the 240 cm central stairs
        teahouse_stage_fret_rail(m, sign * 204, 276, 39, 152)
        # Side waist-railings running from front corner back to rear rail
        with m.at(sign * 276, 433, 39, PI / 2):
            teahouse_stage_fret_rail(m, 0, 0, 0, 306)

    # 3. Sturdy proscenium columns (octagonal stone shoes, subtle cinnabar inlay, 3-tier dougong)
    for sign in (-1, 1):
        teahouse_post(m, sign * 260, 314, 39, 443, 15, DRY, shoe=True)
        bracket(m, sign * 260, 314, 468, 3)
        # Parted deep-indigo silk wing curtains gathered cleanly to the outer posts (zero sightline block!)
        drape(m, sign * 212, 346, 39, 76, 424, 7, sign)
        m.box('vine', sign * 228, 344, 176, 36, 22, 14)
        m.hull(sign * 212, 346, 39, 76, 18, 424)
        # Subtle restrained cinnabar lacquer inlay strip on outer front face
        m.box('lacquer', sign * 260, 298, 92, 6, 3.5, 290)
        # Side canopy tie-beams back to rear stage posts
        m.beam(DRY, (sign * 260, 314, 462), (sign * 260, 594, 462), 18, 22)
        # Carved cloud-spandrel corner braces inside proscenium arch
        m.beam(DRY, (sign * 246, 314, 386), (sign * 190, 314, 426), 10, 12)

    # 4. Indigo-backed carved Song fretwork valance frieze & pleated indigo drape (replaces blocky cubbyholes!)
    # Lower & upper stepped moulded architraves
    m.box(DRY, 0, 314, 412, 560, 28, 12, hit=True)
    m.box(DRY, 0, 314, 468, 608, 48, 18, hit=True)
    m.box(DRY, 0, 308, 484, 624, 58, 9)
    # Deep indigo brocade backing panel behind the delicate fretwork valance
    m.box(CLOTH, 0, 319, 422, 524, 5, 48)
    # Delicate 5-bay Song key-fret lattice valance frieze in front of indigo silk (half-lap depths: zero z-fighting!)
    for i in range(-2, 3):
        bx = i * 102
        m.box(DRY, bx - 51, 310, 422, 9, 14, 48)
        # Horizontal rails (depth 3.6) vs vertical muntins (depth 5.4)
        m.box(DRY, bx, 309, 434, 94, 3.6, 4.2)
        m.box(DRY, bx, 309, 456, 94, 3.6, 4.2)
        for u_off in (-30, 0, 30):
            m.box(DRY, bx + u_off, 309, 422, 4.2, 5.4, 48)
        m.box(DRY, bx, 309, 445, 62, 3.6, 4.2)
    m.box(DRY, 255, 310, 422, 9, 14, 48)
    # Pleated scalloped indigo silk valance drape + braided bronze-gold hem
    drape(m, 0, 326, 366, 540, 62, 30)
    m.box('vine', 0, 314, 416, 546, 6, 8)

    # 5. Coffered & framed stage canopy roof (clean handcrafted joinery, zero coplanar overlaps!)
    m.box(DRY, 0, 594, 468, 564, 34, 18)
    m.box(DRY, 0, 598, 484, 584, 44, 9)
    for sign in (-1, 1):
        # Side fascia & cornice stop strictly between front (y=337) & rear (y=576) cornices -> ZERO coplanar overlap!
        m.box(DRY, sign * 268, 456.5, 470, 32, 236, 16)
        m.box(DRY, sign * 274, 456.5, 484, 42, 238, 9)
    # Recessed timber coffer beams + dark-timber deck + decorative stepped ridge frame on top (seen from UpperGallery!)
    # Stagger Z between primary longitudinal girders (z=465..481) and segmented transverse joists (z=468..482)
    # so ZERO faces are coplanar anywhere on the canopy ceiling!
    for u in (-160, 0, 160):
        m.beam(DRY, (u, 337, 473), (u, 578, 473), 14, 16)
    for v in (392, 456, 520):
        for x0, x1 in ((-252, -166.5), (-153.5, -6.5), (6.5, 153.5), (166.5, 252)):
            m.beam(DRY, (x0, v, 475), (x1, v, 475), 12, 14)
    m.box(DRY, 0, 456.5, 480, 512, 238, 5)
    # Subtle stepped central timber crown cap & cross-ribs on top of the canopy deck (zero coplanar overlaps)
    m.box(DRY, 0, 456.5, 484.5, 440, 180, 6.5)
    m.box(DRY, 0, 456.5, 490.5, 360, 112, 5.5)
    for u in (-165, -55, 55, 165):
        m.box(DRY, u, 456.5, 484.2, 8, 226, 8.3)

    # 6. Rear stage balustrade & clean dark-timber screen frames (zero salmon rail, zero stretched UV!)
    teahouse_rail(m, 0, 590, 39, 520, DRY, accent=True)
    for i in (-1, 1):
        teahouse_post(m, i * 252, 590, 39, 430, 12, DRY, shoe=False)
        m.box(DRY, i * 124, 590, 39, 12, 14, 430, hit=True)
        # Delicate framed lattice wing screens flanking central rear vista
        lattice(m, i * 188, 142, 114, 294, 1, 594)
        # Clean parted rear indigo accent drapes behind the side lattice wings
        drape(m, i * 188, 574, 44, 94, 410, 5, i)


def customs(m):
    """Bespoke Song Maritime Customs interior joinery across all 4 halls (ART-025 Lock B):
    1) DeclarationCounters twin stepped-brocade desks, seal risers, lecterns, abacus & hall lanterns
    2) WeighingScales double-height stone-shoed gantry, calibrated bronze balance, weight rack & cargo bay
    3) RecordsArchive multi-bay civic archive presses with drawers, scrolls, indigo folios & gallery lanterns
    4) InspectionYard veranda work lanterns & flanking covered cargo staging skids
    """
    # 1. Twin Lock B Stepped-brocade Declaration Counters (PT-17 hero focal)
    for sign in (-1, 1):
        cx = sign * 323
        # Stepped dark-timber kick plinth, recessed carcass, stepped cornice & overhanging counter top
        m.box(DRY, cx, -59, 0, 272, 65, 11)
        m.box(DRY, cx, -59, 11, 260, 56, 82, hit=True)
        m.box(DRY, cx, -59, 93, 274, 66, 5)
        m.box(DRY, cx, -59, 98, 282, 72, 8, hit=True)
        # Framed 3-bay recessed dado panelling on BOTH visitor (-Y) and clerk (+Y) faces (zero coplanar!)
        for face in (-1, 1):
            fy = -59 + face * 29.5
            for s_idx in range(4):
                ux = cx + (s_idx - 1.5) * 82
                m.box(DRY, ux, fy, 11, 10, 4.5, 82)
            for b_idx in (-1, 0, 1):
                bx = cx + b_idx * 82
                # Framed upper & lower rail mouldings + recessed dark-lacquer panel + carved wave/key emblem
                m.box(DRY, bx, fy, 13, 70, 3.2, 7)
                m.box(DRY, bx, fy, 70, 70, 3.2, 6)
                m.box('key', bx, -59 + face * 29.0, 77, 68, 2.8, 13)
                m.box(DRY, bx, -59 + face * 28.4, 22, 62, 1.8, 46)
                m.box('lacquer', bx, -59 + face * 29.8, 38, 22, 1.6, 14)
        # Stepped civic counter-top fittings: seal-box riser, slanted ledger lectern, abacus & bronze inkwell
        # a) Official wax-seal & stamp riser (inner aisle end)
        m.box(DRY, cx - sign * 88, -56, 106, 52, 36, 9)
        m.box('lacquer', cx - sign * 88, -56, 115, 38, 26, 12)
        m.turned('stock', cx - sign * 88, -56, 127, [(7, 0), (8, 3), (5, 7), (4, 14), (6, 17)], 12)
        # b) Slanted manifest lectern with open bound tariff folio, binding cord & vermilion seal (clear of riser!)
        m.box(DRY, cx, -57, 106, 64, 44, 6)
        m.box(DRY, cx, -40, 112, 64, 10, 5)
        m.box(PAPER, cx - 15, -62, 112, 26, 30, 2.5)
        m.box(PAPER, cx + 15, -62, 112, 26, 30, 3.2)
        m.box(CLOTH, cx, -62, 112, 5, 31, 3.6)
        m.turned('lacquer', cx + 16, -72, 115.2, [(4.2, 0), (4.2, 2.2)], 10)
        # c) Carved Song wooden abacus tray + turned bronze inkwell & brush cylinder (outer end)
        m.box(DRY, cx + sign * 64, -64, 106, 38, 20, 4.5)
        for bead in range(-2, 3):
            m.box(BAMBOO, cx + sign * 64 + bead * 6.5, -64, 107.5, 2.6, 16, 2.4)
        m.turned('stock', cx + sign * 112, -52, 106, [(10, 0), (13, 8), (11, 13), (8, 13)], 16)
        m.box(PAPER, cx + sign * 108, -77, 106, 28, 20, 4)
        # d) Paired ceiling-suspended framed hall lanterns over the DeclarationCounters aisle (290 cm headroom!)
        m.box(DRY, sign * 220, 38, 326, 4, 4, 35)
        framed_lantern(m, sign * 220, 38, 294, 22, 32, DRY, PAPER, inset_core=True)
    # Framed Maritime Customs Tariff & Port Regulations tablets seated flush into solid
    # west plaster bay (wy=138) and solid east plaster bay (wy=605, zero window overlap!)
    for side, wy in ((-1, 138), (1, 605)):
        wx = side * 1083.5
        m.box(DRY, wx, wy, 140, 8, 104, 112)
        m.box(DRY, wx - side * 4, wy, 248, 12, 114, 8)
        m.box(DRY, wx - side * 4, wy, 136, 12, 114, 8)
        m.box(PAPER, wx - side * 4.5, wy, 152, 2.5, 86, 86)
        m.box('key', wx - side * 5.2, wy, 232, 2.2, 90, 12)
        # Formal Song vertical tariff-column rules & cinnabar official seal chop
        for dy_r in (-22, 0, 22):
            m.box(DRY, wx - side * 5.8, wy + dy_r, 156, 1.4, 2.2, 72)
        m.box('lacquer', wx - side * 6.0, wy - 32, 160, 1.8, 10, 10)

    # 2. Double-Height WeighingScales Monumental Balance Gantry & Cargo Bay
    with m.at(-465, 348):
        for s in (-1, 1):
            # Octagonal stone-drum-shoed civic gantry columns + 3-tier dougong + mortised diagonal knee braces
            teahouse_post(m, s * 172, 0, 0, 330, 14, DRY, shoe=True)
            bracket(m, s * 172, 0, 324, 3)
            m.beam(DRY, (s * 166, 0, 264), (s * 104, 0, 324), 9, 10)
        # Stepped Lock B gantry crossbeam with double-sided wave-scroll frieze & bronze yoke collar
        m.box(DRY, 0, 0, 320, 416, 32, 20, hit=True)
        m.box(DRY, 0, 0, 340, 434, 40, 8)
        for face in (-1, 1):
            m.box('wave', 0, face * 17.5, 322, 296, 3.2, 16)
        # Central forged bronze suspension yoke & sculpted fulcrum boss
        m.box('stock', 0, 0, 308, 26, 38, 16)
        m.box('stock', 0, 0, 217, 11, 15, 94)
        m.turned('lotus', 0, 0, 217, [(18, 0), (16, 13), (11, 18)], 20, True)
        # Heavy calibrated bronze balance beam with graduation collars & forged end hooks
        m.beam('stock', (-144, 0, 209), (144, 0, 225), 11, 14, hit=True)
        for notch in (-96, -48, 48, 96):
            nz = 217 + notch * (16 / 288)
            m.box('lotus', notch, 0, nz - 9, 5, 16, 18)
        for s in (-1, 1):
            z = 100 + s * 8
            # Forged bronze end ring + double-rimmed weighing pan + sturdy 3-way braided iron stays
            m.turned('stock', s * 117, 0, z + 114, [(8, 0), (8, 8), (5, 12)], 12)
            m.turned('stock', s * 117, 0, z, [(22, 0), (38, 12), (40, 17), (36, 17)], 16)
            for j in range(3):
                a = j * 2 * PI / 3
                m.beam('stock', (s * 117 + 36 * math.cos(a), 36 * math.sin(a), z + 15),
                       (s * 117, 0, z + 118), 3.0, 3.0)
            m.hull(s * 117, 0, z, 78, 78, 118)
            if s < 0:
                # West pan: 3 graduated turned bronze standard weights
                for j in range(3):
                    m.turned('stock', s * 117 + (j - 1) * 16, (j - 1) * 6, z + 17,
                             [(8.5 - j * 1.2, 0), (8.5 - j * 1.2, 11 + j * 4), (5.5 - j * 0.8, 16 + j * 4)], 12)
            else:
                # East pan: tied bonded tea-and-silk cargo parcel with vermilion customs seal
                m.box(BAMBOO, s * 117, 0, z + 17, 42, 36, 28)
                m.box(CLOTH, s * 117, 0, z + 17, 44, 10, 29)
                m.box(PAPER, s * 117, -19, z + 26, 14, 2, 12)
                m.turned('lacquer', s * 117, -20.5, z + 31, [(3.5, 0), (3.5, 2)], 10)
        # Dedicated low timber graduated bronze standard-weight rack beside west gantry column
        with m.at(-238, 48, 0):
            for rx in (-34, 34):
                m.box(DRY, rx, 0, 0, 8, 34, 54, hit=True)
            m.box(DRY, 0, 0, 14, 74, 32, 6)
            m.box(DRY, 0, 0, 44, 78, 34, 7, hit=True)
            for j in range(5):
                wx = (j - 2) * 14
                r_w = 5.6 - j * 0.45
                h_w = 18 - j * 2.0
                m.turned('stock', wx, 0, 51, [(r_w, 0), (r_w, h_w), (r_w * 0.65, h_w + 4)], 10)
            for j in range(3):
                m.turned('stock', (j - 1) * 20, 0, 20, [(7.5, 0), (7.5, 16), (5.0, 21)], 10)
    # Stacked stamped bonded tea/silk cargo bays along the rear south-west wall (strictly clear of furniture)
    freight(m, -740, 820, 0, 2)
    freight(m, -440, 820, 0, 2)
    # Two stately double-height pendant lanterns hanging from the Z=718 upper roof tie-beams over WeighingScales
    for vy in (140, 560):
        m.box(DRY, -465, vy, 600, 4.5, 4.5, 112)
        framed_lantern(m, -465, vy, 564, 28, 36, DRY, PAPER, inset_core=True)

    # 3. RecordsArchive Floor 1 Multi-Bay Song Civic Archive Presses & Gallery Wall Sconces
    for idx, x in enumerate((114, 357, 600)):
        # Moulded kick plinth, solid carcass, side/center stiles & stepped Lock B crown cornice
        m.box(DRY, x, 536, 380, 236, 62, 14, hit=True)
        m.box(DRY, x, 554, 394, 230, 26, 224, hit=True)
        for sx in (-111, 0, 111):
            m.box(DRY, x + sx, 526, 394, 10, 46, 224)
        m.box(DRY, x, 534, 618, 244, 68, 10, hit=True)
        m.box(DRY, x, 530, 628, 252, 74, 6)
        for tier, z in enumerate((394, 446, 498, 550)):
            m.box(DRY, x, 526, z, 228, 42, 7, hit=True)
            if tier == 0:
                # Bottom tier: twin recessed brass-pull ledger drawers seated flush on z+7=401
                for side in (-1, 1):
                    m.box(DRY, x + side * 55, 514, z + 7, 98, 22, 38)
                    m.box('stock', x + side * 55, 502.5, z + 24, 18, 3, 6)
            elif tier == 1:
                # Second tier: stacked cream-paper manifest folios bound with indigo brocade wraps
                for side in (-1, 1):
                    bx = x + side * 55
                    for k in range(3):
                        m.box(PAPER, bx - 22 + k * 22, 522, z + 7, 19, 32, 24 + (k + idx) % 3 * 5)
                        m.box(CLOTH, bx - 22 + k * 22, 506, z + 15, 20, 2.5, 8)
            elif tier == 2:
                # Third tier: horizontal turned bamboo scroll tubes seated inside y=[507,539] on z=505
                for side in (-1, 1):
                    bx = x + side * 55
                    for r_row in range(2):
                        rz = z + 12.2 + r_row * 10.8
                        for col in range(4):
                            m.turned(BAMBOO, bx - 30 + col * 20, 539, rz,
                                     [(5.5, 0), (5.5, 32)], 10, True)
                            m.turned('stock', bx - 30 + col * 20, 508.5, rz,
                                     [(6.0, 0), (6.0, 2.5)], 10, True)
            else:
                # Top tier: 2 left-bay + 2 right-bay lacquer/indigo/bamboo treaty boxes (strictly clear of sx=0 stile!)
                for b_idx, (side, sub) in enumerate(((-1, -1), (-1, 1), (1, -1), (1, 1))):
                    u = x + side * 55 + sub * 24
                    h_b = 26 + ((b_idx + idx) % 3) * 8
                    dy_b = -3 if (b_idx + idx) % 2 else 2
                    mat_b = 'lacquer' if (b_idx + idx) % 3 == 0 else (CLOTH if (b_idx + idx) % 3 == 1 else BAMBOO)
                    m.box(mat_b, u, 522 + dy_b, z + 7, 36, 30, h_b)
                    m.box(PAPER, u, 506 + dy_b, z + 14, 10, 2, 14)
    # Solid pier pilasters & gallery wall sconces bridging the bays between the 3 archive presses
    for gx in (236, 478):
        m.box(DRY, gx, 526, 380, 24, 46, 248)
        m.box(DRY, gx, 502, 574, 9, 32, 8)
        framed_lantern(m, gx, 490, 542, 19, 28, DRY, PAPER, inset_core=True)

    # 4. InspectionYard Courtyard Work Lanterns & Flanking Covered Cargo Skids
    for sign in (-1, 1):
        # Suspended framed work lanterns under the south veranda soffit (headroom 292 cm!)
        m.box(DRY, sign * 374, -286, 326, 4, 4, 38)
        framed_lantern(m, sign * 374, -286, 294, 22, 32, DRY, PAPER, inset_core=True)
        # Low timber cargo skids & stacked tea bales flanking the court flanks (strictly clear of walkway & furniture!)
        with m.at(sign * 780, -560, 0):
            for sx in (-66, 0, 66):
                m.box(DRY, sx, 0, 0, 12, 88, 10, hit=True)
            m.box(DRY, 0, 0, 10, 156, 92, 6, hit=True)
            m.box(BAMBOO, -36, -6, 16, 62, 64, 52)
            m.box(BAMBOO, 36, 4, 16, 62, 64, 46)
            m.box(CLOTH, -36, -6, 68.5, 56, 58, 22)
            for ux in (-56, -16):
                m.box(DRY, ux, -6, 15.6, 4, 65.2, 52.9)
            for ux in (16, 56):
                m.box(DRY, ux, 4, 15.6, 4, 65.2, 46.9)
            m.box(PAPER, -36, -39, 36, 14, 2, 20)
            m.box(PAPER, 36, -29, 34, 14, 2, 20)
            m.hull(0, 0, 0, 156, 92, 91)


def freight(m, x, y, z, layers):
    """Stacked bamboo bales with binding hoops and tied docket slips."""
    for k in range(layers):
        for j in range(3-k):
            with m.at(x+(j-1+k*.5)*71,y,z+58*k):
                m.box(BAMBOO,0,0,0,67,68,58)
                for u in (-22,22):
                    m.box(DRY,u,0,0.4,4,71,57.2)
                m.box(PAPER,0,-35,27,15,2,23)
                m.box('scarf',0,-36,43,17,2,4)
    m.hull(x,y,z,211,71,layers*58)


def warehouse(m):
    for x in (-477,-223,321,577,833):
        freight(m,x,788,400,2+(x%3==0))
        for u in (-96,96):
            post(m,x+u,633,0,384,10,DRY)
        for z in (43,162,281):
            m.box(DRY,x,633,z,206,112,10,hit=True)
            m.box(BAMBOO,x,575,z,133,7,15)
            for j in (-1,1):
                m.box(BAMBOO,x+j*44,631,z+10,78,93,63)
                for offset in (-24,24):
                    m.box(DRY,x+j*44+offset,631,z+10,5,97,65)
    # Truss feet bear on the two edges of the open loading well.
    for v in (112,489):
        m.box(DRY,0,v,721,2156,29,38,hit=True)
        for u in (267,744):
            post(m,u,v,400,327,16,DRY)
            m.beam(DRY,(u,v,567),(u+(155 if u<500 else -155),v,730),20,21)
    with m.at(520,260):
        m.box(DRY,0,39,686,39,435,38,hit=True)
        for x in (-23,23):
            m.box('stock',x,0,565,8,21,126)
        m.turned('stock',0,0,577,[(44,-16),(45,-12),(39,0),(45,12),(44,16)],28,True)
        m.turned(DRY,0,-16,577,[(31,0),(30,6)],28,True)
        m.turned('stock',0,-22,577,[(12,0),(10,7)],20,True)
        for x in (-39,39):
            m.box(BAMBOO,x,0,119,5,5,458)
        m.box(DRY,0,0,107,145,103,12,hit=True)
        m.box(BAMBOO,0,0,119,73,81,81,hit=True)
        for side in (-1,1):
            m.box(DRY,side*22,0,119,6,85,85)
            m.beam(BAMBOO,(side*65,-40,117),(side*39,0,254),4,4)
            m.beam(BAMBOO,(side*65,40,117),(side*39,0,254),4,4)
        m.box(PAPER,0,-42,137,21,3,32)
        m.hull(0,0,119,83,8,470)


def alcoves(m):
    # Raised tally frame and ledger sit on the east counter, off the axis.
    m.box(PAPER,414,212,87,53,34,3)
    for x in (475,526):
        m.box(DRY,x,212,87,4,39,5)
    for v in (194,213,230):
        m.box(DRY,500,v,87,52,3,5)
    for i in range(8):
        u = 480+6*i
        m.box('stock',u,212,89,1,36,1)
        for j in range(5):
            m.box(BAMBOO,u,197+5*j+(j>=3)*7,87,4,3,4)
    for x in (-669,-403,-137):
        for s in (-1,1):
            post(m,x+s*117,476,0,324,10,DRY)
        for i in range(15):
            a, b = PI*i/15, PI*(i+1)/15
            def point(t):
                return x+117*math.cos(t),476,191+109*math.sin(t)
            m.beam(STONE,point(a),point(b),43,21,hit=True)
        freight(m,x,603,0,3)
    # A pierced return shields the private desk from the freight walk,
    # leaving the entire lower chamber open on arrival.
    with m.at(596,242,340,PI/2):
        wall(m,379,340,2,1,True)
    with m.at(403,433,340):
        wall(m,403,340,2,2,True)
    for s in (-1,1):
        m.box(DRY,s*455,235,0,156,83,78,hit=True)
        m.box(DRY,s*455,235,78,172,96,9)
        for j in (-1,0,1):
            m.box('key',s*455+j*49,192,12,44,6,50)
            m.box(BAMBOO,s*455+j*48,236,87,41,47,11+7*(j%2))
            for k in range(3):
                m.turned('stock',s*455+j*48+(k-1)*11,229,98+7*(j%2),
                         [(4,0),(5,6),(3,9),(3,14)],9)
            m.box('lacquer',s*455+j*48,211,90,7,3,6)


def sanctuary_offerings(m):
    """One footed bowl with an ash well, two trays and a bundle of votive slips."""
    # Roll the rim back over the bowl and return to the lower surface of the ash.
    # The table is at 149. All three feet must land there.
    m.turned('stock', 0, 684, 149,
             [(22,0),(22,4),(15,6),(15,10),(26,13),(33,23),(34,31),
              (32,34),(35,36),(35,39),(31,39),(29,36),(29,31)], 24)
    m.turned(STONE, 0, 684, 180, [(29,0),(28,1.8),(23,2.6)], 24)
    for i in range(-4, 5):
        y = 684+3*(i%3-1)
        top = 222+4*(i%3) if i not in (-4, 2) else 197
        x = i*4.4
        m.beam('lacquer', (i*3.1,y,181), (x,y,top), 1.25, 1.25)
        m.turned(STONE, x, y, top-.7, [(.81,0),(.72,2.6)], 8)
    for hand in (-1, 1):
        m.turned('lotus', hand*92, 678, 149,
                 [(21,0),(21,3),(15,5),(15,9),(31,16),(34,22),(34,25),
                  (31,25),(29,21),(24,18)], 20)
    # A tied stack rests in one dish. Its mate has just been emptied.
    with m.at(-92, 678, 167, -.18):
        for i in range(4):
            with m.at(0, 0, 1.4*i, (i%2)*.045):
                m.box(PAPER, 0, 0, 0, 32, 16, 1.4)
        m.box('lacquer', 3, 0, 5.6, 3, 17, 1.2)
        for sign in (-1, 1):
            m.box('lacquer', 3, sign*8.4, .1, 3, 1, 5.8)
            m.beam('lacquer', (3,0,6.2), (3+sign*6,sign*4,7.1), 1.8, 1.1)


def sanctuary(m):
    """Broad offering steps, paired tide rails and a carved stone reredos."""
    with m.at(-216,0):
        for i in range(4):
            start, width = 418+38*i, 587-23*i
            depth = 889-start
            m.hull(0, start+depth/2, 14*i, width, depth, 14)
            with m.at(0, start, 14*i, PI/2):
                m.box(STONE, depth/2, 0, 0, depth, width, 8)
                count = 4+i%2
                for j in range(count):
                    left = width*(j/count-.5)
                    right = width*((j+1)/count-.5)
                    stair_cap(m, STONE, 0, depth, 14, left+.15, right-.15, 6, .9)
                    if j:
                        m.box(STONE, depth/2, left, 8, depth, .3, 5)
        for hand in (-1,1):
            with m.at(hand*279,657,0,hand*PI/2):
                stone_frieze(m,0,0,49,431,62)
                m.box(STONE,0,0,110,439,32,9)
                for u in (-209,0,209):
                    m.box(STONE,u,0,0,31,31,133,hit=True)
                    m.turned(STONE,u,0,131,[(21,0),(17,9),(18,18),(6,34)])
            post(m,hand*202,804,56,398,17,'lacquer')
            bracket(m,hand*202,804,447,3)
            m.turned('stock',hand*211,644,56,[(25,0),(26,8),(10,27),(9,69),(30,82),(32,89)])
            m.turned('lotus',hand*211,644,145,[(31,0),(35,7),(32,12)])
        m.box(STONE,0,801,56,372,41,369,hit=True)
        stone_frieze(m,0,771,335,367,74)
        m.turned(STONE,0,786,234,[(93,0),(100,13),(93,24),(88,27)],48,True)
        m.turned('lotus',0,760,234,[(81,0),(81,8)],48,True)
        for i in range(3):
            m.box(STONE,0,702,56+27*i,316-i*30,146-i*18,27,hit=True)
        stone_frieze(m,0,630,64,304,59)
        m.box(STONE,0,695,136,310,138,13,hit=True)
        sanctuary_offerings(m)


def martial(m):
    for hand in (-1,1):
        for u in (656,915):
            x = hand*u
            m.turned(STONE,x,-712,0,[(44,0),(42,16),(26,28)])
            m.turned(DRY,x,-712,24,[(20,0),(24,107),(22,163),(18,169)])
            for z in (46,98,144):
                m.turned('lacquer',x,-712,z,[(24,0),(25,8)])
            m.hull(x,-712,0,72,72,193)
        drape(m,hand*530,-374,100,112,229,5)
        m.box(DRY,hand*530,-374,329,136,9,10)
        post(m,hand*596,-374,0,357,9,DRY)
    dais(m,0,669,440,228,'pine')
    # A second, low court shrine anchors the practice floor. Recess the
    # equipment stands and changing screens outside the central mat.
    dais(m,0,907,0,217,'pine')
    for hand in (-1,1):
        with m.at(715*hand,573,0,-hand*.34):
            for u in (-151,151):
                post(m,u,0,0,424,13,DRY)
                bracket(m,u,0,425,2)
            m.box(DRY,0,0,0,290,67,37,hit=True)
            m.box(DRY,0,4,151,307,20,12,hit=True)
            m.box(DRY,0,0,238,320,38,23)
            for j in range(-3,4):
                u = j*37
                m.turned(DRY,u,-15,37,[(5,0),(5,169-abs(j)*9),(4,175-abs(j)*9)],10)
                m.box('stock',u,-13,148,14,20,11)
                m.box('lacquer',u,-24,149,9,3,9)
    with m.at(-987,255,0,PI/2):
        wall(m,484,440,2,2,True)


def teahouse_kitchen_and_guestrooms(m):
    """D4 Grand Teahouse Kitchen shelter/hearth & Floor 2 Guestrooms suite craft (ART-026 Lock B)."""
    # --- 1. Ground-Floor West Forecourt Kitchen Wing (x in [-872,-322], y in [-558,-205], z in [0,365]) ---
    # Cantilevered timber veranda roof extending from existing Floor 1 balcony lip (y=-326) to y=-558.
    # Wide unobstructed 2-column portal span (px=-858, -334) keeps KitchenPrepDetail & work aisle 100% open.
    kx0, kx1 = -872, -322
    ky0, ky1 = -558, -324
    kw, kd = kx1 - kx0, ky1 - ky0
    kcx, kcy = (kx0 + kx1) / 2.0, (ky0 + ky1) / 2.0
    # Planked roof soffit & watertight top deck seated into Ext Floor 1 balcony soffit (z=364.0)
    # Bottom z=356.5 clears front eaves girder & back ledger tops (z=356.0) -> zero coplanar z-fighting.
    m.box(DRY, kcx, kcy, 356.5, kw, kd, 8.0, hit=True)
    # Deep double-tiered front eaves girder, butt-jointed gutter drip edge & inset back ledger beam
    m.box(DRY, kcx, ky0 + 6, 332, kw + 8, 16, 24, hit=True)
    m.box(DRY, kcx, ky0 - 5, 346, kw + 14, 6, 11)
    m.box(DRY, kcx, ky1 - 7, 338, kw - 2, 14, 18)
    # 10 exposed transverse rafters cleanly inset in Y/Z from drip edge, girder & roof deck
    for i in range(10):
        rx = kx0 + 18 + i * ((kw - 36) / 9.0)
        m.box(DRY, rx, kcy - 3, 345, 10, kd - 6, 9)
    # 2 heavy corner veranda columns with octagonal stone shoes (wide 500 cm open front span!)
    for px in (-858, -334):
        teahouse_post(m, px, -546, 0, 332, 11.5, DRY, shoe=True)
        bracket(m, px, -546, 328, 2)
        sx = 1 if px == -858 else -1
        m.beam(DRY, (px + sx * 10, -546, 268), (px + sx * 76, -546, 334), 9, 10)
        m.beam(DRY, (px, -536, 282), (px, -482, 344), 8, 9)
    # Carved Song key-fret frieze (seated into front eaves girder y=-560) & hanging timber lantern
    m.box('key', kcx, ky0 - 2.5, 322, kw - 24, 4, 12)
    m.box(DRY, -675, -408, 305, 4, 4, 51.5)
    framed_lantern(m, -675, -408, 276, 22, 28, DRY, PAPER, inset_core=True)

    # Dressed-stone Song double-wok cooking hearth & tapered timber-framed smoke hood (x in [-583,-477])
    # Back-seated flush into the interior_gate partition wall (y=-206) with flue reaching Ext soffit (z=364.0).
    hx, hy = -530, -240
    # Coursed ashlar masonry hearth body with recessed firewood arch & chamfered stone slab top
    m.box(STONE, hx, hy, 0, 106, 66, 82, hit=True)
    m.box(STONE, hx, hy - 2, 82, 114, 72, 7)
    # Recessed firebox mouth + stacked split firewood billets on stone apron
    m.box(DRY, hx, hy - 32, 4, 54, 6, 34)
    for j in range(5):
        m.turned(DRY, hx - 20 + j * 10, hy - 35, 8 + (j % 2) * 5, [(3.5, 0), (3.5, 22)], 8)
    # Twin cast-stone wok rims & steaming clay broth pot seated on hearth deck (z=89)
    for sx in (-25, 25):
        m.turned(STONE, hx + sx, hy - 2, 89, [(19, 0), (21, 5), (17, 10), (14, 11)], 16)
    m.turned('stock', hx - 25, hy - 2, 96, [(11, 0), (15, 7), (13, 15), (7, 19)], 14)
    # Plastered splashback flush into partition wall (y=-205) + moulded timber utensil bar with hanging ladles
    m.box(LIME, hx, -212, 89, 104, 14, 105)
    m.box(DRY, hx, -222, 172, 98, 5, 5)
    for lu in (-32, -10, 12, 32):
        m.box(DRY, hx + lu, -224, 146, 3, 3, 28)
        m.turned(STONE, hx + lu, -224, 142, [(5.5, 0), (6.5, 3), (4, 6)], 10)
    # Corbelled timber mantel cornice & inset cinnabar lacquer front strip (z=196..202 clears mantel top z=204)
    m.box(DRY, hx, hy + 1.5, 194, 118, 70, 10)
    m.box('lacquer', hx, hy - 35.5, 196, 114, 4, 6)
    # Tapered plaster hood (m.solid from 106x60 at z=204 to 54x34 at z=272) + dark-timber corner ribs
    hb0 = [(hx - 53, hy - 28, 204), (hx + 53, hy - 28, 204), (hx + 53, hy + 34, 204), (hx - 53, hy + 34, 204)]
    ht0 = [(hx - 27, hy - 2,  272), (hx + 27, hy - 2,  272), (hx + 27, hy + 34, 272), (hx - 27, hy + 34, 272)]
    m.solid(LIME, hb0 + ht0)
    for p0, p1 in zip(hb0, ht0):
        m.beam(DRY, p0, p1, 6, 6)
    # Framed chimney flue rising cleanly from z=272 into Ext Floor 1 balcony soffit (z=364.0)
    m.box(LIME, hx, hy + 18, 277, 50, 34, 88.5)
    for cx in (-25, 25):
        m.box(DRY, hx + cx, hy + 1, 277.5, 5, 5, 78)
    m.box(DRY, hx, hy + 18, 270, 58, 40, 7)
    m.box(DRY, hx, hy + 18, 356, 60, 42, 8.5)

    # Floor-anchored & wall-backed low 2-tier kitchen crockery & spice dresser (z=0..97 stays cleanly
    # below the west-court window sill z=99..109 and glazed fanlight z=116..285 -> zero sill Z-fighting!).
    for bx in (-780, -720, -660):
        m.box(DRY, bx, -207, 0, 6, 8, 97, hit=True)
    m.box(DRY, -720, -208, 92.5, 132, 7, 5.5)
    for sz in (50, 86):
        m.box(DRY, -720, -220.5, sz, 124, 21, 5)
        for bx in (-780, -720, -660):
            m.beam(DRY, (bx, -209.0, sz - 18), (bx, -228, sz + 1.0), 4.5, 5.5)
    for j in range(4):
        m.turned('lotus', -762 + j * 28, -222, 55, [(6.5, 0), (9.5, 9), (6.5, 17)], 18)
        m.turned('stock', -758 + j * 28, -222, 91, [(6.0, 0), (8.5, 8), (5.5, 15)], 18)

    # --- 2. Floor 2 Guestrooms Suite Craft (z = 740..1080, ART-026 Lock B Ink & Celadon) ---
    # Exposed Song timber ceiling girders & secondary rafters (z=1062..1080 -> >= 322 cm headroom everywhere!)
    gys = (-150, 45, 240, 435)
    for gy in gys:
        m.beam(DRY, (-455, gy, 1070), (855, gy, 1070), 18, 16)
    for gx in (-415, -185, 45, 275, 505, 735):
        m.beam(DRY, (gx, -186, 1072), (gx, 520, 1072), 14, 14)
    for rv in range(-140, 500, 64):
        if any(abs(rv - gy) < 16 for gy in gys):
            continue
        m.beam(DRY, (-453, rv, 1075), (853, rv, 1075), 8, 10)

    # "Behind the Screen" Suite Divider Partition along x=-42 (y=-168..356, z=740..1065)
    # Central open framed doorway y in [-4, +192] (180+ cm clear between jambs, 253 cm door headroom!)
    dx = -42
    for ya, yb in ((-168, -12), (200, 356)):
        ym, yl = (ya + yb) / 2.0, yb - ya
        with m.at(dx, ym, 740, PI / 2):
            m.box(DRY, 0, 0, 0, yl, 16, 18, hit=True)
            m.box(LIME, 0, 0, 18, yl - 8, 12, 68, hit=True)
            m.box(DRY, 0, 0, 84, yl, 18, 10)
            lattice(m, 0, 94, yl - 14, 160, 2)
            m.box(DRY, 0, 0, 254, yl, 18, 12)
            m.box('key', 0, -6.5, 268, yl - 12, 3, 24)
            m.box('key', 0, 6.5, 268, yl - 12, 3, 24)
            m.box(LIME, 0, 0, 266, yl - 8, 12, 54)
            m.box(DRY, 0, 0, 314, yl, 18, 10)
    for jy in (-4, 192):
        m.box(DRY, dx, jy, 740, 20, 16, 322, hit=True)
    m.box(DRY, dx, 94, 993, 22, 196, 15)
    m.box(DRY, dx, 94, 1053, 22, 216, 12)
    with m.at(dx, 94, 1008, PI / 2):
        lattice(m, 0, 0, 178, 45, 1)
    for jy in (-6, 194):
        m.box(DRY, dx + 16, jy, 956, 20, 8, 8)
        framed_lantern(m, dx + 24, jy, 926, 18, 24, DRY, PAPER, inset_core=True)

    # ART-026 Lock B Ink & Celadon Four-Poster Canopy Frame around reposed Bed Bay0 ([-365..-273, 18..202, 740..795])
    # Corner posts & pleated drapes sit strictly outside Bay0 AABB with zero overlap & zero coplanar z-fighting.
    bx0, bx1 = -374, -264
    by0, by1 = 6, 210
    bcx, bcy = (bx0 + bx1) / 2.0, (by0 + by1) / 2.0
    bw, bd = bx1 - bx0, by1 - by0
    for px in (bx0, bx1):
        for py in (by0, by1):
            m.box(DRY, px, py, 740, 6.5, 6.5, 250, hit=True)
            m.box(DRY, px, py, 991.0, 9.5, 9.5, 6.0)
    for py in (by0, by1):
        m.box(DRY, bcx, py, 984, bw + 6, 7, 8)
        m.box('key', bcx, py + (3.0 if py == by1 else -3.0), 964, bw - 4, 2.5, 22.5)
    for px in (bx0, bx1):
        m.box(DRY, px, bcy, 984.5, 7, bd - 7, 7)
        m.box('key', px + (3.0 if px == bx1 else -3.0), bcy, 964, 2.5, bd - 4, 22.5)
    # Pleated ivory bed drapes seated cleanly into canopy top rails (z=987) and strictly outside Bay0
    for k in range(3):
        m.box(PAPER, bx0 + 8 + k * 5.5, by0 + 4.5 + (k % 2) * 0.8, 764, 3.5, 6.0, 223)
        m.box(PAPER, bx1 - 8 - k * 5.5, by0 + 4.5 + (k % 2) * 0.8, 764, 3.5, 6.0, 223)
        m.box(PAPER, bx1 - 4.0 - (k % 2) * 0.5, by1 - 10 - k * 9.5, 764, 3.5, 7.0, 223)
    # Canopy top fabric valance dust-cloth seated into all 4 top rails + hanging bedside lantern into rafter rv=116
    m.box(PAPER, bcx, bcy, 989.5, bw - 4, bd - 4, 1.5)
    m.box(DRY, -205, 116, 1002.5, 4, 4, 71.5)
    framed_lantern(m, -205, 116, 974, 20, 26, DRY, PAPER, inset_core=True)

    # Scholar's Study Alcove Backdrop Screen & Hanging Scroll behind Desk/Wardrobe (x=388, y=-10..300)
    # Note: m.at(sx, 145, 740, PI/2) maps local +Y to world -X (facing the scholar's desk!).
    # Offset horizontal rails (depth 20) proud of vertical stiles (depth 16) and inset plaster Z -> ZERO z-fighting!
    sx = 388
    with m.at(sx, 145, 740, PI / 2):
        m.box(DRY, 0, 0, 0, 310, 20, 19, hit=True)
        m.box(LIME, 0, 0, 18.5, 302, 12, 295, hit=True)
        for pu in (-152, -52, 52, 152):
            m.box(DRY, pu, 0, 18, 12, 16, 296)
        for rz in (84, 254, 313):
            m.box(DRY, 0, 0, rz, 314, 20, 11)
        # Hanging Song landscape scroll mounted on desk-facing (+Y -> world -X) side!
        m.box(PAPER, -28, 9, 126, 68, 3, 116)
        for sz in (122, 242):
            m.box('lacquer', -28, 10.5, sz, 78, 5, 5)
        # Low celadon display ledge beneath scroll + paired framed study lanterns on desk-facing side
        m.box(DRY, -28, 16, 94, 96, 16, 5)
        for j in range(3):
            m.turned('lotus', -58 + j * 30, 17, 99, [(5.5, 0), (8, 8), (5.5, 16)], 12)
        for lu in (-98, 42):
            m.box(DRY, lu, 18, 224, 8, 24, 8)
            framed_lantern(m, lu, 28, 194, 18, 24, DRY, PAPER, inset_core=True)


def hall_inside(m, x, y, style):
    pitch, hand, _, _, motif = style
    kind = m.row['category']
    # Separate finish bed from the exterior base; cut out both threshold strips.
    x, y = x-10,y-10
    m.box(STONE,0,0,-29,2*x,2*y,14,hit=True)
    # Embed continuous thresholds into the bed; span both door pockets.
    m.box(STONE,0,-200,-39,201,43,34,hit=True)
    m.box(STONE,0,-y+8,-39,344,16,34,hit=True)
    for s in (-1,1):
        m.box(STONE,s*(x-14),0,-40,28,2*y,11)
        m.box(STONE,s*(x+160)/2,-y+4,-15,x-160,8,15)
    m.box(STONE,0,(-y-210)/2,-15,2*x,y-226,15,hit=True)
    for s in (-1,1):
        m.box(DRY,s*(x+87.5)/2,-200,-15,x-87.5,36,15)
    if kind == 'HarborShrine':
        for a,b,c,d in ((-x,300,-182,y),(820,x,-182,y),(300,820,-182,80),(300,820,600,y)):
            m.box(STONE,(a+b)/2,(c+d)/2,-15,b-a,d-c,15,hit=True)
    elif kind in ('GrandTeahouse', 'CustomsHouse'):
        # Tight-jointed floorboards + continuous >=24 cm sealed baseboard skirts on all perimeter walls
        teahouse_boards(m,-x+4,x-4,-182,y-4,0,15)
        for s in (-1,1):
            # Side walls (X = +/-(x-10)): stone plinth from -38 to +26 + dark timber baseboard
            m.box(STONE,s*(x-12),0,-38,20,2*y-12,64)
            m.box(DRY,s*(x-20),0,24,6,2*y-20,10)
        # Rear wall (Y = y-12): continuous stone plinth & baseboard
        m.box(STONE,0,y-12,-38,2*x-12,20,64)
        m.box(DRY,0,y-20,24,2*x-20,6,10)
        # Front court wall flanking Door_01 (|X| > 166): sealed stone plinth & sill
        for s in (-1,1):
            seg_w = x - 166
            m.box(STONE,s*(166 + seg_w/2),-y+12,-38,seg_w,22,64)
            m.box(DRY,s*(166 + seg_w/2),-y+21,24,seg_w-4,6,10)
        # Crosswise dressed stone threshold bed spanning Door_01 with zero gap (strictly inside y >= -y)
        m.box(STONE,0,-y+14,-39,340,28,39,hit=True)
    else:
        boards(m,-x,x,-182,y,0,15)
    interior_gate(m,x,pitch,motif)
    if kind != 'HarborShrine':
        gallery(m,x,y,pitch,hand)
    top = m.row['boundsCm'][5]
    for s in (-1,1):
        # The shrine's east wing stops at the open tower court.
        if kind=='HarborShrine' and s>0:
            continue
        m.box(DRY,s*(x-20),20,top-18,27,372,18,hit=True)
    if kind=='GrandTeahouse':
        stage(m)
        # Keep the upstairs dining booths cleanly recessed inside X <= 1236 (within catalog bounds!)
        for floor in (380,740):
            for v in (155,437,719):
                m.box(DRY,1040,v,floor,57,116,43,hit=True)
                m.box('lacquer',1066,v,floor+43,9,116,73)
                m.box(DRY,936,v,floor,37,51,77,hit=True)
                m.box(DRY,936,v,floor+77,89,108,8)
                for offset in (-26,26):
                    m.turned(PAPER,936,v+offset,floor+85,[(7,0),(10,9),(9,11)])
        # North-west tea bar / reception counter with recessed ledger & tea-canister shelves (5B / 3B)
        m.box(DRY,-767,-53,0,351,72,94,hit=True)
        m.box('key',-767,-90,63,337,4,19)
        m.box(DRY,-767,-53,94,369,85,9)
        # Tea canisters + open guest ledger stack on the reception bar
        for j in range(5):
            m.turned('lotus',-905+j*44,-56,103,[(8,0),(13,9),(14,14),(10,18)])
        for k in range(3):
            m.box(PAPER,-685+k*36,-54,103,30,38,4+k%2)
        m.box(PAPER,-640,-68,103,42,28,2)
        # Recessed apothecary/tea-jar shelving flush against north outer wall behind the tea bar (corridor stays >= 240 cm open!)
        with m.at(-1192, -53, 0, PI / 2):
            m.box(DRY, 0, 0, 0, 260, 34, 236, hit=True)
            for sz in (66, 122, 176, 230):
                m.box(DRY, 0, -4, sz, 254, 40, 7)
            for j in range(5):
                m.turned('lotus', -96 + j * 48, -8, 129, [(9, 0), (14, 11), (11, 22)])
                m.turned('stock', -92 + j * 48, -8, 183, [(8, 0), (12, 10), (9, 18)])
        teahouse_kitchen_and_guestrooms(m)
    elif kind=='CanalWarehouse':
        warehouse(m)
    elif kind=='CustomsHouse':
        customs(m)
        for u in (-682,625):
            freight(m,u,-591,0,2)
    elif kind=='BlackMarketDen':
        alcoves(m)
    elif kind=='HarborShrine':
        sanctuary(m)
        # Tied prayer registers on either side of the offering axis.
        for u in (-530,-458,-386):
            m.box(PAPER,u,941,143,53,6,185)
            for z in (137,327):
                m.box('stock',u,941,z,63,8,8)
            m.box(DRY,u,941,334,7,6,126)
    elif kind=='PortGuildhall':
        dais(m,0,644,pitch,302,motif)
        dais(m,0,678,0,245,motif)
        for side in (-1,1):
            with m.at(side*338,628,0,-side*.44):
                lattice(m,0,51,182,208,2)
                m.box(DRY,0,0,29,193,21,23,hit=True)
                for x0 in (-89,89):
                    post(m,x0,0,0,276,8,DRY)
                m.box('key',0,0,258,196,24,17)
        for s in (-1,1):
            for v in (194,649):
                post(m,s*491,v,0,pitch-16,19,'lacquer')
                bracket(m,s*491,v,pitch-17,3)
            m.box(DRY,s*491,433,pitch-52,33,579,36)
        for u in (-224,224):
            m.box(DRY,u,401,pitch,32,110,76,hit=True)
        m.box(DRY,0,401,pitch+76,530,135,13,hit=True)
        m.box('key',0,333,pitch+75,501,5,12)
        for x0 in (335,773):
            lattice(m,x0,509,170,198,1,202)
            m.box(LIME,x0,202,pitch,170,14,89,hit=True)
            m.box(PAPER,x0,192,448,100,6,37)
    else:
        martial(m)


def stair_cap(m, material, x, run, top, left, right, thick, bevel):
    """A dressed front arris entirely within the supporting step."""
    cut = ((x, top-thick), (x+run, top-thick), (x+run, top),
           (x+bevel, top), (x, top-bevel))
    pts = [(u, y, z) for y in (left, right) for u,z in cut]
    faces = [(0,1,2,3,4), (9,8,7,6,5)]
    for i in range(5):
        j = (i+1)%5
        faces.append((i, i+5, j+5, j))
    m.solid(material, pts, faces)


def court_flight(m):
    """Solid stair with two dressed stones per step, rising into the timber tower."""
    n, run, rise = 26, 494, 460
    d, h = run/n, rise/n
    for i in range(n):
        x, z = (i+.5)*d, i*h
        joint = (-21, 28, -8, 38, -32)[i%5]
        m.box(STONE, x, 0, -20, d, 202, z+h+14)
        for a, b in ((-101, joint-.18), (joint+.18, 101)):
            stair_cap(m, STONE, i*d, d, z+h, a, b, 6, .75)
        m.box(STONE, x+.35, joint, z+h-6, d-.7, .40, 5.1)
        m.hull(x, 0, z, d, 202, h)
        m.hull(x, 0, -20, d, 202, z+20)
    # The gallery-side rail dies into the wall beneath the tower's crossbeam.
    # The full opposite rail overlooks the entrance court.
    for sign, count in ((-1, n), (1, 13)):
        y = sign*106
        for i in range(count):
            m.box(STONE, (i+.5)*d, sign*106.5, -20, d, 11, i*h+30)
        for level in (5, 95):
            m.beam(STONE, (5, y, level+5*h/d),
                   (count*d-5, y, level+count*h-5*h/d), 8, 9, hit=True)
        for i in range(1, count):
            if i%6 == 0 and i<count-1:
                m.box(STONE, i*d, y, i*h, 9, 9, 103)
                m.turned(STONE, i*d, y, i*h+102, [(4.6,0),(5,2),(3,6)], 8)
            else:
                m.box(STONE, i*d, y, i*h, 5.5, 5.5, 96)
        for x, z in ((5,0), (count*d-5,count*h)):
            m.box(STONE, x, y, z-12, 9, 9, 118)
            m.turned(STONE, x, y, z+105, [(4.5,0),(5,2),(4,5),(2,8)], 8)
    # Close the low wedge between the head of this rail and the tower sill.
    m.box(STONE, 13*d+(run-13*d)/2, 111, -20, run-13*d, 20, 361, hit=True)
    m.box(STONE, run-8, 113.5, 340, 16, 25, 120, hit=True)


def tower_partition(m):
    """Fit the narrow divider between the court flight and the spiral.

    Keep both faces within the 25 cm joint, with the open right-hand bay
    looking over the court and paper on the left.
    """
    m.box(STONE, 0, 0, -32, 310, 21, 57, hit=True)
    m.box(LIME, 0, 0, 25, 310, 12, 69, hit=True)
    m.box(LIME, 0, 0, 314, 310, 12, 71, hit=True)
    for z, h, d in ((20, 7, 22), (85, 10, 22), (308, 14, 22), (368, 17, 21)):
        m.box(WOOD, 0, 0, z, 310, d, h, hit=True)
    for x in (-149, 0, 149):
        m.box(WOOD, x, 0, -12, 13, 18, 397, hit=True)
    for x in (-77.5, 77.5):
        for side in (-1, 1):
            m.box(WOOD, x+side*66, 0, 92, 12, 21, 221, hit=True)
        if x < 0:
            lattice(m, x, 94, 122, 216, 1)
        else:
            for z in (103, 291):
                m.box(WOOD, x, 0, z, 121, 10, 5)


def signal_flight(m, run, rise, *, last=False):
    """A 202 cm flight. Keep both the timber and its collision under the tread."""
    n = math.ceil(rise/18)
    d, h = run/n, rise/n
    if d < 19:
        raise ValueError((run, rise))
    for i in range(n):
        x, z = (i+.5)*d, i*h
        m.box(DRY, x, 0, z-3, d, 202, h-.5)
        stair_cap(m, DRY, i*d, d, z+h, -101.3, 101.3, 3.5, .5)
        m.hull(x, 0, z, d, 202, h)
    # A beam's top at fixed X is half its depth divided by cos(pitch)
    # above the axis. Recess it slightly, including the first bevelled end.
    length = math.hypot(run, rise)
    inset = 10*rise/length+.04
    depth = 10*length/run+.15
    for y in (-95, 95):
        m.beam(DRY, (inset, y, inset*rise/run-depth), (run, y, rise-depth),
               12, 20, hit=True)
    # A recessed boarded soffit ties the two stringers together.
    for i in range(8):
        y = (i-3.5)*22.4
        m.beam(DRY, (inset, y, inset*rise/run-depth),
               (run, y, rise-depth), 22.2, 6)
    # Rails end inside the corner post instead of overhanging the turn.
    # Adjacent flights share one post at the intersection of the two axes.
    for z in (0, 94):
        m.beam(DRY, (5, 106, z+5*rise/run), (run-5, 106, z+rise-5*rise/run),
               8, 9, hit=True)
    for i in range(1, n):
        m.box(DRY, i*d, 106, i*h, 5, 5, 95)
    for x, z in ([(5, 0), (run-5, rise)] if last else [(5, 0)]):
        m.box(DRY, x, 99, z-13, 10, 24, 10)
        m.box(DRY, x, 106, z-8, 9, 9, 114)
        m.box('stock', x, 106, z+82, 9.7, 9.7, 4)
        m.box('end', x, 106, z+106, 10, 10, 3)
        m.turned(DRY, x, 106, z+109, [(4.3,0),(4.5,2),(2,6)], 8)


def signal_landing_guard(m, z):
    """Join the two inside newels where the last turn opens into the return."""
    for level in (0, 94):
        m.box(DRY, -53, -159, z+level-4.5, 8, 205, 9, hit=True)
    for i in range(-5, 6):
        m.box(DRY, -53, -159+18*i, z, 5, 5, 95)
    for y in (-221, -97):
        m.box(DRY, -60, y, z-13, 24, 11, 10)


def tower_inside(m):
    """Wind to the west landing, then turn outside the deck's bearing area.

    Capping the old last circuit would leave only 80 cm over its last turn.
    The new pitch is 424 cm; the highest covered landing has 358 cm clear.
    """
    m.box(STONE,0,0,-40,520,520,40,hit=True)
    # The central king post rises from its own drum to the wet deck. Carry
    # each turn board on a radiating knee, inside the 116 cm open stair eye.
    post(m,0,0,0,1984,28,DRY)
    m.box(DRY,0,-34,1965,36,6,12)
    for z in range(220,1984,424):
        m.turned('stock',0,0,z,[(29,0),(31,3),(31,14),(29,17)])
    rise = 460
    for i in range(11):
        delta = 106
        with m.at(z=rise,angle=(i+1)*PI/2):
            boards(m,-260,-58,-260,-58,0)
            # Keep the underside above the full 320 cm lower-turn section.
            m.beam(DRY,(-13,-13,-64),(-111,-111,-22),23,21,hit=True)
            m.box(DRY,-108,-108,-39,72,72,24,hit=True)
            with m.at(-58,-159):
                signal_flight(m,116,delta,last=i==10)
            if i%4 == 0:
                m.box('key',-150,-59,-15,160,5,11)
        rise += delta
    # North return: 8 + 6 + 8 risers, two full turns and a clear
    # 202 x 202 arrival on the east side of the exposed stone platform.
    north = -TOWER_RETURN_CM
    turn = north+202
    boards(m,-260,-58,-260,-58,rise)
    signal_landing_guard(m,rise)
    with m.at(-159,-260,rise,-PI/2):
        signal_flight(m,-260-turn,136)
    boards(m,-260,-58,north,turn,rise+136)
    with m.at(-58,north+101,rise+136):
        signal_flight(m,116,102)
    boards(m,58,260,north,turn,rise+238)
    with m.at(159,turn,rise+238,PI/2):
        signal_flight(m,-260-turn,136,last=True)
    # Lanterns hang from the inside of the crown tie, not in empty sky.
    for x in (-198,198):
        m.box(DRY,x,-151,2359,13,13,41)
        m.box(LIME,x,-151,2320,46,30,42)
        m.box(PAPER,x,-167,2324,32,4,32)
        bracket(m,x,-151,2394,2)


def signal_courses(m, width, bays, sill, level):
    """Bed the lower screens on the same stepped ashlar as the ground pier."""
    pitch = width/bays
    for i in range(bays):
        x = pitch*(i+.5-bays/2)
        half = pitch/2-10
        for j in range(3):
            height = (sill-37)/3
            joint = (1 if (i+j+level)%2 else -1)*pitch*.13
            for a,b in ((-half,joint),(joint,half)):
                depth = 14+(j+level+i)%3
                m.box(STONE, x+(a+b)/2, -depth/2-4, 26+j*height,
                      b-a-1, depth, height-1)
        m.box(STONE, x, -14, sill-12, pitch-13, 24, 12)
        # Seat a lintel on each pair of jambs and brace the outer drip line.
        m.box(WOOD, x, -15, 316, pitch-17, 23, 13)
        for hand in (-1,1):
            u = x+hand*(pitch/2-26)
            m.beam(WOOD, (u,-13,280), (u,-39,342), 9, 10)
            m.box('tenon', u, -39, 335, 15, 15, 11)
    for i in range(1,bays):
        x = pitch*(i-bays/2)
        m.box(WOOD, x, -14, 16, 19, 22, 331)
        m.box('scarf', x, -25, sill-19, 26, 7, 21)
    m.box(WOOD, 0, -30, 343, width, 23, 13)


def signal_flower(m, x, z):
    """The tide gate's lotus, cut in shallow relief over the centre bay."""
    m.turned(WOOD, x, -5, z, [(59,0),(59,9),(55,12)], 24, True)
    m.turned(STONE, x, -16, z, [(51,0),(51,6),(48,9)], 24, True)
    m.turned(WOOD, x, -23, z, [(45,0),(44,4)], 24, True)
    for i in range(12):
        a = i*PI/6
        def point(depth, r, w):
            return x+r*math.cos(a)-w*math.sin(a), -depth, z+r*math.sin(a)+w*math.cos(a)
        pts = [point(depth,r,b) for depth,w in ((26,7),(32,1.6))
               for r,b in ((11,0),(28,-w),(43,0),(28,w))]
        m.solid(STONE, pts)
    m.turned(STONE, x, -26, z, [(15,0),(15,6),(11,10)], 16, True)


def signal_eaves(m, width, face):
    """Three joined tile falls. Side returns finish short of the open deck."""
    n = 26 if not face else 17

    def line(i, far):
        u = i/n
        lip = 51 if far else 7
        a, b = -width/2, width/2
        if face <= 0:
            a -= lip+(15 if face else 0)
        if face >= 0:
            b += lip+(15 if face else 0)
        lift = (2*u-1)**6 if not face else (u if face>0 else 1-u)**6
        return a+u*(b-a), -lip, (314+18*lift if far else 350+7*lift)

    def drop(p, h):
        return p[0], p[1], p[2]-h

    for i in range(n):
        a, b = line(i, True), line(i+1, True)
        c, d = line(i+1, False), line(i, False)
        # Two triangular prisms keep the slight curve of the swept edge.
        for ring in ((a,b,c), (c,d,a)):
            pts = [drop(v,h) for h in (10,0) for v in ring]
            m.solid(TILE, pts, [(2,1,0),(3,4,5),(0,1,4,3),(1,2,5,4),(2,0,3,5)])
        m.beam(WOOD, drop(a,12), drop(b,12), 10, 11)
        if face >= 0 or i:
            m.beam(WOOD, drop(d,13), drop(a,13), 7, 9)
            barrel(m, d, a, 6)
        if i:
            x, y, z = a
            m.turned(TILE, x, y+1, z-3, [(7,0),(7,5),(5,7)], 10, True)
    if face <= 0:
        barrel(m, line(n,False), line(n,True), 6)


def signal_screen(m, width, count, sill, face):
    """Outer face of the last return. All bearing timber is outboard of the turn."""
    pitch = width/count
    for z,h,depth in ((48,22,27),(76,6,31),(263,22,34),(293,10,37),(346,15,24),(722,23,31)):
        m.box(WOOD, 0, -depth/2-3, z, width, depth, h)
    for k in range(count+1):
        x = (k-count/2)*pitch
        if k in (0,count):
            x *= .93
        m.box(WOOD, x, -15, 24, 21, 25, 300)
        m.box(WOOD, x, -12, 347, 21, 20, 412)
        for z in (68, 255, sill+9, 677):
            m.box('scarf', x, -26, z, 28, 9, 18)
        bracket(m, x, -22, 301, 2)
        bracket(m, x, -23, 759, 2)
        m.beam(WOOD, (x,-17,279), (x,-46,303), 12, 15)
    for k in range(count):
        x = (k+.5-count/2)*pitch
        reach, mid = pitch*.36, 174
        for s in (-1, 1):
            m.box(WOOD, x+s*reach, -12, 94, 9, 14, 160)
            m.box(WOOD, x, -12, mid+s*80-4, 2*reach+9, 14, 8)
            for t in (-1, 1):
                m.beam(WOOD, (x+s*reach,-13,mid), (x,-13,mid+t*80), 8, 8)
                m.box(WOOD, x+s*(reach-16), -11, mid+t*55-3, 30, 12, 6)
        if not face and k==1:
            signal_flower(m, x, mid)
        else:
            m.turned(WOOD, x, -5, mid, [(23,0),(23,12),(20,15)], 12, True)
            m.turned(STONE, x, -19, mid, [(13,0),(13,6),(9,9)], 12, True)
        # Group the narrow lights behind two deep transoms.
        for z in (sill+55,626):
            m.box(WOOD, x, -16, z, pitch-24, 17, 11)
            for j in range(-2,3):
                m.box(WOOD, x+j*pitch/7, -12, sill if z<600 else z+8,
                      6, 11, 58 if z<600 else 70)
        if not face and k==2:
            # One shutter is dogged half closed. Its mate is folded back.
            for sign, span in ((-1,55),(1,24)):
                with m.at(x+sign*(pitch/2-18), -26, sill+14, sign*.29):
                    u = -sign*span/2
                    for i in range(15):
                        m.box(WOOD, u, 0, 20*i, span, 7, 19.4)
                    for v in (4, span-4):
                        m.box(WOOD, -sign*v, -5, 0, 7, 7, 300)
                    for z in (12,141,280):
                        m.box(WOOD, u, -9, z, span, 5, 10)
                    m.beam(WOOD, (-sign*4,-9,22), (-sign*(span-4),-9,142), 6, 6)
                    for z in (21,149,289):
                        m.turned(STONE, -sign*4, -10, z, [(3,0),(3,4),(2,5)], 8, True)
    signal_eaves(m, width if face else 560, face)


def stair_pavilion(m):
    """A continuous stone pier and timber stair hall, with a west passage.

    The first flight enters from the offering court at Y=-386. Its 202 cm
    turn is below the final return; no wall, skirt or post crosses either.
    """
    north = -TOWER_RETURN_CM
    length = -260-north
    center = (north-260)/2
    m.box(STONE,0,center,-40,548,length,39,hit=True)
    m.box(STONE,0,north-17,-40,604,34,512,hit=True)
    # Bond the stair return to grade with battered courses and alternating
    # long/short quoins. Both shafts share the same continuous crown.
    for i in range(10):
        half = 321-2*i
        n = 6+i%2
        for j in range(n):
            m.box(STONE,(2*j+1-n)*half/n,north-41,46*i,2*half/n-1,27-i,45)
        for hand in (-1,1):
            m.box(STONE,hand*(half-14),north+14,46*i,33,93+i%2*27,45,hit=True)
    for z in (460,845,1230,1615):
        for hand in (-1,1):
            # Terminate the upper pair beneath the three-sided drip line.
            high = z==1615
            m.box(STONE,hand*288,north-25,z,48,53,306 if high else 378,hit=True)
            m.box(STONE,hand*288,north-25,z+(283 if high else 323),55,64,26)
            if high:
                m.box(WOOD,hand*287,north-22,z+306,46,51,14)
    for z in (5,116,229,342,451):
        m.box(STONE,0,north-31,z,615,20,21)
    for sign in (-1,1):
        x = sign*280
        post(m,x,north-13,-40,2450,15)
        if sign>0:
            m.box(STONE,x,center,-40,35,length,512,hit=True)
        else:
            # West entrance: two masonry reveals, deep sill bed and high lintel.
            m.box(STONE,x,north+54,-40,35,108,512,hit=True)
            m.box(WOOD,x,-515,0,29,25,824,hit=True)
            m.box(WOOD,x,center,797,32,length,48,hit=True)
            m.box(STONE,x,north+54,467,26,108,336,hit=True)
        for z,h in ((460,385),(845,385),(1230,385),(1615,775)):
            if z==460 and sign<0:
                continue
            with m.at(x,center,z,sign*PI/2):
                wall(m,length,h,2,1,sill=390 if z==1615 else 112)
                if z<1615:
                    signal_courses(m,length,2,112,z//385)
        m.box(WOOD,x,center,1576,34,length,39,hit=True)
        m.box(WOOD,x,center,2376,34,length+40,34,hit=True)
    for z,h in ((460,385),(845,385),(1230,385),(1615,775)):
        with m.at(0,north-15,z):
            wall(m,562,h,3,1 if z==1615 else 2,sill=364 if z==1615 else 126)
            if z<1615:
                signal_courses(m,562,3,126,z//385)
        if z<1615:
            # Wrap the tile belts onto the stair pavilion, with swept ends.
            with m.at(y=north-15):
                belt(m,z,583)
            for sign in (-1,1):
                with m.at(sign*280,center,0,sign*PI/2):
                    if z!=460 or sign>0:
                        belt(m,z,length)
    with m.at(0,north-15,1615):
        signal_screen(m,562,3,364,0)
    for hand in (-1,1):
        with m.at(hand*280,center,1615,hand*PI/2):
            signal_screen(m,length,2,390,-hand)
    m.box(WOOD,0,center,1590,526,length,16,hit=True)
    for y in (north+36,center,-290):
        m.box(WOOD,0,y,1556,586,30,34,hit=True)


def belt(m,z,width):
    m.box(WOOD,0,-10,z-40,width,24,27,hit=True)
    n = round(width/23)
    for i in range(n):
        u = (i+.5)/n-.5
        flare = 17*(2*u)**6
        m.beam(TILE,(width*u,0,z+11+flare),(width*u,-53,z-18+flare),width/n+.2,11)
        barrel(m,(width*u,0,z+16+flare),(width*u,-53,z-13+flare))
        m.turned(TILE,width*u,-53,z-18+flare,[(7,-4),(7,5),(5,7)],10,True)


def tower_shell(m):
    for s in (-1,1):
        for t in (-1,1):
            # Set the approach posts back behind the first flight's clear line.
            # Rear posts finish at the rail; only the stair-head pair goes
            # through to the crown. No freestanding stubs beside the flame.
            post(m,s*277,277 if t>0 else -252,-40,2150 if t>0 else 2450,15)
    for i,z in enumerate((0,460,845,1230,1615)):
        height = 460 if not i else 385
        for side in range(4):
            with m.at(z=z,angle=side*PI/2):
                if side==0 and i>=4:
                    # Both stair runs cross this face; neither lintel nor
                    # the original skirt collision may seal the return.
                    continue
                if side==0 and i==1:
                    with m.at(-114,-272.5):
                        tower_partition(m)
                    m.box(WOOD,155,-272,331,230,20,54,hit=True)
                elif side or i:
                    with m.at(y=-277):
                        wall(m,542,height,3,i,True)
                else:
                    m.box(WOOD,0,-272,340,552,18,120,hit=True)
                # Battered ashlar piers and recessed stone aprons distinguish
                # the signal tower from the plaster galleries of the inn.
                if side or i in (2,3):
                    for direction in (-1,1):
                        for course in range(8):
                            depth = 44 - i*5 - course*.6
                            m.box(STONE,direction*237,-284,course*height/8,
                                  68+(course%2)*13,depth,height/8-1.2)
                    m.box(STONE,0,-284,1,533,27,84)
                    m.box(STONE,0,-292,84,546,29,9)
                if not side:
                    continue
                # The bottom west verge returns short at the court stair.
                cut = side==3 and i==0
                for x in (-260,0,211 if cut else 260):
                    bracket(m,x,-297,height-33,2)
                m.box(WOOD,-17 if cut else 0,-287,height-39,549 if cut else 583,42,21,hit=True)
                for k in range(-14,11 if cut else 15):
                    x = k*23
                    flare = 21*(k/14)**6
                    m.beam(TILE,(x,-275,height+15+flare),(x,-338,height-18+flare),23.2,11)
                    m.turned(TILE,x,-338,height-18+flare,[(7,-4),(7,5),(5,7)],10,True)
                m.hull(-29 if cut else 0,-311,height-28,552 if cut else 610,61,48)
    stair_pavilion(m)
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
    # One crown covers the stair head only. Leave the 142 cm square
    # ART-028 brazier at deck (+116,+100) and its flame open to the sky.
    for x in (-280,280):
        post(m,x,-67,1996,415,14)
        m.box(WOOD,x,-350,2372,31,583,37,hit=True)
        for y in (-635,-252,-67):
            bracket(m,x,y,2410,3)
    for y in (-635,-151,-67):
        m.box(WOOD,0,y,2372,579,31,37,hit=True)
        m.box('lotus',0,y-17,374+2000,95,6,31)
    m.box(DRY,0,-350,2398,590,599,17,hit=True)
    with m.at(y=-350):
        roof(m,337,339,2420,2640,.76,55)


def landmark(m, layout):
    from regions.shuangjin import d2 as d2_hooks
    if d2_hooks.dispatch_mesh_hook(m, layout, family='Landmarks'):
        return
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
                court_flight(m)
            # Continue the solid stair core under the square landing.
            m.box(STONE,719,-33.5,-14,202,227,458,hit=True)
            boards(m,618,820,-147,80,460)
            with m.at(825,-32,460,PI/2):
                rail(m,0,0,0,217)


def ascent(m):
    kind = m.row['category']
    if kind=='SignalTower':
        return (706,143,635),(704,521,696),17
    if kind=='HarborShrine':
        return (-49,-98,175),(-215,541,188),24
    if kind=='GrandTeahouse':
        return (-279,-51,175),(171,452,284),15
    if kind=='CustomsHouse':
        return (108,-134,175),(-359,331,183),17
    if kind=='CanalWarehouse':
        return (45,-97,175),(465,388,316),15
    if kind=='PortGuildhall':
        return (88,-91,175),(-93,613,156),21
    if kind=='MartialHall':
        return (-92,178,175),(166,793,154),20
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
    # ART-028 is a sibling delivery. Inspect the exposed seat and stair head
    # without inserting an obsolete SJ021 fixture from stale placement pages.
    render(inside,samples,prefix='BeaconDeck',poses=[
        ((719,-90,2040),(709,380,2080),20), ((1700,-1090,2650),(560,180,1590),27),
        ((60,1570,175),(560,300,1400),17), ((435,177,2175),(676,440,2120),22),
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
        if kind=='GrandTeahouse':
            frames[2] = ((866,449,555),(-430,182,392),17)
        if kind=='HarborShrine':
            frames[2:] = [ascent(m),((716,195,2175),(553,-239,2142),19)]
        render(hall,3,poses=frames,prefix='Joined_'+kind)


if __name__ == '__main__':
    if '--junctions' in sys.argv:
        junctions()
    else:
        from regions.shuangjin import d2 as d2_hooks
        sys.argv[:] = d2_hooks.translate_subzone_argv(sys.argv, 'Landmarks')
        run('Landmarks',landmark)
