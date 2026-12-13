"""ARCH-012. Resolve the frozen outdoor beats into support-ordered SJ021 recipes.

Positions in each recipe are scene-local, not parent-local. All viewing and
link anchors are world centimetres. Stage from the catalog only; do not open
interior, kit, vessel or other concurrent Group 3 exports.
"""
import argparse
from collections import Counter
from math import ceil
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shuangjin_common as sj

OUTPUT = sj.ROOT / 'Staging/City/Scenes/Scenes.json'
TRADE = dict(S='Stall', G='Goods', F='Freight', N='Fishing', A='Amenity', D='Domestic',
             P='Garden', R='Ritual', B='Sign')
TRACE = dict(C='Ceramic', O='Document', M='Meal', T='Textile', I='Personal', H='Medicine')
# One line per consecutive frozen scene ID. Space separates independent stations;
# a colon starts a set of supported objects. Left-to-right is readable from the
# work side. The first entry is the focus; / puts a floor piece across the end.
# These are compositions, not a second inventory or a cycle of random props.
WORK = (
    # Twin-Ford: open tea shipment, twisted line, baskets, spar and sail work.
    (
        'CheckInboundTea S3 F1 A2:G4,O1 /F2',
        'DrySailPatches D3 A1:T1,I2 N4 /N3',
        'BlessFirstCargo R2 F3 A5:G1,C1',
        'SortSparStock N7 F6 A5:I1,O2 N8',
        'UnloadCuringTubs F7 N2 A4 G3 /F4',
        'RestringNet N1 N12 A9:T4,I3 N6',
        'SellSailCloth S4 F8 D2 G6',
        'TeaAtDispatch A6:G5,C2 F9 A3 /F10',
        'TagFishTraps N10 S2:O3,G2 N14 F11',
        'RinseNets N5 D1 D7 /N16',
        'MarkFreightForShrine F12 A10:O4,G7 R3 /F14',
        'SpliceSweeps N11 N20 F15 A13:I4 N9',
    ),
    # Canal Market: covered retail pitches and packing behind the counter.
    (
        'FitSpiceDrawers S6:G8,G11,O5 F16 /A7',
        'OpenStarAnise S1 F5 G12 N18',
        'BindGrainHampers S7 N13 F19 G17',
        'CutIndigoBolts S8 D6 A17:T5,I6',
        'TeaBesideFolio S10:G4,C3,O6 P1 G9',
        'WeighTeaOnAccount S15 F1 A14:O7,G1 /F18',
        'DryBookCloth D11 A5:T8,O8 P2 F20',
        'LayOutVotiveSilk S9 R4 G18 /F21',
        'RepairSilkFrame S11 D10 G24 N15',
        'DecantRice S5 F23 A8 G23 /F22',
        'LashGlazeCrates N17 F24 S14:C4,C5,G15',
        'SortSealedPots S12 G21 G27 A12',
        'WrapSubscription S18:O9,G13,C6 F25 P3',
        'MeasureSashSamples S13 D14 G30 F26',
        'SteamDyeLengths D15 S16 G36 D5',
        'SetOutDriedBuds S19 R6 G29 P4',
    ),
    # Customs: the same open tea grade and the balance, no copied tableau.
    (
        'AssayAtCounter S22:G14,O10,I5 F27 A11',
        'ReconcileTeaManifest A18:G4,C7 F1 G19 F28',
        'NotarizeTea S3 A2:O11,G4 F1 G25 /F29',
        'AirDocumentCovers D19 A9:O12,T9 P5',
        'DispatchVotivePapers R1 F30 A6:O13 G26',
        'RefitCourierChest F13 F31 N19 A15',
        'OpenBondedStock F17 S23 G20 /F32',
        'RebindInspectionNet N21 S2:O14,G31 N22 A16',
    ),
    # Lantern Street: kitchen, hanging linen, calligraphy, service and accounts.
    (
        'DryKitchenLinen D23 D9 A1:M1,C8 G32',
        'PourFirstWine R10 G33 P6 A20',
        'RefitInnBenches A13:T12,I7 D18 F4 /A19',
        'StackGuestSupplies F16 S17 G37 G39',
        'MendServingSlings N24 D22 A17:T13,I8',
        'SellBoundAlbums S20 G38 P7 A2:O15,I9',
        'ServeNewTea S21 A10:G35,C9,M3 P8',
        'CheckKitchenTallies F22 S6:O16,G41,M4 D13',
        'RackWineCloths D7 A14:G45,C10 D17 P9',
        'PrepareFestivalWine R7 D4 A5:G43,M5',
        'RepairStageFrames N23 D2 S10:T16,I10',
        'UnpackInnMeals S24 G44 A18:M6,C11 F8',
    ),
    # Residential: market errands spill into family work, gardens and mending.
    (
        'DeliverPaperBales F2 A1:O17,G46 P10',
        'PatchCarryingNet N5 D8 A5:T17,I11 P11',
        'SetOutSewing D6 A9:T20,G48 D12',
        'SetGardenTea P12 A2:C12,M7 G47 /P13',
        'TallySeedOrder P14 F14 A13:O18,G40',
        'RinseGardenAprons D11 P15 D16 /D1',
        'FamilyOffering R8 P16 A17:M8,C13',
        'PatchLoomFrame D10 N3 D20 G42',
        'DivideNewStores F11 D21 A6:G34,M9',
        'DarnWovenSling D15 N8 A10:T21,I12 D24',
        'ReceiveScrollSeller P17 A14:O19,G28 F18',
        'VisitElders P18 A18:C14,G5,M10 A9',
        'InspectTailoring D18 A5:T24,O20 G22 P19',
        'HangRinsedCloth P20 D19 D5 P21',
        'RenewHomeAltar R9 G16 A13:C15,M11',
        'RepairGardenBench A17:I13,T1 P22 N11 D22',
    ),
    # Shrine: replenishment in stages, incense and processional upkeep.
    (
        'SetVotiveTea R11 A2:G11,C16 R12',
        'CountKitchenGifts F25 A6:O21,M12 G10 P23',
        'WashOfferingBowls D23 A1:C17,C18 D17 R14',
        'ReplenishIncense R13 R15 A10:O22,I14 G1',
        'RefitBellStand R16 N7 F6 P24',
        'UnpackScripture F9 A14:O23,G13 R5 /F28',
        'TieIncenseBundles N12 G6 R7 A9:I15,O24',
        'SellVotivePackets S19 A18:G7,H1 R2 G12',
    ),
)


def variant(token):
    letter, number = token[0], int(token[1:])
    prefix, category = ('Trade',TRADE[letter]) if letter in TRADE else ('Trace',TRACE[letter])
    return f'SM_{prefix}_{category}_{number:02}'


def angle(degrees):
    return (degrees+180)%360-180


def append_item(items, key, model, pose, support=None):
    x,y,z,yaw = pose
    layer = 'Incidental' if model.startswith('SM_Trace_') else 'Functional' if items else 'Primary'
    items.append(dict(id=f'{key}_Item_{len(items)}', variant=model, offsetCm=[x,y,z], yawDeg=yaw,
                      supportId=support or 'Ground', layer=layer))


def tabletop(items, scene_id, models, catalog):
    support = items[-1]
    w,d,h = catalog[support['variant']]['spanCm']
    # Only the clear counters and public trestles have a full-width Top.
    category, number = support['variant'].split('_')[2:]
    if not (category=='Stall' and int(number)%4==2 or category=='Amenity' and int(number)%4 in (1,2)):
        raise ValueError('not a work surface')
    x,y,_ = support['offsetCm']
    spans = [catalog[name]['spanCm'][:2] for name in models]
    used = sum(a for a,b in spans)+6*(len(spans)-1)
    if used>w-6 or max(b for a,b in spans)>d-6:
        raise ValueError(f'{scene_id} support overflow')
    cursor = x-used//2
    for i,(name,(a,b)) in enumerate(zip(models,spans,strict=True)):
        dy = (-1 if i%2 else 1)*min(9,(d-b-6)//2)
        append_item(items,scene_id,name,(cursor+a//2,y+dy,h,0),support['id'])
        cursor += a+6


def compose(key, recipe, catalog):
    """Lay out each independent task on the work apron, heads facing the viewer."""
    task,*tokens = recipe.split()
    stations = []
    for token in tokens:
        body,_,extras = token.lstrip('/').partition(':')
        name = variant(body)
        w,d,_ = catalog[name]['spanCm']
        across = token.startswith('/')
        if across:
            w,d = d,w
        stations.append((name,w,d,90 if across else 0,[variant(s) for s in extras.split(',') if s]))
    width = sum(s[1]+14 for s in stations)-14
    cursor = -ceil(width/2)
    items = []
    depth = 0
    for i,(name,w,d,yaw,extras) in enumerate(stations):
        # Pull low goods toward the viewer, leaving working room behind them.
        setback = 10 if not i else (61 if d<55 else 24 if d<84 else 9)
        if yaw:
            setback = 34
        if key=='SCN_D5_03':  # narrow sewing porch opposite a reserved door swing
            setback = 10
        depth = max(depth, setback+2*ceil(d/2))
        pose = (cursor+w//2,-setback-ceil(d/2),0,yaw)
        append_item(items,key,name,pose)
        if extras:
            tabletop(items,key,extras,catalog)
        cursor += w+14
    return task,items,(width,depth)


def rect(point, w, d, yaw):
    x,y,_ = point
    if yaw%180:
        w,d = d,w
    return (x-w/2,y-d/2,x+w/2,y+d/2)


def overlaps(a,b,margin=0):
    return (a[0]<b[2]+margin and a[1]<b[3]+margin and b[0]<a[2]+margin and b[1]<a[3]+margin)


def reservations(layout):
    occupied = [sj.footprint_bounds(lot) for lot in layout['Lots']]
    for door in layout['Doors']:
        # Conservative reserved approach and full swing, including adjacent lots.
        occupied.append(rect(door['locationCm'],456,450,door['yawDeg']))
    for link in layout['Links']:
        if link['kind'] in ('air','roof'):
            continue
        radius = link['widthCm']/2
        for a,b in zip(link['pointsCm'],link['pointsCm'][1:]):
            occupied.append((min(a[0],b[0])-radius,min(a[1],b[1])-radius,
                             max(a[0],b[0])+radius,max(a[1],b[1])+radius))
    return occupied


def place(seed, lot, size, occupied):
    """Select a clear wall return, excluding the operable front and route strips."""
    width,depth = size
    reach = max(abs(v) for point in lot['footprintCm'] for v in point)
    # Seat pads in generate_shuangjin_terrain lie 2 cm under finished floors.
    # Leave a 2m aisle beyond the task, with a separate 170 cm eye on approach.
    # The tailor's south return runs downhill toward the cross canal;
    # keep its drying and freight stations on the level north bench.
    directions = (0,180,-90,90) if seed['id']=='SCN_D2_14' else (180,-90,90,0)
    for yaw in directions:
        if yaw==lot['yawDeg']:
            continue
        for shift in (0,-75,75,-145,145):
            anchor = sj.transform_cm((shift,-reach,-2),lot['centerCm'],yaw)
            work = rect(sj.transform_cm((0,-depth/2,0),anchor,yaw),width,depth,yaw)
            aisle = rect(sj.transform_cm((0,-depth-100,0),anchor,yaw),width,200,yaw)
            if any(overlaps(area,b) for area in (work,aisle) for b in occupied):
                continue
            occupied.extend((work,aisle))
            return anchor,yaw
    raise ValueError(f"{seed['id']}: no unobstructed return")


def resolve(seed, context, occupied):
    catalog,lots,links,districts = context
    key = seed['id']
    district, number = districts[key],int(key[-2:])
    lot,link = lots[seed['lotId']],links[seed['linkId']]
    if districts[lot['id']]!=district or districts[link['id']]!=district or link['kind']!='street':
        raise ValueError(f'{key}: invalid approach')
    task,items,size = compose(key,WORK[district-1][number-1],catalog)
    anchor,yaw = place(seed,lot,size,occupied)
    for item in items:
        world = sj.transform_cm(item['offsetCm'],anchor,yaw)
        item['offsetCm'] = list(map(round,sj.local_cm(world,seed['centerCm'],seed['yawDeg'])))
        item['yawDeg'] = angle(yaw+item['yawDeg']-seed['yawDeg'])
    # The long district spine is a route reference, not the camera position.
    # Project onto its real segment and supply a near-view anchor at the host.
    a,b = link['pointsCm']
    if a[1:]!=b[1:] or a[0]>=b[0]:
        raise ValueError('expected the frozen eastbound district spine')
    approach = [min(b[0],max(a[0],round(anchor[0]))),*a[1:]]
    eye = sj.transform_cm((0,-size[1]-184,170),anchor,yaw)
    focus = sj.transform_cm((0,-size[1]//2,62),anchor,yaw)
    return dict(seed,task=task,adjacentUse=lot['use'],district=district,items=items,
                workAnchorCm=list(map(round,anchor)),workYawDeg=yaw,
                approachCm=approach,viewCm=list(map(round,eye)),targetCm=list(map(round,focus)))


def validate(rows, catalog):
    """Check contact planes and clear work surfaces before publishing any shard."""
    placed = set()
    for row in rows:
        levels = {'Ground': -2}
        occupied = []
        for item in row['items']:
            stock = catalog[item['variant']]
            w,d,h = stock['spanCm']
            x,y,z = item['offsetCm']
            if item['id'] in placed or levels.get(item['supportId']) != z:
                raise ValueError(f"{item['id']}: detached or repeated item")
            bounds = rect((x,y,z),w,d,item['yawDeg'])
            if any(lo < z+h and z < hi and overlaps(bounds,box) for lo,hi,box in occupied):
                raise ValueError(f"{item['id']}: occupied work surface")
            occupied.append((z,z+h,bounds))
            levels[item['id']] = z+h
            placed.add(item['id'])
    # Wall signs and fixtures attach to the built architecture during placement;
    # do not hang them from imaginary ground supports in the outdoor recipes.
    expected = {k for k in catalog if k.startswith('SM_Trade_') and catalog[k]['pivot']=='BottomCenter'}
    used = {i['variant'] for r in rows for i in r['items']}
    if not expected <= used:
        raise ValueError(f'Unassigned freestanding trades: {sorted(expected-used)}')


def shipment_preview(scene, catalog):
    """True-scale 5B support checkpoint, excluding ARCH-005 incidentals."""
    import bpy
    from math import radians
    from mathutils import Vector
    import build_shuangjin_doors_props as stock

    stock.fbx.reset_scene_cm()
    view = bpy.context.scene
    stock.fbx.configure_cycles_oidn(view, samples=4, prefer_gpu=False)
    view.cycles.max_bounces = 2
    view.world = bpy.data.worlds.new('Quay')
    view.world.use_nodes = True
    view.world.node_tree.nodes.get('Background').inputs[0].default_value = (.57,.6,.66,1)
    stock.preview_stock()
    for item in scene['items']:
        if item['variant'].startswith('SM_Trace_'):
            continue
        obj = stock.model(catalog[item['variant']],preview=True)
        obj.location = item['offsetCm']
        obj.rotation_euler.z = radians(item['yawDeg'])
    bpy.ops.mesh.primitive_plane_add(size=4000,location=(0,0,-2))
    bpy.ops.object.light_add(type='SUN', rotation=(.62,-.4,0))
    sun = bpy.context.object.data
    sun.energy, sun.angle = 2.6,.18
    eye, target = (Vector(sj.local_cm(scene[k],scene['centerCm'],scene['yawDeg']))
                   for k in ('viewCm','targetCm'))
    bpy.ops.object.camera_add(location=eye)
    camera = view.camera = bpy.context.object
    camera.rotation_euler = (target-eye).to_track_quat('-Z','Y').to_euler()
    camera.data.angle = radians(75)
    camera.data.clip_end = 3000
    stock.PREVIEW.mkdir(parents=True,exist_ok=True)
    view.render.filepath = str(stock.PREVIEW/'Shipment.png')
    bpy.ops.render.render(write_still=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--preview',action='store_true')
    argv = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else sys.argv[1:]
    args = parser.parse_args([a for a in argv if a not in ('-NoProfile','-NonInteractive')])
    layout = sj.load_layout()
    lots,links = ({r['id']:r for r in layout[k]} for k in ('Lots','Links'))
    context = sj.load_catalog(),lots,links,layout['DistrictById']
    occupied = reservations(layout)
    rows = [resolve(s,context,occupied) for s in layout['Scenes']]
    counts = Counter(r['district'] for r in rows)
    if tuple(counts[i] for i in range(1,7))!=(12,16,8,12,16,8) or len({r['task'] for r in rows})!=72:
        raise ValueError('scene coverage mismatch')
    validate(rows,context[0])
    if args.preview:
        shipment_preview(rows[0],context[0])
        return
    pages = sj.write_table(OUTPUT,rows)
    if sj.read_table(OUTPUT)!=rows:
        raise ValueError('scene readback mismatch')
    print(f'SJ021: {len(rows)} scenes, 12/16/8/12/16/8, {sum(len(r["items"]) for r in rows)} items, {pages} pages')


if __name__=='__main__':
    main()
