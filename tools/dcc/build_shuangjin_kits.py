"""ART-022 • SJ022 timber courts and common bench. All dimensions in cm.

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
from regions.shuangjin.d3 import party_stairs, rim_joinery
from regions.shuangjin.d4 import court_joinery

ROOT = HERE.parents[1]
TICKET = 'ARCH-006'
PREVIEW = ROOT / 'Saved/Previews' / TICKET
SOURCE = ROOT / 'Staging/Textures/Shuangjin'
PI = math.pi
WOOD, LIME, TILE, STONE, DRY = 'TimberWrap', 'PlasterWrap', 'RoofTileWrap', 'StoneWrap', 'TimberWrapDry'
FLOOR = 0
CUBE = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
# Designer's four-by-four sheet, numbered from the top left. Between texel centres.
MOTIFS = ('end', 'tenon', 'butterfly', 'scarf', 'wave', 'stock', 'grip', 'lotus',
          'lacquer', 'diamond', 'key', 'trellis', 'cloud', 'vine', 'pine', 'curl')
ROUGH_HALF = 160
ROUGH_HEAD = 314
CERAMICS = 'SM_Kit_D2_11'
TAILOR = 'SM_Kit_D2_12'
GRAIN = 'SM_Kit_D2_13'
SAIL_LOFT = 'SM_Kit_D1_16'
WHARF_DEPOTS = ('SM_Kit_D1_03', 'SM_Kit_D1_04')
DEEP_BAYS = (*sj.DEEP_SHOPS, CERAMICS, SAIL_LOFT)
DEEP_TRADES = (CERAMICS, SAIL_LOFT)
QUAY_WORKSHOPS = ('SM_Kit_D1_14','SM_Kit_D1_15','SM_Kit_D1_17','SM_Kit_D1_18')
LOW_WORKSHOPS = ('SM_Kit_D1_01', 'SM_Kit_D1_02', 'SM_Kit_D2_02', TAILOR, GRAIN, *QUAY_WORKSHOPS)
FITTED_GALLERIES = (*sj.LANTERN_STAIRS, *sj.RIM_STAIRS, *DEEP_BAYS)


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
    if row['kind'] == 'Modular' and door['from'].startswith('PUB_'):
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
        # The larger headland and guild halls carry up to four hip roofs. Keep their
        # tile gauge and silhouette, sharing the roof skin as the underside.
        self.headland = (
            self.stem in sj.SHRINE_HEADLAND_SIDES or self.stem.startswith('SM_Kit_D3_')
        ) and int(self.stem[-2:]) >= 5
        self.points, self.faces, self.uv, self.indices, self.hulls = [], [], [], [], []
        self.frame = (0, 0, 0, 1, 0)
        self.end_fit = None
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
        if self.end_fit is not None:
            dims, hit = self.end_fit(self, dims, hit)
        self.solid(mat, corners(*dims), hit=hit, finishes=finishes)

    def tie_beam(self, y, z, span, depth, height, rebate):
        """House the ends inside a warehouse return. Retain the wall bearing."""
        cut = rebate if self.stem in WHARF_DEPOTS and not self.frame[2] else 0
        self.box(WOOD, 0, y, z, span-2*cut, depth, height)
        self.hull(0, y, z, span, depth, height)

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
            if self.headland:
                self.solid(WOOD, rim[:4]+[(u,y-d/2-.9,z+h/2)],
                           [(j,(j+1)%4,4) for j in range(4)])
            else:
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
        if self.headland:
            sides = 5 if horizontal and mat==WOOD else min(sides,10)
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


def bracket(m, x, y, top, tiers, *, inner_limit=None, end_post=False):
    """Interlocked arms, bearing blocks, proud cloud-cut spandrels."""
    for i in range(tiers):
        length = (40 if m.stem in DEEP_BAYS else 45) if end_post else 53+i*33
        z = top-(tiers-i)*15
        m.box(WOOD, x, y, z, length, 14, 8)
        # Where space is tight, house the inner end in the head timber.
        # Keep the full exterior cantilever and its bearing blocks.
        cut = max(0,(length-14)/2-inner_limit) if inner_limit is not None else 0
        m.box(WOOD, x, y-cut/2, z+7, 13, length-14-cut, 8)
        for sign in (-1, 1):
            m.box(WOOD, x+sign*(length/2-7), y, z+7, 12, 13, 9)
            m.box('cloud', x+sign*(length/2-9), y-7.4, z+1, 17, 1, 6)


def rail(m, x, y, z, length, pattern=0, timber=DRY, *, slim=False, shared_end=False):
    # Mortised balusters along the narrow party wall. The handrail is
    # deeper than it is wide, in the same plane as the inclined guard.
    depth = 5.5 if slim else 9
    count = max(1, round(length/152))
    for i in range(count if shared_end else count+1):
        u = x+length*(i/count-.5)
        m.box(timber, u, y, z, 9, depth, 105)
        m.box(timber, u, y, z+104, 11, depth if slim else 11, 5)
        if not slim:
            m.turned(timber, u, y, z+109, [(4,0),(5,4),(2,8)], 8)
    for h in (10, 73, 94):
        finish = 'lacquer' if m.dry and h==94 and pattern==4 else timber
        m.box(finish, x, y, z+h, length, min(depth,7 if h==94 else 5), 6)
    n = max(1, round(length/16))
    for i in range(n):
        u = x+length*((i+.5)/n-.5)
        m.box(timber, u, y, z+16, 3.5, 4, 57)
        if (i+pattern)%3 == 1:
            m.box(timber, u, y, z+79, 5, 5, 15)
            if not slim:
                m.box('diamond', u, y-3, z+81, 9, 2, 10)
    m.hull(x, y, z, length+8, depth, 105)


def stair_beam(m,mat,y,run,rise,z,width,height,start=0):
    # Bound each pitched section locally. A single AABB on a long stringer
    # spans both landings, falsely obstructing the doorway below the high end.
    n = 20 if m.row['category']=='Kit' else 1
    if m.stem in sj.HILL_STAIRS:
        n = round(rise/18)
    def point(i):
        x = start+(run-start)*i/n
        return x,y,z+rise*x/run
    for i in range(n):
        m.beam(mat,point(i),point(i+1),width,height,hit=True)


def flight(m, run, rise, width=204, guards=(-1,1), *, flush=False, stone=False, return_steps=0):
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
    for side in (-1,1):
        y = side*(width/2-6)
        if stone:
            m.beam(STONE, (0,y,0), (run,y,rise), 12, 16)
        elif m.stem in sj.HILL_STAIRS:
            # At 18:19 pitch the old string projects through the back
            # of each tread. Keep its crown below the board and leave
            # the full 320 cm above the flight stacked underneath.
            stair_beam(m,DRY,y,run,rise,-10.5,12,15,inset)
        else:
            # Seat the sloped strings below the back of each housed tread.
            bed, web = (-15, 20) if m.stem in sj.RIM_STAIRS else (-8, 20)
            if m.stem in sj.COURT_STYLES:
                # With two flights stacked the underside clears the next
                # full tread by 321 cm, even at the short side of a riser.
                bed, web = -10.75, 14.5
            stair_beam(m,DRY,y,run,rise,bed,12,web,inset)
        if side not in guards:
            continue
        slim = m.stem in DEEP_BAYS
        grip = 5.5 if slim else 8
        y = side*(width/2+(grip/2 if slim else 5))
        stop = n-return_steps
        for ht in (0, 94):
            finish = 'lacquer' if m.row['category']=='GrandTeahouse' and ht else material
            stair_beam(m,finish,y,stop*d,stop*h,ht,grip,9)
        for i in range(stop+1):
            m.box(material, i*d, y, i*h, 5, 5, 97)
        for x, z in ((0,0), (stop*d,stop*h)):
            m.box(material, x, y, z, 8, grip, 105)
            m.box(material if slim else 'end', x, y, z+105, 9, grip if slim else 9, 3)


def boards(m, x0, x1, y0, y1, z, thick=16):
    """Finished floor on joists. Keep the collision plane exactly at the anchor."""
    w, d = x1-x0, y1-y0
    x, y = (x0+x1)/2, (y0+y1)/2
    n = max(1, round(w/25))
    # Keep dark seams legible, with a continuous rebate beneath the
    # screens and treads in the new guild and lamp workshops.
    rebate = .45 if m.stem in sj.RIM_STAIRS or m.stem in sj.COURT_STYLES else 3.5
    m.box(DRY, x, y, z-thick, w, d, thick-rebate, hit=False)
    for i in range(n):
        m.box(DRY, x0+w*(i+.5)/n, y, z-3.5, w/n-.22, d, 3.5)
    m.hull(x, y, z-thick, w, d, thick)


def lattice(m, x, z, width, height, style=0, y=0, *, fanlight=False):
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
        # A short paper sash leaves the high bars open to daylight. The
        # sill and rail still screen seated work from the street.
        paper_h = height-16
        if fanlight:
            paper_h = height*.33
            m.box(WOOD,x,y,z+6+paper_h,width-16,9,6)
        leaves = math.ceil(n/14)
        for i in range(leaves):
            a, b = round(n*i/leaves), round(n*(i+1)/leaves)
            center = x+(width-16)*((a+b)/(2*n)-.5)
            paper = ('LatticeClamp', 1/16, .04, (1+b-a)/16, .96)
            m.box(WOOD, center, y+2.5, z+8, (width-16)*(b-a)/n, 1, paper_h,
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


def wall(m, width, height, bays, style, air=False, sill=94, *, shutters=False,
         stair_wall=False, party_return=False, fanlight=False, shallow_shoe=False, housed_bead=False,
         court_back=False, flush_end=0):
    """Continuous rebated sole and head; -Y outside, +Y room lining.

    The 26 cm downstand is *inside* each wall footprint, rather than a
    surface strip along the visible seam. Both ends are closed by a return.
    """
    head = height-71
    step = width/bays
    base = STONE if m.frame[2] == 0 or sill>80 else WOOD
    # Keep the structural sole embedded in the plinth. The lining laps both
    # the floorboards and the limewash, including the ends of mitred returns.
    m.box(base,0,0,-32,width,19,57,hit=True)
    apron = 20 if stair_wall else 24
    cut = .6*flush_end
    if shallow_shoe:
        # Thin the inside shoe and its bead to match the window sill.
        # Keep the outside wall, sill and gallery in place.
        m.box(DRY,0,9,-apron,width+2,7,23+apron)
        m.box(DRY,0,12,16,width+2,3,5)
    else:
        # House the facing flush against the tea room's inner return. Its
        # outer edge otherwise reaches 15 mm into the stair below.
        lining = 7 if stair_wall and m.stem=='SM_Kit_D4_15' else 10
        m.box(DRY,0,lining,-apron,width+2,9,23+apron)
        # At the outer corner of a depot only, stop the four mouldings
        # short of the next exposed end grain. Retain the portal ends.
        m.box(DRY,-cut/2,14,16,width-3 if housed_bead else width+2-abs(cut),5,5)
    m.box(WOOD,-cut/2,0,21,width-abs(cut),20,6)
    m.box(LIME,0,0,23,width,12,sill-21,hit=True)
    m.box(LIME,0,0,head-1,width,12,height-head+1,hit=True)
    m.box(WOOD,-cut/2,0,height-17,width-abs(cut),21,17)
    m.box(DRY,-cut,10,height-26,width-2*abs(cut),7,12)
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
        # Deep exterior hood and splayed cheeks return to the inset paper.
        m.box(WOOD,x,-6 if party_return else -12,head,opening+18,22,8)
        for hand in (-1,1):
            m.box(WOOD,x+hand*(opening/2+5),-6 if party_return else -10,sill,8,21,head-sill)
        if air and i == bays//2:
            if court_back:
                with m.at(x, 0, sill):
                    court_joinery.rear_light(m, opening, head-sill)
            elif m.stem == CERAMICS and not m.frame[2]:
                from regions.shuangjin.d2.cartway_shops import porcelain_light
                porcelain_light(m,x,opening,sill,head)
            for sign in (-1,1):
                m.box('scarf',x+sign*(opening/2+6),-11,sill+16,9,2,24)
                if shutters:
                    shutter(m,x+sign*opening/2,sill+2,head-sill-5,min(51,opening*.29),sign,-.52)
        elif (i+style)%4 == 0 and not air and not fanlight:
            m.box(LIME,x,0,sill,opening+3,12,head-sill,hit=True)
            m.box(WOOD,x,-7,(sill+head)/2,opening,5,9)
        else:
            lattice(m,x,sill,opening+2,head-sill,style%3,y=2,fanlight=fanlight)
            if shutters and (i+style)%3==1:
                shutter(m,x-opening/2,sill+2,head-sill-5,min(40,opening*.3),1,-.65)


def portal(m, half, head, height, slide=False, *, rail_start=-259, rail_end=259):
    """Pocket cheeks outside ±6; no blocking crossbar or sill above the floor."""
    for sign in (-1,1):
        x = sign*(half+8)
        for side in (-1,1):
            mat = WOOD if side < 0 else DRY
            m.box(mat, x, side*15, -16, 16, 15, head+19, hit=True)
            m.box('tenon', x, side*23, head-21, 12, 2, 11)
            m.box(mat, x+sign*7, side*23, 0, 3, 4, head-25)
    m.box(DRY, 0, 0, head, half*2+32, 42, height-head, hit=True)
    upper_turn = slide and m.frame[2]==360 and m.stem in sj.HILL_STAIRS
    for side in (-1,1):
        if upper_turn and side>0:
            # End the mouldings at the rear jamb, outside the clear turn.
            m.box(WOOD,0,21,head+1,half*2+48,6,14)
            m.box(WOOD,0,22,head+14,half*2+61,6,4)
        else:
            m.box(WOOD,0,side*23,head+1,half*2+48,7,14)
            m.box(WOOD,0,side*24,head+14,half*2+61,10,4)
    m.box('key', 0, -21.5, head+3, half*2+24, 2, 8)
    if slide:
        m.box(DRY, (rail_end+rail_start)/2, 0, head, rail_end-rail_start, 11, 7)
    # One unbroken sleeper under the two finish pieces. No proud collision
    # at the door sweep or exposed orange strip under a sliding track.
    m.box(DRY, 0, 0, -32, 2*half+24, 42, 30)
    # Upper doors already stand over finished boards. Leave them
    # continuous across the sill, with the sleeper underneath.
    if m.frame[2]==0 or (m.stem not in FITTED_GALLERIES and not upper_turn):
        for side, mat in ((-1, WOOD), (1, DRY)):
            m.box(mat, 0, side*9, -5, 2*half, 18, 5)


def barrel(m, p, q, radius=7, *, uv_shift=None):
    """Convex half-cylinder on the fall line, flared lap at the lower end."""
    from mathutils import Vector
    a, b = Vector(p), Vector(q)
    axis = (b-a).normalized()
    across = Vector((0,0,1)).cross(axis).normalized()
    up = axis.cross(across)
    if m.headland and not uv_shift:
        # Open soffit rests on the continuous tile skin. Adjacent courses
        # overlap and the terminal ends are closed by the eave medallions.
        arcs = 3 if m.stem.endswith(('_07', '_09')) else 4
        ring = [across*math.cos(i*PI/arcs)+up*math.sin(i*PI/arcs) for i in range(arcs+1)]
        pts = [tuple(center+v*r) for center,r in ((a,radius*.88),(b,radius)) for v in ring]
        m.solid(TILE, pts, [(i,i+1,i+arcs+2,i+arcs+1) for i in range(arcs)])
        return
    ring = [across*math.cos(i*PI/5)+up*math.sin(i*PI/5) for i in range(6)]
    pts = [tuple(center+v*r) for center,r in ((a,radius*.88),(b,radius)) for v in ring]
    sides = [(i,(i+1)%6,(i+1)%6+6,i+6) for i in range(6)]
    faces = sides+[tuple(reversed(range(6))),tuple(range(6,12))]
    charts = None
    if uv_shift:
        du, dv = uv_shift
        charts = {
            idx: [(u + du, v + dv) for u, v in chart(TILE, [pts[j] for j in face], m.density)]
            for idx, face in enumerate(faces)
        }
    m.solid(TILE, pts, faces, charts=charts)


def d3_repair_patch(m, surface, side, n, steps, style):
    """Asymmetric darker replacement-tile roof-repair patch for SM_Kit_D3_* (Wave 2)."""
    if not m.stem.startswith('SM_Kit_D3_'):
        return
    # Deterministic asymmetric windward repair zone unique per D3 kit design.
    patch_side = (0, 2, 0, 2, 0, 2, 0, 2, 0, 2)[style]
    if side != patch_side:
        return
    k_lo = max(2, min(n - 5, round(n * (0.18 + 0.06 * (style % 5)))))
    k_hi = min(n - 2, k_lo + 3 + (style % 3))
    j_lo = 1 + (style % 2)
    j_hi = min(steps, j_lo + 3)
    length = abs(surface(1, side, 1)[side % 2]) * 2
    for j in range(j_lo, j_hi):
        a, b = j / steps, (j + 1) / steps
        inner = abs(surface(a, side, 1)[side % 2])
        outer = abs(surface(b, side, 1)[side % 2])
        for k in range(k_lo, k_hi + 1):
            distance = length * (k / n - 0.5)
            start = max(inner, abs(distance))
            if outer - start < 0.1:
                continue
            t = a + (b - a) * (start - inner) / (outer - inner)
            p = surface(t, side, distance / start)
            q = surface(b, side, distance / outer)
            # Slightly proud (+2.2 cm) lapped replacement barrel tile mapped to
            # darkest weathered column of T_Arch_RoofClayTile_D (zero UV stretch).
            barrel(m, (p[0], p[1], p[2] + 2.2), (q[0], q[1], q[2] + 2.2), 7.6, uv_shift=(0.875, 0.25))
            if j == j_lo and k in (k_lo, k_hi):
                # Dark weathered timber storm-batten repair cleat along patch edge.
                m.beam(WOOD, (p[0], p[1], p[2] + 3.0), (q[0], q[1], q[2] + 3.0), 4.2, 4.5)


def d3_ridge_accent(m, surface, ridge, peak, style):
    """Subtle Song D3 roofline silhouette & ridge-repair differentiation within catalog peak."""
    if not m.stem.startswith('SM_Kit_D3_'):
        return
    # Stepped darker replacement ridge-saddle tiles (notably 3 on SM_Kit_D3_06 for BLD_D3_039).
    if style == 5:
        # Three darker stepped replacement ridge-tile segments along main crest.
        for frac in (-0.34, 0.04, 0.38):
            rx = ridge * frac
            p = surface(0, 0, frac)
            m.box(WOOD, rx, 0, p[2] + 13.5, 42, 31, 4.5)
            m.box(TILE, rx, 0, p[2] + 16.5, 38, 28, 7.5)
    elif style in (0, 4, 6):
        # Central stepped Song ridge saddle & carved baoding/scroll collar (strictly <= peak).
        mid_z = surface(0, 0, 0)[2]
        cap_h = min(22, max(10, peak - (mid_z + 14) - 2))
        m.box(WOOD, 0, 0, mid_z + 13, 62 if style == 6 else 48, 30, 5)
        m.box(TILE, 0, 0, mid_z + 17, 46 if style == 6 else 36, 25, max(6, cap_h - 6))
        if style == 6:
            # Commanding 3F counting-house (BLD_D3_008/055) stepped ridge-end chiwen horns.
            for sign in (-1, 1):
                hx = sign * max(18, ridge - 18)
                m.box(WOOD, hx, 0, peak - 28, 18, 24, 6)
                m.box(TILE, hx, 0, peak - 22, 16, 20, 16)
                m.box(TILE, hx + sign * 4, 0, peak - 8, 10, 14, 8)
        elif style == 0:
            for sign in (-1, 1):
                m.box(TILE, sign * max(12, ridge - 14), 0, peak - 19, 14, 18, 12)
    elif style in (1, 7, 8, 9):
        # Asymmetric ridge-saddle repair blocks differentiating sister kits cleanly.
        for frac in ((-0.28, 0.32) if style % 2 else (-0.42, 0.16)):
            rx = ridge * frac
            p = surface(0, 0, frac)
            m.box(WOOD, rx, 0, p[2] + 13, 32, 28, 4)
            m.box(TILE, rx, 0, p[2] + 16, 28, 24, 6)


def d3_party_side(m, half, depth, level, style):
    """Zero-protrusion (0.0 cm proud) flush/inset Song timber & clerestory relief for D3 party walls.

    Every vertex satisfies y >= -depth (0.0 cm proud of +/-x lot boundary) with
    strictly butt-jointed non-overlapping horizontal/vertical timber planes (zero
    coplanar Z-fighting) so 0.0 cm party lots (BLD_D3_003/009/027 and SM_Kit_D3_03
    neighbors) have zero clash (DEC-152).
    """
    bays = 5 if style == 3 else 4
    step = (2 * half) / bays
    # Compute exact pilaster center/width and clear inter-pilaster bay intervals [lo, hi].
    pilasters = []
    for i in range(bays + 1):
        u = step * i - half
        w = 16.0
        if i == 0:
            u += 7.5
            w = 15.0
        elif i == bays:
            u -= 7.5
            w = 15.0
        pilasters.append((u, w))
    bay_spans = [
        (pilasters[i][0] + pilasters[i][1] / 2.0, pilasters[i + 1][0] - pilasters[i + 1][1] / 2.0)
        for i in range(bays)
    ]

    # Preserve exact collision slab envelope [-depth, -depth+18] for zero interior/door drift.
    m.hull(0, -depth + 9.0, -12 if not level else 0, 2 * half, 18.0, 377 if not level else 365)
    if not level:
        # Level 0: Segmented dressed ashlar plinth (z=-34..54, 34 cm >= 24 cm below floor 0).
        m.hull(0, -depth + 10.0, -34, 2 * half, 20.0, 88)
        m.box(STONE, 0, -depth + 10.0, -34, 2 * half, 20.0, 54)
        m.box(STONE, 0, -depth + 10.75, 20.0, 2 * half, 18.5, 2.5)
        stones = 8 if style == 3 else 7
        sw = (2 * half) / stones
        for i in range(stones):
            sx = sw * (i + 0.5) - half
            m.box(STONE, sx, -depth + 10.0, 22.5, sw - 1.6, 20.0, 21.5)
        party_stairs.point_joints(m, half, depth, stones)
        m.box(STONE, 0, -depth + 10.75, 44.0, 2 * half, 18.5, 2.5)
        m.box(STONE, 0, -depth + 10.0, 46.5, 2 * half, 20.0, 7.5)
        # Flush timber sole-plate rail above ashlar plinth (z=54..66, 0.0 cm proud).
        m.box(WOOD, 0, -depth + 9.0, 54.0, 2 * half, 18.0, 12.0)
        # Butt-jointed flush vertical timber pilasters (z=66..326, zero Z overlap with rails).
        for u, w in pilasters:
            m.box(WOOD, u, -depth + 9.0, 66.0, w, 18.0, 260.0)
        # Per-bay recessed lime panels, wainscot rails, dado battens & high transom frieze.
        for i, (lo, hi) in enumerate(bay_spans):
            bx = (lo + hi) / 2.0
            bw = hi - lo
            m.box(LIME, bx, -depth + 10.2, 66.0, bw, 15.6, 260.0)
            # Mid-wainscot timber rail recessed 1.0 cm (1.4 cm proud of recessed lime).
            m.box(WOOD, bx, -depth + 6.0, 128.0, bw, 10.0, 10.0)
            # Dado vertical battens recessed 1.4 cm (1.0 cm proud of lime, zero coplanar overlap).
            for sub in (-0.28, 0.28):
                m.box(WOOD, bx + sub * bw, -depth + 5.4, 66.0, 6.0, 8.0, 62.0)
            # Inset shoulder brackets tucked 1.0 cm behind party plane, strictly inside bay clear width.
            for side_dir in (-1, 1):
                edge = lo + 6.0 if side_dir < 0 else hi - 6.0
                m.box(WOOD, edge, -depth + 5.0, 314.0, 12.0, 8.0, 12.0)
            # High ground-floor recessed timber-barred transom frieze on central bays.
            if 0 < i < bays - 1:
                m.box(WOOD, bx, -depth + 5.0, 274.0, bw, 8.0, 8.0)
                bars = 5 if style == 3 else 6
                for b_idx in range(1, bars):
                    ux = lo + bw * (b_idx / bars)
                    m.box(WOOD, ux, -depth + 5.5, 282.0, 3.0, 8.0, 44.0)
        # Horizontal floor-beam ledger band (z=326..360, strictly butt-jointed, zero coplanar faces).
        m.box(WOOD, 0, -depth + 9.0, 326.0, 2 * half, 18.0, 9.0)
        m.box(WOOD, 0, -depth + 10.0, 335.0, 2 * half, 16.0, 17.0)
        for i in range(bays * 2 + 1):
            tx = (2 * half - 20.0) * (i / (bays * 2) - 0.5)
            m.box(WOOD, tx, -depth + 1.0, 336.0, 16.0, 2.0, 15.0)
        m.box(WOOD, 0, -depth + 9.0, 352.0, 2 * half, 18.0, 8.0)
        return

    # Level 1: Timber floor-beam sill ledger (z=0..25, replaces legacy 2F floating grey stone band).
    m.box(WOOD, 0, -depth + 9.0, 0.0, 2 * half, 18.0, 14.0)
    m.box(WOOD, 0, -depth + 9.75, 14.0, 2 * half, 16.5, 3.0)
    m.box(WOOD, 0, -depth + 9.0, 17.0, 2 * half, 18.0, 8.0)
    # Aligned upper-story butt-jointed flush vertical timber pilasters (z=25..324, 0.0 cm proud).
    for u, w in pilasters:
        m.box(WOOD, u, -depth + 9.0, 25.0, w, 18.0, 299.0)
    # Per-bay spandrels, clerestory transom sills & recessed 3.0 cm upper clerestory lattice transoms.
    for i, (lo, hi) in enumerate(bay_spans):
        bx = (lo + hi) / 2.0
        bw = hi - lo
        m.box(LIME, bx, -depth + 10.2, 25.0, bw, 15.6, 181.0)
        m.box(WOOD, bx, -depth + 6.0, 110.0, bw, 10.0, 9.0)
        # Flush clerestory transom sill strictly between pilasters (z=206..216, 0.0 cm proud).
        m.box(WOOD, bx, -depth + 9.0, 206.0, bw, 18.0, 10.0)
        if 0 < i < bays - 1:
            # Solid weather-tight interior backing behind clerestory zone (y in [-depth+9, -depth+18]).
            m.box(LIME, bx, -depth + 13.5, 216.0, bw, 9.0, 108.0)
            # Shadow-box cheek liners flush at -depth returning 9 cm deep inside bay clear width.
            m.box(WOOD, lo + 2.0, -depth + 4.5, 216.0, 4.0, 9.0, 108.0)
            m.box(WOOD, hi - 2.0, -depth + 4.5, 216.0, 4.0, 9.0, 108.0)
            inner_w = bw - 8.0
            # Recessed lattice sash stiles & rails inset strictly 3.0 cm from outer plane.
            m.box(WOOD, lo + 6.5, -depth + 5.5, 216.0, 5.0, 5.0, 108.0)
            m.box(WOOD, hi - 6.5, -depth + 5.5, 216.0, 5.0, 5.0, 108.0)
            for rz in (216.0, 318.0):
                m.box(WOOD, bx, -depth + 5.5, rz, inner_w - 10.0, 5.0, 6.0)
            pane_w = inner_w - 10.0
            # Registered LatticeClamp paper screen inset 6.5 cm inside party plane.
            cols = max(4, min(12, round(pane_w / 13.0)))
            paper = ('LatticeClamp', 1 / 16, 0.04, (1 + cols) / 16, 0.96)
            m.box(WOOD, bx, -depth + 7.5, 222.0, pane_w, 1.0, 96.0, finishes={2: paper, 4: paper})
            # Slender Song vertical lattice mullions at 3.0 cm inset, horizontal crossbars at 3.4 cm inset.
            for c_idx in range(1, cols):
                ux = bx + pane_w * (c_idx / cols - 0.5)
                m.box(WOOD, ux, -depth + 5.0, 222.0, 2.6, 4.0, 96.0)
            cross_fracs = (0.18, 0.25, 0.75, 0.82) if style == 3 else (0.16, 0.50, 0.84)
            for frac in cross_fracs:
                m.box(WOOD, bx, -depth + 5.4, 222.0 + frac * 96.0, pane_w, 4.0, 2.8)
        else:
            # Outer bays: recessed plaster panel (2.4 cm inset) with proud-of-lime vertical timber bars.
            m.box(LIME, bx, -depth + 10.2, 216.0, bw, 15.6, 108.0)
            for sub in (-0.25, 0.0, 0.25):
                m.box(WOOD, bx + sub * bw, -depth + 4.4, 216.0, 4.0, 6.0, 108.0)
    # Upper eaves wall-plate & frieze ledger beneath matouqiang gable (z=324..360, zero overlap).
    m.box(WOOD, 0, -depth + 9.0, 324.0, 2 * half, 18.0, 10.0)
    m.box(WOOD, 0, -depth + 10.0, 334.0, 2 * half, 16.0, 16.0)
    for i in range(bays * 2 + 1):
        tx = (2 * half - 20.0) * (i / (bays * 2) - 0.5)
        m.box(WOOD, tx, -depth + 1.0, 335.0, 15.0, 2.0, 14.0)
    m.box(WOOD, 0, -depth + 9.0, 350.0, 2 * half, 18.0, 10.0)


def flight_setback(x):
    """Ease the drip line back over the central bay of a street gallery.

    The tile noses project a further 8 cm. Keep the full 100 cm air link
    outside the sill, blending into the regular gauge before the hips.
    """
    return 8*max(0, min(1, (210-abs(x))/110))


def roof(m, x, y, eave, peak, hip=.43, lift=45, *, fitted=False, raised=False):
    """Closed continuous swept tile deck, carved verge, purlins and paired hips.

    A common ring topology joins all four slopes at their mitres. The ridge
    has finite width; no degenerate triangular fan or overlapping roof boxes.
    """
    ridge = x*(1-hip)
    def point(t, side, u):
        a, b = ridge+(x-ridge)*t, 11+(y-11)*t
        xx, yy = ((u*a,-b),(a,u*b),(-u*a,b),(-a,-u*b))[side]
        if side==0 and m.stem in ('SM_Kit_D4_05','SM_Kit_D4_06',*sj.LANTERN_TOWERS, TAILOR, GRAIN, *QUAY_WORKSHOPS):
            yy += flight_setback(xx)*max(0,3*t-2)
        z = eave+(peak-eave-34)*(1-t)**1.53+lift*abs(u)**5*(.23+.77*t)
        return xx, yy, z
    # Centre the end rise at the cap; use the same value everywhere on its short edge.
    def surface(t, side, u):
        a, b, h = point(t, side, u)
        if side%2:
            h += lift*.23*(1-abs(u)**5)*(1-t)
        return a, b, h
    steps, span = (5, 12) if m.headland and m.stem.endswith(("_07", "_09")) else (6, 16)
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
            m.beam(TILE,surface(a,side,-1),surface(b,side,-1),15,18,hit=fitted)
            inner = abs(surface(a,side,1)[side%2])
            outer = abs(surface(b,side,1)[side%2])
            for k in range(1,n):
                distance = length*(k/n-.5)
                start = max(inner,abs(distance))
                if outer-start < .1:
                    continue
                t = a+(b-a)*(start-inner)/(outer-inner)
                p, q = surface(t,side,distance/start), surface(b,side,distance/outer)
                barrel(m,p,q)
                if k%2 == 0:
                    m.beam(DRY, (*p[:2],p[2]-17), (*q[:2],q[2]-17), 7, 10)
            # Narrow transverse bays resolve the high curl on short cross
            # roofs. Unlike tread-sized blocks they follow the continuous
            # pitch on both sides of each change of slope.
            # The short 01 now has a steep change in curl over the open
            # frontage. Follow it with the same pitch bays as the court.
            close = m.row.get('typology') in ('CourtyardLU','CornerHillside') or m.stem in (TAILOR,GRAIN,*QUAY_WORKSHOPS,'SM_Kit_D1_01','SM_Kit_D2_01','SM_Kit_D3_01','SM_Kit_D4_01','SM_Kit_D4_13','SM_Kit_D5_01','SM_Kit_D6_01')
            lanes = math.ceil(length/58) if close else 3
            if fitted:
                # Follow the taper at the narrow vent. Keep the pitched
                # boxes under a tile bay even on the flared lower hip.
                lanes = math.ceil(2*outer/62)
            for lane in range(lanes):
                u = (2*lane+1)/lanes-1
                p, q = surface(a, side, u), surface(b, side, u)
                axis = side%2
                reach = abs(surface(b, side, 1)[axis])
                p = list(p)
                p[axis] = q[axis]
                m.beam(None, (*p[:2],p[2]-6), (*q[:2],q[2]-6), 2*reach/lanes+1, 14)
        eave_trim(m, surface, side, n, raised=raised)
        if m.stem.startswith('SM_Kit_D3_'):
            d3_repair_patch(m, surface, side, n, steps, sj.kit_style(m.stem))
    for i in range(16):
        p, q = surface(0, 0, i/8-1), surface(0, 0, (i+1)/8-1)
        m.beam(TILE, (p[0],0,p[2]+4), (q[0],0,q[2]+4), 29, 20, hit=True)
    for sign in (-1,1):
        m.turned(TILE, sign*ridge, 0, peak-24, [(13,0),(14,6),(9,12),(7,19),(2,24)], 12)
        if fitted:
            m.hull(sign*ridge,0,peak-29,20,20,21)
    if m.stem.startswith('SM_Kit_D3_'):
        d3_ridge_accent(m, surface, ridge, peak, sj.kit_style(m.stem))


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


def gable(m, x, y, peak, style, district):
    """Matouqiang firebreaks. Keep every coping inside the shared lot line."""
    span = y+47
    h = x-19
    eave = 754 + (style%3)*14
    lift = (26,41,18,32,16,24)[district-1]
    rise = peak-36-eave
    steps = 9
    for sign in (-1,1):
        with m.at(angle=0 if sign>0 else PI):
            def edge(t,u):
                # The centre of the street eave stands back from the
                # air route. Keep the firebreaks and rear verge intact.
                run = -span*t
                if m.stem in DEEP_BAYS:
                    cut = flight_setback(h*u) if sign>0 else 0
                    run += cut*max(0,3*t-2)
                return h*u,run,eave+rise*(1-t)**1.46+lift*t*abs(u)**6
            for i in range(steps):
                a,b = i/steps,(i+1)/steps
                # Independent solid strips share their boundaries exactly.
                for j in range(12):
                    u,v = j/6-1,(j+1)/6-1
                    top = [edge(t,w) for t,w in ((b,u),(b,v),(a,v),(a,u))]
                    uv = [(x*384/204800,y*420/204800) for x,y,z in top]
                    m.solid(TILE,[(x,y,z-12) for x,y,z in top]+top,
                            charts={0:uv[::-1],1:uv})
                n = round(h/12)
                for k in range(n+1):
                    u = 2*k/n-1
                    p,q = edge(a,u),edge(b,u)
                    is_d3_patch = (
                        m.stem.startswith('SM_Kit_D3_')
                        and sign == (1 if style % 2 else -1)
                        and 2 <= i <= 5
                        and (k >= n - 6 if style == 3 else 2 <= k <= 7)
                    )
                    if is_d3_patch:
                        barrel(m, (p[0], p[1], p[2] + 2.2), (q[0], q[1], q[2] + 2.2), 7.6, uv_shift=(0.875, 0.25))
                    else:
                        barrel(m,p,q)
                    if not k%2:
                        m.beam(WOOD,(*p[:2],p[2]-17),(*q[:2],q[2]-17),9,13)
                p,q = edge(a,0),edge(b,0)
                m.beam(None,(*p[:2],p[2]-6),(*q[:2],q[2]-6),2*h,15)
                for end in (-1,1):
                    if i%3:
                        continue
                    center = end*(x-15)
                    z = peak-15-(i//3)*(31+style)
                    length = span/3
                    v = -span*a-length/2
                    m.box(LIME,center,v,716,23,length,z-716,hit=True)
                    m.box(STONE,center,v,z-16,26,length,8)
                    # The two highest copings meet at the crown. End the
                    # lap at the centreline so their top faces never double.
                    if m.stem=='SM_Kit_D4_16' and i==0:
                        m.box(TILE,center,v-1.75,z-8,30,length+3.5,10)
                    else:
                        m.box(TILE,center,v,z-8,30,length+7,10)
                    m.box(TILE,center,v-length/2,z-8,28,13,21)
                    m.box(WOOD,center,v,737,28,length,15)
                    if m.stem.startswith('SM_Kit_D3_'):
                        # Flush dark timber tie-beam cornice trim under stepped matouqiang coping (0.0 cm proud).
                        m.box(WOOD, center, v, z - 24, 28, length - 4, 7)
                        if i == 3 and sign == 1:
                            # Darker replacement firebreak coping saddle on windward tier (0.0 cm proud).
                            m.box(WOOD, center, v, z + 2, 28, length * 0.42, 3.5)
            eave_trim(m,lambda t,side,u:edge(t,u),0,n)
    m.box(TILE,0,0,peak-44,2*h,34,24,hit=True)
    if m.stem=='SM_Kit_D4_16':
        court_joinery.painter_ridge(m, h, peak, barrel)
    if m.stem.startswith('SM_Kit_D3_'):
        # Stepped ridge saddle caps differentiating SM_Kit_D3_03 vs SM_Kit_D3_04 within catalog peak.
        for frac in ((-0.36, 0.36) if style == 3 else (0.0,)):
            m.box(WOOD, frac * h, 0, peak - 20, 44, 30, 5)
            m.box(TILE, frac * h, 0, peak - 15, 36, 26, 8)


def eave_trim(m, surface, side, n, *, raised=False):
    for i in range(n):
        p, q = surface(1, side, 2*i/n-1), surface(1, side, 2*(i+1)/n-1)
        m.beam(WOOD, (*p[:2],p[2]-15), (*q[:2],q[2]-15), 9, 14)
        if raised:
            # Catch the projecting trim on a second tier. Without a thin
            # lip a foot on its edge could fall through to the lower hip.
            m.beam(None, (*p[:2],p[2]-6), (*q[:2],q[2]-6), 9, 17)
        with m.at(*p, angle=side*PI/2):
            if raised:
                # The exposed corner includes the full 8 cm end cap.
                m.hull(0,0,-8,16 if i==0 else 14,14,14)
            if m.headland:
                # Octagonal drip plate with a raised centre. The back is
                # housed in the fascia, so only the outer fan is exposed.
                rim = [(8*math.cos(j*PI/4),-4,8*math.sin(j*PI/4)) for j in range(8)]
                m.solid(TILE, rim+[(0,-8,0)], [(j,(j+1)%8,8) for j in range(8)])
                m.box(WOOD, 0, -4, -19, 7, 3, 8)
                continue
            m.turned(TILE, 0, 0, 0, [(8,-7),(8,4),(7,6),(4,7),(2,8)], 10, True)
            m.box('end', 0, -4, -19, 7, 3, 8)


def apron(m, half, depth, style, district):
    """A 3.2 m mortise accepts either a working leaf or an open bay."""
    setback = (60, 74, 49, 63, 55, 95, 68, 82, 78, 53)[style]
    with m.at(0, -depth):
        portal(m, ROUGH_HALF, ROUGH_HEAD, 344, True)
        if m.stem in sj.LANTERN_SIDES or m.stem in sj.RIM_STAIRS or m.stem in sj.CARTWAY_CLEATS or m.stem in sj.SHIPYARD_CLEATS:
            # Continue the walk plane across the sleeper to the boards.
            # Neither half of the 36 cm threshold projects above the leaf.
            m.hull(0,0,-5,2*ROUGH_HALF,36,5)
            if m.stem=='SM_Kit_D4_12':
                # Carry the eastern slider pocket to the end of the track.
                m.hull(205,0,-5,108,34,5)
        for sign in (-1,1):
            # Tuck the apron back into the frame of the return window.
            screened = sign>0 and m.stem in ('SM_Kit_D4_13', 'SM_Kit_D4_14')
            inset = 18 if screened else 2 if m.stem=='SM_Kit_D4_16' else 0
            length = half-176-inset-(3 if m.stem in DEEP_TRADES else 0)
            x = sign*(176+length/2)
            recess = setback if sign<0 else setback+8*(style%3)
            if sign<0 and m.stem in ('SM_Kit_D4_06', 'SM_Kit_D4_11', 'SM_Kit_D4_12', 'SM_Kit_D4_15'):
                # Retain the west lattice inside the porch, but make room
                # for a turn onto the newly seated 204 cm flight.
                recess = 29
            with m.at(x, recess):
                serving = sign>0 and style in (1,4,5,6)
                wall(m,length,344,1+(length>215 and style!=4),district+style,
                     air=serving,sill=102 if serving else 72+8*(style%4),
                     housed_bead=district in (5, 6), flush_end=sign if m.stem in WHARF_DEPOTS else 0,
                     fanlight=m.stem in ('SM_Kit_D4_09', TAILOR, 'SM_Kit_D1_14', 'SM_Kit_D1_15', 'SM_Kit_D1_18'))
                if serving:
                    if m.stem=='SM_Kit_D4_14':
                        court_joinery.cooling_tray(m)
                    else:
                        m.box(WOOD,0,-18,94,length-5,49,8,hit=True)
                    for i in range(9):
                        m.box(DRY,0,-12,257+i*3,length-31,4,2.7)
                    with m.at(-length/2+14,-12,254,PI/2):
                        m.turned(DRY,0,0,0,[(7,0),(7,length-28)],12,True)
            # The 100-degree gate arc reaches past X=165 at the deep bays.
            m.box(DRY, sign*175, (recess+8)/2, -13, 10, recess-5, 358, hit=True)
            if m.end_fit:
                from regions.shuangjin.hill_walls import porch_post
                porch_post(m, half, sign, recess)
            else:
                edge = sign*(half-(24 if screened else 11))
                m.box(WOOD, edge, (recess+7)/2, -17, 18, recess+22, 362, hit=True)
            m.box(WOOD,x,(recess-36)/2,321,length,14+recess+36,16)
            # Leave the slide track flush and stop stone at the wood rebate.
            m.box(STONE,x,recess/2,-34,length,recess,34,hit=True)
            m.box(DRY,x,recess+9,-26,length+3,10,42)
            # Behind the 165 cm slider pocket, not across its path.
            m.box(DRY,sign*178,recess/2+7,-28,12,recess-6,44)
            boards(m,x-length/2-max(0,-sign*inset),x+length/2+max(0,sign*inset),recess,depth,0,5)
        spread = min(218,half-77)
        fitted = m.stem in sj.LANTERN_SIDES
        low_shop = (fitted and half<=330) or m.stem in sj.CARTWAY_CLEATS or m.stem in sj.SHIPYARD_CLEATS
        # A short single-storey span stands on the door jamb and
        # the corner column. Double piers carry the higher galleries.
        posts = (-half+20,half-20) if low_shop else (-half+27,-spread,spread,half-27)
        if fitted:
            # Seat independent cleats beneath the beam, clear of
            # the slide track. Signs hang behind the knees, lamps
            # sit forward and wash the outer face of the timber.
            u,sign_y = sj.lantern_mounts(half)
            seat = sj.LANTERN_CLEAT_Z
            # A deep return projects past the shutters of the party
            # houses. Its rear end is tenoned into the gallery beam.
            arm = (u,-44,22,34) if m.stem in DEEP_BAYS else (u,-26,53,16)
            if m.stem=='SM_Kit_D4_16':
                arm = (u, -37, 22, 30)
            for x,y,w,d in ((-u,sign_y,34,12),arm):
                m.box(WOOD,x,y,seat,w,d,7)
                m.box('tenon',x,y-d/2-.5,seat+1,9,1.5,5)
        if m.stem in sj.SHIPYARD_CLEATS:
            from regions.shuangjin.d1.keel_shops import shopfront
            shopfront(m,half,style)
        if m.stem in sj.CARTWAY_CLEATS:
            from regions.shuangjin.d2.cartway_shops import shopfront
            shopfront(m,half)
        for x in posts:
            post(m, x, -32, -4, 339, 11+district*.42)
            bracket(m, x, -32, 333, 1, end_post=m.stem in DEEP_BAYS)
            if low_shop:
                m.beam(WOOD,(x,-31,278),(x,14,323),12,14)
                continue
            arm = 32 if fitted and half<=390 else 48
            for hand in (-1,1):
                if 177 < abs(x+hand*48) < half:
                    m.beam(WOOD,(x,-34,283),(x+hand*arm,-34,326),14,14)
                    m.box('curl',x+hand*(15 if arm==32 else 23),-41,309,23,2,12)
        m.box(WOOD, 0, -34, 326, 2*half, 22, 18, hit=True)
        m.box('key', 0, -46, 329, 2*spread, 3, 9)
        m.box(STONE, 0, -26, -36, 2*half, 52, 27)
        for i in range(-4,5):
            m.box(STONE, i*half/4.5, -35, -9, half/4.5-.5, 34, 9)
        for sign in (-1,1):
            m.box(STONE, sign*(half+ROUGH_HALF)/2, -9, -9, half-ROUGH_HALF, 18, 9)
        m.hull(0, -26, -36, 2*half, 52, 36)


def hill_stair(m, level):
    """Two stacked turns behind the three-storey terrace and headland galleries.

    The square landing takes rise 15. Spending another 19 cm on that rise
    before the landing would take it out of the turn by the front lattice.
    Step 20 is flush just west of the 175 cm opening in the upper partition.
    """
    west, foot, turn, span = sj.HILL_STAIR
    inner = west+span
    edge = inner+5
    exit_x = inner+5*19
    run = turn-foot
    with m.at(west+span/2,foot,0,PI/2):
        flight(m,run,252,span,(),flush=True)
        # Raking guard, with a matching open screen under the stringer.
        # At the through floor this closes the well without blocking the
        # first step or superimposing a second horizontal rail on it.
        side = -span/2-5
        for height, width, depth in ((0,8,12),(94,8,8)):
            m.beam(DRY,(5,side,height+5),(run-5,side,height+247),width,depth)
        m.box(DRY,run/2,side,0,run-10,7,10)
        for i in range(14):
            u = (i+.5)*19
            h = (i+.5)*18
            m.hull(u,side,0,19,8,h+98)
            if i:
                m.box(DRY,u,side,7,4,5,h+87)
            if i%4==2:
                m.box(WOOD,u,side-2,h+63,7,3,15)
                m.box('tenon',u,side-4,h+68,5,2,5)
        m.box(DRY,5,side,0,9,9,108)
        m.box(WOOD,5,side,106,10,10,5)
        m.turned(WOOD,5,side,111,[(4,0),(5,4),(2,8)],8)
        m.box(DRY,run-5,side,0,10,10,344,hit=True)

    # Give the turn its own nosing and a full-width pair of trimmers.
    # Keep their undersides clear of the landing on the storey below.
    mid = west+span/2
    m.box(DRY,mid,turn+9.5,252,span,19,14.5)
    m.box(DRY,mid,turn+8.5,266.5,span+.6,21,3.5)
    m.hull(mid,turn+9.5,252,span,19,18)
    # Lap the board ends under the first return riser so light from
    # the work bay cannot shine through the joint.
    boards(m,west,inner+1,turn+19,turn+span,270,18)
    m.box(WOOD,mid-3,turn+9,234,span+6,16,18,hit=True)
    m.box(WOOD,mid-3,turn+span-3,232,span+6,28,20,hit=True)
    # Tenon the inner end into the through post below the last nosing.
    m.box(WOOD,inner-3,turn,234,6,16,14,hit=True)
    m.box(WOOD,inner-6,turn+span/2,236,12,span-34,16,hit=True)
    if not level:
        # The rear post bears the inside corner beside the workbench.
        # Above, the beam spans the uprights of the rear wall.
        m.box(WOOD,inner-7,turn+span-11,0,13,14,232,hit=True)
        m.box(STONE,inner-7,turn+span-11,0,18,18,12)
        m.box(DRY,inner-7,turn+span-11,12,16,16,6)
        m.box(DRY,inner-7,turn+span-11,220,18,18,12)
    with m.at(inner,turn+span/2,270):
        flight(m,5*19,90,span,(),flush=True)

    # Follow the stair with a housed skirting board. Bridge the small
    # reveals at both walls, leaving the entire tread width inside it.
    cheek = west-5
    rear = turn+span+5
    m.beam(DRY,(cheek,foot+8,11),(cheek,turn+7,262),10.5,39,hit=True)
    m.box(DRY,cheek,turn+span/2,251,11,span,42,hit=True)
    m.box(DRY,mid-5,rear,251,span+10,11,42,hit=True)
    m.beam(DRY,(inner+4,rear,274),(exit_x-6,rear,354),10.5,39,hit=True)

    boards(m,-390,390,-390,foot,360)
    boards(m,inner,390,foot,turn,360)
    boards(m,exit_x,390,turn,390,360)
    # The middle-floor partition guards the short return. Finish the
    # top well only, with a single post at each of its two corners.
    if level:
        rail(m,(west+edge)/2,foot-6,360,edge-west,shared_end=True)
        length = turn-5-(foot-6)
        with m.at(edge,foot-6,360,PI/2):
            rail(m,length/2,0,0,length,shared_end=True)
        rail(m,(edge-110)/2,turn-5,360,-110-edge)



def stair_plan(m, x, y, style, level=0):
    """Stack open stairs along the west spine. The deep party houses climb
    towards their street galleries; wider houses land in the rear office.
    """
    if m.stem in sj.HILL_STAIRS:
        hill_stair(m,level)
        return
    narrow = m.row['typology']=='PartyShophouse'
    # House 3.5 cm of tread in the 20 cm lining here. That leaves
    # 200.5 cm between the finished wall and the inside of the rail.
    deep = m.stem in DEEP_BAYS
    outer = -x+(16.5 if deep else 26)
    inner = outer+204
    # Keep the newel behind the complete inward courtyard-gate arc on the
    # three-storey inn. The rear landing remains at its original station.
    setback = 36 if style==6 else 0
    run = 380 if narrow else 2*y-320-setback
    start = 104 if narrow else -y+(188 if style==9 else 128)+setback
    direction = -1 if narrow else 1
    if m.stem in DEEP_TRADES:
        start = 178  # Full turn at the back, past the lower stair newel.
    end = start+direction*run
    # The recessed street windows are well inside the nominal frontage.
    # Leave a level turn before the first riser, including the inner newel.
    landing = sj.LANTERN_STAIRS.get(m.stem) or sj.RIM_STAIRS.get(m.stem)
    if landing:
        start,end = landing
        run = end-start
    lo,hi = sorted((start,end))
    # On the short loggia return, stop both rails where the two last
    # treads meet the landing. They are level with it or one rise below.
    # Keep the supporting strings and the entire stair at full length.
    turn = 2 if m.stem in sj.SHORT_COURTS else 0
    with m.at(outer+102,start,0,direction*PI/2):
        flight(m,run,360,204,(-direction,),flush=True,return_steps=turn)
        if m.stem in sj.RIM_STAIRS:
            rim_joinery.stair_trim(m,run,360)
        elif m.stem in ("SM_Kit_D3_03", "SM_Kit_D3_04"):
            party_stairs.stair(m, run, 360)
    if style in (7,8,9):
        # The flanking gallery spans the west flight. The other wing stops
        # short in the L plan; the third variant turns up onto a raised loggia.
        back = -y+court_depth(style)
        right = 165 if style==8 else x
        boards(m,inner,-129,-y,back,360)
        boards(m,inner,x,back,y,360)
        if right<x:
            boards(m,right,x,-y,back,360)
    else:
        boards(m,inner,x,-y,y,360)
    boards(m,-x,inner,-y,lo,360)
    boards(m,-x,inner,hi,y,360)
    # On the two-storey hill houses the short return and the long
    # rail share a corner post. Keep its foot behind the first riser.
    common = (not narrow and style != 6 and
              m.stem.startswith(('SM_Kit_D5_', 'SM_Kit_D6_')))
    if deep:
        # Guard the full well and turn back to the wall just before
        # the partition, without entering the sliding screen pocket.
        with m.at(inner+2.75,lo,360,PI/2):
            rail(m,run/2,0,0,run,style,slim=True)
        rail(m,outer+104,hi+5,360,198,style,slim=True)
    else:
        extra = 6 if common else 0
        with m.at(inner+7,lo-extra,360,PI/2):
            length = -lo if narrow else run-turn*run/20+extra
            rail(m,length/2,0,0,length,style)
    # A rail across the foot of a second flight seals the upper floor.
    # Only close the unoccupied end of the final stairwell here.
    through = m.stem in sj.LANTERN_STAIRS and f'Floor_{level+2}' in m.row['sockets']
    if not narrow and not through:
        reach = 211 if common else 204
        rail(m,outer+reach/2,start-6,360,reach,shared_end=common)


def lantern_partition(m, left, right):
    """Deep shop. A housed west-running leaf and an east paper sidelight.

    Dimensions are relative to the offset upper socket. The 175 cm screen
    slides 165 cm into the longer cheek. Its pull stays exposed at the jamb.
    Both faces of the pocket stop clear of the rail above the stairwell.
    """
    jamb = 103.5
    portal(m,87.5,251,273,True,rail_start=-259,rail_end=jamb)
    # Paired timber dadoes and inset lime panels conceal the full leaf.
    # Allow 9 cm either side for 6 cm hardware and world-cm rounding.
    west, span = (left-jamb)/2, -jamb-left
    for side in (-1,1):
        m.box(DRY,west,side*14,0,span,10,87,hit=True)
        m.box(LIME,west,side*13,87,span,8,164,hit=True)
        for i in (-1,0,1):
            u = west+i*(span/2-4)
            m.box(WOOD,u,side*16,0,8,14,251)
            for h in (7,83,239):
                m.box('tenon',u,side*23,h,6,2,6)
        for h,depth,height in ((0,15,10),(77,13,6),(83,16,7),(232,13,4),(242,15,9)):
            m.box(WOOD,west,side*(9+depth/2),h,span,depth,height)
        # Small returned corners at the head of each plaster field.
        for i in (-1,1):
            u = west+i*span/4
            for hand in (-1,1):
                # Bury the feet inside the two end posts and the central
                # mullion, whose centre lies exactly on the bay line.
                tip = u+hand*(span/4-2)
                m.beam(DRY,(tip,side*19,207),(tip-hand*27,side*19,234),4,4)
                m.box(WOOD,tip-hand*9,side*19,224,19,3.5,3)
                m.box(WOOD,tip-hand*18,side*19,225,3,3.5,9)
    m.box(DRY,west,0,251,span,39,22,hit=True)
    # The short return borrows afternoon light from the gallery. Keep the
    # paper in a deep reveal above the same rail as the blind pocket.
    east, width = (right+jamb)/2, right-jamb
    m.box(DRY,east,0,0,width,28,88,hit=True)
    lattice(m,east,88,width,162,2)
    m.box(DRY,east,0,250,width,29,23,hit=True)
    for h,depth,height in ((0,34,10),(77,32,6),(83,39,7),(242,33,10)):
        m.box(WOOD,east,0,h,width,depth,height)
    for u in (jamb+5,right-5):
        m.box(WOOD,u,0,8,10,31,235)

    # Continuous open fretwork over the header. Each clipped lozenge
    # returns to the top and bottom chords. No paper or hidden sill.
    mid = (left+right)/2
    m.box(WOOD,mid,0,273,right-left,33,7,hit=True)
    m.box(DRY,mid,0,328,right-left,30,12,hit=True)
    for start,end in ((left,-jamb),(-jamb,jamb),(jamb,right)):
        n = round((end-start)/51)
        step = (end-start)/n
        for i in range(n):
            u = start+step*(i+.5)
            for hand in (-1,1):
                tip = (u+hand*(step/2-2),0,304)
                for h in (280,328):
                    m.beam(WOOD,(u,0,h),tip,5,3)
            m.box(DRY,u-step/2,0,280,5,7,48)
    m.box(DRY,right-3,0,280,6,7,48)
    m.hull(mid,0,280,right-left,7,48)


def upper_room(m, x):
    """A single sliding screen in its own timber pocket (no lot packers)."""
    socket = m.row['sockets']['UpperDoor_01']
    with m.at(*socket):
        if m.stem in DEEP_BAYS:
            lantern_partition(m,-x+13-socket[0],x-13-socket[0])
            return
        # End the track on the west lining instead of projecting into
        # the stairwell. The moving panel runs into the east pocket.
        left = -x+241 if x>300 else -x+12
        if m.stem in sj.HILL_STAIRS:
            left = -165
            # Close the short rake with the deep reveal of the partition.
            m.box(DRY,-129,16,-16,52,16,360,hit=True)
            m.box(DRY,-160,11.5,-16,10,7,360,hit=True)
        rail_start = left if m.stem in FITTED_GALLERIES or m.stem in sj.HILL_STAIRS else -259
        portal(m,87.5,251,340,True,rail_start=rail_start)
        right = x-13
        for side in (-1,1):
            m.box(DRY,(103+right)/2,side*16,0,right-103,13,251,hit=True)
            m.box(WOOD,(103+right)/2,side*24,84,right-103,6,9)
        m.box(LIME,(103+right)/2,0,251,right-103,24,89,hit=True)
        if left < -104:
            m.box(DRY,(left-103)/2,0,0,-103-left,16,340,hit=True)


def gallery(m, x, y, style, district):
    """A walk-out gallery with tiled apron and flanking shuttered bays."""
    recess = (0,0,12,8,56,81,73,31,29,44)[style]
    if m.stem=='SM_Kit_D4_12':
        recess = 19
    elif m.stem=='SM_Kit_D4_16':
        recess = -7
    elif m.stem in DEEP_TRADES:
        recess = 31
    full = style in (6,9)
    # At the middle gallery the next storey stands on this transom.
    # Stop at its joists, keeping the threshold above clear of end grain.
    height = 344 if m.stem in sj.LANTERN_TOWERS and m.frame[2]==360 else 360
    # Keep the upper walk and its guard behind the flight link. The
    # lower gallery still meets the awnings above the open shopfronts.
    quay = m.stem=='SM_Kit_D1_07' and m.frame[2]==720
    boards(m,-x,x,-y-(37 if quay else 44),-y,0)
    with m.at(0,-y):
        for hand in (-1,1):
            width = x-126
            with m.at(hand*(116+width/2),recess):
                turn = m.stem in sj.HILL_STAIRS and hand < 0 and m.frame[2] == 360
                wall(m,width,height,1+(width>237),district+style,sill=77,shutters=True,
                     shallow_shoe=turn)
            m.box(WOOD,hand*(x-12),recess/2,0,16,recess+16,353,hit=True)
            for u in (hand*119,hand*(x-(29 if m.stem in DEEP_TRADES else 25))):
                post(m,u,-28,0,351,10)
                # House the outside arm under the party-wall coping.
                seat = u-hand*2.5 if m.end_fit and abs(u)>119 else u
                bracket(m,seat,-26,354,1,end_post=m.stem=='SM_Kit_D4_16')
        with m.at(y=recess):
            portal(m,100,287,height)
        if m.stem in ('SM_Kit_D4_12', 'SM_Kit_D4_16'):
            court_joinery.gallery(m, x)
        else:
            rail(m,0,-31 if quay else -38,0,2*x-25,district,WOOD)
        for hand in (-1,1):
            with m.at(hand*(x-12),-14 if quay else -17,0,PI/2):
                rail(m,0,0,0,46 if quay else 54,district,WOOD)
        if quay:
            from regions.shuangjin.d1.wharf_roofs import screens
            screens(m,x)
        m.box(WOOD,0,-25,330,2*x-6,29,22,hit=True)
        if m.stem.startswith('SM_Kit_D3_') and style in (4, 5, 6):
            # Subtle D3 gallery valance pendants differentiating WideMerchant & 3F counting-house fronts.
            pendants = 8 if style == 6 else (6 if style == 5 else 5)
            for p_idx in range(pendants):
                px = (2 * x - 64) * ((p_idx + 0.5) / pendants - 0.5)
                m.box(WOOD, px, -38, 316, 12 if style == 6 else 9, 4, 14)
        skirt(m,x-10,district,full,air=m.stem in ('SM_Kit_D4_05','SM_Kit_D4_06',*sj.LANTERN_TOWERS))


def skirt(m,half,district,full,*,air=False):
    n = round(half/11)
    # Bed the half-rounds below the gallery boards. House the tails
    # of the short rafters above the clear head of the court passage.
    local = m.stem in FITTED_GALLERIES
    root,tail = (-11,-32) if local else (-2,-35)
    for i in range(n):
        x = 2*half*((i+.5)/n-.5)
        rise = (16 if full else 8)*abs(x/half)**5
        lip = -47+flight_setback(x) if air else -47
        if m.stem=='SM_Kit_D1_07' and m.frame[2]==720:
            lip += 2.25*flight_setback(x)
        a,b = (x,2,root+rise),(x,lip,-23+rise)
        m.beam(TILE,a,b,2*half/n+.2,7)
        barrel(m,a,b)
        if m.stem in sj.RIM_STAIRS:
            rim_joinery.drip_tile(m,x,lip,-22+rise)
        else:
            m.turned(TILE,x,lip,-22+rise,[(7,-5),(7,4),(5,7)],10,True)
        if i%2==district%2:
            m.beam(WOOD,(x,0,-17),(x,lip+5,tail+rise),8,11)


def return_canopy(m, h, district, style, depth):
    """Return galleries vary by trade: cargo braces, fret bands and stone cheeks."""
    width = h*(1.28,1.93,1.14,1.55,1.82,1.4,1.91,1.76,1.36,1.81)[style]
    margin = 22 if m.stem in DEEP_TRADES else 12
    pos = (h-width/2-margin)*(-1 if style%2 else 1)
    with m.at(pos, -depth):
        n = round(width/23)
        for i in range(n):
            x = width*((i+.5)/n-.5)
            rise = 13*abs(2*x/width)**5
            m.beam(TILE, (x,4,380), (x,-46,349+rise), width/n+.1, 9)
            if m.stem in sj.RIM_STAIRS:
                rim_joinery.drip_tile(m,x,-46,349+rise)
            else:
                m.turned(TILE,x,-46,349+rise,[(7,-5),(7,4),(6,6)],10,True)
            if i%2:
                m.beam(WOOD,(x,3,370),(x,-43,338+rise),6,9)
        m.box(WOOD, 0, -20, 330, width, 30, 17, hit=True)
        for sign in (-1,1):
            # The windward arm spans 86 cm and needs another 5 cm of seat.
            x = sign*(width/2-(33 if m.stem=='SM_Kit_D4_16' else 27))
            if m.end_fit and district == 6 and abs(pos+x)+43 > h:
                x -= sign*5
            if district in (1,5):
                m.beam(WOOD, (x,0,257), (x,-29,333), 14, 12)
            else:
                bracket(m, x,-18,330,2)
            m.box(('tenon','trellis','lacquer','vine','butterfly','lotus')[district-1],
                  x,-36,330,17,3,16)


def screened_return(m,half,level):
    """Tight east elevation of the three-storey corner house.

    A flush timber guard turns the upper gallery. Set the skirt of tiles
    into its lintel and shorten the drip ends, clear of the neighboring
    roof below the full-depth eave. The west wall has the full return.
    """
    reach = 11 if level==1 else 17
    span = 2*half-25
    rail(m,0,6-reach,0,span,4,WOOD)
    m.box(WOOD,0,-reach/2,-6,2*half-8,reach+1,8)
    bays = round(span/22)
    for j in range(bays):
        x = span*((j+.5)/bays-.5)
        rise = 8*abs(2*x/span)**5
        lip = -reach+4
        a,b = (x,6,-9+rise),(x,lip,-19+rise)
        m.beam(TILE,a,b,span/bays+.1,6)
        barrel(m,a,b,4)
        m.turned(TILE,x,lip,-19+rise,[(5,-3),(5,2),(4,4)],10,True)
        if j%2==0:
            m.box(WOOD,x,-reach/2,-35+rise,9,reach,12)


def facades(m,x,y,level,style,district):
    party = m.row['typology']=='PartyShophouse'
    for side in range(4):
        half,depth = (y,x) if side%2 else (x,y)
        tower = m.stem in sj.LANTERN_TOWERS
        tight = side%2 and m.stem in (sj.LANTERN_SIDES + sj.TIGHT_SIDE_KITS) and not (tower and side==3)
        # Short court 050 backs onto the Martial Hall. Rebate both
        # levels of the rear wall and lower the top girts to take the
        # slate channel without interrupting the upper landing.
        short_court = m.stem in sj.SHORT_COURTS
        tight = tight or (short_court and side==2)
        low_head = short_court and level>0 and side!=0
        with m.at(angle=side*PI/2):
            if side==0 and not level:
                top = 354 if m.stem in FITTED_GALLERIES else 360
                m.tie_beam(-y+12,top-16,2*x,20,16,.9)
            if side and not level and not tight and (side==2 or (not party and district in (1,3,4))):
                return_canopy(m,half,district,style,depth)
            if party and side%2:
                if m.end_fit:
                    # Both storeys share one interlocking outer frame.
                    # Retain the inner wall and sill collision envelopes.
                    m.hull(0, -depth+9, -12, 2*half, 18, 377)
                    m.hull(0, -depth+10, -26, 2*half, 20, 69)
                    continue
                if m.stem in WHARF_DEPOTS:
                    from regions.shuangjin.d1.wharf_gables import party_wall
                    party_wall(m, half, depth, level, side)
                    continue
                if m.stem==SAIL_LOFT:
                    from regions.shuangjin.d1.keel_shops import loft_wall
                    loft_wall(m,half,depth,level,side)
                    continue
                if m.stem==CERAMICS:
                    from regions.shuangjin.d2.cartway_shops import fire_wall
                    fire_wall(m,half,depth,level)
                    continue
                if m.stem=='SM_Kit_D4_16':
                    with m.at(y=-depth):
                        court_joinery.party_wall(m, half, level)
                    continue
                if m.stem.startswith('SM_Kit_D3_'):
                    d3_party_side(m, half, depth, level, style)
                    continue
                # No windows, rafters or proud courses into the neighbouring lot.
                m.box(LIME,0,-depth+9,-12,2*half,18,377,hit=True)
                m.box(STONE,0,-depth+10,-26,2*half,20,69,hit=True)
                m.box(WOOD,0,-depth+10,334,2*half,20,26)
                continue
            if level and style in (7,9) and side==1:
                half -= court_depth(style)/2
                shift = court_depth(style)/2
            else:
                shift = 0
            if side:
                bays = max(2,round(half/(78+5*((district+style+side)%5))))
                # Set the ropemaker's windows behind the quay-side curb.
                # This keeps the projecting cheeks clear of the established
                # view down the passage toward the house at 032.
                rebate = 20 if side == 1 and m.stem == 'SM_Kit_D1_14' else 0
                with m.at(shift,-depth+10+rebate):
                    if side==1 and m.stem in ('SM_Kit_D4_13', 'SM_Kit_D4_14'):
                        court_joinery.street_wall(m, half*2-18)
                    else:
                        wall(m,half*2-18,342 if low_head else 360,bays,district+level+style+side,side==2,
                             shutters=not tight,party_return=tight,
                             shallow_shoe=m.stem in sj.HILL_STAIRS and (side==3 or (side==2 and level>0)),
                             court_back=not level and side==2 and m.stem in sj.COURT_STYLES,
                             fanlight=(not level and m.stem in ('SM_Kit_D4_09', TAILOR,
                                          'SM_Kit_D1_14', 'SM_Kit_D1_15', 'SM_Kit_D1_18')) or
                                      (m.stem in sj.RIM_STAIRS and side==3) or
                                      (m.stem=='SM_Kit_D3_12' and not level and side==1))
                if level and tower and side==1:
                    with m.at(y=-depth):
                        screened_return(m,half,level)
                if level and style==6 and side%2 and not tight and m.stem not in sj.RIM_STAIRS:
                    with m.at(y=-depth):
                        boards(m,-half,half,-44,0,0)
                        rail(m,0,-36,0,2*half-23,district,WOOD)
                        skirt(m,half-11,district,True)
                elif level and style==6 and side%2 and tight and m.stem in sj.TIGHT_SIDE_KITS:
                    # Flush side stringcourse & drip trim capped strictly <= 8 cm on tight side elevations
                    # (never screened_return() whose 11/17 cm reach collides close pairs, DEC-136/DEC-141).
                    with m.at(y=-depth):
                        m.box(WOOD,0,-3.5,-14,2*half-16,7.0,14)
                        m.box(TILE,0,-3.8,-4,2*half-12,7.6,5)
                        m.box(WOOD,0,-2.5,6,2*half-24,5.0,8)
            elif level and style>=7:
                continue
            with m.at(shift,-depth+12):
                # The front header carries the walk-out gallery. Its
                # cross arm and cap must finish below the upper boards.
                floor_above = f'Floor_{level+1}' in m.row['sockets']
                below = not side and floor_above and m.stem in FITTED_GALLERIES
                seat = 351 if below else 368
                if low_head:
                    seat = 340
                    m.box(WOOD,0,0,320,half*2,22,22,hit=True)
                elif below:
                    m.box(WOOD,0,0,332,half*2,22,20,hit=True)
                    m.box(WOOD,0,0,350,half*2,19,6)
                else:
                    m.tie_beam(0,342,half*2,22,28,.45)
                    m.box(WOOD,0,0,368,half*2,19,20)
                projecting = not low_head and (not tight or (tower and level==2))
                tiers = 1+int(projecting and district in (3,4,6))
                # The rear cross arms on the deep shop used to come up
                # through the upstairs boards. House them in the wall.
                inner_limit = 13 if side==3 and m.stem in sj.LANTERN_STAIRS else None
                if m.stem in sj.RIM_STAIRS and side:
                    inner_limit = 11
                if side==2 and not level and m.stem in DEEP_BAYS:
                    inner_limit = 10
                if district in (5, 6) and floor_above:
                    # The girt is centred 12 cm inside the wall. Stop each
                    # arm 2 cm behind the lining, including the longer tier
                    # at the headland. Keep the outside bearing unchanged.
                    inner_limit = 10
                for i in (-1,0,1):
                    u = i*(half-49)
                    bracket(m,u,0,seat,tiers,inner_limit=inner_limit)
                    motif = ('end','scarf','key','lacquer','pine','curl')[district-1]
                    m.box(motif,u,-13,323 if low_head else 335 if below else 345,26,4,15)


def court_depth(style):
    return {7:296,8:342,9:238}[style]


def window_loggia(m,x,y):
    """Approach from the open hall, not through a writing table.

    Keep 204 cm clear along the reveal, clear of both gate leaves. Two
    9 cm rises keep the full platform under the gallery head. Rebate the
    slate bed under the dressed edge and stagger the landing joints.
    """
    center = -y+173
    left,edge = x-192,x-45
    for a,b,h in ((left,left+40,9),(left+40,edge,18)):
        mid = (a+b)/2
        m.hull(mid,center,0,b-a,204,h)
        m.box(STONE,mid,center,0,b-a,204,h-1.5)
        n = 1 if h==9 else 3
        width = (b-a)/n
        for j in range(n):
            u = a+(j+.5)*width
            cut = center+(17 if (j+n)%2 else -17)
            for l,r in ((center-102,cut),(cut,center+102)):
                v = (l+r)/2
                bottom = corners(u,v,h-1.5,width,r-l,1.5)[:4]
                top = corners(u,v,h-1.5,width-1.8,r-l-1.8,1.5)[4:]
                m.solid(STONE,bottom+top)
    # Close the channel against the post and window with a low timber sill.
    m.box(STONE,edge+12,center-26,0,24,148,21,hit=True)
    m.box(DRY,edge+12,center-26,21,24,150,5)


def back_gutter(m,x,y,depth,peak):
    """Short court with a recessed tiled hip under the adjoining high roof.

    A stepped tie beam carries the rear plate. Split the slate trough
    at mid-span and fall to the two open ends, clear of the entrance.
    The usable passage beneath remains over 3.2 m high.
    """
    # Finish the hip 60 cm inside the rear wall. The front stays
    # fixed above the rail even where the west wing turns the corner.
    step = 107
    with m.at(0,depth/2):
        m.box(DRY,0,0,697,2*x,2*y-depth,7,hit=True)
        m.box(WOOD,0,-47,703,2*x,2*y-depth-94,36,hit=True)
        with m.at(y=-step/2):
            roof(m,x,y-depth/2+47-step/2,751,peak,.42,44)
    for sign in (-1,1):
        count = 8
        for j in range(count):
            a,b = x*j/count,x*(j+1)/count
            z = 709-j*.56
            m.box(STONE,sign*(a+b)/2,y-49,702,b-a-.18,90,z-702)
        m.beam(TILE,(0,y-7,711),(sign*x,y-7,707),9,8)
        m.beam(TILE,(0,y-93,711),(sign*x,y-93,707),10,8)


def court_gate_roof(m, x, y, style, district):
    """Carry the short entrance hip between the upper rooms."""
    if district not in (5, 6):
        with m.at(0,-y+32):
            roof(m,194,79,358,467,.26,27)
        return

    # The west wing returns at -129. The U plan has a second wall at
    # +165. Bed the verge into those walls without piercing the skirting,
    # leaving the eave at its full depth over the street and the door.
    left = -129 + 3
    # Without a second wing the same low eave also shields the
    # recessed window. Keep the hip short and its tip in the lot.
    paired = style == 8
    right = 165 - 3 if paired else x-10
    half = (right-left)/2
    with m.at((right+left)/2, -y):
        with m.at(y=32):
            roof(m,half,79,358,467,.26 if paired else 45/half,25+2*(style-7))
        # Stepped cantilevers pick up the court-side drip beam.
        arms = (-half+47, half-47) if paired else (-half+47, 0, half-47)
        for u in arms:
            m.box(WOOD,u,53,327,13,90,12)
            m.box(WOOD,u,61,338,15,104,9)
            m.box(WOOD,u,90,346,23,23,10)
            m.box('tenon',u,99,329,9,3,8)
        m.box(WOOD,0,99,345,2*half-32,13,10)


def court(m,x,y,style,district,peak):
    """Turn a tiled rear bar onto a second ridge, or two for the inner U."""
    depth = court_depth(style)
    back = -y+depth
    if m.stem in sj.SHORT_COURTS:
        back_gutter(m,x,y,depth,peak)
        if m.stem=='SM_Kit_D4_15':
            court_joinery.tea_outlet(m, x, y)
    else:
        with m.at(0,depth/2):
            m.box(DRY,0,0,710,2*x,2*y-depth,29,hit=True)
            roof(m,x if m.stem in (sj.LANTERN_SIDES + sj.TIGHT_SIDE_KITS) else x+47,y-depth/2+47,751,peak,.42,36+district*2)
    wings = [(-x,-129)]
    if style==8:
        wings.append((165,x))
    for a,b in wings:
        mid = (a+b)/2
        with m.at(mid,-y+11,360):
            wall(m,b-a,360,2,district,shutters=True)
        with m.at(mid,-y+depth/2):
            m.box(DRY,0,0,710,b-a,depth,30,hit=True)
            # Keep the full lip into the court. On the party line, move
            # the ridge half the lost projection towards the open side.
            inset = 23.5 if m.stem in (sj.LANTERN_SIDES + sj.TIGHT_SIDE_KITS) else 0
            with m.at(x=inset if mid<0 else -inset,angle=PI/2):
                roof(m,depth/2+47,(b-a)/2+47-inset,745,peak-42,.29,28)
        edge = b if mid<0 else a
        with m.at(edge,-y+depth/2,360,PI/2 if mid<0 else -PI/2):
            wall(m,depth,360,2,district,True,stair_wall=m.stem in sj.SHORT_COURTS)
        with m.at(mid,-y,360):
            skirt(m,(b-a)/2-12,district,False)
    right = 165 if style==8 else x
    half = (right+129)/2
    mid = right-half
    with m.at(mid,back,360):
        if m.stem in ('SM_Kit_D4_11', 'SM_Kit_D4_15'):
            court_joinery.veranda(m, half)
        else:
            rail(m,0,5,0,2*half-8,district,WOOD)
        m.box(WOOD,0,3,-19,2*half+6,33,17,hit=True)
        # Place the west pier against the end of the court bar. At
        # the short loggia, fit a slimmer base between stair and aisle.
        west = -half+16
        radius = 13
        if m.stem in sj.LANTERN_STAIRS:
            west = -half+(13 if style==9 else 1)
            radius = 10 if style==9 else 13
        for u in (west,half-16):
            post(m,u,9,-360,341,radius if u<0 else 13)
            # Short terminal arms at the open end of the Lantern Street
            # gallery. Keep the low head clear of the foot of the stair.
            end_post = m.stem in (sj.LANTERN_SIDES + sj.TIGHT_SIDE_KITS) and right==x and u>0
            limited = m.stem in sj.SHORT_COURTS or end_post
            bracket(m,u,9,-25,1 if limited else 2,end_post=limited)
            post(m,u,9,0,355)
            bracket(m,u,9,359,1 if end_post else 2,end_post=end_post)
        m.box(WOOD,0,7,334,2*half,31,34,hit=True)
        if style!=9:
            skirt(m,half-9,district,False)
    court_gate_roof(m,x,y,style,district)
    if style==9:
        if m.stem in sj.SHORT_COURTS:
            window_loggia(m,x,y)
            return
        # Raised stone east loggia with a three-step approach from the hall.
        for i in range(3):
            m.box(STONE,x-140,-y+192+i*29,0,204,29,54-18*i,hit=True)
        m.box(STONE,x-118,-y+140,0,160,76,54,hit=True)


def workshop_stone(m, left, right, wharf, index):
    """A dressed stretcher with eased arrises and a sloping water table."""
    # Sample the field of one ashlar per block at the kit's normal density.
    # The physical joints must not cut across mortar in the wrap.
    centers = ((1143,672), (1498,368), (356,357), (1640,1852),
               (997,1851), (432,677), (340,1851), (891,368))
    u,v = centers[index%len(centers)]
    nose = (2.2 if wharf else 1.25)+.12*(index%4)
    # The thicker quay stone has a low scotia below the drip. The market
    # shop uses a finer, uninterrupted face with a narrow projecting cap.
    profile = [(-17,.55,0),(-16,0,0)]
    if wharf:
        profile.extend([(11,0,0),(12,0,-.68),(13.4,0,-.68)])
    profile.extend([(15,0,.42),(18,0,.42),(21.1,.55,-1.28)])
    points = []
    for z,inset,projection in profile:
        a,b = left+inset,right-inset
        front,back = -nose-projection,14-inset
        bevel = .76+.09*(index%3)
        points.extend((x,y,z) for x,y in (
            (a+bevel,front), (b-bevel,front), (b,front+bevel), (b,back-bevel),
            (b-bevel,back), (a+bevel,back), (a,back-bevel), (a,front+bevel)))
    faces = [tuple(reversed(range(8))), tuple(range(len(points)-8,len(points)))]
    for k in range(0,len(points)-8,8):
        for i in range(8):
            a,b = k+i,k+(i+1)%8
            faces.append((a,b,b+8,a+8))
    # Carry a single piece of stone up the face, through the hollow and
    # over the drip. Unroll the actual slope to preserve texel density.
    run = [0.]
    for (z,_,y0),(z1,_,y1) in zip(profile,profile[1:]):
        run.append(run[-1]+math.hypot(z1-z,y1-y0))
    scale = m.density/(100*2048)
    charts = {}
    for i,face in enumerate(faces):
        if i >= 2 and (i-2)%8 == 0:
            charts[i] = [(u/2048+(points[j][0]-(left+right)/2)*scale,
                          1-v/2048+(run[j//8]-run[-1]/2)*scale) for j in face]
            continue
        uv = chart(STONE,[points[j] for j in face],m.density)
        du,dv = ((min(axis)+max(axis))/2 for axis in zip(*uv))
        charts[i] = [(s-du+u/2048,t-dv+1-v/2048) for s,t in uv]
    m.solid(STONE,points,faces,charts=charts)


def workshop_plinth(m, x, y, district, style):
    """Keep the pan behind the wall sole and turn the stone at both rear corners."""
    for side in (-1,1):
        m.box(STONE,side*(x-12),0,-42,19,2*y-3,54)
    m.box(STONE,0,y-12,-42,2*x-4,19,54)
    for side in (1,2,3):
        # The rear blocks span the full width. End each flank at the back
        # of those blocks and keep the front apron and door pocket clear.
        if side == 2:
            a,b,depth = -x-1.8,x+1.8,y
        elif side == 1:
            a,b,depth = -y+.5,y-14,x
        else:
            a,b,depth = -y+14,y-.5,x
        count = math.ceil((b-a)/(83 if district==1 else 76))
        seed = 3*side+district+5*style
        joints = [a]+[a+(b-a)*i/count+((i*7+seed)%11-5)
                      for i in range(1,count)]+[b]
        with m.at(angle=side*PI/2):
            with m.at(y=-depth):
                for i,(left,right) in enumerate(zip(joints,joints[1:])):
                    workshop_stone(m,left+.22,right-.22,district==1,seed+i*3)


def shell(m, layout):
    district, style = int(m.stem[8]), sj.kit_style(m.stem)
    # Reuse the bay proportions independently of the numbered designs.
    style = {
        CERAMICS:3, TAILOR:0, GRAIN:1, SAIL_LOFT:3,
        'SM_Kit_D1_14':2, 'SM_Kit_D1_15':4, 'SM_Kit_D1_17':0, 'SM_Kit_D1_18':1,
    }.get(m.stem,style)
    row = m.row
    x = row['boundsCm'][3] - sj.kit_side_reach(m.stem,row['typology'])
    y = -row['sockets']['Door_01'][1]
    peak = row['boundsCm'][5]
    if m.stem in sj.CREST_HOUSES:
        from regions.shuangjin.d6.crest_houses import house
        house(m, x, y, peak)
        return
    floors = sum(k.startswith('Floor_') for k in row['sockets'])
    top = floors*360
    hillside = district in (5, 6)
    if hillside:
        from regions.shuangjin import hill_walls
        if row['typology'] == 'PartyShophouse':
            m.end_fit = hill_walls.seat_ends(x, y)
    apron(m,x,y,style,district)
    if m.stem in sj.RIM_STAIRS:
        lot = next(row for row in layout['Lots'] if row['design']==m.stem)
        rim_joinery.front(m,x,y,sj.RIM_FITTINGS[lot['id']])
    width = 2*x-(8 if m.stem in DEEP_TRADES else 0)
    m.box(STONE,0,0,-105,width,2*y,100,hit=True)
    # Continuous sill pan behind the board joints, including the narrow
    # strip at y=-depth+18 between the threshold and the first full board.
    # The seated cartway pads rise to 1.94 cm below finished floor.
    # Back the 2.2 mm board gaps with a 1 cm reveal above the earth.
    backing = 26 if m.stem in sj.CARTWAY_CLEATS or m.stem in sj.SHIPYARD_CLEATS else 25
    # The pan bears under the wall beyond the housed board ends.
    m.solid(DRY, corners(0,0,-27,2*x-9,2*y-9,backing))
    if hillside:
        hill_walls.course_bed(m, x, y)
    elif m.stem in LOW_WORKSHOPS:
        workshop_plinth(m,x,y,district,style)
    elif m.stem in DEEP_TRADES:
        m.box(STONE,0,y-12,-42,2*x-16,20,54)
    else:
        for side in (-1,1):
            m.box(STONE,side*(x-12),0,-42,23,2*y-2,54)
        m.box(STONE,0,y-12,-42,2*x-2,23,54)
    boards(m,-x,x,0,y,0,5)
    boards(m,-176,176,-y+18,0,0,5)
    if m.stem in sj.SHIPYARD_CLEATS:
        from regions.shuangjin.d1.keel_shops import deck_mat
        deck_mat(m)
    if m.stem in (CERAMICS,GRAIN):
        from regions.shuangjin.d2.cartway_shops import rush_floor
        rush_floor(m)
    for sign in (-1,1):
        m.box(DRY,sign*(ROUGH_HALF+8),-y+9,-5,16,18,5)
    for level in range(floors):
        with m.at(z=level*360):
            if level < floors-1:
                stair_plan(m,x,y,style,level)
            if level and style<7:
                gallery(m,x,y,style,district)
            facades(m,x,y,level,style,district)
    m.end_fit = None
    if 'UpperDoor_01' in row['sockets']:
        upper_room(m,x)
    if style>=7:
        court(m,x,y,style,district,peak)
        return
    m.box(DRY,0,0,top-10,2*x,2*y,30,hit=True)
    for i in range(-2,3):
        m.box(DRY,x*i/2.65,0,top-23,15,2*y,13)
    if m.stem in sj.WHARF_RIDGES:
        from regions.shuangjin.d1 import wharf_roofs
        wharf_roofs.build(m,x,y,peak)
        return
    if row['typology']=='PartyShophouse':
        if hillside:
            hill_walls.returns(m, x, y, style, district)
        gable(m,x,y,peak,style,district)
    else:
        if m.stem=='SM_Kit_D4_14':
            court_joinery.steam_hood(m)
        hip = {
            TAILOR:.36, GRAIN:.72, 'SM_Kit_D1_14':.44, 'SM_Kit_D1_15':.24,
            'SM_Kit_D1_17':.7, 'SM_Kit_D1_18':.37,
        }.get(m.stem,sj.KIT_HIPS[style])
        reach = sj.kit_side_reach(m.stem,row['typology'])
        roof(m,x+reach-8,y+47,top+28,peak,hip,35+district*3+style*2)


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
    scene.render.threads = 2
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
        if mat.name.startswith('StoneWrap') and m.row['category']=='HarborShrine':
            path = 'Architecture/T_Arch_PaleShrineStone'
        mat.use_nodes = True
        tree = mat.node_tree
        tex = tree.nodes.get('Image Texture') or tree.nodes.new('ShaderNodeTexImage')
        tex.image = bpy.data.images.load(str(SOURCE / (path+'_D.png')), check_existing=True)
        tex.image.alpha_mode = 'CHANNEL_PACKED'
        if not tex.image.size[0]:
            raise ValueError(f'Unhydrated {path}')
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
        if i==0 and not poses and not m.dry and m.row['artId']!='ART-024':
            light.location = Vector(target)+Vector((60,78,58))
        scene.render.filepath = str(PREVIEW / 'tiles' / f'{prefix or m.stem}-{i}.png')
        bpy.ops.render.render(write_still=True)


def views(m):
    x0, y0, _, x1, y1, top = m.row['boundsCm']
    x, y, z = (x0+x1)/2, (y0+y1)/2, top*.48
    scale = max(m.row['spanCm'])
    door = m.row['artId']=='ART-024'
    eye, focus = (x+110,y0-490,175), (x,y0,190)
    if m.row['artId']=='ART-022' and top>600:
        eye, focus = (x+174,y0-595,175), (x,y0,top*.39)
    inside = ((-52,y0+121,175),(70,y1*.56,228),16)
    if m.row.get('typology')=='PartyShophouse':
        inside = ((105,y1-104,172),(-164,0,210),16)
    if m.stem.startswith('SM_Storefront'):
        eye, focus = (x,y0-480,175), (x,y,z)
        inside = ((x1-155,230,172),(x1-40,0,260),25)
    elif door:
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
        draw.text((14,536), stem+'   /   street + ascent   /   SJ022', fill='#282119', font_size=26)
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
    lot = max((r for r in layout['Lots'] if r['design']==m.stem),key=lambda r:bool(r['storefrontFrame']))
    if lot['storefrontFrame']:
        panel = Joinery(catalog[lot['storefrontFrame']])
        with panel.at(*m.row['sockets']['Storefront']):
            leaf(panel,layout)
        panel.bake()
        return
    door = next(r for r in layout['Doors'] if r['buildingId']==lot['id'] and r['from'].startswith('PUB_'))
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
        if (m.stem in sj.SHRINE_HEADLAND_SIDES or m.stem in sj.D4_SIDE_EXTRA
                or m.stem.startswith('SM_Kit_D3_')) and len(m.faces) > 65000:
            raise ValueError(f'{m.stem}: exceeds 65k triangle budget')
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
