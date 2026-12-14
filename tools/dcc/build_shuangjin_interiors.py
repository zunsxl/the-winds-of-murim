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


def tea_pair(m):
    """Two independently seated tea tables; preserve the gap even in collision."""
    for x in (-38,38):
        if x<0:
            m.spin((x,0,72),(74,80,6),DISK,WOOD,48)
            m.spin((x,0,0),(52,52,72),[(.98,0),(1,.06),(.86,.1),(.38,.18),
                   (.31,.25),(.25,.76),(.46,.88),(.85,.94),(.88,1)],WOOD,32)
            for z in (5,15,57,68):
                m.hoop((x,0,z),(23 if z in (5,68) else 9,)*2,.85,BRASS)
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
        for j in range(4):
            u = x+11*(j-1.5)
            m.cord([(u,-18,z+5.5),(u,15,z+5.5)],5.5,(BLUE,LINEN,7,JADE)[j],16)
            m.cord([(u,-19,z+5.5),(u,-18,z+5.5)],2,9)
        fine.fold(m,(x,0,z+11),(44,33,14),BLUE,2)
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
    if number in (1,7,17,22,23,28,29,31,37,43,45,46):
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
# Canonical compact bay: wall bench, rear return, service island, front counter.
# issue() seats this bay on the solid side of the actual L-shaped stair cut.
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
CATEGORIES = dict(F='Furniture',D='Decor',C='Ceramic',B='Document',T='Textile',
                  P='Personal',E='Meal',M='Medicine',W='Wear')


def model(code):
    return stem(CATEGORIES[code[0]],int(code[1:]))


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
    'Atrium': [('F13',-247,12,90,'tea'),('F14',-159,-26,-90),('F14',-159,52,-90),
               ('F18',-404,-43,90),('F37',252,98,-90,'supper'),('F8',159,60,90),('F8',159,141,90)],
    'ClothStage': [('F17',-188,48,90,'hospitality'),('F5',184,45,-90,'lamp')],
    # Seat both ends of each table on the narrow strip inside the atrium rail.
    'DiningGalleries': [('F13',-260,26,0,'tea'),('F14',-380,32,180),('F14',-141,23,180),
                        ('F37',260,29,0,'supper'),('F8',141,36,180),('F8',380,24,180)],
    'Kitchen': [('F7',-161,-62,90,'prep'),('F10',152,-68,-90),('D31',128,42,0),('D37',170,34,0)],
    'Guestrooms': [('F3',-319,58,90),('F6',-278,-124,0),('F1',247,37,-90,'guest'),
                   ('F2',156,30,90),('F4',274,202,0),('D2',-175,123,0)],
    'EntranceCourt': [('F25',-268,60,90,'tally'),('F26',-167,87,-90),('F41',289,32,-90,'scrolls'),('F24',350,30,-90)],
    'ReceptionHall': [('F43',-327,202,0,'tribute'),('F44',-273,115,0),('F24',-331,285,0),
                      ('F17',314,228,0,'hospitality'),('F14',391,132,0),('F14',279,132,0)],
    'CouncilChamber': [('F19',-237,-89,90,'council'),('F19',-237,67,90,'supper'),
                       ('F20',-148,-89,-90),('F20',-148,45,-90),
                       ('F24',-377,-86,90),('F41',270,-106,-90,'scrolls')],
    'AdminOffices': [('F40',161,62,-90),('F23',-159,66,90,'lamp'),('F20',-154,-41,0),('D24',152,-52,0)],
    'InspectionYard': [('F25',-267,63,90,'weigh'),('F27',272,70,-90,'customs'),('F28',-346,71,90),
                       ('D30',163,25,0),('D37',161,72,0),('D31',159,121,0)],
    'DeclarationCounters': [('F25',-287,204,0,'clerk'),('F26',-172,191,90),('F25',310,205,0,'tally'),
                            ('D30',174,179,0)],
    'WeighingScales': [('F25',-162,-92,90,'weigh'),('F29',163,-53,-90,'stock')],
    'RecordsArchive': [('F40',-309,64,90),('F22',310,-63,-90),('F37',-181,13,90,'clerk'),
                       ('F41',165,142,0,'scrolls'),('F38',167,54,0)],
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
    'OfferingCourt': [('F43',-299,143,90,'prayer'),('F48',-360,145,90),('F47',222,-143,-90,'sutra'),
                      ('T3',-178,104,90),('T7',-178,202,90)],
    'Sanctuary': [('F43',-247,16,0,'tribute'),('F47',-261,-149,0,'votive'),
                  ('T19',-236,-60,0),('T23',-135,15,90),('F48',-257,-206,0)],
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
    # Mirror floor centers, never scale or lettering. Reapply the same local
    # table setting on its new parent so even the unlike tea tops stay in order.
    result.extend(app['additional'])
    parents = {obj['id']:obj for obj in base}
    bank,shift = app['bank'],app['shiftCm']
    resolved = []
    for obj in result:
        x,y,z = obj['offsetCm']
        yaw = obj['yawDeg']
        if bank==1:
            parent = parents.get(obj['supportId'])
            if parent:
                if parent['yawDeg']%180==0:
                    x = 2*parent['offsetCm'][0]-x
                else:
                    y = 2*parent['offsetCm'][1]-y
            yaw = -yaw
        resolved.append(dict(obj,offsetCm=[bank*(shift-x),y,z],yawDeg=yaw))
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
        app['furniture'] = landmark(space)
        return app
    # build_shuangjin_kits.shell rotates stair_plan for these four designs.
    app['bank'] = 1 if int(lot['design'][-2:]) in (2,4,5,8) else -1
    app['shiftCm'] = space['clearBoxCm'][3]-300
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
        if not space['layout'].startswith('LM_') and (min(abs(a[0]),abs(a[3]))<box[3]-176 or a[1]<box[1]+180):
            raise ValueError(f'{key}: stair or swing exclusion')
        for other,b in seen.items():
            if overlaps(a,b):
                raise ValueError(f'{key}: overlaps {other}: {a}, {b}')
        parent = obj['supportId']
        if parent!='Ground':
            b = seen[parent]
            if a[2]!=b[5] or any(a[i]<b[i]+1 or a[i+3]>b[i+3]-1 for i in (0,1)):
                raise ValueError(f'{key}: incomplete support: {a}, {b}')
        elif space['layout']=='LM_TowerStairs':
            turn = TURNS.index(tuple(1 if v>0 else -1 for v in obj['offsetCm'][:2]))
            if a[2]!=106*turn or min(abs(a[1]),abs(a[4]))<58 or a[5]-a[2]>.601:
                raise ValueError(f'{key}: not on turning boards')
        elif a[2]!=(39 if space['layout']=='LM_ClothStage' else 0):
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

    probes = total = feet = 0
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
            # ARCH-006 builds independently. On the integrated tree use the
            # real UBXs, not the nominal room volume, for stairs and openings.
            if '--shells' in sys.argv:
                low,high = shell_boxes(lots[owner]['design'])
                hits = ((box[:3]<high-.001) & (box[3:]>low+.001)).all(axis=1)
                if hits.any():
                    raise ValueError(f"{space['id']} {obj['id']}: shell intersection {low[hits][0]}")
                if obj['supportId']=='Ground':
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
    pairs = neighbor_pairs(list(lots.values()))
    for a,b in pairs:
        if sorted(shapes[a])==sorted(shapes[b]):
            raise ValueError(f'{a}/{b}: duplicate neighboring arrangements')
    if feet:
        print(f'{shell_boxes.cache_info().currsize} shell designs, {feet} floor corners, zero hull intersections')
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
            name = space['layout'] if 'furniture' in app else p['id']
            if name not in rows:
                rows[name] = apply_task(p,app)
    selected = rows.keys() & set(sys.argv)
    return [(name,items) for name,items in sorted(rows.items(),key=lambda r:r[0].startswith('LM_'))
            if not selected or name in selected]


def room_sheets(presets):
    """--rooms [names] for perspective; --rooms --group for A–D/landmark contacts."""
    import bpy
    from mathutils import Vector,Quaternion
    scene = fine.studio()
    scene.render.use_persistent_data = True
    catalog = sj.load_catalog()
    meshes = {}
    rows = studies(presets)
    count = 4 if '--group' in sys.argv else 1
    cam = scene.camera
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
                cam.location = target+Vector((side*260,-192,85))
                cam.rotation_euler = (target-cam.location).to_track_quat('-Z','Y').to_euler()
                cam.data.lens = 33
            for o in items:
                key = o['variant']
                if key not in meshes:
                    row = catalog[key]
                    meshes[key] = (make if row['artId']=='ART-026' else fine.make)(row).mesh()
                obj = fine.instance(meshes[key])
                obj.location = pos+rot @ ((Vector(o['offsetCm'])-center)*scale)
                obj.rotation_mode = 'QUATERNION'
                obj.rotation_quaternion = rot @ Quaternion((0,0,1),radians(o['yawDeg']))
                obj.scale = (scale,)*3
        fine.shade()
        prefix = 'Group_' if count==4 else 'UpperDry_' if '--upper' in sys.argv else 'Room_'
        fine.render(scene,prefix+group[0][0])
        for obj in list(scene.objects):
            if obj.type in ('FONT','MESH'):
                bpy.data.objects.remove(obj,do_unlink=True)


def main():
    if '--verify' in sys.argv:
        verify_staging()
        return
    presets = rooms()
    if '--rooms' in sys.argv:
        room_sheets(presets)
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
