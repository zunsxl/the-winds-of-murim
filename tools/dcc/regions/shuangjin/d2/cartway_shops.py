"""North Border Cartway shop joinery, centimetres in the kit's wall frame."""

from math import cos, pi, sin

from build_shuangjin_kits import (
    CERAMICS, DRY, GRAIN, LIME, STONE, TILE, WOOD, sj, workshop_stone,
)


def shopfront(m, half):
    """A rain cleat set forward of the shutter, with a fitted outer knee."""
    x, y = sj.CARTWAY_CLEATS[m.stem]
    bottom = sj.LANTERN_CLEAT_Z
    m.box(WOOD, x, (y-18)/2, bottom, 18, -y-9, 13)
    m.box('tenon', x, y-4.8, bottom+2, 9, 1.5, 7)
    for hand in (-1, 1):
        # Triangulate the bay behind the post. Do not span the folded
        # leaves or cross the rising bar of the grain dealer's hatch.
        u = hand*(half-20)
        end = u-hand*(38 if m.stem == CERAMICS else 54)
        m.beam(WOOD, (u,9,267), (end,9,325), 10, 12)
        m.box(WOOD, u, 9, 260, 16, 20, 10)
        m.box('end', u, -1, 262, 9, 2, 6)
        # A short spandrel below the weather beam. Each pair meets at
        # the horizontal return, keeping the silhouette open above it.
        m.box(WOOD, (u+end)/2, 9, 309, abs(end-u), 14, 5)
        m.box(WOOD, end, 9, 305, 8, 13, 29)

    if m.stem == GRAIN:
        # Pass-out shelf under the high, folding mat. Pegged braces
        # take the weight of a full measure placed on the outer edge.
        center = (half+176)/2
        sill = 82
        for hand in (-1, 1):
            u = center+hand*34
            m.box(WOOD, u, sill-13, 53, 9, 8, 41)
            m.beam(WOOD, (u,sill-16,54), (u,sill-39,95), 7, 9)
            m.box('tenon', u, sill-42, 95, 9, 1.5, 6)
        for j in range(6):
            m.box(WOOD, center, sill-26, 103+j*4, 91, 2, 2)
        for hand in (-1, 1):
            m.box(WOOD, center+hand*43, sill-26, 102, 5, 5, 22)
    elif m.stem != CERAMICS:
        # Twin cloth-stretching bars and a winding pin. House each end
        # in the reveal and leave the middle bare to catch open light.
        for hand in (-1, 1):
            width = half-196
            center = hand*(half+156)/2
            for h in (131, 211):
                m.box(WOOD, center, 37, h, width, 5, 5)
                for side in (-1, 1):
                    x = center+side*(width/2-4)
                    m.box(WOOD, x, 44, h-5, 9, 22, 15)
                    m.turned(DRY, x, 34, h+2.5, [(3,0),(3.6,5),(3.2,7)], 10, True)
            for j in range(6):
                m.box(DRY, center-42+j*16, 36, 207.5, 3, 8, 12)


def rush_floor(m):
    """Edge-bound rush laid on the shop boards. No raised collision lip."""
    grain = m.stem == GRAIN
    # A square catcher for weighing grain. The long carrier strip stops
    # beside the rear display, outside the ceramics stair.
    x, y, w, d = (4, 62, 192, 236) if grain else (64, 20, 204, 596)
    warm = (DRY, .283, .030, .318, .188)
    dark = (DRY, .837, .384, .875, .538)
    cord = (LIME, .919, .221, .959, .285)
    with m.at(x, y):
        m.box(dark, 0, 0, 0, w, d, .218)
        # Continuous twill, with three vertices per pick. Ease each
        # bias change into the selvedge so the last pick stays square.
        across = 4 if grain else 6
        count = 94 if grain else 168
        width, depth = w-12, d-17
        points, faces, charts, yarn = [], [], {}, {}
        for i in range(count*3+1):
            row, t = divmod(i, 3)
            along = (row+(0, .16, .76)[t])/count
            bow = min(1, 6*min(along, 1-along))
            for j in range(across+1):
                u = width*(j/across-.5)
                v = depth*(along-.5)+(2*(j%2)-1)*bow*(8 if grain else 5.5)
                h = (.209, .358, .378)[t]+.007*cos(row*1.8+j)
                if i in (0, 3*count) or j in (0, across):
                    h = .195
                if i and j:
                    k = len(points)
                    face = (k-across-2, k-across-1, k, k-1)
                    a = (.03+.07*(row%9)) if j%2 else (.63-.065*(row%9))
                    b = (.298 if (row+j//2)%3 else .98)+.002*(row%5)
                    # Run the fibres along the pick. The two slopes of
                    # each rib get their own continuous piece of grain.
                    left = b+.012*((i-1)%3)/3
                    right = left+.004
                    charts[len(faces)] = ((left,a),(left,a+.17),(right,a+.17),(right,a))
                    # Unbleached tow is woven through the outer runs.
                    # A staggered loop over two picks breaks the stripe.
                    pick = (i-1)//3
                    repeat = (pick+2*j) % 12
                    if (j in (1, across) and repeat in (1, 2, 6)) or (
                            (min(pick, count-1-pick) % (31 if grain else 49)) in (6, 9)
                    ):
                        yarn[len(faces)] = LIME
                    elif repeat == 9:
                        yarn[len(faces)] = STONE
                    faces.append(face)
                points.append((u, v, h))
        # Turn the last pick down underneath the sewn border. The four
        # edges lie below every valley of the weave so this single fan
        # stays inside the backing and cannot break through the surface.
        stride = across+1
        end = count*3*stride
        seam = [*range(across), *range(across,end+across,stride),
                *range(end+across,end,-1), *range(end,0,-stride)]
        underside = len(points)
        points.append((0, 0, .125))
        faces.extend((b,a,underside) for a,b in zip(seam,seam[1:]+seam[:1]))
        m.solid(DRY, points, faces, finishes=yarn, charts=charts)
        # Flat warps hem the centre field. Tiny folded crossings run
        # under the sloping ribs, supported by the backing throughout.
        for j in range(1, across, 2):
            u = width*(j/across-.5)
            m.box(cord, u, 0, .21, .74, depth, .201)
            for i in range(1, count//4):
                v = depth*(4*i/count-.5)
                m.box(warm, u, v, .213, 1.84, 3.55, .249)
        for hand in (-1, 1):
            u, v = hand*(w/2-3), hand*(d/2-4.25)
            m.box(dark, u, 0, .197, 6, d, .245)
            m.box(cord, u, 0, .435, 1.83, d, .055)
            m.box(dark, 0, v, .197, width, 8.5, .230)
            m.box(cord, 0, v+hand*2, .416, width, .72, .060)
            m.box(warm, 0, v-hand*1, .416, width, 3.8, .054)
            # Pale crossing stitches bind the ends and lash both edges.
            for i in range(31):
                px = width*((i+.5)/31-.5)
                m.beam(cord, (px-.92,v-2.1,.462),(px+.92,v+.3,.462),.55,.09)
            for i in range(round(d/7)):
                py = d*((i+.5)/round(d/7)-.5)
                m.beam(dark, (u-1.98,py,.476),(u+1.98,py+hand*1.5,.476),.58,.092)
            # Dark cane picks reinforce the binding just inside the hem.
            for j in range(2 if grain else 3):
                m.box(dark, 0, v-hand*(10+4*j), .284, width, 1.3, .141)



def porcelain_light(m, x, width, sill, head):
    """An open rear light. A potter's pair sit outboard of the clear opening."""
    with m.at(x=x):
        m.box(WOOD, 0, 1, head-24, width+2, 8, 4)
        m.box(WOOD, 0, 3, head-18, width+1, 3, 1.9)
        for hand in (-1, 1):
            end = hand*width/2
            m.beam(WOOD, (end,1,head-54), (end-hand*46,1,head-1), 6, 7)
            m.beam(WOOD, (end,1,head-70), (end-hand*51,1,head-22), 3.8, 4)
            for i in range(4):
                u = hand*(10+14*i)
                m.box(DRY, u, 1.6, head-22, 3, 5, 22)
                m.box(DRY, u+hand*2.5, 2, head-13, 8, 4.7, 3)
            # Small stoneware silhouettes keep the foot of the light
            # open between the two turned bodies.
            u = hand*(width/2-10.8)
            base = sill+.98
            m.turned(TILE, u, 1.6, base,
                     [(6,0),(6,2),(9,8),(9.5,13),(8,19),
                      (4,23),(3,32),(4.6,33),(4.6,34)], 10)
            m.turned(LIME, u, 1.6, base+12, [(9.83,0),(9.71,2.3)], 10)
            m.turned(LIME, u, 1.6, base+30, [(3.55,0),(3.46,1.44)], 10)
        m.box(WOOD, 0, 1, head-35, 7, 7, 33)
        m.turned(TILE, 0, 5.5, head-36, [(10,0),(11,1),(10,7.3)], 8, True)
        m.turned(LIME, 0, 6.1, head-36, [(5,0),(5,2)], 8, True)


def _medallion(m, cx):
    """An octagonal blind light with the silhouette of a pear flask."""
    z = 171
    def rim(i, radius):
        a = (i+.5)*pi/4
        return cx+radius*cos(a), z+radius*sin(a)

    for i in range(8):
        a, b = rim(i,74), rim(i+1,74)
        m.beam(STONE, (a[0],4.6,a[1]), (b[0],4.6,b[1]), 8.2, 9)
        m.turned(TILE, a[0],5,a[1], [(6,0),(6,4),(4,4.7)], 8, True)
        a, b = rim(i,63), rim(i+1,63)
        m.beam(TILE, (a[0],6.2,a[1]), (b[0],6.2,b[1]), 4.8, 4)
    for side in (-1, 1):
        line = ((19,-47), (31,-34), (35,-9), (27,7), (12,21), (10,42), (14,49))
        for (a,h),(b,k) in zip(line,line[1:]):
            m.beam(TILE, (cx+side*a,5.7,z+h), (cx+side*b,5.7,z+k), 6, 5)
    for h,w in ((-47,44),(-14,68),(-6,70),(41,23),(49,33)):
        m.box(TILE, cx, 5, z+h-2, w, 7, 4.5)
    for hand in (-1,1):
        m.box(STONE, cx+hand*96, 5, z-3, 56, 7, 7)
        for i in range(3):
            m.box(TILE, cx+hand*(90+i*12), 5.5, z-13+i*3, 4, 6, 26-i*6)


def fire_wall(m, half, depth, level):
    """Flush party wall. Hold the full 200.5 cm clear beside the stair."""
    with m.at(y=-depth):
        # 19.8 cm lining limit, even at the interior horizontal rails.
        m.box(LIME, 0, 13.8, 0, 2*half, 11, 360, hit=True)
        m.box(WOOD, 0, 10.3, 329, 2*half-2, 18, 25)
        m.box(TILE, 0, 6, 329, 2*half-4, 10, 7)
        m.box(WOOD, 0, 14, 90, 2*half-2, 11.5, 9)
        m.box(DRY, 0, 17, 307, 2*half-14, 5.3, 9)
        # Alternating plaster fields and weather strips above the bond.
        for x in (-half+10,-half*.54,0,half*.54,half-10):
            m.box(WOOD, x, 11, 6, 17, 16.9, 325)
            m.box(STONE, x, 6, 32, 22, 11, 17)
            m.box(WOOD, x, 5.8, 300, 28, 10, 29)
            for hand in (-1, 1):
                if abs(x+hand*53) >= half:
                    continue
                m.beam(WOOD, (x,6,283), (x+hand*53,6,331), 9, 9)
            m.turned(TILE, x, 3, 305, [(4.5,0),(4.5,2),(3,2.7)], 8, True)
        if not level:
            m.box(STONE, 0, 12, -52, 2*half, 15, 83, hit=True)
            # Lay the relieved face behind the lot line. The square
            # foundation stops 4 cm back, clear of the water table.
            n = 14
            with m.at(y=2.1):
                for i in range(n):
                    a = half*(2*i/n-1)
                    b = half*(2*(i+1)/n-1)
                    workshop_stone(m, a+.25, b-.25, False, i+3)
            m.box(STONE, 0, 7, 21, 2*half-1, 12, 16)
            for x in (-half*.27,half*.27):
                m.box(STONE, x, 7, 90, half*.47, 7, 8)
                for i in (-1,0,1):
                    m.box(STONE, x+i*63, 7.5, 54, 5, 7, 37)
        else:
            m.box(STONE, 0, 10, -9, 2*half-3, 17, 40)
            for x in (-half*.27,half*.27):
                _medallion(m, x)
            for hand in (-1,1):
                x = hand*half*.77
                for h in (117,221):
                    m.box(STONE, x, 6, h, 122, 7, 7)
                for i in range(6):
                    u = x+17*(i-2.5)
                    m.box(TILE, u, 6.5, 123, 6, 8, 100)
                    m.box(TILE, u+3, 5.4, 138 if i%2 else 204, 12, 6, 6)
