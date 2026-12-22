"""ART-024 • Working leaf sets. Blender CLI as for build_shuangjin_kits.py.

After all 82 exports run with project Python --audit for physical sill checks.
The FBX contract is one node per leaf. LOD1/2 are generated on import; the
frame, rails and hardware are all included in the same 12 cm swept envelope.
"""
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_shuangjin_kits import DRY, PI, ROOT, WOOD, corners, door_mount, door_packers, run, sj

# Designer HardwareTrim, expressed in top-origin image space.
BRONZE = ('HardwareClamp', .759, .76, .861, .987)
IRON = ('HardwareClamp', .89, .76, .985, .987)
HINGE = ('HardwareClamp', .26, .012, .489, .987)
PULL = ('HardwareClamp', .012, .012, .24, .987)
RED = ('HardwareClamp', .514, .014, .545, .986)


def grip(m, x, z):
    """Recessed bronze cup. Raised rim and screws finish flush with the stile."""
    for sign in (-1,1):
        m.box(BRONZE, x+sign*4, -5.35, z-15, 1.7, 1.1, 30)
        m.box(BRONZE, x, -5.35, z+sign*13-2, 6.3, 1.1, 4)
        m.turned(IRON, x, -5.9, z+sign*13, [(.55,0),(.49,.1)], 12, True)
    m.box(IRON, x,-4.99,z-11,6.35,.18,22)
    # Thumb ridges across the bottom of the cup, recessed below the frame.
    for j in (-2,-1,0,1,2):
        m.box(BRONZE,x,-5.14,z+j*2-.3,4.9,.2,.6)
    for i in range(7):
        a, b = PI*i/7, PI*(i+1)/7
        for sign in (-1,1):
            def arc(t):
                return x+3.2*math.cos(t), -5.5, z+sign*(8+3.2*math.sin(t))
            m.beam(BRONZE, arc(a), arc(b), .8, .6)


def ring(m, x, z, radius):
    """Forged oval pull, standing only two cm proud of its backing plate."""
    m.box(BRONZE, x,-3.72,z-22,13,1,50,finishes={2:PULL})
    m.turned(BRONZE, x,-4.14,z+radius, [(2.7,0),(2.5,1.15),(1.6,1.85)], 16, True)
    # Peened fasteners and scalloped ends on the escutcheon. Keep even the
    # high bead inside the shared six-centimetre sweep on both leaf faces.
    for sign in (-1,1):
        v = z+3+sign*24
        m.turned(BRONZE,x,-3.3,v,[(6,0),(6,1),(5,1.4)],12,True)
        m.turned(IRON,x,-4.7,v,[(1.5,0),(1.4,.5),(.7,1)],10,True)
    def point(i):
        t = 2*PI*i/24
        return x+radius*.8*math.cos(t), -5.16, z+radius*math.sin(t)
    for i in range(24):
        m.beam(BRONZE, point(i), point(i+1), 1.55, 1.55)


def field(m, w, h, mat, variant):
    latch = 1 if mat == WOOD else -1
    sliding = variant == 'SlidingLattice'
    gate = variant == 'CourtyardGate'
    thickness = 5.95 if sliding else 4
    for sign in (-1,1):
        x = sign*(w/2-7)
        if sliding:
            # Mill the pocket through the outer skin, not a plate hidden by timber.
            for bottom, span in ((0,103),(133,h-133)):
                m.box(mat,x,-thickness/2,bottom,14,thickness,span)
            m.box(mat,x,-2.45,103,14,4.9,30)
            for cheek in (-1,1):
                m.box(mat,x+cheek*5.925,-5.42,103,2.15,1.05,30)
        else:
            m.box(mat,x,-thickness/2,0,14,thickness,h)
        m.box(mat,x-sign*6,-thickness+.24,10,1.1,.56,h-20)
    rails = (0,66,h-16) if sliding else (0,h*.24,h*.71,h-16)
    for z in rails:
        m.box(mat,0,-1.91,z,w-28,3.82,16)
        m.box(RED if gate else mat,0,-4.25,z+3,w-26,1,10)
    # Rebated field and mitred inner bead, mirrored on the dry face. The
    # raised arris stays inside the hardware envelope even on the slider.
    bottom, top = 17, rails[1]-1
    for inset,depth in ((0,4.1),(3,4.65)):
        width = w-30-inset*2
        for hand in (-1,1):
            m.box(mat,hand*(width/2-1),-depth,bottom+inset,2,1.3,top-bottom-2*inset)
        for z in (bottom+inset,top-inset-2):
            m.box(mat,0,-depth,z,width-4,1.3,2)
    m.box(mat,0,-3.65,bottom+6,w-42,1.1,top-bottom-12)
    if sliding:
        # Square key transom, not an alpha card over a solid wall.
        n = 14
        for i in range(1,n):
            m.box(mat,(w-28)*(i/n-.5),-1.55,82,3.3,3.1,h-98)
        for z in (90,100,169,179,h-39,h-29):
            m.box(mat,0,-1.75,z,w-28,3.5,3.2)
        grip(m, w/2-7, 118)
        grip(m, 7-w/2, 118)
        return
    ring(m, latch*(w/2-24), h*.43, 7 if gate else 5.5)
    for z in (42,h-45):
        u = -latch*(w/2-7)
        m.box(IRON,u,-4.4,z-17,11,.8,34,finishes={2:HINGE})
        for offset in (-12,12):
            m.turned(BRONZE,u,-4.8,z+offset,[(1.65,0),(1.26,.75),(.64,1)],12,True)
    if gate or variant == 'DoubleHinged':
        for z in rails:
            for i in range(5):
                u = (i-2)*(w-46)/4
                m.turned(IRON, u,-4.67,z+8,[(2.6,0),(2.45,.55),(1.66,1.04),(.5,1.33)],12,True)


def storefront(m):
    """5B: paired reed drops over an open walk and a left-hand serving hatch.

    Dry timber is on the shop face. Joinery stock is reserved for the bronze
    collars, pintles and lash plates, not repeated across the bamboo.
    """
    width, depth, height = m.row['spanCm']
    half = width/2
    folded = m.row['category']=='FoldedShutter'
    for hand in (-1,1):
        x = hand*(half-17)
        m.turned(WOOD,x,0,0,[(17,0),(17,8),(14,14),(12,22),(11,306)])
        for z in (18,283):
            m.turned('stock',x,0,z,[(12,0),(13,2),(13,6),(12,8)])
        m.hull(x,0,0,30,30,308)
        m.box(WOOD,x,0,298,29,56,20)
        m.box('cloud',x,-29,299,27,3,16)
        if folded:
            # Two concertina pairs stacked into each jamb, with visible rails.
            for i in range(4):
                with m.at(hand*(half-34-i*8),(-1)**i*2,0,(-1)**i*.075):
                    m.box(DRY,0,0,0,5,57,293,hit=True)
                    for y in (-26,26):
                        m.box(WOOD,0,y,0,7,6,293)
                        for z in (38,236):
                            m.turned('stock',0,y,z,[(3.5,0),(3.5,13)],10)
                    for z in (5,85,208,278):
                        m.box(WOOD,0,0,z,7,50,9)
        else:
            m.beam(WOOD,(x,0,255),(x-hand*50,0,311),18,15,hit=True)
    m.box(WOOD,0,0,311,width,depth,22,hit=True)
    m.box(DRY,0,0,333,width,57,7,hit=True)
    m.box('key',0,-34,316,width-16,3,11)
    for left,right in ((-half+27,-123),(-120,half-27)):
        cx = (left+right)/2
        length = right-left
        for i in range(11):
            m.box(DRY,cx,-27,294+i*1.55,length,3,1.4)
        with m.at(cx-length/2,-26,291,PI/2):
            m.turned(DRY,0,0,0,[(9,0),(9,length)],16,True)
        for i in range(1,1+math.ceil(length/36)):
            x = left+length*i/(math.ceil(length/36)+1)
            with m.at(x,-26,291,PI/2):
                m.turned(WOOD,0,0,0,[(9.6,-1),(9.6,1)],12,True)
            m.box(WOOD,x,-29,298,1.5,3,14)
        m.hull(cx,-26,281,length,20,30)
    m.box(WOOD,-129,0,0,14,22,311,hit=True)
    if not folded:
        m.box(DRY,-half/2-54,0,0,half-142,19,93,hit=True)
        m.box(WOOD,-half/2-54,0,93,half-134,49,7,hit=True)
        m.box('butterfly',-half/2-54,-10,68,23,3,12)


def leaf(m, layout):
    if m.stem.startswith('SM_Storefront_'):
        storefront(m)
        return
    w, depth, h = m.row['spanCm']
    x = m.row['boundsCm'][0]+w/2
    variant = m.row['category']
    sliding = variant == 'SlidingLattice'
    count = {'DoubleHinged':5,'SingleHinged':7,'CourtyardGate':8,'SlidingLattice':6}[variant]
    with m.at(x):
        # Tongued infill with narrow, backed V shadow joints.
        panel_top = 68 if sliding else h-12
        pitch = (w-28)/count
        m.box(DRY,0,0,12,w-28,3,panel_top-12)
        for i in range(count):
            u = pitch*(i+.5-count/2)
            m.box(WOOD,u,0,12,pitch-.3,6.6,panel_top-12,finishes={4:DRY})
        field(m,w,h,WOOD,variant)
        with m.at(angle=PI):
            field(m,w,h,DRY,variant)
        m.hull(0,0,0,w,depth,h)


def envelope(ext):
    """Conservative per-triangle + per-box bounds from the serialized geometry."""
    import numpy as np
    tris = np.asarray(ext.render_verts_m)[np.asarray(ext.render_polys)]*100
    boxes = np.array([pts for pts, _ in ext.collision_hulls.values()])*100
    return np.vstack((tris.min(axis=1), boxes.min(axis=1))), np.vstack((tris.max(axis=1), boxes.max(axis=1)))


def mounted_stops(lot, door, layout, limits):
    """Check the assembly transform before reusing any local sweep result."""
    center, yaw = door_mount(door, limits)
    rule = limits[door['variant']]
    offset = 0 if rule['slideDistanceCm'] else -rule['clearWidthCm']/2
    local = sj.local_cm(center, door['locationCm'], door['yawDeg'])
    if yaw != door['yawDeg'] or math.dist(local, (offset, 0, 0)) > .01:
        raise ValueError(f"{door['doorId']}: misplaced leaf pivot")
    stops = []
    for point, (w, d, h), _ in door_packers(lot, door, layout['Lots'], layout['Doors'], limits):
        x, y, z = sj.local_cm(point, door['locationCm'], yaw)
        stops.append((x, y, z-h/2, w, d, h))
    if bool(stops) != (lot['kind'] == 'Modular' and door['from'].startswith('PUB_')):
        raise ValueError(f"{door['doorId']}: incorrect return assembly")
    return tuple(stops)


def sweep(door, rule, shell, leaf_bounds, stops):
    """SAT of actual door UBX vs solid bounds. Pad by max arc between samples.

    Motion is planar. Each angular midpoint covers its complete subinterval by
    inflating along both local axes; a slider sweeps a single exact rectangle.
    """
    import numpy as np
    lo, hi = shell
    if stops:
        boxes = np.array([corners(*dims) for dims in stops])
        lo = np.vstack((lo,boxes.min(axis=1)))
        hi = np.vstack((hi,boxes.max(axis=1)))
    width, height = rule['clearWidthCm'], rule['clearHeightCm']
    sign = door['hingeSign']
    travel = rule['slideDistanceCm']
    low, high = leaf_bounds
    blade, depth = high[:2]-low[:2]
    pivot_x = -blade/2 if travel else 0
    if not np.allclose([low[0], low[2], high[2], high[1]+low[1]], [pivot_x,0,height,0], atol=.001, rtol=0):
        raise ValueError('Bad leaf registration')
    if not np.isclose(width, blade*(2 if door['variant'] in ('DoubleHinged','CourtyardGate') else 1)):
        raise ValueError('Width mismatch')
    # Broad phase covers either swing sign and both leaves, including the far corner.
    radius = math.hypot(blade, depth/2)
    reach = (width/2+travel, depth/2) if travel else (width/2+radius, radius)
    mask = (lo[:,2]<height-.001)&(hi[:,2]>.001)
    mask &= (lo[:,:2] < reach).all(axis=1) & (-hi[:,:2] < reach).all(axis=1)
    centers = (lo[mask,:2]+hi[mask,:2])/2
    extents = (hi[mask,:2]-lo[mask,:2])/2
    if travel:
        assert_clear(centers, extents, (sign*travel/2,0), ((blade+travel)/2,depth/2), 0)
        opening = (sign*(travel-blade)/2, 0)
        clear = travel
    else:
        arc = math.radians(rule['openAngleDeg'])
        steps = 360
        pad = radius*arc/(2*steps)
        for i in range(steps):
            a = sign*arc*(i+.5)/steps
            x, y = (blade*math.cos(a)-width)/2, blade*math.sin(a)/2
            size = (blade/2+pad,depth/2+pad)
            assert_clear(centers,extents,(x,y),size,a)
            if blade < width:
                assert_clear(centers,extents,(-x,y),size,-a)
        clear = width-depth/2*abs(math.sin(arc))*(2 if blade < width else 1)
        opening = ((width-clear)/2 if blade == width else 0,0)
    walking = (lo[:,2]<250-.001)&(hi[:,2]>.001)
    assert_clear((lo[walking,:2]+hi[walking,:2])/2,(hi[walking,:2]-lo[walking,:2])/2,opening,(80,120),0)
    if clear < 160 or height < 250:
        raise ValueError('Opening below minimum')
    return clear


def assert_clear(centers, extents, origin, half, angle):
    import numpy as np
    delta = centers-origin
    c, s = math.cos(angle), math.sin(angle)
    axes = np.array([[c,-s],[s,c]])
    possible = (abs(delta) < extents+abs(axes)@half-.001).all(axis=1)
    if possible.any():
        inside = abs(delta[possible]@axes) < half+extents[possible]@abs(axes)-.001
        if inside.all(axis=1).any():
            raise ValueError(f'obstructed at {origin}: {centers[possible][inside.all(axis=1)][0]}')


def section_clear(boxes, centers, span, origin, half):
    import numpy as np
    possible = (abs(centers-origin)<span/2+half-.001).all(axis=1)
    for box in boxes[possible]:
        edges = box[[1,3,4]]-box[0]
        basis = edges/np.linalg.norm(edges,axis=1)[:,None]
        cross = np.cross(basis[:,None],np.eye(3)).reshape(-1,3)
        axes = np.vstack((basis,cross[np.linalg.norm(cross,axis=1)>1e-6]))
        reach = abs(axes)@half+np.abs(axes@edges.T).sum(axis=1)/2
        if np.all(abs(axes@(box.mean(axis=0)-origin))<reach-.001):
            return False
    return True


def check_treads(geometry, required=True):
    """Check a 200 × 320 standing section at each exported tread midpoint.

    Run depth, width and rise identify our tread series independently of names.
    Narrow phase uses oriented axes so a pitched stringer's enclosing AABB
    is not mistaken for a low ceiling or a blocking wall across the next step.
    """
    import numpy as np
    boxes = np.array([p for ext in geometry for p, _ in ext.collision_hulls.values()])*100
    span = np.ptp(boxes,axis=1)
    run, width = np.sort(span[:,:2],axis=1).T
    max_width = 220.01 if len(geometry) == 1 else 235.01
    min_rise = 16 if len(geometry) == 1 else 15
    treads = (run>=18.99)&(run<=65)&(width>=201.99)&(width<=max_width)&(span[:,2]>min_rise)&(span[:,2]<=19.51)
    centers = boxes.mean(axis=1)
    for index in np.flatnonzero(treads):
        half = np.array([100.,100.,160.])
        half[np.argmin(span[index,:2])] = .01
        origin = centers[index]+[0,0,160+span[index,2]/2]
        # The clear interval may hug either stringer at a return newel. Keep
        # the entire 200 cm section on the actual tread, including outer edges.
        across = np.argmax(span[index,:2])
        margin = width[index]/2-100
        axis = np.eye(3)[across]
        if not any(section_clear(boxes,centers,span,origin+axis*offset,half)
                   for offset in (0,margin,-margin)):
            raise ValueError(f'blocked tread at {centers[index]}')
    if required and not treads.any():
        raise ValueError('No stair series found')
    if len(geometry)==4:
        # The only paired lot: check the court approach, the two sides of
        # the turn into the tower and the exposed landing at local Z=2000.
        # Measure between the projecting stringer noses on the continuous
        # turn deck (Y -147..282), not at the join between its two slabs.
        for origin in ((0,-46,160),(719,-46,620),(719,160,620),(719,181,2160)):
            if not section_clear(boxes,centers,span,np.array(origin),np.array([100,100,160])):
                raise ValueError(f'shrine approach/landing blocked at {origin}')
    return int(treads.sum())


def audit():
    import numpy as np
    sys.path.insert(0, str(ROOT/'tools/art'))
    from lint_art import inspect_fbx_extended
    layout, catalog = sj.load_layout(), sj.load_catalog()
    limits = layout['DoorsIndex']['variants']
    leaves = {}
    for variant in limits:
        data = inspect_fbx_extended(ROOT/catalog[f'SM_Door_{variant}_01']['mesh'])
        (vertices, _), = data.collision_hulls.values()
        box = np.array(vertices)*100
        leaves[variant] = box.min(axis=0), box.max(axis=0)
        lo, hi = envelope(data)
        if np.any(lo < box.min(axis=0)-.001) or np.any(hi > box.max(axis=0)+.001):
            raise ValueError(f'{variant}: hardware outside collision envelope')
    lots = {r['id']:r for r in layout['Lots']}
    cache, widths, treads = {}, [], 0
    groups, frames = {}, {}
    for lot in lots.values():
        if lot['kind'] != 'OpenAir':
            groups.setdefault(lot['design'], [])
        frame = lot['storefrontFrame']
        if frame and frame not in frames:
            frames[frame] = envelope(inspect_fbx_extended(ROOT/catalog[frame]['mesh']))
    for door in layout['Doors']:
        lot = lots[door['buildingId']]
        if door['from'].startswith('PUB_') and lot['apertureKind']=='OpenStorefront':
            raise ValueError(f"Working door on open bay: {door['doorId']}")
        groups[lot['design']].append((lot,door))
    open_count = 0
    for stem, instances in sorted(groups.items()):
        modular = stem.startswith('SM_Kit')
        parts = [stem] if modular else [stem+'_Ext',stem+'_Int']
        if stem.endswith('HarborShrine'):
            parts.extend(['SM_Landmark_SignalTower_Ext','SM_Landmark_SignalTower_Int'])
        geometry = [inspect_fbx_extended(ROOT/catalog[k]['mesh']) for k in parts]
        try:
            treads += check_treads(geometry,not modular or catalog[stem]['typology']!='1StoryWork')
        except ValueError as exc:
            raise ValueError(f'{stem}: {exc}') from exc
        bounds = [np.vstack(p) for p in zip(*(envelope(ext) for ext in geometry))]
        # The street bay is static, but the same lot may have a working
        # UpperDoor_01. Test both sets from the exported local sockets.
        for lot in lots.values():
            if lot['design']!=stem or lot['apertureKind']!='OpenStorefront':
                continue
            sill = geometry[0].sockets_cm['SOCKET_'+stem+'_Storefront']
            frame = frames[lot['storefrontFrame']]
            lo,hi = [np.vstack((a-sill,b)) for a,b in zip(bounds,frame)]
            mask = (lo[:,2]<280-.001)&(hi[:,2]>.001)
            assert_clear((lo[mask,:2]+hi[mask,:2])/2,(hi[mask,:2]-lo[mask,:2])/2,(0,0),(120,100),0)
            open_count += 1
        for lot, door in instances:
            key = door['doorId'].removeprefix(lot['id']+'_')
            sockets = [v for part,ext in zip(parts,geometry) for k,v in ext.sockets_cm.items()
                       if k==f'SOCKET_{part}_{key}']
            if len(sockets)!=1 or door['yawDeg']!=lot['yawDeg']:
                raise ValueError(door['doorId'])
            # The v3 pages round world locations to centimetres. Keep this
            # residual in SAT: a valid socket match is not a snapped actor.
            p = sj.local_cm(door['locationCm'],lot['centerCm'],lot['yawDeg'])
            if math.dist(p,sockets[0])>1:
                raise ValueError(f"{door['doorId']}: displaced mount")
            variant = door['variant']
            stops = mounted_stops(lot, door, layout, limits)
            identity = stem, tuple(p), variant, door['hingeSign'], stops
            if identity not in cache:
                try:
                    cache[identity] = sweep(door,limits[variant],tuple(b-p for b in bounds),leaves[variant],stops)
                except ValueError as exc:
                    raise ValueError(f'{identity}: {exc}') from exc
            widths.append(cache[identity])
    if len(widths)!=layout['DoorsIndex']['doorCount']:
        raise ValueError('Missing apertures')
    if open_count!=layout['BuildingsIndex']['openStorefrontCount'] or len(frames)!=2:
        raise ValueError('Missing storefronts')
    print(f'Open storefronts: {open_count} PASS at 240 x 280 cm (no sweep)')
    print(f'Tread sections: {treads} PASS at 200 x 320 cm')
    print(f'Portal sweep: {len(widths)}/{len(widths)} PASS, {len(cache)} unique mounts, '
          f'minimum {min(widths):.2f} x {min(v["clearHeightCm"] for v in limits.values()):g} cm')


if __name__ == '__main__':
    if sys.argv[1:] == ['--audit']:
        audit()
    else:
        run('Doors', leaf)
