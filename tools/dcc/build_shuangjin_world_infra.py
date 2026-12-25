"""SJ022 streets, canal, estuary and working quay. All dimensions in cm.

Blender -b --factory-startup --python-exit-code 1 -P this.py [-- --render]
Run build_shuangjin_vessels.py the same way, then project Python this.py --compose.
Only the frozen layout, catalog, terrain and Designer sources are inputs.
"""
import argparse
from contextlib import contextmanager
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import shuangjin_common as sj
from regions.shuangjin.d3 import rim_walk
from regions.shuangjin.d4 import court_stones, lantern_cross
from shuangjin_street_levels import EAST_RIBBONS, WEST_RIBBONS, warehouse_approach

ROOT = sj.ROOT
PREVIEWS = ROOT / 'Saved/Previews/DCC'  # inherited foliage builder
SHEETS = ROOT / 'Saved/Previews/ARCH-003' if __name__ == '__main__' else ROOT / 'Saved/Previews/ARCH-007'
VIEWS = ('eye', 'quarter', 'back', 'roof', 'inside', 'silhouette')
WORLD = ('Waterfront', 'Water', 'Streets')


def compose():
    from PIL import Image, ImageDraw
    catalog = sj.load_catalog()
    for folder in (*WORLD, 'Vessels', 'Connectives'):
        names = [k for k, r in catalog.items() if Path(r['mesh']).parent.name == folder]
        for start in range(0, len(names), 6):
            group = names[start:start+6]
            index = Image.new('RGB', (1536, 278*len(group)), '#262626')
            draw = ImageDraw.Draw(index)
            for i, name in enumerate(group):
                sheet = Image.new('RGB', (1024, 1024), '#b7bec6')
                with Image.open(SHEETS / f'{name}_cycles.png') as image:
                    for j, view in enumerate(VIEWS):
                        x,y = (j%2)*512, round(j//2*1024/3)
                        tile = image.crop((x+2,y+2,x+510,y+339))
                        color = (8,9,10) if view=='silhouette' else tile.convert('RGB')
                        sheet.paste(color,(x+2,y+2,x+510,y+339),tile.getchannel('A'))
                        small = sheet.crop((x,y,x+512,y+341)).resize((256,171),Image.Resampling.LANCZOS)
                        index.paste(small,(j*256,i*278+32))
                sheet.save(SHEETS / f'{name}.png')
                draw.text((8, i*278+258), name, font_size=16, fill='#ffe7b8')
            index.save(SHEETS / f'{folder}_{start//6+1}.jpg', quality=94)
        print(f'{folder}: {len(names)} sheets / {len(names)*len(VIEWS)} views')


if __name__ == '__main__' and sys.argv[1:] == ['--compose']:
    compose()
    sys.exit(0)

import bpy
import numpy as np
from mathutils import Vector
import common_fbx as fbx
from common_fbx import stable_fbx_metadata  # re-exported for legacy downstream builders

WOOD = 'WharfTimberWrap'
STONE = 'CanalMasonryWrap'
PAVE = 'StoneWrap'
TILE = 'RoofTileWrap'
SIDES = (-1, 1)
CORNERS = ((-1,-1), (1,-1), (1,1), (-1,1))


def cell(slot, column, row):
    """4x4 plate in image coordinates; keep dilated gutters outside the island."""
    pad = 16.5 / 2048
    return slot, (column/4+pad, row/4+pad, (column+1)/4-pad, (row+1)/4-pad)


PEG = cell('JoineryClamp', 1, 0)
BRONZE = cell('JoineryClamp', 1, 1)
MOSS = cell('ContactClamp', 1, 2)
STEP = cell('ContactClamp', 0, 2)


def section(x, y, width, bottom, top):
    return [(x,y+i*width/2,z) for i,z in ((-1,bottom),(1,bottom),(1,top),(-1,top))]


def box_points(center, size):
    x,y,z = center
    a,b,c = size
    return [(x+i*a/2,y+j*b/2,z+k*c/2) for k in SIDES for i,j in CORNERS]


class PortMesh:
    """Indexed sweeps. CCW sections look toward their base from the tip."""
    def __init__(self, row):
        self.row = row
        self.name = row['variant']
        self.variant = int(self.name[-2:]) if self.name[-2:].isdigit() else 0
        self.verts, self.faces, self.uvs, self.indices = [], [], [], []
        self.hulls, self.wind = [], {}
        self.smooth_ranges = []
        self.eye = self.inside = None

    def points(self, coords):
        first = len(self.verts)
        self.verts.extend(map(Vector, coords))
        return list(range(first, len(self.verts)))

    @contextmanager
    def frame(self,origin,yaw):
        """Lay out stone, grain and simple collision together in a site frame."""
        first,solid = len(self.verts),len(self.hulls)
        yield
        def transform(v):
            return Vector(sj.transform_cm(v,origin,yaw))
        self.verts[first:] = [transform(v) for v in self.verts[first:]]
        for box in self.hulls[solid:]:
            # Mesh coordinates are floats. At 200 m independently rounding
            # the eight corners can skew a narrow rail or post. Round each
            # edge once on the representable grid, then reuse it opposite.
            points = np.array([sj.transform_cm(p,origin,yaw) for p in box])
            grid = np.spacing(abs(points).max(axis=0).astype(np.float32)).astype(float)
            edges = np.rint((points[[1,3,4]]-points[0])/grid)
            foot = np.rint(points.mean(axis=0)/grid-edges.sum(axis=0)*.5)
            a,b,c = edges
            box[:] = [(foot+p)*grid for p in (0,a,a+b,b,c,c+a,c+a+b,c+b)]

    def face(self, ids, material, uv=None):
        slot, rect = material if isinstance(material, tuple) else (material, None)
        if uv is None:
            pts = [self.verts[i] for i in ids]
            normal = (pts[1]-pts[0]).cross(pts[2]-pts[0])
            u,v = ((1,2),(0,2),(0,1))[max(range(3), key=lambda i: abs(normal[i]))]
            # Dominant plane projection bounds stretch by sqrt(3) on flat faces.
            du = max(p[u] for p in pts)-min(p[u] for p in pts)
            dv = max(p[v] for p in pts)-min(p[v] for p in pts)
            # Turn the long faces of the D1 spars and gate and the two D4 galleries
            # along the vertical grain of TimberWeathered.
            weathered = (self.row.get('category')=='Junk' or self.name in
                         ('SM_Conn_Paifang_01','SM_Conn_MarketArcade_06','SM_Conn_MarketArcade_08'))
            if du>dv and (slot==WOOD or (slot=='TimberWrap' and weathered)):
                u,v = v,u
            elif slot == STONE and rect and dv > du:
                # Align the long axis of the dressed stone with its atlas
                # face, including returns and the underside of a lip.
                u,v,du,dv = v,u,dv,du
            if rect:
                a,b,c,d = rect
                x,y = min(p[u] for p in pts),min(p[v] for p in pts)
                scale = min((c-a)/du, (d-b)/dv, .004)
                uv = [((a+c)/2+(p[u]-x-du/2)*scale, 1-(b+d)/2+(p[v]-y-dv/2)*scale) for p in pts]
            else:
                uv = [(p[u]*.0024,p[v]*.0024) for p in pts]
        self.faces.append(ids)
        self.uvs.extend(uv)
        self.indices.append(self.row['slots'].index(slot))

    def loft(self, rings, mat, *, cap=None, top=None, top_uv=None):
        rows = [self.points(ring) for ring in rings]
        self.face(rows[0][::-1], cap or mat)
        self.face(rows[-1], top or cap or mat, top_uv)
        for a,b in zip(rows,rows[1:]):
            for j in range(len(a)):
                self.face([a[j-1],a[j],b[j],b[j-1]],mat)
        return rows

    def block(self, center, size):
        self.hulls.append(box_points(center, size))

    def box(self, mat, center, size, bevel=0, *, solid=False, cap=None):
        if min(size) <= 0:
            raise ValueError(f'{self.name}: invalid beam {size}')
        if solid:
            self.block(center,size)
        if not bevel:
            p = box_points(center,size)
            self.loft((p[:4],p[4:]),mat,cap=cap)
            return
        x,y,z = center
        a,b,c = (v/2 for v in size)
        s = min(bevel,.42*min(a,b,c))
        if self.row['category']=='Street' and min(a,b)>5:
            # A bedded flag needs a dressed top chamfer only. Keep the buried
            # heel square and spend the remaining triangles on wall courses.
            self.loft([[(x+i*(a-inset),y+j*(b-inset),z+dz) for i,j in CORNERS]
                       for dz,inset in ((-c,0),(c-s,0),(c,s))],mat,cap=cap)
            return
        rings = []
        for dz,inset in ((-c,s),(-c+s,0),(c-s,0),(c,s)):
            w,h,r = a-inset,b-inset,s-inset*.5
            rings.append([(x+i,y+j,z+dz) for i,j in ((-w+r,-h),(w-r,-h),(w,-h+r),(w,h-r),
                                                       (w-r,h),(-w+r,h),(-w,h-r),(-w,-h+r))])
        self.loft(rings,mat,cap=cap)

    def beam(self, mat, a, b, thickness, *, solid=False):
        a,b = Vector(a),Vector(b)
        rot = (b-a).to_track_quat('Z','Y')
        w,h = thickness if isinstance(thickness,tuple) else (thickness,thickness)
        profile = [rot @ Vector((i*w/2,j*h/2,0)) for i,j in CORNERS]
        rings = [[p+d for d in profile] for p in (a,b)]
        self.loft(rings,mat)
        if solid:
            self.hulls.append(rings[0]+rings[1])

    def tube(self, mat, path, radius, sides=8, *, cap=None):
        path = list(map(Vector,path))
        rings, right = [], None
        for i,p in enumerate(path):
            axis = (path[min(i+1,len(path)-1)]-path[max(0,i-1)]).normalized()
            right = axis.orthogonal().normalized() if right is None else (right-axis*axis.dot(right)).normalized()
            up = axis.cross(right)
            r = radius[i] if isinstance(radius,(list,tuple)) else radius
            rings.append([p+r*(math.cos(t)*right+math.sin(t)*up) for t in (j*math.tau/sides for j in range(sides))])
        return self.loft(rings,mat,cap=cap)

    def create(self, *, preview=False):
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.verts, [], self.faces)
        if self.smooth_ranges:
            # Preserve hard courses and flat end cuts beside carved surfaces.
            smooth = np.zeros(len(self.faces), dtype=np.bool_)
            for start, end in self.smooth_ranges:
                smooth[start:end] = True
            mesh.polygons.foreach_set('use_smooth', smooth)
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.collection.objects.link(obj)
        fbx.ensure_materials(obj, self.row['slots'])
        mesh.polygons.foreach_set('material_index', np.asarray(self.indices, dtype=np.int32))
        uv = mesh.uv_layers.new(name='UVMap')
        uv.data.foreach_set('uv', np.array(self.uvs, dtype=np.float32).ravel())
        if self.wind:
            weights = mesh.color_attributes.new(name='WindWeights', type='FLOAT_COLOR', domain='CORNER')
            mesh.color_attributes.active_color = weights
            colors = [self.wind.get(loop.vertex_index,(0,0,0,1)) for loop in mesh.loops]
            weights.data.foreach_set('color', np.asarray(colors,dtype=np.float32).ravel())
        if mesh.validate():
            raise ValueError(f'{self.name}: invalid geometry')
        mesh.update()
        if preview:
            return obj
        for i,pts in enumerate(self.hulls,1):
            name = f"{self.row['collision']}_{self.name}_{i:02}"
            if self.row['collision']=='UCX':
                hull = fbx.create_convex_collision_from_points(name,[Vector(p)/100 for p in pts])
            else:
                data = bpy.data.meshes.new(name)
                data.from_pydata(pts,[],[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
                hull = bpy.data.objects.new(name,data)
                bpy.context.collection.objects.link(hull)
            hull.hide_render = True
        return obj


def terrain():
    image = bpy.data.images.load(str(ROOT/'Staging/Terrain/T_Shuangjin_H16.png'))
    image.colorspace_settings.name = 'Non-Color'
    pixels = np.empty(1009*1009*4, dtype=np.float32)
    image.pixels.foreach_get(pixels)
    return (np.rint(pixels.reshape(1009,1009,4)[::-1,:,0]*65535)-32768)*(100/128)


def water(m, heights):
    # A single connected 1 m inland union rather than overlapping ribbons.
    # Both sheets carry identical world UV and identical metre edges at the cut.
    seam = sj.SEAM_X_CM//100
    if m.row['category']=='Canal':
        wet = heights[432:588,504+seam:544] <= 15
        cells = wet[:-1,:-1] | wet[1:,:-1] | wet[:-1,1:] | wet[1:,1:]
        points = {}
        for j,i in np.argwhere(cells):
            face = []
            for x,y in ((i,j),(i+1,j),(i+1,j+1),(i,j+1)):
                if (x,y) not in points:
                    points[x,y] = m.points([((x+seam)*100,(y-72)*100,0)])[0]
                face.append(points[x,y])
            m.face(face,'WaterWrap',[(m.verts[p].x*.003,m.verts[p].y*.003) for p in face])
        x,y = -10400,-6200
    else:
        # Grade offshore cells to the preserved vista. Do not split the seam
        # where dry land covers the grid, or leave long fans across the berths.
        west, north, _, east, south, _ = m.row['boundsCm']
        xs = [*np.linspace(west,-32000,25)[:-1],*range(-32000,seam*100+1,125)]
        ys = [*range(north,-30000,5000),*range(-30000,30000,100),*range(30000,south+1,5000)]
        prev = None
        for y in ys:
            extra = list(range(seam*100+500, east+1,500)) if abs(y)>=10000 else []
            row = m.points((x,y,0) for x in xs+extra)
            if prev:
                for i in range(min(len(row),len(prev))-1):
                    face = [prev[i],prev[i+1],row[i+1],row[i]]
                    m.face(face,'WaterWrap',[(m.verts[p].x*.003,m.verts[p].y*.003) for p in face])
            prev = row
        x,y = -19100,-1800
    m.eye = ((x,y,175),(x+480,y+90,0))
    m.inside = ((-14000,-6080,185),(x,-6200,0))


def newel(m,x,y,base,top,stone=False):
    mat = STONE if stone else WOOD
    size = 28 if stone else 19
    m.box(mat,(x,y,(base+top-12)/2),(size,size,top-base-12),1.7)
    if stone:
        m.tube(mat,[(x,y,top-h) for h in (18,12,5,0)],(13,17,17,13),16)
    else:
        m.box(mat,(x,y,top-7),(size+6,size+6,14),2.8)
    m.box(BRONZE if not stone else STONE,(x,y,top-20),(size+2,size+2,5),.8)
    m.box(mat,(x,y,base+9),(size+5,size+5,23),1)


def railing(m, xs, y, level, height, stone=False):
    mat = STONE if stone else WOOD
    for x in xs:
        newel(m,x,y,level(x),level(x)+height,stone)
    for a,b in zip(xs,xs[1:]):
        za,zb = level(a),level(b)
        m.block(((a+b)/2,y,(za+zb+height)/2),(b-a,24,height))
        for dz in (19,height-22):
            m.beam(mat,(a,y,za+dz),(b,y,zb+dz),(17,12))
        if stone:
            m.loft([section(x,y,13,level(x)+19,level(x)+height-22) for x in (a,b)],STONE)
            for side in SIDES:
                for dz in (29,height-32):
                    m.beam(STONE,(a,y+side*7,za+dz),(b,y+side*7,zb+dz),5)
                for x in (a+23,b-23):
                    m.box(STONE,(x,y+side*7,level(x)+height/2),(6,6,height-62),.7)
        else:
            n = max(3,round((b-a)/19))
            for i in range(1,n):
                x = a+(b-a)*i/n
                m.box(WOOD,(x,y,za+(zb-za)*i/n+height/2),(6,8,height-42))


def pile(m,x,y,top):
    m.tube(WOOD,[(x,y,-340),(x,y,top-9),(x,y,top)],(19,18,16),12,cap=PEG)
    for dz in (14,21,28):
        m.tube(BRONZE if dz==21 else WOOD,[(x,y,top-dz-4),(x,y,top-dz)],20,12)
    # Caulked waterline hoops stand proud of the salt-stained shaft.
    for z in (-12,12):
        m.tube(BRONZE,[(x,y,z),(x,y,z+4)],19.6,14)
    m.block((x,y,(top-340)/2),(36,36,top+340))


def bridge(m):
    length,width,_ = m.row['spanCm']
    start = m.row['sockets']['Approach'][2]
    center = length/2
    stone = m.row['category']=='StoneArch'
    market = m.name=='SM_Port_StoneArch_03'
    n = m.variant
    crown = start+220
    flat = 100+22*n
    def level(x):
        return crown-220*max(0,abs(x-center)-flat)/(center-flat)
    if stone:
        radius = center*(.70+.032*n)
        def soffit(x):
            return (crown-85)*math.sqrt(max(0,1-((x-center)/radius)**2))
        arc = [center-radius*math.cos(math.pi*i/40) for i in range(41)]
        nodes = sorted(set([0,*arc,center-flat,center+flat,length]))
        m.loft([section(x,0,width-38,soffit(x),level(x)-13) for x in nodes],STONE)
        for a,b in zip(nodes,nodes[1:]):
            bottom = min(soffit(a),soffit(b))
            if market:
                # A single box under the long abutment came up through
                # four treads. Keep the soffit and the entire water opening.
                # Each shorter box overlaps the 28 cm stair bed, below its
                # walking surface even at the low end of the interval.
                cuts = np.linspace(a,b,1+max(1,math.ceil(abs(level(b)-level(a))/12)))
                for l,r in zip(cuts,cuts[1:]):
                    top = min(level(l),level(r))-13
                    m.block(((l+r)/2,0,(top+bottom)/2),(r-l,width-38,top-bottom))
            else:
                top = max(level(a),level(b))-12
                m.block(((a+b)/2,0,(top+bottom)/2),(b-a,width-38,top-bottom))
        for side in SIDES:
            x = center+side*(center+radius)/2
            m.box(STONE,(x,0,-164),(center-radius,width,352),3,solid=True)
            for z in (12,48):
                m.box(STONE,(x,0,z),(center-radius,width-4,36),2)
            # Individually dressed radial voussoirs with an outer drip course.
            for i in range(40):
                for low,high,depth in ((0,42,29),(42,51,35)):
                    rings = []
                    for j in (i+.013,i+.987):
                        t = math.pi*j/40
                        rings.append([(center-(radius+r)*math.cos(t),side*(width-depth)/2+dy*depth/2,
                                       (crown-85+r)*math.sin(t)) for r,dy in ((low,-1),(low,1),(high,1),(high,-1))])
                    m.loft(rings,STONE)
    else:
        for key,(x,y,z) in m.row['sockets'].items():
            if key.startswith('Pile'):
                pile(m,x,y,level(x)+38)
                # Seat the knee in the *uphill* stringer, not the pile datum.
                seat = x+math.copysign(185+25*n,center-x)
                m.beam(WOOD,(x,y,164),(seat,y,level(seat)-29),20)
                if y>0:
                    m.box(WOOD,(x,0,level(x)-66),(36,width,32),1.5,solid=True)
        for side in SIDES:
            x = center+side*(center-68)
            m.box(STONE,(x,0,(start-355)/2),(136,width,325+start),2,solid=True)
            for y in (side*68,side*(width/2-34)):
                for a,b in zip((0,center-flat,center+flat),(center-flat,center+flat,length)):
                    m.loft([section(u,y,23,level(u)-52,level(u)-12) for u in (a,b)],WOOD)
    for side in SIDES:
        count = 4+n%3
        xs = list(np.linspace(20,center-flat,count+1))+list(np.linspace(center+flat,length-20,count+1))
        y = side*(width/2-22)
        railing(m,xs,y,level,120,stone)
        # Continuous raking kerb seats the panels and closes the tread returns.
        m.loft([section(x,y,40,level(x)-36,level(x)+17) for x in (0,center-flat,center+flat,length)],
               STONE if stone else WOOD)
        if not stone:
            for a,b in zip(xs,xs[1:]):
                m.beam(WOOD,(a,side*168,level(a)-27),(b,side*168,level(b)-27),28)
        for x in (xs[0],xs[-1]):
            m.box(WOOD if stone else BRONZE,(x,side*(width/2-22),level(x)+86),(32,33,8),1,cap=PEG)
    count = 14+n
    for i in range(2*count+1):
        j = min(i,2*count-i)
        run = (center-flat)/count
        x = (i+.5)*run if i<count else length-(j+.5)*run if i>count else center
        z = start+j*220/count
        span = run if j<count else 2*flat
        if market:
            m.block((x,0,z-14),(span,width-48,28))
            market_flags(m,x,0,z,span,width-48,False,i,bridge=True)
        else:
            m.box(STONE if stone else WOOD,(x,0,z-14),(span,width-48,28),1,solid=True)
    m.eye = ((-155,-75,start+175),(470,25,level(470)+40))
    m.inside = ((center,-480,162),(center+130,100,280))


def freight_skids(m,level):
    """Drying slats between the piles. Keep both line leads and the ship
    transfers open, with at least 240 cm free along the centre of the pier."""
    for x,y,w in ((747,177,290),(1516,179,216),(1848,-177,281),(2049,-179,90)):
        z = level(x)
        if level(x-w/2)!=z or level(x+w/2)!=z:
            raise ValueError('Load crosses pier step')
        # Cross-bearers, a closed top and a paired bronze staple at each
        # end. The deck's transverse grain turns with the skids.
        m.block((x,y,z+6.5),(w,106,13))
        for u in (-w*.4,0,w*.4):
            m.box(WOOD,(x+u,y,z+4),(10,105,8),.7)
        for i in range(5):
            v = y+(i-2)*21.2
            m.box(WOOD,(x,v,z+10.5),(w,21.2,5),.34)
            for s in SIDES:
                m.tube(BRONZE,[(x+s*w*.4,v,z+t) for t in (12.7,13.18)],1.2,8)
        for s in SIDES:
            u = x+s*(w/2-6)
            m.tube(BRONZE,[(u,y+j,z+t) for j,t in
                           ((-6,8.5),(-6,5),(-5,4),(5,4),(6,5),(6,8.5))],1,8)
    # Hawsers laid flat at each free end. Taper the last turn onto the
    # deck and keep every bight short of the rubbing sill.
    for x,y,turns,phase in ((840,-193,5,.1),(1615,-180,6,1.3),(1819,188,4,2)):
        path = []
        z = level(x)+2.5
        for a in np.linspace(0,turns*math.tau,turns*24+1):
            r = 8+5.2*a/math.tau
            t = a+phase
            path.append((x+1.14*r*math.cos(t),y+r*math.sin(t),z+.13*math.sin(t*5)))
        m.tube(WOOD,path,2.54,8)
        for end in (0,-1):
            i = 1 if not end else -2
            a,b = Vector(path[end]),Vector(path[i])
            m.tube(BRONZE,[a,a.lerp(b,.72)],2.7,8)


def freight_tread(m, middle, end):
    """A half-rise landing on the low deck between the two rubbing strips."""
    pitch = 25+2*m.variant
    top = end+10
    m.block((middle+pitch,0,end+5),(2*pitch+.04,490,10))
    # Two scarfed boards. Stagger the seams across the width of the pier
    # and put the retaining straps out of the direct line of the wheels.
    for i in (0,1):
        a,b = middle+i*pitch,middle+(i+1)*pitch
        seam = (116+8*m.variant)*(-1 if (i+m.variant)%2 else 1)
        for side in SIDES:
            def ring(dz,inset):
                def edge(x,outer):
                    return side*(245-inset) if outer else seam+.68*(x-a-pitch/2)+side*inset
                return [(x,edge(x,v==side),top+dz) for u,v in CORNERS
                        for x in [a+inset if u<0 else b-inset]]
            cap = ring(0,.72)
            uv = [((x+91*side)*.0024,(y+147*i)*.0024) for x,y,z in cap]
            m.loft([ring(-10.4,.25),ring(-.74,0),cap],WOOD,top_uv=uv)
            for u in (6,pitch-6):
                x,y = a+u,side*226
                m.tube(PEG,[(x,y,top-2),(x,y,top+.25)],1.5,10)
        x = (a+b)/2
        m.box(BRONZE,(x,seam,top-.4),(7,30,1.38),.42)
        for side in SIDES:
            y = seam+side*11
            m.tube(BRONZE,[(x,y,top),(x,y,top+.57)],1.32,10)
    for side in SIDES:
        x,y = middle+2*pitch,side*206
        m.box(BRONZE,(x,y,end+5),(.94,22,6.6),.19)
        for v in (-7,7):
            m.tube(PEG,[(x,y+v,end+5),(x+.8,y+v,end+5)],1.15,8)


def raking_rail(m, path, y, profile, height, cap=WOOD):
    """Unroll the cut timber along its length, including the inclined run."""
    rings = [m.points([(x,y+v,height(x)+h) for v,h in profile]) for x in path]
    m.face(rings[0][::-1],cap)
    m.face(rings[-1],cap)
    length = 0
    for start,stop,a,b in zip(path,path[1:],rings,rings[1:]):
        end = length+math.hypot(stop-start,height(stop)-height(start))
        u = .11
        for j in range(len(profile)):
            v = u+math.dist(profile[j-1],profile[j])*.0024
            m.face([a[j-1],a[j],b[j],b[j-1]],WOOD,
                   [(u,length*.0024),(v,length*.0024),(v,end*.0024),(u,end*.0024)])
            u = v
        length = end


def landing_grip(m, level, first, last):
    """A single raking handrail, leaving the opposite edge open to the boat."""
    y = 165
    # Ease into level grips at both ends. The rail is a continuous
    # octagonal sweep. Its simple collision follows the same three runs.
    a,b = first-10,last+8
    def height(x):
        return 275-100*max(0,min(1,(x-a)/(b-a)))
    grip = ((-5,-6),(5,-6),(7,-4),(7,3),(4,6),(-4,6),(-7,3),(-7,-4))
    lower = ((-3,-48),(3,-48),(4,-47),(4,-41),(3,-40),(-3,-40),(-4,-41),(-4,-47))
    for profile,path,material,w,dz,h in ((grip,(127,a,b,492),PEG,7,0,6),
                                         (lower,(154,a,b,471),WOOD,4,-44,4)):
        raking_rail(m,path,y,profile,height,material)
        for start,stop in zip(path,path[1:]):
            p,q = (Vector((x,y,height(x)+dz)) for x in (start,stop))
            along = (q-p).normalized()
            across = Vector((0,1,0))
            up = along.cross(across)
            m.hulls.append([(p+q)/2+along*i*((q-p).length/2)+across*j*w+up*k*h*up.z
                            for k in SIDES for i,j in CORNERS])
    # Cap the existing shore and middle pile, then land the third post
    # on the first full-width board of the open lower platform.
    for x in (154,371,471):
        z = level(x)+(62 if x!=471 else 0)
        h = height(x)-z-10
        m.box(WOOD,(x,y,z+h/2),(15,15,h),1)
        m.block((x,y,z+(h+5)/2),(15,15,h+5))
        m.box(WOOD,(x,y,z+4),(21,21,8),1.1)
        m.box(BRONZE,(x,y,z+7),(22,22,3),.48)
        saddle = ((-7,-15),(7,-15),(9,-13),(9,-7),(6,-5),(-6,-5),(-9,-7),(-9,-13))
        raking_rail(m,(x-11,x+11),y,saddle,height)
        m.tube(BRONZE,[(x,y-10,height(x)-10),(x,y+10,height(x)-10)],2.1,10)
    for x in (205,253,296,334,420):
        m.box(WOOD,(x,y,height(x)-23),(6,6,39),.75,solid=True)


def timber_deck(m):
    length,width,_ = m.row['spanCm']
    start,end = (m.row['sockets'][k][2] for k in ('Approach','Exit'))
    freight = m.row['category']=='FreightPier'
    n = m.variant
    middle = length*(.22+.065*n)
    steps = 1 if freight else math.ceil((start-end)/16)
    run = 32 if freight else min(37,(length-410)/steps)
    if m.name=='SM_Port_Landing_01':
        # The first 194 cm are inside Embankment_01. Leave a 43 cm
        # head board outside it, then seven rises and a 253 cm berth.
        run = 35
        middle = 237+run*(steps-1)/2
    def level(x):
        return start-(start-end)*max(0,min(steps,round((x-middle)/run+steps/2)))/steps
    cuts = [0,*[middle+run*(i-steps/2+.5) for i in range(steps)],length]
    for a,b in zip(cuts,cuts[1:]):
        z = level((a+b)/2)
        m.box(WOOD,((a+b)/2,0,z-19),(b-a,width-44,24))
        m.block(((a+b)/2,0,z-21),(b-a,width,42))
        boards = max(1,round((b-a)/(25+2*n)))
        for i in range(boards):
            x = a+(b-a)*(i+.5)/boards
            m.box(WOOD,(x,0,z-4),((b-a)/boards-.25,width-40,8),.55)
        for side in SIDES:
            m.box(WOOD,((a+b)/2,side*(width/2-10),z-17),(b-a,20,32),1.2)
            m.box(WOOD,((a+b)/2,side*(width/2-49),z-44),(b-a,25,29),1)
    m.box(STONE,(36,0,(start-380)/2),(72,width-12,start+300),2,solid=True)
    stations = []
    for key,(x,y,z) in m.row['sockets'].items():
        if key.startswith('Pile'):
            pile(m,x,y,level(x)+56+6*(n%2))
            if y>0:
                stations.append(x)
                m.box(WOOD,(x,0,level(x)-67),(31,width,22),1)
    if freight:
        if n==3:
            freight_skids(m,level)
        for side in SIDES:
            y = side*(width/2-35)
            for a,b in zip(stations,stations[1:]):
                x = (a+b)/2
                pile(m,x,y,level(x)-29)
                for u,v in ((a,x),(b,x)):
                    m.beam(WOOD,(u,y,-25),(v,y,level(v)-50),19)
            # Open transfer bays. Only a low rubbing sill and recessed bronze
            # dogs between the pile heads; no slated enclosure at eye height.
            for a,b in zip(stations,stations[1:]):
                m.box(WOOD,((a+b)/2,y,end+6),(b-a,19,16),1.6)
                for u in (a+62,b-62):
                    m.box(BRONZE,(u,y,end+14),(12,20,3),.6)
    else:
        # The timber stair bears on two masonry cheek walls below the deck.
        for side in SIDES:
            for a,b in zip(cuts,cuts[1:]):
                z = level((a+b)/2)-30
                m.box(STONE,((a+b)/2,side*(width/2-36),(z-340)/2),
                      (b-a,38,z+340),solid=True)
                m.box(STONE,((a+b)/2,side*(width/2-36),z-8),(b-a,49,16),1.1)
        for k in range(n):
            x = length-38-k*48
            m.box(WOOD,(x,0,end-47),(19,width-20,32),1)
    for side in SIDES:
        for i in range(5):
            m.box(STONE,(46,side*(width/2-53),start-57-i*37),(91,86,36.6),1.4)
        newel(m,23,side*(width/2-23),start,start+120)
        m.block((23,side*(width/2-23),start+60),(22,22,120))
    if m.name=='SM_Port_Landing_01':
        landing_grip(m,level,cuts[1],cuts[-2])
    if freight and n in (1,2,4):
        # The third pier and its two skids are a protected loading scene.
        freight_tread(m,middle,end)
    m.eye = ((-90,65,start+175),(420,0,end+15))
    m.inside = ((length+240,-250,175),(length-240,0,64))


def masonry(m):
    length,width,_ = m.row['spanCm']
    start,end = (m.row['sockets'][k][2] for k in ('Approach','Exit'))
    n = m.variant
    if m.row['category']=='WaterStair':
        count = math.ceil((start-end)/17)
        run = length/(count+1)
        for i in range(count+1):
            z = start+(end-start)*i/count
            x = run*(i+.5)
            m.box(STONE,(x,0,(z-360)/2),(run,width-48,z+320))
            # One box per course includes both split capstones above the core.
            m.block((x,0,(z-340)/2),(run,width-48,z+340))
            joint = (-1)**i*(18+6*n)
            for a,b in ((-126,joint),(joint,126)):
                # Split, bevel and undercut the nosing. The projecting lip
                # catches a broken highlight above the damp riser at eye level.
                m.box(STONE,(x,(a+b)/2,z-12),(run,b-a-.45,22),1.2)
                m.box(STONE,(x+.8,(a+b)/2,z-2.7),(run+1.35,b-a-.55,5.4),.85)
            for side in SIDES:
                rise = 13 if n!=2 or side==1 else (start-z)*.65+16
                m.box(STONE,(x,side*136,(z+rise-354)/2),(run,20,z+rise+326))
                m.block((x,side*136,(z+rise-340)/2),(run,20,z+rise+340))
                m.box(STONE,(x,side*138,z+rise-8),(run-.28,24,16),1.3)
                for course in range(math.ceil((z+rise-16+340)/37)):
                    height = min(37,z+rise-16+340-course*37)
                    m.box(STONE,(x,side*146,z+rise-16-course*37-height/2),
                          (run-.3,7,height*.99),.95)
        for side in SIDES:
            newel(m,18,side*132,start,start+120,True)
            m.box(WOOD,(18,side*132,start+85),(30,31,5),.8,cap=BRONZE)
            m.block((18,side*132,start+60),(28,28,120))
        m.eye = ((length+215,-125,175),(length/2,0,start*.48))
        m.inside = ((-60,0,start+175),(length,0,20))
        return
    # The middle repeat of the market quay straddles the north mouth of
    # the cross canal. Leave a real opening; street returns close only the
    # two dry repeats. Never build a solid dam across the navigation slot.
    spans = {3:((0,1700),(2960,length)),
             4:((0,4050),(4350,length))}.get(n,((0,length),))
    for lo,hi in spans:
        x = (lo+hi)/2
        m.box(STONE,(x,0,(start-360)/2),(hi-lo,width-35,start+320))
        m.block((x,0,(start-340)/2),(hi-lo,width-10,start+340))
        count = math.ceil((hi-lo)/(125+8*n))
        for side in SIDES:
            courses = math.ceil((start+320)/43)
            h = (start+320)/courses
            for i in range(courses):
                edges = [lo,*[lo+(hi-lo)*(j+.27*(-1)**i)/count for j in range(1,count)],hi]
                for a,b in zip(edges,edges[1:]):
                    m.box(STONE,((a+b)/2,side*175,start-20-(i+.5)*h),(b-a-.4,21,h-.35),1.3)
        for a,b in zip(np.linspace(lo,hi,count+1),np.linspace(lo,hi,count+1)[1:]):
            m.box(STONE,((a+b)/2,0,start-11),(b-a-.25,width,22),1.4)
    # A pair of carved mooring posts instead of opaque panels at the
    # bridge/landing junctions. Keep the center and stair throats clear.
    for x in (46,length-46):
        y = 161 if n%2 else -161
        m.tube(STONE,[(x,y,start+z) for z in (0,9,14,30,89,101,114,120)],
               (26,26,21,15,14,23,23,17),20)
        for z in (37,43,49):
            m.tube(WOOD,[(x,y,start+z),(x,y,start+z+5.7)],17,16,cap=BRONZE)
        m.block((x,y,start+60),(32,32,120))
    m.eye = ((-60,45,start+175),(540,0,start))
    m.inside = ((415,-540,175),(590,0,60))


def shed(m):
    length, width = m.row['spanCm'][:2]
    top = m.row['boundsCm'][5]
    low_z = m.row['boundsCm'][2]
    n = m.variant
    bays = n+1
    xs = list(np.linspace(-268, 268, bays+1))
    for side in SIDES:
        y = side*193
        for x in xs:
            m.box(STONE,(x,y,20),(50,50,40),4)
            m.tube(WOOD,[(x,y,34),(x,y,350)],(17,14),12)
            m.block((x,y,175),(36,36,350))
            for z,w in ((318,37),(335,54),(352,79)):
                m.box(WOOD,(x,y,z),(w,w*.8,18),1.6,cap=PEG)
            for sign in SIDES:
                m.beam(WOOD,(x,y,276),(x+sign*65,y,348),13)
            if side>0:
                m.box(WOOD,(x,0,358),(18,475,22),1.3)
        m.box(WOOD,(0,y,367),(654,24,24),1.5)
    if low_z < 0:
        # Extend cross-braced timber pilings & stepped stone pile-caps down to
        # local low_z (-225 cm = world Z -215 cm, below canal bed H16 ~ -198 cm).
        # Collars (64x64 at Z in [-34,-2]) and footings (72x72 at Z in [-225,-185])
        # clear frozen D1 55x55x220 cm caissons (Z in [-220,0]) with >= 2 cm margin
        # on every face so zero Z-fighting occurs on D1 OA_D1_01/02 (DEC-136).
        for side in SIDES:
            y = side * 193
            for x in xs:
                m.box(STONE, (x, y, -18), (68, 68, 32), 2.5)
                m.tube(WOOD, [(x, y, low_z + 10), (x, y, -2)], (18, 17), 12)
                m.box(STONE, (x, y, (low_z + (low_z + 40)) / 2), (76, 76, 40), 3.0)
                m.block((x, y, low_z / 2), (68, 68, -low_z))
            lower = max(low_z + 52, -168)  # Keep the full brace above the 40 cm stone shoe.
            for x0, x1 in zip(xs, xs[1:]):
                mid = (x0 + x1) / 2
                span = (x1 - x0) - 70
                if span > 10:
                    m.box(WOOD, (mid, y, -48), (span, 14, 16), 1.2)
                    m.box(WOOD, (mid, y, lower), (span, 14, 16), 1.2)
                m.beam(WOOD, (x0 + 34, y, lower), (x1 - 34, y, -48), 12)
                m.beam(WOOD, (x0 + 34, y, -48), (x1 - 34, y, lower), 12)
    m.box(WOOD,(0,0,top-50),(658,24,32),2)
    for x in np.linspace(-265,265,bays+1):
        m.box(WOOD,(x,0,(top+306)/2),(19,23,top-414),1)
        for side in SIDES:
            m.beam(WOOD,(x,0,top-56),(x,side*126,367),14)
    # Concave tile beds, exposed rafter ends, jointed rolls and lifted corners.
    def roof(x,y):
        return 381+(top-410)*(1-abs(y)/265)**1.65+26*(abs(x)/345)**5
    for side in SIDES:
        ys = [side*j*53 for j in range(6)]
        for a,b in zip(ys,ys[1:]):
            low,high = sorted((a,b))
            m.loft([[(x,y,roof(x,y)+dz) for y,dz in ((low,-9),(high,-9),(high,0),(low,0))]
                    for x in np.linspace(-345,345,17)],TILE)
            m.beam(TILE,(0,a,roof(0,a)-5),(0,b,roof(0,b)-5),(680,12),solid=True)
        for i,x in enumerate(np.linspace(-334,334,45)):
            m.tube(TILE,[(x,y*.98,roof(x,y*.98)) for y in ys],5,8)
            m.tube(TILE,[(x,side*y,roof(x,y)) for y in (247,259)],6,12)
            for y in (106,212):
                m.tube(TILE,[(x,side*t,roof(x,t)) for t in (y-3,y+3)],5.9,10)
            if i%2==0:
                for a,b in zip(ys,ys[1:]):
                    m.beam(WOOD,(x,a,roof(x,a)-14),(x,b,roof(x,b)-14),11)
    m.tube(TILE,[(x,0,top-10-26*(1-(abs(x)/345)**5)) for x in np.linspace(-345,345,29)],10,12)
    m.eye = ((-640,-210,175),(0,0,255))
    m.inside = ((-262,65,175),(75,0,360))


def port(m):
    family = m.row['category']
    if family in ('StoneArch','TimberBridge'):
        bridge(m)
    elif family in ('FreightPier','Landing'):
        timber_deck(m)
    elif family in ('Embankment','WaterStair'):
        masonry(m)
    elif family=='BoatShed':
        shed(m)
    else:
        raise ValueError(family)


def grade(h,x,y):
    return float(h[504+round(y/100),504+round(x/100)])


FLAG = 'CurvedFlagstoneClamp'
SILL = (FLAG, (402.5/2048,798.5/2048,1646.5/2048,970.5/2048))


def course_uv(u,v):
    # Eight texels of filter margin inside the clamped stone chart.
    return .004+.992*u, .996-.992*v


RAISED_SILLS = {'BLD_D1_027','BLD_D2_064','BLD_D2_065'}


# West-side recesses in the two streets flanking the lantern steps.
# Street, centre station, cutback from the kerb, finished rises above
# the kit sill in cm. Four arc intervals give a 4.2 m mouth. The inn
# has an outward leaf and needs a level stone bed through its full arc.
D4_RECESSES = {
    'BLD_D4_029': ('LNK_D4_LanternStreetWest', 213, 157, ()),
    'BLD_D4_040': ('LNK_D4_TeahouseRidgeLane', 25, 176, (9,17)),
    'BLD_D4_044': ('LNK_D4_TeahouseRidgeLane', 103, 130, (12,24)),
    'BLD_D4_045': ('LNK_D4_TeahouseRidgeLane', 122, 193, (12,)),
    'BLD_D4_046': ('LNK_D4_TeahouseRidgeLane', 142, 151, ()),
    'BLD_D4_050': ('LNK_D4_TeahouseRidgeLane', 220, 176, ()),
    'BLD_D4_052': ('LNK_D4_TeahouseRidgeLane', 259, 151, (12,24,36)),
}


# Surveyed outer course levels at the eight new thresholds. Leave the
# central ribbon untouched and fall towards the cartway in shallow courses.
D3_APRONS = {51: 564, 52: 564, 53: 561, 54: 542,
             55: 544, 56: 626, 57: 659, 58: 661}


def customs_apron(m, length, top, bond):
    """Cross-bonded apron flanked by open stone gullies and curb returns."""
    terrace_course(m, -145, 145, -length, 0, top, bond, depth=48)
    for side in SIDES:
        m.box(STONE, (side*153, -length/2, top-14), (16, length, 20), .6, solid=True)
        for i in range(2):
            m.box(STONE, (side*171, -(i+.5)*length/2, top-17),
                  (20, length/2, 38), 1.1, solid=True)


def customs_bank(m):
    # Back the running bond with a continuous recessed core. Bury the toe
    # below the low end of the lane and run the coping back into the hill.
    start, end = -20000, -15200
    m.box(STONE, (14725, (start+end)/2, 1059), (550, end-start, 558), solid=True)
    for course in range(12):
        cap = course == 11
        width = 120 if cap else 100
        cuts = [start, *range(start + (width//2 if course%2 else width), end, width), end]
        for index, (a,b) in enumerate(zip(cuts,cuts[1:])):
            face = 14424 if cap else 14430 + (index*7+course*3)%4
            back = 15000 if cap else 14464
            m.box(STONE, ((face+back)/2, (a+b)/2, 880+40*course),
                  (back-face, b-a-1.2, 40 if cap else 39), 1.2)
    # Closed returns at the low street mouth beside the parapet.
    for i in range(11):
        terrace_course(m, 14000+40*i, 14040+40*i, -16920, -16600,
                       783+18*i, i, along_x=False, depth=228)


def customs_returns(m, layout):
    # The long retaining wall has a buried shoe. Place its drainage toe
    # below the parapet, inside the street's surveyed eastern bound.
    for row in layout['Connectives']:
        key = row['id']
        if key not in ('CONN_D3_109', 'CONN_D3_110', 'CONN_D3_111', 'CONN_D3_112'):
            continue
        with m.frame(row['centerCm'], row['yawDeg']):
            if key == 'CONN_D3_112':
                terrace_course(m, -480, 480, -160, -70, -42, 8, depth=116)
            else:
                span, half = (420, 260) if key == 'CONN_D3_109' else (270, 58)
                terrace_course(m, -span, span, -half, half, -.5, 5, depth=52)
                for side in SIDES:
                    m.box(STONE, (0, side*(half+9), -22), (2*span, 18, 36), .8, solid=True)
                    m.box(STONE, (0, side*(half+26), -21), (2*span, 16, 42), 1, solid=True)


def front_steps(m,lot,h):
    """The long fifth-course stone runs crosswise, including oblique shopfronts."""
    if lot['id']=='LM_MartialHall':
        return  # Its full flight and landing are integral to the plaza.
    x,y,z = m.row['sockets']['Sill_'+lot['id']]
    dx,dy = sj.transform_cm((0,-1,0),(0,0,0),lot['yawDeg'])[:2]
    def step(u,v,top,width,run,depth,mat,solid=False):
        def point(along,cross,dz):
            return (x+along*dx-cross*dy,y+along*dy+cross*dx,top+dz)
        def ring(a,b,dz):
            return [point(u+a*i,v+b*j,dz) for i,j in CORNERS]
        a,b = run/2,width/2
        if solid:
            m.hulls.append(ring(a,b,-depth)+ring(a,b,0))
        if mat==SILL:
            l,t,r,f = SILL[1]
            m.loft([ring(a,b,-depth),ring(a,b,-1),ring(a-1,b-1,0)],PAVE,top=FLAG,
                   top_uv=[(l,1-t),(l,1-f),(r,1-f),(r,1-t)])
        else:
            m.loft([ring(a,b,-depth),ring(a,b,0)],mat)
    if lot['id'] in ('BLD_D5_108', 'BLD_D5_109', 'BLD_D5_110'):
        from regions.shuangjin.d5.orchard_walk import threshold
        with m.frame((x, y, z), lot['yawDeg']):
            threshold(m, lot['id'], terrace_course)
        return
    if lot['id']=='BLD_D5_103':
        # Run past the bevel of the hutong. The other half of the
        # portal already meets the high stones of the spool court.
        step(21, 0, z+.55, 266, 44, 36, SILL, True)
        for sign in SIDES:
            step(21, sign*141, z+4.55, 18, 44, 40, STONE, True)
        with m.frame((x, y, z), lot['yawDeg']):
            for i, (a, b, dz) in enumerate(((43, 107, 2.5), (107, 172, 4), (172, 239, 5.75))):
                terrace_course(m, -150, 150, -b, -a, dz, i, depth=55, joint=.74)
            # Bind the slatted scraper to a pair of narrow runners.
            for u in (-119, -60):
                m.box(WOOD, (u, -75, 2.84), (5, 48, .88), .14)
            for j in range(11):
                m.box(WOOD, (-89, -96+4.2*j, 3.82), (80-j%3, 3.82, 1.28), .32)
            for u in (-119, -60):
                for delta in (-.8, .8):
                    x0 = u+delta
                    path = [(x0, -98.5, 2.96), (x0, -98.45, 4.2)]
                    for j in range(11):
                        y0 = -96+4.2*j
                        path.extend(((x0, y0-1.85, 4.34), (x0, y0, 4.58), (x0, y0+1.85, 4.34)))
                    path.extend(((x0, -51.6, 4.15), (x0, -51.6, 2.96)))
                    m.tube(cell('ContactClamp', 3, 1), path, .31, 6)
            m.block((-89, -75, 3.42), (79, 46.5, 2.06))
        return
    if lot['id']=='BLD_D5_091':
        # Four courses between the high prayer room and the 25.20 m
        # landing. Carry each foot out to the outer edge of the cheek.
        for u, run, level in ((27, 58, .55), (73, 34, -13.5),
                              (107, 34, -27.5), (141, 34, -41.5)):
            step(u, 0, z+level, 266, run, 86, SILL, True)
            for sign in SIDES:
                step(u, sign*142, z+level+1, 18, run, 87, STONE, True)
        step(73, -60, z-13.2, 62, 20, 1, cell('ContactClamp', 1, 1))
        return
    if lot['design'] in sj.CREST_HOUSES:
        from functools import partial
        from regions.shuangjin.d6.crest import apron
        # Raise the mortar in the narrow joints above both H16 diagonals.
        apron(m, lot, partial(terrace_course, joint=.92))
        return
    if lot['id'] in sj.WHARF_LOTS:
        from regions.shuangjin.d1.wharf_lanes import threshold
        with m.frame((x,y,z), lot['yawDeg']):
            threshold(m, lot['id'], PAVE, STONE)
        return
    if lot['id'] in sj.SHIPYARD_LOTS:
        from regions.shuangjin.d1.slipway import threshold
        with m.frame((x,y,z), lot['yawDeg']):
            threshold(m,lot['id'],PAVE,STONE)
        return
    if lot['id'] in sj.CARTWAY_SHOPS:
        from regions.shuangjin.d2.cartway_flags import threshold
        with m.frame((x,y,z), lot['yawDeg']):
            threshold(m,lot['id'],PAVE,STONE)
        return
    if lot['id'].startswith('BLD_D3_'):
        number = int(lot['id'][-3:])
        if lot['id'] in rim_walk.COURSES:
            with m.frame((x,y,z), lot['yawDeg']):
                rim_walk.forecourt(m, lot, terrace_course)
            return
        if number in D3_APRONS:
            step(32,0,z-.4,290,64,40,SILL,True)
            start = sj.transform_cm((0,-64,0),(x,y,z),lot['yawDeg'])
            with m.frame(start,lot['yawDeg']):
                customs_apron(m, 96, D3_APRONS[number]-z, number)
            return
        if number in (37, 38):
            # Turn the bond up the bank to the freight landing. Carry
            # the cheeks with the steps so they do not vanish in grade.
            step(32,0,z-.4,290,64,42,SILL,True)
            if number == 38:
                # Wrap the exposed sill and flank in the rotated shop frame.
                # Each cheek follows its neighbouring tread into the bank.
                with m.frame((x,y,z), lot['yawDeg']):
                    for side in SIDES:
                        a,b = sorted((side*143, side*286))
                        terrace_course(m, a,b,-64,2,-.6,0,depth=58)
                        for i in range(5):
                            a,b = sorted((side*181, side*286))
                            terrace_course(m,a,b,-102-38*i,-64-38*i,16*(i+1),i,depth=112)
                    terrace_course(m,276,312,2,820,9,1,along_x=False,depth=64)
                    # Turn the downhill corner into the exposed north cheek.
                    terrace_course(m,286,358,-64,2,12,0,depth=68)
                    for i in range(5):
                        terrace_course(m,286,358,-102-38*i,-64-38*i,28+16*i,i,depth=118)
            tread_run = 40 if number == 37 else 38
            for i in range(6 if number == 37 else 5):
                start = sj.transform_cm((0,-64-tread_run*i,0),(x,y,z),lot['yawDeg'])
                with m.frame(start,lot['yawDeg']):
                    customs_apron(m, tread_run, 16*(i+1), i)
            return
    if lot['id'] in sj.COURT_LOTS:
        with m.frame((x,y,z),lot['yawDeg']):
            court_stones.threshold(m,lot['id'])
        return
    if lot['id'] in lantern_cross.APRONS:
        step(21,0,z+.55,266,44,31,SILL,True)
        for side in SIDES:
            step(21,side*141,z+4.55,18,44,40,STONE)
        with m.frame((x,y,z),lot['yawDeg']):
            lantern_cross.landing(m,lot['id'],terrace_course)
        if lot['id']=='BLD_D4_053':
            lantern_cross.counter_header(m,terrace_course)
        return
    if lot['design'] in sj.LANTERN_SIDES and (not lot.get('storefrontFrame') or lot['id'] in D4_RECESSES):
        # Keep the entire leaf above the sill. Omit the projecting
        # toe stones that foul an open slider or the hinge of a gate.
        step(-9,0,z-.6,312,18,32,PAVE,True)
        step(41,0,z-.4,312,82,36,SILL,True)
        if lot['id']=='BLD_D4_049':
            # The road falls away across the camber here. Continue the
            # apron over the shoulder without raising the outward leaf.
            step(120,0,z-.7,312,76,36,SILL,True)
        if lot['id'] in D4_RECESSES:
            with m.frame((x,y,z),lot['yawDeg']):
                sill_return(m,D4_RECESSES[lot['id']][3])
                if lot['id']=='BLD_D4_040':
                    lantern_cross.ridge_header(m,terrace_course)
        return
    if lot['id']=='LM_HarborShrine':
        # Take the forecourt all the way to the pivot. Bed the outer
        # 18 cm of timber into a stone return, inset at the jambs and
        # 5 mm below the finish to keep the door sweep and grain clear.
        step(9,0,z-.5,316,18,30.5,PAVE,True)
        step(40,0,z,320,44,31,SILL,True)
        return
    if lot['id'] in ('LM_CustomsHouse','LM_GrandTeahouse'):
        # Flush dressed crosswise threshold meeting the paved D3 forecourt apron.
        step(9,0,z-.5,316,18,30.5,PAVE,True)
        step(40,0,z,320,44,31,SILL,True)
        return
    if lot['id'] in RAISED_SILLS:
        # Keep the socket at the join between plank and threshold. A
        # shallow rebated lip meets the boards, with the rise outside.
        step(-11.5,0,z-.65,266,14,26,PAVE,True)
        step(0,0,z+.45,266,9,31,STONE,True)
        step(24.25,0,z+3.5,266,39.5,31,SILL,True)
        for s in SIDES:
            step(20,s*141,z+7.5,18,48,40,STONE)
        return
    delta = z-grade(h,x+dx*182,y+dy*182)
    count = min(5,max(1,round(abs(delta)/16)))
    rise = max(-17,min(17,delta/count))
    for i in range(count+1):
        run = 44 if i==0 else 34
        u = 21 if not i else 26+i*34
        top = z-i*rise
        if lot['kind']=='Modular' and i==0:
            # The kit's outer board and three toe stones already fill the
            # first 52 cm at z. Seat this cross-stone just proud of both.
            top += .55
        step(u,0,top,266,run,31,SILL,True)
        for s in SIDES:
            # Stop the raised end cheek at the party wall of 054.
            if lot['id'] == 'BLD_D2_100' and i >= 2 and s == 1:
                continue
            # At 039 the second pair of cheeks ended exactly on the
            # Ridge Lane flags. Expose a 7 mm arris above the road.
            proud = .7 if lot['id']=='BLD_D4_039' and i==1 else 0
            step(u,s*141,top+4+proud,18,run,40,STONE)
    step(60,-60,z-rise+.3,62,20,1,cell('ContactClamp',1,1))
    if lot['id']=='BLD_D2_041':
        # The north bank stands higher at the grain shop than the road
        # centre. Split the kerb rise 16 cm clear of the sliding door.
        step(38.5,0,z+15,265,45,33,SILL,True)
        for s in SIDES:
            step(38.5,s*141.25,z+17.4,17,45,35,STONE)
    if lot['id'] == 'BLD_D6_021':
        # The scripture room faces the outer curve. The first step ends
        # 77 cm from the sill, but the opposite kerb is up to 190 cm out.
        with m.frame((x,y,z),lot['yawDeg']):
            terrace_course(m,-133,133,-127,-77,31,0,depth=60)
            terrace_course(m,-133,133,-204,-127,47,1,depth=62)
    if not m.inside:
        m.inside = ((x+340*dx-80*dy,y+340*dy+80*dx,z+175),(x,y,z))


def bollards(m,low):
    for key,(x,y,z) in m.row['sockets'].items():
        if 'Bollard' not in key:
            continue
        # Actual shore pins, not floating line endpoints. The tide bands and
        # double turns are integral to the piles, not separate counted props.
        m.tube(WOOD,[(x,y,low),(x,y,z+21),(x,y,z+26)],(18,15,12),10)
        m.block((x,y,(low+z+25)/2),(32,32,z+25-low))
        for dz in (-6,0,6):
            m.tube(cell('ContactClamp',3,1),[(x,y,z+dz-3),(x,y,z+dz+3)],18,12)
        m.tube(cell('ContactClamp',0,3),[(x,y,-29),(x,y,25)],18.3,12)
        m.tube(STONE,[(x,y,z+t) for t in (10,15,23,27)],(16,21,20,15),16)
        # Lead the mooring eye around the stone neck rather than ending the
        # visible line against a smooth cylinder above the knot.
        m.tube(cell('ContactClamp',3,1),[(x+18.8*math.cos(a),y+18.8*math.sin(a),z+1.3*a-4)
               for a in np.linspace(0,math.tau,17)],2.7,5)


def spline(points, *, max_reach=920):
    """Round each change of heading with a tangent quadratic, retaining endpoints."""
    nodes = list(map(Vector,points))
    path = [nodes[0]]
    for a,b,c in zip(nodes,nodes[1:],nodes[2:]):
        reach = min(max_reach,(a-b).length*.33,(c-b).length*.33)
        p,q = (b+(v-b).normalized()*reach for v in (a,c))
        path.extend(p*(1-t)**2+b*(2*t*(1-t))+q*t*t for t in (i/12 for i in range(13)))
    path.append(nodes[-1])
    return path


def stations(path, *, max_step_dz=None):
    xy = np.array(path)[:,:2]
    z_raw = np.array([p.z for p in path], dtype=float)
    distance = np.r_[0,np.cumsum(np.linalg.norm(np.diff(xy,axis=0),axis=1))]
    # Four intervals per full atlas. Equal arc-length sampling keeps V
    # continuous even on the interior of bends and avoids sliver UVs.
    length = distance[-1]
    groups = max(1,round(length/420))
    if max_step_dz is not None and length > 0:
        seg_len = np.linalg.norm(np.diff(xy, axis=0), axis=1)
        seg_dz = np.abs(np.diff(z_raw))
        valid = seg_len > 1e-3
        if valid.any():
            max_grade = float((seg_dz[valid] / seg_len[valid]).max())
            if max_grade > 1e-4:
                needed_steps = math.ceil(length * max_grade / max_step_dz)
                groups = max(groups, math.ceil(needed_steps / 4))
    cuts = np.linspace(0,length,4*groups+1)
    xy = np.array([np.interp(cuts,distance,v) for v in xy.T]).T
    forward = np.gradient(xy,axis=0)
    forward /= np.linalg.norm(forward,axis=1)[:,None]
    return xy,forward[:,::-1]*[1,-1],np.interp(cuts,distance,z_raw)


# Bring the edge of the ribbon back at the downhill corners and at the
# colonnade. Side in the station frame, nearest XY and amount to cut in cm.
KERB_RETURNS = {
    'LNK_D1_CenterMarketLane': (-1,-10115,-1232,40),
    'LNK_D2_BazaarEastAvenue': (-1,3029,-117,59),
    'LNK_D2_SouthCanalNorthBank': (1,-160,8430,35),
    'LNK_D3_GuildhallPromenade': (1,-1652,-24966,63),
    'LNK_D6_EastRidgeVillage': (1,4312,20302,96),
}


def step_box(m, a, b, front, back, half, top, drop, *, overlap=2):
    """Seat an uphill UBX exactly at the visible riser on a curving walk.

    Keep the overlap under the next (level or higher) slab. A rectangular
    run centred on the chord of the curve overhangs the *lower* tread.
    """
    origin = Vector((*a, top))
    along = Vector((-front[1], front[0], 0))
    across = Vector((-front[0], -front[1], 0))
    delta = Vector((*(b-a), 0))
    far = Vector((*back, 0))
    if delta.dot(along) <= 0:
        raise ValueError("Reversed uphill step")
    length = delta.dot(along)+half*abs(far.dot(along))+overlap
    width = half+abs(delta.dot(across))
    m.hulls.append([origin+along*u+across*v+Vector((0, 0, dz))
                    for dz in (drop, 0) for u, v in
                    ((0, -width), (length, -width), (length, width), (0, width))])


def ribbon(m,link,h):
    d5_link = link['ownerId'] == 'D5'
    d5_stair = d5_link and link['kind'] == 'stair_street'
    hillside = link['id'] == 'LNK_D2_SouthHillsideTerraceWalk'
    path = EAST_RIBBONS.get(link['id'], WEST_RIBBONS.get(link['id'], link['pointsCm']))
    pts_in = [list(p) for p in path]
    if d5_stair and link['id'] != 'LNK_D5_UpperRidgeHutong':
        # Complete each uphill cross-stair climb at the kerb (200 cm before the
        # N-S hutong centerline) so the intersection is flush instead of a kerb cliff.
        expanded = [pts_in[0]]
        for a_p, b_p in zip(pts_in, pts_in[1:]):
            seg_d = math.hypot(b_p[0] - a_p[0], b_p[1] - a_p[1])
            dz = b_p[2] - a_p[2]
            if dz > 20.0 and seg_d > 350.0:
                t_kerb = max(0.55, 1.0 - 210.0 / seg_d)
                mid_p = [
                    a_p[0] + (b_p[0] - a_p[0]) * t_kerb,
                    a_p[1] + (b_p[1] - a_p[1]) * t_kerb,
                    b_p[2],
                ]
                expanded.append(mid_p)
            expanded.append(b_p)
        pts_in = expanded
    # The narrow Black Market turns must cover the mapped corner as
    # well as the rounded centreline, including the tangent UBX joints.
    reach = 390 if link['id'] == 'LNK_D1_BlackMarketEastLane' else 920
    if link['id']=='LNK_D6_EastHeadlandExtension':
        # Keep the mapped hairpin inside the 380 cm stone landing.
        reach = 310
    max_rise = 11.0 if d5_stair else None
    if link['id']=='LNK_D6_WestSeaCliffLookout':
        max_rise = 8.0
        reach = 390
    xy,normal,z = stations(spline(pts_in, max_reach=reach), max_step_dz=max_rise)
    half = link['widthCm']/2
    low_bound = m.row['boundsCm'][2]
    high = m.row['boundsCm'][5]
    stepped = link['kind']=='stair_street'
    # A single shared cross section per arc station. No internal end caps:
    # the former short closed boxes revealed a high transverse rib at every
    # join, especially on canal walks and at Nanite cluster transitions.
    for i,(x,y) in enumerate(xy):
        z[i] = min(high-12,max(z[i],grade(h,x,y)+1)+3)
        if link['id'] == 'LNK_D2_WarehouseFreightLane' and y == -9350:
            z[i] = min(z[i], warehouse_approach(x))
    east = link['id'] in EAST_RIBBONS or link['id'] in (
        'LNK_D4_NorthLanternCross','LNK_D6_EastRidgeVillage',
        'LNK_D6_EastHeadlandExtension','LNK_D6_SouthHeadlandCrestWalk')
    if link['id']=='LNK_D4_NorthLanternCross':
        z[xy[:,0]>=13100] = 970
    if link['id']=='LNK_D4_SouthLanternCross':
        # Arrive at the western end of stall 052 on its own course.
        z[(xy[:,0]>=11800)&(xy[:,0]<12200)] = 1059
    if east:
        # Propagate the higher shoulder both ways. A 14 cm rise limit keeps
        # consecutive quantized steps one course apart, even at the bench.
        for order in (z, z[::-1]):
            for i in range(1,len(order)):
                order[i] = max(order[i],order[i-1]-14)
    if d5_stair:
        # Ensure every station clears all 4 surrounding H16 corners (+4 cm) while staying smooth.
        for i, (x, y) in enumerate(xy):
            ix0, iy0 = 504 + math.floor(x / 100.0), 504 + math.floor(y / 100.0)
            h_local_max = float(h[iy0:iy0 + 2, ix0:ix0 + 2].max())
            z[i] = min(high - 12, max(z[i], h_local_max + 4.0))
    distances = np.r_[0.,np.cumsum(np.linalg.norm(np.diff(xy,axis=0),axis=1))]
    inset = np.zeros_like(distances)
    side = 0
    if link['id'] in KERB_RETURNS:
        side,x,y,cut = KERB_RETURNS[link['id']]
        nearest = np.linalg.norm(xy-(x,y),axis=1).argmin()
        run = abs(distances-distances[nearest])
        inset = cut*np.clip((810-run)/570,0,1)
    recess = np.zeros(len(xy)-1)
    for owner,(road,station,cut,_) in D4_RECESSES.items():
        if road!=link['id']:
            continue
        sill = m.row['sockets']['Sill_'+owner]
        if int(np.linalg.norm(xy-sill[:2],axis=1).argmin())!=station or side:
            raise ValueError(f'Check kerb returns at {owner}')
        recess[station-2:station+2] = cut
    previous = None
    if not m.eye or stepped:
        k = len(xy)//3
        m.eye = ((*xy[k],z[k]+175),(*xy[k+4],z[k+4]+10))
    end_station = len(xy)-1
    southern_steps = None
    if d5_stair:
        from regions.shuangjin.d5 import orchard_walk
        southern_steps = orchard_walk.CUTS.get(link['id'])
        end_station = orchard_walk.ends(link['id'], xy, normal)
        if link['id'] == orchard_walk.CREST:
            orchard_walk.west_rails(m, xy, normal)
    shrine_cross = link['id']=='LNK_D6_ShrineEastCross'
    if shrine_cross:
        # The last two bays used to lie in the plane of the crest flags.
        # Turn the final stone into the raised transverse kerb. Keep the
        # original UV stations and the centreline beyond on the crest.
        end_station -= 2
        if np.linalg.norm(xy[end_station]-(12345,25197)) > 1 or not stepped:
            raise ValueError("Check the meeting of Shrine East Cross and the crest")
        xy[end_station-1:end_station+1] = ((12343,25139), (12343,25245))
        normal[end_station-1:end_station+1] = (1,0)
    if link['id']=='LNK_D2_BazaarCenterLane':
        # The last nine metres are the stepped approach. Keep the original
        # arc-length UV stations west of the crosswise stone at the fork.
        end_station, = np.flatnonzero(np.isclose(xy[:,0], BAZAAR_SILL_X))
        if abs(z[end_station]-BAZAAR_STEPS[0][3]) > .1:
            raise ValueError("Bazaar stair foot no longer meets the centre lane")
    fork = link['id']=='LNK_D4_TeahouseCrossSouth'
    if fork:
        # End just before the landing of 037. Two fitted stone aprons
        # turn at the dining pitches and climb to Ridge Lane by 038.
        if end_station!=44 or not stepped:
            raise ValueError("Check Lantern Street landing stations")
        end_station = 18
    if link['id']=='LNK_D4_TeahouseRidgeLane':
        # A full-width crown opposite 038. The rising hillside otherwise
        # breaks through the far shoulder. Ease onto the existing grade
        # on both sides. Leave the threshold at 042 above the running bed.
        sill = m.row['sockets']['Sill_BLD_D4_042'][2]
        if len(z)<71 or np.linalg.norm(xy[62]-(13171,-6717))>1:
            raise ValueError("Check the crossing opposite the 038 flight")
        z[55:58] = np.maximum(z[55:58],sill-np.array([13.,8.,3.]))
        z[58:70] = np.maximum(z[58:70],sill-1.5)
    # The round gate sits across the west end, 7 cm below the quantized
    # street. Replace only its first bays with the fitted garden landing.
    # Keep station numbers and UV phase on the rest of the walk.
    first = int(np.searchsorted(xy[:,0], -6780)) if hillside else 0
    if hillside and not -6780 <= xy[first,0] < -6670:
        raise ValueError("Check west garden overlap with the hillside walk")
    on_crest = shrine_cross or link['id']=='LNK_D6_SouthHeadlandCrestWalk'
    prev_step_h = None
    for j in range(first, end_station):
        a,b = xy[j:j+2]
        length = np.linalg.norm(b-a)
        forward = (b-a)/length
        heights = z[j:j+2].copy()
        if stepped:
            if d5_stair:
                # Quantize in 12 cm courses above local H16 so treads stay flush at
                # alley intersections (<= 14 cm) and never dip below H16 on any diagonal.
                target_h = 12.0 * math.ceil(float(heights.max()) / 12.0)
                if prev_step_h is not None and abs(target_h - prev_step_h) > 12.0:
                    target_h = prev_step_h + math.copysign(12.0, target_h - prev_step_h)
                heights[:] = min(high - 6.0, max(float(heights.max()), target_h))
                prev_step_h = float(heights[0])
                if southern_steps and j >= southern_steps[0]:
                    heights[:] = orchard_walk.tread(link['id'], j, heights[0])
            elif east and link['ownerId'] == 'D6':
                # Keep D6 east stepped ribbons on the 14k+7 course grid while clearing
                # local H16 quad diagonals along the centerline so earth never bleeds.
                seg_h = max(
                    float(h[504 + math.floor(p[1] / 100.0):504 + math.floor(p[1] / 100.0) + 2,
                            504 + math.floor(p[0] / 100.0):504 + math.floor(p[0] / 100.0) + 2].max())
                    for p in (a, (a + b) / 2, b)
                )
                course = 14 * math.floor(np.mean(heights) / 14) + 7
                while course < seg_h + 1.0 and course + 14 <= high - 6.0:
                    course += 14
                heights[:] = min(high - 6.0, course)
            else:
                heights[:] = 14*math.floor(np.mean(heights)/14)+7
        if link['id']=='LNK_D6_ShrineProcession' and j>=end_station-3:
            # The last skew course runs under the level timber sill.
            # Ease down beneath the plaza, leaving a flat bed under both
            # door leaves. Use the same two heights for the collision.
            bed = m.row['sockets']['Sill_LM_HarborShrine'][2]-1
            heights[1] = bed
            if j>=end_station-2:
                heights[0] = bed
        def point(t,u,dz=0):
            if shrine_cross and j+t==end_station and dz>0:
                # Run the cheeks down under the transverse coping.
                dz *= .25
            if u<0:
                u += recess[j]
            elif link['id']=='LNK_D4_TeahouseRidgeLane' and 198<=j+t<=202 and dz>0:
                # Flush kerb under the outward door at 049.
                dz *= .25
            if side*u>0:
                u -= side*inset[j+t]
            return (*(xy[j+t]+normal[j+t]*u),heights[t]+dz)
        # LD1: continuous courses along the actual arc. Narrow longitudinal
        # channels separate the bevelled kerbs from the moving footway.
        edge = half-24
        skirt_vis = -58.0
        skirt_ubx = -48.0
        overlap = 2
        if east or link['id'] == 'LNK_D1_BlackMarketEastLane':
            # Extend to the outer miter, where 2 cm leaves a triangular gap.
            overlap += half * max(abs(float(forward @ n)) for n in normal[j:j+2])
        if d5_link or east or hillside or link['id'] == 'LNK_D4_TeahouseRidgeLane':
            # Key the downhill face and its collision into the lower of the
            # two banks. The D2 hill walk can stand 2.5 m above the market.
            c_pts = [xy[j + t] + normal[j + t] * s * half for t in (0, 1) for s in (-1, 1)]
            if east or link['id'] == 'LNK_D4_TeahouseRidgeLane':
                across_2d = np.array([-forward[1], forward[0]])
                mid_2d = (a + b) / 2
                ext = length / 2 + overlap
                hull_2d = [mid_2d + forward * i * ext + across_2d * k * half for i in (-1, 1) for k in (-1, 1)]
                c_pts.extend(hull_2d)
                xs = [float(p[0]) for p in hull_2d]
                ys = [float(p[1]) for p in hull_2d]
                c_pts.extend(np.array([px, py]) for px in (min(xs), max(xs)) for py in (min(ys), max(ys)))
            h_min = min(
                float(h[504 + math.floor(p[1] / 100.0):504 + math.floor(p[1] / 100.0) + 2,
                        504 + math.floor(p[0] / 100.0):504 + math.floor(p[0] / 100.0) + 2].min())
                for p in c_pts
            )
            max_drop = max(58.0, float(heights.min()) - low_bound - 2.0)
            need_vis = max(58.0, float(heights.max()) - h_min + 28.0)
            need_ubx = max(48.0, float(heights.max()) - h_min + 22.0)
            skirt_vis = -min(max_drop, need_vis)
            skirt_ubx = -min(max_drop, need_ubx)
        profile = ((half,skirt_vis),(half,0),(half-2,2),(edge+2,2),(edge,0),
                   (-edge,0),(2-edge,2),(2-half,2),(-half,0),(-half,skirt_vis))
        def section_at(t):
            return m.points(point(t,u,dz) for u,dz in reversed(profile))
        start = previous if previous is not None else section_at(0)
        if previous is None:
            m.face(start[::-1],STONE)
        elif recess[j]!=recess[j-1]:
            # A squared return on the west side only. Close the exposed
            # cheek between kerbs without putting a rib across the road.
            start = section_at(0)
            enters = recess[j]>recess[j-1]
            wide,narrow = (previous,start) if enters else (start,previous)
            cheek = wide[:5]+[narrow[1],narrow[0]]
            m.face(cheek if enters else cheek[::-1],STONE)
            # Finish the little bevel above tread level on the other
            # side of the joint. Below it the flag already meets stone.
            lip = narrow[1:5]
            m.face(lip[::-1] if enters else lip,STONE)
        elif abs(m.verts[start[4]].z-heights[0])>.01:
            # Only a genuine step gets a crosswise riser. The UBX seat and
            # the level tread share its datum even when descending.
            start = section_at(0)
            for k in range(2,9):
                m.face([previous[k-1],previous[k],start[k],start[k-1]],STONE)
        end = section_at(1)
        for k in range(len(profile)):
            ids = [start[k-1],start[k],end[k],end[k-1]]
            if k==5:
                # Keep UVs in the clamped FBX chart. The wrap boundary is
                # exactly at a course edge, never at an arbitrary miter.
                base = j - j%4
                v0,v1 = (distances[j:j+2]-distances[base])/(distances[base+4]-distances[base])
                u0 = recess[j]/(2*edge)
                m.face(ids,FLAG,[course_uv(u,v) for u,v in ((u0,v0),(1,v0),(1,v1),(u0,v1))])
            else:
                m.face(ids,STONE if k else PAVE)
        previous = end
        if j==end_station-1:
            m.face(end,STONE)
        if shrine_cross and j==end_station-1:
            # Carry both feet round the bend. A rotated hull would leave
            # an unsupported wedge on one side of a squared landing.
            m.block((a[0], (a[1]+b[1])/2-6, heights[0]-34), (half*2, length+12, 68))
            continue
        if southern_steps and j >= southern_steps[0]:
            # Match the riser on every course. The original 2 cm relief
            # crossed the next nosing and opened a wedge at the arcade.
            step_box(m, a, b, normal[j], normal[j+1], half, heights[0], skirt_ubx,
                     overlap=0 if j == end_station-1 else 2)
            continue
        if on_crest:
            # The east cross, the rising walk and the return around the
            # tea-house apron. Keep the original tie-in at both ends.
            if (prev_step_h is not None and heights[0] > prev_step_h+.01
                    and 10400 < a[0] < 13900 and a[1] > 22200):
                step_box(m, a, b, normal[j], normal[j+1], half, heights[0], skirt_ubx)
                prev_step_h = heights[0]
                continue
            prev_step_h = heights[0]
        # Oriented UBX under this arc interval. Overlap the adjacent
        # interval slightly to keep a continuous support at miter joints.
        if fork and j==8:
            # The 2 cm run-out at a typical joint catches the foot on
            # this bend. Follow the actual front arris, allowing
            # overlap only under the next stone at the *same* height.
            start_axis = Vector((-normal[j,1],normal[j,0],0))
            lateral = Vector((-normal[j,0],-normal[j,1],0))
            origin = Vector((*a,heights[0]))
            skew = half*abs(float(normal[j+1] @ np.array(start_axis[:2])))
            m.hulls.append([origin+start_axis*u+lateral*(s*half)+Vector((0,0,z0))
                            for z0 in (-48,0) for u,s in
                            ((0,-1),(length+skew+2,-1),(length+skew+2,1),(0,1))])
            continue
        dz = heights[1]-heights[0]
        along = Vector((*forward,dz/length)).normalized()
        across = Vector((-forward[1],forward[0],0))
        up = along.cross(across).normalized()
        center = Vector((*((a+b)/2),np.mean(heights)))
        # The UBX across vector points opposite to the profile normal.
        # Fit the taper at mid-span and leave the opposite kerb fixed.
        shift = (inset[j]+inset[j+1])/4
        center += across*(side*shift-recess[j]/2)
        shift += recess[j]/2
        m.hulls.append([center+along*i*(math.hypot(length,dz)/2+overlap)+across*k*(half-shift)+up*depth
                        for depth in (skirt_ubx,0) for i,k in CORNERS])


# Grand Canal Bazaar, west bank of the middle arch. Each course wraps
# from the market stair onto both quay walks. The landing clears the
# dressed shoulder of the abutment and meets the first 362 cm bridge tread.
# West nosing X, north and south returns Y, finished height, all in cm.
BAZAAR_SILL_X = -3300
BAZAAR_WALL_X = -2496  # common back of the stepped coping and end of the flags
BAZAAR_STEPS = (
    (-3120, -970, 400, 295+19*500/1400+3),  # Centre lane grade at the sill, plus its surface allowance.
    (-3075, -855, 340, 320),
    (-3008, -780, 280, 335),
    (-2940, -708, 220, 350),
    (-2872, -630, 160, 365),
)


# Individual stone faces in the registered 2048 plates, in image pixels.
# Avoid cutting a second mortar seam through the middle of a dressed slab.
MARKET_FLAGS = ((550,331,925,461), (437,1489,793,1648), (1035,321,1597,464),
                (988,1503,1630,1640), (157,1276,534,1390))
ARCH_FLAGS = ((85,386,927,549), (1029,378,1548,556), (595,629,1268,786),
              (665,862,1182,1014), (1278,856,1887,1011), (70,609,534,793))


def market_flags(m,x,y,z,w,d,along_x,index,*,bridge=False):
    """Bond each course across the run, turning the local UV axes with it."""
    length,run = (w,d) if along_x else (d,w)
    count = max(1,round(length/120))
    rows = max(1,round(run/36))
    half = run/(2*rows)
    plate = ARCH_FLAGS if bridge else MARKET_FLAGS
    for row in range(rows):
        # Half-joint stagger, leaving a substantial stone at each corner.
        stagger = (.21 if (row+index)%2 else -.21)/count
        breaks = [0,*[i/count+stagger for i in range(1,count)],1]
        for j,(a,b) in enumerate(zip(breaks,breaks[1:])):
            span = (b-a)*length
            u,v = (a+b-1)*length/2,(2*row+1-rows)*half
            def ring(inset,dz):
                du,dv = span/2-inset,half-inset
                return [(x+u+i*du,y+v+k*dv,z+dz) if along_x else
                        (x-v-k*dv,y+u+i*du,z+dz) for i,k in CORNERS]
            # Recessed heel and eased arris. Meet at a common shoulder so
            # the joints stay closed even on the high side of the bank.
            wear = 1.65 if abs(u)<110 else 1.05
            rings = [ring(.48,-28 if bridge else -18),ring(.48,-10),
                     ring(0,-1.6),ring(.36,-.86),ring(wear,0)]
            choice = (3*row+2*index+j)%len(plate)
            l,t,r,f = (pixel/2048 for pixel in plate[choice])
            if not bridge and ((row+index+j)%3==0 or r-l<span*.00145):
                l,t,r,f = SILL[1]
            scale = min(.00255,(r-l)/span,(f-t)/(half*2))
            du,dv = scale*span/2,scale*half
            center = l+du+(r-l-2*du)*((2*row+index+3*j)%7)/6
            uv = [(center+i*du,1-(t+f)/2+k*dv) for i,k in CORNERS]
            edge = (STONE,(l,t,r,f)) if bridge else STONE
            m.loft(rings,edge,top=STONE if bridge else FLAG,top_uv=uv)


def bazaar_landing(m,edge,apron):
    """Bond the market stair into the stone quay, with no ramp under the treads."""
    def course(left,right,north,south,top,along_x,course_id):
        # One uninterrupted collider per level run. Carry each flag on a
        # continuous bed running down through the existing embankment.
        x,y = (left+right)/2,(north+south)/2
        w,d = right-left,south-north
        m.block((x,y,top-50),(w,d,100))
        m.box(STONE,(x,y,top-59),(w,d,82))
        market_flags(m,x,y,top,w,d,along_x,course_id)

    west,north,_,foot = BAZAAR_STEPS[0]
    quay = BAZAAR_WALL_X
    course(BAZAAR_SILL_X,west,-60,340,foot,False,0)
    # Return the lowest step around the fixed lantern mast. The bank
    # starts rising about 60 cm west of the old joint at this point.
    course(-3196,west,-620,-60,foot,False,1)
    course(west,edge,apron,north,289,True,1)
    for i,((x,a,b,z),(next_x,c,d,_)) in enumerate(zip(BAZAAR_STEPS,BAZAAR_STEPS[1:])):
        course(x,next_x,a,b,z,False,i)
        course(next_x,quay,a,c,z,True,i)
        course(next_x,quay,d,b,z,True,i+1)

    # Turn the paving on the level landing. The last course lies across
    # the mouth of the arch. Leave the full width for two-way traffic.
    x,a,b,z = BAZAAR_STEPS[-1]
    course(x,-2730,a,b,z,False,0)
    course(-2730,quay,a,-534,z,True,1)
    course(-2730,quay,-534,-70,z,False,3)
    course(-2730,quay,-70,b,z,True,2)


def hub_flags(a,b,w,d,top,lots):
    """Return the uncovered rectangles of one paving chart in [0,1] UVs.

    The outer 18 cm of each house is occupied by its baseboard. Trace the
    cut within that band in short steps so each partial flag and its UBX
    have the same outline. Keep the exposed front edge behind the sill.
    """
    nx,ny = math.ceil(w/10),math.ceil(d/10)
    covered = None
    for lot in lots:
        x,y,z = lot['centerCm']
        u,v = lot['footprintCm'][0]
        reach = math.hypot(u,v)+55
        if top<z-3 or abs(x-a)>reach+w/2 or abs(y-b)>reach+d/2:
            continue
        if covered is None:
            dx = (np.arange(nx)+.5)*w/nx-w/2
            dy = (np.arange(ny)[:,None]+.5)*d/ny-d/2
            covered = np.zeros((ny,nx),dtype=bool)
        angle = math.radians(lot['yawDeg'])
        c,s = math.cos(angle),math.sin(angle)
        across = np.abs(c*(dx+a-x)+s*(dy+b-y))
        into = c*(dy+b-y)-s*(dx+a-x)
        covered |= (across<abs(u)-9)&(into<abs(v)-9)&(into>-abs(v)-8)
        if lot['id'] in RAISED_SILLS:
            covered |= (across<139)&(into>-abs(v)-38)&(into<-abs(v))
    if covered is None or not covered.any():
        yield 0,0,1,1
        return

    # Fuse equal runs down the chart. No miniature colliders in the room.
    active = {}
    for j in range(ny+1):
        spans = set()
        if j<ny:
            edges = np.flatnonzero(np.diff(np.r_[True,covered[j],True]))
            spans = set(zip(edges[::2],edges[1::2]))
        for pair in list(active):
            if pair not in spans:
                yield pair[0]/nx,active.pop(pair)/ny,pair[1]/nx,j/ny
        for pair in sorted(spans):
            active.setdefault(pair,j)


def forecourt_flags(m,link,a,b,w,d,top,lots):
    """Continue each flag's pattern across the rebate for the shrine doors."""
    shrine = link['id']=='HUB_D6_02'
    if shrine:
        x,y,z = m.row['sockets']['Sill_LM_HarborShrine']
        left,right = ((x+u-a)/w+.5 for u in (-160,160))
        # The wood projects 18 cm and the single dressed flag adds 44.
        lip,end = ((y+v-b)/d+.5 for v in (62,124))
    for l,t,r,f in hub_flags(a,b,w,d,top+1.5,lots):
        if not shrine or end<=t or left>=r or right<=l:
            yield l,t,r,f,top
            continue
        if end<f:
            yield l,end,r,f,top
        if l<left:
            yield l,t,left,min(end,f),top
        if right<r:
            yield right,t,r,min(end,f),top
        if lip<f:
            yield max(left,l),max(lip,t),min(right,r),min(end,f),z-1.5


def shop_flags(flags,link,a,b,sw,sd,market_beds):
    """Cap staggered joints between the two courts at shared shop doors."""
    for l,t,r,f,bed in flags:
        if link['id'] in ('HUB_D4_01','HUB_D4_02'):
            x0,y0 = a+sw*(l-.5),b+sd*(t-.5)
            x1,y1 = a+sw*(r-.5),b+sd*(f-.5)
            if link['id']=='HUB_D4_01':
                market_beds.setdefault(bed,[]).append((x0,y0,x1,y1))
            else:
                # The main court has already cut its flags to the houses.
                # Drop duplicates. At a staggered edge keep the original
                # full capping stone over the joint instead of hairline
                # offcuts. Raise its finish and collision together by 4 mm.
                covered = sum(max(0,min(x1,e)-max(x0,w))*max(0,min(y1,s)-max(y0,n))
                              for w,n,e,s in market_beds.get(bed,()))
                if covered>=(x1-x0)*(y1-y0)-.001:
                    continue
                if covered>.001:
                    bed += .4
        yield l,t,r,f,bed


def teahouse_court(m,lots):
    """Bond the existing west strip to Door_01 with continuous transverse courses."""
    x,_,z = m.row['sockets']['Sill_LM_GrandTeahouse']
    # The northern courses clear the sharp H16 shoulder beside 010.
    # The last landing dies into the doorway, never under the room.
    edges = (9010,9100,9160,9270,9380,9470,9540,9610,x)
    for j,(north,south,levels) in enumerate((
            (-4400,-3300,(720,731,745,759,773,787,798,z-.5)),
            (-3300,-3000,(726,739,752,765,778,790,798,z-.5)),
            (-3000,-2700,(733,747,758,769,780,791,798,z-.5)),
            (-2700,-1200,(738,747,758,769,780,791,798,z-.5)))):
        for i,top in enumerate(levels):
            left,right = edges[i:i+2]
            width,depth = right-left,south-north
            for l,t,r,f in hub_flags((left+right)/2,(north+south)/2,width,depth,top,lots):
                terrace_course(m,left+l*width,left+r*width,north+t*depth,north+f*depth,
                               top,i+j,along_x=False,depth=132)


def plaza(m,link,h,pits,lots,market_beds):
    """Follow the finished grade. Leave canal water and planting beds exposed."""
    x,y,z = link['centerCm']
    w,d = link['halfCm']
    nx,ny = math.ceil(w/190),math.ceil(d/190)
    market = link['id']=='HUB_D2_01'
    d5_court = link['id']=='HUB_D5_02'
    if link['id']=='HUB_D4_02':
        teahouse_court(m,lots)
        return
    if market:
        bazaar_landing(m,x+w,y-d+4*d/ny)
    columns = nx
    if link['id']=='HUB_D4_03':
        from regions.shuangjin.d4.martial_approach import martial_approach
        # Carry the flight and its side returns instead of draping the last
        # two columns of flags over the steep cut beneath the landmark.
        columns -= 2
        seam = x-w+columns*2*w/nx
        martial_approach(m,link,grade(h,seam-w/nx,y)+4.5,seam)
    for i in range(columns):
        for j in range(ny):
            if market and i>=nx-2 and 2<=j<6:
                continue  # Replaced by the middle arch approach and its returns.
            a,b = x-w+w*(2*i+1)/nx,y-d+d*(2*j+1)/ny
            if any(l-w/nx<a<r+w/nx and t-d/ny<b<f+d/ny for l,t,r,f in pits):
                continue
            ground = grade(h,a,b)
            if ground<=20:
                continue
            sw,sd = 2*w/nx,2*d/ny
            if d5_court:
                # Level HUB_D5_02 smoothly along LNK_D5_MidTerraceHutong (1918..1962 cm)
                # and cut the LNK_D5_ScholarCourtClimb stair throat (X<=19250, Y in [980,1320])
                # cleanly out of the western plaza tiles with full masonry skirts to H16.
                top = min(m.row['boundsCm'][5]-6, max(ground+3, 1918.0 + (1962.0 - 1918.0) * (b - (y - d)) / (2 * d)))
                throat_cut = (a - sw/2 < 19250.0) and (b + sd/2 > 980.0) and (b - sd/2 < 1320.0)
            else:
                top = min(m.row['boundsCm'][5]-6,ground+3)
                throat_cut = False
            # Clip the load-bearing slab and its top chart together.
            flags = forecourt_flags(m,link,a,b,sw,sd,top,lots)
            for l,t,r,f,bed in shop_flags(flags,link,a,b,sw,sd,market_beds):
                if throat_cut:
                    # Split tile around Y in [980, 1320] where ScholarCourtClimb enters HUB_D5_02.
                    y_lo = b + sd * (t - 0.5)
                    y_hi = b + sd * (f - 0.5)
                    sub_ranges = []
                    if y_lo < 980.0:
                        sub_ranges.append((t, min(f, (980.0 - b) / sd + 0.5)))
                    if y_hi > 1320.0:
                        sub_ranges.append((max(t, (1320.0 - b) / sd + 0.5), f))
                else:
                    sub_ranges = [(t, f)]
                for st_t, st_f in sub_ranges:
                    if st_f - st_t < 1e-4:
                        continue
                    uv = [(l,st_t),(r,st_t),(r,st_f),(l,st_f)]
                    corners = [(a+sw*(u-.5),b+sd*(v-.5)) for u,v in uv]
                    if d5_court:
                        h_tile_min = min(
                            float(h[504 + math.floor(v / 100.0):504 + math.floor(v / 100.0) + 2,
                                    504 + math.floor(u / 100.0):504 + math.floor(u / 100.0) + 2].min())
                            for u, v in corners
                        )
                        skirt = -max(49.0, bed - h_tile_min + 24.0)
                    else:
                        skirt = -49
                    if link['id']=='HUB_D1_03':
                        from regions.shuangjin.d1.drying_square import lay
                        lay(m,corners,bed+skirt,bed+1.5,PAVE,STONE,WOOD)
                    else:
                        m.loft([[(u,v,bed+dz) for u,v in corners] for dz in (skirt,1.5)],PAVE,
                               top=FLAG,top_uv=[course_uv(u,v) for u,v in uv])
                    m.block((a+sw*(l+r-1)/2,b+sd*(st_t+st_f-1)/2,bed+(skirt+1.5)/2),
                            (sw*(r-l),sd*(st_f-st_t),1.5-skirt))


def revet(m,h,axis,a,b,face,back,*,water=False,cap=None,market=False):
    """Run a bedded ashlar wall along X or Y, from the exposed face back
    into the uphill bench. A continuous core carries projecting courses and
    the coping; stepped returns overlap the substrate, not the travel lane.
    """
    def xyz(u,v,z):
        return (u,v,z) if axis==0 else (v,u,z)
    def height(u,v):
        return grade(h,*xyz(u,v,0)[:2])
    sign = 1 if back>face else -1
    u = (a+b)/2
    low,high = m.row['boundsCm'][2::3]
    samples = (a,u,b)
    toe = low if water else max(low,min(height(t,face) for t in samples)-46)
    crest = cap if cap is not None else max(height(t,back) for t in samples)+12
    if water and crest<50:
        crest = max(height(t,back+sign*180) for t in samples)+12
        if crest<50:
            return  # The outlet is still submerged; leave the slip open.
    crest = min(high-1,crest)
    if crest-toe<29:
        return
    depth = abs(back-face)
    def stone(start,end,v,z,w,d,solid=False,mat=STONE):
        m.box(mat,xyz((start+end)/2,v,z),xyz(end-start,w,d),solid=solid)
    # On a stepped return the end face is visible. Seat the 16 cm cap
    # directly on the core so their exposed ends do not overlap.
    bed = crest-(16 if market and cap is not None else 12)
    stone(a,b,(face+back)/2,(toe+bed)/2,depth,bed-toe)
    m.block(xyz(u,(face+back)/2,(toe+crest)/2),xyz(b-a,depth,crest-toe))
    # Horizontal string courses break long cliff heights; each receives
    # its own vertical UV projection rather than landscape XY stretching.
    visible = crest-max(toe,-45) if water else crest-toe
    if market and cap is not None:
        # Run the bonds level beneath the raking edge of the stair.
        # Read the seven bed joints of CanalMasonryWrap from the water
        # up. Match their world projection and avoid thin top courses.
        joints = ((1-row/2048)/.0024 for row in (1952,1750,1515,1248,1067,822,591))
        levels = [crest-visible,*(z for z in joints if z<=bed-18),bed]
        bands = [(i,(lo+hi)/2,hi-lo) for i,(lo,hi) in enumerate(zip(levels,levels[1:]))]
    else:
        courses = max(1,round((visible-16)/45))
        dz = (visible-16)/courses
        bands = [(i,crest-16-(i+.5)*dz,dz) for i in range(courses)]
    count = max(1,round((b-a)/144))
    for i,z,dz in bands:
        ends = [a,*[a+(b-a)*(j+.22*(-1)**i)/count for j in range(1,count)],b]
        for j,(l,r) in enumerate(zip(ends,ends[1:])):
            lip = 2.5+(i+j)%3*.55
            stone(l+.32,r-.32,face-sign*lip*.4,z,lip*1.2,dz-.72)
    if market:
        # Turn the market flags down both water approaches. Only the pale
        # coping projects over the bank. Keep the joints shallow and the
        # walking surface closed all the way to the stone at the water.
        lip = face-42
        market_flags(m,(back+lip)/2,u,crest,lip-back,b-a,True,round(u/40))
        for i in range(count):
            y = a+(b-a)*(i+.5)/count
            m.box(PAVE,(lip+24,y,crest-8),(48,(b-a)/count,16),1.1)
    else:
        for i in range(count):
            x = a+(b-a)*(i+.5)/count
            stone(x-(b-a)/count/2+.25,x+(b-a)/count/2-.25,
                  (face+back)/2-3*sign,crest-8,depth+6,16,mat=PAVE)
    stone(a,b,face,crest-17,9,4)


def canal_junction_miter(m, h, cx, cy, sx, sy, miter=135):
    """Build a 45-deg mitered ashlar corner bastion replacing stair-stepped canal junctions.

    (cx, cy) is the intersection of the North/South bank face and Cross Canal bank face;
    (sx, sy) points landward into the dry corner quadrant. Uses strictly 4-vertex beveled
    boxes and clean quad lofts with zero coplanar overlap against adjacent revetment caps.
    """
    low, high = m.row['boundsCm'][2::3]
    crest = min(high - 1, max(
        grade(h, cx + sx * (miter + 50), cy + sy * 80),
        grade(h, cx + sx * 80, cy + sy * (miter + 50)),
        grade(h, cx + sx * miter, cy + sy * miter),
    ) + 12)
    if crest < 50:
        return
    bed = crest - 16.0
    p0 = Vector((cx + sx * miter, cy, 0.0))
    p1 = Vector((cx, cy + sy * miter, 0.0))
    diag = p1 - p0
    diag_len = diag.length
    mid_face = (p0 + p1) * 0.5
    # Local +X runs along the diagonal miter face; local +Y points strictly landward.
    ux, uy = diag.x / diag_len, diag.y / diag_len
    lx, ly = -uy, ux
    if lx * sx + ly * sy < 0:
        ux, uy = -ux, -uy
        lx, ly = -lx, -ly
    yaw_deg = math.degrees(math.atan2(uy, ux))
    visible = crest - max(low, -45.0)
    courses = max(1, round((visible - 16.0) / 45.0))
    dz = (visible - 16.0) / courses
    with m.frame((mid_face.x, mid_face.y, 0.0), yaw_deg):
        # Solid diagonal ashlar core + oriented UBX backing the 45-deg chamfered face.
        core_depth = 156.0
        m.box(STONE, (0.0, core_depth / 2.0, (low + bed) / 2.0), (diag_len + 8.0, core_depth, bed - low))
        m.block((0.0, core_depth / 2.0, (low + crest) / 2.0), (diag_len + 8.0, core_depth, crest - low))
        # Continuous beveled coping stone spanning the miter face cleanly flush at crest + 0.3 cm.
        m.box(PAVE, (0.0, core_depth / 2.0 - 3.0, crest - 7.7), (diag_len + 12.0, core_depth + 6.0, 16.0), 1.2)
        # Coursed projecting ashlar blocks along the diagonal water face.
        for i in range(courses):
            z = crest - 16.0 - (i + 0.5) * dz
            segs = 2 if i % 2 == 0 else 3
            for j in range(segs):
                u0 = -diag_len / 2.0 + diag_len * j / segs + 0.4
                u1 = -diag_len / 2.0 + diag_len * (j + 1) / segs - 0.4
                lip = 3.0 + ((i + j) % 2) * 0.8
                m.box(STONE, ((u0 + u1) / 2.0, -lip * 0.45, z), (u1 - u0, lip * 1.4, dz - 0.8), 0.7)
        # String course drip bead below coping.
        m.box(STONE, (0.0, -3.0, crest - 17.0), (diag_len + 6.0, 9.0, 4.0))
    # Rectangular landward backing core closing the corner pocket strictly behind the miter coping
    # (no coplanar overlap with adjacent North/South or Cross revetment coping caps).
    bx = cx + sx * (miter + 92.0)
    by = cy + sy * (miter + 92.0)
    m.box(STONE, (bx, by, (low + bed) / 2.0), (184.0, 184.0, bed - low))
    m.box(PAVE, (bx, by, crest - 8.1), (184.0, 184.0, 15.8), 1.0)
    m.block((bx, by, (low + crest) / 2.0), (184.0, 184.0, crest - low))


def water_stair_flight(m, link):
    """Build a bank-to-water dressed stone stair (design == 'None', <= 18 cm rise) with cheek walls."""
    a, b = link['pointsCm']
    ax, ay, az = a
    bx, by, bz = b
    width = link['widthCm']
    low = m.row['boundsCm'][2]
    dx_v, dy_v = bx - ax, by - ay
    total_len = math.hypot(dx_v, dy_v)
    yaw_deg = math.degrees(math.atan2(dy_v, dx_v))
    steps = max(1, math.ceil(abs(az - bz) / 18.0))
    run = total_len / steps
    rise = (az - bz) / steps
    with m.frame((ax, ay, 0.0), yaw_deg):
        # Top approach landing flush behind the stair head, meeting NorthCanalSouthBank curb cleanly.
        m.box(PAVE, (-110.0, 0.0, az - 46.0), (220.0, width + 60.0, 92.0), 1.0, solid=True)
        for i in range(steps):
            x = (i + 0.5) * run
            z = az - (i + 0.5) * rise
            top_z = az - i * rise
            core_h = top_z - low
            m.box(STONE, (x, 0.0, (low + top_z - 12.0) / 2.0), (run + 0.5, width, max(20.0, core_h - 12.0)))
            m.block((x, 0.0, (low + top_z) / 2.0), (run, width, core_h))
            # Split dressed flagstone nosing per tread.
            joint = (-1) ** i * 16.0
            for y0, y1 in ((-width / 2, joint), (joint, width / 2)):
                m.box(PAVE, (x, (y0 + y1) / 2.0, top_z - 6.0), (run + 1.2, y1 - y0 - 0.6, 12.0), 1.0)
        # Flanking 30 cm dressed ashlar cheek walls closing the carved embankment opening X in [-2350,-2050].
        for side in SIDES:
            cy = side * (width / 2 + 15.0)
            for i in range(steps):
                x = (i + 0.5) * run
                top_z = az - i * rise + 14.0
                m.box(STONE, (x, cy, (low + top_z - 8.0) / 2.0), (run + 0.4, 30.0, max(20.0, top_z - 8.0 - low)))
                m.box(PAVE, (x, cy, top_z - 4.0), (run + 0.6, 32.0, 8.0), 0.9)
                m.block((x, cy, (low + top_z) / 2.0), (run, 30.0, top_z - low))
            newel(m, -14.0, cy, az, az + 112.0, True)
            m.block((-14.0, cy, az + 56.0), (28.0, 28.0, 112.0))


def canal_returns(m,h,layout,district):
    """Follow the same three centerlines as the H16 cuts. Stop either
    cheek at the cross-canal mouths; cover the dry terminal headwalls too.
    """
    west,_,_,east,_,_ = m.row['boundsCm']
    seam = -8253 if district=='D1' else -7750
    miter = 135
    for link in layout['Links']:
        if link['kind']!='canal':
            continue
        points = link['pointsCm']
        cross = link['widthCm']==1100
        if cross and district!='D2':
            continue
        axis = int(cross)
        coords = sorted((p[axis],p[1-axis]) for p in points)
        widths = (531,718) if cross else (642,846)
        if cross:
            start,end = -5758+miter,6558-miter
        else:
            start = max(coords[0][0],seam if district=='D2' else west+2780)
            end = min(coords[-1][0],seam if district=='D1' else east)
        for side in SIDES:
            spans = [(start,end)]
            inside = not cross and side*coords[0][1]<0
            if inside and district=='D2':
                spans = [(start,-2231-miter),(-1169+miter,end)]
            if not cross and district=='D2':
                # WaterStair_02 faces north, Landing_03 faces south, and
                # LNK_D2_WarehouseWaterStair carves North Canal side == -1 X in [-2350, -2050].
                if side==1 and coords[0][1]>0:
                    spans = [(start,-3350),(-3050,end)]
                elif side==1 and coords[0][1]<0:
                    spans = [(start,-5400),(-5000,-2231-miter),(-1169+miter,end)]
                elif side==-1 and coords[0][1]<0:
                    spans = [(start,-2350),(-2050,end)]
            for first,last in spans:
                if cross:
                    # Preserve the exact baseline station grid (-5758..6558) so protected
                    # SM_Port_StoneArch_03 landing & bazaar quay vertices have zero drift.
                    base_cuts = np.linspace(-5758,6558,math.ceil((6558+5758)/200)+1)
                    cuts = np.array([first,*[v for v in base_cuts if first+1e-3<v<last-1e-3],last])
                else:
                    cuts = np.linspace(first,last,math.ceil((last-first)/200)+1)
                for a,b in zip(cuts,cuts[1:]):
                    c = np.interp((a+b)/2,*zip(*coords))
                    face,back = (c+side*d for d in widths)
                    if cross and side<0 and b>BAZAAR_STEPS[0][1] and a<BAZAAR_STEPS[0][2]:
                        # Retain the original canal face. Split the coping
                        # at the risers so its back never cuts across a step.
                        joints = sorted(v for _,lo,hi,_ in BAZAAR_STEPS
                                        for v in (lo,hi) if a+.01<v<b-.01)
                        for lo_y,hi_y in zip([a,*joints],[*joints,b]):
                            mid = (lo_y+hi_y)/2
                            cap = next((z for _,lo,hi,z in reversed(BAZAAR_STEPS) if lo<mid<hi),None)
                            heel = BAZAAR_WALL_X if cap is not None else back
                            revet(m,h,axis,lo_y,hi_y,face,heel,water=True,cap=cap,market=True)
                    else:
                        # Bed the adjacent caps along the two booth approaches
                        # without moving the canal face, retaining wall or UBX.
                        market = cross and side<0 and -1390<(a+b)/2<1390
                        revet(m,h,axis,a,b,face,back,water=True,market=market)
        if district=='D2' and not cross:
            x,y = coords[-1]
            for j in range(12):
                # Stepped radial returns around the closed end of the cut.
                v = (j-5.5)*107
                edge = math.sqrt(642**2-v*v)
                revet(m,h,1,y+v-53.5,y+v+53.5,x+edge,x+840,water=True)
    if district=='D2':
        # Mitered 45-deg ashlar bastions at all four Cross-Canal junction elbows.
        for cx, cy, sx, sy in (
            (-2231, -5758, -1, 1),
            (-1169, -5758, 1, 1),
            (-2231, 6558, -1, -1),
            (-1169, 6558, 1, -1),
        ):
            canal_junction_miter(m, h, cx, cy, sx, sy, miter)
        # Close only the dry notches of Embankment_03. The middle one
        # remains open to the full width of the narrow residential canal.
        for a,b in ((-5700,-5400),(-5000,-4440),(966.667,2226.667)):
            revet(m,h,0,a,b,-5689,-5311,water=True,cap=280)
        revet(m,h,0,1150,1450,7911,8289,water=True,cap=290)
        m.inside = ((-1720,-3450,172),(-2310,-2890,208))


def wharf_facing(m, corners, floor, crest, *, keep_diagonal=False):
    """Finish a partial H16 cell at the D1 waterline or the uphill return.

    Cut each triangle in its own plane. Clamping the low land vertex would
    change the batter of the whole wall and open a seam at the next course.
    Use the higher diagonal so either landscape triangulation stays behind
    the stone. The existing H16 supplies collision all the way to the toe.
    """
    def clip(ring, height, sign):
        out = []
        for a,b in zip(ring[-1:]+ring[:-1],ring):
            if (a[2]-height)*(b[2]-height) < 0:
                t = (height-a[2])/(b[2]-a[2])
                out.append((a[0]+t*(b[0]-a[0]), a[1]+t*(b[1]-a[1]), height))
            if sign*(b[2]-height) >= 0:
                out.append(b)
        return out

    a,b,c,d = corners
    if not keep_diagonal and a[2]+c[2] < b[2]+d[2]:
        a,b,c,d = b,c,d,a
    for face in ([a,b,c], [a,c,d]):
        ring = clip(clip(face, floor, 1), crest, -1)
        if len(ring) >= 3:
            ids = m.points(ring)
            for i in range(1,len(ids)-1):
                m.face([ids[0],ids[i],ids[i+1]],STONE)


def terrace_returns(m,h,lots,links):
    """Skin steep H16 cells with dressed vertical-course masonry in their own frame.

    Include neighbours of inclines and the toe; don't project cobbles down a
    cliff from overhead. Landscape backs the cladding and supplies collision.
    """
    left,north,low,right,south,high = m.row['boundsCm']
    dy,dx = np.gradient(h)
    steep = (np.hypot(dx,dy)>100*math.tan(math.radians(18))) & (h>0)
    cells = steep[1:,1:]|steep[:-1,1:]|steep[1:,:-1]|steep[:-1,:-1]
    orchard = m.name == 'SM_Street_D5_Connections'
    if orchard:
        from regions.shuangjin.d5 import orchard_walk
        orchard_walk.clad_bank(cells, h)
    yy,xx = np.nonzero(cells)
    visible = ((xx-504)*100>=left)&((xx-503)*100<=right)&((yy-504)*100>=north)&((yy-503)*100<=south)
    # Fade the facing into a level foundation. The two-centimetre relief
    # on an exposed cliff exceeds the floor allowance on some terraces.
    relief = np.full(h.shape,2.)
    for lot in lots:
        if lot['kind']!='Modular':
            continue
        z = lot['centerCm'][2]
        a,b,c,d = sj.footprint_bounds(lot)
        area = np.s_[504+math.floor(b/100):505+math.ceil(d/100),
                     504+math.floor(a/100):505+math.ceil(c/100)]
        delta = z-h[area]
        relief[area] = np.where((delta>=1)&(delta<3),.7,relief[area])
    points = {}
    landings = [link for link in links if link['kind'] == 'landing']
    # Most landings start under the quay cap. At these two the outer
    # corners of the existing full courses emerge through the boards.
    # Keep their original diagonal and the lower part of each face.
    plank_beds = {}
    for link in landings:
        if link['id'] in ('LNK_Port_FreightPier_04','LNK_Port_Landing_02'):
            x,y,z = link['pointsCm'][0]
            for dx in (-1,0):
                for dy in (-2,-1,0,1):
                    plank_beds[504+x//100+dx,504+y//100+dy] = z-2
    miter_corners = ((-2231, -5758), (-1169, -5758), (-2231, 6558), (-1169, 6558)) if m.name == 'SM_Street_D2_Connections' else ()
    for i,j in zip(xx[visible],yy[visible]):
        if miter_corners:
            cell_x, cell_y = (i - 503.5) * 100.0, (j - 503.5) * 100.0
            if any(abs(cell_x - cx) < 220.0 and abs(cell_y - cy) < 220.0 for cx, cy in miter_corners):
                continue
        corners = [(i,j),(i+1,j),(i+1,j+1),(i,j+1)]
        if any(h[y,x]+2>high or h[y,x]<low for x,y in corners):
            if m.name == 'SM_Street_D1_Connections':
                # The open coast ends at the high return west of the hill.
                # Leave the canal cuts and two enclosed runs behind solid
                # embankments alone. Carry the wet course 48 cm below datum.
                west,along = (i-504)*100,(j-504)*100
                enclosed = -22400 <= along < -9700 or -3500 <= along < -1700
                if west <= -14300 and not enclosed:
                    # Hide the cut below the planks even where the land
                    # vertex is less than 2 cm below the deck surface.
                    crest = high-1
                    for link in landings:
                        (x,y,z),end = link['pointsCm']
                        if west <= x and west+100 >= end[0] and abs(along+50-y) < link['widthCm']/2+50:
                            crest = min(crest,z-2)
                    wharf_facing(m, [((x-504)*100, (y-504)*100, h[y,x]+relief[y,x])
                                     for x,y in corners], max(low,-48), crest)
            continue
        if (i,j) in plank_beds:
            wharf_facing(m, [((x-504)*100, (y-504)*100, h[y,x]+relief[y,x])
                             for x,y in corners], low, plank_beds[i,j], keep_diagonal=True)
            continue
        for x,y in corners:
            if (x,y) not in points:
                points[x,y] = m.points([((x-504)*100,(y-504)*100,h[y,x]+relief[y,x])])[0]
        a,b,c,d = [points[p] for p in corners]
        m.face([a,b,c],STONE)
        m.face([a,c,d],STONE)
    if orchard:
        orchard_walk.bank_edges(m, h, cells, points)


def street_limits(m,links,lots):
    """Finish the four outer turning edges with inhabited scale guard returns.

    The frozen envelope includes one 240 cm pedestrian return beyond the
    outermost plot, shoulder or tie-off pin on each edge (§SJ022 catalog).
    """
    candidates = [p for k,p in m.row['sockets'].items() if 'Bollard' in k]
    for lot in sj.turning_lots(lots):
        a,b,c,d = sj.footprint_bounds(lot)
        candidates.extend(((a,b,lot['centerCm'][2]),(c,d,lot['centerCm'][2])))
    for link in links:
        if link['kind'] in ('hub','street','quay','alley','stair_street'):
            radius = 0 if link['kind']=='hub' else link['widthCm']/2
            candidates.extend((x+s*radius,y+s*radius,z) for x,y,z in link['pointsCm'] for s in SIDES)
    left,north,low,right,south,high = m.row['boundsCm']
    for axis in (0,1):
        for s in SIDES:
            x,y,z = max(candidates,key=lambda p:s*p[axis])
            def pos(u,v,height):
                return (x+s*u,y+v,height) if axis==0 else (x+v,y+s*u,height)
            def size(u,v,height):
                return (u,v,height) if axis==0 else (v,u,height)
            base_pad = (max(low, z - 120) if m.name == 'SM_Street_D3_Connections'
                        else max(low, z - 300) if m.name == 'SM_Street_D5_Connections' else z - 32)
            m.box(PAVE,pos(106,0,(base_pad+z)/2),size(268,260,z-base_pad),1.4,solid=True)
            for v in (-98,98):
                base = max(low,z-220)
                m.box(STONE,pos(202,v,(base+z)/2),size(62,62,z-base),2,solid=True)
                newel(m,*pos(209,v,z),z+96,True)
            for dz in (30,76):
                m.box(WOOD,pos(209,0,z+dz),size(14,206,14),1)
            m.block(pos(209,0,z+45),size(23,222,90))
    # At the highest landing the guard is 110 cm; footings descend 220 cm
    # at the bottom of the district. Open-air docks use through-piles below.
    x,y,z = max(candidates,key=lambda p:p[2])
    # The padded bounds at these bends clip the corner of the adjacent
    # room. Bed the posts on the edge of the actual top landing instead.
    if m.name=='SM_Street_D3_Connections':
        x,y = 13685,-17202  # Customs Avenue, past the broker's office
    if m.name=='SM_Street_D4_Connections':
        x,y = 13435,14382   # Teahouse Ridge, past the music salon
    m.box(STONE,(x,y,z-16),(177,57,32),1,solid=True)
    for s in SIDES:
        newel(m,x+66*s,y,z,high,True)
        m.block((x+66*s,y,z+55),(33,33,110))
    m.box(WOOD,(x,y,z+81),(132,18,12),1.3,solid=True)
    x,y,z = min(candidates,key=lambda p:p[2])
    m.box(STONE,(x,y,(low+z)/2),(107,107,z-low),1,solid=True)


def terrace_course(m,x0,x1,y0,y1,top,index,*,along_x=True,depth=78,joint=1.8):
    """One walkable course with a single bed and a staggered dressed face."""
    w,d = x1-x0,y1-y0
    x,y = (x0+x1)/2,(y0+y1)/2
    # Overlap neighbours by less than a millimetre. A ray down a riser
    # must still hit the course after the two boxes are rounded for FBX.
    m.block((x,y,top-depth/2),(w+.06,d+.06,depth))
    # Bed the bevel right up to its shoulder, including where two steps
    # share an edge viewed from downhill.
    m.box(STONE,(x,y,top-(depth+joint)/2),(w,d,depth-joint))
    market_flags(m,x,y,top,w,d,along_x,index)


def freight_pier_apron(m, layout):
    """Join the fourth pier to the rising bank beyond the last quay wall."""
    link = next(r for r in layout['Links'] if r['id']=='LNK_Port_FreightPier_04')
    with m.frame(link['pointsCm'][0],0):
        # The south corner reaches over the cut bank. Carry the flags to
        # the same level as the other quay heads, on a deep masonry bed.
        terrace_course(m,5,220,-290,290,10,4,along_x=False,depth=185)
        # A replaceable oak sill takes the wheels before they reach the
        # first deck board. Cut its ends around the two 24 cm post bases.
        # Project 2 cm beyond both rubbing strips. A flush end shares
        # their vertical face and flickers when seen from a boat.
        m.block((-21,0,-4),(52,584,24))
        m.box(WOOD,(-21,0,-4),(52,510,24),1.2)
        for side in SIDES:
            m.box(WOOD,(-41,side*273.5,-4),(12,37,24),.8)
            m.box(WOOD,(-3,side*273.5,-4),(16,37,24),.8)
            m.box(WOOD,(-23,side*285.5,-4),(24,13,24),.6)
            # Fit the clipped corners of each post. Otherwise the rising
            # bank shows in the four small gaps around the mortise.
            for i,j in CORNERS:
                x,y = -23+12*i,side*267+12*j
                corner = [(x,y),(x-i,y),(x,y-j)]
                if i!=j:
                    corner.reverse()
                m.loft([[(u,v,z) for u,v in corner] for z in (0,6.5)],WOOD)


def tailor_steps(m):
    """From the mid-terrace moon gate to the re-graded tailor's front door (DEC-139).

    Local Y enters the opening; five dressed steps climb through the moon gate
    to +89.5 cm (0.5 cm below BLD_D5_045's reseated sill at Z=1760), then turn
    west along a level bamboo garden walk with lowered bench bay.
    """
    # Step gently up from lowered LNK_D5_MidTerraceHutong (~+3.3 cm local) to
    # clear CONN_D5_011's 22 cm circular moon-gate sill with <= 12 cm rises.
    terrace_course(m,-151,151,-162,-108,15.0,0)
    terrace_course(m,-151,151,-108,-54,25.5,1)
    terrace_course(m,-189,189,-54,54,30.0,2)
    for side,top in ((-1,58),(1,12)):
        x = 246*side
        m.box(STONE,(x,0,top-42),(114,103,84),1.1,solid=True)
        m.box(PAVE,(x,0,top-.6),(119,111,5),1.3)
    # Two pots flanking the down-slope pier on a single ledge (top = 26.0 cm).
    m.box(STONE,(225,-93,-12),(146,82,68),1.4,solid=True)
    m.box(PAVE,(225,-93,22.5),(148,84,7),.95,solid=True)
    # Five dressed steps climbing from 30.0 cm to +89.5 cm (+11.9 cm rise <= 18 cm).
    for i in range(5):
        y = 54+i*42
        top = round(30.0 + (i + 1) * 11.9, 2)
        terrace_course(m,-122,122,y,y+42,top,i)
        for s in SIDES:
            m.box(STONE,(s*131,y+21,top-21),(18,42,56),1,solid=True)

    terrace_course(m,-122,122,264,478,89.5,1,along_x=False,depth=112)
    # Keep the lower flight open to the view through the round door.
    # A stone seat guards the far edge of the turn, before the bamboo (top = 100.0 cm).
    m.box(STONE,(112,376,74),(20,221,116),1.6,solid=True)
    m.box(STONE,(164,358,39),(84,222,114),2,solid=True)
    m.box(PAVE,(164,358,96),(85,224,8),1,solid=True)
    m.box(STONE,(0,478,85),(242,17,96),1.4,solid=True)
    m.box(PAVE,(0,478,134),(246,18,7),1.2,solid=True)
    # Level bamboo-garden terrace walk from x=-122 to x=-752 at +89.5 cm
    # (replaces the old 18-step cliff climb after DEC-139 seam re-grading).
    for i in range(6):
        x = -122 - i * 105
        terrace_course(m,x-105,x,264,478,89.5,i,along_x=False,depth=112)
        for y in (255,487):
            m.box(STONE,(x-52.5,y,89.5-45),(105,18,108),.9,solid=True)
    # Low dressed garden parapet rail along the level bamboo-garden walk.
    for y in (255,487):
        for j in (0,2,4,6):
            x = -122 - 105 * j
            m.box(PAVE,(x,y,89.5+7),(22,22,24),1.1,solid=True)
            m.box(WOOD,(x,y,89.5+47),(11,11,75),.7,solid=True)
            m.box(WOOD,(x,y,89.5+84),(15,15,8),.85)
        for dh in (36,76):
            m.beam(WOOD,(-122,y,89.5+dh),(-752,y,89.5+dh),
                   (8,9) if dh==76 else (8,7),solid=True)
    # Return along the house wall, clear of the outward door and its stop.
    terrace_course(m,-992,-752,254,478,89.5,2,along_x=False,depth=112)
    terrace_course(m,-992,-752,478,1010,89.5,1,depth=112)
    # Lowered bench bay opposite the shutter (top = 89.5 cm, supporting TailorLane_*).
    m.block((-704,726,31.5),(96,444,116))
    m.box(STONE,(-704,726,22.5),(96,444,98))
    cuts = (504,609,778,850,948)
    for a,b in zip(cuts,cuts[1:]):
        m.box(PAVE,(-704,(a+b)/2,80.5),(96,b-a,18),.9)
    m.box(STONE,(-647,726,67),(18,446,90),1.2,solid=True)
    m.box(PAVE,(-647,726,114),(23,452,8),1.4,solid=True)


def line_shoes(m,half):
    """Stone sockets under the two exposed timber feet of a clothesline."""
    for side in SIDES:
        y = half*side
        m.box(STONE,(0,y,-24),(43,42,44),1.3,solid=True)
        m.box(PAVE,(0,y,-4),(47,46,8),1,solid=True)


def canal_shelter_bed(m):
    """Support the D2 colonnade between the high road and the towpath."""
    # Mortared heel beneath the floorboards and their 4 cm wearing surface.
    # Carry collision with the street, as only the boards span the walk.
    m.box(STONE,(0,24,-19),(744,272,38))
    m.block((0,24,2),(744,272,4))
    for side in SIDES:
        # End grain above a dressed step, including the west end where the
        # plaza drops almost 9 cm below the arcade's nominal foot socket.
        m.box(PAVE,(side*386,24,-19),(28,272,38),.7,solid=True)
    # Bed the wet edge independently. Leave a continuous shallow gullet
    # below the roof-drip line with flush bridges out to the quay.
    m.box(STONE,(0,-167,-20),(744,110,40),solid=True)
    m.box(STONE,(0,189,-20),(744,58,40),solid=True)
    m.box(STONE,(0,243,-20),(744,50,36),solid=True)
    for j in range(-4,5):
        u = j*82
        for y,w in ((227,18),(263,10)):
            m.box(PAVE,(u,y,-2),(81.9,w,9),.7,solid=True)
        if j in (-4,0,4):
            for i in range(-4,5):
                m.box(STONE,(u+9*i,247,-1),(6,22,7),.4)
            m.block((u,247,-1),(82,22,7))


def work_sections(recipes,catalog, districts):
    """Build a single course under adjacent feet on the same rise.

    Use the compiled item offsets, including seed rounding. The extra
    2.5 cm bears the bottom bevel and stays inside the packing margin.
    """
    from itertools import groupby
    from shuangjin_street_levels import COURSES, D1_LAID_BEDS
    from regions.shuangjin.d4.courses import SET_STONES, installed_courses
    seen = set()
    for recipe in recipes:
        for stock in (False,True):
            key = recipe['id']+('_Stock' if stock else '')
            if key not in COURSES:
                continue
            frame = recipe['workAnchorCm']
            yaw = recipe['workYawDeg']
            objects = recipe['backStock'] if stock else recipe['items']
            feet = []
            for item in objects:
                if item['supportId']!='Ground':
                    continue
                if stock:
                    pos,turn = item['locationCm'],item['yawDeg']
                else:
                    pos = sj.transform_cm(item['offsetCm'],recipe['centerCm'],recipe['yawDeg'])
                    turn = item['yawDeg']+recipe['yawDeg']-yaw
                if turn%90:
                    raise ValueError(f'{key}: remeasure the angled return')
                x,y,_ = sj.local_cm(pos,frame,yaw)
                w,d,_ = catalog[item['variant']]['spanCm']
                if turn%180:
                    w,d = d,w
                feet.append((pos[2],x-w/2-2.5,x+w/2+2.5,y-d/2-2.5,y+d/2+2.5))
            if key in SET_STONES:
                # Keep the street in place when its movable displays change.
                if not feet:
                    raise ValueError(f'{key}: installed pitch has no ground items')
                for anchor,stone_yaw,rect in installed_courses(key,COURSES[key]):
                    yield dict(recipe,workYawDeg=stone_yaw),anchor,rect
                seen.add(key)
                continue
            for level,items in groupby(feet,key=lambda f:f[0]):
                _,left,right,front,back = zip(*items)
                rect = (min(left),max(right),min(front),max(back))
                x,y = frame[:2]
                if key in D1_LAID_BEDS:
                    # Replacing merchandise must not move an existing plinth.
                    # Reject a relocated pitch instead of leaving its bed behind.
                    x,y,heading,rect = D1_LAID_BEDS[key]
                    dx,dy,_ = sj.local_cm(frame,(x,y,level),heading)
                    if (yaw != heading or level != COURSES[key] or
                            any(not (rect[0] < (l+r)/2+dx < rect[1] and
                                     rect[2] < (f+b)/2+dy < rect[3])
                                for l,r,f,b in zip(left,right,front,back))):
                        raise ValueError(f'{key}: remeasure the laid stone bed')
                if key == 'SCN_D2_28':
                    # Keep the full quay apron out to the bollard and back
                    # to the kerb. The rice measures use only its centre.
                    l,r,f,b = rect
                    rect = (l-98,r+32,f-44,b+24)
                if key == 'STL_D2_110_Stock':
                    # Soil rises 7.5 mm above the back table datum at the
                    # outer corner. Bed the brass feet 9 mm into the flags.
                    level += .9
                yield recipe,(x,y,level),rect
                seen.add(key)
    required = {key for key in COURSES if int(key[5]) in districts}
    if seen != required:
        raise ValueError(f'Unbuilt working surfaces: {sorted(required-seen)}')


def work_bed(m,recipe,finish,anchor=None,rect=None):
    """Carry the work above stepped flags without extending into its aisle."""
    anchor,yaw = anchor or recipe['workAnchorCm'],recipe['workYawDeg']
    if recipe['id'] == 'SCN_D6_16':
        from regions.shuangjin.d6.lookout import drying_steps
        with m.frame(anchor,yaw):
            drying_steps(m, terrace_course, cell)
        return
    if recipe['id'] == 'SCN_D6_20':
        from regions.shuangjin.d6.lookout import plum_landing
        # The three surveyed rises also carry a separately placed tea
        # tray. Keep each working flag at its own seed height.
        with m.frame(anchor,yaw):
            rect = plum_landing(m, terrace_course, cell, anchor[2]-recipe['workAnchorCm'][2])
    def section(x0,x1,y0,y1):
        length,depth = x1-x0,y1-y0
        def ring(l,r,t,b,z,inset=0):
            return [sj.transform_cm((x,y,z),anchor,yaw) for x,y in
                    ((l+inset,t+inset),(r-inset,t+inset),(r-inset,b-inset),(l+inset,b-inset))]
        # A single oriented collision box carries all the cut courses.
        bed_depth = -64 if recipe['district'] == 5 or recipe['id'] == 'SCN_D3_36' else -48
        def full(z):
            return ring(x0,x1,y0,y1,z)
        m.hulls.append(full(bed_depth)+full(0))
        wood = finish=='boards'
        m.loft([full(bed_depth),full(-5)],WOOD if wood else STONE)
        nx = math.ceil(length/(288 if wood else 92))
        ny = math.ceil(depth/(19 if wood else 52))
        for j in range(ny):
            for i in range(nx):
                l,r = (x0+length*k/nx for k in (i,i+1))
                t,b = (y0+depth*k/ny for k in (j,j+1))
                rings = [ring(l,r,t,b,z,cut) for z,cut in ((-5,0),(-.45,0),(0,.35))]
                if wood:
                    # Run the timber grain parallel to the length of the bench.
                    uv = [(.23*j+v*(b-t)/280,.37*i+.13*j+u*(r-l)/280)
                          for u,v in ((0,0),(1,0),(1,1),(0,1))]
                    m.loft(rings,WOOD,top_uv=uv)
                else:
                    uv = [course_uv(.5+u*(r-l)/380,.5+v*(b-t)/380) for u,v in CORNERS]
                    m.loft(rings,STONE,top=FLAG,top_uv=uv)

    if rect is not None:
        section(*rect)
        return
    w,d = recipe['apronCm']
    if recipe['id']=='SCN_D2_04':
        # Drop back with the cutting table. Stop short of the high flag
        # behind its first leg, leaving room for the dyer to turn.
        section(-w/2,-41,-d,0)
        section(-41,56,-74,0)
        section(56,w/2,-74,-13)
    else:
        section(-w/2,w/2,-d,0)
    if recipe['id']=='STL_D4_002':
        # Return the stones beneath the tea service at the back of the stall.
        section(-56,56,0,82)
    if recipe['id']=='STL_D6_002':
        votive, = recipe['backStock']
        if votive['variant']!='SM_Trade_Ritual_01':
            raise ValueError('Shrine votive support changed')
        with m.frame(votive['locationCm'],yaw):
            m.box(STONE,(0,0,-28),(71,71,50),1.4,solid=True)
            m.box(PAVE,(0,0,-3),(73,73,6),.85,solid=True)


def lantern_landing(m):
    """The crest is also the working apron of the uphill sweet shop.

    Coordinates follow CONN_D4_048. The west side meets its final tread at
    X=490. Turn the next risers along the road before climbing east again.
    The shop leaf swings *out* 105 degrees, down to Y=60 at the tip.
    """
    # Each stretcher course shares a single level support. Carry the last
    # cross stone through the skew cut beneath the shop's own sill.
    terrace_course(m,490,1160,-197,36,97,1)
    terrace_course(m,490,1160,36,164,90.5,2,along_x=False)
    terrace_course(m,490,600,-264,-197,105,3)
    terrace_course(m,600,1160,-352,-197,111,4)
    # The street bends away from the shop here. Step the outer edge up
    # separately, leaving the detached shop posts on their own toe stones.
    terrace_course(m,1160,1240,-366,36,111,6,along_x=False)
    terrace_course(m,1160,1240,36,154,102,7)
    terrace_course(m,1240,1380,-424,40,125,8,along_x=False)
    terrace_course(m,1240,1380,40,125,111,9)
    terrace_course(m,1380,1474,-266,40,125,10,along_x=False)
    terrace_course(m,1380,1474,40,125,111,11)
    # The new access off the avenue starts clear of the crossing.
    terrace_course(m,600,1160,-417,-352,124,12)
    terrace_course(m,600,1160,-489,-417,136,13)
    terrace_course(m,600,1160,-624,-489,148,14)


# Lantern Street. The frame maker works outside between the screen and
# the upper dining pitch. Both drying rails and the benches are fixed to
# this street. The paper lights themselves use the district fixture kit.
CANE = cell('ContactClamp',2,0)
OIL = cell('ContactClamp',0,1)
TEA_STAIN = cell('ContactClamp',0,0)
SCORED = cell('ContactClamp',2,1)
PALE = cell('ContactClamp',2,2)


def lamp_platform(m):
    """Continuous masonry bed, staggered retaining faces and a pegged deck."""
    left,right,back,front = 78,1222,-1458,-624
    w,d = right-left,front-back
    x,y = (left+right)/2,(front+back)/2
    # Dress the outside of the buried mass in courses. The hillside is
    # highest at the east return, lowest by the back of the inn.
    m.block((x,y,46),(w,d,204))
    m.box(STONE,(x,y,36),(w-26,d-26,184))
    for course in range(6):
        z = -41+30*course
        for side in SIDES:
            for across,length,half in ((True,w,d/2),(False,d-28,w/2)):
                count = round(length/105)
                shift = (.23 if course%2 else -.23)*side
                cuts = [0,*[(j+shift)*length/count for j in range(1,count)],length]
                for a,b in zip(cuts,cuts[1:]):
                    mid = (a+b-length)/2
                    u,v = mid,side*(half-7)
                    at = (x+u,y+v,z) if across else (x+v,y+u,z)
                    size = (b-a,14,30) if across else (14,b-a,30)
                    m.box(STONE,at,size,1.3)
    # A draining stone perimeter for the two wall seats. Keep the centre
    # dry-fitted, with end joints always falling on a sleeper line.
    for x0,x1,y0,y1 in ((left,right,back,-1304),(left,right,-672,front),
                        (left,218,-1304,-672),(1162,right,-1304,-672)):
        m.box(PAVE,((x0+x1)/2,(y0+y1)/2,136),(x1-x0,y1-y0,24),1.35)
    m.box(WOOD,(690,-988,134),(944,632,14))
    for j in range(32):
        y0 = -1304+j*19.75
        stops = [218,454,926,1162] if j%2 else [218,690,1162]
        for i,(a,b) in enumerate(zip(stops,stops[1:])):
            def course(z,inset):
                return [(u,v,z) for u,v in ((a+inset,y0+inset),(b-inset,y0+inset),
                                            (b-inset,y0+19.75-inset),(a+inset,y0+19.75-inset))]
            # UV0 runs along the grain. Advance the cut on successive boards.
            u,v = .107*j,.21*i+.071*j
            m.loft([course(141,0),course(147.3,.08),course(148,.44)],WOOD,
                   top_uv=[(u+s*19.75/405,v+t*(b-a)/405) for s,t in ((0,0),(0,1),(1,1),(1,0))])
            if j%2==0:
                for end in (a+6,b-6):
                    m.tube(OIL,[(end,y0+10,147.9),(end,y0+10,148.18)],1.05,8)
    # Stone returns catch the ends of the upstairs walk. The lower stair
    # cheek laps the old screen plinth without disturbing its pots.
    terrace_course(m,557,600,-474,-268,107,6)
    m.box(STONE,(598,-549,75),(4,150,116),.8,solid=True)
    terrace_course(m,1160,1222,-624,-366,135,9)
    terrace_course(m,1222,1240,-424,-366,124,10)


def lamp_cap(m):
    """A shallow grey tile cap on a working crossbar, open on both sides."""
    def bed(t,u,dz=0):
        return (875+311*t,-385+54*u,477+17*max(0,1-abs(u))**1.7+11*t**6+dz)
    # The thin curved fields close against a common ridge. Box support
    # follows the pitch, above the public path throughout.
    for side in SIDES:
        for i in range(4):
            a,b = sorted((side*i/4,side*(i+1)/4))
            m.loft([[bed(k/14,u,z) for u,z in ((a,-6),(b,-6),(b,0),(a,0))]
                    for k in range(-14,15)],TILE)
        for j in range(-21,22):
            t = j/21.4
            m.tube(TILE,[bed(t,side*i/4) for i in range(5)],3.7,8)
            m.tube(TILE,[bed(t,side*u) for u in (.96,1.015)],4.6,10)
            if j%2==0:
                m.beam(WOOD,bed(t,0,-9),bed(t,side,-10),(6,8))
        m.tube(WOOD,[bed(j/14,side*.91,-10) for j in range(-14,15)],5,8)
        m.tube(TILE,[bed(side*.985,i/8,2) for i in range(-8,9)],5.2,12)
    m.tube(TILE,[bed(j/16,0,1) for j in range(-16,17)],6.5,12)
    for a,b in ((-1,-.5),(-.5,0),(0,.5),(.5,1)):
        m.beam(WOOD,bed(0,a,-8),bed(0,b,-8),(612,10),solid=True)


def lamp_standard(m,x,y,z,head,diameter):
    """Chamfered stone shoe, tapered cedar, shoulder and projecting tenons."""
    w = diameter
    m.box(STONE,(x,y,z+8),(w+20,w+20,16),1.6,solid=True)
    m.tube(PAVE,[(x,y,z+h) for h in (15,20,29,35,39)],
           [w/2+k for k in (8,10,6,6,2)],16)
    m.tube(WOOD,[(x,y,z+36),(x,y,z+58),(x,y,head)],(w*.51,w*.5,w*.45),16)
    m.block((x,y,(z+16+head)/2),(w,w,head-z-16))
    for h in (z+46,head-23):
        m.tube(OIL,[(x,y,h-3),(x,y,h+3)],w*.54,16)
    m.box(OIL,(x,y,head-6),(w+7,w+7,13),1.3)


def lamp_gate(m):
    """Set the lights on the outer shoulders, never under the central lintel."""
    for x,hand in ((645,1),(1105,-1)):
        lamp_standard(m,x,-385,124,438,28)
        for j in range(3):
            span = 45+27*j
            z = 438+j*12
            m.box(WOOD,(x,-385,z),(span,15,10),.75)
            m.box(OIL,(x,-385,z+4),(17,span,10),.75)
            for s in SIDES:
                m.box(CANE,(x+s*(span/2-8),-385,z+6),(13,18,8),.6)
                m.box(WOOD,(x,-385+s*(span/2-8),z+7),(19,14,7),.6)
        # Keep the pins on the lamp axes. The yard lamps have wide cleats
        # with two ferrules, so carry the timber 24 cm beyond those pins.
        for side,reach,offset,z,overhang in ((1,47,60,395,9),(-1,55,40,355,24)):
            y = -385+side*reach
            # Recess the through tenon 1 cm from both faces of the bar.
            m.box(WOOD,(x,-385+side*reach*.5,z+5),(12,reach+14,8),.7)
            m.beam(OIL,(x,-385,z-38),(x,y,z+4),8)
            heel,tip = x-hand*9,x+hand*(offset+overhang)
            m.box(WOOD,((heel+tip)/2,y,z+5),(abs(tip-heel),11,10),.7)
            m.beam(WOOD,(x,y,z+8),(x+hand*offset*.73,y,z+26),6)
            m.beam(OIL,(x+hand*offset*.73,y,z+26),(x,-385,z+26),6)
            m.tube(CANE,[(x+hand*offset,y-6,z+5),(x+hand*offset,y+6,z+5)],2.4,10)
        m.beam(WOOD,(x,-385,399),(x+hand*100,-385,468),13)
        # Low side rail protects the shoulder and the under-lamp space.
        rail_x = x+hand*61
        for y,z in ((-269,111),(-529,148)):
            lamp_standard(m,rail_x,y,z,245,14)
            m.box(WOOD,(rail_x,y,248),(22,22,8),1)
        m.box(WOOD,(rail_x,-399,236),(12,268,12),1.1,solid=True)
        m.box(WOOD,(rail_x,-399,176),(8,256,8),.6)
        for j in range(7):
            m.box(WOOD,(rail_x,-491+31*j,205),(6,6,54))
        m.block((rail_x,-399,191),(9,252,80))
        # A rubbed upper edge and a shallow lozenge in each rail bay.
        m.box(OIL,(rail_x,-399,242),(10,146,1.2),.3)
        for y in (-473,-411,-349):
            for sign in SIDES:
                m.beam(CANE,(rail_x,y,205),(rail_x,y+12,205+sign*17),3.1)
                m.beam(CANE,(rail_x,y+24,205),(rail_x,y+12,205+sign*17),3.1)
    for z,span in ((467,570),(480,597)):
        m.box(WOOD,(875,-385,z),(span,21,14),1.1,solid=True)
    lamp_cap(m)


def lamp_hoop(m,x,y,z,r,t,mat):
    """Continuous band bent around a circular mould."""
    def rim(i):
        a = math.tau*i/24
        return [(x+(r+s)*math.cos(a),y+(r+s)*math.sin(a),z+h)
                for s,h in ((-t,-t),(-t,t),(t,t),(t,-t))]
    # Loft the closed band without a coplanar pair of end caps.
    loops = [m.points(rim(i)) for i in range(24)]
    for a,b in zip(loops,loops[1:]+loops[:1]):
        for j in range(4):
            m.face([a[j-1],a[j],b[j],b[j-1]],mat)


def cane_shell(m,x,y,z,r,*,paper=False):
    """A twelve-rib shade on its setting ring, ready for the paper panels."""
    def at(j,t,radius):
        a = math.tau*j/12
        return (x+radius*r*math.cos(a),y+radius*r*math.sin(a),z+t*r)
    outline = ((.08,.58),(.28,.82),(.7,.98),(1.23,1),(1.77,.96),(2.12,.83),(2.29,.57))
    for j in range(12):
        m.tube(CANE,[at(j,t,q) for t,q in outline],.78,6)
        if paper and 4<=j<=10:
            # The first loose edge still curls away from the frame.
            # Give the paper a physical back, including the narrow rim.
            panels = 3 if j==4 else 1
            def paper_edge(u,t,q):
                lifted = .24*(1-u)**2 if j==4 else 0
                return q+lifted*math.sin(math.pi*(t-.08)/2.21)
            for k in range(panels):
                a,b = k/panels,(k+1)/panels
                m.loft([[at(j+u,t,paper_edge(u,t,q)+offset) for u,offset in
                         ((a,-.015),(a,.002),(b,.002),(b,-.015))]
                        for t,q in outline],PALE)
    for t,q in (outline[0],outline[2],outline[4],outline[-1]):
        lamp_hoop(m,x,y,z+t*r,r*q,1.1 if q>.9 else 1.7,OIL)
    for t in (0,2.28):
        m.tube(OIL,[(x,y,z+r*t),(x,y,z+r*(t+.14))],r*.61,16)
    m.tube(CANE,[(x-9,y,z+2.4*r),(x-6,y,z+2.64*r),
                 (x+6,y,z+2.64*r),(x+9,y,z+2.4*r)],.87,7)


def frame_bench(m):
    """Through-tenoned trestles, binding jig, papering tools and loose stock."""
    for x in (329,623):
        for y in (-964,-902):
            m.box(OIL,(x,y,185),(12,12,74),.9)
            m.box(WOOD,(x,y,152),(17,18,8),1)
            m.beam(WOOD,(x,y,188),(x+(44 if x<400 else -44),y,221),9)
        m.box(WOOD,(x,-933,217),(17,86,11),.8)
        m.box(WOOD,(x,-933,169),(10,87,10),.6)
    m.box(WOOD,(476,-933,171),(333,10,12),.8)
    for x in (317,635):
        m.box(CANE,(x,-933,173),(5,19,7),.45)
    for j,mat in enumerate((WOOD,SCORED,TEA_STAIN,WOOD)):
        y = -966+22*j
        if mat==WOOD:
            m.box(mat,(476,y,227),(360,22,10),.66)
        else:
            # A scuffed lip below the papering tools. Only the short
            # inset at the station carries the worn atlas face.
            a = 356+76*j
            for x0,x1,face in ((296,a,WOOD),(a,a+131,mat),(a+131,656,WOOD)):
                m.box(face,((x0+x1)/2,y,227),(x1-x0,22,10),.52)
    m.block((476,-933,190),(360,88,84))
    m.block((351,-933,265),(54,54,66))
    m.block((497,-946,260),(45,45,56))
    with m.frame((351,-933,232),-96):
        cane_shell(m,0,0,0,29,paper=True)
    cane_shell(m,497,-946,232,24)
    # A loose ring beside its form. The other half of the bench is
    # clear for the maker to tie off the next set of splints.
    lamp_hoop(m,607,-917,233.1,20,1.1,CANE)
    m.box(OIL,(607,-938,234),(3,6,4),.3)
    # Thread the binding through the stop and lift it over the flange
    # onto the winding of the spool at (639,-951).
    m.tube(OIL,[(607,-941,234),(611,-945,232.6),(620,-944,232.6),
                (627,-939,232.6),(635,-943,236),(640,-946.75,239.5)],.54,6)
    for x in (394,402,410):
        m.tube(CANE,[(x,-966,232.9),(x+1,-913,232.9)],.9,7)
        m.tube(OIL,[(x+1,-913,232.9),(x+1,-904,232.9)],(.97,.27),7)
    for z in (233.3,235.8):
        m.tube(PALE,[(443,-969,z),(465,-969,z)],1.4,9)
    for i in range(5):
        m.box(CANE,(455+i*5,-931,156.89),(4,73,3),.4)
    m.box(WOOD,(465,-931,151.7),(35,79,7.4),.6)
    # Tied laths beside the jig, stored vertically between the two rails.
    for y in (-1022,-1090):
        m.tube(WOOD,[(259,y,148),(259,y,152),(259,y,201)],(19,21,25),12)
        for z in (157,193):
            lamp_hoop(m,259,y,z,22 if z==157 else 25,1.7,OIL)
        for j in range(15):
            a = j*math.tau/15
            m.beam(CANE,(259+15*math.cos(a),y+15*math.sin(a),200),
                   (259+25*math.cos(a),y+26*math.sin(a),271+13*(j%5)),(3.1,1.35))
        m.block((259,y,224),(46,46,152))


def drying_rails(m):
    """Pair the lamp patterns and leave one empty hook above the work."""
    for x in (274,574,880):
        lamp_standard(m,x,-1272,148,391,18)
        m.box(WOOD,(x,-1272,396),(26,36,12),.8)
        for sign in SIDES:
            if 260<x+sign*67<890:
                m.beam(WOOD,(x,-1272,336),(x+sign*67,-1272,391),9)
    m.box(WOOD,(577,-1272,390),(672,16,13),.9,solid=True)
    m.box(WOOD,(577,-1272,234),(612,13,14),.8)
    m.box(WOOD,(577,-1272,166),(612,10,12),.8)
    m.block((577,-1264,252),(610,36,208))
    for i in range(19):
        m.box(WOOD,(307+30*i,-1272,200),(6,7,57))
    for x in (368,468,574,674,774):
        m.box(OIL,(x,-1263,389),(10,51,10),.6)
        m.tube(CANE,[(x,-1243,394),(x,-1243,399)],2,8)
    m.tube(CANE,[(574,-1248,385),(574,-1248,372),(575,-1244,367),
                 (576,-1249,358),(572,-1246,344)],1.25,7)
    # Return on the high side. Slats screen the back of the working court
    # while leaving a view down to the dining pitch through the rails.
    for y in (-1384,-1125,-874,-650):
        lamp_standard(m,1188,y,148,382,19)
        m.box(WOOD,(1188,y,387),(29,29,11),1)
    # Centre the 12 cm cantilever in the 14 cm top rail.
    for z in (167,245,354,378):
        m.box(WOOD,(1188,-1017,z),(13,762,14),.85)
    for i in range(24):
        y = -1351+29*i
        m.box(OIL,(1188,y,207),(7,8,69))
        if i%2:
            m.box(CANE,(1188,y,299),(4,5,98))
    m.block((1188,-1017,267),(14,734,236))
    # Cover the full pattern cleat at x=1127. House the knee in the
    # nearest upright and the rail, clear of the outer ferrule.
    m.box(WOOD,(1151.5,-896,378),(100,14,12),.75)
    m.beam(WOOD,(1188,-874,331),(1158,-896,376),9)
    for x in (170,1036):
        lamp_standard(m,x,-1384,148,379,24)
    for left,right in ((170,220),(960,1190)):
        for z in (171,245,358):
            m.box(WOOD,((left+right)/2,-1384,z),(right-left,13,13),.7)
        m.block(((left+right)/2,-1384,254),(right-left,13,212))
    for x in range(985,1171,24):
        m.box(WOOD,(x,-1384,265),(6,7,190))
    for z in (166,247,356):
        m.box(OIL,(161,-1342,z),(12,88,12),.6)
    m.block((161,-1342,257),(13,88,198))


def lamp_finishes(m):
    """End posts, a paper store and the shade being tested at the stair."""
    # Bury the unpainted ends of the two courtyard walls in deep mortises.
    # Leave the tile drip edge above the end grain.
    def stop(x,y,span,head):
        m.box(STONE,(x,y,173),(18,span+12,50),1.3,solid=True)
        m.box(WOOD,(x,y,(head+198)/2),(16,span,head-198),1,solid=True)
        for z in (204,259,head-43,head-7):
            m.box(OIL,(x,y,z),(19,span+6,9),.7)
        for s in SIDES:
            m.box(WOOD,(x,y+s*(span/2-5),(head+198)/2),(19,10,head-198),.65)
    stop(973,-1383,82,512)
    stop(207,-1383,82,512)
    with m.frame((148,-1308,0),90):
        stop(0,0,72,499)
    with m.frame((148,-632,0),90):
        stop(0,0,72,499)
    # A slatted screen protects cut paper and hoop stock behind the jig.
    for y in (-1254,-1028,-802,-682):
        m.box(WOOD,(213,y,273),(16,15,250),.85,solid=True)
        m.box(WOOD,(213,y,399),(24,22,11),1.2)
    for z in (158,258,366,390):
        m.box(WOOD,(213,-966,z),(13,596,13),.65)
    for j in range(32):
        y = -1245+18*j
        m.box(WOOD,(211,y,208),(6,17,93))
        m.box(OIL,(213,y,310),(6,5,103))
    for j in range(8):
        y = -1241+72*j
        for s in SIDES:
            m.beam(CANE,(218,y,312),(218,y+31,312+s*41),4.5)
            m.beam(CANE,(218,y+62,312),(218,y+31,312+s*41),4.5)
    m.block((213,-966,268),(12,588,240))
    # Stored setting hoops, short lengths of paper and a weighted pin.
    for i,y in enumerate((-1173,-1081,-971,-869,-780)):
        m.tube(WOOD,[(216,y,362),(248,y,362)],3,8)
        m.tube(CANE,[(245,y,361),(245,y,370)],1.8,8)
        if i==2:
            m.tube(CANE,[(240,y,362),(238,y+3,331),(237,y,310)],1,7)
            continue
        radius = (32,26,0,30,21)[i]
        for x in (228,234,240):
            # The split hoop hangs from its inner edge.
            m.tube(CANE if x==234 else OIL,
                   [(x,y+radius*math.sin(j*math.tau/24),
                     366-radius+radius*math.cos(j*math.tau/24)) for j in range(25)],1.3,5)
        m.box(PALE,(234,y,366-2*radius),(17,8,4),.6)
    # Slim fitting bench, outside the western handrail. The pale panels
    # face the approaching customer, the unbound ribs face the worker.
    for y in (-457,-307):
        for x in (531,586):
            base = 102 if x<557 else 107
            m.box(OIL,(x,y,(base+186)/2),(10,11,186-base),.6)
        m.box(WOOD,(557,y,178),(71,13,12),.6)
    for j in range(4):
        x = 531+18*j
        if j==1:
            m.box(SCORED,(x,-343,187),(18,105,8),.65)
            m.box(WOOD,(x,-433.5,187),(18,76,8),.65)
        else:
            m.box(WOOD,(x,-381,187),(18,181,8),.65)
    m.box(OIL,(557,-381,132),(12,160,11),.6)
    for y in (-457,-307):
        m.box(WOOD,(557,y,132),(63,12,11),.6)
    m.block((558,-381,146.5),(72,181,89))
    m.block((558,-380,227),(57,57,72))
    with m.frame((558,-380,191),-70):
        cane_shell(m,0,0,0,31,paper=True)
    for y,r in ((-441,24),(-315,20)):
        for i in range(3):
            lamp_hoop(m,559,y,192.3+2.6*i,r-i,1.3,CANE if i!=1 else OIL)
    # Tie the open side back into the original screen and the guard.
    m.box(WOOD,(386,-641,200),(402,14,12),.8)
    for x in (228,414,580):
        m.box(OIL,(x,-641,178),(13,14,60),.7)
    m.block((385,-641,177),(401,14,58))
    for x in (615,1152):
        m.box(OIL,(x,-551,200),(15,18,104),.75,solid=True)
        m.box(WOOD,(x,-551,252),(24,27,9),1.1)
    m.box(WOOD,(1152,-458,238),(13,206,13),.65,solid=True)
    m.box(WOOD,(1152,-458,174),(13,206,11),.65)
    for j in range(5):
        m.box(WOOD,(1152,-505+j*33,206),(8,7,55),.35)
    m.beam(OIL,(1152,-361,238),(1105,-385,238),13)
    m.beam(OIL,(1152,-361,174),(1105,-385,174),11)


def stock_shade(m):
    """A slatted sunshade over the stock, open to the air on three sides."""
    # Cut the wall-side posts into the existing screen rails. The slats
    # slope into the yard. Their shadow picks out the hoops on the pins.
    for y in (-1254,-1028,-802,-682):
        m.box(WOOD,(213,y,437),(16,15,85),.9,solid=True)
        m.beam(WOOD,(213,y,415),(299,y,480),(10,12))
        m.beam(WOOD,(207,y,489),(417,y,475),(10,12),solid=True)
        for x,z in ((218,489),(292,483),(403,476)):
            m.box(OIL,(x,y,z),(12,14,14),.55)
    for x,z in ((216,498),(315,491),(403,485)):
        m.box(WOOD,(x,-968,z),(12,616,10),.8)
    for j in range(48):
        y = -1277+j*13
        # Stagger two lengths of split bamboo above the three bearers.
        m.beam(CANE if j%4 else WOOD,(211,y,505),(315,y,498),(10,4))
        m.beam(CANE if j%5 else WOOD,(315,y,498),(423+2*(j%3),y,491),(10,4))
    for x,z in ((223,505),(314,499),(396,493)):
        for j in range(8):
            y = -1281+78*j
            m.tube(OIL,[(x,y,z+2),(x,y+78,z+2)],1.65,6)


def screen_return(m):
    """Close the end grain at the stair and tie the rail into the screen."""
    m.box(STONE,(587,-551,99),(18,75,52),1.4,solid=True)
    m.box(WOOD,(586,-551,253),(16,64,260),1,solid=True)
    for z in (128,181,329,378):
        m.box(OIL,(587,-551,z),(18,70,9),.7)
    for y in (-579,-523):
        m.box(WOOD,(593,y,255),(7,11,264),.7)
    # Short, stepped return to the back of the work yard.
    for z in (166,199,238):
        m.box(WOOD,(605,-551,z),(26,12,12),.65)
    for z in (173,200):
        m.box(WOOD,(584,-615,z),(11,65,10),.45)
    m.block((584,-615,176),(11,65,59))
    for z in (242,355):
        m.beam(OIL,(173,-1310,z),(209,-1363,z),14)
    m.beam(WOOD,(170,-1310,454),(207,-1363,454),13)
    for j in range(4):
        m.box(WOOD,(176+8*j,-1318-11*j,331),(11,13,366),.7)
    m.beam(WOOD,(170,-1310,495),(207,-1363,501),15)
    # Blackened bracket ends above each shoulder. The cutout keeps a
    # second, finer shadow under the eave without lowering the clear span.
    for x,sign in ((645,1),(1105,-1)):
        for side in SIDES:
            y = -385+side*13
            m.beam(OIL,(x,y,419),(x+sign*72,y,458),(5,9))
            for j in range(3):
                reach = 24+j*18
                h = 421+j*11
                m.box(CANE,(x+sign*reach,y,(h+463)/2),(6,6,463-h),.5)
        for y in (-397,-373):
            m.tube(CANE,[(x+sign*24,y,452),(x+sign*24,y+(6 if y>-385 else -6),452)],4,8)


def frame_court(m):
    lamp_platform(m)
    lamp_gate(m)
    drying_rails(m)
    frame_bench(m)
    lamp_finishes(m)
    stock_shade(m)
    screen_return(m)


def sill_return(m,levels):
    """Fit stone treads inside the kerb. Keep the road and kit datums."""
    if not levels:
        # A shallow joint with a high bed. The full sweep has to clear
        # the flags, including the leading corner of the door.
        terrace_course(m,-218,265,-242,-82,-.4,1,joint=.55)
        terrace_course(m,-218,-156,-82,-42,-.4,2,joint=.55)
        terrace_course(m,156,265,-82,-42,-.4,3,joint=.55)
        return
    # At 045 the door swings out. Carry the bottom landing beyond
    # the hinge arc and turn the wider wall around the left jamb.
    outward = len(levels)==1
    start = 183 if outward else 82
    if outward:
        terrace_course(m,-156,156,-start,-82,-.4,3,joint=.4)
    run = {1:48,2:42,3:36,4:33}[len(levels)]
    for i,z in enumerate(levels):
        lip = -start-i*run
        toe = lip-run-(22 if i==len(levels)-1 else 0)
        terrace_course(m,-156,156,toe,lip,z,i,depth=112)
    # A dressed pair of wing walls guard the short drop from the road.
    # Their widths differ with the local cut of the street.
    finish = levels[-1]+21
    rear = -start-len(levels)*run
    returns = ((-255,-156),(156,205)) if outward else ((-205,-156),(156,255))
    for a,b in returns:
        mid = (a+b)/2
        m.box(STONE,(mid,(rear-50)/2,finish/2-32),(b-a,-50-rear,finish+50),1.2,solid=True)
        for j in range(3):
            run = (-50-rear)/3
            m.box(PAVE,(mid,rear+(j+.5)*run,finish-3.5),(b-a+1,run,7),.9,solid=True)


def ridge_landing(m):
    """Teahouse Cross South, from the last dining pitches to Ridge Lane.

    In the frame of 038, positive X points downhill. Leave the long cross
    street high on the outside of the turn. Four shallow courses descend
    independently into the shop. The transverse headers continue beneath
    the skew edge of Ridge Lane without raising its running surface.
    """
    terrace_course(m,1043,1264,-502,-19,-9,3,along_x=False)
    terrace_course(m,723,1043,-510,-28,5,4,along_x=False)
    for j,(a,b,z) in enumerate(((570,723,19),(395,570,33),(-395,395,47))):
        terrace_course(m,a,b,-510,-260,z,j,along_x=False,depth=104)
    # Set the outside shoes at kit level. Keep the wall bearers and the
    # fitted threshold separate from the level step below the shopfront.
    for a,b in ((-395,-156),(156,395)):
        m.box(STONE,((a+b)/2,-61,-26),(b-a,42,51),.7,solid=True)
    for j,(a,b,z) in enumerate(((-143,-82,1),(-182,-143,12.5),
                                  (-221,-182,24),(-260,-221,35.5))):
        terrace_course(m,-395,395,a,b,z,j+1)
    # Return to the two existing trading edges. Do not raise their feet.
    terrace_course(m,395,570,-260,-222,33,4)
    terrace_course(m,395,570,-222,-178,23,5)
    terrace_course(m,570,723,-260,-178,19,6)
    terrace_course(m,395,723,-178,-130,12,7)
    terrace_course(m,395,723,-130,36,2,8)
    # Meet each existing stall bed below its dressed edge. Keep the
    # legs and the bench at 026 on their original bearing surfaces.
    terrace_course(m,63,395,-553,-510,35,9,depth=105)
    terrace_course(m,63,395,-592,-553,22.5,10)
    terrace_course(m,395,570,-553,-510,21,11)
    terrace_course(m,570,723,-553,-510,11,12)
    terrace_course(m,395,723,-617,-553,4.5,13)
    dining_returns(m)

    # Keep both ways across the corner open. The receiving course
    # runs underneath the outer kerb of the gently curving high road.
    treads = ((-446,-395,58.5),(-495,-446,70),(-552,-495,81.5),
              (-586,-552,98),(-712,-586,114.5))
    for j,(a,b,z) in enumerate(treads):
        terrace_course(m,a,b,-510,-68,z,j+6,along_x=False,depth=156)
    ridge_cheeks(m,treads)


def dining_returns(m):
    """Return beneath the awning at 017 and across to the seat at 014.

    The dining stands carry their own jointed foundations. At the west
    end of the awning, return the lower stone into the bank. A final
    toe below the masonry leads back to the level of the study yard.
    """
    terrace_course(m,723,770,-553,-505,3,1)
    terrace_course(m,697,771,-696,-553,-8,2,along_x=False)
    terrace_course(m,770,1100,-555,-493,-10.5,3)
    terrace_course(m,770,1063,-590,-555,-20.6,4)
    terrace_course(m,1063,1100,-576,-555,-24,5)
    terrace_course(m,1100,1285,-576,-469,-24,6)
    terrace_course(m,1061,1105,-726,-576,-36.5,7,along_x=False)
    terrace_course(m,1105,1332,-614,-576,-37.5,8)
    terrace_course(m,1285,1332,-576,-467,-37.5,9)
    terrace_course(m,1105,1332,-664,-614,-49,10)
    terrace_course(m,723,1027,-38,48,-3.5,11)
    terrace_course(m,1027,1228,-38,91,-11.5,12)
    terrace_course(m,1228,1312,-49,71,-23.7,13)



def ridge_cheeks(m,treads):
    """Low cut-stone returns and through-tenoned rails around the drop."""
    for y in (-496,-82):
        for j,(a,b,z) in enumerate(treads):
            if j==4:
                a = -610 if y<-400 else -670
            m.box(STONE,((a+b)/2,y,z+5),(b-a,24,12),1.2,solid=True)
            m.box(PAVE,((a+b)/2,y,z+13),(b-a,26,7),1.1)
        # Two different end lengths follow the tangent at the crossing.
        seats = [(-416,75),(-516,98),(-598,131)]
        if y>-400:
            seats.append((-651,131))
        for x,z in seats:
            m.box(PAVE,(x,y,z+7),(21,23,14),1.4,solid=True)
            m.box(WOOD,(x,y,z+47),(13,14,74),.7,solid=True)
            m.box(OIL,(x,y,z+81),(17,19,10),.7)
            m.box(WOOD,(x,y,z+87),(21,21,6),1.2)
        for (x0,z0),(x1,z1) in zip(seats,seats[1:]):
            for dz,t in ((29,8),(78,11)):
                m.beam(WOOD,(x0,y,z0+dz),(x1,y,z1+dz),t,solid=True)
            for j in (1,2,3):
                x = x0+(x1-x0)*j/4
                z = z0+(z1-z0)*j/4
                m.box(WOOD,(x,y,z+53),(5,6,46))
    # Open side of the shop descent. Step back from the road and
    # close the outer end of the stair in the return post.
    for y in (-164,-251):
        m.box(STONE,(-405,y,70.25),(20,25,24),1.45,solid=True)
        m.box(WOOD,(-405,y,116),(13,14,70),.7,solid=True)
        m.box(OIL,(-405,y,150),(19,20,9),1.1)
    for z in (99,144):
        m.box(WOOD,(-405,-165,z),(12,192,10),.75,solid=True)
    for j in range(9):
        m.box(WOOD,(-405,-91-18*j,122),(6,6,45))
    # Two short coping courses stop the high apron being mistaken
    # for another descending aisle beside the western trade stands.
    for x in (-315,-197,-79,39):
        m.box(STONE,(x,-496,58),(118,25,23),1.2,solid=True)
        m.box(PAVE,(x,-496,73),(118,28,10),1.3,solid=True)


def lantern_fork(m):
    """Keep each cheek of the D4 turn level with its own tread."""
    # A low dogleg for the turned frontage at 036. Take the ground up
    # in two courses to the high flag beside the first street lamp.
    terrace_course(m,-576,-330,-435,-318,-25,1,depth=39)
    terrace_course(m,-590,-330,-318,-235,-12,2,depth=52)
    # The line of the lower lane bends out from beneath the flight.
    # Cover the unfinished riser ends on the downhill side.
    for a,b,z in zip(sj.FORK_EDGES,sj.FORK_EDGES[1:],sj.STAIR_LEVELS[10]):
        x = (a+b)/2
        for s in SIDES:
            if s>0 and a>=300:
                continue  # return into the upper shop's apron
            outside = 265 if s<0 else 221
            w = outside-200
            y = s*(200+w/2)
            m.box(STONE,(x,y,(z-63)/2),(b-a,w,z+63),1.4,solid=True)
            m.box(PAVE,(x,y,z+7),(b-a,w+2,14),1.1,solid=True)
    # A tiled screen closes the far side. Its base steps back to the
    # lower, planted landing without crossing the main ascent.
    def plinth(a,b,c,d,top):
        centre = ((a+b)/2,(c+d)/2)
        m.block((*centre,(top-64)/2),(b-a,d-c,top+64))
        m.box(STONE,(*centre,(top-71)/2),(b-a,d-c,top+57),1.5)
        m.box(PAVE,(*centre,top-4),(b-a+2,d-c+2,8),1.2)
    plinth(52,596,-624,-474,73)
    plinth(52,300,-474,-268,82)
    plinth(300,557,-474,-268,102)
    plinth(-330,-110,-366,-268,28)
    plinth(-110,52,-366,-268,53)
    plinth(-438,-243,223,323,22)
    # Street lamps use a solid stone base, a mortised arm and a clear
    # strap seat. Both brackets stay outside the walkable stair.
    for s,x,y,z in ((-1,-389,-232,-12),(1,-462,221,-12)):
        m.box(STONE,(x,y,z+9),(49,47,75),1.8,solid=True)
        m.box(PAVE,(x,y,z+47),(54,51,10),1.2)
        m.box(WOOD,(x,y,z+180),(16,16,270),1.1,solid=True)
        m.box(WOOD,(x,y,z+313),(23,23,11),1)
        m.box(WOOD,(x,y+s*48,z+295),(12,128,13),.9)
        m.beam(WOOD,(x,y,z+239),(x,y+s*56,z+293),9)
        m.box(WOOD,(x,y+s*91,z+286),(12,51,6),.7)


def pilgrim_board(m, x, z, index):
    """A fresh cedar blank, tied to one of the gallery pegs."""
    cord = cell('ContactClamp', 3, 1)
    m.tube(WOOD, [(x,y,z) for y in (3,12,14)], (1.1,1.1,1.6), 8)
    if index==0:
        m.tube(cord, [(x,12,z),(x+1,13,z-6),(x-2,12,z-14),(x-1,11,z-24)], .82, 6)
        return
    first = len(m.verts)
    a = 7.65+.3*(index%3)
    length = 27+index%5
    top = z-8-index%3
    for side in SIDES:
        m.beam(cord, (x,11.5,z), (x+side*3,12,top-4), 1.4)
    def ring(y, inset):
        w = a-inset
        r = 1.3
        return [(x+dx,y,top-dz) for dx,dz in (
            (r-w,length-inset),(-w,length-r-inset),(-w,5+inset),(4-w,inset),
            (w-4,inset),(w,5+inset),(w,length-r-inset),(w-r,length-inset))]
    # Chart the marked and clear portions of the wood stock along the grain.
    col = (2,2,1,2,3,1,2)[index%7]
    wood = cell('ContactClamp', col, 0)
    face = ring(12,.7)
    u = col*.25+.125+.03*((index*3+1)%4-1.5)
    v = .875+.032*(index%5-2)
    scale = (.0035+.00017*(index%4))*(-1 if index%2 else 1)
    uv = [(u+scale*(h-top+length/2),v+scale*(s-x)) for s,_,h in face]
    m.loft([ring(8,0),ring(11.3,0),face], WOOD, top=wood, top_uv=uv)
    m.tube(cord, [(x,11.6,top-4),(x,13.2,top-4)], 1.35, 8)
    angle = math.radians((2.1,-1.6,0,1,-2.2,1.8,-.8)[index%7])
    c,s = math.cos(angle),math.sin(angle)
    for p in m.verts[first:]:
        dx,dz = p.x-x,p.z-z
        p.x,p.z = x+c*dx-s*dz,z+s*dx+c*dz


def pilgrim_screen(m, half, seed, *, end=False, sill=False):
    """A freestanding screen bolted through the veranda to its stone bed."""
    head = 265 if end else 275
    shoe = 17 if end else 23
    depth = 16 if end else 19
    for hand in SIDES:
        x = hand*half
        # The east corner straddles the existing 16 cm arcade sill.
        # Bed the first foot on that stone and shorten its upright.
        lift = 16 if sill and hand<0 else 0
        block = 17 if lift else 18
        m.box(PAVE, (x,0,17+lift-block/2), (shoe,shoe,block), 1.4)
        m.box(WOOD, (x,0,18+lift), (16,16,7), .8)
        m.box(WOOD, (x,0,(head+22+lift)/2), (13,14,head-13-lift), 1.1)
        m.box(WOOD, (x,0,head-19), (19,18,10), 1)
        m.beam(WOOD, (x,0,head-43), (x-hand*37,0,head-6), 7)
        m.block((x,0,(head+lift)/2), (17,depth,head-lift))
    m.box(WOOD, (0,0,head-7), (2*half+19,17,14), 1.3)
    m.box(WOOD, (0,0,head+1), (2*half+28,23,6), .9)
    m.box(WOOD, (0,0,head+6), (2*half+18,17,5), .8)
    for z in (26,74):
        m.box(WOOD, (0,0,z), (2*half,12,10), .85)
    for i in range(-2,3):
        m.box(WOOD, (i*half*.33,0,50), (5,6,42), .6)
    # Turn the small stays behind the stock, retaining a view to the courtyard.
    for hand in SIDES:
        m.beam(WOOD, (hand*(half-3),-3,74), (hand*(half-27),-3,101), 6)
    m.block((0,0,(head+20)/2), (2*half,depth,head-20))
    count = 3 if end else 7 if half>65 else 5
    for row in range(3):
        z = head-28-row*48
        m.box(WOOD, (0,0,z), (2*half,10,8), .8)
        for j in range(count):
            a = (j+2*row+seed)%count
            code = 0 if a==0 and row==1 else 1+(j*3+5*row+seed)%17
            pilgrim_board(m,(j-count//2)*21,z,code)
    m.box(WOOD, (0,0,z-48), (2*half,10,8), .8)


def shrine_galleries(m):
    """Keep the stone plinths behind the offerings and out of the procession."""
    from build_shuangjin_scenes import SHRINE_GALLERIES
    for _,x,side,_,z in SHRINE_GALLERIES:
        y = side*832
        m.box(STONE,(x,y,z-48),(768,542,76),1.4,solid=True)
        # The veranda boards cover the centre. Dress the exposed strip
        # under the lamp line and the return behind the wave wall.
        m.block((x,y,z-5),(768,542,10))
        for j in range(8):
            m.box(PAVE,(x+(j-3.5)*96,side*587,z-5),(96,52,10),1.2)
            m.box(PAVE,(x+(j-3.5)*96,side*858,z-5),(96,490,10),.7)

    # Return to the same dressed beds after the last paver. The displays
    # stand behind the two existing counters, out of the middle passage.
    for _,x,side,_,z in SHRINE_GALLERIES:
        # Match the four-centimetre crown and perpendicular end rails
        # of the MarketArcade_07 deck. Leave the plinth intact.
        m.block((x,side*790,z-1),(727,340,10))
        for hand in SIDES:
            m.block((x+hand*368,side*790,z-1),(9,368,10))
        reach,half = (225,82) if side<0 else (254,61)
        with m.frame((x-reach,side*654,z),0 if side<0 else 180):
            pilgrim_screen(m,half,4+side)
        # A short return faces the arrival rather than the wall opposite.
        # Centre the west shoe on the 18 cm strip between the arcade sill
        # (366 cm from centre) and the plinth edge (384 cm).
        offset,front,corner = (375,621,45) if side<0 else (112,627,39)
        with m.frame((x-offset,side*front,z),90):
            pilgrim_screen(m,corner,10+side,end=True,sill=side>0)


def street(m,layout,h):
    district = m.name.split('_')[2]
    links = [r for r in layout['Links'] if r['ownerId']==district]
    lots = [r for r in layout['Lots'] if r['districtId'].startswith(district+'_')]
    pits = [r['treePitBoundsCm'] for r in layout['Connectives'] if r['treePitBoundsCm']]
    market_beds = {}
    for link in links:
        if link['id'] in sj.SHIPYARD_ROADS or link['id'] in sj.WHARF_ROADS:
            continue
        if link['kind'] in ('street','quay','alley','stair_street'):
            ribbon(m,link,h)
        elif link['kind']=='hub':
            plaza(m,link,h,pits,[lot for lot in lots if lot['kind']=='Modular'
                                 or lot['id']=='LM_MartialHall'],market_beds)
    if district in ('D1','D2'):
        canal_returns(m,h,layout,district)
    terrace_returns(m,h,layout['Lots'],links)
    if district=='D1':
        from regions.shuangjin.d1.slipway import shipyard
        from regions.shuangjin.d1.wharf_lanes import lanes
        shipyard(m,PAVE,STONE,WOOD)
        lanes(m,PAVE,STONE,WOOD)
    if district=='D2':
        from regions.shuangjin.d2.cartway_flags import cartway_beds
        cartway_beds(m, next(r for r in links if r['id']=='LNK_D2_NorthBorderCartway'), STONE)
        from regions.shuangjin.d2.hillside import (
            east_brow, ginger_court, potter_turn, shrine_foot, tea_steps, west_garden,
        )
        shrine_foot(m, terrace_course, cell)
        west_garden(m, terrace_course, cell)
        tea_steps(m, terrace_course, cell)
        potter_turn(m, terrace_course, cell)
        ginger_court(m, terrace_course, cell)
        east_brow(m, terrace_course)
        canopy = next(r for r in layout['Connectives'] if r['id']=='CONN_D2_022')
        with m.frame(canopy['centerCm'],canopy['yawDeg']):
            canal_shelter_bed(m)
    if district=='D3':
        customs_returns(m, layout)
        # Seat CONN_D3_003 (SM_Conn_Paifang_03) south stone pier runner (side=-1)
        # solidly onto a dressed ashlar plinth bed (north pier sits on CustomsAvenue
        # curb strictly outside BLD_D3_005's footprint).
        gate = next(r for r in layout['Connectives'] if r['id']=='CONN_D3_003')
        with m.frame(gate['centerCm'],gate['yawDeg']):
            m.box(STONE,(0,-438.5,-18),(252,248,36),1.2,solid=True)
        # Bridge the unpaved strip between LNK_D3_CustomsAvenue (Y=-16800) and
        # HUB_D3_01 north mouth (Y=-17100), staying strictly between SCN_D3_06 (X<=-4650)
        # and SCN_D3_03 / BLD_D3_007 (X>=-3390) to preserve all existing pitch contacts.
        for idx in range(4):
            x0 = -4600 + idx * 290
            x1 = x0 + 290
            cx = (x0 + x1) / 2
            top = round(grade(h, cx, -16950) + 4.5, 2)
            terrace_course(m, x0, x1, -17104, -16800, top, idx, along_x=True, depth=42)
        # Close the 250 cm unpaved gap between HUB_D3_01 south edge (Y=-19300, Z=488.1)
        # and LM_CustomsHouse north plinth (Y=-19550, Z=480.0), split cleanly around CONN_D3_041.
        terrace_course(m, -5600, -4324, -19340, -19296, 487.5, 10, along_x=True, depth=42)
        terrace_course(m, -4076, -2800, -19340, -19296, 487.5, 14, along_x=True, depth=42)
        terrace_course(m, -5600, -4362, -19549, -19340, 480.0, 11, along_x=True, depth=42)
        terrace_course(m, -4038, -2800, -19549, -19340, 480.0, 12, along_x=True, depth=42)
        terrace_course(m, -4362, -4038, -19487, -19340, 480.0, 13, along_x=True, depth=42)
        # Continuous sub-sill UBX bed closing the 1 cm collision seam before Door_01 (strictly Y >= -19549.5)
        m.block((-4200, -19496, 459.5), (324, 24, 40.0))
        # Dressed stone perimeter drip-aprons along west & east flanks of LM_CustomsHouse
        # (strictly outside lot footprint X in [-5300..-3100] -> zero interior street intrusion!)
        terrace_course(m, -5600, -5305, -21500, -19549, 480.0, 15, along_x=False, depth=42)
        terrace_course(m, -3095, -2800, -21500, -19549, 482.5, 16, along_x=False, depth=42)
    if district=='D4':
        court_stones.pave(m, terrace_course)
        court_stones.rails(m)
        # H16 falls away to the east of the staggered gate. Dress the
        # two low drum feet only. The western pair bear directly in grade.
        gate = next(r for r in layout['Connectives'] if r['id']=='CONN_D4_004')
        with m.frame(gate['centerCm'],gate['yawDeg']):
            # Split the inner plinth at the drum. Its wings stop
            # short of the full 620 cm street on the skew.
            m.box(STONE,(0,-359,-13),(76,72,26),.65,solid=True)
            for side in SIDES:
                m.box(STONE,(side*74.5,-359,-13),(73,58,26),.65,solid=True)
            m.box(STONE,(0,-478,-13),(224,54,26),1,solid=True)
        line = next(r for r in layout['Connectives'] if r['id']=='CONN_D4_036')
        with m.frame(line['centerCm'],line['yawDeg']):
            line_shoes(m,376)
        turn = next(r for r in layout['Connectives'] if r['id']=='CONN_D4_048')
        with m.frame(turn['centerCm'],turn['yawDeg']):
            lantern_fork(m)
            lantern_landing(m)
            frame_court(m)
        corner = next(r for r in lots if r['id']=='BLD_D4_036')
        with m.frame(m.row['sockets']['Sill_BLD_D4_036'],corner['yawDeg']):
            # Turn the bond across the face of the lower gallery.
            terrace_course(m,-133,424,-273,-77,12,0,depth=40)
            # Set a cross-stone between the post bases and the first rise.
            terrace_course(m,133,390,-77,-52,1.75,1,depth=33)
        shop = next(r for r in lots if r['id']=='BLD_D4_038')
        with m.frame(m.row['sockets']['Sill_BLD_D4_038'],shop['yawDeg']):
            ridge_landing(m)
    if district=='D6':
        from regions.shuangjin.d6.crest import seawall
        seawall(m)
        # The lookout turns downhill under the arcade. Seat all four drums
        # and both tally bays on one course, then turn the steps round the
        # downhill corner to meet the diagonal path without a high kerb.
        arcade = next(r for r in layout['Connectives'] if r['id']=='CONN_D6_123')
        with m.frame(arcade['centerCm'],arcade['yawDeg']):
            terrace_course(m,-400,400,-260,260,0,0,depth=125)
            for i in range(1,7):
                east, edge = 400+36*i, 260+36*i
                terrace_course(m,east-36,east,-edge,edge,-15*i,i,along_x=False,depth=125)
                for side in (-1,1):
                    y = side*(edge-18)
                    terrace_course(m,-400,east-36,y-18,y+18,-15*i,i,depth=125)
        gate = next(r for r in layout['Connectives'] if r['id']=='CONN_D6_006')
        with m.frame(gate['centerCm'],gate['yawDeg']):
            shrine_galleries(m)
    if district=='D5':
        from regions.shuangjin.d5.orchard_walk import landings
        landings(m, layout, terrace_course)
        # The loom court meets the side of the house at a two-degree
        # angle. Align both legs of the kerb to the house, right up to
        # the last stone shoe under the scholar pavilion.
        corner = next(lot for lot in lots if lot['id']=='BLD_D5_055')
        with m.frame(corner['centerCm'], corner['yawDeg']):
            terrace_course(m, 460.05, 584, -503, -406, -.45, 0, depth=48, joint=.75)
            terrace_course(m, 460.05, 580, -406, -381, -.45, 1, depth=48, joint=.75)
            terrace_course(m, 262, 460.05, -503, -440.05, -.45, 2, depth=48, joint=.75)
        gate = next(r for r in layout['Connectives'] if r['id']=='CONN_D5_011')
        with m.frame(gate['centerCm'],gate['yawDeg']):
            tailor_steps(m)
        line = next(r for r in layout['Connectives'] if r['id']=='CONN_D5_031')
        with m.frame(line['centerCm'],line['yawDeg']):
            line_shoes(m,266)
    for lot in lots:
        if lot['kind']!='OpenAir':
            front_steps(m,lot,h)
        else:
            if district != 'D2':
                # Keep the slip open at water level; sockets are seated on
                # underwater caissons, not an inland open-air apron.
                # D2 OA_D2_01/02 carry integrated canal-bed pilings inside SM_Port_BoatShed_01/02 (DEC-136).
                x,y,z = lot['centerCm']
                for side in SIDES:
                    for u in np.linspace(-268,268,int(lot['design'][-2:])+2):
                        a,b,_ = sj.transform_cm((u,193*side,0),(x,y,z),lot['yawDeg'])
                        m.box(STONE,(a,b,z-110),(55,55,220),1.7,solid=True)
    bollards(m,m.row['boundsCm'][2])
    street_limits(m,sj.turning_links(links),sj.turning_lots(lots))
    for link in links:
        if link['kind'] not in ('bridge','landing','stair'):
            continue
        if link['kind'] == 'stair' and link.get('design') == 'None':
            water_stair_flight(m, link)
            continue
        a,b = link['pointsCm']
        for (x,y,z),other in ([(a,b),(b,a)] if link['kind']=='bridge' else [(a,b)]):
            dx,dy = (int(np.sign(v-u)) if abs(v-u)>200 else 0 for u,v in zip((x,y),other))
            width = link['widthCm']
            m.box(PAVE,(x-dx*110,y-dy*110,z-46),(220,width,92) if dx else (width,220,92),1,solid=True)


def build_world(m,layout,h):
    if m.row['category']=='BoatShed':
        sites = [r for r in layout['Lots'] if r['design']==m.name]
        if not sites or any(r['kind']!='OpenAir' or r['districtId'][:2] not in ('D1','D2')
                            or not -10<=r['centerCm'][2]<=35 for r in sites):
            raise ValueError(f'{m.name}: not at D1/D2 water datum')
    if m.row['artId']=='ART-020':
        if m.name == 'SM_Street_D1_Connections':
            # Only the new frames reach the deep bed. Keep the existing
            # walls, bollards, street guards and trim at their issued toe.
            from regions.shuangjin.d1 import loading_stages
            row = m.row
            m.row = dict(row, boundsCm=[*row['boundsCm'][:2], -210, *row['boundsCm'][3:]])
            street(m,layout,h)
            m.row = row
            loading_stages.platforms(m, WOOD, STONE, SILL, PAVE,
                                     cell('ContactClamp',0,3), cell('ContactClamp',3,1))
        elif m.name == 'SM_Street_D3_Connections':
            # Keep the original paving, guards and slope overlay clipped to
            # the street envelope. Only the new retaining bench extends it.
            row = m.row
            m.row = dict(row, boundsCm=[*row['boundsCm'][:3], 14380, row['boundsCm'][4], 880])
            street(m,layout,h)
            m.row = row
            customs_bank(m)
        else:
            street(m,layout,h)
    elif m.row['artId']=='ART-021':
        water(m,h)
    else:
        port(m)


def preview_material(mat):
    slot = mat.name.removeprefix('MI_').split('_Clamp')[0].removesuffix('_Wrap')
    shader = mat.node_tree.nodes['Principled BSDF']
    if shader.inputs['Base Color'].is_linked:
        return
    if slot=='WaterWrap':
        shader.inputs['Base Color'].default_value = (.035,.16,.128,1)
        shader.inputs['Roughness'].default_value = .21
        return
    textures = {WOOD:'Waterfront/T_Waterfront_WharfTimber',STONE:'Waterfront/T_Waterfront_CanalMasonry',
                TILE:'Architecture/T_Arch_RoofClayTile',PAVE:'Architecture/T_Arch_StoneAshlar',
                'VesselsCanvasClamp':'Props/T_Props_VesselsCanvas','JoineryClamp':'Detail/T_SJ_Joinery',
                'ContactClamp':'Detail/T_SJ_Contact','TradeClamp':'Detail/T_SJ_Trade',
                'TimberWrap':'Architecture/T_Arch_TimberWeathered','SoilWrap':'Ground/T_ShuangjinGround_WharfDirt'}
    for name in ('ConnectiveStone','CurvedFlagstone','WeatheredPlaster','BazaarCloth'):
        textures[name+'Clamp'] = 'Connectives/T_SJ_'+name
    if slot in textures:
        key = textures[slot]+'_D.png'
        # Partial-LFS workers can smudge just the new Designer albedos to
        # Saved/Previews/ARCH-007/Source without changing the source tree.
        paths = (ROOT/'ArtSource/Concepts_2D/Shuangjin'/key, SHEETS/'Source'/Path(key).name,
                 ROOT/'Staging/Textures/Shuangjin'/key)
        path = next((p for p in paths if p.is_file() and p.stat().st_size>256),None)
        if not path:
            raise FileNotFoundError(key)
    else:
        slot = slot.replace('Foliage_Willow','Leaf_Willow')
        path = ROOT/'Staging/Textures/Foliage'/f'T_{slot}_D.png'
    tex = mat.node_tree.nodes.new('ShaderNodeTexImage')
    tex.image = bpy.data.images.load(str(path),check_existing=True)
    mat.node_tree.links.new(tex.outputs['Color'],shader.inputs['Base Color'])
    if slot.startswith('Leaf_'):
        mat.node_tree.links.new(tex.outputs['Alpha'],shader.inputs['Alpha'])


def sheet_camera(scene,camera,views,radius):
    """Six physical camera rays in a single 1024² CPU Cycles/OIDN pass.

    Avoid six BVH/texture uploads per asset. The last cell is orthographic;
    compose uses the coverage of that exact pass for the silhouette.
    """
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = 'RGBA'
    camera.rotation_euler = (math.pi,0,0)
    lens = camera.data
    lens.type = 'CUSTOM'
    text = bpy.data.texts.new('SJ022_sheet.osl')
    text.write('''shader camera(output point position=0.0, output vector direction=0.0,
                                output color throughput=1.0) {
        vector st = camera_shader_raster_position()*vector(2,3,0);
        float s = (fmod(st.x,1.0)-0.5)*1.5;
        float t = fmod(st.y,1.0)-0.5;
        int tile = int(floor(st.x))+2*(2-int(floor(st.y)));
    ''')
    def vec(p):
        return f'vector({p.x:.8f},{-p.y:.8f},{p.z:.8f})'
    for i,label in enumerate(VIEWS):
        pos,target = map(Vector,views[label])
        forward = (target-pos).normalized()
        rot = forward.to_track_quat('-Z','Y')
        right,up = rot @ Vector((1,0,0)),rot @ Vector((0,1,0))
        text.write(f'''if (tile == {i}) {{
            position = point({vec(pos)});
            direction = {vec(forward)};
            vector plane = s*{vec(right)} + t*{vec(up)};
        ''')
        if label=='silhouette':
            text.write(f'position += {2.12*radius:.6f} * plane;')
        else:
            text.write('direction = normalize(direction + 1.18 * plane);')
        text.write('}\n')
    text.write('}\n')
    lens.custom_shader = text
    with bpy.context.temp_override(camera=lens,object=camera):
        if bpy.ops.object.camera_custom_update()!={'FINISHED'} or not lens.custom_bytecode:
            raise RuntimeError('Cannot compile Cycles sheet camera')


def render(obj, family, samples, asset=None):
    scene = bpy.context.scene
    fbx.configure_cycles_oidn(scene,samples=samples,res_x=1024,res_y=1024,prefer_gpu=False)
    scene.cycles.denoising_use_gpu = False
    scene.cycles.max_bounces = 2
    scene.render.use_persistent_data = True
    scene.render.image_settings.compression = 5
    for mat in obj.data.materials:
        preview_material(mat)
    if not scene.camera:
        scene.world = bpy.data.worlds.new('Overcast')
        scene.world.use_nodes = True
        scene.world.node_tree.nodes['Background'].inputs['Color'].default_value = (.63,.72,.85,1)
        key = bpy.data.objects.new('Key',bpy.data.lights.new('Key','SUN'))
        key.data.energy,key.data.angle = 3.8,.15
        scene.collection.objects.link(key)
        key.rotation_euler = (.74,-.32,.9)
        lens = bpy.data.cameras.new('StreetCam')
        lens.clip_end,lens.clip_start,lens.angle = 4000000,1,math.radians(65)
        camera = bpy.data.objects.new('StreetCam',lens)
        scene.collection.objects.link(camera)
        scene.camera = camera
    camera = scene.camera
    lens = camera.data
    bpy.context.view_layer.update()
    corners = list(map(Vector,obj.bound_box))
    center = sum(corners,Vector())/8
    radius = max((v-center).length for v in corners)
    views = {'eye':((center.x+.22*radius,center.y-max(2.08*radius,160),175),center),
             'quarter':(center+Vector((1.25,-1.75,1.07))*radius,center),
             'back':(center+Vector((-1.28,1.84,-.69))*radius,center),
             'roof':(center+Vector((-.38,-.63,2.01))*radius,center),
             'silhouette':(center+Vector((0,-3,.18))*radius,center)}
    if asset:
        views['eye'] = asset.eye
        views['inside'] = asset.inside or asset.eye
        if family in ('Water','Streets'):
            views['silhouette'] = (center+Vector((0,0,3))*radius,center)
    else:
        del views['back']
        views['three-quarter'] = views.pop('quarter')
        views['rooftop'] = views.pop('roof')
    directory = SHEETS if asset else PREVIEWS
    directory.mkdir(parents=True,exist_ok=True)
    if asset:
        sheet_camera(scene,camera,views,radius)
        scene.render.filepath = str(directory/f'{obj.name}_cycles.png')
        bpy.ops.render.render(write_still=True)
        return
    for label in ('eye','three-quarter','rooftop','silhouette'):
        pos,focus = map(Vector,views[label])
        if label=='silhouette':
            lens.type,lens.ortho_scale = 'ORTHO',radius*2.12
            for mat in obj.data.materials:
                tree = mat.node_tree
                shader = tree.nodes['Principled BSDF']
                color = shader.inputs['Base Color']
                if color.links:
                    tree.links.remove(color.links[0])
                color.default_value = (.002,.002,.002,1)
                shader.inputs['Specular IOR Level'].default_value = 0
        camera.location = pos
        camera.rotation_euler = (focus-pos).to_track_quat('-Z','Y').to_euler()
        scene.render.filepath = str(directory/f'{obj.name}_{label}.png')
        bpy.ops.render.render(write_still=True)


def district_recipes(layout, heights, districts):
    """Fit work beds independently of unrelated Wave 2 scene dressing.

    Reserve every physical obstacle citywide. Use the scene compiler's pitch
    order and immediate bazaar stock reservations before fitting other stock.
    """
    import build_shuangjin_scenes as scenes
    import regions.shuangjin as hooks
    catalog = sj.load_catalog()
    lots, links, connections = ({r['id']: r for r in layout[group]}
                                for group in ('Lots', 'Links', 'Connectives'))
    specs = hooks.collect_stall_and_scene_specs(layout, heights)
    # The published 032 pitch intersects 037's entrance reservation.
    # Seat the freight bed beyond the door sweep, keeping the same aisle.
    if 3 in districts:
        cargo = specs['scenes']['SCN_D3_32']
        if tuple(cargo['pitch']) == (-6580, -21400, 90):
            specs['scenes']['SCN_D3_32'] = dict(cargo, pitch=(-6460, -21400, 90))
    context = catalog, lots, links, connections, layout['DistrictById'], heights, specs
    space = scenes.reservations(layout, catalog)
    half = catalog['SM_Conn_OverheadSpan_02']['spanCm'][1]/2 - 14
    for key, _, x, _ in scenes.BAZAAR_SHADES:
        y = connections[key]['centerCm'][1]
        for sign in SIDES:
            space.add(scenes.box((x, y+sign*half), 48, 46, 0))
    overrides = specs.get('ground_bearings') or {}
    stock_keys = {key+'_Stock' for group in ('stalls', 'scenes') for key in specs[group]}

    def stock(rows):
        scenes.back_stock(rows, links, space, catalog, heights, specs, overrides, stock_keys)

    recipes = []
    from shuangjin_street_levels import COURSES
    last_d5_bed = max(key for key in (*scenes.WORK_BEDS,*COURSES) if key.startswith('SCN_D5_'))
    for group in ('Stalls', 'Scenes'):
        for seed in layout[group]:
            if layout['DistrictById'][seed['id']] not in districts:
                continue
            # D5 has no stock courses. Its last street bed is SCN_D5_15,
            # so later garden scenes cannot affect any fitted D5 stone.
            if seed['id'].startswith('SCN_D5_') and seed['id'] > last_d5_bed:
                continue
            row = scenes.resolve(seed, context, space)
            recipes.append(row)
            if row['id'] in scenes.BAZAAR_PITCHES:
                stock([row])
    stock([r for r in recipes if r['id'] not in scenes.BAZAAR_PITCHES])
    return recipes


def run(builder,folders):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--only',nargs='+')
    parser.add_argument('--with-water',action='store_true',help='Water is included by default')
    parser.add_argument('--render',action='store_true')
    parser.add_argument('--preview-only',action='store_true',help='reuse the CPU scene without writing FBX')
    parser.add_argument('--samples',type=int,default=2)
    args = parser.parse_args([s for s in fbx.parse_script_args() if s not in ('-NoProfile','-NonInteractive')])
    layout = sj.load_layout()
    catalog = {k:r for k,r in sj.load_catalog().items() if Path(r['mesh']).parent.name in folders}
    if args.only and not set(args.only)<=catalog.keys():
        raise ValueError('Unknown or unowned model')
    heights = terrain() if 'Streets' in folders else None
    count = 0
    beds = None
    for name,row in catalog.items():
        if args.only and name not in args.only:
            continue
        if not args.preview_only or count==0:
            fbx.reset_scene_cm()
        asset = PortMesh(row)
        builder(asset,layout,heights)
        if row['artId']=='ART-020':
            # Compile once per export from the same sources as the scene
            # placements. No dependency on stale, previously exported pages.
            if beds is None:
                from build_shuangjin_scenes import plans, WORK_BEDS
                districts = {int(n.split('_')[2][1:]) for n in (args.only or catalog)
                             if n.startswith('SM_Street_D')}
                recipes = (district_recipes(layout, heights, districts) if args.only
                           else plans(layout, heights))
                beds = [(r,WORK_BEDS[r['id']][1]) for r in recipes if r['id'] in WORK_BEDS]
                if len(beds) != sum(int(key[5]) in districts for key in WORK_BEDS):
                    raise ValueError('Unresolved work bed')
                beds.extend((r,'stone',a,rect) for r,a,rect in work_sections(recipes,sj.load_catalog(),districts))
            for recipe,*surface in beds:
                if name==f"SM_Street_D{recipe['district']}_Connections":
                    work_bed(asset,recipe,*surface)
            if name=='SM_Street_D1_Connections':
                freight_pier_apron(asset,layout)
        obj = asset.create(preview=args.preview_only)
        budget = {'ART-020':280000,'ART-021':320000,'ART-023':95000,
                  'ART-027':68000,'ART-033':110000}[row['artId']]
        if len(obj.data.loop_triangles)>budget:
            raise ValueError(f'{name}: {len(obj.data.loop_triangles)} triangles exceeds {budget}')
        if not args.preview_only:
            fbx.export_shuangjin_fbx(row)
        print(f'[SJ022] {name}: {len(obj.data.loop_triangles)} triangles, {len(asset.hulls)} hulls',flush=True)
        count += 1
        if args.render or args.preview_only:
            render(obj,Path(row['mesh']).parent.name,args.samples,asset)
        if args.preview_only:
            bpy.data.meshes.remove(obj.data,do_unlink=True)
    if not args.only:
        actual = {p.stem for folder in folders for p in (ROOT/'Staging/Meshes/Shuangjin'/folder).glob('*.fbx')}
        if actual!=catalog.keys():
            raise ValueError(f'Unexpected inventory: {actual^catalog.keys()}')
    action = 'previewed' if args.preview_only else 'exported'
    print(f'SJ022: {count} models {action}',flush=True)


if __name__=='__main__':
    run(build_world, WORLD)
