"""SJ021 ART-026. Blender -b --factory-startup --python this_file [-- --sheets].

All item offsets are absolute cm in the space anchor frame, never relative to
support. For assembly call furnished_rooms(space) for resolved items including
the unique household task. See Rooms.json: each template has applications keyed
by spaceId, with the actual additions and substitutions, not random seeds.
"""
from collections import Counter, defaultdict
from functools import lru_cache
from hashlib import sha256
from math import cos, sin, pi, radians
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shuangjin_common as sj
import build_shuangjin_details as fine
from build_shuangjin_details import WOOD, JADE, BLUE, LINEN, BRASS, CLAY, IRON, INK, DISK, DISH, JAR

ROOMS = sj.ROOT/'Staging/City/Rooms/Rooms.json'
SIGNS = (-1,1)
TRIM = (BLUE,IRON,JADE,BRASS,BRASS,IRON,BLUE,BRASS)


def underframe(m, style, height, gauge):
    w,d,_ = m.size
    m.block((0,0,height-5),(w,d,5),WOOD,.86)
    m.block((0,0,height-7),(w-3,d-3,2.1),WOOD,.33)
    for i in SIGNS:
        for j in SIGNS:
            x,y = i*(w/2-7),j*(d/2-7)
            m.block((x,y,0),(gauge,gauge,height-6.9))
            m.block((x,y,1),(gauge+.8,gauge+.8,3.6),TRIM[style])
            m.block((x,y,height-15),(gauge+1,gauge+1,7.8))
            m.block((x,y+j*gauge*.5,height-12),(gauge*.48,1.4,2.2),11)
        m.block((i*(w/2-7),0,height*.27),(3.8,d-14,3.2))
        m.block((0,i*(d/2-7),height-14),(w-14,3.6,7))
        m.block((i*(w/2-7),0,height-14),(3.6,d-14,7))
    if style in (1,4,5,6):
        m.block((0,0,height*.27+3.2),(w-14,d-15,3.6))
    else:
        m.block((0,0,height*.27),(w-14,3.4,3.2))


def drawer(m, pos, size, trim):
    x,y,z = pos
    w,d,h = size
    m.block(pos,size)
    m.block((x,y-d/2,z+1.1),(w-2.2,1.8,h-2.2))
    m.block((x,y-d/2-1,z+h*.4),(6,1.1,4),trim)
    m.hoop((x,y-d/2-2,z+h*.37),(2.4,2.1),.42,trim,True)


def table(m,style):
    w,d,h = m.size
    underframe(m,style,h,7.4 if style in (1,4,5) else 5.8)
    if style in (0,3,6):
        n = {0:2,3:1,6:4}[style]
        step = (w-23)/n
        for i in range(n):
            drawer(m,((i-(n-1)/2)*step,-d/2+24,h-28),(step-1,34,14),BRASS)
    elif style in (1,4):
        m.block((0,0,12),(w-17,d-16,49))
        for j in range(3+style):
            width = (w-21)/(3+style)
            m.block(((j-(2+style)*.5)*width,-d/2+7,15),(width-1.5,4,44))
        if style==1:
            # Recessed firebox has a dark iron throat and clay surround.
            m.block((0,-d/2+4,17),(52,4,35),IRON)
            for x in (-28,28):
                m.block((x,-d/2+3,14),(6,5,41),CLAY)
            m.block((0,-d/2+3,54),(66,5,6),CLAY)
            for x in range(-18,19,6):
                m.block((x,-d/2+2,16),(1,2.2,11),11)
    elif style==5:
        for j in range(3):
            m.block(((j-1)*35,0,24.6),(33,d-24,6+j*4),[9,11,15][j])
    else:
        # Pierced cloud apron below the work surface, not a painted strip.
        for side in SIGNS:
            for j in range(4+style):
                x = (j-(3+style)*.5)*116/(4+style)
                m.block((x,side*(d/2-7),h-21),(2.4,3,7.2))
            m.block((0,side*(d/2-7),h-23),(w-14,3.8,2.4))
    m.hulls.append(((0,0,0),m.size))


def seat(m,style):
    w,d,h = m.size
    if style in (2,5,7):
        m.spin((0,0,0),m.size,[(.83,0),(.9,.035),(.9,.07),(.74,.105),(.52,.16),
               (.5,.21),(.58,.25),(.59,.3),(.55,.34),(.53,.71),(.68,.77),(.76,.82),(.76,.88)],WOOD,32)
        m.spin((0,0,h*.87),(w,d,h*.13),DISK,TRIM[style])
        for j in range(6+style):
            a = j*2*pi/(6+style)
            m.cord([(w*r*cos(a),d*r*sin(a),h*z) for r,z in ((.38,.06),(.33,.43),(.37,.8))],1.8,11)
    else:
        underframe(m,style,h-4,4.6)
        if style in (0,3):
            fine.fold(m,(0,0,h-4),(w-6,d-6,4.2),TRIM[style] if not style else BLUE,style)
        else:
            for j in range(style+1):
                size = (w-6)/(style+1)
                m.block(((j-style/2)*size,0,h-4),(size-.5,d-5,4),9 if style==1 else WOOD)
    m.hulls.append(((0,0,0),m.size))


def platform(m,style):
    w,d,h = m.size
    if style in (0,2,3,7):
        underframe(m,style,36,7)
        if style==0:
            fine.fold(m,(0,0,35.8),(w-3,d-4,9),LINEN,0)
            fine.fold(m,(24,0,44),(w-54,d-6,10.7),BLUE,2)
            fine.fold(m,(-66,0,44),(34,63,11),5,3)
        else:
            for x in SIGNS:
                for j in range(style):
                    m.block((x*(w/2-6),(d-16)*((j+.5)/style-.5),36),(3,3,15))
                m.block((x*(w/2-6),0,51),(8,d-4,4))
            fine.fold(m,(0,0,35.8),(w-20,d-5,7),LINEN if style==7 else BLUE,style)
    else:
        n = (1,1,1,1,2,3,4)[style]
        for i in range(n):
            length = w/n-1
            x = (i-(n-1)/2)*w/n
            m.block((x,0,0),(length-4,d-5,h-7))
            m.block((x,0,h-7),(length,d,7))
            for side in SIGNS:
                m.block((x+side*length*.34,0,0),(4,d-1,h-7),11)
            m.block((x,-d/2+1,h-19),(10,2.4,18),TRIM[style])
            m.hoop((x,-d/2-.5,h-13),(3,3),.67,BRASS,True)
    m.hulls.append(((0,0,0),m.size))


def shelf_load(m, style, x, z, step):
    if style in (1,2,7):
        for j in range(3):
            m.spin((x+15*(j-1),0,z),(14,14,step*(.56+.1*j)),JAR,[JADE,3,1][j],16)
    elif style in (3,6):
        for j in range(3+int(style==6)):
            m.block((x+j%2,0,z+j*5),(42,31,5),4)
            m.block((x-17,0,z+j*5),(4,31.6,5),7)
    else:
        m.block((x,0,z),(46,32,step*.6),8 if style==5 else 10)
        for i in SIGNS:
            m.block((x+i*13,0,z),(2,33,step*.61),LINEN)


def cabinet(m,style):
    w,d,h = m.size
    for side in SIGNS:
        for j in SIGNS:
            m.block((side*(w/2-6),j*(d/2-5),0),(6,6,h-6))
    m.block((0,d/2-4,14),(w-10,3,h-20))
    m.block((0,0,14),(3,d-5,h-21))
    step = (h-18)/(3+style%4)
    m.block((0,0,h-6),(w,d,6))
    for i in range(3+style%4):
        z = 12+i*step
        m.block((0,0,z-4),(w-4,d-2,4))
        for side in SIGNS:
            x = (w-16)*.25*side
            if style==0 or i==0 or (style==4 and side==1):
                drawer(m,(x,0,z),(w/2-10,d-8,step-4),BRASS)
            else:
                shelf_load(m,style,x,z,step)
    m.hulls.append(((0,0,0),m.size))


def console(m,style):
    w,d,h = m.size
    underframe(m,style,h,5)
    n = 1+style%4
    step = (w-20)/n
    for j in range(n):
        x = step*(j-(n-1)/2)
        drawer(m,(x,0,h-31),(step-1,d-14,17),TRIM[style])
    if style>=4:
        for j in range(3):
            m.block(((j-1)*28,0,h*.27+6.8),(25,22,8+3*j),[10,8,7][j])
    m.hulls.append(((0,0,0),m.size))


def partition(m,style):
    w,d,h = m.size
    for side in SIGNS:
        m.block((side*(w/2-12),0,0),(9,d,5))
        m.block((side*(w/2-12),0,5),(6,10,15))
        m.hulls.append(((side*(w/2-12),0,0),(9,d,15)))
    m.block((0,0,13),(w,6,8))
    m.block((0,0,h-6),(w,6,6))
    for i in range(5):
        m.block(((i-2)*(w-5)/4,0,17),(4,6,h-22))
    for i in range(4):
        x = (i-1.5)*(w-5)/4
        if style in (0,2,3,7):
            m.block((x,0,21),((w-5)/4-3.6,2,h-27),INK-i)
            for j in range(style+1):
                m.block((x,-2,21+j*4),(26,2,1.4))
        else:
            for j in range(style+2):
                m.block((x,0,27+j*132/(style+2)),((w-5)/4,4,3))
            m.block((x,0,21),(2.6,3,h-27))
    for i in range(style+1):
        m.block(((i-style/2)*w/(style+1),-3,14),(4,1.4,5),TRIM[style])
    m.hulls.append(((0,0,13),(w,6,h-13)))


def basket(m,style):
    w,d,h = m.size
    m.spin((0,0,0),(w,d,h*.63),[(.74,0),(.79,.06),(.95,.83),(1,.94),(.99,1),(.89,.98),(.76,.18)],8,32)
    for i in range(3):
        m.hoop((0,0,h*(.47+i*.052)),(w*(.472+.012*i),d*(.472+.012*i)),.68,9)
    m.cord([(w*.47*cos(pi*i/28),0,h*(.52+.46*sin(pi*i/28))) for i in range(29)],1.05,9)
    for j in range(3+style%3):
        x = (j-1-style%3/2)*8.1
        if style in (0,5):
            fine.spool(m,(x,(-1)**j*4,h*.1),(8,8,13+j),[LINEN,BLUE,CLAY,5,7][j])
        elif style in (1,2,7):
            m.spin((x,(-1)**j*4,h*.11),(7.8,7.8,12+j),JAR,JADE,16)
        else:
            m.block((x,0,h*.11),(7,16,13+j),4 if style==3 else 10)
            m.block((x,0,h*.11),(7.4,2.2,14+j),7)


def display(m,style):
    w,d,h = m.size
    m.block((0,0,0),(w,d,4))
    for s in SIGNS:
        m.block((s*(w/2-5),0,4),(4,5,h-7))
    m.block((0,0,h-4),(w,5,4))
    if style in (0,2,7):
        for j in range(4):
            m.block(((j-1.5)*(w-12)/4,0,4),((w-12)/4,1.4,h-8),INK-j)
        for i in range(style+1):
            m.block(((i-style/2)*5,-1,5),(1,2,5),BRASS)
    else:
        for j in range(3+style):
            x = (j-1-style/2)*(w-17)/(3+style)
            length = h*(.42+.2*sin(j*2))
            m.cord([(x,0,h-3),(x,0,h-length)],.7,9)
            m.cord([(x,0,h-length),(x,0,h-length-7)],1.3,IRON if style==5 else 7)


def decor(m,style,form):
    w,d,h = m.size
    if form==0:
        m.spin((0,0,0),(w,d,h*.88),JAR,1 if style%2 else 3,32,style*.016)
        m.spin((0,0,h*.87),(w*.62,d*.62,h*.13),[(1,0),(.9,.26),(.19,.49),(.24,1)],TRIM[style])
        for i in range(1+style):
            a = i*2*pi/(style+1)
            m.cord([(w*r*cos(a),d*r*sin(a),h*z) for r,z in ((.35,.29),(.52,.48),(.47,.65),(.29,.72))],.6,8)
    elif form==1:
        basket(m,style)
    elif form==2:
        m.spin((0,0,0),(w,d,21),[(.74,0),(.89,.1),(1,.93),(.99,1),(.9,1),(.79,.19)],2,32)
        for j in range(style+3):
            a = j*2.4
            m.cord([(4*cos(a),4*sin(a),3),(10*cos(a),10*sin(a),h-4*cos(a))],1.36,9)
            m.cord([(9*cos(a),9*sin(a),h-4*cos(a)-4),(10*cos(a),10*sin(a),h-4*cos(a))],1.6,IRON)
    elif form==3:
        display(m,style)
    elif form==4:
        m.block((0,0,0),(w,d,2.5),15)
        for j in range(2+style%4):
            x = (j-.5-style%4*.5)*(w-5)/(2+style%4)
            m.spin((x,-6,2.5),(8,8,6),DISH,JADE,20)
        if style<4:
            m.spin((0,7,2.5),(14,13,10),JAR,style)
        else:
            m.block((0,7,2.5),(29,13,10),10 if style==5 else 7)
    else:
        m.block((0,0,0),(w,d,h*.78),10)
        m.block((0,0,h*.78),(w+.5,d+.5,h*.22))
        for i in range(style+2):
            m.block(((i-(style+1)/2)*(w-5)/(style+2),0,0),(1.8,d+1,h+.25),TRIM[style])
        m.block((0,-d/2-.7,h*.61),(5,1.2,8),BRASS)
    m.hulls.append(((0,0,0),m.size))


def make(row):
    style, form = divmod(int(row['id'][-2:])-1,6)
    m = fine.Craft(row)
    if row['category']=='Decor':
        decor(m,style,form)
    else:
        (table,seat,platform,cabinet,console,partition)[form](m,style)
    # Each commission has a walnut plinth, mortise plugs and two small inlays.
    # Recess these in the feet/rails instead of enlarging a clearance envelope.
    missing = (WOOD not in m.tiles, not any(t>=0 for t in m.tiles), not any(t<=LINEN for t in m.tiles))
    if any(missing):
        w,d,h = row['spanCm']
        if row['category']=='Decor' or form==1:
            # Turned work, comb racks and baskets rest on a shallow fitted stand.
            m.block((0,0,-1.6),(w*.86,d*.87,1.65),WOOD,.32)
            m.block((0,-d*.433,-1.4),(w*.32,.32,1.1),11,.12)
            m.block((0,-d*.44,-1.27),(w*.19,.29,.82),BRASS,.1)
        elif form==5:
            m.block((0,-3,14),(8,1.6,4),11)
            m.block((0,-4,15),(4,1,2),BRASS)
        else:
            for side in SIGNS:
                m.block((side*(w/2-9),-d/2+.5,h-4),(5,1.6,3),11)
                m.block((side*(w/2-9),-d/2-.2,h-3.6),(3,1,2),BRASS)
    return m.finish()


# Purpose -> bench commission, interrupted work, four consecutive commission IDs.
# The paper, food and textile groups never borrow one another's task slots.
PURPOSES = {
    'Bedroom': (0,'Textile',1), 'Kitchen': (1,'Meal',1),
    'FamilyLiving': (2,'Textile',5), 'PrivateStudy': (3,'Document',1),
    'MerchantShop': (4,'Document',5), 'TeaParlor': (2,'Meal',5),
    'InnGuestroom': (0,'Textile',9), 'Dining': (1,'Meal',9),
    'Warehouse': (4,'Document',9), 'Workshop': (5,'Textile',13),
    'StorageLoft': (6,'Textile',17), 'DockWorkroom': (5,'Textile',21),
    'AdminOffice': (3,'Document',13), 'Archive': (6,'Document',17),
    'AncestralHall': (7,'Document',21), 'ShrineChamber': (7,'Meal',13),
}
# In order: work surface, seating, daybed/chest, cupboard, console, screen.
# West bay only. Keep the centre 200 cm lane, whole opposite flight/landing
# bank and the first 220 cm from the door free even in the smallest kit.
PLANS = {
    'A': ((0,-245,-38,90),(1,-151,-46,-90),(2,-158,171,90),(5,-267,167,90)),
    'B': ((0,-196,235,0),(1,-188,143,180),(3,-262,-16,90),(4,-165,-36,90)),
    'C': ((0,-151,44,90),(1,-162,-81,0),(3,-201,249,0),(5,-267,23,90)),
    'D': ((0,-203,-61,180),(1,-252,25,180),(2,-158,161,90),(3,-263,157,90)),
}
# Ground task footprints beside, not below, the work grouping.
FOOT = {'A':(-151,42),'B':(-152,65),'C':(-160,165),'D':(-159,23)}
STOCK = {'A':(-260,64),'B':(-258,100),'C':(-247,155),'D':(-252,265)}


def stem(category, number):
    prefix = 'Int' if category in ('Furniture','Decor') else 'Trace'
    return f'SM_{prefix}_{category}_{number:02}'


def item(key, variant, pos, yaw, layer, parent='Ground'):
    return dict(id=key,variant=variant,offsetCm=list(pos),yawDeg=yaw,layer=layer,supportId=parent)


def on_top(table, key, variant, xy, layer='Incidental'):
    yaw = table['yawDeg']
    pos = sj.transform_cm((*xy,table['topCm']),table['offsetCm'],yaw)
    return item(key,variant,[int(v) for v in pos],yaw,layer,table['id'])


def primary(style, form, pos, yaw):
    variant = stem('Furniture',6*style+form+1)
    obj = item(f'F{form}',variant,(*pos,0),yaw,'Primary')
    obj['topCm'] = sj.OBJECTS['Furniture'][1][form][2]
    return obj


def template(purpose, layout):
    style,family,start = PURPOSES[purpose]
    n = 'ABCD'.index(layout)
    index = list(PURPOSES).index(purpose)
    plan = [primary(style,f,(x,y),yaw) for f,x,y,yaw in PLANS[layout]]
    if style==0 and layout in 'BC':
        # All sleeping layouts need a bed. Use the cabinet bay, not the passage.
        plan[2] = primary(style,2,(-244,-20),90) if layout=='B' else primary(style,2,(-198,238),0)
    table = plan[0]
    second = any(s==style for s,_,_ in list(PURPOSES.values())[:index])
    form = ((1,3,2,4) if not second else (5,4,0,1))[n]
    wide = family=='Textile' and n==2
    plan.append(on_top(table,'Tools',stem('Decor',style*6+form+1),(48 if wide else 37,17),'Functional'))
    plan.append(on_top(table,'Work',stem(family,start+n),(-24 if wide else -36,0)))
    if family=='Textile':
        companion = stem('Personal',start+n)
    elif family=='Meal':
        companion = stem('Ceramic',start+n)
    elif start<=16:
        companion = stem('Ceramic',16+start+n)
    else:
        companion = stem('Medicine',start-16+n)
    plan.append(on_top(table,'Use',companion,(48 if wide else 37,-20)))
    return dict(id=f'{purpose}_{layout}',purpose=purpose,layout=layout,items=plan,applications=[])


def task_family(lot, purpose):
    use = lot['use']
    if use in ('Apothecary','SpiceMerchant','IncenseShop','VotiveWorkshop','ShrineKitchen','BellKeeper'):
        return 'Medicine'
    if use in ('Tailor','TailorHome','NetMending','SailLoft','WeaverHome','RopeMaker','SilkShop','ArtisanHome'):
        return 'Personal'
    if use in ('NoodleHouse','SweetShop','TeaParlor','TeaMerchant','WineTavern','FishCuring','GrainDealer'):
        return 'Meal'
    if use in ('CeramicShop','GuestInn','PilgrimRest','ElderCourt','CourtyardDwelling','FamilyHouse'):
        return 'Ceramic'
    return 'Personal' if PURPOSES[purpose][1]=='Textile' else 'Document'


def landmark(space, style):
    # Narrow wall consoles at named stops do not occupy the centerpiece or
    # cross the local axial route. Keep door-side stands behind the swing.
    left,front,_,right,back,_ = space['clearBoxCm']
    x,y,_ = space['anchorCm']
    depth = back-front
    side = 1 if space['layout'] in ('LM_StorageBays','LM_MainHall','LM_Sanctuary') else -1
    u = side*(min(x-left,right-x)-39)
    v = min(78,depth//2-67) if front < -480 else 0
    table = primary(style,4,(u,v),-90*side)
    return [table,on_top(table,'Tools',stem('Decor',style*6+3),(36,0),'Functional')]


def apply_task(preset, app):
    base = app.get('furniture',preset['items'])
    result = []
    for obj in base:
        if obj['id']=='Use':
            obj = dict(obj,variant=app['useVariant'])
        if obj['id']=='Work' and app['additional'][0]['supportId']!='Ground':
            obj = on_top(base[0],'Work',obj['variant'],(-36,13))
        result.append(obj)
    return result+app['additional']


# Contact atlas: cup rings, spilled ink, cutting marks and loose grains belong
# on the working surface. Treads, drag scars and joint debris belong below it.
DESK_MARKS = (1,2,3,4,13,16,17,18,23,25,26,31,32)
FLOOR_MARKS = tuple(i for i in range(1,33) if i not in DESK_MARKS)


def contact_mark(preset, table, choice):
    if choice in DESK_MARKS and PURPOSES[preset['purpose']][1]!='Textile' and table['id']=='F0':
        return on_top(table,'Contact',stem('Wear',choice),(-36,-22))
    if choice in DESK_MARKS:
        choice = FLOOR_MARKS[choice%len(FLOOR_MARKS)]
    x,y = FOOT[preset['layout']]
    if table['id']!='F0':
        x,y,_ = table['offsetCm']
        y -= 105
    return item('Contact',stem('Wear',choice),(x,y,0),90 if table['id']!='F0' else 0,'Incidental')


def issue(preset, space, lot, state):
    """Allocate actual visible combinations without retries on load or tint keys."""
    counts, signatures = state
    layout = preset['layout']
    family = task_family(lot,space['purpose'])
    stamp = '|'.join(lot[k] for k in ('use','means','upkeep','detailId'))+'|'+space['detailId']
    seed = int.from_bytes(sha256(stamp.encode()).digest()[:4],'big')
    app = dict(spaceId=space['id'],detailId=space['detailId'],task=lot['use'],additional=[],
               shelteredInterior=space['layout']!='LM_BeaconDeck')
    if lot['kind']=='Landmark':
        app['furniture'] = landmark(space,PURPOSES[space['purpose']][0])
        table = app['furniture'][0]
        app['furniture'].append(on_top(table,'Use',stem('Personal',1),(-27,0)))
    else:
        table = preset['items'][0]
    original = preset['items'][-1]['variant']
    first = not counts[preset['id']] and 'furniture' not in app
    if first:
        counts[preset['id']] += 1
    for attempt in range(32):
        # A household's keepsake or trade sample and its own wear record.
        number = (counts[family]+attempt)%sj.OBJECTS[family][0]+1
        app['useVariant'] = original if first else stem(family,number)
        app['additional'] = [contact_mark(preset,table,(seed+attempt)%32+1)]
        if 'furniture' not in app and app['useVariant']==preset['items'][-2]['variant']:
            continue
        if not first and lot['means'] in ('Working','Merchant'):
            # A second work jar or open stock basket changes the service
            # grouping, not just the colour of a neighbor's table.
            form = 1 if lot['means']=='Working' else 2
            variant = stem('Decor',6*PURPOSES[preset['purpose']][0]+form)
            app['additional'].append(item('Stock',variant,(*STOCK[layout],0),0,'Functional'))
        signature = tuple(r['variant'] for r in apply_task(preset,app))
        if signature not in signatures:
            signatures.add(signature)
            counts[family] += int(not first)
            return app
    raise ValueError(f"{space['id']}: exhausted individual task combinations")


def envelope(obj,catalog):
    x,y,z = obj['offsetCm']
    w,d,h = catalog[obj['variant']]['spanCm']
    if obj['yawDeg']%180:
        w,d = d,w
    return (x-w/2,y-d/2,z,x+w/2,y+d/2,z+h)


def overlaps(a,b):
    return all(max(a[i],b[i]) < min(a[i+3],b[i+3])-.001 for i in range(3))


def validate(items,space,catalog):
    seen = {}
    box = [v-space['anchorCm'][i%3] for i,v in enumerate(space['clearBoxCm'])]
    if not {'Primary','Functional','Incidental'} <= {o['layer'] for o in items}:
        raise ValueError('incomplete room')
    for obj in items:
        key = space['id']+' '+obj['id']
        a = envelope(obj,catalog)
        if any(a[i]<box[i] or a[i+3]>box[i+3] for i in range(3)) or obj['id'] in seen:
            raise ValueError(f'{key}: outside room or duplicate: {a}')
        if a[0]<100 and a[3]>-100:
            raise ValueError(f'{key}: occupies centre corridor: {a}')
        if not space['layout'].startswith('LM_') and (a[3]>-100 or a[1]<box[1]+180):
            raise ValueError(f'{key}: stair or swing exclusion')
        for other,b in seen.items():
            if overlaps(a,b):
                raise ValueError(f'{key}: overlaps {other}: {a}, {b}')
        parent = obj['supportId']
        if parent!='Ground':
            b = seen[parent]
            if a[2]!=b[5] or any(a[i]<b[i]+1 or a[i+3]>b[i+3]-1 for i in (0,1)):
                raise ValueError(f'{key}: incomplete support: {a}, {b}')
        elif a[2]!=0:
            raise ValueError(f'{key}: off floor')
        seen[obj['id']] = a


def rooms():
    catalog = sj.load_catalog()
    layout = sj.load_layout()
    lots = {l['id']:l for l in layout['Lots'] if l['kind']!='OpenAir'}
    presets = {(p,l):template(p,l) for p in PURPOSES for l in 'ABCD'}
    counts,signatures,placed = Counter(),set(),set()
    occupied = defaultdict(list)
    for s in layout['Spaces']:
        lot = lots[s['buildingId']]
        layout_id = s['layout'] if lot['kind']=='Modular' else 'ABCD'[s['floor']%4]
        preset = presets[s['purpose'],layout_id]
        app = issue(preset,s,lot,(counts,signatures))
        items = apply_task(preset,app)
        validate(items,s,catalog)
        for obj in items:
            box = [v+s['anchorCm'][i%3] for i,v in enumerate(envelope(obj,catalog))]
            if any(overlaps(box,other) for other in occupied[lot['id']]):
                raise ValueError(f"{s['id']}: inter-room intersection")
            occupied[lot['id']].append(box)
        placed.update(o['variant'] for o in items)
        preset['applications'].append(app)
    required = {key for key,row in catalog.items() if row['artId'] in ('ART-026','ART-030')}
    if placed!=required or not all(counts[p['id']] for p in presets.values()):
        raise ValueError(f'Incomplete assignments: {sorted(required-placed)}')
    return list(presets.values())


@lru_cache(maxsize=1)
def assignments():
    return {app['spaceId']:apply_task(p,app) for p in sj.read_table(ROOMS) for app in p['applications']}


def furnished_rooms(space):
    """Fresh local records for ARCH-009: prefix IDs before joining the placement table."""
    return [dict(item,offsetCm=list(item['offsetCm'])) for item in assignments()[space['id']]]


def verify_staging():
    """Project Python --verify: independent FBX bearings and adjacent support graphs."""
    sys.path.insert(0,str(sj.ROOT))
    import numpy as np
    from tools.art.lint_art import inspect_fbx_extended, arrangement_signature, neighbor_pairs
    layout,catalog = sj.load_layout(),sj.load_catalog()
    if sorted(rooms(),key=lambda p:p['id'])!=sj.read_table(ROOMS):
        raise ValueError('stale room assignments')
    lots = {l['id']:l for l in layout['Lots'] if l['kind']!='OpenAir'}
    shapes,doors = defaultdict(list),defaultdict(list)
    for door in layout['Doors']:
        lot = lots[door['buildingId']]
        x,y,z = sj.local_cm(door['locationCm'],lot['centerCm'],lot['yawDeg'])
        rule = layout['DoorsIndex']['variants'][door['variant']]
        half = rule['clearWidthCm']/2
        reach = half*2 if door['variant']=='SingleHinged' else half
        slide = rule['slideDistanceCm']
        # Bounding rectangle over both signs of swing/slide plus camera escape.
        w = half+slide+7 if slide else half+reach*.27+46
        d = 52 if slide else reach+46
        doors[lot['id']].append((x-w,y-d,z,x+w,y+d,z+320))

    @lru_cache(maxsize=None)
    def bearing(key):
        ext = inspect_fbx_extended(sj.ROOT/catalog[key]['mesh'])
        vertices = np.array(ext.render_verts_m)*100
        if abs(vertices[:,2].min())>.001:
            raise ValueError(f'{key}: no floor contact')
        triangles = vertices[np.array(ext.render_polys)]
        top = catalog[key]['spanCm'][2]
        return triangles[np.all(abs(triangles[:,:,2]-top)<.001,axis=1),:,:2]

    probes = total = 0
    for space in layout['Spaces']:
        items = furnished_rooms(space)
        owner = space['buildingId']
        shapes[owner].append((space['floor'],arrangement_signature(items,catalog)))
        parents = {}
        for obj in items:
            total += 1
            bearing(obj['variant'])
            local = envelope(obj,catalog)
            box = [v+space['anchorCm'][i%3] for i,v in enumerate(local)]
            if any(overlaps(box,door) for door in doors[owner]):
                raise ValueError(f"{space['id']}: blocked door sweep")
            parents[obj['id']] = obj
            if obj['supportId']=='Ground':
                continue
            parent = parents[obj['supportId']]
            triangles = bearing(parent['variant'])
            # Probe all four corners against the actual upward planar top faces.
            edges = np.roll(triangles,-1,axis=1)-triangles
            for x in (local[0],local[3]):
                for y in (local[1],local[4]):
                    p = sj.local_cm((x,y,local[2]),parent['offsetCm'],parent['yawDeg'])
                    delta = np.array(p[:2])-triangles
                    cross = edges[:,:,0]*delta[:,:,1]-edges[:,:,1]*delta[:,:,0]
                    if not (cross>=-.001).all(axis=1).any():
                        raise ValueError(f"{space['id']}: unsupported {obj['id']} at {p}")
                    probes += 1
    pairs = neighbor_pairs(list(lots.values()))
    for a,b in pairs:
        if sorted(shapes[a])==sorted(shapes[b]):
            raise ValueError(f'{a}/{b}: duplicate neighboring arrangements')
    print(f'{bearing.cache_info().currsize} models, {total} items, {probes} FBX corner contacts, '
          f"{len(pairs)} neighbors, {len(layout['Doors'])} sweep envelopes: PASS")


def room_sheets(presets):
    import bpy
    from mathutils import Vector
    scene = fine.studio()
    scene.render.use_persistent_data = True
    scene.camera.location = (211,-148,165)
    scene.camera.rotation_euler = (Vector((-200,69,68))-scene.camera.location).to_track_quat('-Z','Y').to_euler()
    scene.camera.data.lens = 32
    catalog = sj.load_catalog()
    meshes = {}
    # A neutral dry inspection bay, not a substitute for the kit or packaged evidence.
    bpy.ops.mesh.primitive_plane_add(size=1100, location=(0,0,0))
    floor = bpy.context.object
    floor.data.materials.append(bpy.data.materials.new('FurnitureWoodWrapDry'))
    upper = '--upper' in sys.argv
    spaces = {s['id']:s for s in sj.load_layout()['Spaces']}
    for p in presets:
        objects = []
        app = next((a for a in p['applications'] if 'furniture' not in a and
                    (not upper or spaces[a['spaceId']]['floor']==1)),None)
        if app is None:
            continue  # No upper-floor instance of this preset in the frozen layout.
        z = spaces[app['spaceId']]['anchorCm'][2] if upper else 0
        scene.camera.location.z = z+165
        floor.location.z = z
        for o in apply_task(p,app):
            key = o['variant']
            if key not in meshes:
                row = catalog[key]
                meshes[key] = (make if row['artId']=='ART-026' else fine.make)(row).mesh()
            obj = fine.instance(meshes[key])
            objects.append(obj)
            obj.location = o['offsetCm']
            obj.location.z += z
            obj.rotation_euler.z = radians(o['yawDeg'])
        fine.shade()
        fine.render(scene,('UpperDry_' if upper else 'Room_')+p['id'])
        for obj in objects:
            bpy.data.objects.remove(obj,do_unlink=True)


def main():
    if '--verify' in sys.argv:
        verify_staging()
        return
    presets = rooms()
    if '--rooms' in sys.argv:
        requested = {p['id'] for p in presets}.intersection(sys.argv)
        room_sheets([p for p in presets if not requested or p['id'] in requested])
        return
    if '--sheets' not in sys.argv:
        pages = sj.write_table(ROOMS,presets)
        if sj.read_table(ROOMS)!=sorted(presets,key=lambda p:p['id']):
            raise ValueError('Room table readback differs')
        print(f'{len(presets)} templates, {len(assignments())} unique tasks, {pages} pages')
    if '--tables-only' not in sys.argv:
        fine.build_family('ART-026',make)


if __name__ == '__main__':
    main()
