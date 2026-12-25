"""Pier one's balance. A short pan arm and a longer graduated beam.

The iron saddle bears on two brass journals. Three stays run up from
the low bowl and a second hook holds the sliding poise. The spare
weights nest in a tray behind the tally slips. Centimetres.
"""

from math import cos, pi, sin, tau

from build_shuangjin_doors_props import (
    BRASS, CORD, IRON, LINEN, PAPER, SACK, SIDES, WOOD,
)
from .quay_freight import _binding, _rim, _timber
from .shipyard_stocks import CEDAR, RED


def _frame(m):
    for x in (-84,84):
        m.box(WOOD,(x,0,5),(13,81,10),1.5)
    for side in SIDES:
        y = side*25
        _timber(m,(-105,y,12),(105,y,12),9,10)
        _timber(m,(-25,y,14),(-25,side*13,183),12,10,tip=.87)
        m.box(CEDAR,(-25,side*13,178),(16,12,13),1.1)
        for x in (-60,13):
            _timber(m,(x,y,14),(-25,side*21,65),7,7,tip=.81)
        for z in (157,170):
            m.box(RED,(-25,side*(13+.068*(183-z)),z),(12,10.8,4),.74)
        m.box(IRON,(-25,side*13,185),(15,13,5),.9)
    m.block((0,0,10),(206,64,20))
    m.block((-25,0,98),(15,51,170))
    m.line(IRON,[(-25,-22,178),(-25,22,178)],4.5,16)
    for side in SIDES:
        m.line(BRASS,[(-25,side*20,178),(-25,side*23,178)],3.7,12)
    # Reading marks and ferrules lie flush along the weighing rod.
    _timber(m,(-79,0,178),(104,0,178),8,9,tip=.63,mat=CEDAR)
    for i in range(24):
        x = -4+i*4.28
        h = 3.5 if i%5 else 5.8
        for side in SIDES:
            y = side*(4.5-(x+79)*.009)
            m.line(BRASS,[(x,y,181-h),(x,y,181)],.51,6)
    for x in (-76,-50,-43,-7,97,102):
        m.box(IRON,(x,0,178),(3.2,10,9),.6)
    # The pointer reads against the light face of a semicircular dial.
    _rim(m,RED,(-25,10,178),[(20,-1),(31,-1),(31,1),(20,1)],22,pi*.27,pi*.73)
    _rim(m,LINEN,(-25,11,178),[(21,-.22),(30,-.22),(30,.39),(21,.39)],22,pi*.29,pi*.71)
    for i in range(-5,6):
        t = pi*.5+pi*.038*i
        m.line(IRON,[(-25+r*cos(t),11.48,178+r*sin(t)) for r in (23+abs(i%2)*2,30)],.49,6)
    _timber(m,(-25,12,177),(-25,12,209),4.2,2,mat=IRON,edge=.42,tip=.32)
    for s in SIDES:
        _timber(m,(-25+s*4,13,183),(-25+s*14,10,199),3.6,2,mat=BRASS)
    m.block((9,0,178),(182,9,9))


def _pan(m):
    x = -71
    _rim(m,IRON,(x,0,169),[(4,-1.1),(6,-1.1),(6,1.1),(4,1.1)],18)
    m.line(IRON,[(x,0,164),(x,0,149),(x+3,0,143),(x+7,0,145),
                 (x+8,0,151)],1.53,9)
    m.turn(BRASS,(x,0),[(50,17),(51,22),(57,29),(62,33),
                        (63.7,34),(65,33),(64,31),(59,28),(54,21),(53,17)],32)
    for i in range(3):
        t = tau*i/3
        u,v = x+32*cos(t),32*sin(t)
        _binding(m,[(u,v,62),(u,v,69),(x+5+3*cos(t),3*sin(t),142),
                    (x+3,0,147),(x+4,-3,144)],1,7)
        m.line(IRON,[(u,v,62),(u,v,67)],2.1,10)
    # A small wrapped sample, held inside the flared lip.
    m.box(SACK,(x,1,63.35),(30,25,21),5)
    for u in (x-7,x+7):
        m.line(CORD,[(u,-12,59),(u,-12,71),(u,-8,75),(u,10,75),
                     (u,14,71),(u,14,58),(u,9,53.1)],.93,7)
    m.block((x,0,61),(61,61,22))


def _weight(m,x,y,z,r):
    m.turn(IRON,(x,y),[(z,r*.89),(z+2,r),(z+r,r*.97),
                       (z+r*1.38,r*.79),(z+r*1.51,r*.47)],16)
    m.turn(BRASS,(x,y),[(z+r*.37,r*.97),(z+r*.43,r*1.027),
                        (z+r*.68,r*1.024),(z+r*.71,r*.96)],16)
    _rim(m,BRASS,(x,y,z+1.69*r),[(.21*r,-1),(.34*r,-1),(.34*r,1),(.21*r,1)],16)


def balance(m):
    _frame(m)
    _pan(m)
    # Loose poise on its shoe. The loop catches the eye in the iron.
    x = 66
    m.box(IRON,(x,0,178),(6.5,11,10),1)
    _weight(m,x,0,109,13)
    m.line(IRON,[(x,-5,177),(x,-6,145),(x,-4,137),(x,0,134),
                 (x,4,137),(x,6,145),(x,5,177)],1.3,8)
    for i in range(4):
        m.box(WOOD,(48,-21+14*i,18),(104,13.8,5),.66)
    for i,r in enumerate((13,10,7,5)):
        _weight(m,14+i*24,7,20.5,r)
    m.box(PAPER,(49,-16,22),(49,17,3),.5)
    for x in (39,50):
        m.box(RED,(x,-16,24),(1,16,2),.13)
    m.block((48,0,28),(102,54,24))
    m.block((66,0,125),(26,26,31))
