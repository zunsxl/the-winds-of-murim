"""Stone thresholds on the bend of the North Border Cartway, in sill cm.

The old road is kept intact. At the two wide aprons a pitched bed crosses
the camber, with staggered joints and a pair of long edge stones. The
short outer stones tuck under the mitred noses of the existing ribbon.
"""

# Course far edge, centre height and crossfall. The upslope left cheek
# meets the bank in the middle of the run and falls back to street level.
MEASURES = {
    'BLD_D2_102': (
        (93, 1.6, .009), (138, 2.2, .021), (178, 2.3, .035), (208, .55, .041),
        (242, -5.8, .065), (286, -9.15, .048), (327, -11.75, .019),
        (368, -12.7, .014), (410, -12.8, .012), (455, -12.7, .011),
        (502, -12.7, .012), (558, -14.75, .078),
    ),
    'BLD_D2_103': (
        (93, 3.2, .037), (142, 5.5, .058), (184, 5.6, .072),
        (232, 5.1, .072), (281, 5.2, .075), (330, 3.9, .083),
        (377, 1.9, .081), (420, .75, .069), (465, -2.45, .031),
        (512, -2.4, .026), (576, -2.3, .026),
    ),
    'BLD_D2_104': ((101, 4.65, .024),),
}


def _road(key, x):
    # Measured intersection of each row with the outer paving course.
    if key == 'BLD_D2_102':
        if x < 9:
            return min(547, 376-2.24*x)
        return max(216, 366-1.26*x)
    if key == 'BLD_D2_103':
        return 483-.644*x
    return 93.2+.0175*x


def threshold(m, key, pave, masonry):
    """X across the door, negative Y towards the street."""
    apron = MEASURES[key]
    # Carry the bed beneath the kit's 52 cm stone apron. The cap lies
    # 6.5 mm below the timber, visible only at the narrow board joints.
    # A small lap under the next course closes the seam on the fall.
    m.box(masonry, (0, -25.75, -16.65), (252, 53, 32), solid=True)
    if key == 'BLD_D2_102':
        # At the inside of the hairpin the original paving spans the
        # triangular gaps between successive rectangular collision beds.
        # Return beneath those flags, just below the measured stone tops.
        for x0,x1,y0,y1,top in (
            (0,15,373,395,-10.72), (9,21,358,380,-10.78),
            (15,29,348,394,-10.94), (25,144,336,441,-11.13),
            (89,106,257,278,-12.13), (98,144,242,306,-12.2),
            (109,139,230,250,-12.35), (120,139,217,235,-12.47),
        ):
            m.block(((x0+x1)/2,-(y0+y1)/2,top-14), (x1-x0,y1-y0,28))
    near = 52
    for index, (far, height, slope) in enumerate(apron):
        def top(x):
            return height-slope*x

        def course(a, b, start, end, drop, inset=0):
            return [(x, -y, top(x)-drop) for x,y in (
                (a+inset,end-inset), (b-inset,end-inset),
                (b-inset,start+inset), (a+inset,start+inset),
            )]

        # A continuous mortar bed and square UBX per dressed strip. The
        # vertical edge is normal to the fall, including on the high cheek.
        def bed(a, b, end):
            walk = course(a,b,near,end,.12)
            m.hulls.append([(x-28*slope,y,z-28) for x,y,z in walk]+walk)
            m.loft([course(a,b,near,end,34),course(a,b,near,end,1.55)],masonry)

        # Break joints by half a flag on alternate courses. Clip each
        # buried heel before it can reappear past the bend.
        cuts = (-126,-99,-42,19,76,99,126)
        if index % 2:
            cuts = (-126,-99,-72,-14,44,99,126)
        if index == 0 or key == 'BLD_D2_104':
            cuts = (-126,-99,99,126)
        for size, (a,b) in enumerate(zip(cuts, cuts[1:])):
            end = min(far, max(_road(key,a),_road(key,b))+8)
            if end <= near:
                continue
            end = max(end,near+5)
            bed(a,b,end)
            # A narrow bevel catches raking light at the doorstep.
            mat = masonry if a == -126 or b == 126 else pave
            first = near+.17
            last = end-.17
            lip = .65+(3*index+size)%4*.09
            m.loft([course(a+.18,b-.18,first,last,15),
                    course(a+.18,b-.18,first,last,lip),
                    course(a+.18,b-.18,first,last,0,lip)], mat)
        near = far


def cartway_beds(m, link, stone):
    """Drainage courses on the bends, set below the old dressed stone.

    The mitres follow the rounded spline. Toward the grain store, gaps
    between adjacent square collision beds can expose a 22 cm drop even
    under a visually continuous run of paving. Bed the middle of each
    measured section and build out the outer edge in short stones.
    """
    import math

    # Along the map centreline in cm. Positive crossfall is to the south
    # on the eastward sections. Give the returns different lengths so
    # the binding joints stagger across the corner.
    corners = {
        2: ((136, 0, -1),),
        3: ((1240, 0, 1),),
        4: ((121, 0, 1),),
        5: ((-4, 264, 1),),
    }
    for index, runs in corners.items():
        a, b = link['pointsCm'][index:index+2]
        dx, dy, dz = (q-p for p,q in zip(a,b))
        length = math.hypot(dx,dy)
        grade = dz/length

        def slab(start, end, inner, outer, depth, inset=0):
            return [(x,y,grade*x-depth) for x,y in (
                (start+inset,inner+inset), (end-inset,inner+inset),
                (end-inset,outer-inset), (start+inset,outer-inset),
            )]

        def solid(start, end, inner, outer, depth):
            top = slab(start,end,inner,outer,depth)
            m.hulls.append([(x+32*grade,y,z-32) for x,y,z in top]+top)

        with m.frame(a,math.degrees(math.atan2(dy,dx))):
            solid(-.25,length+.25,-149,149,.82)
            for start, end, side in runs:
                end = end or length+4
                inner,outer = sorted((140*side,202*side))
                # Shallow invert with dressed returns, one bearing box.
                solid(start,end,inner,outer,3.27)
                m.loft([slab(start,end,inner,outer,d) for d in (42,4.62)],stone)
                count = max(1,round((end-start)/53))
                for j in range(count):
                    p = start+(end-start)*j/count
                    q = start+(end-start)*(j+1)/count
                    m.loft([slab(p,q,inner,outer,d,k) for d,k in (
                        (15,.41), (3.96,.41), (3.15,1.22),
                    )],stone)
