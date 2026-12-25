"""ARCH-008 • SJ022 trade objects and practical lights ONLY. Blender 5.2, cm.

Run with -b --factory-startup --python-exit-code 1 -P this_file. Append
-- --preview for grouped CPU Cycles sheets or -- --only ID [ID ...] to
rebuild individual models. Preview reads the staged Designer albedos. Single-node
FBX: generate distance LODs at import, not as extra counted render meshes.
"""
import argparse
from math import cos, cosh, pi, sin, tau
from pathlib import Path
import sys

import bpy
from mathutils import Vector
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common_fbx as fbx
import shuangjin_common as sj

PREVIEW = sj.ROOT / 'Saved/Previews/ARCH-008'
MESHES = sj.ROOT / 'Staging/Meshes/Shuangjin'
SIDES = (-1, 1)


# Image-space cells, respecting 16px edge dilation. Only the cut faces of
# cloth, lettering and parchment use a whole panel. Other faces crop stock.
def cell(i, slot=1):
    u, v = (i % 4) / 4, (i // 4) / 4
    return slot, (u+.009, v+.009, u+.241, v+.241)


WOOD = (0, None)
TEA, CAKE, GREEN, BUD, RICE, RED, BEAN, SPICE = map(cell, range(8))
PAPER, PARCEL, CANE, SACK, PLANK, BLUE, STRAW, SEAM = map(cell, range(8, 16))
CORD, WICKER, BRASS, IRON = (cell(i, 2) for i in (10, 11, 14, 15))
STONE = (2, (.02, .515, .48, .98))
LINEN = (2, (.26, .013, .488, .458))
CANVAS = (2, (.516, .012, .987, .46))
PATINA = (0, (.515, .02, .661, .473))
DARK = (0, (.83, .015, .985, .484))
PARCHMENT = (1, (.013, .009, .487, .991))
COAL = (1, (.518, .518, .985, .983))


def circle(n):
    return [(cos(tau*i/n), sin(tau*i/n)) for i in range(n)]


def mapping(points, rect):
    # Dominant projection (maximum stretch sqrt(3)); turn grain along rails.
    p, q, r = points[:3]
    normal = (q-p).cross(r-p)
    axis = max(range(3), key=lambda k: abs(normal[k]))
    a, b = ((1, 2), (0, 2), (0, 1))[axis]
    x, y = [v[a] for v in points], [v[b] for v in points]
    w, h = max(x)-min(x), max(y)-min(y)
    if not rect:
        if w > h:
            x, y = y, [-u for u in x]
        return [(u*.0036, v*.0036) for u, v in zip(x, y)]
    l, t, right, bottom = rect
    scale = min((right-l)/w, (bottom-t)/h, .009)
    cx, cy = (min(x)+max(x))/2, (min(y)+max(y))/2
    return [((l+right)/2 + (u-cx)*scale, 1-(t+bottom)/2 + (v-cy)*scale) for u, v in zip(x, y)]


class Craft:
    """Indexed solids, separate mortised parts, and intentional collision envelopes."""
    def __init__(self, row):
        self.row = row
        self.number = int(row['id'][-2:])-1
        self.series, self.shape = divmod(self.number, len(sj.OBJECTS[row['category']][1]))
        self.vertices, self.faces, self.mats, self.uvs = [], [], [], []
        self.weights, self.blocks = {}, []
        self.cloth = {}
        self.smooth = set()

    def points(self, coords):
        start = len(self.vertices)
        self.vertices.extend(Vector(p) for p in coords)
        return list(range(start, len(self.vertices)))

    def face(self, mat, ids, uv=None):
        self.faces.append(ids)
        self.mats.append(mat)
        self.uvs.append(uv)

    def loft(self, mat, profiles):
        rows = [self.points(ring) for ring in profiles]
        self.face(mat, rows[0][::-1])
        self.face(mat, rows[-1])
        for low, high in zip(rows, rows[1:]):
            for j in range(len(low)):
                self.face(mat, [low[j-1], low[j], high[j], high[j-1]])

    def box(self, mat, pos, size, bevel=1):
        x, y, z = pos
        a, b, c = (v/2 for v in size)
        if min(size) <= 0:
            raise ValueError(size)
        s = min(bevel, .38*min(a, b, c))
        rings = []
        for dz, inset in ((-c, s), (-c+s, 0), (c-s, 0), (c, s)):
            w, d, r = a-inset, b-inset, s-inset*.5
            edges = ((-w+r,-d),(w-r,-d),(w,-d+r),(w,d-r),(w-r,d),(-w+r,d),(-w,d-r),(-w,-d+r))
            rings.append([(x+u, y+v, z+dz) for u, v in edges])
        self.loft(mat, rings)

    def turn(self, mat, xy, profile, n=20):
        """Turned stock; (height, radius) may return inside an open lip."""
        x, y = xy
        self.loft(mat, [[(x+r*u, y+r*v, z) for u, v in circle(n)] for z, r in profile])

    def line(self, mat, path, radius, n=8):
        path = list(map(Vector, path))
        rings, right = [], None
        for i, p in enumerate(path):
            axis = (path[min(i+1, len(path)-1)] - path[max(0, i-1)]).normalized()
            right = axis.orthogonal().normalized() if right is None else (right-axis*axis.dot(right)).normalized()
            up = axis.cross(right)
            r = radius[i] if isinstance(radius, tuple) else radius
            rings.append([p+r*(x*right+y*up) for x, y in circle(n)])
        self.loft(mat, rings)

    def block(self, center, size):
        self.blocks.append((center, size))

    def grid(self, mat, cuts, surface, weight=None, cloth=None):
        a, b, c, d = mat[1]
        nx, ny = cuts
        rows = []
        for j in range(ny+1):
            row = self.points(surface(i/nx, j/ny) for i in range(nx+1))
            rows.append(row)
            if weight:
                for i, index in enumerate(row):
                    self.weights[index] = weight(i/nx, j/ny)
        for j in range(ny):
            for i in range(nx):
                corners = [(i,j),(i,j+1),(i+1,j+1),(i+1,j)]
                if cloth:
                    self.cloth[len(self.faces)] = [cloth(x/nx, y/ny) for x,y in corners]
                self.face(mat, [rows[y][x] for x,y in corners],
                          [(a+(c-a)*x/nx, 1-b-(d-b)*y/ny) for x,y in corners])

    def shell(self, mat, width_cuts, distances, surface):
        """Closed cloth with the long atlas axis following the roll's arc length."""
        a,b,c,d = mat[1]
        front,back = [],[]
        across = np.linspace(0,1,width_cuts+1)
        for side,rows in ((1,front),(-1,back)):
            for j in range(len(distances)):
                rows.append(self.points(surface(u,j,side) for u in across))
            for j in range(len(rows)-1):
                for i in range(width_cuts):
                    corners = [(i,j),(i,j+1),(i+1,j+1),(i+1,j)]
                    if side<0:
                        corners.reverse()
                    self.face(mat,[rows[y][x] for x,y in corners],
                              [(a+(c-a)*distances[y],1-b-(d-b)*across[x]) for x,y in corners])

        def rim(rows):
            return (rows[0]+[r[-1] for r in rows[1:]]+rows[-1][-2::-1]
                    +[r[0] for r in rows[-2::-1]])

        a,b = rim(front),rim(back)
        for i in range(len(a)-1):
            self.face(mat,[a[i],a[i+1],b[i+1],b[i]])

    def build(self, preview=False):
        # Fit the entire assembly, not individual parts. Derive wrap UVs in
        # final centimetres, and carry the same transform to collision.
        row = self.row
        key = row['id']
        coords = np.array(self.vertices)
        scale = row['spanCm']/np.ptp(coords, axis=0)
        origin = row['boundsCm'][:3] - coords.min(axis=0)*scale
        final = [Vector(v) for v in coords*scale+origin]
        mesh = bpy.data.meshes.new(key)
        mesh.from_pydata(final, [], self.faces)
        obj = bpy.data.objects.new(key, mesh)
        bpy.context.collection.objects.link(obj)
        fbx.ensure_materials(obj, row['slots'])
        slots = [mat[0] for mat in self.mats]
        if set(slots) != set(range(len(row['slots']))):
            raise ValueError(f'{key}: missing material stock {set(slots)}')
        mesh.polygons.foreach_set('material_index', np.array(slots, dtype=np.int32))
        uv = mesh.uv_layers.new(name='UVMap')
        values = [p for face, mat, explicit in zip(self.faces, self.mats, self.uvs)
                  for p in (explicit or mapping([final[i] for i in face], mat[1]))]
        uv.data.foreach_set('uv', np.asarray(values, dtype=np.float32).ravel())
        if self.cloth:
            # StreetDressingClamp uses UV1.x > 0 for the SJ022 LD2 overlay.
            # Keep UV0 valid for the shared stock, with zero UV1 elsewhere.
            overlay = mesh.uv_layers.new(name='BazaarCloth', do_init=False)
            trim = [p for i,f in enumerate(self.faces) for p in self.cloth.get(i, [(0,0)]*len(f))]
            overlay.data.foreach_set('uv', np.asarray(trim, dtype=np.float32).ravel())
            if preview:
                mesh.materials.append(bpy.data.materials['BazaarClothClamp'])
                for index in self.cloth:
                    mesh.polygons[index].material_index = len(mesh.materials)-1
        if row['fabric'] or self.weights:
            layer = mesh.color_attributes.new(name='WindWeights', type='FLOAT_COLOR', domain='CORNER')
            colors = [self.wind(i) for face in self.faces for i in face]
            layer.data.foreach_set('color', np.asarray(colors, dtype=np.float32).ravel())
        if self.smooth:
            for index in self.smooth:
                mesh.polygons[index].use_smooth = True
        if row['artId'] == 'ART-028':
            self.fixture_trim(mesh, final)
        if mesh.validate():
            raise ValueError(f'{key}: invalid topology')
        mesh.update()
        if not preview:
            for j, (center, size) in enumerate(self.blocks, 1):
                ubx(f'UBX_{key}_{j:02}', center*scale+origin, size*scale)
        return obj

    def wind(self, i):
        free = self.weights.get(i, 0.)
        phase = (self.number*.381966 + .21) % 1
        planted = self.row['category'] in ('Garden', 'WharfGarden', 'Persimmon', 'Orchard')
        blue = float(i in self.weights) if planted else .85
        return free, phase, blue, .76+.24*free

    def fixture_trim(self, mesh, final):
        # UV1: Joinery patinated stock on bronze, Contact soot on firebed
        # surrounds. Zero sentinel elsewhere. No third lighting slot.
        values = []
        fire = self.row['category'] in ('HearthEmbers','SignalBeacon')
        for ids, mat in zip(self.faces, self.mats):
            if mat == PATINA or (mat == DARK and fire):
                rect = cell(5 if mat == PATINA else 11)[1]
                values.extend(mapping([final[i] for i in ids], rect))
            else:
                values.extend([(0.,0.)]*len(ids))
        layer = mesh.uv_layers.new(name='FixtureTrim', do_init=False)
        layer.data.foreach_set('uv', np.asarray(values, dtype=np.float32).ravel())


def ubx(name, center, size):
    corners = [(x,y,z) for z in SIDES for x,y in ((-1,-1),(1,-1),(1,1),(-1,1))]
    polys = [(3,2,1,0),(4,5,6,7)] + [(i,(i+1)%4,(i+1)%4+4,i+4) for i in range(4)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([center+size*np.array(v)*.5 for v in corners], [], polys)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.hide_render = True


def rim(m, mat, pos, size):
    x,y,z = pos
    w,d,t = size
    for s in SIDES:
        m.box(mat, (x,y+s*(d-t)/2,z), (w,t,t))
        m.box(mat, (x+s*(w-t)/2,y,z), (t,d-2*t,t))


def tray(m, pos, r, contents):
    x,y,z = pos
    m.turn(WICKER, (x,y), [(z,.78*r),(z+.06*r,.82*r),(z+.4*r,r),(z+.43*r,.9*r),(z+.16*r,.74*r)])
    m.turn(CORD, (x,y), [(z+.35*r,r),(z+.4*r,1.03*r),(z+.47*r,r),(z+.47*r,.93*r)])
    m.turn(contents, (x,y), [(z+.24*r,.8*r),(z+.43*r,.92*r),(z+.62*r,.59*r),(z+.67*r,.32*r)])


def balance(m, x, z):
    # 5B: chain slings, a shallow pan, matching tea leaves and graduated brass.
    m.box(WOOD, (x,0,z+2), (85,35,4))
    m.turn(BRASS,(x,7),[(z+4,8),(z+7,8),(z+10,3),(z+74,2),(z+76,3),(z+79,1)])
    m.line(BRASS, [(x,7,z+73),(x,0,z+73)], 2)
    m.line(BRASS, [(x-36,0,z+67),(x+36,0,z+77)], 1.85)
    for j in range(-7,8):
        u = j*4
        m.line(IRON,[(x+u,0,z+72+u*5/36),(x+u+.45,0,z+72+(u+.45)*5/36)],1.99)
    for u in (-34,0,34):
        height = z+72+u*5/36
        m.line(BRASS,[(x+u+3.1*a,0,height+3.1*b) for a,b in circle(16)+[(1,0)]],.65)
    m.turn(BRASS,(x+34,0),[(z+21,14),(z+22,14.7),(z+23,14.4),(z+23,13.5)])
    m.line(IRON, [(x-34,0,z+67),(x-34,0,z+42)], .55)
    m.turn(BRASS, (x-34,0), [(z+25,8),(z+27,8),(z+40,5),(z+43,1)])
    for u,v in circle(3):
        m.line(BRASS, [(x+34,0,z+76),(x+34+13*u,13*v,z+22)], .42, 6)
    m.turn(BRASS,(x+34,0),[(z+17,6),(z+21,14),(z+23,14),(z+23,13),(z+18,6)])
    m.turn(TEA,(x+34,0),[(z+18,6),(z+22,12),(z+26,4)])
    for i in range(3):
        h = z+12+i*2
        m.turn(BRASS, (x-22+i*11,-10), [(z+4,4),(h,4),(h+1,2),(h+3,3)])


def trestle(m, size, style):
    w,d,h = size
    m.box(WOOD, (0,0,h-3), (w,d,6), 1.5)
    m.block((0,0,h-4), (w,d,8))
    rim(m, PLANK, (0,0,h-9), (w-9,d-8,7))
    for s in SIDES:
        x = s*(w/2-10)
        for k in SIDES:
            y = k*(d/2-9)
            m.box(WOOD,(x,y,h/2-3),(8,8,h-6))
            m.block((x,y,h/2),(8,8,h))
            m.box(BRASS,(x,y,5),(8.7,8.7,5))
        m.box(WOOD,(x,0,14),(5,d-7,6))
    if style % 3 == 0:
        for i in range(7):
            m.box(PLANK,((i-3)*(w-27)/7,-d/2+10,h/2),((w-27)/7-.4,4,h-19))
        m.block((0,-d/2+10,h/2),(w-24,4,h-19))
    elif style % 3 == 1:
        m.box(CANE,(0,0,19),(w-24,d-14,4))
        m.block((0,0,19),(w-24,d-14,4))
    else:
        m.box(WOOD,(0,0,14),(w-13,5,6))
        for s in SIDES:
            m.line(WOOD,[(s*(w/2-12),0,15),(s*.22*w,0,h-5)],4)


def cloth_uv(formal, width, height, hem=True):
    # Designer trim bands: flax 16..1007, indigo 1040..2031, top first.
    end = (2031.5 if formal else 1007.5) - (0 if hem else 174)
    density = min(5.0, (end - (1040.5 if formal else 16.5))/height, 2000/width)
    return lambda u,v: (.5+(u-.5)*width*density/2048, 1-(end-(1-v)*height*density)/2048)


def drape(m, mat, start, size, folds, cloth=None):
    x,y,z = start
    w,h = size
    def seam(u, v):
        billow = w*.045*sin(tau*folds*u+1.5*v)*v
        return (x+w*(u-.5), y+billow, z-h*v+.028*h*v*sin(tau*u))
    m.grid(mat, (24,10), seam, lambda u,v: v**1.6, cloth)
    if cloth:
        return
    for v in (.87,.93):
        def hem(a,b):
            x,y,z = seam(a,v+b*.025)
            return x,y-.22,z
        m.grid(CORD,(24,1),hem,lambda a,b: (v+b*.025)**1.6)


def awning(m, size):
    w,d,h = size
    k = m.series
    pitch = 18+4*k
    for s in SIDES:
        x = s*(w/2-10)
        for t in SIDES:
            y, top = t*(d/2-8), h-(1-t)*pitch/2
            m.box(WOOD, (x,y,top/2), (7,7,top))
            m.block((x,y,top/2), (7,7,top))
            m.line(WOOD, [(x,y,top-37),(x-s*30,y,top-7)], 3.4)
            m.box(CORD, (x,y,top-16), (7.8,7.8,8))
        m.box(WOOD,(0,s*(d/2-8),h-(1-s)*pitch/2-4),(w-2,7,8))
    def canopy(u,v):
        sag = sin(pi*v)*(5+1.4*k+2*sin(pi*u*6)**2)
        return w*(u-.5), (d-16)*(.5-v), h-pitch*v-sag
    for i in range(7):
        rib = [canopy(i/6,j/12) for j in range(13)]
        m.line(CANE,[(x,y,z-2) for x,y,z in rib],2.2,9)
        for x,y,z in (rib[0],rib[-1]):
            m.line(CORD,[(x,y-4,z-2),(x,y+4,z-2)],2.6)
    formal = m.shape == 3 and k in (1, 3, 5, 7)
    m.grid(CANVAS, (36,24), canopy, lambda u,v: .34*(sin(pi*v)*sin(pi*u*6))**2,
           cloth_uv(formal, w, d-16, hem=False))
    for side in SIDES:
        x,y = side*(w/2-10),d/2-8
        m.line(CANE,[(x,y,84),(x,-y,h-pitch-7)],3.25)
        for z in (90,h-pitch-18):
            for j in range(3):
                m.turn(CORD,(x,y if z==90 else -y),[(z+j*2,5),(z+j*2+1.8,5)],10)
    m.block((0,0,h-pitch/2-6),(w,d-16,8))
    bays = 2+k%3
    for j in range(bays):
        width, drop = w/bays-1, 28+6*(k%2)
        drape(m, CANVAS, ((j-(bays-1)/2)*w/bays,-d/2+8,h-pitch),
              (width,drop), 3, cloth_uv(formal,width,drop))


def undercarriage(m, length, width, radius, single=False):
    """Hooped rims with open spoke bays, axle, shafts and parking legs."""
    axle = -.24*length if single else 0
    track = width/2+8
    half_axle = width*.38 if single else track+6
    m.line(IRON, [(axle,-half_axle,radius),(axle,half_axle,radius)], 2.6, 12)
    for side in SIDES:
        y = side*width*.32
        m.line(WOOD,[(-length*.47,y,radius+4),(length*.44,y,radius+4),
                     (length*.78,y,radius*1.52)],3.1)
        if single:
            # Raised barrow bed clears the central tyre. Seat it on two
            # fork timbers instead of floating it above the shafts.
            m.box(WOOD,(0,y,31),(length*.87,6,10))
        leg = radius+5
        m.box(WOOD,(length*.4,y,leg/2),(6,6,leg))
        m.block((length*.4,y,leg/2),(6,6,leg))
    for y in ([0] if single else [-track,track]):
        if single:
            m.line(WOOD, [(axle,-width*.35,radius),(axle,width*.35,radius)],4)
        # Sweep the rectangular rim around Y, not a capped cylinder.
        ring = circle(32)
        for mat,r,t in ((WOOD,radius-2.25,2.7),(IRON,radius-.45,.9)):
            sections = [m.points((axle+a*(r+dr),y+dy,radius+b*(r+dr))
                                 for dr,dy in ((-t/2,-3),(t/2,-3),(t/2,3),(-t/2,3)))
                        for a,b in ring]
            for i,section in enumerate(sections):
                prev = sections[i-1]
                for j in range(4):
                    m.face(mat,[prev[j-1],prev[j],section[j],section[j-1]])
        for u,v in circle(10+2*(m.series%4)):
            m.line(WOOD,[(axle,y,radius),(axle+u*(radius-2),y,radius+v*(radius-2))],(1.7,1.05),6)
        m.line(PLANK,[(axle,y-5,radius),(axle,y+5,radius)],5.2,12)
        m.block((axle,y,radius),(radius*2,8,radius*2))


def basket(m, x, y, base, r, kind):
    """Open split-cane stock with bound lip, seed mound and irregular top crop."""
    # Coiled foot bears on the deck. Alternate shallow flared trays, deep
    # straight grain measures and checked-in tea hampers along the counter.
    foot, shoulder, aspect, heap = ((.61,.85,.66,.24),(.78,.96,1.08,.46),
                                    (.69,1.05,.90,.19),(.84,.89,.73,.59))[kind%4]
    h = r*aspect
    m.turn(STRAW,(x,y),[(base,r*foot),(base+1.6,r*(foot+.03))],16)
    m.turn(WICKER,(x,y),[(base+1,foot*r),(base+h*.72,shoulder*r),
                          (base+h,r),(base+h,.93*r),(base+2,(foot-.04)*r)],16)
    for i in range(4):
        z = h*(.1+.3*i)
        a = r*(foot+(shoulder-foot)*z/(h*.72) if i<3 else 1.)
        m.turn(STRAW,(x,y),[(base+z-.7,a+.55),(base+z+.65,a+.8),(base+z+.7,a-.8),(base+z-.7,a-1)],16)
    crop = (RED, BEAN, SPICE, RICE, GREEN, BUD)[kind%6]
    m.turn(crop,(x,y),[(base+h*.65,.76*r),(base+h,.93*r),(base+h+heap*r,.18*r)],16)
    pieces = (17,23,12,21)[kind%4]
    for i in range(pieces):
        a = 2.4*i+kind
        d = ((i+.5)/pieces)**.5
        px,py = x+.81*r*d*cos(a), y+.81*r*d*sin(a)
        z = base+h+r*heap*(1.-d)
        b = r*(.13+.026*cos(i*13))
        crown = b*(1.7 if kind%4==2 else .82)
        m.turn(crop,(px,py),[(z-b,.52*b),(z,b),(z+crown*.82,.68*b),(z+crown,.25*b)],6)


def hawker(m):
    # Stall 01+4n: the v3 steamSource cohort. Keep the pot centered over
    # the axle; a clear column at the front lets the steam escape the eave.
    k = m.series
    undercarriage(m,156,94,37)
    m.box(WOOD,(0,0,47),(156,94,10))
    for side in SIDES:
        for j in range(10):
            m.box(PLANK,((j-4.5)*15,side*45,65),(14.6,4,32))
        m.box(WOOD,(side*76,0,65),(6,90,32))
    m.box(WOOD,(0,0,84),(166,102,8))
    m.block((0,0,65),(166,102,46))
    m.turn(IRON,(0,-25),[(87,16),(91,18),(97,18),(100,22),(104,24),(105,22),(99,17)],28)
    m.turn(SPICE,(0,-25),[(99,17),(101,19)])
    for side in SIDES:
        m.line(IRON,[(side*21,-25,101),(side*28,-25,105)],1.9)
    for i in range(2+k%4):
        z = 88+10*i
        m.turn(WICKER,(-49,6),[(z,18),(z+9,18),(z+10,17)],20)
        m.turn(CORD,(-49,6),[(z+6,18.6),(z+8,18.6)],20)
    # The split-cane feet sit flat on the same 88 cm plane as the steamers.
    basket(m,47,-20,88,19,k)
    basket(m,46,23,88,18,k+1)
    pitch = 29+3*k
    def hood(u,v):
        return (206*(u-.5),86-102*v,265-pitch*v-(6+2*cos(8*pi*u))*sin(pi*v))
    # The rafters follow the slack fabric from below, never through it.
    rail = hood(.5,56/102)[2]-4
    m.box(WOOD,(0,30,rail),(184,6,7))
    for side in SIDES:
        u = .5+side*66/206
        m.box(WOOD,(side*66,30,(86+rail)/2),(6,6,rail-86))
        m.block((side*66,30,(86+rail)/2),(6,6,rail-86))
        m.line(CANE,[(side*66,30,192),(side*66,-9,262-pitch)],3)
        m.line(WOOD,[(side*66,y,z-3) for _,y,z in (hood(u,i/14) for i in range(15))],3)
    m.box(WOOD,(0,-16,262-pitch),(201,6,6))
    m.box(WOOD,(0,86,262),(201,6,6))
    m.grid(CANVAS,(32,14),hood,lambda u,v:.28*sin(pi*v)*sin(3*pi*u)**2,cloth_uv(False,206,110,False))
    for j in range(3):
        drape(m,CANVAS,((j-1)*68,-16,265-pitch),(67,26+2*(k%3)),4,cloth_uv(False,67,26))
    for j in range(4):
        _,y,z = hood(.5,(j+.5)/4)
        m.block((0,y,z-3),(203,26,9+pitch/4))


def stall(m):
    k, shape = m.series, m.shape
    w,d,h = sj.OBJECTS['Stall'][1][shape]
    if shape == 0:
        hawker(m)
        return
    if shape == 1:  # flat counters; different cupboards and suspended drawer pulls
        trestle(m,(w,d,h),k)
        count = k+1
        for j in range(count):
            x = (j-(count-1)/2)*(w-30)/count
            m.box(PLANK, (x,-d/2+6,h-22), ((w-30)/count-1,10,20))
            m.line(BRASS,[(x-4,-d/2+2,h-23),(x-4,-d/2-2,h-23),
                          (x+4,-d/2-2,h-23),(x+4,-d/2+2,h-23)],1)
        return
    bench = 59 if shape == 2 else 81
    if shape == 3:
        awning(m, (w,d,h))
    trestle(m, (w-26,d*.68,bench), k)
    if shape == 3:
        for s in SIDES:
            x = s*(w*.22)
            m.box(WOOD,(x,0,24),(w*.39,d*.49,5))
            for j in range(2):
                bundle(m,(x,0,26.9+19*j),(w*.32,d*.42,18),(BLUE,PAPER,SACK)[(k+j+(s>0))%3])
        m.block((0,0,44),(w*.81,d*.49,44))
    if shape==3 and k in (0,2,5):
        # Pilgrim market: tiers of tied wooden wishes behind incense pots.
        for level in range(3):
            z = 122+level*27
            m.box(WOOD,(0,52,z),(151,4,4))
            for j in range(7+k%3):
                x = (j-(6+k%3)/2)*14
                m.line(CORD,[(x,52,z),(x,49,z-7)],.6)
                m.box(CANE,(x,49,z-14),(9,2,17))
        for x in (-42,42):
            m.turn(WICKER,(x,-8),[(bench,9),(bench+20,11)])
            for j in range(11):
                m.line(RED,[(x+j-5,-8,bench+18),(x+1.8*(j-5),-8,bench+45+sin(j)*3)],.62,6)
        return
    if shape==3:
        # Short booths are backed by a fitted sample shelf, not scaled awnings.
        for i in range(1+k%2):
            z = 121+36*i
            m.box(WOOD,(0,d/2-11,z),(w-14,20,4))
            m.block((0,d/2-11,z),(w-14,20,4))
            for j in range(2+k%3):
                bundle(m,(-w*.28+j*26,d/2-10,z+2.4),(23,16,17),PAPER if i else BLUE)
    if shape == 2 and k in (0,3):
        balance(m, (-1 if k else 1)*7, bench)
        if k:
            ledger(m,(-22,-14,bench+4),.54)
        return
    tiers = 2+k%2 if shape==2 else 1+k%2
    for j in range(tiers):
        y = d*.63*((j+.5)/tiers-.5)
        z = bench+j*((46 if shape==2 else 24)/(tiers-1) if tiers>1 else 0)
        if j:
            m.box(PLANK,(0,y,(z+bench)/2),(w-36,.61*d/tiers,z-bench))
        n = (2+(k+j)%3) if shape!=2 else 3+(j+k)%2
        for i in range(n):
            x = (i-(n-1)/2)*(w-36)/n
            basket(m,x,y,z,min((w-40)/n*.46,d*.31/tiers),k+i+2*j)
    if shape == 2:
        for p in range(1+k//3):
            m.box(WOOD,((p-k//6)*22,d*.31,bench+20),(4,4,42))
    m.block((0,0,bench+(z-bench+12)/2),(w-35,d*.5,z-bench+12))


def ledger(m, pos, scale):
    x,y,z = pos
    w,d = 23*scale,30*scale
    m.box(BLUE,(x,y,z+scale),(2*w+2,d+2,2*scale))
    for s in SIDES:
        cx = x+s*w/2
        m.box(PAPER,(cx,y,z+3.3*scale),(w-.3,d,3*scale))
        for i in range(6):
            m.box(IRON,(cx+(i-2.5)*w/7,y,z+4.81*scale),(.16,d*.83,.09))
    m.line(WOOD,[(x-.46*w,y-.36*d,z+5.7*scale),(x+w*.43,y+.28*d,z+5.7*scale)],scale)


def jar(m, xy, bottom, r, k):
    # Vary shoulder, foot, mouth and closing stock across pickle/wine pots.
    t = .42+.08*(k%5)
    contour = [(0,.54),(.08,.65),(.22,.67),(.64+.12*(k%4),1),(1.46,.89),
               (1.82,t),(1.94,t),(2,t+.09),(2.1,t+.09),(2.13,t)]
    m.turn((BRASS,IRON,STONE)[k%3],xy,[(bottom+z*r,a*r) for z,a in contour],24)
    m.turn(STRAW,xy,[(bottom+1.86*r,(t+.035)*r),(bottom+1.95*r,(t+.035)*r)])
    m.turn(WOOD,xy,[(bottom+2.11*r,t*r),(bottom+2.2*r,t*r),(bottom+2.26*r,.72*t*r)])
    for i in range(k%3):
        z = bottom+(1.31+.11*i)*r
        m.turn(STRAW,xy,[(z,.935*r),(z+.06*r,.93*r)])


def bundle(m, pos, size, mat):
    x,y,z = pos
    w,d,h = size
    m.box(mat,(x,y,z+h/2),(w,d,h),min(h*.27,4))
    for s in SIDES:
        m.box(CORD,(x+s*.26*w,y,z+h/2),(.95,d+.9,h+.8))
    m.box(STRAW,(x,y,z+.54*h),(w+.7,d+.6,1.1))


def dried_wares(m):
    # Portable racks (BottomCenter catalog pivot); the free tied ends carry
    # motion 16 while the top rail and both feet stay fixed.
    w,d,h = m.row['spanCm']
    for side in SIDES:
        x = side*(w/2-2)
        m.box(WOOD,(x,0,h/2),(2,2,h))
        m.box(PLANK,(x,0,1),(4,d,2))
    m.line(CORD,[(-w/2,0,h-1),(w/2,0,h-1)],1.1)
    count = 3+(m.number-48)%5
    for j in range(count):
        x = (j-(count-1)/2)*(w-6)/count
        size = min((w-7)/count*.45,h*.18)
        start = len(m.vertices)
        m.line(STRAW,[(x,0,h-1),(x,0,h*.66)],.54)
        for i in range(3+j%3):
            a = 2.4*i
            z = h*(.77-.087*i)
            m.line((RED,BUD,RICE)[(m.number+j)%3],[(x,0,z),(x+.48*size*cos(a),size*sin(a),z-.17*h),
                    (x+.68*size*cos(a),size*sin(a),z-.26*h)],(.34,.48*size,.23),7)
        for index in range(start,len(m.vertices)):
            m.weights[index] = max(0.,(h-1-m.vertices[index].z)/h)


def goods(m):
    k, shape = m.series, m.shape
    if m.number>=48:
        dried_wares(m)
    elif k>=5 and shape in (0,1,4):
        m.turn(WOOD,(0,0),[(0,10),(1,11.5),(2,11)],16)
        basket(m,0,0,2,16,k+shape)
        for i in range(k-4):
            # Split cane stays follow the taper of the basket wall.
            h = 16*(.8+.15*((k+shape)%3))
            for side in SIDES:
                u,v = circle(12)[i+1]
                m.line(CORD,[(side*u*11,-v*11,1),(side*u*16,-v*16,h+2)],.54,6)
    elif shape==2:
        jar(m,(0,0),0,17,k)
        if k>=4:
            for s in SIDES:
                m.line(BRASS,[(s*12,0,29),(s*19,0,28),(s*18,0,21),(s*15,0,19)],1.55)
        if k%2:
            m.turn(WOOD,(0,0),[(38,3),(42,4),(43,2)])
    else:
        goods_board(m, k, shape)
    lo, hi = np.min(m.vertices, axis=0), np.max(m.vertices, axis=0)
    m.block((hi+lo)/2,(hi-lo)*(.91,.9,.97))


def goods_board(m, k, shape):
    w,d,h = sj.OBJECTS['Goods'][1][shape]
    m.box(WOOD,(0,0,1),(w,d,2))
    rim(m, BRASS if k%2 else CORD,(0,0,2.6),(w,d,1.6))
    if shape==3 and k==0:
        ledger(m,(0,0,2),.92)
    elif shape in (0,1):
        rows = 1+int(shape==1)
        cols = 1+k%3
        for j in range(rows):
            for i in range(cols):
                x,y = ((i+.5)/cols-.5)*(w-4), ((j+.5)/rows-.5)*(d-4)
                layers = 1+((i+j+k//3)%3)
                for n in range(layers):
                    size = ((w-5)/cols-1.2,(d-5)/rows-1.3,(h-2)/layers-.8)
                    bundle(m,(x,y,2.4+(h-2)*n/layers),size,(CAKE,PAPER,BLUE,SACK)[(k+j)%4])
    elif shape==4:
        tray(m,(0,0,2),11,cell(k))
        count = 2+k%4
        for i in range(count):
            x,y = circle(count)[i]
            m.turn(cell(k),(5*x,5*y),[(8,2),(10,3.3),(12+k*.45,2.4),(13+k*.45,1)],10)
        if k>=4:
            m.line(CANE,[(-10,0,6),(-10,0,17),(0,0,21),(10,0,17),(10,0,6)],.9)
    else:
        n = 2+(k+shape)%4
        if k>=4:
            for s in SIDES:
                m.box(PLANK,(s*w*.46,0,4),(2,d-3,5))
        r = (d-4)/n*.49
        for j in range(n):
            y = (j-(n-1)/2)*2.03*r
            mat = (SEAM,BLUE,STRAW,CAKE,LINEN,PLANK,RED,CANE)[k]
            m.line(mat,[(-w*.44,y,r+2),(w*.44,y,r+2)],r,16)
            for s in SIDES:
                m.line(CORD,[(s*w*.27,y,r+2),(s*(w*.27+1),y,r+2)],r+.2,16)
        if shape==5:
            for i in range(1 if k<4 else 2):
                y = 0 if k<4 else (2*i-1)*r
                m.line(mat,[(-w*.38,y,2+2.75*r),(w*.38,y,2+2.75*r)],r,16)


def chest(m, k):
    # Hinged tea chest, open enough to expose the same grade as the scale pan.
    w, d, h = 96, 57, 46
    m.box(WOOD,(0,0,3),(w,d,6))
    for i in range(4):
        z = 10+i*10
        for s in SIDES:
            m.box(PLANK,(0,s*27,z),(w,4,10))
            m.box(WOOD,(s*46,0,z),(4,d-8,10))
    for s in SIDES:
        for t in SIDES:
            m.box(BRASS,(s*45,t*28,25),(5,4,44))
        m.line(IRON,[(s*47,-10,32),(s*51,-9,25),(s*52,0,21),(s*51,9,25),(s*47,10,32)],1.3)
        m.box(BRASS,(s*28,28,44),(10,6,10))
    m.box(BRASS,(0,-30,40),(14,2,10))
    m.box(IRON,(0,-31,39),(3,1.3,5))
    if k==0:
        m.box(TEA,(0,0,23),(89,51,34),3)
        m.turn(TEA,(-9,0),[(39,25),(43,21),(45,10)],28)
        m.line(BRASS,[(12,0,39),(18,0,44)],(10,8),16)
        for i in range(54):
            u,v = cos(i*2.4),sin(i*2.4)
            r = 3+18*(i/54)**.5
            z = 45.6-.2*max(0,r-10)
            m.line(TEA,[(-9+r*u+t*v,r*v-t*u,z) for t in (-1.7,1.7)],.75,5)
        m.line(WOOD,[(16,0,43),(35,4,61)],2.3)
    else:
        for j in range(k):
            bundle(m,((j-(k-1)/2)*84/k,0,6),(82/k,45,40), (SACK,CAKE,BLUE,PAPER)[k%4])
    for j in range(5):
        m.box(WOOD,(0,28+j*2,50+j*9),(w,4,9.2))
    for s in SIDES:
        m.line(PLANK,[(s*42,26,46),(s*42,36,95)],3.2)
    m.block((0,0,23),(96,58,46))
    m.block((0,32,70),(96,9,48))


def freight(m):
    if m.number+1 in (44,45):
        from regions.shuangjin.d1 import shipyard
        shipyard.BUILDERS[m.number+1](m)
        return
    if m.number >= 40:
        from regions.shuangjin.d1 import quay_freight
        quay_freight.BUILDERS[m.number + 1](m)
        return
    k, shape = m.series, m.shape
    if shape==3 and k>=7:
        single = k==8
        undercarriage(m,93,57,19 if single else 24,single)
        deck = 39 if single else 29
        m.box(WOOD,(0,0,deck),(98,58,6))
        rim(m,PLANK,(0,0,deck+7),(98,58,10))
        for j in range(k-5):
            bundle(m,((j-(k-6)/2)*86/(k-5),0,deck+3.4),(84/(k-5),44,26+j*3),SACK)
        m.block((0,0,deck+15),(98,58,36))
        return
    if shape==0 and k<4:
        chest(m,k)
        return
    if shape==2:
        cooper(m,k)
    else:
        w,d,h = sj.OBJECTS['Freight'][1][shape]
        if shape==3 and k<5:
            m.box(WOOD,(0,0,5),(w,d,10))
            count = 2+k%2
            for j in range(count):
                for i in range(2+k//2):
                    dz = (h-10)/(2+k//2)
                    if i==1+k//2 and j==k%count:
                        continue  # missing parcel, still bound for weighing
                    bundle(m,((j+.5-count/2)*w/count,(-1)**(i+j)*2,10.4+i*dz),
                           (w/count-1,d-5,dz-.8),(SACK,BLUE,SEAM)[(i+j+k)%3])
            for s in SIDES:
                m.box(WOOD,(s*w*.31,0,-2),(8,d+6,6))
        else:
            if shape==1 and k>=4:
                strongbox(m,(w,d,h),k)
            elif shape==3:
                # Twin slatted trunks share a sled and a carry yoke.
                m.box(WOOD,(0,0,4),(w,d,8))
                for s in SIDES:
                    m.box(PLANK,(s*w*.24,0,h/2),(w*.47,d-6,h-14),3)
                    for j in range(k-2):
                        z = 12+j*(h-22)/(k-3)
                        rim(m,CORD,(s*w*.24,0,z),(w*.48,d,4))
                m.line(WOOD,[(-w*.46,0,h-4),(w*.46,0,h-4)],4)
            else:
                crate(m,(w,d,h),k)
    a,b = np.min(m.vertices,axis=0), np.max(m.vertices,axis=0)
    m.block((a+b)/2,(b-a)*(.96,.96,1))


def strongbox(m,size,k):
    w,d,h = size
    m.box(WOOD,(0,0,h*.4),(w,d,h*.8),2)
    m.box(PLANK,(0,0,h*.89),(w+3,d+3,h*.22),2)
    for side in SIDES:
        m.box(BRASS,(side*w*.41,0,h*.5),(4,d+4,h+1))
        for i in range(k-3):
            x = (i-(k-4)/2)*w*.17
            m.box(IRON,(x,side*d*.5,h*.72),(7,5,14),1.2)
            m.line(BRASS,[(x,side*d*.52,h*.69),(x,side*(d*.5+5),h*.69)],2.3)
        m.line(IRON,[(side*w*.5,-11,h*.5),(side*(w*.5+4),-9,h*.34),
                     (side*(w*.5+4),9,h*.34),(side*w*.5,11,h*.5)],1.6)


def crate(m, size, k):
    w,d,h = size
    count = 3+k%4
    m.box((SACK,PLANK,BLUE)[k%3],(0,0,h/2),(w-6,d-6,h-5),3)
    for s in SIDES:
        for t in SIDES:
            m.box(WOOD,(s*(w/2-3),t*(d/2-3),h/2),(6,6,h))
        for i in range(count):
            z = 5+(i+.5)*(h-10)/count
            m.box(WOOD,(0,s*(d/2-2),z),(w-12,4,(h-10)/count-1.2))
        if k%2:
            m.line(BRASS,[(-w/2,s*d/2,4),(w/2,s*d/2,h-4)],2.5)
        m.box(PLANK,(0,0,h/2+s*(h-5)/2),(w,d,5))
        rim(m, IRON if k>=4 else CORD,(0,0,h/2+s*(h-12)/2),(w+2,d+2,4))
    if k>=4:
        for j in range(k-3):
            m.box(CORD,((j-(k-4)/2)*w/5,0,h/2),(2,d+6,h+2))


def cooper(m, k):
    # Pickle barrels, lidded tea hampers and woven shipping drums.
    n = 12+2*(k%4)
    belly = 28+k%3
    m.turn(WOOD if k<4 else WICKER,(0,0),[(0,22),(4,23),(40,belly),(74,25),(80,24)],n)
    for j in range(3+k%4):
        z = 5+68*j/(2+k%4)
        r = 23+(belly-23)*(z-4)/36 if z<40 else belly-(belly-25)*(z-40)/34
        m.turn(IRON if k<4 else CORD,(0,0),[(z,r+1.2),(z+3,r+1.2)],n)
    m.turn(PLANK,(0,0),[(79,25),(82,25),(83,23)],n)
    m.box(WOOD,(0,0,85),(38,5,4))
    if k>=4:
        for u,v in circle(4+k%3):
            m.line(STRAW,[(23*u,23*v,2),(belly*u,belly*v,39),(25*u,25*v,81)],1.6)


def fishing(m):
    k, shape = m.series, m.shape
    if shape==0:
        net_frame(m,k)
        return
    if shape==1:
        # Fish traps: a tapered woven throat, split cane ribs and bound hoops.
        r = 6+2*k
        for u,v in circle(14+k):
            m.line(CANE,[(15*u,15*v,0),(20*u,20*v,22),(17*u,17*v,64),(r*u,r*v,89)],.92)
        for z,rad in ((2,15.7),(22,20),(63,17),(89,r)):
            m.turn(CORD,(0,0),[(z,rad+1),(z+2,rad+1),(z+2,rad-1),(z+.1,rad-1)])
        m.turn(WICKER,(0,0),[(0,15),(22,19.6),(63,16.7),(88,r),(88,r-1),(69,3)])
        m.box(WOOD,(0,0,3),(32,5,6))
        if k%2:
            m.line(CORD,[(-16,0,62),(-20,0,88),(0,0,99),(20,0,88),(16,0,62)],1.3)
    elif shape==2:
        # Bundled sweeps, a paired paddle, or spar stock awaiting repair.
        for j in range(1+k%3):
            y = (j-k%3/2)*8
            m.line(WOOD,[(-85,y,4),(43,y,4),(83,y,4)],(3,3.8,2.7),12)
            if k<3:
                m.line(PLANK,[(33,y,4),(52,y,4),(81,y,4)],(3,6,5),8)
            for i in range(2+k//3):
                x = -71+i*31
                m.line(CORD,[(x,y,4),(x+7,y,4)],4.25)
        for s in SIDES:
            m.box(CANE,(s*40,0,-1),(9,23,4))
    else:
        m.box(WOOD, (0,0,3), (64,42,6))
        for s in SIDES:
            m.box(PLANK,(s*24,0,17),(4,8,27))
        if k<3:
            m.line(WOOD,[(-34,0,20),(34,0,20)],5,16)
            for j in range(2+k):
                x = (j-(1+k)/2)*38/(2+k)
                m.line(CORD,[(x-16/(2+k),0,20),(x+16/(2+k),0,20)],12-j,24)
        else:
            for s in SIDES:
                m.box(IRON,(s*24,0,29),(5,9,4))
            for j in range(k-1):
                path = [(28*u,17*v,8+4*(j+i/24)) for i,(u,v) in enumerate(circle(24)+[(1,0)])]
                m.line(STRAW,path,2.2)
    a,b = np.min(m.vertices,axis=0),np.max(m.vertices,axis=0)
    m.block((a+b)/2,(b-a)*(.88,.89,.96))


def net_frame(m,k):
    m.box(PLANK,(0,0,3),(84,58,6))
    m.block((0,0,4),(84,58,8))
    for s in SIDES:
        m.box(WOOD,(s*38,0,26),(5,6,52))
        m.block((s*38,0,26),(5,6,52))
        m.line(WOOD,[(s*38,-24,3),(s*38,0,38)],2)
    m.line(WOOD,[(-44,0,48),(44,0,48)],2.2)
    count = 7+k
    for j in range(count+1):
        x = 72*(j/count-.5)
        m.line(CORD,[(x,0,49),(x,8,27),(x,25,7)],.53)
        if j%3==0:
            m.line(CANE,[(x-2,0,48),(x+2,0,48)],3.2,10)
    for j in range(6+k):
        t = j/(5+k)
        y = 16*t if t<.5 else 34*t-9
        m.line(CORD,[(-36,y,49-42*t),(36,y,49-42*t)],.51)
    if k%2:
        tray(m,(0,-15,6),13,STRAW)
    m.block((0,7,27),(75,12,42))


def amenity(m):
    k, shape = m.series, m.shape
    if shape<2:
        trestle(m,sj.OBJECTS['Amenity'][1][shape],k)
        if shape==0:  # public benches with through pegs or braced ends
            for s in SIDES:
                for j in range(k+1):
                    m.line(BRASS,[(s*65,-13+j*6,42),(s*65,-13+j*6,45)],1.9)
        else:
            # Returned apron and shaped corbels frame the tea-service drawers.
            for side in SIDES:
                m.box(WOOD,(0,side*28,74),(87,5,6))
                for end in SIDES:
                    x = end*40
                    m.line(PLANK,[(x,side*24,51),(x-end*5,side*24,66),
                                  (x-end*17,side*24,76)],(3,5,4))
            for j in range(1+k):
                x = (j-k/2)*76/(1+k)
                m.box(WOOD,(x,-25,58),(73/(1+k),10,36))
                m.line(BRASS,[(x,-30,57),(x,-33,57)],2.5)
    elif shape==2:
        # Mooring stations and a notice pillar with bound cap.
        m.box(STONE,(0,0,11),(60,60,22),3)
        m.turn(WOOD,(0,0),[(18,20),(26,21),(29,16),(87,14),(93,21),(100,20),(105,13)],8+k*2)
        for i in range(2+k):
            m.turn(STRAW,(0,0),[(38+6*i,17.5),(43+6*i,17.5)],18)
        if k%2:
            m.line(WOOD,[(-30,0,78),(30,0,78)],5)
        m.block((0,0,11),(58,58,22))
        m.block((0,0,62),(33,33,85))
    else:
        m.turn(STONE,(0,0),[(0,39),(8,41),(11,33),(56,43),(63,46),(67,46),(67,38),(24,32)],8+4*k)
        m.line(WOOD,[(-46,0,65),(45,0,65)],4)
        for j in range(k+1):
            x = (j-k/2)*56/(k+1)
            m.line(CORD,[(x,0,65),(x+3,0,65)],5)
        m.turn(CANE,(0,0),[(4,41),(7,42)],8+4*k)
        m.block((0,0,33),(76,76,66))


def sign(m):
    if 57 <= m.number+1 <= 62:
        from regions.shuangjin.d4 import shop_boards
        shop_boards.build(m, sys.modules[__name__])
        return
    if 52 <= m.number+1 <= 56:
        from regions.shuangjin.d3 import rim_signs
        rim_signs.build(m, sys.modules[__name__])
        return
    from regions.shuangjin.d1 import keel_marks
    from regions.shuangjin.d2 import cartway_signs

    if m.row['id'] in keel_marks.BUILDERS:
        return keel_marks.BUILDERS[m.row['id']](m)
    if m.row['id'] in cartway_signs.BUILDERS:
        return cartway_signs.BUILDERS[m.row['id']](m)
    if m.row['id']=='SM_Trade_Sign_43':
        from regions.shuangjin.d2.cartway import shade
        return shade(m)
    k, shape = m.series, m.shape
    w,d,h = sj.OBJECTS['Sign'][1][shape]
    # Double-faced, not mirrored. Paper, flax, indigo and painted wood.
    glyphs = ((0,1,2,3,4,5), (6,7,8,9,10,11), (8,9,10,11,0,1),
              (12,13,14,15,4,2), (3,5,0,1,2,4))[shape]
    glyph = cell(glyphs[k%len(glyphs)],3)
    if k>=6:
        # Paired bronze pendants and split bamboo end weights.
        for side in SIDES:
            x = side*(w*.5-4)
            m.line(CORD,[(x,0,h-10),(x,0,h*.44)],.84)
            for j in range(k-5):
                z = h*.44+4*j
                m.turn(BRASS,(x,0),[(z,1.4),(z+2,2.6),(z+3.5,1.5)],8)
    m.box(WOOD,(0,0,h-10),(w,d*.64,6))
    for s in SIDES:
        m.line(CORD,[(s*w*.27,0,h-9),(0,0,h-1)],1.15)
        m.box(BRASS,(s*(w/2-3),0,h-10),(4,d,7))
    if m.row['fabric']:
        for x in (-.34*w,0,.34*w):
            m.box(CANE,(x,0,h-11),(5,d*.8,10))
        for t in SIDES:
            def curtain(u,v):
                x = -t*w*.43*(2*u-1)
                return x, t*.21+v*d*.28*sin((3+k)*pi*x/w+v), h-11-v*(h-11-5*cos(2*pi*u*(1+k%3)))
            m.grid(glyph,(20,12),lambda u,v: curtain(u,v*.49+.12),lambda u,v: (v*.49+.12)**1.6)
            for low,span in ((0,.12),(.61,.39)):
                m.grid((BLUE,SEAM,SACK)[k%3],(20,5),lambda u,v: curtain(u,low+v*span),
                       lambda u,v: (low+v*span)**1.6)
    else:
        m.box(PLANK,(0,0,h/2-6),(w-6,d*.55,h-12))
        a = min(w-14,h-21)
        for t in SIDES:
            # Keep 客棧 together, even on the reverse.
            marks = (glyphs[k%len(glyphs)],)
            if shape==1:
                marks = ((6,7),(3,9),(8,9),(10,11),(0,9),(1,9),(2,9),(4,9),(5,9))[k]
            for j,mark in enumerate(marks):
                center = ((len(marks)-1)/2-j)*a*1.04
                m.grid(cell(mark,3),(1,1),lambda u,v: (t*(center+(.5-u)*a),t*d*.28,(h-12)/2+(.5-v)*a))
            for j in range(1+k%3):
                x = t*(w/2-7-j*4)
                m.box(BRASS,(x,0,h/2-6),(1.6,d*.62,h-17-4*j))
            m.box(WOOD,(0,0,(h-12)/2+t*(h-15)/2),(w,d*.76,4))
        if k>=3:
            m.box(IRON,(0,0,1),(a*.65,d*.8,4))
    m.block((0,0,h/2),(w*.93,d*.6,h))


# Opaque cloth above the tea emblem on StreetDressingClamp. TradeClamp's
# similar blue swatch is rigid and one-sided, even on a moving prop.
INDIGO = (2,(.04,.031,.211,.185))
HEM = (2,(.573,.035,.931,.416))


def sewn_sheet(m, surface, mat, patch):
    """Cut hems, patch and running stitches into a single wind-weighted grid."""
    # Ten stitches on each side. The narrow intervals either side of the
    # alternating dashes set the thread width on the perpendicular edges.
    stitch = np.r_[0,.035,np.linspace(.055,.945,20),.965,1]
    if patch:
        left = np.r_[0,np.linspace(.022,.486,16,endpoint=False)]
        top = np.linspace(0,.515,12,endpoint=False)
        us = np.r_[left,.486+.397*stitch,np.linspace(.883,.978,5)[1:],1]
        vs = np.r_[top,.515+.292*stitch,np.linspace(.807,.98,5)[1:],1]
    else:
        us = np.r_[0,np.linspace(.022,.978,23),1]
        vs = np.r_[np.linspace(0,.98,20),1]
    rows = []
    for j,v in enumerate(vs):
        row = m.points(surface(u,v) for u in us)
        rows.append(row)
        for i,index in enumerate(row):
            m.weights[index] = v**1.6
            # Ease the thicker fabric back into the sheet at its perimeter.
            if (patch and 0<i-len(left)<len(stitch)-1 and 0<j-len(top)<len(stitch)-1):
                m.vertices[index].y -= .25
            if j and (i in (0,len(us)-1) or j==len(vs)-1):
                m.vertices[index].y -= .16

    def stock(i,j):
        if j==len(vs)-2 or i in (0,len(us)-2):
            return HEM
        if not patch:
            return mat
        x,y = i-len(left),j-len(top)
        if not (0<=x<len(stitch)-1 and 0<=y<len(stitch)-1):
            return mat
        for along,across in ((x,y),(y,x)):
            if across in (1,len(stitch)-3) and along in range(2,len(stitch)-3,2):
                return INDIGO
        return HEM

    for j in range(len(vs)-1):
        for i in range(len(us)-1):
            cloth = stock(i,j)
            a,b,c,d = cloth[1]
            corners = [(i,j),(i,j+1),(i+1,j+1),(i+1,j)]
            m.face(cloth,[rows[y][x] for x,y in corners],
                   [(a+(c-a)*us[x],1-b-(d-b)*vs[y]) for x,y in corners])


def patch_frame(m):
    """A drying length with a stitched repair and a shorter dyed sample."""
    for x in (-58,58):
        m.box(WOOD,(x,0,80),(6,7,160))
        m.box(PLANK,(x,0,5),(13,55,10))
        m.block((x,0,80),(7,8,160))
        m.block((x,0,5),(13,55,10))
        for s in SIDES:
            m.line(WOOD,[(x,s*22,7),(x,s*2,42)],2.7)
        for z in (37,40,43,145,148,151,154):
            m.turn(CORD,(x,0),[(z-1.3,4.4),(z,4.9),(z+1.3,4.5)],12)
    m.line(CANE,[(-65,0,150),(65,0,150)],3.4,16)
    m.block((0,0,150),(128,8,7))
    m.line(WOOD,[(-58,0,26),(58,0,26)],2.8)
    m.block((0,0,26),(116,6,6))
    for x in (-63,63):
        m.line(BRASS,[(x-1,0,150),(x+1,0,150)],3.9,14)

    def length(left,width,drop,mat,folds,patch):
        def face(u,v):
            fold = sin(tau*folds*u+v*1.4)+.3*sin(13*u+v*5)
            return (left+width*u+v*(.7-1.4*u),-3.7-4*sin(v*pi)+2.35*v*fold,
                    150-v*(drop+3.7*sin(pi*u)+1.6*sin(10*u)))
        sewn_sheet(m,face,mat,patch)
        # Loop the cloth over the pole. Both hanging faces share a pinned
        # crown, with no floating gap between the linen and its fastenings.
        def loop(u,v):
            return left+width*u,3.7*cos(pi*v),150+3.7*sin(pi*v)
        m.grid(mat,(18,10),loop,lambda u,v:0.)
        m.grid(mat,(18,4),lambda u,v:(left+width*(1-u),3.7+.55*v,150-18*v),
               lambda u,v:v*.06)
        for u in (.11,.88):
            x = left+width*u
            m.box(WOOD,(x,0,151),(2.7,9.8,9),.6)
            m.box(CORD,(x,0,152),(3.1,10.1,1.5),.22)

    length(-51,65,110,LINEN,4,True)
    length(18,33,81,INDIGO,2,False)


def dye_rack(m):
    """Unwind the blue bolt over the cutting lip beside two tied remnants."""
    blue = (1,(.261,.758,.489,.839))
    trestle(m,(86,55,43),1)
    for s in SIDES:
        x = s*38
        m.box(WOOD,(x,15,73),(6,8,62))
        m.block((x,15,73),(6,8,62))
        m.line(WOOD,[(x,-13,42),(x,14,68)],2.6)
        m.box(BRASS,(x,15,96),(6.7,8.5,4),.45)
    m.box(PLANK,(0,18,101),(87,11,5))
    m.block((0,18,101),(87,11,5))
    m.line(CANE,[(-44,14,84),(44,14,84)],2.6,12)
    m.line(blue,[(-33,14,84),(3,14,84)],9.3,32)
    m.block((-15,14,84),(36,18,18))
    for x in (-34,4):
        m.line(PLANK,[(x-1,14,84),(x+1,14,84)],10.3,24)
    for x,mat in ((11,CORD),(20,LINEN),(29,blue)):
        m.line(mat,[(x-3.5,14,84),(x+3.5,14,84)],6.2,16)
        for s in SIDES:
            m.line(CANE,[(x+s*3.6,14,84),(x+s*4.2,14,84)],7,16)

    # A tangent over the roller, the run to the worktop, a soft return
    # over its front edge and an uneven last handspan hanging free.
    profile = [(14+9.8*cos(a),84+9.8*sin(a)) for a in np.linspace(pi/2,2.79,10)]
    profile[0] = (14,93.1)  # tack the leading edge into the bolt
    profile += [(4,82),(-1,68),(-9,52),(-13,46),(-16,44.4),(-21,44.1),
                (-26,44.1),(-28.4,43),(-29.2,40),(-29.7,32),(-30,23)]
    # Follow the local normal around both bends. A fixed offset would
    # collapse the two faces where the bolt changes from vertical to flat.
    distances = np.r_[0,np.cumsum(np.linalg.norm(np.diff(profile,axis=0),axis=1))]
    distances /= distances[-1]
    tangents = [Vector(t).normalized() for t in np.gradient(profile,axis=0)]
    def point(u,i,depth):
        y,z = profile[i]
        tangent = tangents[i]
        y += depth*tangent.y
        z -= depth*tangent.x
        waviness = sin(4*pi*u+2*i/(len(profile)-1))
        free = max(0,(i-len(profile)+4)/3)
        return (-32+34*u,y-.7*waviness*free,z+.26*waviness+free*(1.4*cos(5*u)-1))
    m.shell(blue,22,distances,lambda u,i,side: point(u,i,.12*(side-1)))
    # Fold the heavier selvedges around both sides of the indigo.
    selvedge = (2,(.265,.21,.483,.213))
    for u in (.02,.95):
        m.shell(selvedge,1,distances,lambda a,i,side: point(u+.032*a,i,.28*side-.12))
    for x,y,h,r,mat in ((13,-9,30,7,LINEN),(28,-4,24,6.7,blue)):
        m.turn(mat,(x,y),[(43,r-.7),(44,r),(42+h,r),(43+h,r-.5),(43+h,2),(40+h,2)],22)
        m.turn(CANE,(x,y),[(40+h,1.9),(44+h,1.9),(44+h,1.1),(40+h,1.1)],12)
        for i in (-1,1):
            z = 43+h*.46+i
            m.turn(CORD,(x,y),[(z-.65,r+.1),(z,r+.45),(z+.65,r+.1)],20)
        m.block((x,y,43+h/2),(2*r,2*r,h))


def domestic(m):
    if m.row['id']=='SM_Trade_Domestic_29':
        from regions.shuangjin.d2.cartway import soaking_tub
        return soaking_tub(m)
    if m.number==2:
        return patch_frame(m)
    if m.number==5:
        return dye_rack(m)
    k, shape = m.series, m.shape
    if shape==2:
        for s in SIDES:
            m.box(WOOD,(s*58,0,80),(6,7,160))
            m.box(PLANK,(s*58,0,5),(13,55,10))
            m.line(WOOD,[(s*58,-23,7),(s*58,0,44)],3)
            m.block((s*58,0,80),(7,8,160))
            m.block((s*58,0,5),(13,55,10))
        m.line(CANE,[(-65,0,150),(65,0,150)],3.4,12)
        m.block((0,0,150),(128,8,7))
        count = 2+k%3
        for j in range(count):
            x = 104*((j+.5)/count-.5)
            drape(m,(LINEN,BLUE,SEAM)[(j+k)%3],(x,0,150),(96/count,62+12*((j+k)%5)),3+j%2)
            for s in SIDES:
                m.box(WOOD,(x+s*35/count,0,150),(2,8,9))
        if k>2:
            tray(m,(15,0,0),22,SACK)
            m.block((15,0,7),(40,40,14))
    elif shape==1:
        trestle(m,(86,55,43),k)
        for s in SIDES:
            m.box(WOOD,(s*38,20,71),(5,6,66))
        for j in range(1+k%3):
            z = 100-j*18
            m.box(PLANK,(0,20,z),(88,7,6))
            if k>=3:
                m.box(CANE,(0,9,z),(72,20,4))
        bundle(m,(0,-7,43.4),(53,26,12),SEAM)
        if k>=6:
            # Sewing station: pegged thread spindles on the high shelf.
            for i in range(6):
                x = (i-2.5)*11
                m.turn(WOOD,(x,9),[(102,3),(104,3),(105,1),(116,1)],10)
                m.turn(BLUE if i%2 else CORD,(x,9),[(104,2),(111+i%3,2)],10)
        m.block((0,20,72),(80,7,62))
    else:
        basin(m,k,shape)


def basin(m, k, shape):
    r = 30 if not shape else 22
    m.turn(WICKER if k%2 else PLANK,(0,0),[(0,r*.7),(3,r*.78),(33,r),(36,r),(36,r-3),(6,r*.7)],16+2*k)
    for z in (7,29):
        a = r*(.78+(z-3)*.22/30)
        m.turn(IRON if k%2 else CORD,(0,0),[(z,a+1),(z+3,a+1.5),(z+3,a-1),(z+.1,a-1)])
    for s in SIDES:
        m.line(WOOD,[(s*(r-1),0,32),(s*(r+3),0,45),(s*(r-4),0,45)],2)
    if shape:
        for j in range(2+k%3):
            m.line(CANE,[(-10+j*6,0,7),(-14+j*8,0,47+j*5)],(2,4),12)
    else:
        for i in range(1+k%3):
            bundle(m,(0,0,6.4+i*12),(31,24,11.2),(LINEN,BLUE,SEAM)[i])
    m.block((0,0,18),(r*1.75,r*1.75,36))


def spray(m, base, height, spread):
    # Individual cupped leaves, no crossed alpha cards. The central vein
    # continues the woody branch and the free blade bends above the pot.
    x,y,z = base
    k = m.series
    lean = .25*spread*sin(x+2*k)
    m.line(WOOD,[base,(x-lean*.35,y,z+.54*height),(x+lean,y,z+height)],(2,1.5,.65))
    for i in range(7+k):
        ang = 2.4*i+k
        u,v = cos(ang),sin(ang)
        t = .35+.62*i/(6+k)
        root = Vector((x+lean*(max(0,t-.54)*3.37-.35*min(t/.54,1)),y,z+t*height))
        along, across = Vector((u,v,0)), Vector((-v,u,0))
        end = root + along*(spread*.43) + Vector((0,0,height*.06))
        m.line(CANE,[root,end],(.86,.47),6)
        # Alternate short and long fans on the culm. A single pair per
        # joint left a twig silhouette against the pale court wall.
        for j in range(5):
            origin = root.lerp(end, .43+.14*j)
            theta = (-1 if j%2 else 1)*(1.12-.24*j)
            arm = along*cos(theta)+across*sin(theta)
            width = across*cos(theta)-along*sin(theta)
            def leaf(a,b):
                tip = origin + arm*spread*b*(.7+.12*sin(i+2*j))
                arc = .21*sin(pi*b*(1+k*.08))+.15*b*(j-1)
                return tip + width*((a-.5)*spread*(.018+.32*sin(pi*b))) + Vector((0,0,spread*arc))
            m.grid(GREEN if (i+j)%5 else BEAN,(2,5),leaf,lambda a,b: b*.72)


def garden(m):
    k, shape = m.series, m.shape
    w,d,h = sj.OBJECTS['Garden'][1][shape]
    high = (28,43,51,38)[shape]
    if shape in (1,3):
        for s in SIDES:
            m.box(STONE,(s*w*.31,0,6),(w*.21,d*.72,12),3)
        m.box(PLANK if k%2 else STONE,(0,0,high/2+5),(w-8,d-6,high-10),2)
        rim(m, WOOD,(0,0,high),(w,d,6))
    else:
        r = w*.47
        m.turn(STONE if k%2 else BRASS,(0,0),[(0,r*.6),(5,r*.67),(high-7,r*.9),(high-5,r),(high,r)],8+4*k)
        m.turn(IRON,(0,0),[(high-6,r),(high-4,r*1.03)],8+4*k)
    if shape in (1,3):
        for side in SIDES:
            m.box(STONE,(0,side*(d/2-3),high-8),(w-6,5,5))
            for end in SIDES:
                m.box(WOOD,(end*(w/2-8),side*(d/2-3),high*.64),(5,6,high*.68))
        m.box(TEA,(0,0,high),(w-10,d-11,2))
    else:
        m.turn(TEA,(0,0),[(high-.5,d*.39),(high+1,d*.36)])
    count = (2,3,2,4)[shape]+k%2
    for j in range(count):
        x = w*.66*((j+.5)/count-.5)
        spray(m,(x,0,high), (h-high)*(1-.14*((k+j)%3)), d*(.37+.04*(k%3)))
    m.block((0,0,high/2),(w*.83,d*.85,high))
    if shape==2:
        m.block((0,0,high+27),(9,9,55))


def votive_stand(m):
    """Roofed paper and wish-tablet stand, with a recessed writing shelf."""
    tablets = m.series==1
    m.box(STONE,(0,0,7),(64,64,14),2.3)
    m.box(STONE,(0,1,16),(58,48,7),1.4)
    m.box(WOOD,(0,6,36),(47,26,38),1.4)
    for s in SIDES:
        m.box(PLANK,(s*11,-7,36),(21,2,28),.5)
        m.line(BRASS,[(s*4,y,39) for y in (-7,-10,-11)],(2,2,1.5))
        m.box(WOOD,(s*24,5,64),(5,9,93),.7)
        m.box(BRASS,(s*24,5,23),(6,10,8),.5)
        m.line(WOOD,[(s*23,4,38),(s*23,-21,54)],2,8)
        m.box(WOOD,(s*24,2,106),(8,37,10),.8)
        m.box(WOOD,(s*24,0,114),(7,9,10),.65)
    m.box(WOOD,(0,15,81),(45,4,56),1)
    m.box(PLANK,(0,0,56),(59,50,6),.9)
    for level in range(2):
        z = 102-22*level
        m.line(BRASS,[(-26,0,z),(26,0,z)],1.25,10)
        for j in range(5):
            if (j==3 and level==1) or (not tablets and level==0 and not j):
                continue
            x = (j-2)*8.3
            y = -2.6+sin(j*53+level)
            bottom = z-19+sin(j*17-level)
            m.line(CORD,[(x,1,z-8),(x,0,z+1),(x,y,z-4)],.48,6)
            stock = (CANE if (j+level)%3 else PLANK) if tablets else PAPER
            m.box(stock,(x,y,(bottom+z-4)/2),(6.8,1.1,z-4-bottom),.36)
            m.box(RED,(x,y-.66,bottom+2),(3.4,.7,2.5),.2)
            m.box(CORD,(x,y-.5,z-5),(1.5,1.6,2),.45)
            if tablets:
                m.line(BRASS,[(x,y,t) for t in (bottom-3,bottom+.4)],.65)
    for j in range(3):
        m.box(PAPER if j%2==0 else SEAM,(-9+j*.8,-14,59.6+1.1*j),(19,12,1.2),.3)
    m.turn(BRASS,(15,-14),[(59,5),(60,6),(63,7),(63,6),(61,5)],16)
    m.turn(RED,(15,-14),[(61,4.9),(62,5.5)],16)
    # Project the two slopes over the votive slips. Raised ribs break the
    # sun along each verge, with a red binding at the ends of the ridge.
    for s in SIDES:
        for j in range(8):
            x = (j-3.5)*8
            m.loft(WOOD,[[(x+u,y,h+v) for u,v in
                          ((-4*s,0),(4*s,0),(4*s,-3),(-4*s,-3))]
                         for y,h in ((0,122),(s*15,114),(s*27,110))])
            m.line(PLANK,[(x,0,122),(x,s*15,114),(x,s*27,110)],1.35)
        m.line(RED,[(s*25,0,122),(s*30,0,122)],4.1,12)
    m.line(WOOD,[(-32,0,122),(32,0,122)],3.7,12)
    m.block((0,0,9),(62,62,18))
    m.block((0,4,62),(52,28,102))
    m.block((0,0,56),(58,50,6))


def ritual(m):
    k, shape = m.series, m.shape
    if shape==0 and k in (0,1):
        return votive_stand(m)
    if shape==1:
        trestle(m,(95,55,55),k)
        for i in range(2+k):
            x = 78*((i+.5)/(2+k)-.5)
            tray(m,(x,-7,55),34/(2+k),RED if i%2 else RICE)
        for s in SIDES:
            m.box(WOOD,(s*39,20,74),(5,5,42))
        m.box(BRASS,(0,20,94),(93,8,5))
        m.block((0,20,75),(83,6,40))
    elif shape==0:
        m.box(STONE,(0,0,8),(63,63,16),3)
        m.box(WOOD,(0,0,64),(42,20,96),3)
        m.box(PLANK,(0,0,68),(29,23,73))
        for j in range(k+1):
            m.box(BRASS,(0,0,35+14*j),(34,25,2.5))
        for i in range(2+k%2):
            m.box(WOOD,(0,0,111+i*7),(63-11*i,42-i*6,7),2)
        m.block((0,0,8),(62,62,16))
        m.block((0,0,70),(45,24,110))
    else:
        censer(m,k,shape)


def censer(m,k,shape):
    r = 28 if shape==3 else 18
    for u,v in circle(3+k):
        m.line(BRASS,[(r*.72*u,r*.72*v,2),(r*.49*u,r*.49*v,29)],(3,4))
    m.turn(BRASS,(0,0),[(25,r*.46),(28,r*.75),(38,r),(45,r),(52,.86*r),(55,r),(58,r),(58,.83*r),(50,.74*r)],24)
    m.turn(CAKE,(0,0),[(51,r*.77),(55,.84*r)])
    for i in range(3+2*k):
        x = (i-k-1)*2.4
        m.line(WOOD,[(x,0,53),(x*1.2,0,84+sin(i)*6)],.57)
    if shape==3:
        for s in SIDES:
            m.line(BRASS,[(s*25,0,41),(s*35,0,42),(s*33,0,66),(s*23,0,56)],2.6)
    m.block((0,0,29),(1.62*r,1.62*r,58))


def silk_lamp(m, x, top, height, radius, ribs):
    """A curved oiled-paper jacket divided into four non-mirrored panels."""
    bottom = top-height
    profile = ((0,.47),(.055,.79),(.16,.95),(.33,1),(.67,1),(.84,.95),(.945,.79),(1,.47))
    for j in range(4):
        def paper(u,v):
            t,r = profile[round(v*(len(profile)-1))]
            a = (j+u)*pi/2
            return x+radius*r*cos(a),radius*r*sin(a),top-t*height
        m.grid(PARCHMENT,(5,len(profile)-1),paper)
    for a,b in circle(ribs):
        m.line(DARK,[(x+radius*r*a,radius*r*b,top-t*height) for t,r in profile],.48,5)
    for z in (top,bottom):
        m.turn(PATINA,(x,0),[(z-1,.46*radius),(z,.55*radius),(z+1,.48*radius)],12)
    m.turn(DARK,(x,0),[(bottom-5,radius*.26),(bottom-1,radius*.34)],10)
    for i in range(3):
        m.line(PATINA,[(x+i-1,0,bottom-4),(x+2*(i-1),0,bottom-10)],(.72,.48),5)


def garland(m):
    w,d,h = m.row['spanCm']
    n = 7+m.shape
    length = (43,45,49,51)[m.shape]
    drop = h-length-18
    def cable(u):
        # Centreline samples and pendant hangers share the same catenary.
        sag = drop*(cosh(1.1)-cosh(2.2*(u-.5)))/(cosh(1.1)-1)
        return ((w-2)*(u-.5),0,-1-sag)
    m.line(DARK,[cable(j/(4*n)) for j in range(4*n+1)],1,8)
    for j in range(n):
        u = (j+.5)/n
        x,_,z = cable(u)
        factor = 1 if j%2==n//2%2 else .96
        r = (d/2-.48)*factor
        start = len(m.vertices)
        m.line(PATINA,[(x,0,z),(x,0,z-8)],.95,6)
        silk_lamp(m,x,z-7,length,r,4 if n>9 else 8)
        for index in range(start,len(m.vertices)):
            m.weights[index] = min(1,max(0,(z-m.vertices[index].z)/(length+17)))
        m.block((x,0,z-7-length/2),(r*1.9,r*1.9,length))


def lantern(m):
    k = m.shape
    street = m.row['category']=='StreetLantern'
    w,d,h = m.row['spanCm']
    if m.series:
        length = h-(18 if street else 16)
        silk_lamp(m,0,h-6,length,min(w,d)/2,8+4*k)
        m.turn(PATINA,(0,0),[(h-7,3),(h-2,2),(h,4)])
        if not street:
            m.turn(DARK,(0,0),[(0,w*.43),(3,w*.4),(11,3)])
        m.block((0,0,h/2),(w*.95,d*.95,h))
        return
    bottom = (.09,.15,.07,.19)[k]*h
    top = h*(.83 if street else .94)
    post = .049*min(w,d)
    for s in SIDES:
        for t in SIDES:
            x,y = s*(w*.45),t*(d*.45)
            m.box(DARK,(x,y,top/2),(post,post,top),.38)
            m.box(PATINA,(x,y,bottom*.47),(post*1.23,post*1.23,bottom*.51))
        # A separate sheet for each side keeps all four paper borders aligned.
        m.grid(PARCHMENT,(1,1),lambda u,v: ((.5-u)*w*.9*s,s*d*.45,top-v*(top-bottom)))
        m.grid(PARCHMENT,(1,1),lambda u,v: (s*w*.45,(u-.5)*d*.9*s,top-v*(top-bottom)))
        for i in range(k):
            x = ((i+.5)/k-.5)*w*.71
            m.box(DARK,(x,s*d*.45,(bottom+top)/2),(post*.55,post*.7,top-bottom),.2)
    for z in (bottom, top):
        m.box(DARK,(0,0,z),(w,d,post*1.36))
        rim(m,PATINA,(0,0,z+post*.58),(w+.3,d+.3,post*.38))
    if k in (1,3):
        rim(m,DARK,(0,0,top-(top-bottom)*.22),(w*.94,d*.94,post*.84))
    if street:
        # Horizontal cleat bears on the registration beam, with a paired
        # knee, hanging bail and pierced ferrules instead of a point contact.
        m.box(DARK,(0,0,h-1.8),(w*.88,7,3.6),.65)
        for s in SIDES:
            m.line(PATINA,[(s*w*.28,0,top),(0,0,h-3)],post*.51)
            m.line(DARK,[(s*w*.34,0,h-2),(s*w*.22,0,h-6),(s*w*.08,0,h-6)],1.45)
            m.box(PATINA,(s*w*.36,0,h-2),(3,7.3,4))
            for t in SIDES:
                m.box(DARK,(s*w*.45,t*d*.45,top-3),(post*1.45,post*1.45,7))
                m.box(PATINA,(s*w*.45,t*d*.45,bottom+3),(post*1.22,post*1.22,6))
        # Expose the luminous paper underside to a street-height observer.
        m.grid(PARCHMENT,(1,1),lambda u,v: ((.5-u)*w*.75,(.5-v)*d*.75,bottom-post*.7))
        m.turn(PATINA,(0,0),[(top,w*.25),(top+3,w*.19),(top+4,w*.1)])
    else:
        m.box(PATINA,(0,0,bottom*.21),(w*.98,d*.98,bottom*.41))
        m.turn(DARK,(0,0),[(top,w*.22),(h-1,w*.14),(h,w*.09)])
    m.block((0,0,top/2),(w*.95,d*.95,top))


def fire(m):
    k = m.shape
    beacon = m.row['category']=='SignalBeacon'
    w,d,h = m.row['spanCm']
    z = h*(.26 if beacon else .52)
    for s in SIDES:
        for t in SIDES:
            m.box(DARK,(s*w*.34,t*d*.34,z*.28),(w*.14,d*.14,z*.56),2.5)
    m.box(DARK,(0,0,z*.65),(w,d,z*.42),3)
    rim(m,PATINA,(0,0,z*.83),(w+1,d+1,w*.048))
    rim(m,DARK,(0,0,z),(w*.97,d*.97,w*.1))
    m.box(COAL,(0,0,z*.94),(w*.82,d*.82,z*.23))
    for i in range(-2,3):
        for j in range(-2,3):
            x,y = w*.145*i,d*.14*j
            a = (1+.22*sin(17*i+4*j))*min(w,d)*.09
            m.turn(COAL,(x,y),[(z,a),(z+a*.72,a*.85),(z+1.3*a,a*.49)],7)
    r = .063*min(w,d)
    for row in range(1+k%3):
        for s in SIDES:
            a,b = w*.33,d*.16*s
            p = z+1.8*r+row*1.94*r
            if row%2:
                m.line(DARK,[(s*w*.16,-d*.34,p),(s*w*.15,d*.33,p)],r,12)
            else:
                m.line(DARK,[(-a,b,p),(a,b*.8,p)],r,12)
            m.line(COAL,[(s*w*.31,-b,z+1.8*r),(s*w*.32,-b,z+1.8*r)],r*1.04,12)
    if beacon:
        # The pier signal is viewed *through* from the berth. Replace the
        # tall barred box with a low flared bronze brazier and open bail.
        r = min(w,d)*.49
        m.turn(PATINA,(0,0),[(z-4,r*.75),(z+21,r),(z+25,r),(z+25,r-4),(z,r*.72)],16)
        for s in SIDES:
            x = s*r*.87
            m.line(DARK,[(x,0,z+12),(x*1.08,0,z+39),(x*.93,0,z+45),
                         (x*.63,0,z+36)],4.2)
        # Tapered open bronze bail with a pierced crown and chased collars.
        m.line(PATINA,[(r*.89*cos(i*pi/24),0,z+20+(h-z-35)*sin(i*pi/24))
                       for i in range(25)],tuple(2.1+1.3*cos(i*pi/24)**2 for i in range(25)),10)
        m.line(PATINA,[(7*cos(i*pi/12),0,h-8+7*sin(i*pi/12)) for i in range(25)],1.2,8)
        for side in SIDES:
            for level in (29,37):
                m.turn(PATINA,(side*r*.89,0),[(z+level,6),(z+level+3,5)],12)
    elif k==3:
        cage(m, (w,d,h), z, k)
    m.block((0,0,z*.66),(w,d,z*1.32))


def cage(m, size, z, k):
    w,d,h = size
    t = w*.034
    top = h-t
    for s in SIDES:
        for j in range(4+k):
            u = j/(3+k)-.5
            m.box(PATINA,(u*w*.9,s*d*.45,(top+z)/2),(t,t,top-z))
            if j not in (0,3+k):
                m.box(DARK,(s*w*.45,u*d*.9,(top+z)/2),(t,t,top-z))
        for y in SIDES:
            m.block((s*w*.45,y*d*.45,(top+z)/2),(t,t,top-z))
    for i in range(2+k%2):
        rim(m,PATINA,(0,0,top-(top-z)*.46*i),(w*.98,d*.98,t*1.4))
    m.block((0,0,top),(w,d,t))


def crest_work(m):
    from regions.shuangjin.d6.crest_work import craft
    craft(m)


def south_orchard(m):
    from regions.shuangjin.d5.orchard import craft
    craft(m)


def silk_banner(m):
    from regions.shuangjin.d5.silk_banners import craft
    craft(m)


def shipyard(m):
    from regions.shuangjin.d1 import shipyard_stocks, stocks_lifting, stocks_work
    parts = (shipyard_stocks.hull, stocks_lifting.hoists, stocks_work.stage, stocks_work.awning,
             stocks_work.plane_bench, stocks_work.baulks, stocks_work.net_rack, stocks_work.anchor)
    parts[m.number](m)


def wharf_garden(m):
    from regions.shuangjin.d1.wharf_gardens import wharf_garden as furnish
    furnish(m)


def quayside(m):
    from regions.shuangjin.d1.cargo_work import cargo
    cargo(m)


def net_loft(m):
    from regions.shuangjin.d1.drying_racks import make
    make(m)


def quay_shop(m):
    from regions.shuangjin.d1.quay_shops import make
    make(m)


BUILDERS = dict(Shipyard=shipyard, WharfGarden=wharf_garden, Quayside=quayside,
                QuayShop=quay_shop, NetLoft=net_loft,
                CrestWork=crest_work, CrestSign=crest_work, SilkBanner=silk_banner,
                Persimmon=south_orchard, Orchard=south_orchard, Harvest=south_orchard,
                Stall=stall, Goods=goods, Freight=freight, Fishing=fishing, Amenity=amenity,
                Sign=sign, Domestic=domestic, Garden=garden, Ritual=ritual, StreetLantern=lantern,
                InteriorLamp=lantern, LanternGarland=garland, HearthEmbers=fire, SignalBeacon=fire)


def model(row, preview=False):
    m = Craft(row)
    BUILDERS[row['category']](m)
    return m.build(preview)


def export(rows, only=None):
    for folder in ('Props','Lighting'):
        path = MESHES / folder
        if path.resolve() != path or any(p.is_symlink() for p in path.glob('*')):
            raise ValueError('linked output directory or mesh')
    expected = {sj.ROOT / row['mesh'] for row in rows}
    existing = {p for folder in ('Props','Lighting') for p in (MESHES/folder).rglob('*.fbx')}
    if existing-expected:
        raise ValueError('unexpected FBX in trade or lighting inventory')
    if only:
        selected = {row['id'] for row in rows}.intersection(only)
        if len(selected) != len(only):
            raise ValueError(f'unknown or duplicate trade / light IDs: {only}')
        rows = [row for row in rows if row['id'] in selected]
    triangles = []
    fbx.reset_scene_cm()
    for row in rows:
        obj = model(row)
        triangles.append(len(obj.data.loop_triangles))
        fbx.export_shuangjin_fbx(row)
        for part in list(bpy.context.scene.objects):
            mesh = part.data
            bpy.data.objects.remove(part, do_unlink=True)
            bpy.data.meshes.remove(mesh)
    print(f'Exported {len(rows)}/{len(expected)} FBXs, {sum(triangles)} triangles, max {max(triangles)}',flush=True)


SOURCES = dict(WharfTimberWrap='Waterfront/T_Waterfront_WharfTimber',
               VesselsCanvasClamp='Props/T_Props_VesselsCanvas', JoineryClamp='Detail/T_SJ_Joinery',
               BazaarClothClamp='Connectives/T_SJ_BazaarCloth', TimberWrap='Architecture/T_Arch_TimberWeathered', TradeClamp='Detail/T_SJ_Trade',
               StreetDressingClamp='Props/T_Props_StreetDressing', LetteringClamp='Detail/T_SJ_Lettering',
               CanalMasonryWrap='Waterfront/T_Waterfront_CanalMasonry', HouseholdClamp='Detail/T_SJ_Household',
               TextileClamp='Detail/T_SJ_Textile',
               LanternFixturesClamp='Lighting/T_Light_LanternFixtures', LanternEmissiveClamp='Lighting/T_Light_LanternFixtures')


def preview_stock():
    root = sj.ROOT/'Staging/Textures/Shuangjin'
    for name, source in SOURCES.items():
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        tree = mat.node_tree
        bsdf = tree.nodes.get('Principled BSDF')
        tex = tree.nodes.new('ShaderNodeTexImage')
        tex.image = bpy.data.images.load(str(root/(source+'_D.png')),check_existing=True)
        links = tree.links
        links.new(tex.outputs[0],bsdf.inputs['Base Color'])
        if name=='BazaarClothClamp':
            uv = tree.nodes.new('ShaderNodeUVMap')
            uv.uv_map = 'BazaarCloth'
            links.new(uv.outputs[0],tex.inputs['Vector'])
        if name=='StreetDressingClamp':
            links.new(tex.outputs['Alpha'],bsdf.inputs['Alpha'])
        if name=='LanternEmissiveClamp':
            mask = tree.nodes.new('ShaderNodeTexImage')
            mask.image = bpy.data.images.load(str(root/'Lighting/T_Light_LanternEmissive_MSK.png'))
            mask.image.colorspace_settings.name = 'Non-Color'
            links.new(mask.outputs[0],bsdf.inputs['Emission Strength'])
            bsdf.inputs['Emission Color'].default_value = (3,1.32,.43,1)
    ink = bpy.data.materials.new('Outline')
    ink.use_nodes = True
    shader = ink.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = (.005,.004,.003,1)
    shader.inputs['Roughness'].default_value = 1
    return ink


def array_views(obj, index, row, ink):
    # Orthographic contact rig. Transform each subject into camera space to
    # render a whole 1024 sheet at once. First direction is from a 170cm eye.
    h = row['spanCm'][2]
    mount = 340+h if row['category']=='LanternGarland' else 265
    eye = 170 - (mount-h/2 if row['pivot']=='Suspension' else h/2)
    directions = [(0,-320,eye),(.71,-1,.55),(-.52,1,-.37),(1,.12,.6),(0,-1,0)]
    for j, direction in enumerate(directions):
        copy = obj.copy()
        bpy.context.collection.objects.link(copy)
        if j==4:
            for slot in copy.material_slots:
                slot.link = 'OBJECT'
                slot.material = ink
        rot = Vector(direction).to_track_quat('Z','Y').inverted()
        box = np.asarray([rot @ Vector(c) for c in obj.bound_box])
        width,height = np.ptp(box,axis=0)[:2]
        s = min(83/width,46/height)
        copy.scale = (s,)*3
        copy.rotation_euler = rot.to_euler()
        copy.location = np.array([(j-2)*90,224-50*index,0])-s*box.mean(axis=0)
    obj.hide_render = True
    font = bpy.data.curves.new('caption','FONT')
    font.body = row['id'].split('_',2)[2]
    font.size = 6.5
    font.materials.append(ink)
    text = bpy.data.objects.new('label',font)
    bpy.context.collection.objects.link(text)
    text.location = (-248,201-50*index,180)


def previews(rows, family):
    fbx.reset_scene_cm()
    scene = bpy.context.scene
    fbx.configure_cycles_oidn(scene, samples=2, prefer_gpu=False)
    scene.cycles.max_bounces = 2
    scene.cycles.denoising_use_gpu = False
    scene.world = bpy.data.worlds.new('Haze')
    scene.world.use_nodes = True
    scene.world.node_tree.nodes.get('Background').inputs[0].default_value = (.74,.76,.8,1)
    bpy.ops.object.camera_add(location=(0,0,600))
    scene.camera = bpy.context.object
    scene.camera.data.type = 'ORTHO'
    scene.camera.data.ortho_scale = 500
    scene.camera.data.clip_end = 2000
    bpy.ops.object.light_add(type='SUN', rotation=(-.67,-.46,-.18))
    sun = bpy.context.object.data
    sun.energy, sun.angle = 3.1, .32
    ink = preview_stock()
    PREVIEW.mkdir(parents=True,exist_ok=True)
    for category in BUILDERS:
        if family and category not in family:
            continue
        group = [r for r in rows if r['category']==category]
        for first in range(0,len(group),10):
            for i, row in enumerate(group[first:first+10]):
                array_views(model(row,True),i,row,ink)
            scene.render.filepath = str(PREVIEW/f'{category}_{first+1:02}.png')
            bpy.ops.render.render(write_still=True)
            for obj in list(scene.objects):
                if obj.type in ('MESH','FONT'):
                    bpy.data.objects.remove(obj, do_unlink=True)
    print('ARCH-008 Cycles OIDN: eye / three-quarter / back underside / raised side / silhouette')


def market_study(rows, night):
    """1:1 eye-level inspection of canopy, counter, cart and light spacing.

    Studio arrangement only; does not feed the city placement plan.
    """
    stock = {r['id']:r for r in rows}
    fbx.reset_scene_cm()
    scene = bpy.context.scene
    fbx.configure_cycles_oidn(scene,samples=5,prefer_gpu=False)
    scene.cycles.max_bounces = 3
    scene.cycles.denoising_use_gpu = False
    scene.world = bpy.data.worlds.new('Quay')
    scene.world.use_nodes = True
    sky = (.025,.044,.089,1) if night else (.42,.49,.61,1)
    scene.world.node_tree.nodes.get('Background').inputs[0].default_value = sky
    preview_stock()
    def place(category,number,pos,yaw=0):
        prefix = 'Light' if category in ('LanternGarland','StreetLantern') else 'Trade'
        obj = model(stock[f'SM_{prefix}_{category}_{number:02}'],True)
        obj.location = pos
        obj.rotation_euler.z = yaw
    bpy.ops.mesh.primitive_plane_add(size=3000)
    bpy.context.object.data.materials.append(bpy.data.materials['TimberWrap'])
    for v in bpy.context.object.data.uv_layers.active.data:
        v.uv *= 9
    place('Stall',9,(-164,8,0),-.46)
    place('Stall',8,(65,0,0))
    place('Stall',6,(245,0,0))
    for i in range(6):
        place('Goods',(35,37,31,43,41,47)[i],(i*49-14,-108+9*cos(i),0))
    for i in range(3):
        place('Goods',49+i,(184+52*i,0,96))
    place('Freight',36,(-336,-75,0))
    place('Fishing',17,(-300,64,0))
    if night:
        place('LanternGarland',3,(0,0,466))
        for i in range(3):
            bpy.ops.object.light_add(type='POINT',location=(240*(i-1),-80,306))
            bulb = bpy.context.object.data
            bulb.energy,bulb.color,bulb.shadow_soft_size = 420000,(1,.49,.19),54
    else:
        bpy.ops.object.light_add(type='SUN',rotation=(.72,-.55,-.21))
        bpy.context.object.data.energy = 2.9
    bpy.ops.object.camera_add(location=(-64,-548,170))
    camera = scene.camera = bpy.context.object
    camera.rotation_euler = (Vector((0,0,202 if night else 112))-camera.location).to_track_quat('-Z','Y').to_euler()
    camera.data.angle,camera.data.clip_end = 1.29,3000
    PREVIEW.mkdir(parents=True,exist_ok=True)
    scene.render.filepath = str(PREVIEW/('Market7A.png' if night else 'Market4B.png'))
    bpy.ops.render.render(write_still=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--preview', action='store_true')
    parser.add_argument('--study', action='store_true')
    parser.add_argument('--only', nargs='+', help='Limit FBX export to the named catalog IDs')
    parser.add_argument('--family', nargs='+', choices=BUILDERS)
    args = parser.parse_args([a for a in fbx.parse_script_args() if a not in ('-NoProfile','-NonInteractive')])
    if args.only and (args.preview or args.study or args.family):
        parser.error('--only selects individual exports')
    rows = [v for v in sj.load_catalog().values() if v['id'].startswith(('SM_Trade_', 'SM_Light_'))]
    if (sum(v['id'].startswith('SM_Trade_') for v in rows) != 416
            or sum(v['id'].startswith('SM_Light_') for v in rows) != 24):
        raise ValueError('incomplete SJ0221 trade or light stock')
    if args.study:
        for night in (False, True):
            market_study(rows,night)
    elif args.preview:
        previews(rows,args.family)
    else:
        export(rows, args.only)


if __name__=='__main__':
    main()
