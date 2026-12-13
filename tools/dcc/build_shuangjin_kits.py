"""ART-022 • Shuangjin timber frames and shared fabrication tools (metres).

Run each build_shuangjin_{kits,landmarks,interiors}.py with Blender 5.2
-b --factory-startup --python-exit-code 1 -P SCRIPT -- [--preview] [--only SUBSTRING].
Then run this script with project Python --sheets to assemble the Cycles tiles.

Assembly convention: world-aligned footprints, NOT building facing yaw. Use
kit_stem() rather than the manifest's logical Ext/Int aliases. Door records
specify sill centres and outward normals; leaf actors run along local X.
Use door_mount() to place the hinge (or centred slider) on that line.
"""
import argparse
import json
import math
import sys
from contextlib import contextmanager
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
ROOT = HERE.parents[1]
OUT = ROOT / 'Staging/Meshes/Shuangjin'
PREVIEW = ROOT / 'Saved/Previews/DCC'
SOURCE = ROOT / 'ArtSource/Concepts_2D/Shuangjin'
PI = math.pi
FLOOR = .012  # thin finished surface above the landscape / door sill
WOOD = 'Arch_TimberWeathered'
LACQUER = 'Arch_TimberLacquered'
TILE = 'Arch_RoofClayTile'
PALE = 'Arch_PaleShrineStone'
STONE = 'Arch_StoneAshlar'
LIME = 'Arch_PlasterLimewash'
DRY = WOOD + '_Interior'
PAPER = 'Arch_LatticeScreen'
TRIM = 'Arch_SongJoineryTrim'
FABRIC = 'Interior_TextilesCeramics'
RELIEF = 'Landmark_CarvedRelief'
HERO = 'Landmark_CenterpieceProps'
# Designer atlas, expressed in bottom-origin Blender coordinates, before gutters.
REGIONS = {
    'paper': (PAPER, 0, 0, 1, 1), 'ink': (FABRIC, 0, .5, 1, 1),
    'linen': (FABRIC, 0, 0, .25, .5), 'blue': (FABRIC, .25, 0, .5, .5),
    'celadon': (FABRIC, .5, .25, .75, .5), 'clay': (FABRIC, .75, .25, 1, .5),
    'brass': (FABRIC, .5, 0, .75, .25), 'iron': (FABRIC, .75, 0, 1, .25),
    'brocade': (HERO, 0, .5, .5, 1), 'dais': (HERO, .5, .5, 1, 1),
    'ledger': (HERO, 0, 0, .5, .5), 'bronze': (HERO, .5, 0, 1, .5),
    **{name: (RELIEF, 0, i/4, 1, (i+1)/4) for i, name in enumerate(('pine', 'junk', 'tide', 'key'))},
}
BANDS = {'honey': .875, 'smoked': .625, 'red': .375, 'fitting': .125}


def manifest():
    def load(name):
        return json.loads((ROOT / f'Content/Data/Shuangjin{name}.json').read_text(encoding='utf-8'))
    city, doors = load('Buildings'), load('Doors')
    return city['buildings'], doors['doors'], doors['variants']


def kit_stem(row):
    district = row['kit']
    variant = 2 if district == 'Kit_D2' and int(row['id'][-2:]) % 2 == 0 else 1
    kind = {'Kit_D1': 'WharfHouse', 'Kit_D2': 'CanalShophouse', 'Kit_D3': 'CivicHallWing',
            'Kit_D4': 'TeahouseRow', 'Kit_D5': 'CourtyardResidence', 'Kit_D6': 'ShrineColonnade'}[district]
    return f'SM_{district}_{kind}_{variant:02}'


def door_mount(door, variants):
    """Return UE actor origin (cm), yaw. Preserve positive scale on both leaves."""
    yaw = door['yawDeg'] + 90
    t = math.radians(yaw)
    x, y, z = door['locationCm']
    half = 0 if door['variant'] == 'SlidingLattice' else variants[door['variant']]['clearWidthCm']/2
    return (x-half*math.cos(t), y-half*math.sin(t), z), yaw


def door_packers(row, door, rows, doors, variants):
    """Per-instance timber return schedule for ARCH-007, in world cm.

    A shared frame cannot bake the narrow leaf's returns into the gate opening.
    Each result is (centre, full XYZ dimensions, material). The header clears
    the taller of the two adjacent jambs, leaving the sliding path in the wall.
    """
    if row['kind'] != 'Modular':
        return
    group = [r for r in rows if r['kind']=='Modular' and kit_stem(r)==kit_stem(row)]
    side = {180:-1,90:0}[door['yawDeg']]
    width,height,_ = plan(group,doors,variants)[2][side]
    w,h = (variants[door['variant']][key] for key in ('clearWidthCm','clearHeightCm'))
    x,y,z = door['locationCm']
    mat = 'MI_'+(WOOD if side else DRY)
    gap = (width*100-w)/2
    if gap > .001:
        for sign in (-1,1):
            offset = sign*(w+gap)/2
            if side:
                yield (x,y+offset,z+h/2),(24,gap,h),mat
            else:
                yield (x+offset,y,z+h/2),(gap,24,h),mat
    extra = height*100-h
    if extra > .001:
        dims = (24,width*100,extra) if side else (width*100,24,extra)
        yield (x,y,z+h+extra/2),dims,mat


def plan(rows, doors, variants):
    """Group identical sockets, retaining the largest required rough opening.

    The shared D1 frame must accept both gate and single leaf. Narrower sets
    require jamb/head infill at assembly; never scale a door or shrink its sweep.
    """
    sockets = {}
    for row in rows:
        x, y, z = row['centerCm']
        box = row['shelterBox']
        half = ((box['maxXCm']-x)/100, (box['maxYCm']-y)/100)
        for d in doors:
            if d['buildingId'] != row['id']:
                continue
            (a, b, c), yaw = door_mount(d, variants)
            v = variants[d['variant']]
            w, h = v['clearWidthCm']/100, v['clearHeightCm']/100
            t = math.radians(yaw)
            offset = 0 if v['slideDistanceCm'] else w/2
            u, vpos = (a-x)/100+offset*math.cos(t), (b-y)/100+offset*math.sin(t)
            side = {180: -1, 0: 1, 90: 0}[d['yawDeg']]
            if math.dist((u, vpos, (c-z)/100), (side*half[0], 0, FLOOR)) > .02:
                raise ValueError(f"Unaligned socket: {d['doorId']}")
            pw, ph, slide = sockets.get(side, (0, 0, False))
            sockets[side] = max(pw, w), max(ph, h), slide or d['variant'] == 'SlidingLattice'
    return *half, sockets


# Closed box order: lower winding CCW as seen from above, then upper ring.
CUBE = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]


def corners(x, y, z, dx, dy, dz):
    if min(dx, dy, dz) <= 0:
        raise ValueError((dx, dy, dz))
    return [(x+i*dx/2, y+j*dy/2, z+k*dz) for k in (0, 1) for i, j in ((-1,-1),(1,-1),(1,1),(-1,1))]


def surface_uv(mat, xyz, mapped):
    """True-scale tangent frame for each plane. Atlas art keeps its own chart."""
    from mathutils import Vector
    if mat in REGIONS:
        slot, u, v, r, s = REGIONS[mat]
        if mapped is None:
            mapped = [(0,0), (1,0), (1,1), (0,1)][:len(xyz)]
        return slot, [(u+.01+a*(r-u-.02), v+.01+b*(s-v-.02)) for a, b in mapped]
    p, q, *_, end = map(Vector, xyz)
    n = (q-p).cross(end-p).normalized()
    if abs(n.z) > .999:
        a = Vector((1, 0, 0))
    else:
        a = Vector((-n.y, n.x, 0)).normalized()
    b = n.cross(a)
    if mat in BANDS:
        # One running metre uses 512 px. Long axis follows X on the trim.
        a = max((q-p, end-p), key=lambda vec: vec.length).normalized()
        b = n.cross(a)
        mid = sum((Vector(pt) for pt in xyz), Vector()) / len(xyz)
        fraction = min(.25, .114/max(.001, max(abs(b.dot(Vector(pt)-mid)) for pt in xyz)))
        return TRIM, [(a.dot(pt)*.25, BANDS[mat]+b.dot(Vector(pt)-mid)*fraction) for pt in xyz]
    if mat == TILE and abs(n.z) > .55:
        a = Vector((0,1,0)).cross(n).normalized()
        a, b = n.cross(a), -a
    elif 'Timber' in mat or 'Wood' in mat:
        if abs(a.dot(q-p)) > abs(b.dot(end-p)):
            a, b = -b, a
    density = .20 if mat == TILE else .25
    return mat, [(a.dot(pt)*density, b.dot(pt)*density) for pt in xyz]


class Joinery:
    """Accumulate one render node and individually named solid UBX primitives."""
    def __init__(self, stem):
        self.stem = stem
        self.points, self.faces, self.uv, self.indices = [], [], [], []
        self.slots, self.hulls = [], []
        self.matrix = (0, 0, 0, 1, 0)
        self.cut = []
        self.inside = True

    @contextmanager
    def at(self, x=0, y=0, z=0, angle=0):
        old = self.matrix
        a, b = old[3:]
        c, s = math.cos(angle), math.sin(angle)
        self.matrix = (*self.world((x, y, z)), a*c-b*s, a*s+b*c)
        try:
            yield
        finally:
            self.matrix = old

    def world(self, p):
        x, y, z, c, s = self.matrix
        return (x+c*p[0]-s*p[1], y+s*p[0]+c*p[1], z+p[2])

    def solid(self, mat, points, faces, charts=None):
        start = len(self.points)
        self.points.extend(map(self.world, points))
        for i, face in enumerate(faces):
            slot, uv = surface_uv(mat, [points[j] for j in face], charts.get(i) if charts else None)
            if slot not in self.slots:
                self.slots.append(slot)
            for k in range(1, len(face)-1):
                self.faces.append((start+face[0], start+face[k], start+face[k+1]))
                self.indices.append(self.slots.index(slot))
                self.uv.extend((uv[0], uv[k], uv[k+1]))
                self.cut.append(self.inside)

    def hull(self, *dims):
        self.hulls.append(list(map(self.world, corners(*dims))))

    def box(self, mat, *dims, hit=False, charts=None):
        self.solid(mat, corners(*dims), CUBE, charts)
        if hit:
            self.hull(*dims)

    @staticmethod
    def beam_points(start, end, w, h):
        """Rectangular rafter or oriented collision proxy in the local frame."""
        from mathutils import Vector
        p, q = Vector(start), Vector(end)
        tangent = (q-p).normalized()
        side = Vector((0,0,1)).cross(tangent).normalized()
        if side.length < .1:
            side = Vector((0,1,0))
        up = tangent.cross(side)
        return [tuple(v+side*(w*i/2)+up*(h*k/2)) for k in (-1,1) for v,i in ((p,-1),(q,-1),(q,1),(p,1))]

    def beam(self, mat, start, end, w, h, hit=False):
        pts = self.beam_points(start,end,w,h)
        self.solid(mat, pts, CUBE)
        if hit:
            self.hulls.append(list(map(self.world, pts)))

    def turned(self, mat, x, y, z, profile, sides=16):
        """Turn a radial section; profile pairs are (radius, height)."""
        pts = [(x+r*math.cos(2*PI*i/sides), y+r*math.sin(2*PI*i/sides), z+h)
               for r,h in profile for i in range(sides)]
        faces = []
        charts = {}
        for j in range(len(profile)-1):
            for i in range(sides):
                a, b = j*sides+i, j*sides+(i+1)%sides
                charts[len(faces)] = [(i/sides, j/(len(profile)-1)), ((i+1)/sides, j/(len(profile)-1)),
                                      ((i+1)/sides, (j+1)/(len(profile)-1)), (i/sides, (j+1)/(len(profile)-1))]
                faces.append((a,b,b+sides,a+sides))
        for cap in (tuple(reversed(range(sides))), tuple(range(len(pts)-sides, len(pts)))):
            charts[len(faces)] = [(.5+.49*math.cos(2*PI*i/sides), .5+.49*math.sin(2*PI*i/sides)) for i in cap]
            faces.append(cap)
        self.solid(mat, pts, faces, charts)

    def bake(self, cutaway=False):
        import bpy
        def node(name, points, faces):
            data = bpy.data.meshes.new(name)
            data.from_pydata([tuple(100*v for v in p) for p in points], [], faces)
            data.update()
            obj = bpy.data.objects.new(name, data)
            bpy.context.collection.objects.link(obj)
            return obj
        selected = [i for i in range(len(self.faces)) if not cutaway or self.cut[i]]
        obj = node(self.stem, self.points, [self.faces[i] for i in selected])
        mesh = obj.data
        for slot in self.slots:
            name = 'MI_' + slot
            mesh.materials.append(bpy.data.materials.get(name) or bpy.data.materials.new(name))
        mesh.polygons.foreach_set('material_index', [self.indices[i] for i in selected])
        layer = mesh.uv_layers.new(name='UVMap')
        layer.data.foreach_set('uv', [f for i in selected for pt in self.uv[i*3:i*3+3] for f in pt])
        mesh.update()
        return obj

    def export(self, family):
        import bpy
        from common_fbx import reset_scene_cm
        reset_scene_cm()
        obj = self.bake()
        if len(self.slots) > 6 or not self.hulls or min(p.area for p in obj.data.polygons) <= 0:
            raise ValueError((self.stem, self.slots, len(self.hulls)))
        for i, pts in enumerate(self.hulls, 1):
            name = f'UBX_{self.stem}_{i:02}'
            mesh = bpy.data.meshes.new(name)
            mesh.from_pydata([tuple(100*v for v in p) for p in pts], [], CUBE)
            hull = bpy.data.objects.new(name, mesh)
            bpy.context.collection.objects.link(hull)
            hull.hide_render = True
        dest = OUT / family / (self.stem+'.fbx')
        dest.parent.mkdir(parents=True, exist_ok=True)
        # In a cm scene apply_unit_scale=False leaves a hidden 100x node scale.
        bpy.ops.export_scene.fbx(filepath=str(dest), object_types={'MESH'},
            apply_unit_scale=True, use_space_transform=False, axis_forward='X', axis_up='Z',
            mesh_smooth_type='FACE', use_triangles=True, bake_anim=False)
        print(f'{self.stem}: {len(self.faces)} tris, {len(self.hulls)} UBX, {len(self.slots)} slots', flush=True)
        return obj


def post(m, x, y, z, h, mat=WOOD, base=STONE, radius=.16, hit=True):
    r = radius
    m.turned(base, x, y, z, [(r*1.45,0),(r*1.45,.10),(r*1.25,.16),(r*1.23,.21),(r,.24)])
    m.turned(mat, x, y, z+.2, [(r,.0),(r,h-.2)])
    if hit:
        m.hull(x, y, z, r*2, r*2, h)


def bracket(m, x, y, z, timber=WOOD, tiers=3):
    """Crossed dougong arms step out beneath the fascia."""
    for i in range(tiers):
        span = .42+i*.34
        t = z-(tiers-i)*.205
        m.box(timber, x, y, t, span, .19, .13)
        m.box(timber, x, y, t+.075, .18, span+.08, .13)
        for s in (-1,1):
            m.box(timber, x, y+s*(span/2-.06), t+.15, .24, .15, .09)


def rail(m, x, y, z, length, timber=WOOD, accent='red', stone=False):
    count = max(1, round(length/1.85))
    for i in range(count+1):
        u = x+length*(i/count-.5)
        m.box(timber, u,y,z,.115,.115,1.08)
        m.box(timber, u,y,z+1.075,.15,.15,.055)
        if stone:
            m.turned(timber, u,y,z+1.13,[(.068,0),(.083,.04),(.044,.115),(.016,.14)],8)
    for h in (.14,.84,1):
        m.box(accent if h != 1 else timber, x,y,z+h,length,.087,.072)
    n = round(length/(.34 if stone else .185))
    for i in range(n):
        m.box(timber, x+length*((i+.5)/n-.5),y,z+.18,.07 if stone else .039,.052,.68)
    m.hull(x,y,z,length,.105,1.06)


def stairs(m, x, y, z, rise, run, width, mat, banister=True):
    """Open underside. Clear width is between, not including, handrails."""
    n = math.ceil(rise/.195)
    d, h = run/n, rise/n
    if width < 2 or d < .225:
        raise ValueError((width, d))
    for i in range(n):
        u, t = x+(i+.5)*d, z+i*h
        m.box(mat,u,y,t,d,width,h,hit=True)
        m.box(mat,u-.016,y,t+h-.038,d+.035,width+.03,.04)
    if not banister:
        return
    for side in (-1,1):
        v = y+side*(width/2+.056)
        for ht in (.045,.98):
            m.beam(mat, (x,v,z+ht),(x+run,v,z+rise+ht),.116,.14)
        for i in range(n+1):
            m.box(mat,x+i*d,v,z+i*h,.075,.08,1.05)
        for i in range(0,n,4):
            size = min(4, n-i)
            m.hull(x+d*(i+size/2),v,z+i*h,size*d,.11,1+size*h)


def floor_opening(m, x, y, z, opening, mat):
    """Split the gallery around a real void, including collision."""
    a,b,c,d = opening
    for x0,x1,y0,y1 in ((-x,a,-y,y),(b,x,-y,y),(a,b,-y,c),(a,b,d,y)):
        if x1-x0 > .001 and y1-y0 > .001:
            m.box(mat,(x0+x1)/2,(y0+y1)/2,z-.18,x1-x0,y1-y0,.18,hit=True)


def bent_slab(m, material, sections):
    """Join CCW section rings by shared edges, with just two end caps."""
    points = [p for row in sections for p in row]
    faces = [(3,2,1,0),tuple(range(len(points)-4,len(points)))]
    for k in range(0,len(points)-4,4):
        for j in range(4):
            a,b = k+j,k+(j+1)%4
            faces.append((a,b,b+4,a+4))
    m.solid(material,points,faces)


def roof_skin(m, point, segments):
    """Continuous tile deck and return soffit, with no internal cell walls."""
    stride = 25
    top = [point(i/segments,j/12) for i in range(-segments,segments+1) for j in range(-12,13)]
    n = len(top)
    faces = []
    for i in range(2*segments):
        for j in range(stride-1):
            a = i*stride+j
            cell = (a,a+stride,a+stride+1,a+1)
            faces.extend((cell,tuple(k+n for k in reversed(cell))))
    rim = [*range(0,n-stride,stride),*range(n-stride,n-1),
           *range(n-1,stride-1,-stride),*range(stride-1,0,-1)]
    for a,b in zip(rim,rim[1:]+rim[:1]):
        faces.append((a,a+n,b+n,b))
    m.solid(TILE,top+[(u,v,z-.16) for u,v,z in top],faces)


def roof(m, x, y, eave, peak, timber=WOOD, lift=.42, courses=True, lined=False):
    """Concave purlin profile, swept verges, linked ridge and round tile noses.

    x/y are half extents. Each pitch step has oriented UBX cheek and centre
    strips, so tracing the ridge never hits an oversized horizontal proxy.
    """
    def point(t, v):
        return (t*x, v*y, eave+(peak-eave-.29)*(1-abs(t))**1.64 + lift*abs(v)**6*(.36+.64*abs(t)))
    segments = 7 if x >= 2 else 3
    if lined:
        segments = 12 if x >= 2 else 4
        roof_skin(m,point,segments)
    count = max(8, round(2*y/.255))
    # A narrow gate canopy has no separate walkable cheeks. A single broad
    # pitched box per segment spans it, rather than rows of little ledges.
    cover = ((0,2),) if x < 2 else ((0,1.5),(-.875,.25),(.875,.25))
    if lined:
        # Equal walkable lanes across the ridge, rather than two narrow
        # slivers on the cheeks. Sample pitch separately along each lane.
        lanes = max(1,int(2*y/2.15))
        cover = [((2*i+1)/lanes-1,2/lanes) for i in range(lanes)]
    for sign in (-1,1):
        for i in range(segments):
            a,b = sign*i/segments, sign*(i+1)/segments
            for j in range(0 if lined else 12):
                u,v = j/6-1, (j+1)/6-1
                top = [point(a,u),point(b,u),point(b,v),point(a,v)]
                if sign < 0:
                    top.reverse()
                m.solid(TILE, [(xx,yy,zz-.15) for xx,yy,zz in top]+top, CUBE)
            for offset, part in cover:
                p,q = point(a,offset),point(b,offset)
                # Collision only: orient a slab down each pitch.
                angle = math.atan((q[2]-p[2])/(q[0]-p[0]))
                with m.at(0,offset*y):
                    shape = corners(0,0,-.112,math.dist(p,q)+.018,part*y,.18)
                    m.hulls.append([m.world(((p[0]+q[0])/2+u*math.cos(angle)-w*math.sin(angle),v,
                                             (p[2]+q[2])/2+u*math.sin(angle)+w*math.cos(angle))) for u,v,w in shape])
            for j in range(count+1):
                frac = j*2/count-1
                for tmat, offset, breadth in ((TILE,.025,.078),(timber,-.203,.089)):
                    if not courses and j not in (0,count):
                        continue
                    if tmat == timber and j%2:
                        continue
                    p,q = point(a,frac), point(b,frac)
                    m.beam(tmat, (*p[:2],p[2]+offset), (*q[:2],q[2]+offset),breadth,breadth)
        for j in range(count+1):
            xx,yy,zz = point(sign,2*j/count-1)
            # Rounded, proud barrel ends shadow the scalloped eave.
            pts = [(xx+u,yy+.078*math.cos(a*PI/5),zz+.078*math.sin(a*PI/5))
                   for u in (-.067,.067) for a in range(10)]
            faces = [(j,(j+1)%10,10+(j+1)%10,10+j) for j in range(10)]
            m.solid(TILE,pts,faces+[tuple(reversed(range(10))),tuple(range(10,20))])
        for j in range(12):
            p,q = point(sign,j/6-1),point(sign,(j+1)/6-1)
            m.beam(timber,(*p[:2],p[2]-.205),(*q[:2],q[2]-.205),.145,.14)
    for j in range(16):
        p,q = point(0,j/8-1),point(0,(j+1)/8-1)
        m.beam(TILE, (*p[:2],p[2]+.106),(*q[:2],q[2]+.106),.32,.25)
    m.hull(0,0,peak-.29,.32,2*y,.265)
    for s in (-1,1):
        m.turned(TILE,0,s*(y-.12),peak-.18,[(.15,0),(.17,.13),(.09,.24),(.045,.35)],10)


def portal(m, x, w, h, height, mat, span, slide=False, dry=None):
    """Front wall on a constant-X sill; keep the rail pocket clear behind the lining."""
    if w < 1.6 or h-FLOOR < 2.45 or height < 3.2:
        raise ValueError((w,h,height))
    for sign in (-1,1):
        y = sign*(span+w/2)/2
        width = span-w/2
        for side in (-1,1):
            m.box(dry if dry and side == 1 else mat,x+side*.112,y,0,.084,width,height,hit=True)
            m.box(dry if dry and side == 1 else WOOD,x+side*.131,sign*(w/2+.082),0,.115,.164,h+.18)
        if not slide:
            m.box(mat,x,y,0,.15,width,height,hit=True)
    m.box(mat,x,0,h,.31,w,height-h,hit=True)
    m.box(WOOD,x,0,h,.38,w+.48,.17)


def wall(m, width, height, fill, timber, dry=None, bays=4, windows=True):
    """Frame with real paper lights instead of overlaid opaque plaster."""
    step = width/bays
    for i in range(bays):
        p = -width/2+step*(i+.5)
        light = windows and (i%3 != 0 or bays < 3)
        for low, high, material in ([(0,.85,fill),(.85,2.75,'paper'),(2.75,height,fill)] if light else [(0,height,fill)]):
            m.box(material,0,p,low,.145,step,high-low)
            if dry and material != 'paper':
                m.box(dry,.084,p,low,.026,step,high-low)
        for z in (.76,2.72):
            m.box(timber,0,p,z,.237,step,.115)
        m.box(timber,0,p-step/2,0,.25,.192,height)
        if light:
            m.box(timber,0,p,.84,.194,.07,1.91)
    m.box(timber,0,width/2,0,.25,.192,height)
    m.box(timber,0,0,height-.22,.295,width,.22)
    m.hull(0,0,0,.215,width,height)


def entrance(m, x, y, socket, height, fill, timber, dry=None):
    w,h,slide = socket
    span = max(w/2+.48, 2.68 if slide else 1.82)
    portal(m,x,w,h,height,fill,span,slide,dry)
    for s in (-1,1):
        with m.at(x,s*(y+span)/2):
            wall(m,y-span,height,fill,timber,dry,max(1,round((y-span)/1.8)))


def divider(m, socket, material, span=3):
    with m.at(angle=PI/2):
        portal(m,0,*socket[:2],3.42,material,span,socket[2],material)
        m.box(material,0,0,3.42,.42,span*2+.3,.18,hit=True)


def shell(m, dx, dy, sockets, floors, height, district, corner=False):
    timber = WOOD
    base = PALE if district == 6 else LIME
    pitch = 3.65
    y = min(4.78,dy-.5) if district in (1,2) else dy-.34
    if district == 6:
        y = 3.58
    x = dx
    balcony = district in (1,2,3,4)
    m.box(DRY,0,0,0,2*x,2*y,FLOOR,hit=True)
    if 0 in sockets:
        divider(m,sockets[0],DRY,2.86)
    for i in range(floors-1):
        v = (y-1.61)*(1 if i == 0 else -1)
        z = (i+1)*pitch+FLOOR
        with m.at(0,v,z-pitch,PI*i):
            stairs(m,-2.53,0,0,pitch,5.76,2.24,DRY)
        with m.at(z=z,angle=PI*i):
            if district == 5:
                with m.at(.94):
                    floor_opening(m,x-.94,y,0,(-3.47,2.29,abs(v)-1.28,abs(v)+1.28),DRY)
            else:
                floor_opening(m,x,y,0,(-2.53,3.23,abs(v)-1.28,abs(v)+1.28),DRY)
            rail(m,.35,abs(v)-1.26,0,5.76,DRY,DRY)
    m.inside = False
    for i in range(floors):
        z = i*pitch
        rise = pitch if i+1 < floors else (height-1.55 if floors == 1 else floors*pitch)-z
        front = -x+(2.29 if i and balcony else 0)
        if district == 5:
            front = -x+1.88
        with m.at(z=z):
            if i == 0:
                entrance(m,-x,y,sockets[-1],rise,base,timber,DRY)
            if i and district == 5:
                with m.at(front):
                    wall(m,2*y,rise,base,timber,DRY,5)
            elif i or district == 5:
                entrance(m,front,y,(2.42,2.94,False),rise,base,timber,DRY)
            with m.at(x,angle=PI):
                wall(m,2*y,rise,base,timber,DRY,5)
            for s in (-1,1):
                with m.at((front+x)/2,s*y,angle=-s*PI/2):
                    wall(m,x-front,rise,base,timber,DRY,6,windows=(district != 5 or i > 0))
                if district == 5 and not i:
                    m.box(base,-x+.94,s*y,0,1.88,.25,rise,hit=True)
            if district == 5 and i:
                continue
            if not i:
                for s in (-1,1):
                    opening = sockets[-1][0]/2
                    run = y-opening
                    m.box(timber,-x-.14,s*(opening+run/2),0,.12,run,.215)
                    if district in (1,2):
                        for j in range(13):
                            m.box(timber,-x-.119,s*(opening+run*(j+.5)/13),.16,.082,run/13-.012,.619)
                    if district in (2,3,4,6):
                        post(m,-x-.265,s*(y-.51),0,rise-.22,'red' if district==3 else timber,base,.14)
                        bracket(m,-x-.26,s*(y-.51),rise-.09,timber,3)
                m.box('red' if district in (3,4) else 'smoked',-x-.185,0,3.231,.11,2*y,.098)
                if district==2:
                    m.box('honey',-x-.209,0,2.89,.095,2.53,.254)
                if district==3:
                    for s in (-1,1):
                        m.box(base,-x-.265,s*(y+1.63)/2,0,.48,y-1.63,.49,hit=True)
            if i and balcony:
                with m.at(-x,0,FLOOR,PI/2):
                    rail(m,0,0,0,2*y)
                for s in (-1,1):
                    rail(m,-x+1.14,s*y,FLOOR,2.28)
                m.box('smoked',-x-.05,0,-.2,.21,2*y,.2)
            for s in (-1,1):
                for v in (1.94, y-.14):
                    with m.at(-x,s*v):
                        if district == 3:
                            post(m,0,0,0,rise,'red',base,.146)
                        else:
                            m.box(timber,0,0,0,.22,.22,rise,hit=True)
                        bracket(m,0,0,rise,timber,2)
            m.box('honey' if district == 3 else 'smoked',-x-.12,0,rise-.305,.145,y*2,.235)
            if corner and i:
                rail(m,0,-y-.33,.02,8.7)
                m.box(WOOD,0,-y-.17,-.2,9,.54,.2,hit=True)
    eave = floors*pitch if floors > 1 else height-1.55
    if district == 5:
        eave = 7.28
        with m.at(-x):
            roof(m,.68,y+.3,3.63,4.6,lift=.16)
    if district == 6:
        for s in (-1,1):
            for u in (-5,-2.5,0,2.5,5):
                post(m,u,s*(y+2.43),0,eave,timber,PALE)
                bracket(m,u,s*(y+2.43),eave)
            m.box(PALE,0,s*(y+1.29),0,14,2.58,FLOOR,hit=True)
    cx = .94 if district == 5 else 0
    half_x = (7.26 if district in (1,2) and not corner else 7.66)-cx
    half_y = {1:5.06,2:5.36 if corner else 5.06,3:6.29,4:6.02,5:6.02,6:6.18}[district]
    with m.at(cx):
        m.box(DRY,0,0,eave-.17,2*half_x-.36,2*half_y-.45,.17,hit=True)
        roof(m,half_x,half_y,eave,height,lift=.48 if district==4 else .29,lined=district==4)
        # Gable-end closures under the swept verge. Keep the roof void sealed.
        for s in (-1,1):
            if district == 4:
                gable = []
                for j in range(-12,13):
                    t = abs(j/12)
                    h = (height-eave-.29)*(1-t)**1.64+.48*(1-.27/half_y)**6*(.36+.64*t)
                    gable.append([(half_x*j/12,s*(half_y-.27)+v,z) for v,z in
                                  ((-.06,eave-.12),(.06,eave-.12),(.06,eave+h-.08),(-.06,eave+h-.08))])
                bent_slab(m,timber,gable)
                for j in range(-12,12):
                    low = min(gable[j+12][2][2],gable[j+13][2][2])
                    m.hull((j+.5)*half_x/12,s*(half_y-.27),eave-.08,half_x/12,.12,low-eave+.08)
                continue
            for j in range(-14,14):
                u = (j+.5)/14
                h = (height-eave-.29)*(1-abs(u))**1.64+.12
                m.box(timber,u*half_x,s*(half_y-.27),eave-.05,half_x/14,.12,h,hit=True)
            m.box(timber,0,s*(half_y-.27),eave-.23,2*half_x,.2,.22)
    if district == 4:
        for z in (pitch,2*pitch):
            with m.at(-x-.61,z=z):
                roof(m,.56,5.98,-.25,.16,lift=.15,courses=False,lined=True)
                m.box('red',-.52,0,-.47,.127,11.48,.086)
                for j in range(-3,4):
                    bracket(m,-.06,j*1.62,-.38,WOOD,2)


def arch(m, span, spring, rise, stone, depth=.46, hit=True):
    """Segmental dressed voussoirs with a slightly proud keystone."""
    for i in range(17):
        def end(j):
            t = j*PI/17
            return (0, span*math.cos(t)/2, spring+rise*math.sin(t))
        m.beam(stone,end(i),end(i+1),depth,.31 if i != 8 else .42,hit)


def open_kit(m, kind):
    if kind in ('CivicCourtyardWall','TerraceAlleyWall'):
        alley = kind == 'TerraceAlleyWall'
        for s in (-1,1):
            for j in range(3):
                h = (3.99-.32*j if alley else 3.38)
                y = s*(2.85+j*2.09)
                m.box(STONE,0,y,0,.54,2.09,h*.33,hit=True)
                m.box(LIME,0,y,h*.33,.42,2.09,h*.67,hit=True)
                m.box(STONE,0,y+s*.97,0,.61,.24,h,hit=True)
                with m.at(y=y):
                    roof(m,.53,1.06,h,h+.59,lift=.05,courses=False)
            m.box(STONE,0,s*1.76,0,.88,.42,3.56,hit=True)
        arch(m,3.34,2.65,.74,STONE,.62)
        m.box(WOOD,0,0,3.49,.71,4,.19,hit=True)
        roof(m,1.17,2.42,3.65,5.05 if alley else 4.45,lift=.32)
    elif kind == 'ShrineTerraceWall':
        m.box(PALE,3.35,0,0,3.3,17.9,5.2,hit=True)
        stairs(m,-6.45,0,0,5.2,8.15,4.2,PALE)
        for s in (-1,1):
            rail(m,3.35,s*8.8,5.2,3.23,PALE,PALE,True)
            with m.at(1.8,s*5.57,angle=PI/2):
                rail(m,0,0,5.2,6.45,PALE,PALE,True)
            m.box('key',1.68,s*5.57,4.31,.12,6.4,.67)
    else:
        gallery = kind == 'TeahouseBalcony'
        eave, peak, x, y = (10.7,11.16,2,7.35) if gallery else (4.98,7.03,4.8,7.2)
        m.box(WOOD,0,0,0,2*x,2*y,.13,hit=True)
        for s in (-1,1):
            for v in range(-6,7,3):
                post(m,s*(x-.48),v,.13,eave-.13,WOOD,STONE,.18)
                bracket(m,s*(x-.48),v,eave)
            m.box(WOOD,s*(x-.48),0,eave-.32,.24,2*y,.24)
        for v in range(-6,7,3):
            m.box(WOOD,0,v,eave-.345,x*2,.22,.255)
            if not gallery:
                for s in (-1,1):
                    m.beam(WOOD,(s*(x-.49),v,3.22),(s*(x-2),v,eave-.22),.17,.2)
        if gallery:
            for z in (3.55,6.98):
                m.box(WOOD,0,0,z-.18,2*x,2*y,.18,hit=True)
                with m.at(-x,0,z,PI/2):
                    rail(m,0,0,0,2*y)
                for s in (-1,1):
                    rail(m,0,s*y,z,x*2)
            for v in range(-6,7,2):
                m.box(WOOD,-1.64,v,9.65,.04,.04,.89)
                m.box('paper',-1.64,v,9.15,.325,.325,.5)
                for z in (9.09,9.65):
                    m.box('red',-1.64,v,z,.405,.405,.06)
        roof(m,x+.45,y+.37,eave,peak,lined=gallery)


def kits():
    rows, doors, variants = manifest()
    for district, (kind, count, peak) in enumerate((('WharfHouse',2,9.43),('CanalShophouse',2,10.03),
            ('CivicHallWing',2,10.63),('TeahouseRow',3,13.63),('CourtyardResidence',2,8.63),
            ('ShrineColonnade',1,6.63)), 1):
        for n in range(1,3 if district == 2 else 2):
            stem = f'SM_Kit_D{district}_{kind}_{n:02}'
            group = [r for r in rows if r['kind']=='Modular' and kit_stem(r)==stem]
            m = Joinery(stem)
            shell(m,*plan(group,doors,variants),count,peak+1.2*(n-1),district,n==2)
            yield m
    for d, kind in ((1,'WharfShed'),(3,'CivicCourtyardWall'),(4,'TeahouseBalcony'),
                    (5,'TerraceAlleyWall'),(6,'ShrineTerraceWall')):
        m = Joinery(f'SM_Kit_D{d}_{kind}_01')
        open_kit(m,kind)
        yield m


def render(m, obj, family, samples):
    """CPU only. Centimetres throughout, including camera and light distances."""
    import bpy
    from mathutils import Vector
    from common_fbx import configure_cycles_oidn
    scene = bpy.context.scene
    configure_cycles_oidn(scene, samples, 512, 512, prefer_gpu=False)
    scene.cycles.max_bounces = 2
    scene.cycles.denoising_use_gpu = False
    scene.render.film_transparent = True
    scene.render.use_persistent_data = True
    scene.render.image_settings.color_mode = 'RGBA'
    scene.world = bpy.data.worlds.new('Overcast')
    scene.world.color = (.86,.92,1)
    for mat in obj.data.materials:
        name = mat.name[3:].removesuffix('_Interior')
        folder = {'Arch':'Architecture','Interior':'Interiors','Landmark':'Landmarks'}[name.split('_')[0]]
        mat.use_nodes = True
        tree = mat.node_tree
        tex = tree.nodes.new('ShaderNodeTexImage')
        tex.image = bpy.data.images.load(str(SOURCE / folder / f'T_{name}_D.png'),check_existing=True)
        tex.image.alpha_mode = 'CHANNEL_PACKED'
        shader = tree.nodes.get('Principled BSDF')
        tree.links.new(tex.outputs['Color'],shader.inputs['Base Color'])
        shader.inputs['Roughness'].default_value = .65
        if name == PAPER:
            tree.links.new(tex.outputs['Alpha'],shader.inputs['Emission Strength'])
            tree.links.new(tex.outputs['Color'],shader.inputs['Emission Color'])
    sun = bpy.data.lights.new('Raking sunlight','SUN')
    sun.energy, sun.angle, sun.color = 3.2,.18,(1,.85,.69)
    key = bpy.data.objects.new('Key',sun)
    scene.collection.objects.link(key)
    key.rotation_euler = Vector((1,.62,-1.25)).to_track_quat('-Z','Y').to_euler()
    camera = bpy.data.objects.new('Inspection',bpy.data.cameras.new('Inspection'))
    scene.collection.objects.link(camera)
    camera.data.clip_end = 50000
    scene.camera = camera
    w,d,h = (v/100 for v in obj.dimensions)
    scale = max(w,d,h)
    prop = family == 'Interiors'
    interior = m.stem.endswith('_Int')
    eye = (-w*.5-.94*max(d,h),-.19*scale,1.75)
    target = (0,0,h*.42)
    if prop:
        eye = (.26*scale,-1.49*scale,1.65)
    elif interior:
        eye = (-.93,.79,1.75)
        target = (0,d*.44,2.75)
        if 'GrandTeahouse' in m.stem:
            eye, target = ((-1.26,.68,1.75),(0,6,3.39))
        elif 'CanalWarehouse' in m.stem:
            eye,target = ((-w*.42,-2,1.75),(0,1.36,3.86))
        elif 'SignalTower' in m.stem:
            eye,target = ((1.83,-6.57,1.75),(1.29,0,3.41))
        elif 'BlackMarket' in m.stem:
            eye,target = ((-5.65,1.41,1.75),(.21,3.67,1.55))
        fill = bpy.data.lights.new('Gallery bounce','AREA')
        fill.energy = 14500000
        fill.color, fill.shape, fill.size = (1,.81,.64),'DISK',365
        bounce = bpy.data.objects.new('Gallery bounce',fill)
        scene.collection.objects.link(bounce)
        bounce.location = Vector(eye)*100+Vector((135,0,180))
        bounce.rotation_euler = (Vector(target)*100-bounce.location).to_track_quat('-Z','Y').to_euler()
    views = [(eye,target),((-1.32*scale,-1.13*scale,1.24*scale),(0,0,h*.44)),
             ((.66*scale,-.85*scale,1.96*scale),(0,0,h*.38)),((0,-2*scale,h/2),(0,0,h/2))]
    if m.stem.endswith('SignalTower_Ext'):
        views.append(((3.74,-5.63,21.75),(-1.32,-.94,22.12)))
    if m.stem.endswith('HarborShrine_Ext'):
        views.append(((-10.42,-3.73,1.75),(-5.46,-3.6,1.46)))
    for i,(p,q) in enumerate(views):
        camera.data.type = 'PERSP'
        camera.location = Vector(p)*100
        camera.rotation_euler = (Vector(q)-Vector(p)).to_track_quat('-Z','Y').to_euler()
        camera.data.lens = (17 if interior else 29) if i==0 and not prop else 33
        if i == 2 and not all(m.cut):
            obj.hide_render = True
            cut = m.bake(cutaway=True)
        if i == 3:
            obj.hide_render = False
            if not all(m.cut):
                cut.hide_render = True
            camera.data.type = 'ORTHO'
            camera.data.ortho_scale = scale*115
        scene.render.filepath = str(PREVIEW / 'tiles' / f'{m.stem}-{i}.png')
        bpy.ops.render.render(write_still=True)


def sheets():
    from PIL import Image, ImageDraw
    files = sorted(p for folder in ('Kits','Landmarks','Interiors') for p in (OUT/folder).glob('*.fbx'))
    if len(files) != 40:
        raise ValueError('Expected 40 FBXs')
    overview = Image.new('RGB',(1024,1024),'#f3eddf')
    for j,f in enumerate(files):
        sheet = Image.new('RGB',(1024,1024),'#d6d4cb')
        for i in range(4):
            tile = Image.open(PREVIEW / 'tiles' / f'{f.stem}-{i}.png').convert('RGBA')
            if i == 3:
                mask = tile.getchannel('A')
                if not mask.getbbox():
                    raise ValueError(f'Empty silhouette: {f.stem}')
                tile = Image.new('RGBA',tile.size,'#253233')
                tile.putalpha(mask)
            sheet.paste(tile, (512*(i%2),512*(i//2)), tile)
        draw = ImageDraw.Draw(sheet)
        draw.text((10,8),f.stem,fill='#282119',font_size=16)
        sheet.save(PREVIEW / (f.stem+'.png'))
        x,y = 128*(j%8),204*(j//8)
        for k,idx in enumerate((0,1,2,3)):
            size = 124 if not k else 40
            thumb = sheet.crop((512*(idx%2),512*(idx//2),512*(idx%2+1),512*(idx//2+1)))
            overview.paste(thumb.resize((size,size)),(x+2+max(0,k-1)*42,y+3+124*bool(k)))
        label = f.stem.split('_',2)[-1].removeprefix('Int_')
        ImageDraw.Draw(overview).text((x+3,y+171),label,fill='#22352c',font_size=9)
    overview.save(PREVIEW / 'ART-022-025-026-eyelevel-sheets.png')
    print('40 Cycles sheets + index')


def audit_fit():
    """Project Python --audit: check the assembled UBX, not recipe metadata.

    LINT-ART-11 probes each FBX independently. Also check paired floors, the
    exact door lines, headroom over successive treads, and furnished layouts.
    """
    sys.path.insert(0,str(ROOT))
    import numpy as np
    from tools.art.lint_art import inspect_fbx_extended
    from build_shuangjin_landmarks import compound_offset
    from build_shuangjin_interiors import furnished_rooms
    rows,doors,variants = manifest()
    boxes = {}
    for family in ('Kits','Landmarks','Interiors'):
        for path in (OUT/family).glob('*.fbx'):
            info = inspect_fbx_extended(path)
            if info.transformed_nodes:
                raise ValueError(path.stem)
            boxes[path.stem] = np.array([(np.min(v,axis=0),np.max(v,axis=0))
                                         for v,_ in info.collision_hulls.values()])
    if len(boxes)!=40:
        raise ValueError('Incomplete staging')
    errors, fills = [], []
    max_delta, narrowest, steps, rooms = 0, math.inf, 0, 0
    deck = boxes['SM_Landmark_SignalTower_Ext']
    beacon = deck[((deck[:,0,:2] < (2.75,0)) & (deck[:,1,:2] > (2.75,0))).all(axis=1)]
    headland = next(r for r in rows if 'secondaryExtMesh' in r)
    elevation = headland['centerCm'][2]/100+beacon[:,1,2].max()
    if abs(elevation-44) > .001:
        raise ValueError('Beacon point is covered or at the wrong elevation')
    for row in rows:
        label = row['id']
        if row['kind']=='Modular':
            structure = boxes[kit_stem(row)]
            for door in (d for d in doors if d['buildingId']==label):
                packers = list(door_packers(row,door,rows,doors,variants))
                if packers:
                    fills.append(door['doorId'])
                for centre,dims,_ in packers:
                    pt = (np.array(centre)-row['centerCm'])/100
                    extent = np.array(dims)/200
                    structure = np.concatenate((structure,[[pt-extent,pt+extent]]))
        else:
            parts = []
            for field in ('extMesh','intMesh','secondaryExtMesh','secondaryIntMesh'):
                if field in row:
                    stem = row[field].split('.')[-1]
                    parts.append(boxes[stem]+compound_offset(stem.split('_')[2]))
            structure = np.concatenate(parts)
        lo,hi = structure.transpose(1,0,2)
        for door in (d for d in doors if d['buildingId']==label):
            variant = variants[door['variant']]
            width = variant['clearWidthCm']/100
            x,y,_ = (np.array(door['locationCm'])-row['centerCm'])/100
            axis = 1 if door['yawDeg']==90 else 0
            along,across = (y,x) if axis else (x,y)
            # Test both reveal faces; a slider pocket has no jamb on the rail centreline.
            at = (lo[:,axis] < along+.14)&(hi[:,axis] > along-.14)
            wall = at & (lo[:,2] < 2.45+FLOOR) & (hi[:,2] > FLOOR+.001)
            start = hi[wall & (lo[:,1-axis]<across),1-axis].max(initial=-np.inf)
            end = lo[wall & (hi[:,1-axis]>across),1-axis].min(initial=np.inf)
            mid = at & (lo[:,1-axis]<across) & (hi[:,1-axis]>across)
            sill = hi[mid & (hi[:,2]<.5),2].max(initial=0)
            lintel = lo[mid & (lo[:,2]>sill),2].min(initial=np.inf)
            delta = math.hypot((start+end)/2-across,sill)
            if (not math.isfinite(delta) or delta>.02 or abs(end-start-width)>.001 or lintel-sill<2.45
                    or abs(lintel-variant['clearHeightCm']/100)>.001):
                errors.append((door['doorId'],start,end,sill,lintel))
            max_delta,narrowest = max(max_delta,delta),min(narrowest,end-start)
        size = hi-lo
        for axis in (0,1):
            treads = ((size[:,axis]>.22)&(size[:,axis]<.39)&(size[:,1-axis]>=2)&
                      (size[:,2]>.14)&(size[:,2]<.2))
            for i in np.flatnonzero(treads):
                steps += 1
                probe = (hi[i]+lo[i])*.5
                space = np.array([.01,.01,0])
                space[1-axis] = 1.05 if 'SignalTower' in label else 1
                overhead = ((lo[:,:2]<probe[:2]+space[:2])&(hi[:,:2]>probe[:2]-space[:2])).all(axis=1)
                if (overhead & (lo[:,2]<hi[i,2]+3.2) & (hi[:,2]>hi[i,2]+.001)).any():
                    errors.append((label,'tread',probe.round(2)))
        if row['kind']!='Modular':
            continue
        rooms += len(row['roomPresets'])
        occupied = structure
        for name,x,y,z,yaw in furnished_rooms(row):
            c,s = round(math.cos(math.radians(yaw))),round(math.sin(math.radians(yaw)))
            transformed = boxes[name] @ np.array([[c,s,0],[-s,c,0],[0,0,1]]) + (x,y,z)
            for part in transformed:
                a,b = part.min(axis=0),part.max(axis=0)
                if ((occupied[:,0]<b-.001)&(occupied[:,1]>a+.001)).all(axis=1).any():
                    errors.append((label,name,'overlap'))
                if a[1]<1 and b[1]>-1:
                    errors.append((label,name,'axial lane'))
            occupied = np.concatenate((occupied,np.sort(transformed,axis=1)))
    if errors:
        raise ValueError(errors[:40])
    print(f'{len(doors)} sill centres: max delta {max_delta*100:.2f} cm, min fitted width {narrowest:.2f} m')
    print(f'Open beacon on SignalTower_Ext: +{elevation:.2f} m')
    print(f'{rooms} rooms; {steps} tread probes; zero UBX overlaps in furniture or stair headroom')
    print(f'{len(fills)} narrower leaf sets checked with door_packers(); ARCH-007 must place these returns')


def run(family, factory):
    parser = argparse.ArgumentParser()
    parser.add_argument('-NoProfile','-NonInteractive',action='store_true',help=argparse.SUPPRESS)
    parser.add_argument('--preview',action='store_true')
    parser.add_argument('--only',nargs='+',default=[''])
    parser.add_argument('--samples',type=int,default=4)
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    from build_shuangjin_world_infra import stable_fbx_metadata
    for m in factory():
        if not any(key in m.stem for key in args.only):
            continue
        with stable_fbx_metadata():
            obj = m.export(family)
        if args.preview:
            render(m,obj,family,args.samples)


if __name__ == '__main__':
    if '--audit' in sys.argv:
        audit_fit()
    elif '--sheets' in sys.argv:
        sheets()
    else:
        run('Kits',kits)
