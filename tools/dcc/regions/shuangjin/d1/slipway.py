"""The shipwrights' lane, landing court and two stocks, in D1 city cm.

Station along the walk, lateral offset, paving height. The keel way bends
at the shipwright so the cart can line up square with the bridge. Keep its
outer runners unbroken over the grade changes, including at the wash.
"""
from itertools import pairwise


NORTH = (
    (428,0,204.7), (500,0,209.25), (660,0,216.5), (880,0,216.5),
    (1080,0,209.2), (3400,0,211.2), (4680,176.64,214.55),
)
SOUTH = (
    (5120,207,214.55), (5730,207,215), (5940,207,216.5), (6060,207,220),
    (6150,207,225.5), (6260,207,234), (6342,207,235.9),
)
WEST = ((-14062,0,201.7), (-13397,0,214.55))
EAST = ((-12917,0,214.55), (-10215,0,228.9))
APRON = dict(zip(range(66,71),(152,182,154,258,278)))


def _panel(m, material, ends, edges, top, depth, bevel=.8, gap=.32):
    """Bed a four-sided flag on the grade. Mitre the shoulders in plan."""
    x0,x1 = ends
    def ring(inset,drop):
        def point(x,side):
            return x, edges(x)[side]+inset*(1-2*side), top(x)-drop
        return [point(x0+inset,0), point(x1-inset,0),
                point(x1-inset,1), point(x0+inset,1)]
    rings = [ring(gap,depth)]
    if bevel:
        rings.append(ring(gap,bevel))
    m.loft([*rings,ring(gap+bevel,0)],material)


def _bed(m, stone, a, b, edges, top):
    """Close mortar joints with stone, cap the collision normal to the rise."""
    _panel(m,stone,(a,b),edges,lambda x: top(x)-1.32,43,0,0)
    low = min(edges(a)[0],edges(b)[0])
    high = max(edges(a)[1],edges(b)[1])
    slope = (top(b)-top(a))/(b-a)
    walk = [(x,y,top(x)-.12) for x,y in (
        (a-.05,low),(b+.05,low),(b+.05,high),(a-.05,high),
    )]
    m.hulls.append([(x+30*slope,y,z-30) for x,y,z in walk]+walk)


def _lane(m, stations, half, pave, stone, timber, phase):
    for (u,v,z),(end,offset,level) in pairwise(stations):
        def center(x):
            return v+(offset-v)*(x-u)/(end-u)
        def surface(x):
            return z+(level-z)*(x-u)/(end-u)
        def edges(x):
            return center(x)-half,center(x)+half
        n = round((end-u)/44)
        for i in range(n):
            a,b = [u+(end-u)*j/n for j in (i,i+1)]
            _bed(m,stone,a,b,edges,surface)
            def flag(start,stop,mat,drop=0,l=a,r=b):
                _panel(m,mat,(l,r),lambda x:(center(x)+start,center(x)+stop),
                       lambda x:surface(x)-drop,10,.62)
            # Broken bond. Dark side channels with removable wooden gratings
            # discharge onto the shoulders. Leave the wheel strips full width.
            clear = half-42
            joints = ((-63,42),(-98,-12,95),(-53,76),(-91,14,90),(-73,30))
            for left,right in pairwise((-clear,*joints[phase%len(joints)],clear)):
                flag(left,right,pave)
            for side in (-1,1):
                left,right = sorted((side*clear,side*(half-18)))
                outside = sorted((side*(half-18),side*half))
                if phase%11 == (3 if side>0 else 7):
                    for j in range(5):
                        flag(left,right,timber,.26,a+(b-a)*j/5,a+(b-a)*(j+1)/5-.97)
                else:
                    flag(left,right,stone,.45)
                flag(*outside,pave,.08)
            phase += 1


def _crossing(m, pave, stone):
    """Lay the wheel court in four fans about a square drain cover."""
    m.box(stone,(0,0,-22),(480,440,41),solid=False)
    m.block((0,0,-16.06),(480,440,31.88))
    for turn in range(4):
        # 220 cm from centre to mitre, with 20 cm returns at east and west.
        with m.frame((0,0,0),turn*90):
            for i,(left,right) in enumerate(pairwise((38,54,96,145,198,220))):
                count = (1,2,3,4,2)[i]
                for j in range(count):
                    def fan(x):
                        return x*(2*j/count-1),x*(2*(j+1)/count-1)
                    _panel(m,stone if i in (0,4) else pave,(left,right),fan,
                           lambda x:0,11,.6)
            if turn%2==0:
                for j in range(5):
                    m.box(pave,(230,88*(j-2),-5),(19.4,87.4,10),.7)
    for j in range(-4,5):
        m.box(stone,(j*8.45,0,-4.6),(7.25,75,9.2),.62)


def threshold(m, key, pave, stone):
    """Wrap the granite heel beneath each shop's own timber sill."""
    m.box(stone,(0,-25.75,-16.65),(264,53,32),solid=True)
    lot = int(key[-3:])
    end = APRON[lot]
    if lot==70:
        # The oblique bed beneath the market flags leaves hairline slits
        # between two older collision boxes. Catch them under the flags.
        m.block((0,-306,-11.5),(264,62,28))
    rows = round((end-52)/44)
    cuts = {
        67:(52,98,123,152,182),
        70:(52,96,140,183,224,278),
    }.get(lot,tuple(52+(end-52)*i/rows for i in range(rows+1)))
    for j,(a,b) in enumerate(pairwise(cuts)):
        middle = -(a+b)/2
        # Step up just before the curb at the chandler. At the other two
        # shops descend only once clear of the earthen foundation.
        drop = 0
        if lot==67:
            drop = (0,.76,2.2,3.4)[j]
        elif lot==68 and j:
            drop = 1.7
        elif lot==70 and j>=3:
            drop = -1.82 if j==3 else -3.65
        m.box(stone,(0,middle,-19.12-drop),(264,b-a,36))
        m.block((0,middle,-17.52-drop),(264,b-a+.12,34))
        joints = (-110,-56,42,110) if j%2 else (-110,-8,110)
        for left,right in pairwise((-132,*joints,132)):
            m.box(pave if right-left>25 else stone,((left+right)/2,middle,-6.4-drop),
                  (right-left-.56,b-a-.48,12),.74)


def _stocks(m, pave, stone, timber):
    # Wrap the shipwright's court back to the angled shoulder. Cope the
    # taper against the lane. The cross aisle remains open past both ends.
    with m.frame((-12970,0,0),90):
        def edge(x):
            return -223,.138*(x-3400)-188
        def grade(x):
            return 213.2+.0026*(x-3400)
        for j in range(24):
            a = 3540+47.5*j
            _bed(m,stone,a,a+47.5,edge,grade)
            _panel(m,pave,(a,a+47.5),edge,grade,12)
    for x0,x1,y0,y1,z,boards in (
        (-12747,-12112,3540,4500,222,True), (-12112,-11910,3680,4440,225,False),
        (-12747,-12112,4500,4680,217,False),
    ):
        w,d = x1-x0,y1-y0
        cx,cy = x0+w/2,y0+d/2
        m.box(stone,(cx,cy,z-27),(w,d,50))
        m.block((cx,cy,z-18),(w,d,36))
        if boards:
            # Full boards take the three transverse ways. Keep the raised
            # pegs at butt joints clear of their shoes, including the skew
            # of the skiff (81 degrees) and half a plank on either side.
            for i in range(42):
                y = y0+(i+.5)*d/42
                seam = x0+(218,411,316,357,244)[i%5]
                bearing = any(abs(y-4045-dy) < 48 for dy in (-151, 0, 151))
                cuts = (x0,x1) if bearing or i in (0,1,40,41) else (x0,seam,x1)
                for a,b in pairwise(cuts):
                    m.box(timber,((a+b)/2,y,z-6),(b-a-.7,d/42-.58,12),.54)
                    for x in (a+7,b-7):
                        m.box(stone,(x,y,z-1),(2.6,2.6,2.16))
        else:
            rows = round(d/43)
            for j in range(rows):
                n = round(w/90)+j%2
                for i in range(n):
                    m.box(pave if i else stone,(x0+w*(i+.5)/n,y0+d*(j+.5)/rows,z-7),
                          (w/n-.64,d/rows-.62,14),.73)


def shipyard(m, pave, stone, timber):
    with m.frame((-12970,0,0),90):
        _lane(m,NORTH,188,pave,stone,timber,0)
        _lane(m,SOUTH,188,pave,stone,timber,1)
    with m.frame((0,4900,0),0):
        _lane(m,WEST,220,pave,stone,timber,7)
        _lane(m,EAST,220,pave,stone,timber,2)
    with m.frame((-13157,4900,214.55),0):
        _crossing(m,pave,stone)
    _stocks(m,pave,stone,timber)
    # Oakum between the two one-centimetre bevels at Timber South Mouth.
    # The deck is flush in collision. Recess the caulking 3.8 mm below
    # that surface and keep the bridge and the quay flags intact.
    m.box(timber,(-13177,6550,232.86),(358,1.92,5.52),.22)
