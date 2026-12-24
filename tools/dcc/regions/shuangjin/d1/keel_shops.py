"""Keel Lane joinery. Working aprons, daylight panels and close-set sole mats."""

from math import cos, sin, tau

from build_shuangjin_kits import (
    DRY, LIME, STONE, TILE, WOOD, lattice, sj, workshop_stone,
)


def _cleat(m, x, y, bottom):
    m.box(WOOD,x,(y-21)/2,bottom,16,-y-9,12)
    m.box('tenon',x,y-4,bottom+1,9,1.8,8)
    m.turned(WOOD,x,y+1,bottom+5,[(2.3,0),(2.3,5),(1.7,6)],8,True)


def shopfront(m, half, style):
    """Front of a working bay, in doorway coordinates. Leave the centre free."""
    number = int(m.stem[-2:])
    _cleat(m,*sj.SHIPYARD_CLEATS[m.stem],sj.LANTERN_CLEAT_Z)
    for hand in (-1,1):
        a = hand*(half-20)
        b = hand*(half-75)
        # Open knee and its pegged horizontal return, on the room side
        # of the column. Keep a gap from the separately fitted signs.
        m.beam(WOOD,(a,1,246),(b,1,321),11,12)
        m.box(WOOD,a,1,240,15,18,17)
        m.box('tenon',a,-8,243,8,1,10)
        m.box(WOOD,(a+b)/2,1,309,abs(b-a),10,6)
        for i in (1,2):
            x = a+(b-a)*i/3
            m.box(DRY,x,1,251+25*i,5,5,61-25*i)
        # One pin joint per beam end, with an external wooden washer.
        m.turned(WOOD,a,-43,173,[(5.5,0),(5.5,2),(4,3)],10,True)
        m.turned(DRY,a,-45,173,[(2.3,0),(2.2,2.2)],8,True)

    if number==14:
        # Twin winding rails let the ropemaker leave the outer ends of
        # the skeins in the air. Each horn turns back towards its jamb.
        for hand in (-1,1):
            center = hand*(half+176)/2
            for h in (134,215):
                m.box(WOOD,center,19,h,half-194,8,6)
                for end in (-1,1):
                    x = center+end*(half-209)/2
                    m.box(WOOD,x,31,h-6,9,33,17)
                    m.box('tenon',x,14,h-1,5,2,7)
                for i in range(5):
                    x = center+18*(i-2)
                    m.turned(DRY,x,24,h+3,[(2.5,0),(2.5,13),(3.5,14),(2,17)],8,True)
    elif number in (15,18):
        # The chandler's pass-out hatch has a lipped ledge. The wider
        # fitting-out shop has two cut-outs to hold poles for inspection.
        jamb = (half+176)/2
        sill = 71 if style==4 else 82
        for hand in (-1,1):
            x = jamb+hand*(half-222)/2
            m.beam(WOOD,(x,sill-4,46),(x,sill-40,95),9,10)
            m.box(WOOD,x,sill-4,42,13,14,52)
            m.box('tenon',x,sill-43,91,9,3,7)
        m.box(WOOD,jamb,sill-40,101,half-191,5,6)
        if number==15:
            for x in (jamb-54,jamb+37):
                for hand in (-1,1):
                    m.beam(DRY,(x,sill-39,103),(x+hand*14,sill-39,122),9,6)
                    m.box(WOOD,x,sill-39,102,12,9,8)
        else:
            for i in range(6):
                m.box(DRY,jamb,sill-40,106+5*i,half-216,4,2.5)
            for x in (202,half-28):
                m.box(WOOD,x,sill-40,100,7,6,35)
    elif number==17:
        # Half-round pegs and a ladder rack for drying mesh on the
        # outward-opening bay. The door arc is inside the two racks.
        for hand in (-1,1):
            x = hand*(half+176)/2
            # Twin horns over the net rails. The western one takes a
            # lantern stay above the hip, on the narrow waist of the peg.
            corner = hand*(half-20)
            m.turned(TILE,corner,-42,381,[(8,0),(12,16),(12,22),(10,25),(7,28)],14)
            m.turned(WOOD,corner,-42,407,[(7,0),(9,3),(9,7),(6,10),
                                           (5.75,33),(8.5,35),(8.5,38),(5,41)],14)
            m.turned(DRY,corner,-42,421,[(6.45,0),(6.51,4),(5.92,5)],14)
            m.turned(TILE,corner,-42,446,[(6,0),(7.5,3),(6,6),(2.2,11)],14)
            for sign in (-1,1):
                u = x+sign*61
                m.box(WOOD,u,43,63,7,9,183)
                for z in (83,222):
                    m.box(WOOD,u,50,z,11,33,13)
            for i in range(9):
                m.box(DRY,x,41,77+i*19,125,6,6)
    else:
        # Sail loft. Chamfered lower weather board and three inset ribs.
        for side in (-1,1):
            x = side*(half+176)/2
            m.box(WOOD,x,40,62,half-189,38,7)
            for u in (x-34,x,x+34):
                m.beam(DRY,(u,56,32),(u,23,62),7,7)


def _lunette(m, x, z, size):
    """An eight-light wheel, open above the thin paper of the high side."""
    for i in range(16):
        a,b = (tau*j/16 for j in (i,i+1))
        def tip(angle,r):
            return x+r*cos(angle),5,z+r*sin(angle)
        m.beam(WOOD,tip(a,size),tip(b,size),4.6,5)
        if i%2==0:
            m.beam(DRY,tip(a,7),tip(a,size),3,3.8)
    m.turned(WOOD,x,8,z,[(9,0),(9,5),(6,6)],12,True)
    m.turned(TILE,x,3,z,[(4,0),(3.4,2)],10,True)


def loft_wall(m, half, depth, level, side):
    """House all the light screens in 19.6 cm, clear of the stair handrail."""
    with m.at(y=-depth):
        sill = 104 if level else 146
        head = 262
        m.box(LIME,0,13,0,2*half-2,12,sill,hit=True)
        m.box(LIME,0,13,head,2*half-2,12,360-head,hit=True)
        m.box(WOOD,0,10,327,2*half-4,18,26)
        m.box(WOOD,0,9,sill-11,2*half-3,17,13)
        m.box(WOOD,0,9,head-4,2*half-3,17,14)
        m.box(DRY,0,17,317,2*half-6,5,10)
        m.box(TILE,0,4.6,96 if level else 79,2*half-8,8,8)
        step = (2*half-22)/5
        for i in range(6):
            x = step*(i-2.5)
            m.box(WOOD,x,10,3,18,18,326)
            m.box(STONE,x,7,26,21,13,18)
            m.box(WOOD,x,6.4,298,21,11,29)
            for hand in (-1,1):
                if abs(x+hand*62)<half:
                    m.beam(WOOD,(x,6,274),(x+hand*62,6,330),8,8)
            m.turned(DRY,x,4.1,302,[(4.3,0),(4.3,2.8),(3,3.5)],8,True)
        for i in range(5):
            x = step*(i-2)
            if (i==2 and level) or (not level and (i+side)%3==0):
                m.box(LIME,x,14,sill,step-14,10,head-sill,hit=True)
                _lunette(m,x,(sill+head)/2,46 if level else 36)
                m.box(WOOD,x,7.5,sill+4,step-20,12,6)
                for hand in (-1,1):
                    m.box(WOOD,x+hand*74,7.5,sill+3,4,12,head-sill-3)
                continue
            lattice(m,x,sill,step-16,head-sill,style=(i+side)%3,y=12,fanlight=not level)
            for hand in (-1,1):
                m.box(WOOD,x+hand*(step/2-15),5,sill-3,13,8,head-sill+5)
            if level:
                m.box(WOOD,x,7,174,step-23,13,7)
                m.box(WOOD,x,7,183,step-23,13,3.5)
        if level:
            m.box(STONE,0,10,-7,2*half-3,17,34)
        else:
            m.box(STONE,0,12,-54,2*half,15,86,hit=True)
            with m.at(y=4.6):
                for i in range(14):
                    a = half*(2*i/14-1)
                    b = half*(2*(i+1)/14-1)
                    workshop_stone(m,a+.26,b-.26,True,i+2*side)
            m.box(STONE,0,7,23,2*half-1,12,12)
            for x in (-step*2,-step,0,step,step*2):
                for i in range(6):
                    m.box(WOOD,x,5.2,33+6.7*i,step-16,8,6.3)


def deck_mat(m):
    """Close-fitted plaited duckboards and an edge turned back on itself.

    Long paired runners on the sailmaker's clear floor. At the rope and
    ship shops, a removable mat can be taken outside and shaken dry.
    """
    number = int(m.stem[-2:])
    x,y,w,d,lanes = {
        14:(0,38,238,358,4), 15:(-4,4,256,354,4), 16:(59,-29,210,633,3),
        17:(17,8,221,278,5), 18:(0,26,233,378,4),
    }[number]
    tow = (DRY,.284,.029,.319,.205)
    reed = (DRY,.43,.301,.47,.46)
    tar = (DRY,.836,.357,.87,.56)
    edge = (LIME,.913,.23,.939,.311)
    with m.at(x,y):
        m.box(tar,0,0,0,w,d,.2)
        # Bend the picks in alternate directions. Pack the diagonal
        # joins with unbleached cord by the two shorter ends.
        n = round(d/(6 if number in (15,16) else 4))
        span = (w-12)/lanes
        scale = (d-14)/n
        for j in range(lanes):
            left = -w/2+6+j*span
            a,b = (-5,5) if j%2 else (5,-5)
            pts,faces,yarn = [],[],{}
            for r in range(2*n+1):
                h = (.195 if r%2==0 else .37)+.008*cos(2*r+j)
                u = r/(2*n)
                dy = min(1,9*min(u,1-u))
                y0 = -d/2+7+scale*r/2
                pts.extend(((left,y0+a*dy,h),(left+span,y0+b*dy,h)))
                if r:
                    i = 2*r
                    k = (r-1)//2
                    color = tow if (k+j//2)%3 else reed
                    if k in (1,4,5,n-5,n-2) or (k+2*j+number)%17==0:
                        color = edge
                    if (k+number)%23==0:
                        color = tar
                    yarn[len(faces)] = color
                    faces.append((i-2,i-1,i+1,i))
            # Close the underside and the two sawtooth ends in small
            # flat runs. Every strip is a solid piece of stock.
            q = len(pts)
            pts.extend((u,v,.077) for u,v,_ in pts.copy())
            for i in range(0,q-2,2):
                faces.extend(((i+q,i+q+2,i+q+3,i+q+1),
                              (i,i+2,i+2+q,i+q),(i+1,i+1+q,i+3+q,i+3)))
            faces.extend(((0,q,q+1,1),(q-2,q-1,2*q-1,2*q-2)))
            m.solid(tow,pts,faces,finishes=yarn)
        for side in (-1,1):
            m.box(tar,side*(w/2-3),0,.13,6,d,.31)
            m.box(tow,side*(w/2-3),0,.31,2.8,d-1,.17)
            m.box(tar,0,side*(d/2-3.5),.13,w-11,7,.31)
            for i in range(2):
                m.box(edge,0,side*(d/2-2-3*i),.28,w-12,1.6,.18)
