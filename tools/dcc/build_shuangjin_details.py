"""ART-030. Centimetre studio shared with ART-026. Blender -b --python this_file.
Append -- --sheets for grouped, textured CPU Cycles contact sheets instead of export.
Tiles are zero-based in image reading order. No UE reflection in this authoring step.
"""
from math import cos, sin, pi, tau, dist, hypot, radians
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shuangjin_common as sj

PREVIEW = sj.ROOT / 'Saved/Previews/REM1-TA-INTERIORS-ROOMS'
WOOD = -1
# Negative materials below -1 select the inherited TextilesCeramics sheet.
LINEN, BLUE, JADE, CLAY, BRASS, IRON = range(-2, -8, -1)
INK = -8
PATCHES = {LINEN:(0,.5,.25,1), BLUE:(.25,.5,.5,1), JADE:(.5,.5,.75,.75),
           CLAY:(.75,.5,1,.75), BRASS:(.5,.75,.75,1), IRON:(.75,.75,1,1)}


def region(tile):
    if tile >= 16:
        y, x = divmod(tile-16, 4)
        return x/4+.012, y/4+.012, x/4+.044, y/4+.044
    if tile >= 0:
        y, x = divmod(tile, 4)
        return x/4, y/4, (x+1)/4, (y+1)/4
    if tile <= INK:
        # Four leaves retain the panorama across the folding screen.
        x = (INK-tile)/4
        return x, 0, x+.25, .5
    return PATCHES[tile]


def project(points, bounds, tile):
    """Dominant plane per facet keeps even chamfers and turned lips non-singular."""
    from mathutils import Vector
    a,b,c = map(Vector, points[:3])
    n = (b-a).cross(c-a)
    if n.length_squared < 1e-15:
        raise ValueError('degenerate face')
    axis = max(range(3), key=lambda i: abs(n[i]))
    u,v = ((1,2),(0,2),(0,1))[axis]
    if tile == WOOD:
        # Vertical grain follows the long axis of the rail, not the world axes.
        if bounds[u][1]-bounds[u][0] > bounds[v][1]-bounds[v][0]:
            u,v = v,u
        return [(p[u]/300+.42, p[v]/300+.37) for p in points]
    l,t,r,b = region(tile)
    pad = 17/2048
    def ratio(p,i):
        lo, hi = bounds[i]
        return (p[i]-lo)/(hi-lo)
    return [(l+pad+(r-l-2*pad)*ratio(p,u), 1-b+pad+(b-t-2*pad)*ratio(p,v)) for p in points]


def bounds_of(points):
    return [(min(axis), max(axis)) for axis in zip(*points)]


class Craft:
    """Closed section lofts; end fans and side strips share edges and outward winding."""
    def __init__(self, row):
        self.row = row
        self.size = row['spanCm']
        self.verts, self.faces, self.tiles, self.parts = [], [], [], []
        self.hulls = []
        self.face_uvs = {}

    def loft(self, rings, tile, closed=False):
        first = len(self.verts)
        start = len(self.faces)
        count = len(rings[0])
        for ring in rings:
            self.verts.extend(ring)
        last = len(self.verts)-count
        for k in range(first, last+count if closed else last, count):
            step = count if k < last else first-last
            for i in range(count):
                a,b = k+i,k+(i+1)%count
                self.faces.extend(((a,b,b+step),(a,b+step,a+step)))
        for k, direction in (() if closed else ((first,-1),(last,1))):
            center = tuple(sum(q)/count for q in zip(*self.verts[k:k+count]))
            j = len(self.verts)
            self.verts.append(center)
            for i in range(count):
                self.faces.append((j,k+i,k+(i+direction)%count))
        self.parts.append((first,len(self.verts),start,len(self.faces)))
        self.tiles.extend([tile]*(len(self.faces)-start))

    def block(self, pos, size, tile=WOOD, edge=.55):
        """A panel with eased corners, inset bevels and flat bearing surfaces."""
        x,y,z = pos
        w,d,h = size
        e = min(edge, min(size)*.21)
        rings = []
        for inset, dz in ((e,0),(0,e),(0,h-e),(e,h)):
            a,b = w/2-inset,d/2-inset
            q = e-.5*inset
            outline = [(-a+q,-b),(a-q,-b),(a,-b+q),(a,b-q),(a-q,b),(-a+q,b),(-a,b-q),(-a,-b+q)]
            rings.append([(x+u,y+v,z+dz) for u,v in outline])
        self.loft(rings,tile)

    def spin(self, pos, size, section, tile, sides=24, flute=0):
        x,y,z = pos
        w,d,h = size
        rings = []
        for radius, height in section:
            ring = []
            for i in range(sides):
                a = tau*i/sides
                r = radius*(1-flute*(1-cos(8*a))*.5)*.5
                ring.append((x+w*r*cos(a),y+d*r*sin(a),z+h*height))
            rings.append(ring)
        self.loft(rings,tile)

    def cord(self, path, radius, tile, sides=8):
        """Parallel transported cross section, also used for turned brush handles."""
        from mathutils import Vector
        points = list(map(Vector,path))
        rings = []
        u = (points[1]-points[0]).orthogonal().normalized()
        for i,p in enumerate(points):
            tangent = (points[min(i+1,len(path)-1)]-points[max(i-1,0)]).normalized()
            v = tangent.cross(u).normalized()
            u = v.cross(tangent)
            rings.append([tuple(p+radius*(cos(tau*j/sides)*u+sin(tau*j/sides)*v)) for j in range(sides)])
        closed = dist(path[0],path[-1]) < 1e-6
        self.loft(rings[:-1] if closed else rings,tile,closed)

    def hoop(self, pos, radii, radius, tile, vertical=False):
        x,y,z = pos
        a,b = radii
        angles = [tau*i/32 for i in range(33)]
        if vertical:
            path = [(x+a*cos(t),y,z+b*sin(t)) for t in angles]
        else:
            path = [(x+a*cos(t),y+b*sin(t),z) for t in angles]
        self.cord(path,radius,tile)

    def finish(self):
        """Fit the complete grouping, including loose ends, to its nominal envelope."""
        bounds = bounds_of(self.verts)
        scales = [span/(hi-lo) for span,(lo,hi) in zip(self.size,bounds)]
        def fit(p):
            return tuple((p[i]-bounds[i][0])*scales[i]+self.row['boundsCm'][i] for i in range(3))
        self.verts = [fit(p) for p in self.verts]
        self.hulls = [(fit(p),tuple(a*b for a,b in zip(size,scales))) for p,size in self.hulls]
        if len(self.faces) > (5500 if self.row['artId']=='ART-030' else 18000):
            raise ValueError(f"{self.row['id']}: {len(self.faces)} triangles")
        return self

    def mesh(self):
        import bpy
        name = self.row['id']
        data = bpy.data.meshes.new(name)
        data.from_pydata(self.verts, [], self.faces)
        for slot in self.row['slots']:
            data.materials.append(bpy.data.materials.get(slot) or bpy.data.materials.new(slot))
        uv = []
        for a,b,i,j in self.parts:
            bounds = bounds_of(self.verts[a:b])
            for k in range(i,j):
                if k in self.face_uvs:
                    uv.extend(self.face_uvs[k])
                else:
                    uv.extend(project([self.verts[v] for v in self.faces[k]],bounds,self.tiles[k]))
        slots = [0 if len(data.materials)==1 or t==WOOD else 1 if t>=0 else 2 for t in self.tiles]
        if set(slots) != set(range(len(data.materials))):
            raise ValueError(f'{name}: unused slot')
        data.polygons.foreach_set('material_index', slots)
        data.uv_layers.new(name='UVMap').data.foreach_set('uv',[v for pair in uv for v in pair])
        data.update()
        data.shade_smooth()
        data.set_sharp_from_angle(angle=radians(34))
        if data.validate():
            raise ValueError(f'{name}: invalid topology')
        return data


DISH = [(.43,0),(.48,.04),(.48,.16),(.57,.18),(.83,.53),(.98,.92),(1,.99),(.95,1),(.89,.84),(.73,.54),(.48,.3),(.34,.28)]
JAR = [(.6,0),(.65,.04),(.64,.1),(.89,.28),(1,.58),(.98,.69),(.86,.8),(.5,.88),(.48,.95),(.57,.97),(.57,1),(.42,1),(.4,.89),(.7,.76),(.7,.4)]
DISK = [(.88,0),(1,.13),(1,.85),(.9,1)]


def vessel(m, kind, style):
    w,d,h = m.size
    tile = (1,2,3,0)[style]
    if kind in (0,1,2,7):
        # Ring foot, stem cup, everted lotus and polygonal fluted tea bowls.
        foot = (.06,.22,.13,.03)[style]
        curve = (.68,.94,.51,.77)[style]
        profile = [(.39,0),(.43,.03),(.43,foot+.03),(.34,foot+.05),(curve,.50),(.89,.74),
                   (.96,.91),(1,.98),(.99,1),(.94,1),(.88,.88),(curve-.08,.54),(.32,foot+.14)]
        if kind==2:
            profile = [(.52,0),(.55,.18),(.8,.25),(.98,.78),(1,1),(.94,.94),(.68+.035*style,.48),(.6,.42)]
        if kind==7:
            profile = [(.48,0),(.53,.07),(.49,.16),(.91,.36),(1,.67),(.83,.95),(.82,1),(.75,.99),(.72,.87),(.88,.64),(.71,.4),(.44,.24)]
        m.spin((0,0,0),m.size,profile,tile,(32,24,48,16)[style],.08 if style==2 else 0)
        for j in range(style+1):
            foot_radius = .53 if kind==2 else .505 if kind==7 else .43
            m.hoop((0,0,h*(.04+j*.019)),(foot_radius*w/2,foot_radius*d/2),.017*h,3 if tile!=3 else 1)
    else:
        neck = .24+.068*style
        m.spin((0,0,0),m.size,[(.52,0),(.59,.05),(.56,.12),(.91,.32),(1,.46+style*.05),
               (.87,.67),(neck,.8),(neck,.92),(neck+.13,.96),(neck+.12,1),(neck-.06,1),
               (neck-.07,.79),(.76,.61),(.81,.45),(.5,.2)],tile,32,.035*style)
        if kind==3:
            m.cord([(.36*w,0,.6*h),(.65*w,0,.52*h),(.77*w,0,.72*h),(.66*w,0,.86*h),(.17*w,0,.77*h)],.75,tile)
        else:
            m.hoop((0,0,h*.87),(neck*w/2,neck*d/2),.25,2)


def ceramic(m, kind, style):
    if kind==5:
        # Broth spoons, porcelain rests, paired eating sticks and tea paddle.
        if style==2:
            for side in (-1,1):
                m.cord([(-13,side,0),(-4,side*.8,0),(13,side*1.5,0)],.55,9)
                m.cord([(10,side*1.38,0),(12,side*1.46,0)],.65,2)
            m.block((5,0,-1.6),(2,5,1.1),1)
        else:
            m.spin((-8,0,0),(9,5,2+style*.2),DISH,style)
            m.cord([(-5,0,1.18),(-3,0,2),(7,0,2.1+style),(13,0,2.8+style)],.54+.1*style,style)
    elif kind==6:
        m.spin((0,0,0),(24,18,2),DISH,style)
        m.spin((0,0,.55),(12+style,10,5),DISH,1 if style!=1 else 2,32)
        if style%2:
            m.spin((0,0,5.5),(13+style,11,1.4),[(1,0),(.93,.18),(.55,.53),(.16,.6),(.22,1)],style)
    else:
        vessel(m,kind,style)


def open_register(m, style, paper, seal):
    """Sewn gutter, curled page blocks, interrupted columns or a river chart."""
    w,d,h = m.size
    m.block((0,0,0),(w,d,.16),24,.11)
    for sign in (-1,1):
        # Keep the writing on the flat part of the leaf between spine and curl.
        x = sign*w*.24
        m.block((x,0,.16),(w*.46,d-.6,.51),paper,.18)
        for i in range(4):
            m.block((sign*(w*.47+.18*i),0,.16+i*.12),(.32,d-.9,.33),paper,.06)
        m.cord([(sign*.32,-11,.25),(sign*.32,11,.25)],.22,28)
        if style==4:
            for i in range(3):
                m.cord([(x-6+j,i*3-3+2*sin(j*.48+sign),.73) for j in range(13)],.086,24)
        else:
            for i in range(5+style):
                u = x+sign*(5.4-1.32*i)
                for j in range(3+(i*3+style)%5):
                    y = 8-j*1.7
                    r = .32+.115*cos(j+i)
                    m.loft([[(u-.16,y-r,z),(u+.16,y-r,z),(u+.16,y+r,z),(u-.16,y+r,z)]
                            for z in (.67,.75)],24)
    m.block((11,-7,.67),(4.7,4.7,.1),seal,.04)
    m.cord([(0,-11,.51),(0,8,.51)],.28,20)


def document(m, kind, style):
    w,d,h = m.size
    # Lettering stock is a printed label, not a tiled field. Select a clean
    # unprinted margin for page edges and a complete upright cell for the cover.
    label = (0,4,2,1,5,3)[style] + (8 if kind==3 else 0)
    paper = 16 + (style%2)*4
    if kind==1:
        m.cord([(-w*.48,0,4),(w*.48,0,4)],3.8,paper,24)
        for side in (-1,1):
            m.cord([(side*w*.47,0,4),(side*w*.5,0,4)],2,28)
        for i in range(1+style%3):
            x = (i-style%3/2)*6
            m.cord([(x-1,0,4),(x+1,0,4)],4,24 if style<3 else 28,24)
        m.block((0,-3,7.7),(6,6,.12),label)
    elif kind==2 and style!=5:
        open_register(m,style,paper,label)
    elif kind==2:
        for i in range(style+1):
            m.block((i*.55,i*.3,i*.09),(w-2,d-1,.09),paper)
        m.block((-6,1,.09*(style+1)),(9,9,.06),label)
        for i in range(3+style):
            m.block((2+i*1.25,0,.09*(style+1)),(.12,d*(.31+.04*(i%3)),.04),24)
    else:
        m.block((0,0,0),(w,d,.09*h),24)
        for i in range(3+style):
            step = .82*h/(3+style)
            m.block((0,0,h*.09+step*i),(w-.4,d-.35,step),paper)
        m.block((0,0,.91*h),(w,d,.09*h),24 if kind==0 else 20)
        m.block((w*.22,0,h),(d*.42,d*.42,.07),label)
        for i in range(3+style):
            y = d*((i+.5)/(3+style)-.5)
            m.cord([(-w*.45,y,h+.02),(-w*.505,y,h),(-w*.505,y,0),(-w*.45,y,0)],.15,paper)


def fold(m, pos, size, tile, style):
    """A soft trouser/robe fold. Hem ripples continue through all sections."""
    x,y,z = pos
    w,d,h = size
    rings = []
    for u in range(25):
        t = u/24
        ridge = sin(t*tau*(2+style%3)+style)*.036+.025*cos(13*t)
        roll = sin(pi*t)**.35
        ring = []
        for j in range(24):
            a = tau*j/24
            v = cos(a)
            b = sin(a)
            dy = d*(.49*(1 if v>=0 else -1)*abs(v)**.48 + ridge*.26)
            dz = h*(.5+(.37+.10*roll)*(1 if b>=0 else -1)*abs(b)**.62+ridge*.42)
            ring.append((x+w*(t-.5),y+dy,z+dz))
        rings.append(ring)
    m.loft(rings,tile)


def textile(m, kind, style):
    w,d,h = m.size
    cloth = (4,6,8,10,7,14)[style]
    if kind==2:
        fold(m,(0,0,0),(w,d,h*.65),15,style)
        fold(m,(0,d*.21,h*.60),(w*.94,d*.49,h*.4),cloth,style+1)
    elif kind==1:
        fold(m,(0,0,0),(w,d,h*.51),cloth,style)
        fold(m,(-w*.08,0,h*.48),(w*.8,d*.96,h*.51),style%4,style+1)
        fold(m,(w*.29,0,h*.48),(w*.23,d*.97,h*.54),cloth,style)
    elif kind==3:
        for i in range(2+style%2):
            step = h/(2+style%2)
            fold(m,(i*.65,0,i*step*.95),(w,d,step),[5,cloth,9][i],style+i)
        m.block((w*.22,0,0),(4,d*1.04,h),11 if style>2 else 14)
    else:
        fold(m,(0,0,0),(w,d,h*.59),cloth,style)
        fold(m,(w*.14,0,h*.55),(w*.69,d*.94,h*.44),style%4,style+1)
        for i in range(3+style):
            m.cord([(-w*.19,4-i*1.31,h*.9),(-w*.21,4-i*1.31,h*.96),(-w*.24,4-i*1.31,h*.58)],.13,5)


def spool(m, pos, size, color):
    m.spin(pos,size,[(.91,0),(1,.03),(1,.09),(.52,.1),(.52,.9),(1,.91),(1,.98),(.91,1),(.34,1),(.32,.9)],11)
    x,y,z = pos
    w,d,h = size
    m.spin((x,y,z+.1*h),(w*.85,d*.85,h*.8),[(.9,0),(1,.1),(.97,.8),(.94,1)],color)


def personal(m, kind, style):
    w,d,h = m.size
    if kind==0:
        # Tie cases with inlaid corners and proud handles.
        m.block((0,0,0),(w,d,h*.72),10)
        m.block((0,0,h*.72),(w+.4,d+.4,h*.12),[7,8,11,5,9,10][style])
        for i in range(2+style%3):
            m.block((w*((i+.5)/(2+style%3)-.5),-d*.5,h*.51),(1,.42,h*.31),11)
        m.cord([(-3,0,h*.84),(-2,0,h),(2,0,h),(3,0,h*.84)],.29,8)
    elif kind==1:
        # Individual combs, brush rests and sewing rolls.
        if style<3:
            m.block((0,2,0),(w,5,2),11)
            for i in range(10+style*4):
                m.block(((i/(9+style*4)-.5)*(w-1),-2.5,0),(.68,6+cos(i*.44),1.6),9)
        else:
            m.block((0,0,0),(w,d,.6),10)
            for i in range(style):
                y = (i-(style-1)*.5)*1.85
                m.cord([(-w*.45,y,1.2),(w*.25,y,1.2)],.62,9)
                m.cord([(w*.22,y,1.2),(w*.38,y,1.2)],.77,7)
    elif kind==2:
        spool(m,(0,0,0),m.size,(7,4,8,3,5,1)[style])
        path = [(w*.37*cos(t*.36),d*.37*sin(t*.36),h*(.14+t*.69/(28+style*6))) for t in range(29+style*6)]
        m.cord(path,.29,5)
    else:
        m.spin((0,0,0),(w,d,h*.53),DISH,8)
        for i in range(2+style%3):
            x = (i-style%3*.5-.5)*3.2
            spool(m,(x,0,h*.18),(3.2,3.2,h*(.62+.09*cos(style+i))),[4,7,1,8][i])
        m.cord([(i*.42-8,2*sin(i*.28)-3,h*.51) for i in range(28+style*2)],.1,4)


def meal(m, kind, style):
    w,d,h = m.size
    # Serving leaf, split bamboo plate, grain scoop and open parcel.
    if kind==3:
        m.block((0,0,0),(w,d,1.3),10)
        m.block((-4,0,1.3),(w*.67,d*.85,1),8)
        for i in range(style+1):
            m.spin((-6,0,2.3+i*2.2),(15,14,2.2),DISK,1,16)
        m.cord([(4,0,1.9),(w*.49,0,1.9)],.68,10)
    else:
        m.spin((0,0,0),(w,d,h*.73),DISH,10 if kind!=2 else 8,24)
        m.spin((0,0,h*.21),(w*.73,d*.73,h*.48),[(.66,0),(1,.73),(.87,.91),(.39,1)],(4,6,5,0,3)[style])
        for i in range(4+style*2+kind):
            a = 2.4*i
            size = w*(.18 if kind==1 else .11)
            x,y = w*.2*cos(a),d*.19*sin(a)
            m.spin((x,y,h*.61),(size,size*.78,h*(.24+.14*cos(a))),[(.75,0),(1,.3),(.89,.65),(.52,.93),(.2,1)],(6,5,3,4,7)[style],10)
        if kind==1:
            for y in (-2,0):
                m.cord([(-w*.24,y,h*.72),(w*.53,y,h*.83)],.36,10)


def medicine(m, kind, style):
    w,d,h = m.size
    if kind==2:
        m.block((0,0,0),(w,d,h*.16),10)
        for i in range(2+style):
            step = (w-1)/(2+style)
            x = step*(i-(1+style)/2)
            m.block((x,0,h*.16),(step-.26,d-1,h*(.75-.07*(i%2))),4+i%2)
            m.block((x,0,h*.16),(step-.18,1.6,h*(.77-.07*(i%2))),7)
        return
    # Shoulder and stopper families: long-neck dropper, crock, narrow-neck vial.
    neck = (.31,.64,.5,.38)[kind]
    shoulder = (.33,.52,.47,.61,.42)[style]
    m.spin((0,0,0),m.size,[(.61,0),(.72,.055),(.73,.11),(1,shoulder*.65),(1,shoulder),
           (.84,shoulder+.1),(neck,.74),(neck,.84),(neck+.08,.85),(neck+.08,.89),
           (neck-.08,.89),(neck-.08,.8)],(1,3,2,0,3)[style],32,.025*style)
    m.spin((0,0,.87*h),(w*neck,d*neck,h*.13),[(.75,0),(.8,.26),(1+.1*style,.42),(.91,1)],11)
    if style%2:
        m.hoop((0,0,h*.8),(w*neck*.5,d*neck*.5),.18,8)
        m.block((0,-d*.48,h*.33),(w*.35,.19,h*.41),5)


def wear(m, kind, style):
    """Cut out the affected contact, not a rectangular plane of tiled dirt."""
    w,d,h = m.size
    tile = ((0,1,2,3),(4,5,6,7),(8,9,10,11),(2,6,4,1),
            (3,0,7,11),(5,8,2,9),(1,3,6,4),(7,5,11,0))[style][kind]
    if (style,kind) in ((1,0),(3,2)):
        # Tower turning mats & ribbed anti-slip nosings, never a collision step.
        # Use the tread cell on the walked center, with a bound perimeter.
        n = 5 if kind==0 else 3
        m.block((0,0,0),(w,d,h*.55),4,.09)
        for i in range(n):
            y = (i-(n-1)*.5)*(d-2)/n
            m.block((0,y,h*.55),(w-2,(d-2)/n-.32,h*.45),tile,.09)
        for s in (-1,1):
            m.block((s*(w/2-.45),0,h*.55),(.86,d,h*.45),5,.08)
    elif tile==0:
        for i in range(1+style%3):
            m.hoop((i*11,cos(i)*4,h/2),(8+i,8+i),.33,0)
        for i in range(kind+1):
            m.spin((-6+i*4,-7-cos(i*2)*3,0),(1+i*.45,1.5,.52),DISK,0,12)
    else:
        count = 3+style+kind
        for j in range(count):
            # Paired tread, scattered chips, long haul scratches, joint seepage.
            a = j*(2.4+tile*.17)
            x = w*(.16*(-1)**j if kind==0 else .31*cos(a))
            y = d*((j+.5)/count-.5)
            if kind==1:
                y += .18*d*sin(a)
            if kind==3:
                x = .14*w*sin(j*.69)
            length = w*(.18,.095,.42,.16)[kind]*(1+.57*sin(1.2*j+style))
            width = d*(.09,.078,.025,.13)[kind]*(1+.45*cos(a))
            rings = []
            for z,k in ((0,1),(h*(.33+.25*cos(j)),.8),(h*(.71+.23*cos(j)),.45)):
                ring = []
                for i in range(16):
                    t = tau*i/16
                    r = k*(1+.14*cos(5*t+j)+.06*sin(3*t+style))
                    ring.append((x+length*r*cos(t),y+width*r*sin(t),z))
                rings.append(ring)
            m.loft(rings,tile)


RECIPES = {'Ceramic':ceramic,'Document':document,'Textile':textile,'Personal':personal,
           'Meal':meal,'Medicine':medicine,'Wear':wear}


def make(row):
    category = row['category']
    style, kind = divmod(int(row['id'][-2:])-1,len(sj.OBJECTS[category][1]))
    m = Craft(row)
    if row['id'] in sj.FLOOR_MATS:
        number = int(row['id'][-2:])
        if number >= 45:
            from regions.shuangjin.d3.guild_runners import make as make_mat
        elif number >= 39:
            from regions.shuangjin.d4.court_mats import make as make_mat
        else:
            from regions.shuangjin.d3.matting import make as make_mat
        make_mat(m, number)
    else:
        RECIPES[category](m,kind,style)
    return m.finish()


def instance(data, name=None):
    import bpy
    obj = bpy.data.objects.new(name or data.name, data)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def box_hull(name, origin, size):
    import bpy
    x,y,z = origin
    w,d,h = size
    verts = [(x+i*w/2,y+j*d/2,z+k*h) for k in (0,1) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
    faces = [(0,3,2,1),(4,5,6,7)]+[(i,(i+1)%4,(i+1)%4+4,i+4) for i in range(4)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts,[],faces)
    instance(mesh)


def clear_objects():
    import bpy
    for obj in list(bpy.context.scene.objects):
        bpy.data.objects.remove(obj,do_unlink=True)


def export(rows, builder):
    import bpy
    import common_fbx as fbx
    fbx.reset_scene_cm()
    counts = []
    for row in rows:
        clear_objects()
        m = builder(row)
        instance(m.mesh())
        for i, hull in enumerate(m.hulls,1):
            box_hull(f"UBX_{row['id']}_{i:02}", *hull)
        fbx.export_shuangjin_fbx(row)
        counts.append(len(m.faces))
        clear_objects()
        for mesh in list(bpy.data.meshes):
            bpy.data.meshes.remove(mesh)
    print(f"{rows[0]['artId']}: {len(rows)} FBX, {min(counts)}..{max(counts)} tris, {sum(counts)} total")


def studio():
    import bpy
    import common_fbx as fbx
    fbx.reset_scene_cm()
    scene = bpy.context.scene
    fbx.configure_cycles_oidn(scene, samples=2, prefer_gpu=False)
    scene.cycles.device = 'CPU'
    scene.render.threads_mode = 'FIXED'
    scene.render.threads = 8
    scene.cycles.max_bounces = 2
    scene.world = bpy.data.worlds.new('Overcast')
    scene.world.node_tree.nodes['Background'].inputs['Color'].default_value = (.58,.64,.71,1)
    sun = bpy.data.lights.new('Courtyard','SUN')
    sun.energy = 3.1
    sun.angle = .25
    sun.color = (1,.86,.7)
    instance(sun).rotation_euler = (.64,-.52,0)
    cam = instance(bpy.data.cameras.new('Inspection'))
    scene.camera = cam
    cam.data.clip_end = 5000
    PREVIEW.mkdir(parents=True,exist_ok=True)
    return scene


def shade():
    import bpy
    texture = sj.ROOT/'Staging/Textures/Shuangjin'
    for mat in bpy.data.materials:
        if not mat.name.endswith(('Clamp','Dry')) or mat.node_tree.nodes.get('Image Texture'):
            continue
        family = mat.name.removesuffix('Dry').removesuffix('Clamp').removesuffix('Wrap')
        name = 'Interiors/T_Interior_' if family in ('FurnitureWood','TextilesCeramics') else 'Detail/T_SJ_'
        tree = mat.node_tree
        image = tree.nodes.new('ShaderNodeTexImage')
        image.image = bpy.data.images.load(str(texture/f'{name}{family}_D.png'),check_existing=True)
        tree.links.new(image.outputs['Color'],tree.nodes.get('Principled BSDF').inputs['Base Color'])


def render(scene, label):
    import bpy
    scene.render.filepath = str(PREVIEW/'Cycles'/f'{label}.png')
    bpy.ops.render.render(write_still=True)


def contact(scene, row, data, index):
    import bpy
    from mathutils import Vector
    size = row['spanCm']
    center = Vector((0,0,size[2]/2))
    # Parallel camera: rotate each study into the same viewing plane. Eye ray
    # from 165 cm at two metres, then raking, rear underside, profile and top.
    eye = (0,-200,165-center.z)
    for i,ray in enumerate((eye,(1,-1.6,1),(-1,2,-.75),(1,0,.02),(0,-.01,1))):
        obj = instance(data)
        obj.rotation_mode = 'QUATERNION'
        obj.rotation_quaternion = Vector(ray).to_track_quat('Z','Y').inverted()
        obj.scale = (178/hypot(*size),)*3
        obj.location = Vector(((i-2)*200,361-index*250,0))-obj.rotation_quaternion @ (center*obj.scale.x)
    label = bpy.data.curves.new(row['id'],'FONT')
    label.body = row['id']
    label.size = 21
    instance(label).location = (-480,460-index*250,0)


def sheets(rows, builder):
    import bpy
    scene = studio()
    cam = scene.camera
    cam.location.z = 600
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = 1024
    for start in range(0,len(rows),4):
        group = rows[start:start+4]
        for index,row in enumerate(group):
            contact(scene,row,builder(row).mesh(),index)
        shade()
        render(scene,group[0]['id']+'-'+group[-1]['id'][-2:])
        for obj in list(scene.objects):
            if obj.type in ('FONT','MESH'):
                bpy.data.objects.remove(obj,do_unlink=True)


def build_family(art, builder):
    catalog = sj.load_catalog()
    rows = [row for row in catalog.values() if row['artId']==art]
    folder = (sj.ROOT/rows[0]['mesh']).parent
    expected = {row['id']+'.fbx' for row in rows}
    extras = {p.name for p in folder.glob('*.fbx')}-expected
    if extras:
        raise ValueError(f'Unexpected staging files: {sorted(extras)}')
    if '--assets' in sys.argv:
        names = sys.argv[sys.argv.index('--assets')+1:]
        if not names or len(names)!=len(set(names)) or any(
                name not in catalog or catalog[name]['artId']!=art for name in names):
            raise ValueError(f'Expected unique {art} model IDs after --assets')
        export([catalog[name] for name in names],builder)
    elif '--sheets' in sys.argv:
        selected = [r for r in rows if r['id'] in sys.argv]
        sheets(selected or rows,builder)
    else:
        export(rows,builder)


if __name__ == '__main__':
    build_family('ART-030',make)
