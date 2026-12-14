"""ART-022 • SJ021 timber courts and common bench. All dimensions in cm.

Blender -b --factory-startup --python-exit-code 1 -P build_shuangjin_<family>.py
Append -- --preview to render CPU Cycles tiles; --only STEM selects one design.
Project Python: build_shuangjin_kits.py --sheets after all three preview passes.
Architecture faces -Y. city_fbx owns the only handedness conversion.
"""
import argparse
import math
import sys
from contextlib import contextmanager
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import shuangjin_common as sj

ROOT = HERE.parents[1]
TICKET = 'REM1-TA-KITS-LANDMARKS'
PREVIEW = ROOT / 'Saved/Previews' / TICKET
SOURCE = ROOT / 'ArtSource/Concepts_2D/Shuangjin'
PI = math.pi
WOOD, LIME, TILE, STONE, DRY = 'TimberWrap', 'PlasterWrap', 'RoofTileWrap', 'StoneWrap', 'TimberWrapDry'
FLOOR = 0
CUBE = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
# Designer's four-by-four sheet, numbered from the top left. Between texel centres.
MOTIFS = ('end', 'tenon', 'butterfly', 'scarf', 'wave', 'stock', 'grip', 'lotus',
          'lacquer', 'diamond', 'key', 'trellis', 'cloud', 'vine', 'pine', 'curl')
ROUGH_HALF = 160
ROUGH_HEAD = 314


def manifest():
    layout = sj.load_layout()
    return layout['Lots'], layout['Doors'], layout['DoorsIndex']['variants']


def kit_stem(row):
    return row['design']


def door_mount(door, variants):
    """Actor origin for ARCH-009. Sill yaw is already the local +X heading."""
    width = variants[door['variant']]['clearWidthCm']
    x = 0 if door['variant'] == 'SlidingLattice' else -width/2
    return sj.transform_cm((x, 0, 0), door['locationCm'], door['yawDeg']), door['yawDeg']


def reveals(door, rule):
    """Local fitted stop schedule (centre XY, bottom, XYZ spans, finish).

    A common mortise accepts multiple leaf sizes on different lots. The rebated
    lining sits on the stop side of the arc, never inside the rail pocket.
    """
    half, top = rule['clearWidthCm']/2, rule['clearHeightCm']
    side = 1 if rule['slideDistanceCm'] else -door['hingeSign']
    mat = DRY if side > 0 else WOOD
    for sign in (-1, 1):
        yield sign*(ROUGH_HALF+half)/2, side*14, 0, ROUGH_HALF-half, 15, top, mat
        yield sign*(half+5), side*23, 0, 10, 3, top, mat
    yield 0, side*14, top, 2*ROUGH_HALF, 15, ROUGH_HEAD-top, mat


def door_packers(row, door, rows, doors, variants):
    """ARCH-009: instantiate these unit-basis return members at door yaw (world cm)."""
    if row['kind'] == 'Modular':
        for x, y, z, w, d, h, mat in reveals(door, variants[door['variant']]):
            yield sj.transform_cm((x, y, z+h/2), door['locationCm'], door['yawDeg']), (w, d, h), mat


def corners(x, y, z, w, d, h):
    if min(w, d, h) <= 0:
        raise ValueError((x, y, z, w, d, h))
    return [(x+i*w/2, y+j*d/2, z+k*h) for k in (0, 1) for i, j in ((-1,-1),(1,-1),(1,1),(-1,1))]


def chart(material, points, density):
    """Project in the face plane. Put the long axis along the timber grain."""
    from mathutils import Vector
    base, second, *_, last = map(Vector, points)
    u, v = second-base, last-base
    n = u.cross(v).normalized()
    if material in MOTIFS or isinstance(material, tuple):
        if isinstance(material, tuple):
            _, left, top, right, bottom = material
        else:
            row, col = divmod(MOTIFS.index(material), 4)
            pad = 16.5/2048
            left, top, right, bottom = col/4+pad, row/4+pad, (col+1)/4-pad, (row+1)/4-pad
        a = u.normalized()
        b = n.cross(a)
        axes = [[vec.dot(p) for p in points] for vec in (a, b)]
        s, t = [(min(p), max(p)-min(p)) for p in axes]
        return [(left+(right-left)*(x-s[0])/s[1], 1-bottom+(bottom-top)*(y-t[0])/t[1])
                for x, y in zip(*axes)]
    if material.startswith('Timber'):
        b = max((u, v), key=lambda p: p.length_squared).normalized()
        a = b.cross(n)
    else:
        a = Vector((-n.y, n.x, 0)).normalized() if abs(n.z) < .9999 else Vector((1, 0, 0))
        b = n.cross(a)
    scale = (384 if material == TILE else density)/204800
    return [(a.dot(p)*scale, b.dot(p)*scale) for p in points]


class Joinery:
    """One triangulated node, shared frame stack for visible pieces and UBXs."""
    def __init__(self, row):
        self.row = row
        self.stem = row['variant']
        self.slots = row['slots']
        self.points, self.faces, self.uv, self.indices, self.hulls = [], [], [], [], []
        self.frame = (0, 0, 0, 1, 0)
        self.dry = self.stem.endswith('_Int')
        self.density = 880 if self.stem.startswith('SM_Door') else 560

    @contextmanager
    def at(self, x=0, y=0, z=0, angle=0):
        old = self.frame
        a, b = old[3:]
        c, s = math.cos(angle), math.sin(angle)
        self.frame = (*self.world((x, y, z)), a*c-b*s, a*s+b*c)
        try:
            yield
        finally:
            self.frame = old

    def world(self, p):
        x, y, z, c, s = self.frame
        return x+c*p[0]-s*p[1], y+s*p[0]+c*p[1], z+p[2]

    def solid(self, mat, points, faces=CUBE, hit=False, finishes=None, charts=None):
        start = len(self.points)
        pts = list(map(self.world, points))
        self.points.extend(pts)
        if hit:
            self.hulls.append(pts)
        for i, face in enumerate(faces):
            finish = finishes.get(i, mat) if finishes else mat
            slot = finish[0] if isinstance(finish, tuple) else 'JoineryClamp' if finish in MOTIFS else finish
            if self.dry and not slot.endswith('Dry'):
                slot += 'Dry'
            uv = charts[i] if charts and i in charts else chart(finish, [points[j] for j in face], self.density)
            for k in range(1, len(face)-1):
                self.faces.append((start+face[0], start+face[k], start+face[k+1]))
                self.indices.append(self.slots.index(slot))
                self.uv.extend((uv[0], uv[k], uv[k+1]))

    def hull(self, *dims):
        self.hulls.append(list(map(self.world, corners(*dims))))

    def box(self, mat, *dims, hit=False, finishes=None):
        if mat in MOTIFS and 'LatticeClamp' in self.slots:
            # Exterior trim shares the timber section. Model the relief rather
            # than sampling the Joinery atlas through the window material.
            self.carved_trim(mat, *dims)
            return
        self.solid(mat, corners(*dims), hit=hit, finishes=finishes)

    def carved_trim(self, motif, x, y, z, w, d, h):
        self.solid(WOOD, corners(x, y, z, w, d, h))
        if motif in ('end', 'tenon', 'scarf'):
            self.turned(WOOD, x, y-d/2, z+h/2, [(min(w,h)*.24,0),(min(w,h)*.19,.8)], 8, True)
            return
        # Raised lozenges run along the rail; short bracket ends take one.
        n = max(1, round(w/(h*(1.4 if motif == 'key' else 2))))
        for i in range(n):
            u = x+w*((i+.5)/n-.5)
            rim = [(u+sx*w/n*r, y-d/2-depth, z+h*(.5+sz*r))
                   for r,depth in ((.46,0),(.34,.9)) for sx,sz in ((1,0),(0,1),(-1,0),(0,-1))]
            self.solid(WOOD, rim)

    def beam(self, mat, start, end, width, height, hit=False):
        from mathutils import Vector
        p, q = Vector(start), Vector(end)
        t = (q-p).normalized()
        side = Vector((0, 0, 1)).cross(t).normalized()
        if side.length < .1:
            side = Vector((0, 1, 0))
        up = t.cross(side)
        pts = [tuple(v+side*(width*i/2)+up*(height*k/2)) for k in (-1, 1)
               for v, i in ((p, -1), (q, -1), (q, 1), (p, 1))]
        if mat is None:
            self.hulls.append(list(map(self.world, pts)))
        else:
            self.solid(mat, pts, hit=hit)

    def turned(self, mat, x, y, z, profile, sides=16, horizontal=False):
        def point(r, h, a):
            u, v = r*math.cos(a), r*math.sin(a)
            return (x+u, y-h, z+v) if horizontal else (x+u, y+v, z+h)
        pts = [point(r, h, 2*PI*i/sides) for r, h in profile for i in range(sides)]
        faces = []
        for j in range(len(profile)-1):
            for i in range(sides):
                a, b = j*sides+i, j*sides+(i+1)%sides
                faces.append((a, b, b+sides, a+sides))
        faces.extend((tuple(reversed(range(sides))), tuple(range(len(pts)-sides, len(pts)))))
        self.solid(mat, pts, faces)

    def bake(self, collision=False):
        import bpy
        def node(name, points, faces):
            data = bpy.data.meshes.new(name)
            data.from_pydata(points, [], faces)
            data.update()
            obj = bpy.data.objects.new(name, data)
            bpy.context.collection.objects.link(obj)
            return obj
        obj = node(self.stem, self.points, self.faces)
        mesh = obj.data
        for slot in self.slots:
            mesh.materials.append(bpy.data.materials.get(slot) or bpy.data.materials.new(slot))
        mesh.polygons.foreach_set('material_index', self.indices)
        layer = mesh.uv_layers.new(name='UVMap')
        layer.data.foreach_set('uv', [v for pt in self.uv for v in pt])
        mesh.update()
        if collision:
            if len(set(self.indices)) != len(self.slots) or min(p.area for p in mesh.polygons) <= 0:
                raise ValueError(f'{self.stem}: unused slot or degenerate face')
            for i, points in enumerate(self.hulls, 1):
                node(f'UBX_{self.stem}_{i:02}', points, CUBE).hide_render = True
        return obj


def post(m, x, y, z, h, radius=11, timber=WOOD):
    r = radius
    m.turned(STONE, x, y, z, [(1.4*r,0),(1.45*r,4),(1.5*r,9),(1.39*r,14),(r,18),(r,21)])
    m.turned(timber, x, y, z+20, [(r,0),(r*1.04,6),(r,h*.44),(r*.91,h-20)])
    m.box(timber, x, y, z+h-21, 2.5*r, 2.5*r, 16)
    m.box('tenon', x, y-1.3*r, z+h-18, r, 2, 9)
    m.hull(x, y, z, r*2.15, r*2.15, h)


def bracket(m, x, y, top, tiers):
    """Interlocked arms, bearing blocks, proud cloud-cut spandrels."""
    for i in range(tiers):
        length, z = 53+i*33, top-(tiers-i)*15
        m.box(WOOD, x, y, z, length, 14, 8)
        m.box(WOOD, x, y, z+7, 13, length-14, 8)
        for sign in (-1, 1):
            m.box(WOOD, x+sign*(length/2-7), y, z+7, 12, 13, 9)
            m.box('cloud', x+sign*(length/2-9), y-7.4, z+1, 17, 1, 6)


def rail(m, x, y, z, length, pattern=0, timber=DRY):
    count = max(1, round(length/152))
    for i in range(count+1):
        u = x+length*(i/count-.5)
        m.box(timber, u, y, z, 9, 9, 105)
        m.box(timber, u, y, z+104, 11, 11, 5)
        m.turned(timber, u, y, z+109, [(4,0),(5,4),(2,8)], 8)
    for h in (10, 73, 94):
        finish = 'lacquer' if m.dry and h==94 and pattern==4 else timber
        m.box(finish, x, y, z+h, length, 7 if h==94 else 5, 6)
    n = max(1, round(length/16))
    for i in range(n):
        u = x+length*((i+.5)/n-.5)
        m.box(timber, u, y, z+16, 3.5, 4, 57)
        if (i+pattern)%3 == 1:
            m.box(timber, u, y, z+79, 5, 5, 15)
            m.box('diamond', u, y-3, z+81, 9, 2, 10)
    m.hull(x, y, z, length+8, 9, 105)


def flight(m, run, rise, width=204, guards=(-1,1), *, flush=False, stone=False):
    """Local +X stair, open soffit, rails outside the clear walking rectangle."""
    n = math.ceil(rise/(19.5 if rise<120 else 18))
    d, h = run/n, rise/n
    if width < 200 or d < 19:
        raise ValueError((width, d))
    for i in range(n):
        x, z = (i+.5)*d, i*h
        material = STONE if stone else DRY
        m.box(material, x, 0, -20 if stone else z, d, width, h-3.5+(z+20 if stone else 0))
        lip = 0 if flush and not i else 2
        m.box(material, x-lip/2, 0, z+h-3.5, d+lip, width+.6, 3.5)
        m.hull(x, 0, z, d, width, h)
        if stone:
            m.hull(x,0,-20,d,width,z+20)
    # On tight returns keep the sloped UBX's entire end section within
    # the run. Its 10 cm half-depth projects along X by 10 sin(pitch).
    inset = 10*rise/math.hypot(run,rise) if flush else 0
    start_z = inset*rise/run-8
    for side in (-1,1):
        y = side*(width/2-6)
        if stone:
            m.beam(STONE, (0,y,0), (run,y,rise), 12, 16)
        else:
            m.beam(DRY, (inset,y,start_z), (run,y,rise-8), 12, 20, hit=True)
        if side not in guards:
            continue
        y = side*(width/2+5)
        for ht in (0, 94):
            finish = 'lacquer' if m.row['category']=='GrandTeahouse' and ht else material
            m.beam(finish, (0,y,ht), (run,y,rise+ht), 8, 9, hit=True)
        for i in range(n+1):
            m.box(material, i*d, y, i*h, 5, 5, 97)
        for x, z in ((0,0), (run,rise)):
            m.box(material, x, y, z, 8, 8, 105)
            m.box('end', x, y, z+105, 9, 9, 3)


def boards(m, x0, x1, y0, y1, z, thick=16):
    """Finished floor on joists. Keep the collision plane exactly at the anchor."""
    w, d = x1-x0, y1-y0
    x, y = (x0+x1)/2, (y0+y1)/2
    n = max(1, round(w/25))
    m.box(DRY, x, y, z-thick, w, d, thick-3.5, hit=False)
    for i in range(n):
        m.box(DRY, x0+w*(i+.5)/n, y, z-3.5, w/n-.22, d, 3.5)
    m.hull(x, y, z-thick, w, d, thick)


def lattice(m, x, z, width, height, style=0, y=0):
    """Slender framing on both faces; no glass over air exits."""
    for sign in (-1,1):
        u = x+sign*(width/2-4)
        m.box(WOOD, u, y, z, 8, 11, height)
    for h in (0, height-8):
        m.box(WOOD, x, y, z+h, width-16, 10, 8)
    n = max(2, round((width-16)/(12+style*2)))
    if 'LatticeClamp' in m.slots:
        # Registered 128 px ribs on the 2048 screen. Span several leaves on
        # wide bays; start and finish each crop on a rib beneath real timber.
        leaves = math.ceil(n/14)
        for i in range(leaves):
            a, b = round(n*i/leaves), round(n*(i+1)/leaves)
            center = x+(width-16)*((a+b)/(2*n)-.5)
            paper = ('LatticeClamp', 1/16, .04, (1+b-a)/16, .96)
            m.box(WOOD, center, y+2.5, z+8, (width-16)*(b-a)/n, 1, height-16,
                  finishes={2:paper, 4:paper})
    for i in range(1,n):
        u = x+(width-16)*(i/n-.5)
        m.box(WOOD, u, y, z+8, 2.7, 4, height-16)
    for frac in ((.19,.24,.76,.81), (.15,.5,.85), (.1,.16,.84,.9))[style%3]:
        m.box(WOOD, x, y, z+frac*height, width-16, 5, 2.9)
    m.hull(x, y, z, width, 10, height)


def shutter(m, x, sill, height, width, hand, angle):
    """A framed board leaf hinged to the outside cheek, including its two battens."""
    with m.at(x,-11,sill,hand*angle):
        u = hand*width/2
        m.box(WOOD,u,0,0,width,4,height,hit=True)
        for v in (hand*3,hand*(width-3)):
            m.box(WOOD,v,0,0,5,7,height)
        for z in (6,height*.34,height-13):
            m.box(WOOD,u,0,z,width,8,7)
            m.box('tenon',hand*6,-4,z+1,4,2,4)


def wall(m, width, height, bays, style, air=False, sill=94, *, shutters=False):
    """Continuous rebated sole and head; -Y outside, +Y room lining.

    The 20 cm downstand is *inside* each wall footprint, rather than a
    surface strip along the visible seam. Both ends are closed by a return.
    """
    head = height-71
    step = width/bays
    base = STONE if sill>80 else WOOD
    m.box(base,0,0,-20,width,16,45,hit=True)
    m.box(DRY,0,8,-8,width,5,26)
    m.box(WOOD,0,0,18,width,19,6)
    m.box(LIME,0,0,23,width,12,sill-21,hit=True)
    m.box(LIME,0,0,head-1,width,12,height-head+1,hit=True)
    m.box(WOOD,0,0,height-17,width,21,17)
    m.box(DRY,0,10,height-26,width,7,12)
    for i in range(bays+1):
        u = step*i-width/2
        if i in (0,bays):
            u += 6 if i==0 else -6
        m.box(WOOD,u,0,-12,13,18,height+12,hit=True)
    for i in range(bays):
        x = step*(i+.5)-width/2
        opening = step-34
        for sign in (-1,1):
            u = x+sign*(opening/2+6)
            m.box(WOOD,u,0,sill-5,12,21,head-sill+10,hit=True)
            m.box(DRY,u,11,sill,7,4,head-sill)
        m.box(WOOD,x,0,sill-9,step-4,26,10,hit=True)
        m.box(WOOD,x,0,head-2,step-6,23,14,hit=True)
        m.box(WOOD,x,-11,head+10,step-13,6,5)
        if air and i == bays//2:
            for sign in (-1,1):
                m.box('scarf',x+sign*(opening/2+6),-11,sill+16,9,2,24)
                if shutters:
                    shutter(m,x+sign*opening/2,sill+2,head-sill-5,min(51,opening*.29),sign,-.52)
        elif (i+style)%4 == 0 and not air:
            m.box(LIME,x,0,sill,opening+3,12,head-sill,hit=True)
            m.box(WOOD,x,-7,(sill+head)/2,opening,5,9)
        else:
            lattice(m,x,sill,opening+2,head-sill,style%3,y=2)
            if shutters and (i+style)%3==1:
                shutter(m,x-opening/2,sill+2,head-sill-5,min(40,opening*.3),1,-.65)


def portal(m, half, head, height, slide=False):
    """Pocket cheeks outside ±6; no blocking crossbar or sill above the floor."""
    for sign in (-1,1):
        x = sign*(half+8)
        for side in (-1,1):
            mat = WOOD if side < 0 else DRY
            m.box(mat, x, side*15, -16, 16, 15, head+19, hit=True)
            m.box('tenon', x, side*23, head-21, 12, 2, 11)
            m.box(mat, x+sign*7, side*23, 0, 3, 4, head-25)
    m.box(DRY, 0, 0, head, half*2+32, 42, height-head, hit=True)
    for side in (-1,1):
        m.box(WOOD,0,side*23,head+1,half*2+48,7,14)
        m.box(WOOD,0,side*24,head+14,half*2+61,10,4)
    m.box('key', 0, -21.5, head+3, half*2+24, 2, 8)
    if slide:
        m.box(DRY, 0, 0, head, 518, 11, 7)
    for side, mat in ((-1, WOOD), (1, DRY)):
        m.box(mat, 0, side*9, -5, 2*half, 18, 5)


def roof(m, x, y, eave, peak, hip=.43, lift=45):
    """Closed continuous swept tile deck, carved verge, purlins and paired hips.

    A common ring topology joins all four slopes at their mitres. The ridge
    has finite width; no degenerate triangular fan or overlapping roof boxes.
    """
    ridge = x*(1-hip)
    def point(t, side, u):
        a, b = ridge+(x-ridge)*t, 11+(y-11)*t
        xx, yy = ((u*a,-b),(a,u*b),(-u*a,b),(-a,-u*b))[side]
        z = eave+(peak-eave-34)*(1-t)**1.53+lift*abs(u)**5*(.23+.77*t)
        return xx, yy, z
    # Centre the end rise at the cap; use the same value everywhere on its short edge.
    def surface(t, side, u):
        a, b, h = point(t, side, u)
        if side%2:
            h += lift*.23*(1-abs(u)**5)*(1-t)
        return a, b, h
    steps, span = 6, 16
    rings = [[surface(j/steps, side, 2*i/span-1) for side in range(4) for i in range(span)]
             for j in range(steps+1)]
    skin(m, rings)
    for side in range(4):
        length = (x, y)[side%2]*2
        n = max(6, round(length/24))
        for j in range(steps):
            a, b = j/steps, (j+1)/steps
            # Rows run down the fall line and terminate on the diagonal hip.
            # Fanning a fixed count into the ridge pinches the tile gauge.
            m.beam(TILE,surface(a,side,-1),surface(b,side,-1),15,18)
            inner = abs(surface(a,side,1)[side%2])
            outer = abs(surface(b,side,1)[side%2])
            for k in range(1,n):
                distance = length*(k/n-.5)
                start = max(inner,abs(distance))
                if outer-start < .1:
                    continue
                t = a+(b-a)*(start-inner)/(outer-inner)
                p, q = surface(t,side,distance/start), surface(b,side,distance/outer)
                m.beam(TILE,p,q,6,9)
                if k%2 == 0:
                    m.beam(DRY, (*p[:2],p[2]-17), (*q[:2],q[2]-17), 7, 10)
            # UBX strips follow pitch; broad centre and lifted corner lanes.
            for u in (-2/3, 0, 2/3):
                p, q = surface(a, side, u), surface(b, side, u)
                axis = side%2
                reach = abs(surface(b, side, 1)[axis])
                p = list(p)
                p[axis] = q[axis]
                m.beam(None, (*p[:2],p[2]-6), (*q[:2],q[2]-6), 2*reach/3+1, 14)
        eave_trim(m, surface, side, n)
    for i in range(16):
        p, q = surface(0, 0, i/8-1), surface(0, 0, (i+1)/8-1)
        m.beam(TILE, (p[0],0,p[2]+4), (q[0],0,q[2]+4), 29, 20, hit=True)
    for sign in (-1,1):
        m.turned(TILE, sign*ridge, 0, peak-24, [(13,0),(14,6),(9,12),(7,19),(2,24)], 12)


def skin(m, rings):
    stride = len(rings[0])
    pts = [p for ring in rings for p in ring]
    n = len(pts)
    faces, charts = [], {}
    # One continuous chart per slope. Use physical course depth accumulated
    # down its centreline; do not reorient UVs to each curling face normal.
    span = stride//4
    depth = [0.]*4
    scale = 384/204800
    for j in range(len(rings)-1):
        for i in range(stride):
            side, lane = divmod(i,span)
            if lane==0:
                mid = i+span//2
                previous = depth[side]
                depth[side] += math.dist(rings[j][mid],rings[j+1][mid])
            a, b = j*stride+i, j*stride+(i+1)%stride
            cell = (a, a+stride, b+stride, b)
            uv = [(pts[k][side%2]*(1 if side<2 else -1)*scale, -v*scale)
                  for k,v in zip(cell,(previous,depth[side],depth[side],previous))]
            charts[len(faces)] = uv
            charts[len(faces)+1] = uv[::-1]
            faces.extend((cell, tuple(k+n for k in reversed(cell))))
    for i in range(stride):
        a, b = n-stride+i, n-stride+(i+1)%stride
        faces.append((a,a+n,b+n,b))
        faces.append((i,(i+1)%stride,(i+1)%stride+n,i+n))
    m.solid(TILE, pts+[(u,v,z-12) for u,v,z in pts], faces, charts=charts)


def gable(m, h, peak, style, district):
    """Through ridge, plastered gable and barge boards on paired swept pitches."""
    span = h+47
    eave = 750 + (style%3)*14
    lift = (26,41,18,32,16,24)[district-1]
    rise = peak-36-eave
    steps = 9
    for sign in (-1,1):
        with m.at(angle=0 if sign>0 else PI):
            def edge(t,u):
                return span*u,-span*t,eave+rise*(1-t)**1.46+lift*t*abs(u)**6
            for i in range(steps):
                a,b = i/steps,(i+1)/steps
                # Independent solid strips share their boundaries exactly.
                for j in range(12):
                    u,v = j/6-1,(j+1)/6-1
                    top = [edge(t,w) for t,w in ((b,u),(b,v),(a,v),(a,u))]
                    uv = [(x*384/204800,y*420/204800) for x,y,z in top]
                    m.solid(TILE,[(x,y,z-12) for x,y,z in top]+top,
                            charts={0:uv[::-1],1:uv})
                n = round(span/12)
                for k in range(n+1):
                    u = 2*k/n-1
                    p,q = edge(a,u),edge(b,u)
                    m.beam(TILE,p,q,12 if k in (0,n) else 6,10)
                    if not k%2:
                        m.beam(WOOD,(*p[:2],p[2]-17),(*q[:2],q[2]-17),9,13)
                p,q = edge(a,0),edge(b,0)
                m.beam(None,(*p[:2],p[2]-6),(*q[:2],q[2]-6),2*span,15)
                for end in (-1,1):
                    x = end*(h-9)
                    low = 735
                    # Terminate the lime infill under the verge, not in free air.
                    y0,y1 = -span*b,-span*a
                    z0,z1 = edge(b,x/span)[2]-8,edge(a,x/span)[2]-8
                    pts = corners(x,(y0+y1)/2,low,19,y1-y0,1)
                    m.solid(LIME,pts[:4]+[(u,v,z) for (u,v,_),z in zip(pts[4:],(z0,z0,z1,z1))])
                    m.beam(WOOD,(x,y0,z0-10),(x,y1,z1-10),28,18)
                    if i in (2,5):
                        m.box(WOOD,x,y1,low,26,13,z1-low)
            eave_trim(m,lambda t,side,u:edge(t,u),0,n)
            m.box(WOOD,h-9,0,730,26,26,peak-766)
            m.box(WOOD,h-7,0,742,32,2*span,14)
            with m.at(h+47,0,peak-30,PI/2):
                m.turned(TILE,0,0,0,[(13,-4),(14,4),(9,8)],12,True)
            m.turned(TILE,h+30,0,peak-42,[(13,0),(16,20),(9,36),(4,42)],12)
    m.box(TILE,0,0,peak-44,2*span,34,24,hit=True)


def eave_trim(m, surface, side, n):
    for i in range(n):
        p, q = surface(1, side, 2*i/n-1), surface(1, side, 2*(i+1)/n-1)
        m.beam(WOOD, (*p[:2],p[2]-15), (*q[:2],q[2]-15), 9, 14)
        with m.at(*p, angle=side*PI/2):
            m.turned(TILE, 0, 0, 0, [(8,-7),(8,4),(7,6),(4,7)], 10, True)
            m.box('end', 0, -4, -19, 7, 3, 8)


def apron(m, half, style, district):
    """Recessed shopfront. A clear sliding track runs behind the outer columns."""
    setback = (60, 88, 49, 76, 55, 95, 68, 82)[style]
    # The fixture zone on the smallest lots starts behind the first 80 cm.
    setback = min(setback,half-281)
    with m.at(0, -half):
        portal(m, ROUGH_HALF, ROUGH_HEAD, 344, True)
        for sign in (-1,1):
            length = half-176
            x = sign*(176+length/2)
            recess = setback if sign<0 else setback+8*(style%3)
            with m.at(x, recess):
                wall(m, length, 344, 1+(length>215), district+style, sill=72+8*(style%4))
            # The 100-degree gate arc reaches past X=165 at the deep bays.
            m.box(DRY, sign*175, (recess+8)/2, -13, 10, recess-5, 358, hit=True)
            edge = sign*(half-11)
            m.box(WOOD, edge, (recess+7)/2, -17, 18, recess+22, 362, hit=True)
            m.box(WOOD,x,(recess-36)/2,321,length,14+recess+36,16)
            # Leave the slide track flush and stop stone at the wood rebate.
            m.box(STONE,x,recess/2,-9,length,recess,9,hit=True)
            boards(m,x-length/2,x+length/2,recess,half,0,5)
        spread = 194+(style%3)*14
        for x in (-half+17, -spread, spread, half-17):
            post(m, x, -34, -4, 339, 11+district*.42)
            bracket(m, x, -34, 333, 1)
            for hand in (-1,1):
                if 177 < abs(x+hand*48) < half:
                    m.beam(WOOD,(x,-34,283),(x+hand*48,-34,326),14,14)
                    m.box('curl',x+hand*23,-41,309,23,2,12)
        m.box(WOOD, 0, -34, 326, 2*half, 22, 18, hit=True)
        m.box('key', 0, -46, 329, 2*spread, 3, 9)
        m.box(STONE, 0, -26, -30, 2*half+20, 52, 21, hit=True)
        for i in range(-4,5):
            m.box(STONE, i*half/4.5, -35, -9, half/4.5-.5, 34, 9)
        for sign in (-1,1):
            m.box(STONE, sign*(half+ROUGH_HALF)/2, -9, -9, half-ROUGH_HALF, 18, 9)
        m.hull(0, -26, -9, 2*half, 52, 9)


def stair_plan(m, h, style):
    """Wrap two flights around the central bay, with a full square turn landing."""
    outer = h-26
    width = 204+2*(style%3)
    inner = outer-width
    start = -outer+204+(style%2)*6
    run = inner-start
    # The bearing wall is outside the flight; guard only the open edge.
    with m.at(start, (inner+outer)/2):
        flight(m, run, 180, width, (-1,))
    boards(m, inner, outer, inner, outer, 180)
    with m.at((inner+outer)/2, inner, 180, -PI/2):
        flight(m, run, 180, width, (-1,))
    # Keep the full L void, not a solid second-storey cap above the stair.
    boards(m, -h+10, inner, -h+8, inner, 360)
    boards(m, -h+10, start, inner, h-10, 360)
    boards(m, inner, h-10, -h+8, start, 360)
    rail(m, (start+inner)/2, inner-7, 360, run, style)
    with m.at(inner-7, (start+inner)/2, 360, PI/2):
        rail(m, 0, 0, 0, run, style)
    with m.at(start-6, (inner+h-10)/2, 360, PI/2):
        rail(m, 0, 0, 0, h-10-inner)
    for x, y in ((inner+12,inner+12),(outer-10,inner+13)):
        post(m, x, y, 0, 165, 8, DRY)


def gallery(m, h, style, district):
    # A different sequence of full, asymmetrical and paired projecting galleries.
    left, right = ((-1,1),(-1,.4),(-.55,.55),(-.36,1),(-1,.66),(-.73,1),(-1,1),(-.6,.78))[style]
    x0, x1 = left*(h-12), right*(h-12)
    over = 42+style%3*3
    boards(m, -h, h, -h-over, -h+8, 360)
    # Recess the central saloon opening into the upper floor. Return walls
    # flank the bay, leaving the stair's front landing entirely intact.
    recess = (85,102,65,90,94,78,109,75)[style]
    with m.at(0,-h,360):
        for sign in (-1,1):
            width = h-112
            # Alternate projecting enclosed oriels with flat shutter bays.
            jetty = (style+district+(sign>0))%4 in (0,1)
            depth = -24 if jetty else 10
            with m.at(sign*(102+width/2),depth):
                wall(m,width,360,1+(width>265),district+style,sill=78+style%3*10,
                     shutters=not jetty)
            if jetty:
                for end in (109,h-17):
                    m.box(WOOD,sign*end,-6,-6,16,51,366,hit=True)
                m.box(WOOD,sign*(102+width/2),-19,340,width,61,24)
            else:
                m.box(WOOD,sign*(102+width/2),-10,306,width,47,10)
            m.box(WOOD,sign*97,recess/2,-8,13,recess+7,368,hit=True)
            post(m,sign*96,recess,0,353,9)
        with m.at(0,recess):
            portal(m,86,274,360)
        m.box(WOOD,0,10,294,218,21,39,hit=True)
        for x in (x0,x1):
            # The end newels die into the jetty on enclosed saloon wings.
            if (style+district+(x>0))%4 in (0,1):
                continue
            post(m,x,-over+12,0,354,9)
            bracket(m,x,-over+12,350,1)
            m.box(WOOD,x,0,697-360,23,over*2+22,18)
    x0 = -98 if (style+district)%4 in (0,1) else x0
    x1 = 98 if (style+district+1)%4 in (0,1) else x1
    rail(m, (x0+x1)/2, -h-over+6, 360, x1-x0, district)
    for x in (x0,x1):
        with m.at(x,-h-over/2,360,PI/2):
            rail(m, 0, 0, 0, over)
    for i in range(1, 10):
        m.box(WOOD, h*(i/5-1), -h-12, 333, 10, 2*over-14, 11)
    # Small projecting tile skirts protect the exposed joist ends.
    for i in range(2*round(h/23)):
        n = 2*round(h/23)
        x = 2*h*((i+.5)/n-.5)
        m.beam(TILE, (x,-h-over+14,352), (x,-h-50,343), 2*h/n, 7)
        m.turned(TILE, x,-h-49,344, [(6,-5),(6,4),(4,6)], 10, True)


def return_canopy(m, h, district, style):
    """Return galleries vary by trade: cargo braces, fret bands and stone cheeks."""
    width = h*(1.28,1.93,1.14,1.55,1.82,1.4,1.17,1.76)[style]
    pos = (h-width/2-12)*(-1 if style%2 else 1)
    with m.at(pos, -h):
        n = round(width/23)
        for i in range(n):
            x = width*((i+.5)/n-.5)
            rise = 13*abs(2*x/width)**5
            m.beam(TILE, (x,4,380), (x,-46,349+rise), width/n+.1, 9)
            m.turned(TILE,x,-46,349+rise,[(7,-5),(7,4),(6,6)],10,True)
            if i%2:
                m.beam(WOOD,(x,3,370),(x,-43,338+rise),6,9)
        m.box(WOOD, 0, -20, 330, width, 30, 17, hit=True)
        for sign in (-1,1):
            x = sign*(width/2-27)
            if district in (1,5):
                m.beam(WOOD, (x,0,257), (x,-29,333), 14, 12)
            else:
                bracket(m, x,-18,330,2)
            m.box(('tenon','trellis','lacquer','vine','butterfly','lotus')[district-1],
                  x,-36,330,17,3,16)


def shell(m, layout):
    stem = m.stem
    district, style = int(stem[8]), int(stem[-2:])-1
    h = -m.row['sockets']['Door_01'][1]
    peak = m.row['boundsCm'][5]
    apron(m, h, style, district)
    m.box(STONE, 0, 0, -30, h*2+12, h*2, 25, hit=True)
    boards(m,-h,h,0,h,0,5)
    boards(m,-176,176,-h+18,0,0,5)
    for sign in (-1,1):
        m.box(DRY,sign*(ROUGH_HALF+8),-h+9,-5,16,18,5)
    # Ground and upper frames, including real open shutters for closed-door Home.
    for side in range(4):
        with m.at(angle=side*PI/2):
            if side:
                if side == 2 or side == (1+style%3) or district in (3,4,6):
                    return_canopy(m, h, district, style)
                with m.at(0,-h+10):
                    wall(m, 2*h-20, 344, 3+(style+side+district)%2, district+style+side, side==2, shutters=True)
            m.box(WOOD, 0,-h+9,344,2*h,20,16,hit=True)
            if side:
                with m.at(0,-h+10,360):
                    bays = 3+(side+style)%2
                    wall(m,2*h-20,360,bays,style+side,side==2,78+style%3*10,shutters=True)
            for x in (-h+12, 0, h-12):
                bracket(m, x, -h+9, 724, 1+int(district in (3,4,6)))
            m.box(WOOD, 0, -h+11, 714, 2*h, 22, 22)
            m.box(WOOD, 0, -h+8, 732, 2*h, 18, 30)
            for i in range(-3,4):
                m.box(('end','scarf','key','lacquer','pine','curl')[district-1], i*h/3.4,-h-1,719,24,4,13)
            m.box(WOOD, h-11, -h+11, 0, 21, 21, 720, hit=True)
    with m.at(angle=PI/2 if style in (1,3,4,7) else 0):
        stair_plan(m, h, style)
    gallery(m, h, style, district)
    m.box(DRY, 0, 0, 716, h*2, h*2, 24, hit=True)
    for i in range(-2,3):
        m.box(DRY, h*i/2.65, 0, 700, 15, h*2, 16)
    # Eave depth from the catalog includes the proud round drip ends.
    form = (style+district-1)%8
    with m.at(angle=PI/2 if form in (1,3,4,6) else 0):
        if form in (1,4,5):
            gable(m,h,peak,style,district)
        else:
            hip = (.33,.63,.52,.78,.53,.23,.36,.69)[form]
            roof(m,h+47,h+47,750+8*(form%3),peak,hip,24+district*3+form*2)


TEXTURES = {'TimberWrap':'Architecture/T_Arch_TimberWeathered', 'PlasterWrap':'Architecture/T_Arch_PlasterLimewash',
            'StoneWrap':'Architecture/T_Arch_StoneAshlar', 'RoofTileWrap':'Architecture/T_Arch_RoofClayTile',
            'JoineryClamp':'Detail/T_SJ_Joinery', 'HardwareClamp':'Doors/T_Door_HardwareTrim',
            'HouseholdClamp':'Detail/T_SJ_Household', 'LatticeClamp':'Architecture/T_Arch_LatticeScreen',
            'LanternFixturesClamp':'Lighting/T_Light_LanternFixtures',
            'LanternEmissiveClamp':'Lighting/T_Light_LanternFixtures'}


def render(m, samples, *, poses=None, prefix=None):
    import bpy
    from mathutils import Vector
    from common_fbx import configure_cycles_oidn
    scene = bpy.context.scene
    configure_cycles_oidn(scene, samples, 512, 512, prefer_gpu=False)
    scene.render.threads_mode = 'FIXED'
    scene.render.threads = 6
    scene.cycles.max_bounces = 2
    scene.cycles.denoising_use_gpu = False
    scene.render.film_transparent = True
    scene.render.use_persistent_data = True
    scene.render.image_settings.color_mode = 'RGBA'
    scene.world = bpy.data.worlds.get('Overcast') or bpy.data.worlds.new('Overcast')
    scene.world.color = (1.42,1.57,1.82)
    scene.view_settings.exposure = .65
    for mat in bpy.data.materials:
        if not mat.users or mat.name.removesuffix('Dry') not in TEXTURES:
            continue
        path = TEXTURES[mat.name.removesuffix('Dry')]
        if mat.use_nodes and mat.node_tree.nodes.get('Image Texture'):
            continue
        mat.use_nodes = True
        tree = mat.node_tree
        tex = tree.nodes.new('ShaderNodeTexImage')
        tex.image = bpy.data.images.load(str(SOURCE / (path+'_D.png')), check_existing=True)
        tex.image.alpha_mode = 'CHANNEL_PACKED'
        if not tex.image.packed_file:
            tex.image.pack()
        shader = tree.nodes.get('Principled BSDF')
        tree.links.new(tex.outputs['Color'],shader.inputs['Base Color'])
        shader.inputs['Roughness'].default_value = .65
    if not scene.camera:
        sun = bpy.data.lights.new('Raking sunlight','SUN')
        sun.energy, sun.angle, sun.color = 3.2,.18,(1,.85,.69)
        key = bpy.data.objects.new('Key',sun)
        scene.collection.objects.link(key)
        key.rotation_euler = Vector((.85,.62,-1.25)).to_track_quat('-Z','Y').to_euler()
        camera = bpy.data.objects.new('Inspection',bpy.data.cameras.new('Inspection'))
        scene.collection.objects.link(camera)
        camera.data.clip_end = 50000
        scene.camera = camera
        fill = bpy.data.lights.new('Skylight bounce','POINT')
        fill.energy, fill.shadow_soft_size, fill.color = 4400000, 90, (1,.84,.7)
        light = bpy.data.objects.new('Bounce',fill)
        scene.collection.objects.link(light)
    camera, light = scene.camera, scene.objects['Bounce']
    for i, (eye, target, lens) in enumerate(poses or views(m)):
        scene.render.resolution_percentage = 100 if poses or i in (0,3) else 50
        camera.data.type = 'PERSP' if lens > 0 else 'ORTHO'
        camera.location = Vector(eye)
        camera.rotation_euler = (Vector(target)-Vector(eye)).to_track_quat('-Z','Y').to_euler()
        if lens > 0:
            camera.data.lens = lens
        else:
            camera.data.ortho_scale = -lens
        light.hide_render = not poses and i not in (0,3)
        light.location = Vector(eye)+Vector((35,0,68))
        if i==0 and not poses and not m.dry and not m.stem.startswith('SM_Door'):
            light.location = Vector(target)+Vector((60,78,58))
        scene.render.filepath = str(PREVIEW / 'tiles' / f'{prefix or m.stem}-{i}.png')
        bpy.ops.render.render(write_still=True)


def views(m):
    x0, y0, _, x1, y1, top = m.row['boundsCm']
    x, y, z = (x0+x1)/2, (y0+y1)/2, top*.48
    scale = max(m.row['spanCm'])
    door = m.stem.startswith('SM_Door')
    eye, focus = (x+110,y0-490,175), (x,y0,190)
    inside = ((-52,y0+121,175),(70,y1*.56,228),16)
    if door:
        eye, focus = (x,y0-410,175), (x,y,z)
        inside = ((x1-28,-110,160),(x1-12,0,119),32)
    elif m.dry:
        from build_shuangjin_landmarks import ascent
        inside = ascent(m)
    if m.row['category']=='SignalTower' and not m.dry:
        eye,focus = (1110,-1180,180),(560,55,1080)
    yield eye, focus, 36 if door else 23
    yield (x+scale*1.11,y-scale*1.32,z+scale*.68), (x,y,z), 31
    yield (x-scale*.42,y1+scale*.94,175), (x,y1,top*.4), 24
    yield inside
    yield (x-scale*.53,y-scale*.65,z+scale*1.8), (x,y,z), 32
    yield (x+scale*2,y,z), (x,y,z), -scale*1.11


def sheets(selection=None):
    from PIL import Image, ImageDraw
    files = [r['variant'] for r in sj.load_catalog().values() if r['artId'] in ('ART-022','ART-024','ART-025')
             and (not selection or r['variant'] in selection)]
    if 'SM_Landmark_SignalTower_Ext' in files:
        files.append('BeaconDeck')
    for j, stem in enumerate(files):
        sheet = Image.new('RGB',(1024,1024),'#dedacf')
        for i in range(6):
            tile = Image.open(PREVIEW / 'tiles' / f'{stem}-{i}.png').convert('RGBA')
            if not tile.getchannel('A').getbbox():
                raise ValueError(f'{stem}: empty {i}')
            if i == 5:
                mask = tile.getchannel('A')
                tile = Image.new('RGBA',tile.size,'#253233')
                tile.putalpha(mask)
            if i in (0,3):
                sheet.paste(tile, (0 if not i else 512,0), tile)
            else:
                offset = (1,2,4,5).index(i)
                tile = tile.resize((256,256), Image.Resampling.LANCZOS)
                sheet.paste(tile, (offset*256,603), tile)
        draw = ImageDraw.Draw(sheet)
        draw.text((14,536), stem+'   /   street + ascent   /   SJ021', fill='#282119', font_size=26)
        draw.text((14,891), 'three-quarter                rear / soffit                  roof                              return',
                  fill='#282119', font_size=21)
        sheet.save(PREVIEW / (stem+'.png'))
        if j%8 == 0:
            index = Image.new('RGB',(1440,720),'#dedacf')
        index.paste(sheet.resize((360,360)), (360*(j%4),360*((j%8)//4)))
        if j%8 == 7 or j+1 == len(files):
            index.save(PREVIEW / f'index-{j//8}.jpg',quality=91)
    print(f'{len(files)} Cycles sheets, {6*len(files)} views')


def preview_front(m, layout, catalog):
    """Inspect the open assembly for the first real lot using each design."""
    from build_shuangjin_doors import leaf
    lot = next(r for r in layout['Lots'] if r['design']==m.stem)
    door = next(r for r in layout['Doors'] if r['buildingId']==lot['id'])
    rule = layout['DoorsIndex']['variants'][door['variant']]
    panel = Joinery(catalog[f"SM_Door_{door['variant']}_01"])
    x,y,z = m.row['sockets']['Door_01']
    with panel.at(x,y,z):
        for u,v,b,w,d,h,mat in reveals(door,rule):
            panel.box(mat,u,v,b,w,d,h)
        if rule['slideDistanceCm']:
            with panel.at(door['hingeSign']*rule['slideDistanceCm']):
                leaf(panel,layout)
        else:
            for hand in ((1,-1) if rule['clearWidthCm']>170 else (1,)):
                angle = (0 if hand==1 else PI)+hand*door['hingeSign']*math.radians(rule['openAngleDeg'])
                with panel.at(-hand*rule['clearWidthCm']/2,angle=angle):
                    leaf(panel,layout)
    panel.bake()


def run(family, build):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('-NoProfile', '-NonInteractive', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--only', nargs='+', metavar='STEM')
    parser.add_argument('--preview', action='store_true')
    parser.add_argument('--samples', type=int, default=3)
    parser.add_argument('--resume-preview', action='store_true')
    parser.add_argument('--sheets', action='store_true')
    parser.add_argument('--ticket', default=TICKET, help='preview folder under Saved/Previews')
    default_args = [] if 'bpy' in sys.modules else sys.argv[1:]
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else default_args)
    global PREVIEW
    if not sj.ID.fullmatch(args.ticket.replace('-', '_')):
        parser.error('Invalid preview ticket')
    PREVIEW = ROOT / 'Saved/Previews' / args.ticket
    PREVIEW.resolve().relative_to(ROOT / 'Saved/Previews')
    if args.sheets:
        sheets(args.only)
        return
    from common_fbx import reset_scene_cm, export_shuangjin_fbx
    layout = sj.load_layout()
    catalog = sj.load_catalog()
    rows = [r for r in catalog.values() if Path(r['mesh']).parent.name == family]
    if args.only:
        rows = [r for r in rows if r['variant'] in args.only]
        if len(rows) != len(args.only):
            raise ValueError('Unknown or duplicate selection')
    if not rows:
        raise ValueError('Unknown selection')
    if args.preview and args.resume_preview:
        rows = [r for r in rows if not all((PREVIEW / 'tiles' / f"{r['variant']}-{i}.png").is_file() for i in range(6))]
        if not rows:
            print('All preview tiles exist')
            return
    counts = []
    for row in rows:
        if args.preview and counts:
            import bpy
            bpy.data.batch_remove([o for o in bpy.data.objects if o.type=='MESH']+list(bpy.data.meshes))
        else:
            reset_scene_cm()
        m = Joinery(row)
        build(m, layout)
        m.bake(not args.preview)
        if args.preview:
            if family=='Kits':
                preview_front(m,layout,catalog)
            render(m, args.samples)
            if m.stem == 'SM_Landmark_SignalTower_Ext':
                from build_shuangjin_landmarks import beacon_preview
                beacon_preview(layout, args.samples)
        else:
            export_shuangjin_fbx(row)
        counts.append(len(m.faces))
        print(f'{m.stem}: {len(m.faces)} tris, {len(m.hulls)} UBX', flush=True)
    print(f'{family}: {len(rows)} models, {min(counts)}..{max(counts)} tris', flush=True)


if __name__ == '__main__':
    run('Kits', shell)
