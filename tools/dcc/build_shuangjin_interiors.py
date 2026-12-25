"""SJ022 ART-026. Blender -b -t 2 --factory-startup --python this_file.
Use -- --sheets for object studies, -- --rooms [--group] for room studies.
Use -- --assets SM_Int_Furniture_49 ... to export only the named models.

All item offsets are absolute cm in the space anchor frame, never relative to
support. For assembly call furnished_rooms(space) for resolved items including
the unique household task. See Rooms.json: each template has applications keyed
by spaceId, with the actual additions and substitutions, not random seeds.
"""
from collections import Counter, defaultdict
from functools import lru_cache
from hashlib import sha256
from math import ceil, floor, cos, exp, sin, pi, radians
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shuangjin_common as sj
import build_shuangjin_details as fine
from build_shuangjin_details import WOOD, JADE, BLUE, LINEN, BRASS, CLAY, IRON, INK, DISK, DISH, JAR

ROOMS = sj.ROOT/'Staging/City/Rooms/Rooms.json'
PREVIEW = sj.ROOT/'Saved/Previews/ARCH-005'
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
        # Proud bead under the apron; two stepped shoulders at the leg joints.
        m.block((0,i*(d/2-5.3),height-14),(w-17,1.5,1.7),WOOD,.24)
        for side in SIGNS:
            for j in range(2):
                m.block((side*(w/2-14+j*2),i*(d/2-7),height-17-j*3),
                        (11-4*j,3.8,3.2),WOOD,.4)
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


def tea_pair(m):
    """Two independently seated tea tables; preserve the gap even in collision."""
    for x in (-38,38):
        if x<0:
            m.spin((x,0,72),(74,80,6),DISK,WOOD,48)
            m.spin((x,0,0),(52,52,72),[(.98,0),(1,.06),(.86,.1),(.38,.18),
                   (.31,.25),(.25,.76),(.46,.88),(.85,.94),(.88,1)],WOOD,32)
            for z,radius in ((4,25),(15,8),(57,8),(68,22)):
                m.hoop((x,0,z),(radius,)*2,.85,BRASS)
            m.spin((x,0,69),(65,71,4),DISK,WOOD,40)
            m.hoop((x,0,74),(36.8,39.8),.42,BRASS)
        else:
            m.block((x,0,72),(74,76,6),WOOD,1)
            for i in SIGNS:
                for j in SIGNS:
                    m.block((x+i*29,j*30,0),(6,6,72))
                    m.block((x+i*29,j*30,2),(6.6,6.6,4),11)
                for z in (18,63):
                    m.block((x+i*29,0,z),(4,60,5))
                    m.block((x,i*30,z),(58,4,5))
                m.block((x,i*30,68),(58,5,4))
                m.block((x+i*29,0,68),(5,60,4))
        m.hulls.append(((x,0,0),(74,80 if x<0 else 76,78)))


def table(m,style):
    if style==2:
        return tea_pair(m)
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
        m.spin((0,0,h*.8),(w*.85,d*.85,h*.075),DISK,WOOD,32)
        m.hoop((0,0,h*.83),(w*.425,d*.425),.72,BRASS)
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
        # Break the old repeated jar grid with stacked bowls, narrow-necked
        # flasks and lidded caddies. Each piece sits on a turned foot ring.
        course = round((z-12)/step) + (2 if x>0 else 0) + style
        flask = [(.56,0),(.61,.06),(.85,.16),(1,.36),(.88,.62),(.37,.76),(.32,.94),(.46,1)]
        for j in range(3):
            u = x+16*(j-1)
            y = -10+4*((j+course)%3)
            glaze = (JADE,1,3,JADE,CLAY)[(course+j)%5]
            if (j+course)%3 == 0:
                for k in range(2+course%2):
                    m.spin((u,y,z+3.2*k),(15,15,7),DISH,glaze,12)
            elif (j+course)%3 == 1:
                m.spin((u,y,z),(13,13,step*.72),flask,glaze,16)
            else:
                h = step*.44
                m.spin((u,y,z),(15,15,h),JAR,glaze,12)
                m.spin((u,y,z+h),(10,10,3),[(1,0),(.9,.4),(.21,.7),(.26,1)],9,12)
    elif style==6:
        for j in range(5):
            u = x+9*(j-2)
            m.cord([(u,-18,z+4.5),(u,16,z+4.5)],4.5,4,16)
            m.cord([(u,-20,z+4.5),(u,-18,z+4.5)],1.9,11)
            m.cord([(u,-11,z+4.5),(u,-8,z+4.5)],4.65,7,16)
        m.block((x,0,z+9),(41,32,5),6)
    elif style==4:
        # Two tiers of tied tea cargo and a slatted chest with bronze catches.
        for j in range(2):
            base = z+24*j
            m.block((x,0,base),(45,35,21),10 if j else WOOD)
            m.block((x,0,base+21),(47,36,3))
            for s in SIGNS:
                m.block((x+s*14,0,base),(3,36,24),9)
            m.block((x,-18,base+16),(7,2,7),BRASS)
    elif style==5:
        # Six cubbies. Keep the bolt ends visible under the near folds,
        # with the undyed stock and the tied order on separate shelves.
        rack = 2*(round((z-12)/step)-1)+int(x>0)
        if rack in (1,4):
            for j in range(2):
                textile = (LINEN,BLUE) if rack==1 else (7,LINEN)
                fine.fold(m,(x+j*2,-j*4,z+11*j-.35),(46-j*6,32,12),textile[j],3+j+rack)
            if rack==4:
                for side in SIGNS:
                    u = x+13*side
                    m.cord([(u,-16,z),(u,-17,z+10),(u,-21,z+12),
                            (u,-21,z+21),(u,-16,z+23),(u,10,z+23),(u,13,z+19)],.82,9)
        else:
            count = (4,0,3,4,0,3)[rack]
            r = 22/count
            for j in range(count):
                u = x+2*r*(j-(count-1)/2)
                lip = -18+(j*3+rack)%5
                tile = (BLUE,LINEN,7,JADE,4,BLUE)[(j+rack)%6]
                m.cord([(u,lip,z+r),(u,17,z+r)],r,tile,16)
                m.cord([(u,lip-1.8,z+r),(u,lip,z+r)],r*.35,9)
            fine.fold(m,(x,-1,z+2*r-.4),(44,33,12),(BLUE,7,LINEN)[rack%3],rack)
    elif style==3:
        for j in range(3):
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
            if style==0 or i==0:
                drawer(m,(x,0,z),(w/2-10,d-8,step-4),BRASS)
            else:
                shelf_load(m,style,x,z,step)
    m.hulls.append(((0,0,0),m.size))


def counter(m):
    """5B: closed walnut server, recessed field panels on both long faces."""
    w,d,h = m.size
    m.block((0,0,0),(w-3,d-3,7),WOOD,.9)
    m.block((0,0,7),(w-9,d-10,h-14))
    for side in SIGNS:
        x = side*(w/2-6)
        m.block((x,0,7),(4,d-4,h-14))
        y = side*(d/2-4)
        for z in (7,h-15):
            m.block((0,y,z),(w-7,5,7))
            m.block((0,y+side*2.5,z+2),(w-8,1.1,2),WOOD,.35)
        for i in range(4):
            u = (i/3-.5)*(w-14)
            m.block((u,y,13),(6,6,h-27))
            for z in (16,h-19):
                m.cord([(u,y,z),(u,y+side*3.2,z)],.88,11,12)
        for i in range(3):
            length = (w-14)/3-6
            u = (i-1)*(length+6)
            for j in (-1,0,1):
                m.block((u+j*length/3,y,14),(length/3-.25,2.5,h-29),WOOD,.28)
            for z in (14,h-17):
                m.block((u,y+side,z),(length,2,2),WOOD,.4)
        for j in SIGNS:
            m.block((x,j*(d/2-3),3),(6,2.1,6),BRASS)
    m.block((0,0,h-8),(w-2,d-2,3))
    m.block((0,0,h-5),(w,d,5),WOOD,.9)
    m.hulls.append(((0,0,0),m.size))


def console(m,style):
    if style == 4:
        return counter(m)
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


def folded_screen(m,style):
    # Zig-zag leaves meet on brass pivots. Sample successive quarters of the
    # inherited panorama so the horizon reads continuously across the folds.
    for i in range(4):
        x = (i-1.5)*35
        slope = (-1)**i * (.66 if style!=3 else -.66)
        start = len(m.verts)
        rail = {0:17,2:33,3:22,7:43}[style]
        m.block((0,0,rail),(32,2,167-rail),INK-i)
        if rail>17:
            m.block((0,0,17),(32,3,rail-17))
            for j in range(style+1):
                m.block(((j-style/2)*28/(style+1),-1.5,18),(1.2,1,rail-19),TRIM[style])
        for z in (8,167):
            m.block((0,0,z),(35,4,9))
            m.block((0,-2,z+3),(27,.65,2),11)
        for s in SIGNS:
            m.block((s*16.5,0,0),(2.4,4,176))
            for z in (27,135):
                m.block((s*16.5,-2,z),(2,.7,10),BRASS)
                m.spin((s*17,0,z),(2.2,2.2,10),DISK,BRASS,12)
        for j in range(start,len(m.verts)):
            u,v,z = m.verts[j]
            m.verts[j] = (x+u,v+slope*u,z)
    m.hulls.append(((0,0,0),m.size))


def hall_stand(m):
    """Freestanding ceremonial practice rack with alternating wrapped staves."""
    m.block((0,0,0),(140,34,9))
    for x in (-63,63):
        m.block((x,0,9),(8,12,131))
        m.block((x,0,135),(10,15,8),BRASS)
    for z in (23,109):
        m.block((0,5,z),(126,5,9))
        m.block((0,2,z+3),(114,2,3),11)
    for i in range(7):
        x = (i-3)*16
        h = 167-8*abs(i)
        m.spin((x,-2,9),(7,7,h),DISK,9,16)
        m.spin((x,-2,70),(8,8,31),DISK,BLUE if i%2 else IRON,16)
        for z in (13,68,101,h+4):
            m.spin((x,-2,z),(8,8,4),DISK,BRASS,16)
    m.hulls.append(((0,0,0),m.size))


def partition(m,style):
    if style in (0,2,3,7):
        folded_screen(m,style)
        return
    if style==5:
        return hall_stand(m)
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


def tea_service(m):
    m.block((0,0,0),(48,35,1.5),WOOD,1)
    for s in SIGNS:
        m.block((s*23,0,1.5),(2,35,1.5),11)
        m.block((0,s*17,1.5),(44,1,1.5),11)
    for x in (-14,0,14):
        m.spin((x,-8,1.5),(10,10,6),DISH,JADE)
        m.spin((x,-8,6),(8,8,.24),DISK,CLAY)
    m.spin((0,7,1.5),(15,14,9),JAR,JADE,32)
    m.spin((0,7,10.5),(9,9,1.5),[(1,0),(.8,.35),(.24,.5),(.3,1)],BRASS)
    m.cord([(-6,7,4),(-10,7,4),(-12,7,8),(-10,7,10),(-4,7,9)],.9,JADE)
    m.cord([(5,7,5),(9,7,6),(11,7,9),(13,7,10)],1.4,JADE)


def balance(m):
    m.block((0,0,0),(64,14,3))
    m.spin((0,0,3),(8,8,45),[(1,0),(.4,.2),(.4,.92),(.6,.94),(.3,1)],BRASS)
    m.block((0,0,42),(51,3,3),11)
    for x in (-23,23):
        m.spin((x,0,12),(16,14,4),DISH,BRASS)
        for i in range(3):
            a = i*2*pi/3
            m.cord([(x+7*cos(a),6*sin(a),15.8),(x,0,42)],.21,IRON)
    for j in range(3):
        m.spin((7+j*5,0,3),(4,4,4+j),[(1,0),(1,.65),(.55,.8),(.46,1)],BRASS)


def counting_frame(m):
    m.block((0,0,0),(48,35,2))
    for s in SIGNS:
        m.block((s*23,0,2),(2,35,8))
        m.block((0,s*16,2),(44,3,8))
    m.block((0,5,2),(44,2,10),11)
    for j in range(11):
        x = 4*(j-5)
        m.cord([(x,-15,6),(x,15,6)],.46,9)
        for i in range(6):
            y = 8+i%2*3 if i>3 else -13+i*3+(5 if i>=j%4 else 0)
            m.cord([(x,y-1.23,6),(x,y+1.23,6)],1.78,BRASS if j%4==1 else IRON,12)


def ritual(m,number):
    if number==46:
        m.block((0,0,0),(64,14,4))
        for x,h in ((-20,32),(0,44),(20,32)):
            m.block((x,0,4),(16,6,h))
            m.block((x,-3,9),(11,1,h-9),BRASS)
            m.block((x,-4,11),(8,1,h-13),9)
        return
    w,d,h = m.size
    m.spin((0,0,0),(w*.8,d*.8,6),DISK,WOOD)
    m.spin((0,0,6),(w*.72,d*.72,7),[(1,0),(.45,.39),(.4,1)],BRASS)
    if number==45:
        m.spin((0,0,13),(21,21,4),DISH,BRASS)
        m.spin((0,0,14),(7,7,20),DISK,LINEN)
        m.cord([(0,0,34),(.25,0,35)],.28,11)
    else:
        m.spin((0,0,13),(26,24,15),[(.41,0),(.96,.26),(1,.6),(.78,.94),(.91,1),(.82,1),(.76,.77)],BRASS)
        for s in SIGNS:
            m.hoop((s*13,0,25),(4,6),1,BRASS,True)
        for x in (-4,0,4):
            m.cord([(x,0,24),(1.4*x,0,h-abs(x))],.32,9)


def kettle(m):
    """Iron tea stove and raised swing bail, with an openwork ember throat."""
    m.block((0,0,0),(27,24,2),WOOD,.45)
    m.spin((0,0,2),(22,22,9),[(.79,0),(.88,.1),(.72,.35),(.94,.89),(1,1)],IRON,32)
    m.spin((0,0,11),(18,18,3),DISK,CLAY)
    for i in range(8):
        a = i*pi/4
        m.block((9*cos(a),9*sin(a),10),(2,2,5),IRON)
    m.spin((0,0,14),(25,25,15),[(.6,0),(.78,.06),(.96,.23),(1,.5),(.94,.74),(.73,.92),(.7,1)],BRASS,40)
    m.spin((0,0,29),(18,18,4),[(1,0),(.96,.22),(.74,.49),(.23,.58),(.15,.8),(.26,1)],IRON,32)
    m.cord([(-9,0,21),(-14,0,22),(-17,0,27),(-20,0,28)],2.1,BRASS,16)
    for side in SIGNS:
        m.hoop((side*10,0,27),(2.1,3),.65,IRON,True)
        m.spin((side*7,-6,11),(2,2,3),DISK,3,12)
    m.cord([(10.6*cos(i*pi/24),0,29+12*sin(i*pi/24)) for i in range(25)],.84,IRON,12)
    m.cord([(10.6*cos(i*pi/24),0,29+12*sin(i*pi/24)) for i in range(9,16)],1.2,WOOD,12)


def special_decor(m,number):
    w,d,h = m.size
    if number==1:
        for z in (0,32):
            m.block((0,0,z),(w,d,4))
            m.block((0,0,z+1),(w+.4,d+.4,1.4),BRASS)
        m.block((0,0,4),(26,20,28),5)
        for s in SIGNS:
            for x in (-13,0,13):
                m.block((x,s*10,4),(2,2,28))
        m.hoop((0,0,36),(7,6),.8,BRASS,True)
    elif number in (7,31):
        barrel = number==31
        for i in range(3):
            z = i*h/3
            m.spin((0,0,z),(w,d,h/3),DISK,WOOD if barrel else 9,32)
            m.hoop((0,0,z+2),(w/2,d/2),.65,IRON if barrel else 11)
        if not barrel:
            m.cord([(-5,0,h),(-4,0,h+3),(4,0,h+3),(5,0,h)],1,WOOD)
    elif number==13:
        kettle(m)
    elif number==17:
        tea_service(m)
    elif number==22:
        m.block((0,0,0),(w,d,4))
        for i in range(6):
            x = 10*i-25
            m.spin((x,0,4),(8,8,44-4*(i%3)),DISK,4)
            m.spin((x,0,20),(9,9,3),DISK,BLUE)
        for side in SIGNS:
            m.block((side*30,0,4),(3,10,23))
            m.block((0,side*5,14),(62,2,4))
    elif number==23:
        m.block((0,0,0),(48,35,2))
        m.spin((-8,3,2),(24,20,6),[(.9,0),(1,.3),(.98,1),(.77,1),(.73,.5)],IRON,32)
        m.spin((13,6,2),(10,10,10),JAR,BRASS)
        for y in (-13,-10):
            m.cord([(-17,y,3),(10,y,3)],1,9)
            m.cord([(10,y,3),(15,y,3)],1,IRON)
    elif number==28:
        balance(m)
    elif number==29:
        counting_frame(m)
    elif number==37:
        m.spin((0,0,0),m.size,[(.76,0),(.95,.12),(1,.38),(.96,.63),(.4,.85),(.35,.92),(.6,1)],8,32,.064)
        m.hoop((0,0,37),(6,5),.9,IRON)
    else:
        ritual(m,number)


def decor(m,style,form):
    w,d,h = m.size
    number = 6*style+form+1
    if number in (1,7,13,17,22,23,28,29,31,37,43,45,46):
        special_decor(m,number)
    elif form==0:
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


def _drop_pull(m, x, y, z, metal):
    """Hinged ring hanging from a pin through a small scalloped backplate."""
    for dx, dz, w, h in ((0,0,6.4,4.8),(0,2.6,3.7,1.4),(0,-2.6,3.7,1.4)):
        m.block((x+dx,y-.22,z+dz-h/2),(w,.62,h),metal,.21)
    for dx in (-2.28,2.28):
        m.cord([(x+dx,y-.4,z),(x+dx,y-.78,z)],.39,11)
    m.cord([(x,y-.38,z),(x,y-2.05,z)],.71,metal,12)
    m.hoop((x,y-1.55,z-2.92),(3.32,3.28),.43,metal,True)


def canal_case(m, folios):
    """Low camphor drawers and a taller sideboard for the bookbinder's case."""
    w,d,h = m.size
    # The front is -Y. Leave both ends of the eased top clear for trays.
    leg, side = w/2-6.5, d/2-6
    front = -side-2.2
    metal = IRON if folios else BRASS
    m.block((0,0,h-4),(w,d,4),WOOD,.88)
    m.block((0,0,h-5.6),(w-3.7,d-3.8,1.8),WOOD,.32)
    m.block((0,0,h-7.8),(w-7,d-7,2.4),WOOD,.42)
    # Shoe, stile, shoulder, end frame and pegged tenons. Inset the end
    # panels so the rails cast a real reveal when viewed along the bed.
    for s in SIGNS:
        x = s*leg
        for t in SIGNS:
            y = t*side
            m.block((x,y,0),(5.6,5.6,2.8),metal,.45)
            m.block((x,y,2.3),(5.2,5.2,h-9.5),WOOD,.56)
            m.block((x,y,6),(6.6,6.6,3.9),WOOD,.57)
            m.block((x,y,h-12),(6.6,6.6,4.5),WOOD,.43)
            for z in (11.8,h-15.6):
                m.cord([(x,y+2.25*t,z),(x,y+2.78*t,z)],.82,11,10)
        m.block((x-s*1.2,0,12),(2.3,2*side-4,h-21),WOOD,.48)
        for z in (10,h-14):
            m.block((x,0,z),(4,2*side-4,5),WOOD)
        m.block((0,s*side,9),(2*leg-4,4.1,5.2),WOOD)
    m.block((0,side-1.2,13),(2*leg,2.2,h-20))
    m.block((0,0,12),(2*leg,2*side,3.6))
    width = 2*leg-5
    if folios:
        # Two shelves at left. Each wrapper folds around a stack of paper
        # with the spine sewn at its outer end, and the lower one lies ajar.
        m.block((0,0,15),(3.6,2*side,h-22))
        m.block((-width/4,0,38),(width/2,2*side,3.1))
        for i,(z,x,y,tw) in enumerate(((15.5,-24,-2,37),(22.1,-25,0,36),
                                        (41,-25,1,39),(47.6,-26,-2,35),(54.2,-23,0,36))):
            cover = (BLUE,11,JADE,11,BLUE)[i]
            m.block((x,y,z+.65),(tw-1,32,5.35),LINEN)
            for dz in (0,5.9):
                m.block((x,y,z+dz),(tw,33,.8),cover,.23)
            m.block((x-tw/2+.54,y,z),(.98,33,6.7),cover,.28)
            for u in (-.27,.27):
                m.block((x+tw*u,y-16.5,z),(.93,1,6.7),11,.2)
                m.block((x+tw*u,y,z+6.46),(.93,33,.3),11,.1)
        # Framed slatted door on the other half with visible trays behind it.
        cx = width/4+1
        leaf = width/2-2.5
        for s in SIGNS:
            m.block((cx+s*(leaf/2-2.3),front+1.5,15.4),(4.2,3.1,h-23.7))
        for z in (15.4,h-13.8):
            m.block((cx,front+1.65,z),(leaf-7,2.8,5.6))
        for j in range(9):
            m.block((cx,front+2,21+j*4.65),(leaf-7.2,2.1,3.35),WOOD,.5)
        for z in (22,54):
            m.block((width/2-3.4,front-.23,z),(8,.92,3.5),metal)
            m.cord([(width/2,front-.6,z-.4),(width/2,front-.6,z+4)],.91,metal,12)
        _drop_pull(m,4.4,front,46,BRASS)
    else:
        # Freshly folded linen sits on the through shelf below three drawers.
        fine.fold(m,(-15,0,15.35),(51,36,6.9),LINEN,0)
        fine.fold(m,(-13,-1,21.7),(44,32,5.9),BLUE,2)
        m.block((0,0,29.4),(width+1,2*side+2,2.6))
        m.block((0,0,43.5),(width,2*side+1,1.7))
        m.block((0,0,44.6),(2.3,2*side+1,10.8))
        for x,z,span in ((0,32,width-1),(-width/4-.6,45.3,width/2-2),
                         (width/4+.6,45.3,width/2-2)):
            height = 10.9 if not x else 9.5
            m.block((x,0,z),(span-1,2*side-3,height))
            m.block((x,front+1.6,z),(span,3.4,height),WOOD,.65)
            m.block((x,front-.32,z+1.15),(span-3,.88,height-2.3),WOOD,.33)
            for dx in ((-27,27) if not x else (0,)):
                _drop_pull(m,x+dx,front-.73,z+height*.65,metal)
    m.hulls.append(((0,0,0),m.size))


def _rice(m):
    """A higher bank next to the divider and a shallow hollow under the scoop."""
    def level(x,y):
        bank = 6.35*exp(-((x+22)**2+(y-10)**2)/380)
        hollow = 1.3*exp(-((x+48)**2+(y-1)**2)/155)
        fill = 81.6 + bank - hollow + .35*sin(x*.24+y*.08) + .16*cos(y*.56-x*.19)
        radius = ((x+48)/12)**2 + ((y-1)/10)**2
        return min(fill, 81.25 + 2.1*max(0, radius-1.05))

    # Tile a small ungarnished corner of the household rice plate over the
    # undulating top. Shared UV edges alternate direction within the atlas.
    rings, uv = [], {}
    first = len(m.faces)
    for i in range(29):
        x = -75.4 + i*2.6
        ring = [(x,-31.5,15.8),(x,31.5,15.8)]
        for j in range(25):
            y = 31.5 - j*2.625
            uv[len(m.verts)+i*27+len(ring)] = (
                .269 + .054*(i%2) + .007*sin(23*i+7*j),
                .229 - .054*(j%2) + .007*cos(31*j+5*i))
            ring.append((x,y,level(x,y)))
        rings.append(ring)
    m.loft(rings,13)
    for k in range(first,len(m.faces)):
        if all(v in uv for v in m.faces[k]):
            m.face_uvs[k] = [uv[v] for v in m.faces[k]]
    # Deterministic long kernels, buried halfway in the bed. Avoid a regular
    # grid or one direction of grain at the conspicuous edge of the scoop.
    for i in range(305):
        x,y = -39+34*sin(i*16.89+.35), 29*sin(i*51.34+2.1)
        if -61 < x < -35 and -11 < y < 12:
            continue
        z = level(x,y)
        a = i*2.4
        rings = []
        for r,dz in ((.9,-.37),(1,.14),(.4,.35)):
            ring = []
            for j in range(5):
                u = .72*r*cos(j*2*pi/5)
                v = .31*r*sin(j*2*pi/5)
                ring.append((x+u*cos(a)-v*sin(a), y+u*sin(a)+v*cos(a), z+dz))
            rings.append(ring)
        m.loft(rings, 4 if i%5 else 6)


def grain_coffer(m):
    """Raised dry bin with a measuring lid and the scoop left in the rice."""
    w,d,h = m.size
    # Short shod legs lift the grain above the damp boards. Each half has
    # a recessed stave panel bounded by uprights and iron strapwork.
    for x in (-78, 0, 78):
        for s in SIGNS:
            y = s*34
            m.block((x,y,0),(9,9,4),IRON)
            m.block((x,y,3),(8,8,h-10))
            m.block((x,y,9),(9.6,9.6,4))
            for z in (16,74):
                m.block((x,y+s*4,z),(7,1.4,9),IRON,.33)
                for j in (2,7):
                    m.cord([(x,y+s*4,z+j),(x,y+s*5.2,z+j)],.83,BRASS,10)
        m.block((x,0,13),(5.9,66,h-18))
    m.block((0,0,11),(w-7,d-7,5))
    for s in SIGNS:
        for x in (-39,39):
            for j in range(5):
                m.block((x,s*34,16+j*14),(71,5.7,14.1),WOOD,.44)
        for z in (15,78):
            m.block((0,s*37,z),(162,1.8,3.4),IRON,.3)
        m.block((0,s*36,85),(w,8,6),WOOD,.8)
        m.block((s*80,0,85),(8,d-14.5,5.6),WOOD,.6)
        for z in (16,76):
            m.block((s*81,0,z),(1.8,d-9,4),IRON,.36)
    # Thick raised lid over the right-hand bin. The central Top socket
    # lands just inside its eased edge. The open well is reserved for rice.
    m.block((0,0,85),(8,67,6))
    m.block((39.5,0,91),(85,78,h-91),WOOD,.62)
    for x in (5,74):
        m.block((x,-39,91.3),(8,1,3.6),BRASS,.14)
        for dx in (-2.6,2.6):
            m.cord([(x+dx,-39,93),(x+dx,-39.81,93)],.47,IRON)
    m.block((39,-37.5,72),(11,2.4,12),WOOD)
    _drop_pull(m,39,-38.62,78,BRASS)
    _rice(m)
    # Bentwood scoop, open at the lip. The handle and ferrule run back
    # toward the rim at the serving side of the bin.
    m.spin((-48,1,80.9),(24,20,6),
           [(.76,0),(.88,.11),(1,.96),(.97,1),(.89,.97),(.79,.28),(.6,.2)],WOOD,32)
    m.hoop((-48,1,85.6),(11.8,9.8),.45,BRASS)
    for i in range(8):
        x,y = -48+4.5*sin(i*2.1), 1+3.1*cos(i*1.37)
        m.spin((x,y,82),(1.2,.62,.56),[(.72,0),(1,.48),(.56,1)],4,5)
    m.cord([(-40,-5,83),(-35,-9,85),(-19,-21,89),(-15,-24,89.6)],1.58,WOOD,12)
    m.cord([(-38,-6.6,83.8),(-35,-9,85)],1.86,IRON,12)
    m.hulls.append(((0,0,0),m.size))


def make(row):
    from regions.shuangjin.d1 import keel_tools, keel_trades
    from regions.shuangjin.d2 import canework, cartway_goods

    style, form = divmod(int(row['id'][-2:])-1,6)
    m = fine.Craft(row)
    if row['category'] in ('Weaving', 'SilkShop'):
        from regions.shuangjin.d5 import silk_shop, weaving
        studio = weaving if row['category'] == 'Weaving' else silk_shop
        studio.make_article(m)
        return m.finish()
    if row['category'] == 'CrestCraft':
        from regions.shuangjin.d6.crest_craft import make_article
        make_article(m)
        return m.finish()
    if row['category']=='Atelier':
        from regions.shuangjin.d4.atelier import build
        build(m, int(row['id'][-2:]))
        return m.finish()
    if row['category']=='Registry':
        number = int(row['id'][-2:])
        if number <= 9:
            from regions.shuangjin.d3.registry import PIECES
            PIECES[number-1](m)
        elif number <= 23:
            from regions.shuangjin.d3.rim_trades import EAST_GUILD
            EAST_GUILD[number](m)
        else:
            from regions.shuangjin.d3.broker_counters import build
            build(m, number)
        return m.finish()
    for collection in (canework,cartway_goods,keel_tools,keel_trades):
        if row['id'] in collection.BUILDERS:
            collection.BUILDERS[row['id']](m)
            return m.finish()
    if row['id'] in ('SM_Int_Furniture_49','SM_Int_Furniture_50'):
        canal_case(m, row['id']=='SM_Int_Furniture_50')
        return m.finish()
    if row['id']=='SM_Int_Furniture_51':
        grain_coffer(m)
        return m.finish()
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
    if row['category']=='Decor':
        # Fit a low rebated display foot to the actual object, including
        # handles and the support above. Keep the floor and Top socket fixed.
        (left,right),(front,back),(bottom,_) = fine.bounds_of(m.verts)
        cx,cy = (left+right)/2,(front+back)/2
        w,d = right-left,back-front
        if row['id']==model('D13'):
            cx,w = 0,27
        m.block((cx,cy,bottom-1.3),(w*.88,d*.91,1.4),WOOD,.25)
        for side in SIGNS:
            m.block((cx,cy+side*d*.44,bottom-1),(w*.81,.65,.56),BRASS,.10)
    elif form in (2,3,5):
        # Inset peg heads in the visible rails and split chest lids.
        for a,b,_,_ in list(m.parts):
            (x0,x1),(y0,y1),(z0,z1) = fine.bounds_of(m.verts[a:b])
            if x1-x0>45 and 4<=z1-z0<=9 and y0<0 and y1-y0>3:
                for x in (x0+5,x1-5):
                    z = (z0+z1)/2
                    m.cord([(x,y0+.3,z),(x,y0-.26,z)],.84,11,12)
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
# Canonical compact bay: wall bench, rear return, service island, front counter.
# fit_bay() seats these commissions against the v3 entry and stair reserves.
PLANS = {
    'A': ((0,-250,-40,90),(1,-162,-50,-90),(2,-173,176,90),(5,-269,190,90)),
    'B': ((0,-211,250,0),(1,-180,152,180),(3,-266,-17,90),(4,-165,-36,90)),
    'C': ((0,-167,46,90),(1,-166,-79,0),(3,-211,253,0),(5,-269,28,90)),
    'D': ((0,-212,-64,180),(1,-254,25,180),(2,-175,172,90),(3,-263,157,90)),
}
FOOT = {'A':(-166,44),'B':(-164,72),'C':(-165,165),'D':(-166,23)}
STOCK = {'A':(-259,75),'B':(-254,99),'C':(-258,155),'D':(-258,265)}
# Floor stock, small evidence of use, and the service return in layout B.
PROVISIONS = {
    'Bedroom': (2,'P3',1), 'Kitchen': (7,'C1',8),
    'FamilyLiving': (14,'C9',17), 'PrivateStudy': (20,'M1',22),
    'MerchantShop': (25,'M5',29), 'TeaParlor': (13,'C17',17),
    'InnGuestroom': (6,'C1',1), 'Dining': (8,'C9',11),
    'Warehouse': (31,'M13',30), 'Workshop': (32,'P15',1),
    'StorageLoft': (37,'P19',38), 'DockWorkroom': (31,'P23',32),
    'AdminOffice': (24,'M9',23), 'Archive': (42,'M17',22),
    'AncestralHall': (44,'C25',46), 'ShrineChamber': (43,'C9',45),
}
CATEGORIES = dict(F='Furniture',R='Registry',A='Atelier',D='Decor',C='Ceramic',B='Document',T='Textile',
                  P='Personal',E='Meal',M='Medicine',W='Wear')


def model(code):
    return stem(CATEGORIES[code[0]],int(code[1:]))


def stem(category, number):
    prefix = 'Int' if category in ('Furniture','Decor','Registry','Atelier','Weaving','SilkShop','CrestCraft') else 'Trace'
    return f'SM_{prefix}_{category}_{number:02}'


def item(key, variant, pos, yaw, layer, parent='Ground'):
    return dict(id=key,variant=variant,offsetCm=list(pos),yawDeg=yaw,layer=layer,supportId=parent)


def on_top(table, key, variant, xy, layer='Incidental'):
    yaw = table['yawDeg']
    pos = sj.transform_cm((*xy,table['topCm']),table['offsetCm'],yaw)
    return item(key,variant,[int(v) for v in pos],yaw,layer,table['id'])


class FittedRoom:
    """Compose a room in kit coordinates and its smaller objects in support coordinates."""

    def __init__(self, lot, catalog):
        self.lot = lot
        self.catalog = catalog
        self.items = []

    def place(self, key, code, x, y, yaw=0, layer='Primary'):
        row = item(key, model(code), (x, y, 0), yaw, layer)
        self.items.append(row)
        return row

    def on(self, support, key, code, x, y, layer='Incidental'):
        top = dict(support, topCm=self.catalog[support['variant']]['spanCm'][2])
        self.items.append(on_top(top, key, model(code), (x, y), layer))

    def lamp(self):
        trade_lamp(self.lot, self.items)


def furnished_station(catalog, key, code, xy, yaw, *articles):
    """One ground piece and its named articles, specified in tabletop space."""
    base = item(key, model(code), (*xy,0), yaw, 'Primary')
    top = dict(base, topCm=catalog[base['variant']]['spanCm'][2])
    yield base
    for name, prop, u, v in articles:
        layer = 'Functional' if prop.startswith('D') else 'Incidental'
        yield on_top(top, name, model(prop), (u,v), layer)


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
        plan[2] = primary(style,2,(-246,-20),90) if layout=='B' else primary(style,2,(-254,20),90)
        if layout=='C':
            plan[3] = primary(style,5,(-211,250),0)
    table = plan[0]
    if purpose in ('FamilyLiving','Dining'):
        table['variant'] = model('F1' if purpose=='FamilyLiving' else 'F37')
    if layout in 'AD' and purpose=='AdminOffice':
        plan[2] = primary(6,2,(-174,175),90)
    if purpose=='Warehouse' and layout=='A':
        plan[3] = primary(style,3,(-269,190),90)
    if purpose in ('Workshop','DockWorkroom') and layout in 'AC':
        plan[3]['variant'] = model('F12')
    stock,trace,side = PROVISIONS[purpose]
    if layout in 'AD':
        # The joins between individual chest lids aren't bearing surfaces.
        # Set stock over the center of a lid, not the nominal mesh center.
        lids = {
            'Kitchen': (54,'D8','C18'), 'Dining': (49,'D11','E2'),
            'MerchantShop': (47,'D30','D25'), 'Warehouse': (47,'D37','D31'),
            'Workshop': (63,'D6','T4'), 'DockWorkroom': (63,'D31','T12'),
            'StorageLoft': (71,'D37','T4'), 'Archive': (71,'B17','B18'),
            'AdminOffice': (71,'B14','B13'),
        }
        if purpose in lids:
            u,left,right = lids[purpose]
            plan.extend((on_top(plan[2],'Reserve',model(left),(-u,7),'Functional'),
                         on_top(plan[2],'Pending',model(right),(u,-10))))
    if purpose=='TeaParlor':
        stock = (18,13,13,14)[n]
    plan.append(item('Stock',stem('Decor',stock),(*STOCK[layout],0),0,'Functional'))
    if layout=='B':
        plan.append(on_top(plan[3],'Return',stem('Decor',side),(0,0),'Functional'))
    second = any(s==style for s,_,_ in list(PURPOSES.values())[:index])
    form = ((1,3,2,4) if not second else (5,4,0,1))[n]
    wide = family=='Textile' and n==2
    paired = purpose=='TeaParlor'
    tool = 17 if paired else style*6+form+1
    plan.append(on_top(table,'Service' if style==7 else 'Tools',stem('Decor',tool),
                       (48 if wide else 38,16 if paired else 17),'Functional'))
    if style==7:
        plan.append(on_top(table,'Tools',model('D43'),(-1,-17),'Functional'))
    if paired:
        plan.append(on_top(table,'Tea',model('C25'),(-38,-23)))
    point = (25,-18) if wide else (-38,23) if paired else (-62,27)
    plan.append(on_top(table,'AtHand',model('C1' if wide else trace),point))
    plan.append(on_top(table,'Work',stem(family,start+n),(-28 if wide else -40,0)))
    if family=='Textile':
        companion = stem('Personal',start+n)
    elif family=='Meal':
        companion = stem('Ceramic',start+n)
    elif start<=16:
        companion = stem('Ceramic',16+start+n)
    else:
        companion = stem('Medicine',start-16+n)
    plan.append(on_top(table,'Use',companion,(52 if wide else 38,-20)))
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


# Named work groups. Coordinates on the furniture, not in the building frame.
# F13 has a circular left top and a square right one; don't bridge the gap.
SERVICE = {
    'tea': (('D17',38,12),('C1',33,-21),('E6',-38,0),('C9',-38,23),('C6',-38,-21)),
    'supper': (('D11',33,13),('E10',-34,-9),('C15',-34,20),('C22',39,-21)),
    'prep': (('D7',-49,16),('D8',14,18),('E2',-14,-21),('C2',46,-18),('C6',-50,-20)),
    'sewing': (('D2',38,16),('T2',-34,4),('P3',48,-19),('C1',15,-17),('P4',-35,-25)),
    'guest': (('D1',-50,20),('B4',23,-7),('P2',-25,-21),('C9',48,13),('T4',3,20)),
    'council': (('D23',-37,16),('B15',24,-10),('B14',23,21),('C1',-53,-22),('C17',55,3)),
    'clerk': (('D1',-51,19),('D21',51,15),('B11',-5,-6),('B9',37,-21),('W2',-49,-17)),
    'tally': (('D29',35,-12),('B7',-39,-7),('D30',33,22),('C1',-15,24),('B6',-49,23)),
    'weigh': (('D28',-30,22),('E8',-40,-12),('B3',25,-8),('M3',36,23)),
    'smuggle': (('D29',-36,-13),('D30',43,15),('D1',-53,22),('B7',31,-17),('P1',-8,23)),
    'chart': (('D17',-40,15),('B19',22,-3),('B10',27,24),('C9',-28,-15),('M1',58,-19)),
    'prayer': (('D43',0,1),('D45',-50,17),('D45',50,17),('E13',-47,-17),('C18',42,-17)),
    'tribute': (('D43',-26,0),('D46',27,24),('C25',55,-12),('E14',18,-14)),
    # Narrow lecterns and return consoles.
    'scrolls': (('D22',-19,5),('B2',34,-7),('B1',36,9)),
    'sutra': (('D46',-21,5),('D45',37,0),('B18',-21,-12)),
    'stock': (('D31',-33,0),('D25',5,2),('M3',36,3),('B12',36,-12)),
    'stores': (('D37',34,0),('D30',-33,0),('C4',2,0)),
    'customs': (('D30',-47,-13),('D30',-47,16),('D26',47,2),('B7',43,-31)),
    'freight': (('D37',-47,-14),('D31',-47,23),('D25',47,16),('B12',47,-17)),
    'hospitality': (('D17',-26,0),('C1',20,-8),('C9',42,7),('E7',21,9)),
    'lamp': (('D1',-34,1),('B3',6,-1),('C1',39,7),('M5',41,-8)),
    'robes': (('D2',-24,0),('T4',30,0)),
    'votive': (('D43',-33,0),('C12',4,0),('E15',33,-3)),
    'watch': (('D1',-33,0),('B19',6,1),('C1',42,-9),('M2',41,9)),
}

# Space-local cm. Keep the central view clear; the portal at lot Y=-200,
# gallery voids, posts, built-in scales, lifting chain and dais stay exposed.
# Entries are (model, x, y, yaw[, service]). Axis-aligned dimensions are fixed.
LANDMARKS = {
    'Atrium': [('F13',-245,22,90,'tea'),('F14',-144,-24,-90),('F14',-144,70,-90),
               ('F18',-362,168,90),('F37',248,98,-90,'supper'),('F8',164,54,90),('F8',164,136,90),
               ('D1',342,185,0)],
    'ClothStage': [('F17',-168,72,90,'hospitality'),('F5',148,56,-90,'lamp'),
                   ('F14',152,-32,0),('D1',-154,-22,0)],
    # Seat both ends of each table on the narrow strip inside the atrium rail.
    'DiningGalleries': [('F13',-264,26,0,'tea'),('F14',-384,32,180),('F14',-145,23,180),
                        ('F37',264,29,0,'supper'),('F8',145,36,180),('F8',384,24,180)],
    'Kitchen': [('F7',-161,-62,90,'prep'),('F10',152,-68,-90),('D31',128,42,0),('D37',170,34,0),
                ('F8',-162,-168,0),('D31',-158,52,0)],
    'Guestrooms': [('F3',-319,30,90),('F6',-278,-124,0),('F1',247,37,-90,'guest'),
                   ('F2',156,30,90),('F4',274,202,0),('D2',-206,56,0),
                   ('F14',-212,-48,0),('D1',-228,128,0)],
    'EntranceCourt': [('F25',-268,60,90,'tally'),('F26',-167,87,-90),('F41',289,32,-90,'scrolls'),('F24',350,30,-90)],
    'ReceptionHall': [('F43',-327,202,0,'tribute'),('F44',-273,115,0),('F24',-331,285,0),
                      ('F17',314,228,0,'hospitality'),('F14',391,132,0),('F14',279,132,0)],
    'CouncilChamber': [('F19',-237,-89,90,'council'),('F19',-237,67,90,'supper'),
                       ('F20',-148,-89,-90),('F20',-148,45,-90),
                       ('F24',-377,-86,90),('F41',270,-106,-90,'scrolls')],
    'AdminOffices': [('F40',161,62,-90),('F23',-159,66,90,'lamp'),('F20',-154,-41,0),('D24',152,-52,0)],
    'InspectionYard': [('F25',-267,63,90,'weigh'),('F27',272,70,-90,'customs'),('F28',-346,71,90),
                       ('D30',163,25,0),('D37',161,72,0),('D31',159,121,0),
                       ('F26',-170,56,30),('D37',-215,162,12),('D30',258,-52,-10)],
    'DeclarationCounters': [('F25',-287,204,0,'clerk'),('F26',-172,191,90),('F25',310,205,0,'tally'),
                            ('D30',174,179,0),('F26',320,112,-70),('D31',-320,112,15)],
    'WeighingScales': [('F25',-162,-92,90,'weigh'),('F29',163,-53,-90,'stock'),
                       ('F26',-164,158,20),('D31',164,102,15),('D37',-164,96,10),('D30',164,152,-12)],
    'RecordsArchive': [('F40',-309,64,90),('F22',310,-63,-90),('F37',-181,13,90,'clerk'),
                       ('F41',165,142,0,'scrolls'),('F38',167,54,0),
                       ('F38',-182,-118,15),('D30',262,142,14)],
    'LoadingPlatform': [('F31',-255,65,90,'clerk'),('F32',-165,51,-90),('F27',264,47,90,'freight'),
                        ('D31',151,26,0),('D37',154,73,0),('D25',158,116,0)],
    'StorageBays': [('F28',-441,77,90),('F34',418,-56,-90),('F27',-214,194,90,'freight'),
                    ('F29',198,190,-90,'stores'),('D31',368,72,0),('D25',410,85,0),('D37',463,76,0)],
    'HoistArea': [('F28',170,65,-90),('F35',-161,85,90,'stock'),('D37',147,-57,0),('D31',186,-74,0)],
    # Keep the right rack and its stock on the front return, before the hoist void.
    'UpperStore': [('F34',-422,-26,90),('F28',419,-164,-90),('F27',206,160,90,'freight'),('F31',-249,11,90,'clerk'),
                   ('D37',335,-192,0),('D31',318,-142,0),('F32',-153,39,-90)],
    'TrainingCourt': [('F36',-353,-12,90),('F21',-213,9,90),('F35',284,32,-90,'robes'),
                      ('T3',-206,167,0),('T7',209,167,0),('F32',159,31,90)],
    'MainHall': [('F36',-390,88,90),('F21',-276,87,90),('F43',307,173,0,'prayer'),
                 ('F47',317,268,0,'sutra'),('T15',-151,89,90),('T11',155,28,90)],
    'ChangingRooms': [('F3',-153,15,90),('F1',151,-17,-90,'sewing'),('F4',157,124,-90)],
    'AncestralChamber': [('F43',-210,53,0,'prayer'),('F47',204,127,0,'sutra'),
                         ('T19',-211,-60,0),('T15',207,7,0),('F48',-219,165,0)],
    'DockApproach': [('F35',-157,40,90,'stock'),('F29',155,57,-90,'lamp')],
    'TradeChamber': [('F25',-261,-38,90,'smuggle'),('F26',-165,-39,-90),('F34',-369,-5,90),
                     ('F27',275,178,90,'customs'),('F29',321,-87,0,'stores'),('D30',203,-71,0)],
    'FreightAlcoves': [('F28',-161,-37,90),('F34',155,-93,-90),('F29',162,62,-90,'stock'),
                       ('D25',-145,82,0),('D30',-151,-144,0),('D31',-185,76,0)],
    'PrivateRoom': [('F19',-162,-34,90,'chart'),('F20',-147,101,0),('F24',189,15,-90),('D30',135,46,0)],
    'ProcessionalApproach': [('F47',-205,53,90,'votive'),('F47',205,78,-90,'sutra')],
    'OfferingCourt': [('F43',-299,143,90,'prayer'),('F48',-360,145,90),('F47',202,-143,-90,'sutra'),
                      ('T3',-178,104,90),('T7',-178,202,90)],
    # Set the rolled mat beside the second textile, clear of the turn onto
    # the altar steps. Its full 16 cm profile matters even without collision.
    'Sanctuary': [('F43',-247,16,0,'tribute'),('F47',-261,-149,0,'votive'),
                  ('T19',-236,-60,0),('T23',-155,-115,90),('F48',-257,-206,0)],
    'BeaconDeck': [('F41',-167,-61,90,'watch'),('F47',-168,89,90,'votive')],
}


# The ascent is transit, not a storage room. A console here would occupy the
# mandatory 202 cm turn. Dress the actual first circuit with low, bound tread
# mats, ribbed grip strips and heel wear; the keeper's station is on the deck.
TURNS = ((1,-1),(1,1),(-1,1),(-1,-1))


def stair_dressing():
    rows = []
    for i,(sx,sy) in enumerate(TURNS):
        for key,code,x,layer in (('Mat','W5',119,'Primary'),('Grip','W15',140,'Functional'),
                                 ('Heel',('W8','W12','W20','W28')[i],159,'Incidental')):
            rows.append(item(f'{key}{i}',model(code),(sx*x,sy*123,106*i),90,layer))
    return rows


def landmark(space):
    name = space['layout'].removeprefix('LM_')
    if name=='TowerStairs':
        return stair_dressing()
    objects = []
    for i,(code,x,y,yaw,*service) in enumerate(LANDMARKS[name]):
        z = 39 if name=='ClothStage' else 0
        layer = {'F':'Primary','D':'Functional','T':'Incidental'}[code[0]]
        parent = item(f'Bay{i}',model(code),(x,y,z),yaw,layer)
        objects.append(parent)
        if not service:
            continue
        parent['topCm'] = sj.OBJECTS['Furniture'][1][(int(code[1:])-1)%6][2]
        for j,(part,u,v) in enumerate(SERVICE[service[0]]):
            key = 'Tools' if part=='D43' and not any(o['id']=='Tools' for o in objects) else f'Set{i}_{j}'
            layer = 'Functional' if part.startswith('D') else 'Incidental'
            objects.append(on_top(parent,key,model(part),(u,v),layer))
    if not 8<=len(objects)<=18:
        raise ValueError(f'{name}: incomplete or crowded service')
    return objects


def apply_task(preset, app):
    if 'furniture' in app:
        return app['furniture']
    base = preset['items']
    result = []
    for obj in base:
        if obj['id']=='Use':
            obj = dict(obj,variant=app['useVariant'])
        if obj['id']=='Work' and app['additional'][0]['supportId']!='Ground':
            obj = on_top(base[0],'Work',obj['variant'],(-36,13))
        result.append(obj)
    # Move a whole setting in its support's local frame, never mirror text
    # or scale the furniture to make a narrow shophouse fit.
    result.extend(app['additional'])
    parents = {obj['id']:obj for obj in base}
    resolved = []
    for obj in result:
        parent = parents.get(obj['supportId'])
        if parent is None:
            x,y,yaw = app['berths'][obj['id']]
            pos = [x,y,0]
        else:
            x,y,yaw = app['berths'][parent['id']]
            local = sj.local_cm(obj['offsetCm'],parent['offsetCm'],parent['yawDeg'])
            pos = [int(v) for v in sj.transform_cm(local,(x,y,0),yaw)]
            yaw += obj['yawDeg']-parent['yawDeg']
        resolved.append(dict(obj,offsetCm=pos,yawDeg=yaw))
    return resolved


# Contact atlas: cup rings, spilled ink, cutting marks and loose grains belong
# on the working surface. Treads, drag scars and joint debris belong below it.
DESK_MARKS = (1,2,3,4,13,16,17,18,23,25,26,31,32)
FLOOR_MARKS = tuple(i for i in range(1,33) if i not in DESK_MARKS and i not in (5,15))


def contact_mark(preset, table, choice):
    if choice in DESK_MARKS and PURPOSES[preset['purpose']][1]!='Textile' and table['variant'] not in (model('F13'),model('F43')):
        return on_top(table,'Contact',stem('Wear',choice),(-36,-22))
    if choice not in FLOOR_MARKS:
        choice = FLOOR_MARKS[choice%len(FLOOR_MARKS)]
    x,y = FOOT[preset['layout']]
    return item('Contact',stem('Wear',choice),(x,y,0),0,'Incidental')


# These two open shops use the low bay beneath the head of the flight.
# Keep the default service layout and the fitted room on the same side.
FITTED_LANTERN_SHOPS = frozenset(('BLD_D4_003', 'BLD_D4_054'))


def exclusion_boxes(space, lot, furnishings=(), *, include_walk=True):
    """Local keep-outs for v3 modular spaces. Fixtures live in the entry returns."""
    _,front,_,w,back,_ = space['clearBoxCm']
    opening = space['hasOpenFrontCounter']
    if include_walk:
        yield (-100,front,0,100,back,340)
    if opening:
        yield (-120,front,0,120,front+100,340)
    if lot['design'] in sj.CREST_RETURNS:
        setback = sj.CREST_RETURNS[lot['design']]
        depth = lot['footprintCm'][2][1]
        yield (-w, front, 0, w, -depth+setback+23, 340)
        if not opening:
            yield (-w, front, 0, w, front+180, 340)
        return
    if lot['id'] in sj.SHIPYARD_LOTS:
        from regions.shuangjin.d1.keel_rooms import clearances
        yield from clearances(space)
        return
    if lot['id'] in sj.CARTWAY_SHOPS:
        # The three recessed street bays have different joinery and a
        # 200 cm walk in addition to the door and screen clearances.
        if lot['id']=='BLD_D2_103':
            # Keep 207 cm on the right past the full 380 cm return flight.
            # The lower landing turns at the rear, the upper at the gallery.
            yield (-w,-213,0,-32,197,340)
            yield (-40,-322,0,167,404,340)
            if space['floor']:
                yield (-w,front,0,167,-197,340)
                yield (-w,191,0,w,250,340)
            else:
                yield (-w,front,0,w,-382,340)
                yield (-w,175,0,167,402,340)
        elif lot['id']=='BLD_D2_104':
            # The hinged pair swings into the cutting room. Keep its
            # wet-cloth bay outside both arcs and the turn of the handle.
            yield (-w,front,0,w,-121,340)
            yield (-202,front,0,202,-39,340)
        else:
            yield (-w,front,0,w,-133,340)
        return
    # The kit rises along *negative* X. These are the actual outside edges
    # of the west flight and its rail, not a mirrored nominal room plan.
    style = sj.kit_style(lot['design'])
    half,depth = lot['footprintCm'][2]
    if lot['design'] in sj.HILL_STAIRS:
        west, foot, turn, span = sj.HILL_STAIR
        # On the ground floor the bench and shelves tuck under the
        # turning platform. Upstairs this whole corner is open stair.
        yield (-half,foot-11,0,west+span+11,turn+10,340)
        if space['floor']:
            yield (-half,turn,0,west+span+4*19+200,back,340)
        if space['floor']<2:
            yield (-half,front,0,-100,foot,340)
    elif space['stairLinkId']!='None':
        if lot['design'] in sj.RIM_STAIRS:
            # First the flight itself (district_design uses this for sight
            # lines), then a level turn connecting it to the full aisle.
            start,end = sj.RIM_STAIRS[lot['design']]
            yield (-half,start,0,-half+247,end,340)
            yield (-half,start-18,0,-half+253,end+18,340)
            near,far = (end-6,back) if space['floor'] else (front,start+6)
            yield (-half,near,0,-100,far,340)
        else:
            narrow = lot['typology']=='PartyShophouse'
            start = -286 if narrow else -depth+{6:164,9:188}.get(style,128)-10
            end = 114 if narrow else depth-(122 if style==9 else 182)
            fitted_flight = (
                lot['design'] == 'SM_Kit_D4_16' or
                (lot['design'] == 'SM_Kit_D4_03' and lot['id'] in FITTED_LANTERN_SHOPS) or
                (lot['design'] == 'SM_Kit_D3_03' and lot['id'] in ('BLD_D3_007', 'BLD_D3_044')) or
                (lot['design'] == 'SM_Kit_D3_04' and lot['id'] in ('BLD_D3_003', 'BLD_D3_046'))
            )
            if not space['floor'] and fitted_flight:
                # Only these rooms move the rear benches out of the turn.
                # The party-house flights climb towards the street. Use only
                # the low bay beneath the high end. At the limiting section
                # the soffit and UBX start at 198 cm. Leave the entire turn
                # from the aisle to the first tread free on the ground.
                yield (-half,start,134,-half+247,end,340)
                yield (-half,-112,0,-half+247,318,340)
                yield (-100,start,0,-half+247,-112,134)
            else:
                yield (-half,start,0,-half+247,end,340)
        # Include the turn from the central aisle to the first four treads.
        # Use the actual stock here, including the shrine's scroll override.
        if (opening and not space['floor'] and lot['typology']=='WideMerchant'
                and any(o['supportId']=='Return' and o['variant']==model('D22') for o in furnishings)):
            yield (-half,front,0,-100,start+120,340)
        if lot['design'] in sj.LANTERN_STAIRS:
            # Reserve the full turn out of the hall before the first step
            # and the way off the upper landing. The low serving return
            # on the loggia model fits under the last two steps.
            landing = sj.LANTERN_STAIRS[lot['design']][1]
            rear = end if style==9 else landing+10
            yield (-half,front,0,-100,back if space['floor'] else rear,340)
    if not space['floor']:
        # The working screen is recessed by up to 1 m; stock cannot share
        # the stone return even if the nominal clear box extends through it.
        setback = (60,74,49,63,55,95,68,82,78,53)[style]
        yield (-w,front,0,w,-depth+setback+8*(style%3)+23,340)
        if style==9:
            yield (half-245,-depth,0,half,277-depth,340)
        if style>=7:
            cut = -depth+{7:296,8:342,9:238}[style]
            west = -113
            if lot['design'] in sj.LANTERN_STAIRS:
                west = -116 if style==9 else -128
            for u in (west,149 if style==8 else half-16):
                yield (u-20,cut-12,0,u+20,cut+30,340)
    elif style>=7:
        cut = -depth+{7:296,8:342,9:238}[style]
        yield (-141,front,0,177 if style==8 else w,cut+20,340)
    else:
        recess = (0,0,12,8,56,81,73)[style]
        yield (-w,front,0,w,-depth+recess+20,340)
    # Of the three deeper houses only the weighing room has an upper slide.
    if space['floor']==1 and lot['design'] not in ('SM_Kit_D3_11','SM_Kit_D3_13'):
        # A shared kit retains its upper partition at private lots too.
        # UpperDoor_01: both travel pockets and the fixed flanking walls
        # continue past the leaf all the way to the shell.
        yield (-w,86,0,w,194,340)
    if not space['floor'] and not opening:
        yield (-w,front,0,w,front+180,340)


def stair_bays(articles,design,floor,seed):
    """Furnish the clear bays either side of the upper slide pocket.

    F0/F1 are a table and seat. Put the cupboard (F3) on an open
    wall, with the platform, console or screen in its own bay. Carry
    supported objects in their parent frame as in all other rooms.
    """
    if floor and design=='SM_Kit_D4_05' and 'F3' not in articles:
        plan = {'F0': (355,-129,-90), 'F1': (239,-104-seed%27,90),
                'F2': (290,251,0), 'F5': (301,58,0),
                'Stock': (172,55,0), 'Contact': (170,-170,0)}
        return {key:list(plan[key]) for key in articles}
    if not floor or 'F3' not in articles:
        return
    if design in ('SM_Kit_D4_05','SM_Kit_D4_06'):
        # The front pair of bays share the light from the gallery.
        plan = {'F0': (352,-112,-90), 'F1': (247,-120+seed%35,90),
                'F3': (195,54,0), 'Stock': (301,48,-90),
                'Contact': (183,-165,0), 'F4': (215,252,0) if design.endswith('_05') else (215,257,-90),
                'F5': (304,285,0), 'F2': (233,251+seed%9,0)}
    elif design=='SM_Kit_D4_07' and 'F5' not in articles:
        # Stand stock beside the gallery table. The seat pulls out into
        # free space even with the sliding screen fully open.
        plan = {'F0': (282,-154,-90), 'F1': (184,-169+seed%24,90),
                'F3': (196,54,0), 'Stock': (163,-254,0),
                'Contact': (192,-60,0), 'F2': (222,263+seed%27,0),
                'F4': (217,273,-90)}
    elif design=='SM_Kit_D4_09':
        # Keep the inner corner of the L open to the end of the wing.
        if 'F2' in articles:
            plan = {'F0': (330,-318,180), 'F1': (319,-211,0),
                    'F2': (285,321+seed%23,0), 'F3': (381,-14,-90),
                    'Stock': (147,323,90), 'Contact': (240,53,0)}
        else:
            plan = {'F0': (321,343,0), 'F1': (311-seed%28,244,180),
                    'F3': (377,-214,-90), 'F4': (330,52,0),
                    'Stock': (216,46,0), 'Contact': (302,-62,0)}
    else:
        return
    return {key:list(plan[key]) for key in articles}


def party_room(articles,floor,seed):
    """Two rooms over the deep west flight at 003, 007, 022, 033 and 047."""
    # Behind the upper screen each bay is only 176 cm deep. A bed
    # belongs on the long east wall, never in front of the cupboard.
    if not floor:
        # Guest below the workshop at 047. The screen faces the bed.
        plan = {'F0': (198,-46,-90), 'F1': (198,-157,0),
                'F2': (193,270,-90), 'F5': (-211,269,90),
                'Stock': (207,110,0), 'Contact': (181,60,0)}
    elif 'F2' in articles:
        plan = {'F2': (193,-150-seed%14,-90), 'F1': (202,-10,0),
                'F0': (-195,282,90), 'Stock': (199,-316,90),
                'F3': (208,281,-90), 'F5': (213,281,-90),
                'Contact': (-121,272,90)}
    else:
        plan = {'F4': (211,-156,-90), 'F1': (202,-255,0),
                'F3': (208,-13,-90), 'Stock': (207,-324,-90),
                'F0': (-195,282,90), 'Contact': (-121,262+seed%21,90)}
    return {key:list(plan[key]) for key in articles}


def narrow_room(articles,w,back,seed):
    """Leave the centre clear between the bed and the writing table.
    A short cabinet faces the open end of the table, clear of the chair.
    """
    plan = {'F0': (w-45,36,-90), 'F1': (134,3+seed%11,90),
            'F3': (w-97,back-31,0), 'F2': (-w+53,84+seed%9,90),
            'F4': (-w+27,117,90), 'F5': (-w+27,72,90),
            'Stock': (-137,-17,90), 'Contact': (-137,76,0)}
    if 'F2' in articles:
        plan['F5'] = (-w+81,back-21,0)
    return {key:list(plan[key]) for key in articles}


def inner_court_room(articles,floor,seed):
    """Beds at the rear of the court, beyond the head of the west stair."""
    if not floor:
        plan = {'F0': (332,-43,-90), 'F1': (217,-62+seed%34,90),
                'F2': (-231,323,0), 'F3': (224,357,0),
                'F4': (377,158,-90), 'Stock': (349,332,-90),
                'Contact': (267,138,0)}
    elif 'F2' in articles:
        plan = {'F0': (355,-15,-90), 'F1': (247,1+seed%6,90),
                'F2': (223,283,0), 'F5': (380,286,-90),
                'Stock': (151,49,0), 'Contact': (232,64,0)}
    else:
        plan = {'F0': (310,343,0), 'F1': (291-seed%17,240,180),
                'F3': (373,-20,-90), 'F4': (188,-85,180),
                'F5': (188,-85,180), 'Stock': (266,52,0),
                'Contact': (153,20,0)}
    return {key:list(plan[key]) for key in articles}


def loggia_room(articles, floor, seed):
    """The street gallery and rear partition leave two short bays.

    Put the screen behind the desk, well away from the seat. Keep
    the way off the last tread open on both floors.
    """
    if floor:
        if 'F5' not in articles:
            # Sleeping platform beside a low writing table. The stock
            # cupboard faces the upper landing from the short back wall.
            berths = {'F0': (252,-50,180), 'F1': (138,-50,90),
                      'F2': (218,40,0), 'F3': (194,271,0),
                      'Stock': (288,249,0), 'Contact': (149,222,0)}
        else:
            berths = {'F0': (245,-3,-90), 'F1': (161,44+seed%7,90),
                      'F5': (309,-4,-90), 'Contact': (148,-10,0)}
            if 'F2' in articles:
                berths.update(F2=(205,248+seed%13,0),Stock=(181,-60,90))
            else:
                berths.update(F3=(179,273,0),Stock=(289,252,-90))
    elif 'F2' in articles or 'F4' in articles:
        # The raised front loggia stops short of the writing table.
        # Leave the aisle to the cabinet open past the end of the seat.
        berths = {'F0': (242,-28,-180), 'F1': (193+seed%14,68,0),
                  'F2': (195,255,0), 'F3': (295,126,-90),
                  'F4': (-267,268,0), 'Stock': (309,257,90),
                  'Contact': (173,151,0)}
    else:
        berths = {'F0': (245,-28,-180), 'F1': (194,68,0),
                  'F3': (188,271,0), 'F5': (304,104,-90),
                  'Stock': (260,165,0), 'Contact': (167,150,0)}
    return {key:list(berths[key]) for key in articles}



def fit_bay(preset, space, lot, additions, catalog, seed):
    """Resolve floor berths once at build time, against this lot's actual box.

    Try the authored orientation and wall first, then adjacent free corners.
    Tall storage hugs the perimeter; the seat favors its work table. Search
    only floor articles: supported tasks move rigidly with each parent.
    """
    _,front,_,w,back,_ = space['clearBoxCm']
    ground = [r for r in preset['items']+additions if r['supportId']=='Ground']
    if lot['design'] in sj.LANTERN_SIDES:
        articles = [r['id'] for r in ground]
        if lot['design'] in sj.DEEP_SHOPS:
            return party_room(articles,space['floor'],seed)
        if space['id']=='BLD_D4_037_Sp_01':
            # Give the writing table the morning light. Turn the screen
            # against the entry bay, clear of the records and the stair.
            study = {'F0': (369,106,-90), 'F1': (253,98,90),
                     'F3': (327,355,0), 'F5': (390,-87,-90),
                     'Stock': (378,229,0), 'Contact': (242,195,0)}
            return {key:list(study[key]) for key in articles}
        if lot['design'] in ('SM_Kit_D4_01','SM_Kit_D4_02'):
            return narrow_room(articles,w,back,seed)
        if lot['design']=='SM_Kit_D4_08':
            return inner_court_room(articles,space['floor'],seed)
        if lot['design'] in sj.SHORT_COURTS:
            fixed = loggia_room(articles,space['floor'],seed)
        else:
            fixed = stair_bays(articles,lot['design'],space['floor'],seed)
        if fixed:
            return fixed
    ground.sort(key=lambda r: (r['layer']!='Primary',r['id']=='F1'))
    occupied = list(exclusion_boxes(space,lot,preset['items']))
    berths = {}
    remaining = 4000

    def candidates(obj):
        width,depth,height = catalog[obj['variant']]['spanCm']
        x0,y0,_ = obj['offsetCm']
        preferred = (x0,y0) if space['hasOpenFrontCounter'] else (w-300-x0, y0*back/300)
        if obj['id']=='F1' and 'F0' in berths:
            preferred = berths['F0'][:2]
        choices = []
        for turned in (False,True):
            a,b = (depth/2,width/2) if turned else (width/2,depth/2)
            xs = {ceil(-w+a+2),floor(w-a-2),round(preferred[0])}
            ys = {ceil(front+b+2),floor(back-b-2),round(preferred[1])}
            for x1,y1,_,x2,y2,_ in occupied:
                xs.update((floor(x1-a-2),ceil(x2+a+2)))
                ys.update((floor(y1-b-2),ceil(y2+b+2)))
            for x in sorted(xs):
                if abs(x)+a>w or abs(x)-a<100:
                    continue
                for y in sorted(ys):
                    if y-b<front or y+b>back:
                        continue
                    box = (x-a,y-b,0,x+a,y+b,height)
                    if any(overlaps(box,other) for other in occupied):
                        continue
                    yaw = (90 if x<0 else -90) if turned else (0 if y>=0 else 180)
                    if obj['id']=='F1' and 'F0' in berths:
                        yaw = (180+berths['F0'][2])%360
                        if yaw%180!=90*turned:
                            yaw = 90*turned
                    cost = abs(x-preferred[0])+abs(y-preferred[1])
                    if obj['yawDeg']%180!=90*turned:
                        cost += 60
                    if obj['id']=='F0':
                        cost += abs(y%31-seed%31)
                    if obj['id'] in ('Counter','Shelves'):
                        if not turned:
                            yaw = 0  # shelf openings and serving side face the street
                        cost += 4*(y-front) + (600 if x<0 else 0)
                    choices.append((cost,(x,y,yaw),box))
        return sorted(choices)

    def place(index):
        nonlocal remaining
        if index==len(ground):
            return True
        obj = ground[index]
        for _,pose,box in candidates(obj):
            remaining -= 1
            if remaining<0:
                break
            berths[obj['id']] = list(pose)
            occupied.append(box)
            if place(index+1):
                return True
            occupied.pop()
        return False

    if not place(0):
        raise ValueError(f"{space['id']}: no clearance for {preset['id']}")
    return berths


def silk_counter():
    """Front bolts, cutting bench and customer table at the canal-side Archive."""
    items = []

    def furnish(name,style,form,x,y,yaw=0):
        obj = primary(style,form,(x,y),yaw)
        obj['id'] = name
        items.append(obj)
        return obj

    def lay(parent,name,code,x,y):
        layer = 'Functional' if code.startswith('D') else 'Incidental'
        items.append(on_top(parent,name,model(code),(x,y),layer))

    # The rolls and kettle face the street. Turn in along the east wall
    # for the tailor's pins and half-folded order. Keep the west stair free.
    counter = furnish('Counter',4,4,184,-275)
    furnish('Shelves',2,3,177,-222)
    # Serve from the aisle end. From the towpath the outer post otherwise
    # hides the kettle, leaving steam rising from behind a timber upright.
    lay(counter,'Kettle','D13',-39,0)
    lay(counter,'Bolt','T2',17,0)
    side = furnish('Return',4,4,-262,-275,180)
    lay(side,'Tea','D17',22,0)
    lay(side,'Cup','C17',-32,8)
    lay(side,'Order','B4',-28,-9)
    cut = furnish('Cutting',0,0,153,-108,-90)
    for j,(code,x,y) in enumerate(SERVICE['sewing']):
        lay(cut,'Cut'+str(j),code,x,y)

    guests = furnish('F0',2,0,265,167,-90)
    for j,delta in enumerate((-40,40)):
        furnish('Stool'+str(j),1,1,158,167+delta,90)
    for j,(code,x,y) in enumerate(SERVICE['tea']):
        lay(guests,'Dining'+str(j),code,x,y)
    rear = furnish('WorkBench',0,0,-194,250)
    lay(rear,'TradeTools','D2',36,0)
    lay(rear,'Work','P15',-38,0)
    lay(rear,'Wear','W2',-38,-27)
    return items


def lantern_counter(space,lot,seed):
    """A side counter, working aisle, shelving and a separate sitting bay.

    Give the staff room behind the serving rail. Keep each stool with its
    table and leave space to pull it out without entering the central walk.
    The rear bench sits beyond the high end of the west flight.
    """
    _,_,_,w,back,_ = space['clearBoxCm']
    if lot['design'] in sj.DEEP_SHOPS:
        # Turn the counter across the rear bay. Staff can walk in
        # behind it from the workbench across the aisle. The tasting
        # rail and its stool stay in view from the street.
        return {'Counter': (180,272+seed%7,0), 'F4': (211,-99,-90),
                'F1': (202,14,0), 'Shelves': (205,-248,-90),
                'WorkBench': (-195,-191,90) if lot['id'] in FITTED_LANTERN_SHOPS else (-197,287,90)}
    if w<320:
        # One-storey shops have a tasting rail instead of a second table.
        return {'Counter':(-130,-69+seed%13,90), 'Shelves':(-w+83,back-33,0),
                'F4':(w-26,-84,-90), 'F1':(136,-60+seed%27,90),
                'WorkBench':(w-82,back-46,0)}
    if lot['design'] in sj.SHORT_COURTS:
        # The raised loggia cuts across the street end of the serving
        # bay. Turn the table across the rear, keep a working passage
        # behind the counter and a clear approach to the return.
        return {
            'Counter': (130+seed%7,-10,-90),
            'Shelves': (w-30,-3,-90),
            'Return': (-166,back-40,0),
            'F0': (188,back-43,0),
            'Stool0': (140,back-136,180),
            'Stool1': (211,back-139,180),
            'WorkBench': (w-43,147,-90),
        }
    # Three recessed fronts set the server forward of the first riser.
    # In the other wide bays use the surveyed landing, including the new court.
    pitch = {'SM_Kit_D4_07':-225, 'SM_Kit_D4_08':-238, 'SM_Kit_D4_09':-248}
    y = pitch.get(lot['design'], sj.LANTERN_STAIRS[lot['design']][0])+seed%9
    table = (w-51-seed%11,back-105-(seed//7)%21)
    return {
        'Counter': (148+seed%15,y+3,-90),
        'Shelves': (w-33,y+127,-90),
        'Return': (w-35,y-9,-90),
        'F0': (*table,-90),
        'Stool0': (table[0]-99,table[1]-39,90),
        'Stool1': (table[0]-96,table[1]+41,90),
        'WorkBench': (-w+79+(seed//9)%18,back-42,0),
    }


def storefront(space, lot, catalog, seed, *, return_service=None):
    """5B street view: a stocked server under the Serving socket on the
    left, with a tea setting opposite. The open walk-in axis stays clear.
    """
    if lot['id']=='BLD_D2_065':
        return silk_counter()
    _,front,_,w,_,_ = space['clearBoxCm']
    n = 'ABCD'.index(space['layout'])
    serving = catalog[lot['storefrontFrame']]['sockets']['Serving'][0]
    x = max(60-w,min(-180,int(serving)-20))
    y = front+29+seed%9
    server = primary(4,4,(x,y),0)
    server['id'] = 'Counter'
    # F16 has a drawer plinth and four open, stocked tiers. Keep the
    # Shelves ID for the separate shelf lamp fitted by the placement pass.
    shelf = primary(2,3,(max(-w+69,x-12*n),front+165+seed%18),0)
    shelf['id'] = 'Shelves'
    # Right-hand kettle sits directly beside the entry, not behind the jamb.
    result = [server, shelf,
              on_top(server,'Kettle',model('D13'),(40,0),'Functional'),
              on_top(server,'Tea',model('D17'),(-5,0),'Functional'),
              on_top(server,'Cup',model(f'C{1+8*(seed%4)}'),(-44,-10)),
              on_top(server,'Sample',model(f'M{1+4*(seed%5)}'),(-44,8))]
    family = task_family(lot,space['purpose'])
    if w>=320:
        # The wider shops have room for a second, trade-specific return.
        # Leave the bay between it and the shelf accessible from the aisle.
        side = primary(4,4,(x-82,front+66),90)
        side['id'] = 'Return'
        service = return_service or {'Medicine':'votive', 'Personal':'robes', 'Meal':'hospitality',
                   'Ceramic':'stores', 'Document':'scrolls'}[family]
        if service=='scrolls' and lot['typology']=='WideMerchant':
            # Turn the cabinet into the east serving counter, two cm
            # beyond the aisle, with its wares still facing the customer.
            side['offsetCm'][0] = 102 + catalog[side['variant']]['spanCm'][1]//2
            side['yawDeg'] = -90
        result.append(side)
        for i,(code,u,v) in enumerate(SERVICE[service]):
            result.append(on_top(side,f'Wares{i}',model(code),(u,v),
                                 'Functional' if code.startswith('D') else 'Incidental'))
        table = primary(2,0,(w-60,front+95+n*5),-90)
        result.append(table)
        for i,delta in enumerate((-39,40)):
            seat_obj = primary(1,1,(w-151,table['offsetCm'][1]+delta),90)
            seat_obj['id'] = f'Stool{i}'
            result.append(seat_obj)
        for i,(code,u,v) in enumerate(SERVICE['tea']):
            result.append(on_top(table,f'Dining{i}',model(code),(u,v),
                                 'Functional' if code.startswith('D') else 'Incidental'))
    else:
        # In narrow party houses the long wall doubles as a tasting rail.
        rail = primary(2,4,(w-24,front+80+n*9),-90)
        result.extend((rail, primary(1,1,(w-84,front+136+n*7),90),
                       on_top(rail,'Tray',model('D17'),(-25,0),'Functional'),
                       on_top(rail,'Bowl',model('C2'),(25,1))))
    # Tie the rear workbench to the actual trader, not the upper room's use.
    surface = primary(0,0,(-w+44,front+291+n*12),90)
    surface['id'] = 'WorkBench'
    task = stem(family,1+seed%sj.OBJECTS[family][0])
    tool = {'Medicine':'D28','Personal':'D2','Meal':'D8','Ceramic':'D14','Document':'D29'}[family]
    result.extend((surface,on_top(surface,'Work',task,(-38,0)),
                   on_top(surface,'TradeTools',model(tool),(36,0),'Functional'),
                   on_top(surface,'Wear',model('W2'),(-38,-27))))
    # Seat the entire setting against the real west-side flight and recessed
    # screen. Preserve every child in its parent's local frame, including
    # the serving kettle which drives the cooking source in assembly.
    plan = {'items':result, 'id':space['id']}
    if lot['design'] in sj.LANTERN_SIDES:
        berths = lantern_counter(space,lot,seed)
    else:
        berths = fit_bay(plan,space,lot,[],catalog,seed)
    parents = {obj['id']:obj for obj in result}
    fitted = []
    for obj in result:
        parent = parents.get(obj['supportId'],obj)
        px,py,yaw = berths[parent['id']]
        local = sj.local_cm(obj['offsetCm'],parent['offsetCm'],parent['yawDeg'])
        pos = sj.transform_cm(local,(px,py,0),yaw)
        fitted.append(dict(obj,offsetCm=list(map(round,pos)),yawDeg=yaw+obj['yawDeg']-parent['yawDeg']))
    return fitted


def lamp_bears_on_soffit(mesh, xyz):
    """Test the actual underside. Single-storey joists have no separate UBX."""
    import numpy as np
    x,y,z = xyz
    points = np.asarray(mesh.render_verts_m)*100
    faces = points[np.asarray(mesh.render_polys)]
    plane = faces[(abs(faces[:,:,2]-z)<.01).all(axis=1),:,:2]
    edges = np.roll(plane,-1,axis=1)-plane
    delta = np.array([x,y])-plane
    cross = edges[:,:,0]*delta[:,:,1]-edges[:,:,1]*delta[:,:,0]
    return bool((cross<=.001).all(axis=1).any())


def trade_lamp(lot, items):
    """Hang the silk drum by its suspension socket under the east joists."""
    half, depth = lot['footprintCm'][2]
    # In the open courts the continuous upper boards start behind the
    # transverse rail. Single-storey workshops use the lower beam soffit.
    style = sj.kit_style(lot['design'])
    y = max(12, -depth+{7:296,8:342,9:238}.get(style,0)+80)
    if lot['typology']=='1StoryWork':
        x, z = round(half*2/2.65), 337
    else:
        x, z = min(half-75, max(170, round(half*.58))), 344
    if lot['id']=='BLD_D2_103':
        x,y = 202,16
    if lot['id']=='BLD_D1_068':
        x,y = 211,16
    items.append(item('TradeLamp','SM_Light_StreetLantern_05',(x,y,z),0,'Fixture'))


def issue(preset, space, lot, state, catalog, room_overrides=None):
    """Allocate actual visible combinations without retries on load or tint keys."""
    counts, signatures = state
    family = task_family(lot,space['purpose'])
    stamp = '|'.join(lot[k] for k in ('use','means','upkeep','detailId'))+'|'+space['detailId']
    seed = int.from_bytes(sha256(stamp.encode()).digest()[:4],'big')
    app = dict(spaceId=space['id'],detailId=space['detailId'],task=lot['use'],additional=[],
               shelteredInterior=space['layout']!='LM_BeaconDeck')
    if room_overrides and space['id'] in room_overrides:
        override = room_overrides[space['id']]
        furn = override(space, lot, catalog) if callable(override) else list(override)
        if space['hasOpenFrontCounter']:
            app['hasOpenFrontCounter'] = True
            if not any(obj.get('id') == 'Counter' for obj in furn):
                raise ValueError(f"{space['id']}: D2 room override must preserve Counter item ID")
        app['furniture'] = furn
        return app
    if lot['kind']=='Landmark':
        app['furniture'] = landmark(space)
        return app
    if space['hasOpenFrontCounter']:
        app['hasOpenFrontCounter'] = True
        app['furniture'] = storefront(space,lot,catalog,seed)
        trade_lamp(lot, app['furniture'])
        return app
    table = preset['items'][0]
    original = preset['items'][-1]['variant']
    first = not counts[preset['id']]
    if first:
        counts[preset['id']] += 1
    for attempt in range(32):
        # A household's keepsake or trade sample and its own wear record.
        number = (counts[family]+attempt)%sj.OBJECTS[family][0]+1
        app['useVariant'] = original if first else stem(family,number)
        app['additional'] = [contact_mark(preset,table,(seed+attempt)%32+1)]
        if app['useVariant']==preset['items'][-2]['variant']:
            continue
        app['berths'] = fit_bay(preset,space,lot,app['additional'],catalog,seed)
        signature = tuple(r['variant'] for r in apply_task(preset,app))
        if signature not in signatures:
            signatures.add(signature)
            counts[family] += int(not first)
            return app
    raise ValueError(f"{space['id']}: exhausted individual task combinations")


def envelope(obj,catalog):
    x,y,z = obj['offsetCm']
    w,d,h = catalog[obj['variant']]['spanCm']
    if catalog[obj['variant']].get('pivot')=='Suspension':
        z -= h
    if obj['yawDeg']%180:
        w,d = d,w
    return (x-w/2,y-d/2,z,x+w/2,y+d/2,z+h)


def overlaps(a,b):
    return all(max(a[i],b[i]) < min(a[i+3],b[i+3])-.001 for i in range(3))


def validate(items,space,catalog,lot):
    seen = {}
    box = [v-space['anchorCm'][i%3] for i,v in enumerate(space['clearBoxCm'])]
    if not {'Primary','Functional','Incidental'} <= {o['layer'] for o in items}:
        raise ValueError('incomplete room')
    for obj in items:
        key = space['id']+' '+obj['id']
        a = envelope(obj,catalog)
        hanging = obj['id']=='TradeLamp' and catalog[obj['variant']]['pivot']=='Suspension'
        # Suspension reaches the actual soffit above the 340 cm clear box.
        ceiling = 344 if hanging else box[5]
        if (any(a[i]<box[i] or a[i+3]>box[i+3] for i in range(2))
                or a[2]<box[2] or a[5]>ceiling or obj['id'] in seen):
            raise ValueError(f'{key}: outside room or duplicate: {a}')
        # Fitted coverings are part of the walked surface (district_design.FLAT).
        # Only the named 7 mm, collision-free contact meshes qualify. Every
        # other item, including old wear marks, keeps the full aisle reserve.
        stock = catalog[obj['variant']]
        mat = obj['variant'] in sj.FLOOR_MATS
        if mat and (lot['kind']!='Modular' or space['floor']!=0 or obj['supportId']!='Ground'
                    or obj['layer']!='Incidental' or a[2]!=0 or a[5]>1
                    or stock['pivot']!='ContactPlane' or stock['collision']!='none'
                    or tuple(stock['spanCm'])!=sj.FLOOR_MATS[obj['variant']]):
            raise ValueError(f'{key}: invalid floor covering')
        if not mat and a[0]<100 and a[3]>-100:
            raise ValueError(f'{key}: occupies centre corridor: {a}')
        if lot['kind']=='Modular' and any(overlaps(a,b) for b in exclusion_boxes(
                space,lot,items,include_walk=not mat)):
            raise ValueError(f'{key}: stair or swing exclusion')
        for other,b in seen.items():
            if overlaps(a,b):
                raise ValueError(f'{key}: overlaps {other}: {a}, {b}')
        parent = obj['supportId']
        if parent!='Ground':
            b = seen[parent]
            if a[2]!=b[5] or any(a[i]<b[i]+1 or a[i+3]>b[i+3]-1 for i in (0,1)):
                raise ValueError(f'{key}: incomplete support: {a}, {b}')
        elif hanging:
            if a[2]<260 or a[5]!=(337 if lot['typology']=='1StoryWork' else 344):
                raise ValueError(f'{key}: incorrect lamp suspension')
        elif space['layout']=='LM_TowerStairs':
            turn = TURNS.index(tuple(1 if v>0 else -1 for v in obj['offsetCm'][:2]))
            if a[2]!=106*turn or min(abs(a[1]),abs(a[4]))<58 or a[5]-a[2]>.601:
                raise ValueError(f'{key}: not on turning boards')
        elif a[2]!=(39 if space['layout']=='LM_ClothStage' else 0):
            raise ValueError(f'{key}: off floor')
        seen[obj['id']] = a


def rooms():
    import regions.shuangjin as sj_hooks
    from regions.shuangjin.d3.rim_rooms import WINDOW_FURNITURE
    catalog = sj.load_catalog()
    layout = sj.load_layout()
    room_overrides = sj_hooks.collect_room_specs(layout)
    lots = {l['id']:l for l in layout['Lots'] if l['kind']!='OpenAir'}
    presets = {(p,l):template(p,l) for p in PURPOSES for l in 'ABCD'}
    counts,signatures,placed = Counter(),set(),set()
    occupied = defaultdict(list)
    base_modular_caps = {1: 53, 2: 81, 3: 36, 4: 52, 5: 92, 6: 19}
    # Issue the new workrooms after existing families have kept their belongings.
    for s in sorted(layout['Spaces'], key=lambda r: r['buildingId'] in sj.WHARF_LOTS):
        lot = lots[s['buildingId']]
        d = layout['DistrictById'][s['id']]
        layout_id = s['layout'] if lot['kind']=='Modular' else 'ABCD'[s['floor']%4]
        preset = presets[s['purpose'],layout_id]
        additive = lot['kind'] == 'Modular' and int(lot['id'][-3:]) > base_modular_caps[d]
        if not additive:
            app = issue(preset,s,lot,(counts,signatures),catalog,None)
            if s['id'] in room_overrides:
                app = issue(preset,s,lot,(counts,signatures),catalog,room_overrides)
        else:
            app = issue(preset,s,lot,(counts,signatures),catalog,room_overrides)
        items = apply_task(preset,app)
        validate(items,s,catalog,lot)
        for obj in items:
            box = [v+s['anchorCm'][i%3] for i,v in enumerate(envelope(obj,catalog))]
            if any(overlaps(box,other) for other in occupied[lot['id']]):
                raise ValueError(f"{s['id']}: inter-room intersection")
            occupied[lot['id']].append(box)
        placed.update(o['variant'] for o in items if o['id']!='TradeLamp')
        # A window fitting belongs to this room but is installed against
        # its shell. The kit supplies the support, outside the clear floor.
        if s['id'] in WINDOW_FURNITURE:
            if not s['hasOpenFrontCounter'] or s['floor'] != 0:
                raise ValueError(f"{s['id']}: missing open counter for window furniture")
            placed.add('SM_' + WINDOW_FURNITURE[s['id']][0])
        preset['applications'].append(app)
    fronts = {s['buildingId'] for s in layout['Spaces'] if s['hasOpenFrontCounter']}
    if (len(occupied)!=sj.EXPECTED_STANDING or occupied.keys()!=lots.keys()
            or len(fronts)!=sj.EXPECTED_FRONTS
            or fronts!={key for key,lot in lots.items() if lot['apertureKind']=='OpenStorefront'}):
        raise ValueError(f'Expected {sj.EXPECTED_STANDING} furnished buildings and '
                         f'{sj.EXPECTED_FRONTS} open commercial bays')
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
    from tools.art.lint_art import inspect_fbx_extended, arrangement_signature, neighbor_pairs, street_neighbors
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

    @lru_cache(maxsize=None)
    def shell_boxes(design):
        keys = [design]
        if design.startswith('SM_Landmark_'):
            roots = [design]
            if design.endswith('HarborShrine'):
                roots.append('SM_Landmark_SignalTower')
            keys = [root+suffix for root in roots for suffix in ('_Int','_Ext')]
        hulls = []
        for key in keys:
            ext = inspect_fbx_extended(sj.ROOT/catalog[key]['mesh'])
            hulls.extend(points for points,_ in ext.collision_hulls.values())
        vertices = np.asarray(hulls)*100
        return vertices.min(axis=1),vertices.max(axis=1)

    @lru_cache(maxsize=None)
    def lamp_bearing(design, xyz):
        mesh = inspect_fbx_extended(sj.ROOT/catalog[design]['mesh'])
        return lamp_bears_on_soffit(mesh, xyz)

    probes = total = feet = 0
    for space in layout['Spaces']:
        items = furnished_rooms(space)
        owner = space['buildingId']
        shapes[owner].append((space['floor'],arrangement_signature(items,catalog)))
        parents = {}
        for obj in items:
            total += 1
            hanging = obj['id']=='TradeLamp'
            if not hanging:
                bearing(obj['variant'])
            local = envelope(obj,catalog)
            box = [v+space['anchorCm'][i%3] for i,v in enumerate(local)]
            if any(overlaps(box,door) for door in doors[owner]):
                raise ValueError(f"{space['id']}: blocked door sweep")
            parents[obj['id']] = obj
            # ARCH-006 builds independently. On the integrated tree use the
            # real UBXs, not the nominal room volume, for stairs and openings.
            if '--shells' in sys.argv:
                low,high = shell_boxes(lots[owner]['design'])
                hits = ((box[:3]<high-.001) & (box[3:]>low+.001)).all(axis=1)
                if hits.any():
                    raise ValueError(f"{space['id']} {obj['id']}: shell intersection {low[hits][0]}")
                if hanging:
                    if not lamp_bearing(lots[owner]['design'],tuple(obj['offsetCm'])):
                        raise ValueError(f"{space['id']}: missing lamp bearing")
                elif obj['supportId']=='Ground':
                    levels = abs(high[:,2]-box[2])<.001
                    for x in (box[0],box[3]):
                        for y in (box[1],box[4]):
                            inside = ((low[:,:2]-.001<=(x,y)) & ((x,y)<=high[:,:2]+.001)).all(axis=1)
                            if not (levels & inside).any():
                                raise ValueError(f"{space['id']} {obj['id']}: no floor at {x},{y},{box[2]}")
                            feet += 1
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
    pairs = set(neighbor_pairs(list(lots.values())))
    pairs.update(tuple(sorted(p)) for p in street_neighbors(lots.values(),layout['Links']))
    for a,b in sorted(pairs):
        if sorted(shapes[a])==sorted(shapes[b]):
            raise ValueError(f'{a}/{b}: duplicate neighboring arrangements')
    if feet:
        print(f'{shell_boxes.cache_info().currsize} shell designs, {feet} floor corners, zero hull intersections')
    print(f"{len(shapes)} buildings, {len(layout['Spaces'])} rooms, "
          f"{sum(s['hasOpenFrontCounter'] for s in layout['Spaces'])} open fronts")
    print(f'{bearing.cache_info().currsize} models, {total} items, {probes} FBX corner contacts, '
          f"{len(pairs)} neighbors, {len(layout['Doors'])} sweep envelopes: PASS")


def studies(presets):
    spaces = {s['id']:s for s in sj.load_layout()['Spaces']}
    upper = '--upper' in sys.argv
    rows = {}
    for p in presets:
        for app in p['applications']:
            space = spaces[app['spaceId']]
            if upper and space['floor']!=1:
                continue
            if space['hasOpenFrontCounter']:
                kind = 'Wide' if space['clearBoxCm'][3]>=320 else 'Narrow'
                name = 'Storefront_'+kind+'_'+p['layout']
            else:
                name = space['layout'] if 'furniture' in app else p['id']
            if name not in rows:
                rows[name] = apply_task(p,app)
    selected = rows.keys() & set(sys.argv)
    return [(name,items) for name,items in sorted(rows.items(),key=lambda r:r[0].startswith('LM_'))
            if not selected or name in selected]


def studio():
    fine.PREVIEW = PREVIEW
    scene = fine.studio()
    scene.render.threads = 2
    scene.render.use_persistent_data = True
    return scene


def object_sheets():
    """The same five-ray inspection rig as ART-030, with a two-core limit."""
    import bpy
    rows = [r for r in sj.load_catalog().values() if r['artId']=='ART-026']
    selected = [r for r in rows if r['id'] in sys.argv]
    rows = selected or rows
    scene = studio()
    scene.camera.location.z = 600
    scene.camera.data.type = 'ORTHO'
    scene.camera.data.ortho_scale = 1024
    for start in range(0,len(rows),4):
        group = rows[start:start+4]
        for index,row in enumerate(group):
            fine.contact(scene,row,make(row).mesh(),index)
        fine.shade()
        fine.render(scene,group[0]['id']+'-'+group[-1]['id'][-2:])
        for obj in list(scene.objects):
            if obj.type in ('FONT','MESH'):
                bpy.data.objects.remove(obj,do_unlink=True)


def room_sheets(presets):
    """--rooms [names] for perspective; --rooms --group for A–D/landmark contacts."""
    import bpy
    from mathutils import Vector,Quaternion
    scene = studio()
    catalog = sj.load_catalog()
    meshes = {}
    rows = studies(presets)
    count = 4 if '--group' in sys.argv else 1
    cam = scene.camera
    if count==1:
        # A warm, soft practical over the serving surface in the dry studio.
        lamp = bpy.data.lights.new('Serving light','AREA')
        lamp.energy = 135000
        lamp.size = 90
        lamp.color = (1,.64,.31)
        practical = fine.instance(lamp)
    if count==4:
        cam.location.z = 1100
        cam.data.type = 'ORTHO'
        cam.data.ortho_scale = 1024
    for start in range(0,len(rows),count):
        group = rows[start:start+count]
        for index,(name,items) in enumerate(group):
            bounds = [envelope(o,catalog) for o in items]
            low = Vector(tuple(map(min,zip(*(a[:3] for a in bounds)))))
            high = Vector(tuple(map(max,zip(*(a[3:] for a in bounds)))))
            center = (high+low)/2
            side = 1 if center.x<0 else -1
            if count==4:
                ray = (side*.38,-1,.77) if name.startswith('LM_') else (side,-.55,.74)
                rot = Vector(ray).to_track_quat('Z','Y').inverted()
                pos = Vector((-256+512*(index%2),240-512*(index//2),0))
                scale = 455/(high-low).length
                label = bpy.data.curves.new(name,'FONT')
                label.body = name
                label.size = 24
                fine.instance(label).location = pos+Vector((-232,228,0))
            else:
                # Neutral dry bay. Stage deck and room elevation are measured
                # in the local frame; no kit cutaway passed off as game evidence.
                rot,scale,pos = Quaternion(),1,center
                if name!='LM_TowerStairs':
                    bpy.ops.mesh.primitive_plane_add(size=1600,location=(*center.xy,low.z))
                    bpy.context.object.data.materials.append(bpy.data.materials.get('FurnitureWoodWrapDry')
                                                            or bpy.data.materials.new('FurnitureWoodWrapDry'))
                target = Vector(items[0]['offsetCm'])+Vector((0,0,80))
                practical.location = target+Vector((0,-15,162))
                if name.startswith('Storefront_'):
                    target += Vector((12,40,23))
                    cam.location = Vector((-46,target.y-295,165))
                    if '--aisle' in sys.argv:
                        target.x = center.x
                        cam.location = Vector((center.x+55,low.y-((high.x-low.x)*1.15),165))
                else:
                    cam.location = target+Vector((side*260,-192,85))
                cam.rotation_euler = (target-cam.location).to_track_quat('-Z','Y').to_euler()
                cam.data.lens = 33
            for o in items:
                key = o['variant']
                if key not in meshes:
                    row = catalog[key]
                    if row['artId']=='ART-028':
                        import build_shuangjin_doors_props as lighting
                        if not bpy.data.materials.get('LanternEmissiveClamp'):
                            lighting.preview_stock()
                        lamp = lighting.model(row,preview=True)
                        meshes[key] = lamp.data
                        bpy.data.objects.remove(lamp,do_unlink=True)
                    else:
                        meshes[key] = (make if row['artId']=='ART-026' else fine.make)(row).mesh()
                obj = fine.instance(meshes[key])
                obj.location = pos+rot @ ((Vector(o['offsetCm'])-center)*scale)
                obj.rotation_mode = 'QUATERNION'
                obj.rotation_quaternion = rot @ Quaternion((0,0,1),radians(o['yawDeg']))
                obj.scale = (scale,)*3
        fine.shade()
        prefix = 'Group_' if count==4 else 'UpperDry_' if '--upper' in sys.argv else 'Room_'
        fine.render(scene,('Aisle_' if '--aisle' in sys.argv else prefix)+group[0][0])
        for obj in list(scene.objects):
            if obj.type in ('FONT','MESH'):
                bpy.data.objects.remove(obj,do_unlink=True)


def _box_from_span(variant, offset, yaw, catalog):
    x, y, z = offset
    w, d, h = catalog[variant]['spanCm']
    if yaw % 180:
        w, d = d, w
    return (x - w / 2.0, y - d / 2.0, z, x + w / 2.0, y + d / 2.0, z + h)


def _boxes_overlap(a, b):
    return all(max(a[i], b[i]) < min(a[i + 3], b[i + 3]) - 0.001 for i in range(3))


def place_in_room_box(variant, yaws, room_box, blocked, catalog, *,
                      prefer_front=False, prefer_west=False, reserve_fixture_pad=False):
    """Deterministic greedy placement inside room clearBox respecting corridor & exclusions."""
    x0, y0, _, x1, y1, _ = room_box
    ys_front = list(range(int(y0) + 28, int(y1) - 24, 12))
    ys = ys_front if prefer_front else list(reversed(ys_front))
    xs_east = list(range(int(x1) - 24, 108, -12))
    xs_west = list(range(int(x0) + 24, -108, 12))
    xs = (xs_west + xs_east) if prefer_west else (xs_east + xs_west)
    extra = list(blocked)
    if reserve_fixture_pad:
        extra.append((x0, y0, 0, x0 + 96, y0 + 180, 340))
    for yaw in yaws:
        w, d, _ = catalog[variant]['spanCm']
        if yaw % 180:
            w, d = d, w
        for y in ys:
            if y - d / 2.0 < y0 + 2.0 or y + d / 2.0 > y1 - 2.0:
                continue
            for x in xs:
                if x - w / 2.0 < x0 + 2.0 or x + w / 2.0 > x1 - 2.0:
                    continue
                if x - w / 2.0 < 100.0 and x + w / 2.0 > -100.0:
                    continue
                cand_env = _box_from_span(variant, (float(x), float(y), 0.0), yaw, catalog)
                if not any(_boxes_overlap(cand_env, other) for other in extra):
                    return (float(x), float(y), 0.0), yaw
    return None


def compose_profile_modular_room(
    space,
    lot,
    catalog,
    profile,
    seed,
    *,
    counter_front_offset,
    cab_upper_xy=(190, -120),
    floor2_stock='D37',
    table_offsets=((38, 16), (-48, 22), (-34, -4), (38, -18)),
    screen_style=3,
    keepsake_code=None,
    wrap_seat_style=True,
):
    """Shared profile-driven 3-layer modular room composer for D2/D5 sub-zones."""
    (
        shelf_style, service_key, work_code, tool_code, cup_code, sample_code,
        up_tbl, up_seat, up_cab, up_work, up_use, up_wear,
    ) = profile
    _, front, _, w, _, _ = space['clearBoxCm']
    flr = space['floor']
    if space['hasOpenFrontCounter']:
        serving = catalog[lot['storefrontFrame']]['sockets']['Serving'][0]
        x = max(60 - w, min(-180, int(serving) - 20))
        y = front + counter_front_offset
        server = primary(4, 4, (x, y), 0)
        server['id'] = 'Counter'
        shelf = primary(shelf_style, 3, (max(-w + 69, x - 18), front + 168), 0)
        shelf['id'] = 'Shelves'
        result = [
            server,
            shelf,
            on_top(server, 'Kettle', model('D13'), (40, 0), 'Functional'),
            on_top(server, 'Tea', model('D17'), (-5, 0), 'Functional'),
            on_top(server, 'Cup', model(cup_code), (-44, -10)),
            on_top(server, 'Sample', model(sample_code), (-44, 8)),
        ]
        if w >= 320:
            side = primary(4, 4, (x - 82, front + 66), 90)
            side['id'] = 'Return'
            result.append(side)
            for idx, (code, u, v) in enumerate(SERVICE[service_key]):
                result.append(on_top(side, f'Wares{idx}', model(code), (u, v),
                                     'Functional' if code.startswith('D') else 'Incidental'))
            tbl = primary(2, 0, (w - 60, front + 100), -90)
            result.append(tbl)
            for idx, delta in enumerate((-39, 40)):
                st = primary(1, 1, (w - 151, tbl['offsetCm'][1] + delta), 90)
                st['id'] = f'Stool{idx}'
                result.append(st)
            for idx, (code, u, v) in enumerate(SERVICE['tea']):
                result.append(on_top(tbl, f'Dining{idx}', model(code), (u, v),
                                     'Functional' if code.startswith('D') else 'Incidental'))
        else:
            rail_obj = primary(2, 4, (w - 24, front + 84), -90)
            result.extend((
                rail_obj,
                primary(1, 1, (w - 84, front + 138), 90),
                on_top(rail_obj, 'Tray', model('D17'), (-25, 0), 'Functional'),
                on_top(rail_obj, 'Bowl', model(cup_code), (25, 1)),
            ))
        bench = primary(0, 0, (-w + 44, front + 296), 90)
        bench['id'] = 'WorkBench'
        result.extend((
            bench,
            on_top(bench, 'Work', model(work_code), (-38, 0)),
            on_top(bench, 'TradeTools', model(tool_code), (36, 0), 'Functional'),
            on_top(bench, 'Wear', model('W2'), (-38, -27)),
        ))
    else:
        tbl_style = up_tbl if flr > 0 else (up_tbl + 1) % 7
        if tbl_style == 2:
            tbl_style = 4
        seat_next = (up_seat + 1) % 6 if wrap_seat_style else (up_seat + 1)
        seat_style = up_seat if flr > 0 else seat_next
        cab_style = up_cab if flr > 0 else shelf_style
        table_obj = primary(tbl_style, 0, (-188, -110 if flr == 0 else 80), 0)
        table_obj['id'] = 'F0'
        seat_obj = primary(seat_style, 1, (-188, -210 if flr == 0 else -20), 0)
        seat_obj['id'] = 'F1'
        cab_xy = (190, 140) if flr == 0 else cab_upper_xy
        cab_obj = primary(cab_style, 3, cab_xy, 180)
        cab_obj['id'] = 'F3'
        stock_code = 'D31' if flr == 0 else ('D37' if flr == 1 else floor2_stock)
        stock_obj = item('Stock', model(stock_code), (190, -160 if flr == 0 else 150, 0), 0, 'Functional')
        work_pick = work_code if flr == 0 else up_work
        use_pick = cup_code if flr == 0 else up_use
        t_tools, t_hand, t_work, t_use = table_offsets
        result = [
            table_obj,
            seat_obj,
            cab_obj,
            stock_obj,
            on_top(table_obj, 'Tools', model(tool_code), t_tools, 'Functional'),
            on_top(table_obj, 'AtHand', model(sample_code), t_hand),
            on_top(table_obj, 'Work', model(work_pick), t_work),
            on_top(table_obj, 'Use', model(use_pick), t_use),
        ]
        if flr == 2:
            scr = primary(screen_style, 5, (190, 20), 90)
            scr['id'] = 'F5'
            result.append(scr)
        result.append(item('Contact', model(up_wear), (-188, 170, 0), 0, 'Incidental'))
        if keepsake_code:
            result.append(on_top(table_obj, 'Keepsake', model(keepsake_code), (-6, 18)))

    berths = fit_bay({'items': result, 'id': space['id']}, space, lot, [], catalog, seed)
    if lot['design'] in sj.HILL_STAIRS and not space['hasOpenFrontCounter']:
        # The two tall weavers' homes. Keep stock by the work surface,
        # with the ground cabinet open to the aisle under the turn.
        # Upstairs, use the back shrine wall and then the front gallery.
        berths['F3'] = ((-306, 275, 90), (270, 314, 0), (-215, -268, 180))[flr]
        berths['Stock'] = ((-130, 52, 90), (154, 306, 0), (292, -239, 180))[flr]
    parents = {obj['id']: obj for obj in result}
    fitted = []
    for obj in result:
        parent = parents.get(obj['supportId'], obj)
        px, py, yaw = berths[parent['id']]
        local = sj.local_cm(obj['offsetCm'], parent['offsetCm'], parent['yawDeg'])
        pos = sj.transform_cm(local, (px, py, 0), yaw)
        fitted.append(dict(obj, offsetCm=list(map(round, pos)), yawDeg=yaw + obj['yawDeg'] - parent['yawDeg']))
    return fitted


def compose_greedy_3layer_room(
    space,
    lot,
    catalog,
    spec,
    bounds_probe=None,
    *,
    top_mode='snap_oblong',
    extra_blocked=(),
    extra_table_items=(),
    add_household_traces=False,
):
    """Shared greedy 3-layer room composer for D2 SubZone_D/E and D5 SubZone_C."""
    main_var, seat_var, shelf_var, work_var, func_a, func_b, inc_a, inc_b, inc_c, inc_yaws = spec
    room_box = tuple(v - space['anchorCm'][i % 3] for i, v in enumerate(space['clearBoxCm']))
    blocked = list(exclusion_boxes(space, lot)) + list(extra_blocked)
    items = []
    placed_env = {}

    def top_z(variant):
        if callable(bounds_probe):
            val = bounds_probe(variant)
            if val is not None:
                return float(val)
        return float(catalog[variant]['spanCm'][2])

    def add_ground(item_id, variant, yaws, *, prefer_front=False, prefer_west=False, reserve_pad=False):
        hit = place_in_room_box(
            variant, yaws, room_box, blocked, catalog,
            prefer_front=prefer_front, prefer_west=prefer_west, reserve_fixture_pad=reserve_pad,
        )
        if hit is None and reserve_pad:
            hit = place_in_room_box(
                variant, yaws, room_box, blocked, catalog,
                prefer_front=prefer_front, prefer_west=prefer_west, reserve_fixture_pad=False,
            )
        if hit is None:
            return None
        pos, yaw = hit
        if lot['design'] in sj.HILL_STAIRS:
            # Give the household its shelf on the room side of the
            # stair. Open the drawers and serving side towards the aisle.
            if item_id == 'Shelves' and space['floor']:
                pos, yaw = ((314, -12, 0), -90) if space['floor'] == 1 else ((-234, -265, 0), 180)
            elif item_id in ('SideStation', 'Shelves') and pos[0] > 0 and yaw == 90:
                yaw = -90
        obj = {
            'id': item_id,
            'variant': variant,
            'offsetCm': [int(round(pos[0])), int(round(pos[1])), 0],
            'yawDeg': yaw,
            'supportId': 'Ground',
            'layer': 'Primary',
        }
        cand_env = _box_from_span(variant, pos, yaw, catalog)
        blocked.append(cand_env)
        placed_env[item_id] = cand_env
        items.append(obj)
        return obj

    def add_on_top(parent, item_id, variant, dx, dy, layer, rel_yaw=0):
        p_env = placed_env[parent['id']]
        cw, cd, ch = catalog[variant]['spanCm']
        if top_mode == 'snap_oblong' and abs(cw - cd) > 16.0:
            rel_yaw = int(round(rel_yaw / 90.0)) * 90
        final_yaw = (parent['yawDeg'] + rel_yaw) % 360
        tz = top_z(parent['variant'])
        if top_mode == 'rotated_aabb':
            rad = radians(final_yaw)
            cos_a, sin_a = abs(cos(rad)), abs(sin(rad))
            bi_w, bi_d = (cd, cw) if final_yaw % 180 else (cw, cd)
            ew = max(cw * cos_a + cd * sin_a, bi_w)
            ed = max(cw * sin_a + cd * cos_a, bi_d)
            cx = float(round(max(p_env[0] + ew / 2.0 + 4.5, min(p_env[3] - ew / 2.0 - 4.5, parent['offsetCm'][0] + dx))))
            cy = float(round(max(p_env[1] + ed / 2.0 + 4.5, min(p_env[4] - ed / 2.0 - 4.5, parent['offsetCm'][1] + dy))))
            cand_env = (cx - ew / 2.0, cy - ed / 2.0, tz, cx + ew / 2.0, cy + ed / 2.0, tz + ch)
            if cand_env[0] < p_env[0] + 3.5 or cand_env[3] > p_env[3] - 3.5 or cand_env[1] < p_env[1] + 3.5 or cand_env[4] > p_env[4] - 3.5:
                return None
            if cand_env[5] > room_box[5]:
                return None
            padded = (cand_env[0] - 1.0, cand_env[1] - 1.0, cand_env[2], cand_env[3] + 1.0, cand_env[4] + 1.0, cand_env[5])
            if any(_boxes_overlap(padded, prev) for prev in placed_env.values()):
                return None
            offset_cm = [int(cx), int(cy), tz]
        else:
            ew, ed = (cd, cw) if final_yaw % 180 else (cw, cd)
            cx = max(p_env[0] + ew / 2.0 + 2.0, min(p_env[3] - ew / 2.0 - 2.0, parent['offsetCm'][0] + dx))
            cy = max(p_env[1] + ed / 2.0 + 2.0, min(p_env[4] - ed / 2.0 - 2.0, parent['offsetCm'][1] + dy))
            offset_cm = [round(cx), round(cy), tz]
            if top_mode == 'snap_oblong':
                cand_env = envelope({'variant': variant, 'offsetCm': offset_cm, 'yawDeg': final_yaw}, catalog)
            else:
                cand_env = (cx - ew / 2.0, cy - ed / 2.0, tz, cx + ew / 2.0, cy + ed / 2.0, tz + ch)
            if cand_env[0] < p_env[0] + 1.0 or cand_env[3] > p_env[3] - 1.0 or cand_env[1] < p_env[1] + 1.0 or cand_env[4] > p_env[4] - 1.0:
                return None
            if cand_env[5] > room_box[5]:
                return None
            if any(_boxes_overlap(cand_env, prev) for prev in placed_env.values()):
                return None
        obj = {
            'id': item_id,
            'variant': variant,
            'offsetCm': offset_cm,
            'yawDeg': final_yaw,
            'supportId': parent['id'],
            'layer': layer,
        }
        placed_env[item_id] = cand_env
        items.append(obj)
        return obj

    is_gf = space['floor'] == 0
    if space['hasOpenFrontCounter']:
        counter = add_ground('Counter', main_var, (0, 90, 180, -90), prefer_front=True, reserve_pad=is_gf)
        if counter is None:
            counter = add_ground('Counter', 'SM_Int_Furniture_05', (0, 90, 180, -90), prefer_front=True)
        add_ground('Shelves', shelf_var, (90, -90, 0, 180), prefer_front=False, prefer_west=False, reserve_pad=is_gf)
        bench = add_ground('WorkBench', work_var, (90, -90, 0, 180), prefer_front=False, prefer_west=True, reserve_pad=is_gf)
        add_ground('Seat', seat_var, (0, 90, 180, -90), prefer_front=True, prefer_west=False, reserve_pad=is_gf)
        if counter is not None:
            add_on_top(counter, 'TradeWares', func_a, -22, 0, 'Functional', 0)
            add_on_top(counter, 'FrontSample', inc_a, 24, 4, 'Incidental', inc_yaws[0])
        if bench is not None:
            add_on_top(bench, 'WorkTools', func_b, -28, 0, 'Functional', 0)
            add_on_top(bench, 'WorkDetail', inc_b, 26, 6, 'Incidental', inc_yaws[1])
            add_on_top(bench, 'WorkNote', inc_c, 26, -18, 'Incidental', inc_yaws[2])
        elif counter is not None:
            add_on_top(counter, 'FrontDetail', inc_b, 2, -6, 'Incidental', inc_yaws[1])
    else:
        table_obj = add_ground('MainTable', main_var, (0, 90, 180, -90), prefer_front=False, prefer_west=False, reserve_pad=is_gf)
        if table_obj is None:
            table_obj = add_ground('MainTable', 'SM_Int_Furniture_05', (0, 90, 180, -90), prefer_front=False)
        add_ground('Seat', seat_var, (0, 90, 180, -90), prefer_front=False, prefer_west=False, reserve_pad=is_gf)
        add_ground('Shelves', shelf_var, (90, -90, 0, 180), prefer_front=False, prefer_west=True, reserve_pad=is_gf)
        secondary = add_ground('SideStation', work_var, (90, -90, 0, 180), prefer_front=True, prefer_west=False, reserve_pad=is_gf)
        if table_obj is not None:
            add_on_top(table_obj, 'StationTools', func_a, -36, 0, 'Functional', 0)
            add_on_top(table_obj, 'ActivityA', inc_a, 28, 12, 'Incidental', inc_yaws[0])
            add_on_top(table_obj, 'ActivityB', inc_b, 32, -16, 'Incidental', inc_yaws[1])
            for ext_id, ext_var, ext_dx, ext_dy, ext_layer, ext_yaw in extra_table_items:
                add_on_top(table_obj, ext_id, ext_var, ext_dx, ext_dy, ext_layer, ext_yaw)
        if secondary is not None:
            add_on_top(secondary, 'SideTools', func_b, -24, 0, 'Functional', 0)
            add_on_top(secondary, 'SideTrace', inc_c, 26, 4, 'Incidental', inc_yaws[2])
        elif table_obj is not None:
            add_on_top(table_obj, 'ActivityC', inc_c, 0, -18, 'Incidental', inc_yaws[2])
        if add_household_traces and table_obj is not None:
            for dx, dy in ((0, -25), (6, 25), (-55, 26), (56, -24)):
                if add_on_top(table_obj, 'LastSip', 'SM_Trace_Ceramic_09', dx, dy, 'Incidental'):
                    break
            for dx, dy in ((-4, 24), (34, -22), (-39, 20), (56, 19)):
                if add_on_top(table_obj, 'Unfinished', inc_c, dx, dy, 'Incidental', inc_yaws[2]):
                    break

    return items


def main():
    if '--assets' in sys.argv:
        names = sys.argv[sys.argv.index('--assets')+1:]
        catalog = sj.load_catalog()
        if not names or len(names)!=len(set(names)) or any(
                k not in catalog or catalog[k]['artId']!='ART-026' for k in names):
            raise ValueError('Expected unique ART-026 model IDs after --assets')
        fine.export([catalog[k] for k in names],make)
        return
    if '--verify' in sys.argv:
        verify_staging()
        return
    if '--sheets' in sys.argv:
        object_sheets()
        return
    presets = rooms()
    if '--rooms' in sys.argv:
        room_sheets(presets)
        return
    pages = sj.write_table(ROOMS,presets)
    assignments.cache_clear()
    if sj.read_table(ROOMS)!=sorted(presets,key=lambda p:p['id']):
        raise ValueError('Room table readback differs')
    print(f'{len(presets)} templates, {len(assignments())} room applications, {pages} pages')
    if '--tables-only' not in sys.argv:
        fine.build_family('ART-026',make)


if __name__ == '__main__':
    main()
