"""ART-026 • Ink & celadon. Furniture faces -Y. See build_shuangjin_kits.py for CLI.

room_layout() is also usable by district assembly without importing bpy. All
placements are (mesh stem, x, y, z in metres, yaw degrees) in shell space.
"""
import math
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from build_shuangjin_kits import FLOOR, LIME, PI, STONE, Joinery, manifest, run

WALNUT = 'Interior_FurnitureWood'
PAIRS = {
    'ShopCounter': ('ShopCounter','ShopShelving'), 'TeaParlor': ('TeaTableSet','FoldingScreen'),
    'Study': ('ScholarDesk','ScrollRack'), 'Bedroom': ('CanopyBed','WardrobeChest'),
    'KitchenHearth': ('ClayHearth','PrepTableJars'), 'StorageLoft': ('CargoCrates','WineJarRack'),
}
# Furnish the southern bay from the end opposite the entry. Keep the 2.2 m
# axial lane, centre threshold and the north stair flight/landings untouched.
LAYOUT = {
    'ShopCounter': (((3.65,-2.94,-90),(6.14,-2.92,-90)), ((4.11,-3.98,180),(6.24,-2.72,-90))),
    'TeaParlor': (((3.33,-2.95,0),(5.47,-2.95,-90)), ((4.52,-2.91,-90),(4.57,-4.41,180))),
    'Study': (((3.18,-2.95,-90),(6.19,-2.9,-90)), ((4.54,-3.55,180),(6.23,-2.69,-90))),
    'Bedroom': (((3.3,-2.98,0),(6.07,-2.98,-90)), ((4.69,-2.88,-90),(2.46,-3.91,180))),
    'KitchenHearth': (((2.21,-3.86,180),(4.85,-3.86,180)), ((4.24,-3.91,180),(6.18,-2.82,-90))),
    'StorageLoft': (((2.98,-2.88,-90),(6.16,-2.98,-90)), ((5.51,-2.85,-90),(2.75,-3.95,180))),
}


def room_layout(preset, level=0):
    family, variant = preset.split('_')
    positions = LAYOUT[family][('A','B').index(variant)]
    return [(f'SM_Prop_Int_{name}_01', x, y, level*3.65+FLOOR, angle)
            for name,(x,y,angle) in zip(PAIRS[family],positions)]


def furnished_rooms(row):
    """Room anchors for ARCH-007, including exceptions to the two-floor plan."""
    for level, preset in enumerate(row['roomPresets']):
        if row['kit'] == 'Kit_D6':
            # Single-level covered gallery with two furnished bays.
            offsets = {'Study_B': ((3.7,-2.51,180),(6.24,-2.23,-90)),
                       'Bedroom_B': ((4.6,2.21,90),(1.81,2.89,0)),
                       'StorageLoft_B': ((5.38,-2.24,0),(2.52,-2.92,180))}
            for (name,*_), (x,y,yaw) in zip(room_layout(preset),offsets[preset]):
                yield name,x,y,FLOOR,yaw
        elif row['kit']=='Kit_D4' and level:
            # Opposed flights: the quiet north bay is on the third storey.
            for name,x,y,z,yaw in room_layout(preset,2):
                yield name,x,-y,z,-180-yaw
        else:
            yield from room_layout(preset,level)


def table(m, x, y, z, w, d, h, mat=WALNUT, leg=.058):
    m.box(mat,x,y,z+h-.058,w,d,.058)
    m.box(mat,x,y,z+h-.084,w-.036,d-.036,.03)
    for i in (-1,1):
        u = x+i*(w/2-leg*1.45)
        for j in (-1,1):
            v = y+j*(d/2-leg*1.45)
            m.box(mat,u,v,z,leg,leg,h-.055)
            m.box(mat,u,v,z+.018,leg*1.12,leg*1.12,.033)
            m.box(mat,u,v,z+h-.155,leg*1.12,leg*1.12,.06)
        m.box(mat,u,y,z+h*.31,leg*.59,d-leg*3,.035)
        m.box(mat,x,y+i*(d/2-leg*1.45),z+h-.154,w-leg*3,leg*.64,.075)
    m.hull(x,y,z,w,d,h)


def jar(m, x, y, z, r, h, mat='celadon', lid=True, sides=18):
    section = [(.6,0),(.68,.056),(.71,.16),(.96,.52),(1,.66),(.92,.77),(.62,.84),(.49,.865),(.49,.91),(.57,.92),(.57,.95),(.45,.95)]
    if lid:
        section += [(.39,.982),(.14,.984),(.125,1)]
    else:
        section += [(.45,.87),(.79,.74),(.83,.55),(.62,.22)]
    m.turned(mat,x,y,z,[(a*r,b*h) for a,b in section],sides)


def tea(m, z, x=0, y=0):
    jar(m,x,y,z,.103,.184)
    m.turned('celadon',x,y,z+.178,[(.014,0),(.025,.012),(.018,.026)])
    for i in range(12):
        def handle(j):
            t = j*PI/12
            return x+.076+.078*math.sin(t),y,z+.102+.055*math.cos(t)
        m.beam('celadon',handle(i),handle(i+1),.015,.015)
    m.beam('celadon',(x-.06,y,z+.08),(x-.168,y,z+.159),.04,.036)
    for i in (-1,1):
        for j in (-1,1):
            u,v = x+i*.308,y+j*.181
            m.turned('celadon',u,v,z,[(.044,0),(.082,.013),(.083,.019),(.046,.016)],16)
            m.turned('celadon',u,v,z+.018,[(.024,0),(.028,.01),(.049,.051),(.046,.055),(.041,.054),(.024,.013)],18)
    for j in range(2):
        m.box(WALNUT,x-.13,y-.245+.021*j,z,.19,.011,.012)


def tea_set(m):
    table(m,0,0,0,1.31,.92,.658)
    tea(m,.658)
    for i in (-1,1):
        for x,y in ((i*.94,0),(0,i*.77)):
            table(m,x,y,0,.405,.392,.381,leg=.037)
            m.box('blue',x,y,.381,.376,.365,.04)
            m.box('blue',x,y,.421,.342,.34,.01)


def screen(m):
    w = .745
    for i in range(4):
        # Each leaf receives the next quarter of the same continuous painting.
        with m.at((i-1.5)*w*math.cos(.29),0,0,(-1)**i*.29):
            a,b = i/4,(i+1)/4
            front = [(a,0),(b,0),(b,1),(a,1)]
            m.box('ink',0,0,.147,w-.049,.028,1.924,charts={2:front,4:front})
            for sign in (-1,1):
                m.box(WALNUT,sign*(w/2-.016),0,0,.033,.059,2.15)
            for t,h in ((.06,.091),(2.07,.08)):
                m.box(WALNUT,0,0,t,w,.057,h)
            for t in (.3,1.72):
                m.box('brass',w/2,0,t,.018,.062,.1)
            m.hull(0,0,0,w,.057,2.15)


def curtain(m, x, y, bottom, width, h, side, mat='linen'):
    """Box-pleated static panel drawn into a narrow, knotted waist."""
    rows, cols = 16, 24
    pts, faces, charts = [], [], {}
    for k in range(2):
        for i in range(rows+1):
            v = i/rows
            fullness = .25+.75*abs((v-.375)/.625)**1.26
            for j in range(cols+1):
                u = j/cols
                fold = math.sin(u*10*PI+.2*v)
                pts.append((x+side*width*fullness*u,y+.032*fold*fullness+.009*k,
                            bottom+h*v+.016*fold*(1-v)**6))
    stride = cols+1
    back = stride*(rows+1)
    for i in range(rows):
        for j in range(cols):
            p = i*stride+j
            f = (p,p+1,p+stride+1,p+stride)
            faces.extend((f,tuple(v+back for v in reversed(f))))
            for index in (len(faces)-2,len(faces)-1):
                charts[index] = [(v%stride/cols,(v%back//stride)/rows) for v in faces[index]]
    for start,delta,count in ((0,1,cols),(cols,stride,rows),(back-1,-1,cols),(rows*stride,-stride,rows)):
        for i in range(count):
            a = start+i*delta
            faces.append((a,a+back,a+back+delta,a+delta))
    if side < 0:
        faces = [tuple(reversed(face)) for face in faces]
        charts = {k:list(reversed(uv)) for k,uv in charts.items()}
    m.solid(mat,pts,faces,charts)
    m.box(mat,x+side*width*.125,y,bottom+h*.375-.035,width*.32,.064,.07)


def bed(m):
    for s in (-1,1):
        for t in (-1,1):
            m.box(WALNUT,s*1.11,t*.726,0,.083,.083,2.45)
            m.box(WALNUT,s*1.11,t*.726,.14,.094,.094,.067)
            curtain(m,s*1.056,.67*t,.433,.62,1.945,-s)
        m.box(WALNUT,1.11*s,0,.84,.072,1.43,.065)
        for j in range(12):
            m.box(WALNUT,1.11*s,(j-5.5)*.111,.45,.036,.036,.425)
        for z in (2.205,2.39):
            m.box(WALNUT,0,s*.727,z,2.24,.075,.056)
            m.box(WALNUT,1.1*s,0,z,.075,1.5,.056)
        for j in range(16):
            m.box(WALNUT,(j-7.5)*.132,s*.727,2.245,.024,.045,.158)
            m.box(WALNUT,(j-7.5)*.132,s*.727,2.31,.096,.036,.021)
    m.box(WALNUT,0,0,.29,2.27,1.45,.15)
    m.box('linen',0,0,.44,2.12,1.37,.105)
    m.box('blue',.29,0,.545,1.53,1.37,.064)
    m.box('blue',-.377,0,.607,.25,1.37,.044)
    m.box('blue',-.814,0,.545,.356,.866,.091)
    m.box('linen',-.83,0,.633,.288,.8,.031)
    m.box('linen',0,0,2.365,2.21,1.43,.021)
    m.hull(0,0,0,2.29,1.52,2.445)


def chest(m,x,y,z,w,d,h):
    m.box(WALNUT,x,y,z,w,d,h,hit=True)
    for i in (-1,1):
        m.box(WALNUT,x+i*w*.424,y,z,.072,d+.045,h+.006)
        for t in (.022,h-.081):
            m.box('brass',x+i*w*.424,y-d*.5-.03,z+t,.077,.015,.055)
    m.box(WALNUT,x,y,z+h*.77,w+.028,d+.026,.044)
    m.box('brass',x,y-d/2-.025,z+h*.61,.11,.024,.156)
    m.box('iron',x,y-d/2-.048,z+h*.68,.027,.025,.049)


def wardrobe(m):
    x = -.491
    m.box(WALNUT,x,0,.105,1.21,.59,1.922)
    for z in (.1,.39,1.99,2.052):
        m.box(WALNUT,x,0,z,1.31,.69,.048)
    for s in (-1,1):
        u = x+s*.288
        m.box(WALNUT,u,-.301,.446,.552,.051,1.536)
        for t in (-1,1):
            m.box(WALNUT,u+t*.247,-.338,.45,.039,.031,1.531)
            m.box(WALNUT,x+s*.522,t*.241,0,.082,.082,.14)
        for z in (.52,1.885):
            m.box(WALNUT,u,-.338,z,.486,.031,.048)
            m.box('brass',x+s*.564,-.36,z,.065,.023,.102)
        m.box('brass',x+s*.051,-.36,1.13,.073,.033,.166)
        m.box('brass',u,-.33,.244,.119,.047,.025)
    m.hull(x,0,0,1.305,.69,2.1)
    chest(m,.708,-.057,0,.917,.57,.56)
    jar(m,.95,-.055,.56,.128,.284)


def scroll(m,x,y,z,length,angle=0):
    with m.at(x,y,z,angle):
        m.beam('linen',(-length/2,0,0),(length/2,0,0),.072,.072)
        for i in (-1,1):
            m.box(WALNUT,i*length*.51,0,-.023,.041,.044,.046)
            m.box('blue',i*length*.23,0,-.04,.032,.081,.08)


def desk(m):
    table(m,0,.265,0,2.087,.84,.784)
    m.box('linen',-.132,.225,.784,.822,.444,.006)
    m.box('iron',.603,.279,.784,.23,.152,.042)
    m.box('blue',-.721,.378,.784,.28,.366,.068)
    for j in range(2):
        scroll(m,.04,.492+j*.102,.827,.746)
        m.beam(WALNUT,(.339+j*.047,.062,.794),(.47+j*.047,.302,.833),.018,.018)
    table(m,0,-.56,0,.544,.5,.445,leg=.041)
    for s in (-1,1):
        m.box(WALNUT,s*.22,-.777,.395,.039,.04,.49)
    m.box(WALNUT,0,-.777,.815,.62,.075,.085)
    m.box('blue',0,-.56,.445,.48,.418,.044)


def counter(m):
    m.box(WALNUT,0,0,0,2.856,.74,.963,hit=True)
    for i in range(6):
        u = (i-2.5)*.46
        m.box(WALNUT,u,-.388,.131,.432,.044,.703)
        for z in (.19,.76):
            m.box(WALNUT,u,-.421,z,.394,.027,.035)
    for z in (.05,.877,.957):
        m.box(WALNUT,0,0,z,2.985,.867,.059)
    m.box('ledger',-.45,0,1.016,.541,.44,.027)
    m.box(WALNUT,.42,0,1.016,.538,.283,.024)
    for j in range(11):
        u = .42+(j-5)*.042
        m.box('brass',u,0,1.04,.007,.24,.009)
        for k in range(5):
            m.box(WALNUT,u,-.097+k*.031+.033*((j%4)<=k),1.04,.032,.024,.026)
    jar(m,-1.143,0,1.016,.074,.136)


def shelves(m,kind):
    w,h,levels = {'ShopShelving':(2.662,2.65,5),'ScrollRack':(2.38,2.4,6),'WineJarRack':(2.58,2.1,3)}[kind]
    gap = (h-.16)/levels
    m.hull(0,0,0,w,.58,h)
    for s in (-1,1):
        for t in (-1,1):
            m.box(WALNUT,s*(w/2-.064),t*.223,0,.083,.071,h)
    for i in range(levels+1):
        z = .16+gap*i
        m.box(WALNUT,0,0,z-.055,w,.56,.055)
        if i == levels:
            continue
        m.box(WALNUT,0,.233,z,w,.038,.097)
        m.box(WALNUT,0,0,z,.047,.47,gap)
        if kind=='WineJarRack':
            for j in range(6):
                jar(m,(j-2.5)*.398,0,z,.169,.455+.036*((i+j)%3),'clay',sides=10)
        elif kind=='ScrollRack':
            for s in (-1,1):
                for j in range(2+(i+int(s))%2):
                    scroll(m,s*.84,-.11,z+.04+.08*j,.407)
                for j in range(2+(i+int(s))%3):
                    m.box('blue' if (i+j)%2 else 'linen',s*.338,0,z+j*.058,.464,.36,.058)
        else:
            for j in range(6):
                u = (j-2.5)*.412
                if (i+j)%4:
                    jar(m,u,0,z,.139,.291+.033*((i+j)%3),'clay' if j%2 else 'celadon',sides=10)
                else:
                    for k in range(4):
                        m.box('blue' if k%2 else 'linen',u,0,z+.074*k,.364,.377,.074)


def hearth(m):
    m.box(STONE,0,0,0,2.22,1,.162)
    # Brass-edged iron ash drawer and vents sit below the wok.
    for i in range(4):
        m.box('brass',-.57+i*.12,-.517,.313,.062,.019,.027)
    m.box('iron',-.39,-.547,.52,.246,.043,.033)
    m.box(LIME,0,0,.16,2.12,.959,.64)
    m.box(STONE,0,0,.8,2.22,1,.112)
    m.box('iron',-.39,-.484,.251,.668,.046,.395)
    for s in (-1,1):
        m.box(STONE,-.39+s*.377,-.503,.18,.11,.077,.521)
    m.box(STONE,-.39,-.503,.663,.87,.082,.102)
    m.box(LIME,0,.421,.91,2.115,.13,.43)
    m.box(STONE,0,.421,1.335,2.185,.163,.068)
    m.box(LIME,.719,.24,1.367,.387,.457,.771)
    m.box(STONE,.719,.24,2.138,.438,.488,.062)
    m.hull(0,0,0,2.22,1,.913)
    m.hull(.719,.24,.913,.44,.49,1.287)
    m.turned('iron',-.34,-.053,.823,[(.153,0),(.275,.114),(.38,.173),(.389,.205),(.373,.214),(.259,.151),(.126,.044)],24)
    for s in (-1,1):
        m.box('iron',-.34+s*.411,-.053,1,.126,.125,.036)
    jar(m,.462,-.157,.912,.127,.247,'clay')
    # Compact hearth fits one stone chart; do not cross its 0/1 seams.
    for face, index in enumerate(m.indices):
        if m.slots[index] == STONE:
            for j in range(3*face,3*face+3):
                u,v = m.uv[j]
                m.uv[j] = (u+.5,v+.31)


def prep(m):
    table(m,0,0,0,2.04,.76,.842)
    for i,h in enumerate((.405,.314,.196,.292)):
        jar(m,-.745+i*.349,.104,.842,h*.409,h,'clay' if i%2 else 'celadon')
    m.box(WALNUT,.619,-.058,.842,.485,.393,.046)
    m.box('linen',-.28,-.204,.842,.58,.21,.019)
    jar(m,.097,0,0,.213,.508,'clay')


def crates(m):
    for s in (-1,1):
        for i in range(2):
            chest(m,s*.617,0,i*.63,1.186,.943,.63)
    for i in range(3):
        m.box('blue' if i==1 else 'linen',-.51,0,1.26+i*.21,.99,.759,.21)
    for s in (-1,1):
        m.box(WALNUT,-.51+s*.268,0,1.258,.032,.777,.642)
    m.hull(-.51,0,1.26,.99,.776,.64)
    chest(m,.637,0,1.26,.852,.675,.499)


def interiors():
    rows, _, _ = manifest()
    presets = [p for r in rows if r['kind']=='Modular' for p in r['roomPresets']]
    if any(presets.count(a+'_'+v)<4 for a in PAIRS for v in ('A','B')):
        raise ValueError('Missing room variation')
    builders = {'ShopCounter':counter,'TeaTableSet':tea_set,'FoldingScreen':screen,'ScholarDesk':desk,
                'CanopyBed':bed,'WardrobeChest':wardrobe,'ClayHearth':hearth,'PrepTableJars':prep,'CargoCrates':crates}
    for pair in PAIRS.values():
        for kind in pair:
            m = Joinery(f'SM_Prop_Int_{kind}_01')
            if kind in builders:
                builders[kind](m)
            else:
                shelves(m,kind)
            yield m


if __name__ == '__main__':
    run('Interiors',interiors)
