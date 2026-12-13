"""Shuangjin coastal meshes and shared port joinery, in metres (ARCH-004).

After pack_pbr_maps.py --shuangjin, run each build_shuangjin_{world_infra,doors_props}.py
in Blender 5.2 with -b --factory-startup --python-exit-code 1 -P SCRIPT -- --render.
Use --only SM_Name ... for iterations. Finally run this script under the project
Python with --compose for the contact sheets. No UE or GPU access required.
"""
import argparse
import hashlib
import json
import math
import sys
from contextlib import contextmanager
from datetime import datetime
from functools import partial
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MESHES = ROOT / 'Staging/Meshes/Shuangjin'
TEXTURES = ROOT / 'Staging/Textures/Shuangjin'
PREVIEWS = ROOT / 'Saved/Previews/DCC'
VIEWS = ('eye', 'three-quarter', 'rooftop', 'silhouette')
FAMILIES = ('Terrain', 'Water', 'Vista', 'Waterfront', 'Doors', 'Props', 'Lighting')


def compose():
    from PIL import Image, ImageDraw
    files = [p for family in FAMILIES for p in sorted((MESHES / family).glob('SM_*.fbx'))]
    if len(files) != 25:
        raise ValueError(f'Expected 25 port meshes, found {len(files)}')
    index = Image.new('RGB', (5 * 512, 5 * 536), '#202629')
    pen = ImageDraw.Draw(index)
    for i, path in enumerate(files):
        sheet = Image.new('RGB', (1024, 1024))
        for k, view in enumerate(VIEWS):
            with Image.open(PREVIEWS / f'{path.stem}_{view}.png') as im:
                sheet.paste(im.resize((512, 512), Image.Resampling.LANCZOS), (512*(k%2), 512*(k//2)))
        sheet.save(PREVIEWS / f'{path.stem}.png')
        x, y = 512 * (i % 5), 536 * (i // 5)
        index.paste(sheet.resize((512, 512), Image.Resampling.LANCZOS), (x, y))
        pen.text((x + 8, y + 515), path.stem, font_size=16, fill='#f7ebd2')
    index.save(PREVIEWS / 'ART-021-023-024-027-028-sheets.png')
    print('25 sheets / 100 views')


if __name__ == '__main__' and sys.argv[1:] == ['--compose']:
    compose()
    sys.exit(0)

sys.path.insert(0, str(HERE))
import bpy
import numpy as np
from mathutils import Vector
import common_fbx as fbx

# Slot names include sampler mode so both lint and the downstream importer can
# distinguish mixed clamp/wrap atlases. Rectangles here are image-space UVs.
WHARF = 'Waterfront_WharfTimber_Wrap'
STONE = 'Waterfront_CanalMasonry_Wrap'
WOOD = 'Arch_TimberWeathered_Wrap'
VISTA = 'LanternWard_Vista_Clamp'
WATER = 'Water_Shuangjin'
HILLS = 'Ground_Meadow_Wrap'

# Leave a centimetre for float32 rounding when converting metres to FBX cm.
HORIZON_RADIUS_M = 6495.0 - .01
ESTUARY_RADIUS_M = 2398.0 - .01


def region(slot, u0, v0, u1, v1):
    return slot, (u0, v0, u1, v1)


def rect_points(center, size):
    x, y, z = center
    a, b, c = (v/2 for v in size)
    return [(x+i*a, y+j*b, z+k*c) for k in (-1, 1) for i, j in ((-1,-1),(1,-1),(1,1),(-1,1))]


def project(points, scale, rect):
    """Dominant-plane box mapping: no polar pinching, <= sqrt(3) stretch.

    Align vertical timber grain along long horizontal members. On atlas faces
    map the entire trimmed rectangle rather than scaling across neighbouring art.
    """
    normal = (points[1]-points[0]).cross(points[2]-points[0])
    axis = max(range(3), key=lambda i: abs(normal[i]))
    u, v = ((1, 2), (0, 2), (0, 1))[axis]
    if rect is None:
        return [(p[u]*scale, p[v]*scale) for p in points]
    a, b, c, d = rect
    lo, bottom = min(p[u] for p in points), min(p[v] for p in points)
    w, h = max(p[u] for p in points)-lo, max(p[v] for p in points)-bottom
    if min(w, h) <= 0:
        raise ValueError(f'Collapsed atlas face {points}')
    return [(a+(c-a)*(p[u]-lo)/w, 1-d+(d-b)*(p[v]-bottom)/h) for p in points]


class PortMesh:
    """Accumulate indexed solids, UV seams and explicit convex sweep volumes."""
    def __init__(self, family, name, collision=None):
        self.family, self.name, self.collision = family, name, collision
        self.verts, self.faces, self.uvs, self.indices = [], [], [], []
        self.slots, self.hulls, self.wind = [], [], {}
        self.scale = .19 if family in ('Terrain', 'Water', 'Vista') else .28

    def points(self, coords):
        start = len(self.verts)
        self.verts.extend(Vector(p) for p in coords)
        return list(range(start, len(self.verts)))

    def face(self, ids, material, uv=None):
        slot, rect = material if isinstance(material, tuple) else (material, None)
        if slot not in self.slots:
            self.slots.append(slot)
        points = [self.verts[i] for i in ids]
        if uv is None:
            uv = project(points, self.scale, rect)
            if slot in (WHARF, WOOD) and max(p.z for p in points)-min(p.z for p in points) < .5:
                if np.ptp([p[0] for p in uv]) > np.ptp([p[1] for p in uv]):
                    uv = [(-v, u) for u, v in uv]
        self.faces.append(ids)
        self.uvs.extend(uv)
        self.indices.append(self.slots.index(slot))

    def loft(self, rings, mat, caps=True):
        """Sweep CCW profiles from base to tip, closing the ends by default."""
        rows = [self.points(ring) for ring in rings]
        if caps:
            self.face(rows[0][::-1], mat)
            self.face(rows[-1], mat)
        for a, b in zip(rows, rows[1:]):
            for j in range(len(a)):
                self.face([a[j-1], a[j], b[j], b[j-1]], mat)

    def box(self, mat, center, size, bevel=0):
        if min(size) <= 0:
            raise ValueError(f'Invalid size {size}')
        if not bevel:
            p = rect_points(center, size)
            self.loft((p[:4], p[4:]), mat)
            return
        x, y, z = center
        a, b, c = (v/2 for v in size)
        s = min(bevel, .42*min(a,b,c))
        # Eight-sided section with a second inset at the ends catches grazing sun.
        rings = []
        for dz, inset in [(-c,s), (-c+s,0), (c-s,0), (c,s)]:
            w, h, r = a-inset, b-inset, s-inset*.5
            rings.append([(x+i, y+j, z+dz) for i,j in ((-w+r,-h),(w-r,-h),(w,-h+r),(w,h-r),
                                                        (w-r,h),(-w+r,h),(-w,h-r),(-w,-h+r))])
        self.loft(rings, mat)

    def beam(self, mat, a, b, thickness):
        a, b = Vector(a), Vector(b)
        rotation = (b-a).to_track_quat('Z', 'Y')
        w, h = thickness if isinstance(thickness, tuple) else (thickness, thickness)
        section = [rotation @ Vector((i*w/2,j*h/2,0)) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
        self.loft([[p+d for d in section] for p in (a,b)], mat)

    def tube(self, mat, path, radius, sides=8):
        """Parallel-transport the radial frame for curved ropes and fittings."""
        path = list(map(Vector, path))
        rings, right = [], None
        for i, p in enumerate(path):
            axis = (path[min(i+1, len(path)-1)] - path[max(0,i-1)]).normalized()
            right = axis.orthogonal().normalized() if right is None else (right-axis*axis.dot(right)).normalized()
            up = axis.cross(right)
            r = radius[i] if isinstance(radius, (list, tuple)) else radius
            rings.append([p + r*(math.cos(t)*right + math.sin(t)*up) for t in np.arange(sides)*math.tau/sides])
        self.loft(rings, mat)

    def block(self, center, size):
        self.hulls.append(rect_points(center, size))

    def create(self):
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata([p*100 for p in self.verts], [], self.faces)
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.collection.objects.link(obj)
        fbx.ensure_materials(obj, ['MI_' + slot for slot in self.slots])
        mesh.polygons.foreach_set('material_index', np.asarray(self.indices, dtype=np.int32))
        uv = mesh.uv_layers.new(name='UVMap')
        uv.data.foreach_set('uv', np.array(self.uvs, dtype=np.float32).ravel())
        if self.wind:
            weights = mesh.color_attributes.new(name='WindWeights', type='FLOAT_COLOR', domain='POINT')
            for index, weight in self.wind.items():
                weights.data[index].color = (weight, .5, 1, 1)
        if mesh.validate():
            raise ValueError(f'{self.name}: invalid geometry')
        mesh.update()
        if self.family == 'Terrain':
            mesh.polygons.foreach_set('use_smooth', np.ones(len(mesh.polygons), dtype=bool))
        for i, points in enumerate(self.hulls, 1):
            hull = fbx.create_convex_collision_from_points(f'{self.collision}_{self.name}_{i:02d}', points)
            hull.hide_render = True
        return obj


def terrain_heights():
    cfg = json.loads((ROOT / 'ArtSource/Terrain/Shuangjin.vars.json').read_text(encoding='utf8'))
    im = bpy.data.images.load(str(ROOT / 'Staging/Terrain/T_Shuangjin_H16.png'))
    im.colorspace_settings.name = 'Non-Color'
    n = cfg['landscapeResolution']
    gray = np.array(im.pixels[:], dtype=np.float32).reshape(n,n,4)[::-1,:,0]
    return (np.rint(gray * 65535) - cfg['u16ZeroElevation']) / cfg['u16UnitsPerMeter']


def collar(step):
    for t in range(-504, 504, step):
        yield t, -504
    for t in range(-504, 504, step):
        yield 504, t
    for t in range(504, -504, -step):
        yield t, 504
    for t in range(504, -504, -step):
        yield -504, t


def foothills(x, y, fraction, edge):
    angle = math.atan2(y, x)
    inner = math.hypot(x, y)
    r = inner + (HORIZON_RADIUS_M - inner)*fraction
    x, y = r*math.cos(angle), r*math.sin(angle)
    if x < -504:
        return x, y, -10.5
    # Successive eroded ridges above low, terraced delta flats. Continue the
    # mouth north/south beyond the landscape until the estuary disappears.
    warp = 230*math.sin(y/537) + 120*math.cos(x/415)
    ridge = .51 + .23*math.cos((x+warp)/323) + .11*math.sin((y+warp)/256)
    ridge += .08*math.sin((x+y)/145) + .05*math.cos((x-2*y+warp)/119)
    ridge += .028*math.sin((x+y+warp)/58) + .016*math.sin((y-2*x)/48)
    hills = 23 + 620*ridge*(.17+.83*fraction)
    if r < 1650:
        hills = .55*hills + .45*round(hills/7)*7
    # Roll the headlands off into the channel, and turn the last ridge
    # down beyond its crest instead of slicing it at the outer ring.
    coast = min(1, max(0, (x+436+45*math.sin(y/280))/min(1420, 380+.2*r)))
    rim = min(1, (1-fraction)*6)
    land = coast**2*(3-2*coast) * rim**2*(3-2*rim)
    z = -10.5 + land*(hills+10.5)
    return x, y, edge + min(1, fraction*8)*(z-edge)


def horizon(height):
    m = PortMesh('Terrain', 'SM_YunchuanDeltaHorizon')
    rim = m.points((x, y, height[y+504, x+504]) for x,y in collar(1))
    coarse = list(collar(8))
    # Retain every metre at the native Landscape edge. Fan out 8:1 before
    # moving to radial bands, without T junctions or overshooting the cutout.
    for band in range(1, 58):
        row = m.points(foothills(x,y,(band/57)**1.45,height[y+504,x+504]) for x,y in coarse)
        step = len(rim)//len(row)
        for j in range(len(row)):
            for k in range((j-1)*step, j*step):
                m.face([rim[k+1], rim[k], row[j-1]], HILLS)
            m.face([rim[j*step], row[j-1], row[j]], HILLS)
        rim = row
    scale = 620/max(p.z for p in m.verts)
    for p in m.verts[4032:]:
        if p.z > 0:
            p.z *= scale
    return m


def water_meshes(height):
    # Wet-cell union at native 1 m resolution. A shared seam at X=-140 splits
    # the inland branches from the harbor without coplanar overlapping ribbons.
    canal = PortMesh('Water', 'SM_ShuangjinCanalNetwork')
    grid = {}
    wet = height[404:605,364:565] <= .15
    cells = wet[:-1,:-1] | wet[1:,:-1] | wet[:-1,1:] | wet[1:,1:]
    for j,i in np.argwhere(cells):
        ids = []
        for x,y in ((i,j),(i+1,j),(i+1,j+1),(i,j+1)):
            if (x,y) not in grid:
                grid[x,y] = canal.points([(x-140,y-100,0)])[0]
            ids.append(grid[x,y])
        canal.face(ids, WATER)
    sea = PortMesh('Water', 'SM_ShuangjinEstuaryWater')
    previous = None
    for y in sorted(set(range(-2300, 2301, 25)) | set(range(-100, 101))):
        bank = -140 if abs(y)<=100 else 80
        # Inset only the offshore edge, not the interior grid or canal seam.
        west = -math.sqrt(2400**2 - y**2)
        edge = -math.sqrt(ESTUARY_RADIUS_M**2 - y**2)
        row = sea.points([(max(edge, west + (bank-west)*i/32), y, 0) for i in range(33)])
        if previous:
            for i in range(32):
                sea.face([previous[i], previous[i+1], row[i+1], row[i]], WATER)
        previous = row
    return sea, canal


def pavilion_roof(m, center, size):
    """Downturned bell with lifted corners, deep shadow reveal and ridge."""
    x,y,z = center
    a,b,h = size
    rings = []
    for f, rise in ((.96,0), (1,.07), (.72,.23), (.42,.54), (.045,1)):
        rings.append([(x+i*f*a,y+j*f*b,z+h*(rise+.18*abs(i*j)*f*f))
                      for i,j in ((-1,-1),(0,-1),(1,-1),(1,0),(1,1),(0,1),(-1,1),(-1,0))])
    tile = region(VISTA,.01,.012,.99,.15)
    # The tips lift away from the eave plane: cap with a fan, never an
    # eight-point non-planar ngon whose first three points project vertically.
    rows = [m.points(ring) for ring in rings]
    for row, dz, sign in ((rows[0],0,-1), (rows[-1],h,1)):
        center = m.points([(x,y,z+dz)])[0]
        for i in range(8):
            m.face([center,row[i-1],row[i]][::sign], tile)
    for lower, upper in zip(rows,rows[1:]):
        for i in range(8):
            m.face([lower[i-1],lower[i],upper[i]], tile)
            m.face([lower[i-1],upper[i],upper[i-1]], tile)
    m.box(tile, (x,y,z+h*.97), (a*.15,b*.72,h*.06))


def far_bank(m):
    """1B: keep the western channel of ART-020 submerged. The dry bank
    belongs to the displaced ART-021 skyline, not the world-origin ring.
    Two shoulders behind the quays frame a low winding inlet at the centre.
    """
    previous = None
    for i in range(161):
        y = (i-80)*6.86
        edge = min(1, (550-abs(y))/96)
        inlet = math.exp(-((y+15)/83)**2)
        front = (172+39*math.cos(y/52)+19*math.sin(y/13))*(1-inlet)-219*inlet
        row = []
        for j in range(65):
            t = j/64
            x = front-(front+250)*t
            ridge = math.sin(y/57+x/24)+.54*math.sin(y/22-x/16)+.26*math.cos(y/8+x/5)
            high = .68+.23*math.cos(y/96+1.6)+.09*math.cos(y/44)
            shoulder = math.exp(-((x+105+23*math.sin(y/76))/52)**2)
            crest = math.exp(-((x+218+10*math.cos(y/39))/29)**2)
            h = 4 + 24*shoulder + 80*high*crest
            slope = min(1, j/4, (64-j)/4)*edge*(1-.78*inlet)
            row.append((x,y,slope*h*(1+.13*ridge)))
        current = m.points(row)
        if previous:
            for j in range(64):
                m.face([previous[j],current[j],current[j+1],previous[j+1]], HILLS)
        previous = current


def skyline():
    m = PortMesh('Vista', 'SM_LanternWard_Skyline')
    rng = np.random.default_rng(108020)
    far_bank(m)
    for side in (-1,1):
        offset = .5 if side > 0 else 0
        for row in range(4):
            for i in range(11):
                y = side*(74 + i*43 + row*5)
                x = 162 - 104*row + 24*math.sin(i*.63+side) + rng.uniform(-9,9)
                height = rng.uniform(8,17) + row*6
                m.box(STONE, (x-9,y,2+row), (110,43,4+2*row))
                start = rng.choice([.01,.16,.605,.765])
                front = region(VISTA,start,offset+.345,start+.15,offset+.485)
                m.box(front, (x,y,4+height/2), (32,40,height))
                pavilion_roof(m,(x,y,4+height),(20,23,rng.uniform(6,11)))
        for y, x, peak in [(242+side*20, 126, 92-side*3), (402, 8, 74), (113, -100, 57)]:
            body = region(VISTA,.445,offset+.34,.555,offset+.425)
            m.box(STONE, (x,side*y,17), (47,49,34))
            step = (peak-34)/3
            for floor in range(3):
                w = 25 - floor*3
                z = 34 + step*floor
                m.box(body, (x,side*y,z+step*.32), (w*1.6,w*2,step*.64))
                pavilion_roof(m, (x,side*y,z+step*.64), (w*1.16,w*1.5,step*.36))
    return m


def wharf(pier):
    name = 'TimberPier' if pier else 'TimberQuay'
    m = PortMesh('Waterfront', f'SM_Wharf_{name}_01', 'UBX')
    length, width, deck, top, depth = (30,6,2.15,2.7,3.5) if pier else (26,7,2.1,2.4,3.4)
    # Heads sit proud of the wale; walkway remains unobstructed down the middle.
    count = int(length*4)
    # Continuous subdeck hides the stringers even at grazing incidence.
    # Cut a shallow V between boards, not a through-gap down to the piles.
    m.box(WOOD,(0,0,deck-.129),(length,width-.65,.118))
    for i in range(count):
        x = (i+.5)/4 - length/2
        m.box(WHARF, (x,0,deck-.038), (.249,width-.65,.076), .004)
    m.block((0,0,deck-.27), (length,width-.65,.54))
    for side in (-1,1):
        y = side*(width/2-.29)
        for offset in (.03,1.6):
            m.box(WOOD, (0,y-side*offset,deck-.379), (length,.33,.39), .015)
        n = 8 if pier else 7
        for i in range(n+1):
            x = (length-.64)*(i/n-.5)
            m.box(WHARF,(x,y,(top-depth-.072)/2),(.43,.43,top+depth-.072),.024)
            m.box(WOOD,(x,y,top-.15),(.47,.47,.08),.009)
            m.box(WHARF,(x,y,top-.041),(.499,.499,.082),.013)
            for dz in (.21,.25,.29):
                m.box(WOOD,(x,y,top-dz),(.451,.451,.026),.005)
            m.block((x,y,(top-depth)/2),(.46,.46,top+depth))
            if i < n:
                end = x+(length-.64)/n
                m.beam(WOOD,(x,y,.1),(end,y,deck-.4),.18)
                m.beam(WOOD,(end,y-side*.19,.1),(x,y-side*.19,deck-.4),.18)
            if side == 1:
                m.box(WOOD,(x,0,deck-.71),(.28,width-.24,.28),.01)
    if not pier:
        for i in range(12):
            m.box(WHARF,(0,-2.89,1.82-i*.27),(26,.18,.264),.009)
        m.block((0,-2.89,.33),(26,.18,3.25))
        for i in range(3):
            center = (0,3.06+i*.3,1.9+i*.05)
            size = (26,.3,.6+i*.1)
            m.box(WHARF,center,size,.008)
            m.block(center,size)
    return m


def bridge():
    m = PortMesh('Waterfront', 'SM_Canal_ArchBridge_01', 'UCX')
    # Longitudinal slices keep the channel open; the soffit clears 2.8 m
    # over the central 7 m. Spring inside the 6 m quay line, not behind it.
    spring = 5.85
    def levels(x):
        t = abs(x)
        return 3.91*math.sqrt(max(0, 1-(t/spring)**2)), 4.54-.21*max(0,t-1.6)
    arch = [-spring*math.cos(math.pi*i/48) for i in range(49)]
    stations = [-12,-9,-7,*arch,7,9,12]
    def section(x, y, width, a, b):
        return [(x,y+j*width/2,z) for j,z in ((-1,a),(1,a),(1,b),(-1,b))]
    # One indexed soffit: no internal slice caps or discontinuous jambs.
    m.loft([section(x,0,4,*levels(x)) for x in stations], STONE)
    for x0,x1 in zip(stations, stations[1:]):
        ends = (x0,x1)
        m.hulls.append([p for x in ends for p in section(x,0,4,levels(x)[0],levels(x)[1]+.046)])
        for side in (-1,1):
            y = side*1.89
            if -spring <= x0 < spring:
                # Dressed concentric archivolt, including the vertical returns.
                for scale, width in ((1.077,.19),(1.092,.227)):
                    profiles = []
                    for x in ends:
                        z = levels(x)[0]
                        inner = 1 if scale < 1.08 else 1.073
                        profiles.append([(x*s,side*2+dy*width/2,z*s) for s,dy in
                                         ((inner,-1),(inner,1),(scale,1),(scale,-1))])
                    m.loft(profiles, STONE)
            m.loft([section(x,y,.22,levels(x)[1]-.03,levels(x)[1]+.78) for x in ends], STONE)
            for dz, w in ((-.13,.38),(.74,.33)):
                m.loft([section(x,y,w,levels(x)[1]+dz,levels(x)[1]+dz+.12) for x in ends], STONE)
    for i in range(60):
        x = (i-29.5)*.4
        m.loft([section(t,0,3.6,levels(t)[1]-.05,levels(t)[1]+.046) for t in (x-.198,x+.198)], STONE)
    for side in (-1,1):
        y = side*1.89
        for i in range(-6,7):
            x = i*1.96
            z = levels(x)[1]
            m.box(STONE,(x,y,z+.44),(.34,.34,1.02),.015)
            m.box(STONE,(x,y,z+.97),(.39,.39,.18),.018)
            if i<6:
                # Recessed parapet panels with projecting rails following the hump.
                for t in (x+.246,x+1.714):
                    m.box(STONE,(t,y,levels(t)[1]+.395),(.083,.278,.51),.009)
                for dz in (.131,.651):
                    m.loft([section(t,y,.278,levels(t)[1]+dz,levels(t)[1]+dz+.065)
                            for t in (x+.213,x+1.747)],STONE)
                m.hulls.append([p for t in (x-.17,x+2.13) for p in section(t,y,.36,levels(t)[1]-.13,levels(t)[1]+1)])
    return m


def embankment(stairs):
    stem = 'WaterStairs' if stairs else 'EmbankmentWall'
    m = PortMesh('Waterfront', f'SM_Canal_{stem}_01', 'UBX')
    if stairs:
        for i in range(25):
            x = (i-12)*.42
            top = -1.56 + i*(4.16/24)
            m.box(STONE,(x,0,(top-2.4)/2),(.42,4.2,top+2.4))
            m.block((x,0,(top-2.4)/2),(.42,4.2,top+2.4))
        # Solid raking cheeks, with one continuous sloped cap per side.
        for side in (-1,1):
            y = side*2.225
            for cap in (False,True):
                profiles = []
                for x,top in ((-5.25,-1.48),(4.62,2.54),(5.25,2.54)):
                    bottom,half = (top-.09,.153) if cap else (-2.4,.134)
                    upper = top+.06 if cap else top-.08
                    profiles.append([(x,y+v,z) for v,z in ((-half,bottom),(half,bottom),(half,upper),(-half,upper))])
                m.loft(profiles,STONE)
        return m
    m.box(STONE,(0,0,.04),(23,1.6,5.08))
    m.block((0,0,.25),(23,1.84,5.5))
    for i in range(11):
        for side in (-1,1):
            for j in range(16):
                # Alternate stretcher joints but return both ends flush: no
                # exposed teeth where a run meets a bridge spring or landing.
                shift = -.27 if i%2 else .27
                a = -11.5 if j==0 else (j-8)*1.42+shift
                b = 11.5 if j==15 else (j-7)*1.42+shift
                m.box(STONE,((a+b)/2,side*.815,-2.27+.46*i),(b-a-.004,.15,.457),.013)
    for i in range(20):
        m.box(STONE,((i-9.5)*1.15,0,2.78),(1.145,1.91,.44),.018)
    return m


def world():
    height = terrain_heights()
    yield horizon(height)
    yield from water_meshes(height)
    yield skyline()
    yield wharf(True)
    yield wharf(False)
    yield bridge()
    yield embankment(False)
    yield embankment(True)


def preview_material(mat):
    slot = mat.name.removeprefix('MI_').split('_Clamp')[0].removesuffix('_Wrap')
    nt = mat.node_tree
    shader = nt.nodes.get('Principled BSDF')
    if slot == WATER:
        shader.inputs['Base Color'].default_value = (.035,.21,.16,1)
        shader.inputs['Roughness'].default_value = .18
        # Preview the inherited wave field. Reflect its DirectX green channel
        # into Blender tangent space; UE supplies the animated FlowMap later.
        image = nt.nodes.new('ShaderNodeTexImage')
        image.image = bpy.data.images.load(str(TEXTURES.parent / 'Water/T_Water_Flow_N.png'))
        image.image.colorspace_settings.name = 'Non-Color'
        flip = nt.nodes.new('ShaderNodeVectorMath')
        flip.operation = 'MULTIPLY_ADD'
        flip.inputs[1].default_value = (1,-1,1)
        flip.inputs[2].default_value = (0,1,0)
        normal = nt.nodes.new('ShaderNodeNormalMap')
        nt.links.new(image.outputs[0], flip.inputs[0])
        nt.links.new(flip.outputs[0], normal.inputs['Color'])
        nt.links.new(normal.outputs[0], shader.inputs['Normal'])
        return
    inherited = {'Ground_Meadow':'Ground', 'Leaf_Bamboo':'Foliage', 'Rock_Mountain':'Rocks'}
    if slot == 'Foliage_Willow':
        slot = 'Leaf_Willow'
    if slot.endswith('_Willow'):
        path = TEXTURES.parent / 'Foliage' / f'T_{slot}_D.png'
    elif slot in inherited:
        path = TEXTURES.parent / inherited[slot] / f'T_{slot}_D.png'
    else:
        path = next(TEXTURES.glob(f'*/T_{slot}_D.png'))
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.image = bpy.data.images.load(str(path), check_existing=True)
    nt.links.new(tex.outputs['Color'], shader.inputs['Base Color'])
    if 'StreetDressing' in slot or slot.startswith('Leaf_'):
        nt.links.new(tex.outputs['Alpha'], shader.inputs['Alpha'])
    if 'Emissive' in mat.name:
        mask = nt.nodes.new('ShaderNodeTexImage')
        mask.image = bpy.data.images.load(str(path.with_name('T_Light_LanternEmissive_MSK.png')))
        mask.image.colorspace_settings.name = 'Non-Color'
        shader.inputs['Emission Color'].default_value = (1,.47,.12,1)
        nt.links.new(mask.outputs['Color'], shader.inputs['Emission Strength'])


def render(obj, family, samples):
    scene = bpy.context.scene
    fbx.configure_cycles_oidn(scene, samples=samples, res_x=512, res_y=512, prefer_gpu=False)
    scene.cycles.denoising_use_gpu = False
    for mat in obj.data.materials:
        preview_material(mat)
    scene.world = bpy.data.worlds.new('Overcast')
    scene.world.use_nodes = True
    scene.world.node_tree.nodes['Background'].inputs['Color'].default_value = (.63,.72,.85,1)
    sun = bpy.data.lights.new('Sun', 'SUN')
    sun.energy, sun.angle = 3.8, .15
    key = bpy.data.objects.new('Sun', sun)
    scene.collection.objects.link(key)
    key.rotation_euler = (.74,-.32,-.55 if family == 'Terrain' else .9)
    lens = bpy.data.cameras.new('StreetCam')
    lens.clip_end, lens.clip_start, lens.angle = 4000000, 1, math.radians(60)
    camera = bpy.data.objects.new('StreetCam', lens)
    scene.collection.objects.link(camera)
    scene.camera = camera
    bpy.context.view_layer.update()
    corners = list(map(Vector, obj.bound_box))
    center = sum(corners, Vector())/8
    radius = max((v-center).length for v in corners)
    eye = Vector((center.x+.22*radius,center.y-max(2.08*radius,160),175))
    if family == 'Vista':
        eye = Vector((122000,0,175))
    if 'WaterStairs' in obj.name:
        eye = Vector((-1020,-510,175))
    if 'Wharf_' in obj.name:
        eye = Vector((-1860,-195,390))
    if family == 'Terrain':
        eye = Vector((0,0,175))
    target = center if family != 'Terrain' else Vector((280000,0,11000))
    views = [(eye,target), (center+Vector((1.55,-1.8,1.23))*radius, center),
             (center+Vector((-.45,-.76,2.19))*radius, center),
             (center+Vector((0,-3,.18))*radius, center)]
    if family == 'Water':
        # A kilometre-scale plane framed from outside is edge-on at street
        # height. Inspect the wave surface from above the actual wet reaches.
        x,y = (-11200,-6200) if 'Canal' in obj.name else (-20000,-1800)
        views[0] = (Vector((x,y,175)), Vector((x+510,y+57,0)))
    if family == 'Waterfront' and 'Wharf_' in obj.name:
        views[0] = (eye, Vector((-1050,0,240)))  # 1.75 m above the pier deck
    if family == 'Vista':
        views[-1] = (center+Vector((3,0,0))*radius, center)
    if family in ('Water','Terrain'):
        views[-1] = (center + Vector((0,-1,3))*radius, center)
    for label, (pos, focus) in zip(VIEWS, views):
        if label == 'silhouette':
            lens.type, lens.ortho_scale = 'ORTHO', radius*2.14
            black = bpy.data.materials.new('Silhouette')
            black.use_nodes = True
            shader = black.node_tree.nodes['Principled BSDF']
            shader.inputs['Base Color'].default_value = (.003,.003,.003,1)
            shader.inputs['Specular IOR Level'].default_value = 0
            if family == 'Foliage':
                # Keep the atlas cutouts in silhouette, not opaque card rectangles.
                for mat in obj.data.materials:
                    tree = mat.node_tree
                    surface = tree.nodes['Principled BSDF']
                    tree.links.remove(surface.inputs['Base Color'].links[0])
                    surface.inputs['Base Color'].default_value = (.003,.003,.003,1)
                    surface.inputs['Specular IOR Level'].default_value = 0
            else:
                scene.view_layers[0].material_override = black
        camera.location = pos
        camera.rotation_euler = (focus-pos).to_track_quat('-Z','Y').to_euler()
        scene.render.filepath = str(PREVIEWS / f'{obj.name}_{label}.png')
        bpy.ops.render.render(write_still=True)


def export_cm(path):
    # Coordinates already in cm. Blender 5.2 interprets apply_unit_scale=False
    # as metres, putting a 100x Lcl Scaling on both render and collision nodes.
    path.parent.mkdir(parents=True, exist_ok=True)
    result = bpy.ops.export_scene.fbx(
        filepath=str(path), object_types={'MESH'}, global_scale=1, apply_unit_scale=True,
        apply_scale_options='FBX_SCALE_NONE', use_space_transform=False,
        axis_forward='X', axis_up='Z', use_triangles=True, mesh_smooth_type='FACE',
        colors_type='LINEAR', bake_anim=False, add_leaf_bones=False, embed_textures=False)
    if result != {'FINISHED'}:
        raise RuntimeError(f'FBX export failed for {path.name}')


@contextmanager
def stable_fbx_metadata():
    """Pin FBX timestamps and object IDs for reproducible staging exports."""
    # Blender's FBX time argument otherwise defaults to the wall clock.
    from io_scene_fbx import export_fbx_bin, fbx_utils
    header = export_fbx_bin.fbx_header_elements
    # Blender otherwise uses Python's process-salted hash of object names.
    # Supply stable integer keys, retaining Blender's own collision handling.
    allocate = fbx_utils._key_to_uuid
    def stable_id(used, key):
        if not isinstance(key, int):
            digest = hashlib.sha256(str(key).encode('utf8')).digest()
            key = int.from_bytes(digest[:7], 'big')
        return allocate(used, key)
    fbx_utils._key_to_uuid = stable_id
    export_fbx_bin.fbx_header_elements = partial(header, time=datetime(2026,12,12))
    try:
        yield
    finally:
        export_fbx_bin.fbx_header_elements = header
        fbx_utils._key_to_uuid = allocate


def run(builder):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--only', nargs='+')
    parser.add_argument('--render', action='store_true')
    parser.add_argument('--samples', type=int, default=8)
    args = parser.parse_args([v for v in fbx.parse_script_args() if v not in ('-NoProfile','-NonInteractive')])
    written = set()
    with stable_fbx_metadata():
        for asset in builder():
            if args.only and asset.name not in args.only:
                continue
            fbx.reset_scene_cm()
            obj = asset.create()
            path = MESHES / asset.family / (asset.name + '.fbx')
            export_cm(path)
            print(f'[PORT] {asset.name}: {len(obj.data.loop_triangles)} triangles, {len(asset.hulls)} hulls', flush=True)
            written.add(asset.name)
            if args.render:
                render(obj, asset.family, args.samples)
    if args.only and written != set(args.only):
        raise ValueError(f'Unknown meshes: {set(args.only)-written}')


if __name__ == '__main__':
    run(world)
