"""ARCH-007: assemble the port in a fresh, synced NTFS mirror (GPU RHI).

After lint_art and build_shuangjin_kits.py --audit, run in order:
  project Python: this file --plan MIRROR/Saved
  editor on /Engine/Maps/Templates/Template_Default: -ExecutePythonScript=.../assemble_shuangjin.py
  editor on /Game/Maps/L_Shuangjin: -run=WorldPartitionBuilderCommandlet
    -Builder=PCGWorldPartitionBuilder -AllowCommandletRendering -nullrhi (CPU graph only)
    -GenerateComponentEditingModeNormal=true -IncludeGraphNames=PCG_Shuangjin_Foliage
  editor on /Game/Maps/L_Shuangjin: -ExecutePythonScript=.../assemble_shuangjin.py -SJLock
  fresh editor on /Game/Maps/L_Shuangjin: -ExecutePythonScript=.../assemble_shuangjin.py -SJPreview
  project Python: this file --stitch MIRROR/Saved
Use -unattended -nop4 -nosound -nosplash -RenderOffscreen -NoProfile -NonInteractive.
Rebuild from clean output paths, not over an existing OFPA tree (fresh GUIDs).
All authoring coordinates in cm except the explicit metre recipes below.
"""
from __future__ import annotations

import json
import math
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / 'tools/dcc')]
from build_shuangjin_kits import door_mount, door_packers, kit_stem, manifest
from build_shuangjin_interiors import furnished_rooms
from build_shuangjin_landmarks import compound_offset

if not {'--plan', '--stitch'}.intersection(sys.argv):
    import unreal as ue
    import assemble_home_valley as shared
    import import_shuangjin_assets as batch
    from ue_common import save_asset

MAP = '/Game/Maps/L_Shuangjin'
CITY = '/Game/Environment/Shuangjin/'
PCG = 'PCG_Shuangjin_Foliage'
TERRAIN = ROOT / 'Staging/Terrain'
PLAN = 'ShuangjinSites.json'
SEED = 108020
LAYERS = ('WharfTimber', 'CanalFlagstone', 'CivicPlinth', 'TeahouseStone', 'TerraceAlley', 'ShrineHeadland')
VIEWS = {
    'wharf': ((-19500, -14120, 393), (-17700, -14550, 282)),
    'street': ((-7100, -5050, 448), (-5600, -5810, 410)),
    'atrium': ((10820, -2755, 973), (10780, -2050, 1150)),
    'lookout': ((-4020, 23140, 4575), (-4580, 22400, 4440)),
    'vista': ((-15300, -3800, 1000), (-120000, 0, -10800)),
    'dusk': ((6890, -6450, 926), (7690, -6980, 1050)),
}


def data(name):
    return json.loads((ROOT / f'Content/Data/Shuangjin{name}.json').read_text(encoding='utf-8'))


def offset(base, metres):
    return tuple(a + b * 100 for a, b in zip(base, metres, strict=True))


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def load(path):
    asset = ue.EditorAssetLibrary.load_asset(path)
    require(asset, f'Missing {path}')
    return asset


def props(obj, **fields):
    for key, value in fields.items():
        obj.set_editor_property(key, value)


def spawn(cls, label, xyz, yaw=0, folder='Port', tags=(), permanent=True):
    actor = ue.get_editor_subsystem(ue.EditorActorSubsystem).spawn_actor_from_class(
        cls, ue.Vector(*xyz), ue.Rotator(yaw=yaw))
    require(actor, f'Failed to spawn {label}')
    actor.set_actor_label(label)
    actor.set_folder_path(folder)
    actor.tags = list(tags)
    if permanent:
        shared._set_always_loaded(actor)
    return actor


def cpd(component, dry, index):
    # Set serialized defaults, not the transient SetCustomPrimitiveData runtime copy.
    rng = random.Random(f'{SEED}/{index}')
    for i, value in enumerate((rng.random(), rng.uniform(.3, .7), rng.random(), float(dry))):
        component.set_default_custom_primitive_data_float(i, value)


def place(mesh, label, pos, yaw=0, folder='Port', *, dry=False, permanent=True, solid=True):
    a = spawn(ue.StaticMeshActor, label, pos, yaw, folder, permanent=permanent)
    comp = a.static_mesh_component
    comp.set_static_mesh(mesh)
    comp.set_collision_profile_name('BlockAll' if solid else 'NoCollision')
    cpd(comp, dry, label)
    return comp


def new_level(level):
    require(not ue.EditorAssetLibrary.does_asset_exist(MAP), 'Refusing to replace an existing partition')
    require(level.new_level(MAP, is_partitioned_world=True), 'Cannot create WorldPartition map')
    # UE creates sibling assets on initial save. Move both into this map's tree
    # before saving the partition; no dependency on a sibling redirector.
    for suffix in ('Merged', 'Instanced'):
        src = MAP + '_HLODLayer_' + suffix
        dst = MAP + '/HLOD/HLODLayer_' + suffix
        if ue.EditorAssetLibrary.does_asset_exist(src):
            require(ue.EditorAssetLibrary.rename_asset(src, dst), f'Cannot relocate {src}')
            save_asset(load(dst), suffix)
    return ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()


def landscape(world, meshes):
    masks = {k: str(ROOT / 'Saved/ShuangjinBeds' / f'T_Shuangjin_Mask_{k}.png') for k in LAYERS}
    land = ue.MurimLandscapeImportLibrary.import_shuangjin_landscape(
        world, str(TERRAIN / 'T_Shuangjin_H16.png'), masks, '/Game/Core/M_MurimShuangjinLandscape', 'MurimTerrain')
    require(land, 'ImportShuangjinLandscape failed')
    rvts = [load('/Game/Core/RVT_Shuangjin_' + key) for key in ('Surface', 'Height')]
    props(land, runtime_virtual_textures=rvts)
    for rvt in rvts:
        volume = spawn(ue.RuntimeVirtualTextureVolume, rvt.get_name(), (-50400, -50400, -5000), permanent=True)
        volume.set_actor_scale3d(ue.Vector(100800, 100800, 32000))
        props(volume.get_editor_property('virtual_texture_component'), virtual_texture=rvt)
    proxies = [a for a in actors() if isinstance(a, ue.LandscapeStreamingProxy)]
    components = sum(len(p.get_components_by_class(ue.LandscapeComponent)) for p in proxies)
    require(len(proxies) == 4 and components == 64, f'Invalid landscape {len(proxies)} proxies, {components} components')
    require(max(p.get_actor_bounds(False)[1].z for p in proxies) > 500, 'Flat landscape; enable GPU RHI')
    for p in [land, *proxies]:
        p.set_folder_path('Estuary/Landscape')
        shared._set_always_loaded(p)
    ue.log('[SJ7] ALandscape: 4 proxies, 64 components, 6 weight layers, 2 RVTs')
    for key, stem in (('Estuary', 'SM_ShuangjinEstuaryWater'), ('Canal', 'SM_ShuangjinCanalNetwork')):
        mi = load(CITY + 'Water/MI_Water_Shuangjin' + key)
        bounds = ue.MaterialEditingLibrary.get_material_instance_vector_parameter_value(mi, 'FlowMapBoundsMinMax')
        require((bounds.r, bounds.g, bounds.b, bounds.a) == (-50400, -50400, 50400, 50400), key + ' flow bounds')
        water = place(meshes[stem], stem, (0, 0, 0), permanent=True, solid=False)
        # These open sheets face down in the imported render buffer. Correct
        # raster winding on the components only; keep authored XY, +Z normals,
        # channel seam, and the native one-sided SingleLayerWater materials.
        props(water, reverse_culling=True)
        water.set_material(0, mi)
        water.set_cast_shadow(False)
    for stem, xyz in (('SM_YunchuanDeltaHorizon', (0, 0, 0)), ('SM_LanternWard_Skyline', data('Bounds')['lanternWardCenterCm'])):
        comp = place(meshes[stem], stem, xyz, solid=False)
        # As with water, the single-sided ring was visible from beneath
        # rather than above. Never flip closed meshes like the skyline.
        props(comp, reverse_culling=stem == 'SM_YunchuanDeltaHorizon')
        comp.set_cast_shadow(False)


def actors():
    return ue.get_editor_subsystem(ue.EditorActorSubsystem).get_all_level_actors()


def instances(mesh, label, placements, *, dry=False, folder='Port', solid=True, size=(1., 1., 1.)):
    actor = spawn(ue.Actor, label, placements[0][:3], folder=folder)
    actor.root_component.set_mobility(ue.ComponentMobility.STATIC)
    subsystem = ue.get_engine_subsystem(ue.SubobjectDataSubsystem)
    root = subsystem.k2_gather_subobject_data_for_instance(actor)[0]
    handle, reason = subsystem.add_new_subobject(ue.AddNewSubobjectParams(
        parent_handle=root, new_class=ue.InstancedStaticMeshComponent))
    api = ue.SubobjectDataBlueprintFunctionLibrary
    comp = api.get_associated_object(api.get_data(handle))
    require(comp, f'Cannot create {label}: {reason}')
    comp.set_mobility(ue.ComponentMobility.STATIC)
    comp.set_static_mesh(mesh)
    comp.set_collision_profile_name('BlockAll' if solid else 'NoCollision')
    comp.set_cull_distances(*((10500, 12000) if dry else (22000, 26000)))
    cpd(comp, dry, label)
    transforms = [ue.Transform(location=ue.Vector(x, y, z), rotation=ue.Rotator(yaw=yaw), scale=ue.Vector(*size))
                  for x, y, z, yaw in placements]
    comp.add_instances(transforms, False, True)
    require(comp.get_instance_count() == len(placements), label + ' instance count mismatch')
    return comp


def shelter(row):
    box = row['shelterBox']
    lo = (box['minXCm'], box['minYCm'], box['floorZCm'])
    hi = (box['maxXCm'], box['maxYCm'], box['roofZCm'])
    center = [(a + b) / 2 for a, b in zip(lo, hi)]
    volume = spawn(ue.MurimInteriorShelterVolume, 'Dry_' + row['id'], center, folder='Shelters', permanent=True)
    volume.tags = [shared.TAG_CLEARING_EXCLUDE]
    props(volume, building_id=row['id'], fog_suppression_alpha=1.)
    volume.get_component_by_class(ue.BoxComponent).set_box_extent(ue.Vector(*[(b - a) / 2 for a, b in zip(lo, hi)]))


def working_door(d, variants, meshes):
    name, variant = d['doorId'], d['variant']
    require(d['initialState'] == 'Closed', name + ' not closed')
    xyz, yaw = door_mount(d, variants)
    a = spawn(ue.MurimDoorActor, name, xyz, yaw, 'Doors', (variant,), permanent=True)
    w, h = (variants[variant][k] for k in ('clearWidthCm', 'clearHeightCm'))
    props(a, door_id=name, building_id=d['buildingId'], clear_opening_cm=w, hinge_sign=d.get('hingeSign', 1))
    # ARCH-001's plain C++ DoorVariant is not reflected. Retain the manifest
    # variant on the actor for the runtime fix; build the exact closed pose here.
    paired = variant in ('CourtyardGate', 'DoubleHinged')
    sliding = variant == 'SlidingLattice'
    if hasattr(ue, 'MurimDoorVariant'):
        a.set_editor_property('door_variant', getattr(ue.MurimDoorVariant, {
            'CourtyardGate': 'COURTYARD_GATE', 'DoubleHinged': 'DOUBLE_HINGED',
            'SlidingLattice': 'SLIDING_LATTICE', 'SingleHinged': 'SINGLE_HINGED'}[variant]))
    parts = {c.get_name(): c for c in a.get_components_by_class(ue.SceneComponent)}
    mesh = meshes['SM_Door_' + variant + '_01']
    for side in ('Primary', 'Secondary'):
        leaf = parts[side + 'LeafMesh']
        parts[side + 'LeafCollisionBox'].set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
        if side == 'Secondary':
            pivot = parts['SecondaryLeafPivot']
            pivot.set_visibility(paired, True)
            if not paired:
                continue
            props(pivot, relative_location=ue.Vector(w, 0, 0), relative_rotation=ue.Rotator(yaw=180))
        leaf.set_static_mesh(mesh)
        leaf.set_visibility(True)
        leaf.set_collision_profile_name('MurimDoorLeaf')
        leaf.set_collision_enabled(ue.CollisionEnabled.QUERY_AND_PHYSICS)
    center = 0 if sliding else w / 2
    span = w / 2 if paired else w
    slide = variants[variant]['slideDistanceCm']
    for key, cx, rx, ry in (('InteractHitBox', center, w / 2, 28),
                            ('ClearanceZone', center + slide / 2, (w + slide) / 2 + span * .27, 35 if sliding else span + 6)):
        parts[key].set_box_extent(ue.Vector(rx, ry, h / 2))
        props(parts[key], relative_location=ue.Vector(cx, 0, h / 2))
    sill = a.get_actor_transform().transform_location(ue.Vector(center, 0, 0))
    require(math.dist((sill.x, sill.y, sill.z), d['locationCm']) <= 2, name + ' sill misalignment')


def architecture(meshes):
    rows, doors, variants = manifest()
    index = {r['id']: r for r in rows}
    furniture, presets = defaultdict(list), Counter()
    bedding = defaultdict(list)
    for r in rows:
        shelter(r)
        xyz, key = r['centerCm'], r['id']
        # H16 deliberately leaves ~2 cm below each finished sill. Bed the
        # shell to the pad without moving its collision, doors or dry mask.
        box = r['shelterBox']
        size = tuple((box['max'+axis+'Cm'] - box['min'+axis+'Cm']) / 100 for axis in 'XY')
        bedding[size].append((xyz[0], xyz[1], xyz[2]-4.1, 0))
        if r['kind'] == 'Modular':
            place(meshes[kit_stem(r)], key, xyz, folder=r['districtId'])
            presets.update(r['roomPresets'])
            for stem, x, y, z, yaw in furnished_rooms(r):
                p = offset(xyz, (x, y, z))
                furniture[r['districtId'], stem].append((*p, yaw))
        else:
            for field in ('extMesh', 'intMesh', 'secondaryExtMesh', 'secondaryIntMesh'):
                if field in r:
                    stem = r[field].split('.')[-1]
                    pos = offset(xyz, compound_offset(stem.split('_')[2]))
                    place(meshes[stem], stem, pos, folder=r['districtId'], dry=stem.endswith('_Int'))
    for i, (size, pts) in enumerate(bedding.items()):
        base = instances(load('/Engine/BasicShapes/Cube'), f'SillBed_{i}', pts,
                         folder='Terraces', solid=False, size=(*size, .08))
        base.set_material(0, load(CITY + 'Architecture/MI_Arch_StoneAshlar'))
        base.set_cull_distances(0, 0)
    for (district, stem), pts in furniture.items():
        instances(meshes[stem], district[:2] + '_' + stem, pts, dry=True, folder=district + '/Rooms')
    require(len(presets) == 12 and min(presets.values()) >= 4 and presets.total() == 72, str(presets))
    returns = 0
    for d in doors:
        working_door(d, variants, meshes)
        pieces = list(door_packers(index[d['buildingId']], d, rows, doors, variants))
        returns += bool(pieces)
        for i, (center, dims, mat) in enumerate(pieces):
            comp = place(load('/Engine/BasicShapes/Cube'), f"{d['doorId']}_Return{i}", center,
                         folder='Doors/Joinery', dry=mat.endswith('_Interior'))
            comp.get_owner().set_actor_scale3d(ue.Vector(*(s / 100 for s in dims)))
            comp.set_material(0, load(CITY + 'Architecture/' + mat))
    require(returns == 21 and len(index) == 45 and len(doors) == 84, 'Manifest drift')
    ue.log('[SJ7] 45 shelters, 72 rooms, 12 presets, 84 closed mounts, 21 fitted returns')
    ue.log_warning('[SJ7] ARCH-001: DoorVariant must persist or be resolved by DoorId at BeginPlay')


# Structures are authored at water datum. Deck heights are built into the FBX,
# not actor Z offsets. Protect both ends of every bridge when laying out stalls.
BRIDGES = ((-130, -62, 90), (-60, -64, 90), (3, -64, 90), (-112, 75, 90),
           (-46, 72, 90), (-17.55, -3, 0), (-17.6, 42, 0))
PIERS = ((-182, -220), (-182, -140), (-185, -40), (-182, -18), (-177, 60), (-164, 120), (-184, -174))
QUAYS = ((-169, -220), (-169, -140), (-172, -40), (-170, -14), (-164, 51), (-151, 120), (-169, -174))
STREET = ('WharfCraneCargo', 'MarketStallAwning', 'CourtyardPlanter', 'ShopBannerSign',
          'LaneLaundryProp', 'ShrineBrazierTablet')


def quay_runs():
    for x, y in PIERS:
        yield 'Wharf_TimberPier', x, y, 0, 0
    for x, y in QUAYS:
        yield 'Wharf_TimberQuay', x, y, 0, -90
    for x, y, yaw in BRIDGES:
        yield 'Canal_ArchBridge', x, y, 0, yaw
    for x, y, yaw in LANDINGS:
        yield 'Canal_WaterStairs', x, y, -.45 if x < -80 else 0, yaw


LANDINGS = ((-74, -59, 90), (-73, -69, -90), (-87, 79, 90), (-87, 71, -90),
            (-149, 69, -90), (-36, -59, 90), (-51, 67, -90))


def embankments(mesh):
    # Water-facing coping lines, in metres. The two folded runs return around
    # the terminal basins; only the river mouths, stairs and cross channel open.
    runs = (
        ((-170,-69),(-108,-69),(-78,-71),(17,-71),(34,-63),(38,-58),(36,-52),(30,-51),
         (15,-57),(-11.5,-57),(-12.5,13),(-11.5,65),(5,65),(15,55),(21,55),(25,60),
         (24,65),(10,79),(-62,79),(-89,82),(-139,82),(-158,80)),
        ((-170,-55),(-108,-55),(-78,-57),(-22.5,-57),(-23.5,13),(-22.5,65),
         (-62,65),(-89,68),(-139,68),(-158,66)),
        ((-167,-269),(-167,-214),(-166,-140),(-166,-100),(-169,-69)),
        ((-170,-55),(-170,-39),(-168,0),(-165,30),(-160,66)),
        ((-158,80),(-154,100),(-146,132),(-145,141)),
    )
    count = 0
    for run in runs:
        for a, b in zip(run, run[1:]):
            dx, dy = b[0]-a[0], b[1]-a[1]
            length = math.hypot(dx, dy)
            gaps = sorted(((x-a[0])*dx+(y-a[1])*dy)/length for x,y,_ in LANDINGS
                          if min(a[0],b[0]) < x < max(a[0],b[0]) and abs(y-a[1]) < 4.5 and abs(dx)>abs(dy))
            for lo, hi in zip([0]+[s+2.38 for s in gaps], [s-2.38 for s in gaps]+[length]):
                if hi <= lo:
                    continue
                n = math.ceil((hi-lo)/23.)
                for i in range(n):
                    t = (lo+(hi-lo)*(i+.5)/n)/length
                    x, y = a[0]+dx*t, a[1]+dy*t
                    top = max(2.13, min(4.4, 3.19 + x*.027 if x > -24 else 3.22 + x*.009))
                    comp = place(mesh, f'Ashlar_{count}', (x*100, y*100, (top-3)*100),
                                 math.degrees(math.atan2(dy,dx)), 'Estuary/Works')
                    comp.get_owner().set_actor_scale3d(ue.Vector((hi-lo)/(23*n), 1, 1))
                    count += 1
    ue.log(f'[SJ7] {count} ashlar runs, two enclosed canal heads')


def vessels(meshes):
    # Moored parallel to the longitudinal planks; paired with each finger pier.
    for i, (x, y) in enumerate((*PIERS[1:5], PIERS[-1])):
        for side in (-1, 1):
            place(meshes['SM_Vessel_CargoJunk_01'], f'Junk_{i}_{side}',
                  (100 * (x - 2), 100 * (y + side * 6.45), 0), 90 - 90 * side, 'Estuary/Vessels')
    reaches = ((-151, -65), (-118, -59), (-98, -66), (-85, -60), (-47, -67), (-35, -61),
               (13, -62), (-132, 78), (-120, 72), (-100, 78), (-72, 70), (-60, 75), (-33, 69))
    for i, (x, y) in enumerate((*reaches, *((-17.5, t) for t in (-47, -26, 12, 29, 56)))):
        place(meshes['SM_Vessel_CanalSampan_01'], f'Sampan_{i}', (x * 100, y * 100, 0),
              (90 if i >= len(reaches) else 0) + 180 * (i % 2), 'Estuary/Vessels')


def waterfront(meshes, plan):
    embankments(meshes['SM_Canal_EmbankmentWall_01'])
    tree_wells(plan['sites'])
    for i, (key, x, y, z, yaw) in enumerate(quay_runs()):
        place(meshes[f'SM_{key}_01'], f'{key}_{i}', (100*x, 100*y, 100*z), yaw, 'Estuary/Works')
    vessels(meshes)
    kits = {'BoatShed': 'D1_WharfShed', 'CourtyardArch': 'D3_CivicCourtyardWall',
            'StreetArch': 'D4_TeahouseBalcony', 'LaneArch': 'D5_TerraceAlleyWall',
            'ShrineColonnade': 'D6_ShrineColonnade'}
    for row in data('Buildings')['openAirStructures']:
        kind = row['kind']
        if kind not in kits:  # piers and stalls already integrated in quay and ISM runs
            continue
        pos = list(row['centerCm'])
        if kind == 'BoatShed':
            # Cross-braced paired outriggers carry the entire shed floor.
            pos[2] = 215
            for side in (-1, 1):
                place(meshes['SM_Wharf_TimberPier_01'], row['id'] + str(side),
                      (pos[0], pos[1] + side * 600, 0), folder=row['districtId'])
        place(meshes['SM_Kit_' + kits[kind] + '_01'], row['id'], pos,
              90 if kind in ('CourtyardArch', 'ShrineColonnade') else 0, row['districtId'])
    for stem, pts in plan['works'].items():
        for i, pt in enumerate(pts):
            place(meshes[stem], stem + str(i), pt[:3], pt[3], 'Terraces')
    for i, (size, pts) in enumerate(plan['masonry']):
        block = instances(load('/Engine/BasicShapes/Cube'), f'Plinth_{i}', pts, size=size, folder='Terraces')
        block.set_material(0, load(CITY + 'Architecture/MI_Arch_StoneAshlar'))
    for stem, pts in plan['street'].items():
        instances(meshes[stem], 'Market_' + stem, pts, folder='Dressing')


def tree_wells(sites):
    curbs, beds = [], []
    for key, pts in sites.items():
        if not key.startswith(('Tree_Willow', 'Tree_Deciduous')):
            continue
        for x, y, z, _ in pts:
            if not (-15500 < x < 7000 and abs(y) < 14500):
                continue
            beds.append((x, y, z+2, 0))
            for side in (-1, 1):
                curbs.extend(((x+side*98, y+side*10, z+5, 90), (x-side*10, y+side*98, z+5, 0)))
    curb = instances(load('/Engine/BasicShapes/Cube'), 'TreeWells', curbs, size=(1.96,.2,.28), folder='Terraces')
    curb.set_material(0, load(CITY + 'Architecture/MI_Arch_StoneAshlar'))
    soil = instances(load('/Engine/BasicShapes/Cube'), 'RootBeds', beds, size=(1.8,1.8,.1), solid=False, folder='Terraces')
    soil.set_material(0, load(CITY + 'Ground/MI_WharfSoil'))


def street_plan(z):
    street, works = defaultdict(list), defaultdict(list)
    rows, doors, _ = manifest()
    protected = [(d['locationCm'][0]/100, d['locationCm'][1]/100) for d in doors]
    for x, y, angle in BRIDGES:
        for side in (-12, 12):
            protected.append((x if angle else x+side, y+side if angle else y))
    occupied = []

    def dress(d, x, y, yaw=0, height=None):
        radius = (3.8, 2.6, 1.9, 1.4, 2.4, 1.8)[d-1]
        require(all(math.hypot(x-a, y-b) >= radius+2 for a, b in protected), f'Obstructed approach {x,y}')
        require(all(math.hypot(x-a, y-b) >= radius+r for a, b, r in occupied), f'Dressing overlap {x,y}')
        occupied.append((x, y, radius))
        h = z(x, y) if height is None else height
        street[f'SM_Prop_D{d}_{STREET[d-1]}_01'].append([x*100, y*100, h*100, yaw])

    for i, (x, y) in enumerate(QUAYS):
        dress(1, x, y + (9 if i != 2 else -9), -90, 2.1)
    for row in data('Buildings')['openAirStructures']:
        if row['kind'] == 'MarketStall':
            x, y, h = (v/100 for v in row['centerCm'])
            dress(2, x, y, 90 if x < 0 else -90, min(h-.02, z(x, y)-.02))
    for y in (-44, -36, -28, -20, 3, 11, 19, 27, 35):
        dress(2, -31, y, 90)
    for r in rows:
        x, y, _ = (v/100 for v in r['centerCm'])
        west = r['shelterBox']['minXCm']/100
        d = int(r['districtId'][1])
        if d in (1, 2, 4):
            dress(4, west-1.6, y+3.85)
        if d in (3, 6):
            for s in (-1, 1):
                dress(d, west-3, y+5*s, -90)
        if d == 5:
            dress(5, west-3, y+5.5, 90)
        if d in (3, 5) and r['kind'] == 'Modular':
            stem = 'D3_CivicCourtyardWall' if d == 3 else 'D5_TerraceAlleyWall'
            for s in (-1, 1):
                cy = y+s*10
                works[f'SM_Kit_{stem}_01'].append([100*x, 100*cy, 100*z(x, cy)-8, 90])
    masonry = defaultdict(list)
    # Layer street-facing open arcades onto the fixed 45-building plan. Do
    # not invent locked background houses, or move a doorway off its H16 pad.
    for stem, x, ys, depth in (
        ('D1_WharfShed', -146, (-190,-174,-158,-126,-109,-94,-34,-18,-2,14,30,46), 9.6),
        ('D4_TeahouseBalcony', 77, (-96,-81,-55,-40,-25,-10,6,37,52,67,82,97,112), 4),
        ('D4_TeahouseBalcony', 94, (-113,-98,-83,-68,-53,2,17,32,47,62,119,134), 4),
        ('D5_TerraceAlleyWall', 161, (-212,-196,-180,-164,-135,-119,-103,-87,-53,-37,-21,-5,25,41,57,73), .55),
    ):
        for y in ys:
            h = z(x,y)
            works[f'SM_Kit_{stem}_01'].append([x*100,y*100,h*100-4,0])
            masonry[depth,14.4,1.25].append((100*x,100*y,100*h-67,0))
            for along in (-5,0,5):
                occupied.append((x,y+along,depth*.5))
    for x in (-72,-52,-32):
        works['SM_Kit_D6_ShrineTerraceWall_01'].append([x*100,17300,100*z(x,178)-520,90])
    # Cut stone stair over the final 2 m rise north of the headland.
    for i in range(13):
        masonry[8.,.52,2.35].append((-5400,18970+52*i,2200+(i+1)*16-117.5,0))
    for s in (-1,1):
        for y in (199,207,213):
            dress(6, -54+6*s, y, 0 if s==1 else 180)
        for x in (-42,18):
            for i in range(3):
                wx = x+8*s
                wy = (-185 if x < 0 else -190) + 4*i
                masonry[3.6,3.98,.68].append((wx*100,wy*100,z(wx,wy)*100-11,0))
                dress(3,wx,wy,0,z(wx,wy)+.23)
    # Alternate long rows and breaks at landings, avoiding circulation lanes.
    for y, yaw, start, end in ((-77,180,-100,21),(-50,0,-110,22),(59,180,-112,6),(86,0,-106,21)):
        for x in range(start,end,6):
            if any(math.hypot(x-u,y-v)<4.8 for u,v in protected):
                continue
            if any(math.hypot(x-u,y-v)<r+2.7 for u,v,r in occupied):
                continue
            if any(r['shelterBox']['minXCm']-300 < x*100 < r['shelterBox']['maxXCm']+300 and
                   r['shelterBox']['minYCm']-300 < y*100 < r['shelterBox']['maxYCm']+300 for r in rows):
                continue
            if max(abs(z(x+dx,y+dy)-z(x,y)) for dx in (-2,2) for dy in (-1,1)) < .13:
                dress(2,x,y,yaw,z(x,y)-.04)
    for y in (-91,-76,-60,-46,-32,-17,-3,12,27,42,57,72,87,102,117):
        if all(abs(y-v)>7 for v in (-110,-68,22,132)):
            dress(4,81,y,180)
    require(sum(map(len, street.values())) <= 240, 'Street dressing budget')
    return street, works, occupied, list(masonry.items())


# Count, bounding radius (m), cull (m). Use one native PCG spawner per mesh,
# so blossom flags, silhouettes, collision and hard ceilings survive regeneration.
PLANTS = {
    'Tree_Deciduous_01': (66, 6.8, 700), 'Tree_Deciduous_02': (68, 5.4, 700),
    'Tree_Deciduous_03': (70, 5.6, 700), 'Tree_Pine_01': (67, 5.2, 850), 'Tree_Pine_02': (68, 5.4, 850),
    'Bamboo_Grove_01': (75, 3.6, 550), 'Bamboo_Grove_02': (75, 3.8, 550),
    'Tree_Willow_01': (30, 7.2, 600), 'Tree_Willow_02': (30, 6.4, 600),
    'Rock_Cliff_01': (14, 14, 850), 'Rock_Cliff_02': (15, 10.5, 850),
    'Rock_Boulder_01': (55, 3.4, 450), 'Rock_Boulder_02': (70, 2.6, 450),
    'Rock_Scree_01': (25, 6.5, 400), 'Rock_Scree_02': (28, 5.2, 400),
    'Groundcover_Grass_01': (2250, .85, 95), 'Groundcover_ClearingTurf_01': (1700, .9, 80),
    'Groundcover_Wildflower_01': (480, .75, 110), 'Groundcover_Reed_01': (290, .9, 130),
    'Groundcover_Shrub_01': (340, 1.4, 150), 'Debris_Fern_01': (75, .85, 160),
    'Debris_FallenLog_01': (32, 2.1, 160), 'Debris_GroundStone_01': (90, .95, 160),
    'Debris_CobbleScatter_01': (105, 1.35, 160), 'Aquatic_WaterLily_01': (65, 1.25, 160),
    'Aquatic_SubmergedRush_01': (65, .6, 160),
}


def candidate(rng, kind):
    rand = rng.uniform
    if kind.startswith('Aquatic'):
        x = rand(-60, -25)
        return x, rng.choice((-64, 72)) + rng.choice((-1, 1)) * rand(3.8, 4.9)
    if 'Willow' in kind:
        if rng.random() < .32:
            return -17.5 + rng.choice((-1, 1))*rand(9,15), rand(-51,60)
        return rand(-139, 8), rng.choice((-63, 73)) + rng.choice((-1, 1)) * rand(10, 17)
    if 'Bamboo' in kind:
        return rng.choice((rand(147, 155), rand(179, 184), rand(195, 199), rand(229, 260))), rand(-273, 151)
    if 'Cliff' in kind or 'Reed' in kind or 'Cobble' in kind:
        return rand(-189, -120), rng.choice((rand(146, 284), rand(-318, -268)))
    if 'Pine' in kind or 'Rock' in kind:
        return rand(-173, 310), rand(160, 337)
    if 'Deciduous' in kind and rng.random() < .4:
        return rand(-134, 50), rng.choice((-1, 1))*rand(32, 141)
    if 'Deciduous' in kind and rng.random() < .78:
        return rand(-143, 208), rng.choice((-1, 1))*rand(159, 278)
    return rng.choice(((rand(240, 325), rand(-311, 300)), (rand(-151, 260), rand(244, 335)),
                       (rand(-132, 260), rand(-365, -284))))


def planting(z, occupied):
    from PIL import Image
    dry = Image.open(TERRAIN / 'T_Shuangjin_Mask_InteriorDry.png').getchannel('R')
    # District weights extend to the horizon. Exclude their paved city cores,
    # allowing only woody garden rows in reserved terrace risers and canal verges.
    paving = [Image.open(TERRAIN / f'T_Shuangjin_Mask_{s}.png').load() for s in LAYERS[1:5]]
    rng = random.Random(SEED)
    boxes = [(r['shelterBox']['minXCm']/100, r['shelterBox']['maxXCm']/100,
              r['shelterBox']['minYCm']/100, r['shelterBox']['maxYCm']/100) for r in manifest()[0]]
    for x, y, _ in BRIDGES:
        occupied.append((x, y, 14))
    for row in data('Buildings')['openAirStructures']:
        occupied.append((*[v/100 for v in row['centerCm'][:2]], 11))
    woody = []
    sites = defaultdict(list)
    # Allocate the limited quay frontage before the broader courtyard canopy.
    for key in sorted(PLANTS, key=lambda k: 'Willow' not in k):
        budget, radius, _ = PLANTS[key]
        if 'Willow' in key:
            # Alternate cultivars along opposite banks rather than exhausting
            # the narrow stone verge with one species before the next pass.
            budget = min(budget, 10)
        water = key.startswith('Aquatic')
        tall = key.startswith(('Tree', 'Bamboo'))
        for _ in range(budget*100):
            if len(sites[key]) >= budget:
                break
            x, y = candidate(rng, key)
            h = z(x, y)
            if water:
                if h > -.5:
                    continue
                h = .025 if 'Lily' in key else -.24
            elif h < 0 or (('Reed' in key or 'Cobble' in key) and h > 3):
                continue
            if -210-radius < x < -140+radius and -258-radius < y < 145+radius:
                continue  # reserved wharf and shed aprons
            # Allow tips to overhang a stall, never put a trunk in a stall.
            clearance = radius*.56 if 'Willow' in key else radius
            if any(math.hypot(x-u, y-v) < r+clearance for u, v, r in occupied):
                continue
            if any(a-radius-2.5 < x < b+radius+2.5 and c-radius-2.5 < y < d+radius+2.5 for a,b,c,d in boxes):
                continue
            if -264 <= x < 248 and -288 <= y < 288 and dry.getpixel((int((x+264)*4), int((y+288)*2048/576))) > 25:
                continue
            if not water and -255-radius < x < 235+radius and abs(y) < 280+radius:
                paved = any(mask[round(x)+504, round(y)+504] > 25 for mask in paving)
                if 'Willow' in key or ('Deciduous' in key and abs(y)<145):
                    if math.hypot(x+84,y+47)<13 or math.hypot(x+71,y+50.5)<9:
                        continue
                    if max(abs(z(x+i,y+j)-h) for i in (-1,1) for j in (-1,1)) > .09:
                        continue
                elif paved and 'Bamboo' not in key:
                    continue
                if -90 < x < -10 and 150 < y < 240:
                    continue
            if tall:
                if math.hypot(x-148,y+135)<9:
                    continue
                if any(math.hypot(x-u, y-v) < .55*(r+radius) for u,v,r in woody):
                    continue
                woody.append((x, y, radius))
            sink = 0 if water else (.04 if tall else .012)
            sites[key].append([round(x*100, 2), round(y*100, 2), round((h-sink)*100, 2), rng.randrange(360)])
        require(sites[key], f'Empty biome {key}')
    return sites


def soil_beds(saved, sites):
    """Finish district paint at planting sites without editing staged masks.

    District weights tile every pixel, even the unpaved hill slopes outside
    town. Transfer the paved fractions under roots to the WharfDirt layer.
    Feather the verge, keeping exact byte sums and a full bilinear footprint.
    """
    import numpy as np
    from PIL import Image
    paths = [f'T_Shuangjin_Mask_{layer}.png' for layer in LAYERS]
    weights = np.stack([np.asarray(Image.open(TERRAIN / name)) for name in paths])
    require(np.all(weights.sum(axis=0) == 255), 'Incomplete district paint')
    soil = np.zeros(weights.shape[1:], dtype=np.float32)
    for key, points in sites.items():
        if key.startswith('Aquatic') or 'Willow' in key:
            continue
        radius = 2.5 if key.startswith('Bamboo') else 1.6
        for x, y, *_ in points:
            if 'Deciduous' in key and abs(y) < 14500:
                continue
            u, v = x/100+504, y/100+504
            left, top = int(u)-4, int(v)-4
            dy, dx = np.ogrid[top:top+10, left:left+10]
            patch = soil[top:top+10, left:left+10]
            np.maximum(patch, radius+1-np.hypot(dx-u, dy-v), out=patch)
    weights[1:5] = np.rint(weights[1:5] * (1-soil.clip(0, 1)))
    weights[0] = 255 - weights[1:].sum(axis=0)
    require(not weights[1:5, soil >= 1].any(), 'Paving under planting bed')
    dest = saved / 'ShuangjinBeds'
    dest.mkdir(exist_ok=True)
    for name, layer in zip(paths, weights, strict=True):
        Image.fromarray(layer).save(dest / name)


def plan_sites(saved):
    from PIL import Image
    grid = Image.open(TERRAIN / 'T_Shuangjin_H16.png').load()

    def z(x, y):
        u, v = math.floor(x), math.floor(y)
        fx, fy = x-u, y-v
        # Landscape triangles, not rounded vertices on steep terrace risers.
        h = grid[u+504, v+504]*(1-max(fx,fy)) + grid[u+505, v+505]*min(fx,fy)
        h += grid[u+505, v+504]*max(fx-fy, 0) + grid[u+504, v+505]*max(fy-fx, 0)
        return (h-32768)/128

    for row in manifest()[0]:
        box = row['shelterBox']
        for x in range(box['minXCm']//100, math.ceil(box['maxXCm']/100)+1):
            for y in range(box['minYCm']//100, math.ceil(box['maxYCm']/100)+1):
                gap = box['floorZCm'] - 100*z(x, y)
                require(.1 < gap < 8, f"{row['id']} unsupported pad at {x,y}: {gap} cm")
    street, works, occupied, masonry = street_plan(z)
    sites = planting(z, occupied)
    soil_beds(saved, sites)
    result = dict(street=street, works=works, sites=sites)
    (saved / PLAN).write_text(json.dumps(dict(result, masonry=masonry), allow_nan=False), encoding='utf-8')
    print('Shuangjin sites:', {k: sum(map(len,v.values())) for k,v in result.items()})


def foliage(sites):
    graph = shared._new_clean_pcg_graph(PCG)
    builder = shared._PCGBuilder(graph, SEED)
    builder.build_v020_clearing_exclude_node(-1250, -400)
    for i, (key, pts) in enumerate(sites.items()):
        y = i*350
        source, config = builder.add(ue.PCGCreatePointsSettings, -1000, y)
        points = []
        for j, (x, v, z, yaw) in enumerate(pts):
            loc = ue.Vector(x, v, z)
            pt = shared._pcg_point(loc, ue.Transform(location=loc, rotation=ue.Rotator(yaw=yaw)))
            pt.set_editor_property('seed', SEED + i*10000 + j)
            points.append(pt)
        props(config, points_to_create=points)
        props(source, node_title=key)
        packed = builder.attach_cpd_quad(source, blossom_flag=float(key=='Tree_Deciduous_03'),
                                         snow_lo=0, snow_hi=0, x=-730, y=y)
        family = {'Rock': 'Rocks', 'Debris': 'Debris', 'Aquatic': 'Aquatic'}.get(key.split('_')[0], 'Foliage')
        cull = PLANTS[key][2]*100
        solid = key.startswith(('Tree', 'Bamboo', 'Rock'))
        descriptor = shared._make_mesh_descriptor(
            f'/Game/Environment/Assets/{family}/SM_{key}', use_hism=family in ('Foliage', 'Aquatic'),
            cull_start_cm=int(cull*.85), cull_end_cm=cull, collision_profile='MurimTerrain' if solid else 'NoCollision',
            cast_shadow=solid, cast_contact_shadow=False, wpo_disable_distance_cm=12000 if family != 'Rocks' else 0)
        builder.spawn_meshes(packed, [(descriptor, 1)], x=0, y=y)
    save_asset(graph, PCG)
    volume = spawn(ue.PCGVolume, 'PCGVolume_Shuangjin_Foliage', (0, 0, 8000), permanent=True)
    volume.set_actor_scale3d(ue.Vector(504, 504, 150))
    comp = volume.get_editor_property('pcg_component')
    comp.set_graph(graph)
    props(comp, seed=SEED, generation_trigger=ue.PCGComponentGenerationTrigger.GENERATE_ON_DEMAND, activated=True)
    ue.log(f'[SJ7] {len(sites)} live PCG branches')


def atmosphere():
    def sky_actor(cls, name, z, *tags):
        return spawn(cls, name, (0, 0, z), folder='Sky', tags=tags, permanent=True)

    for night in (False, True):
        tag = shared.TAG_MOON_LIGHT if night else shared.TAG_SUN_LIGHT
        actor = sky_actor(ue.DirectionalLight, tag, 5000, tag)
        comp = actor.light_component
        comp.set_mobility(ue.ComponentMobility.MOVABLE)
        actor.set_actor_rotation(ue.Rotator(pitch=35 if night else -35, yaw=-22 if night else 158), False)
        comp.set_intensity(0 if night else 9.4)
        comp.set_light_color(ue.LinearColor(*((.7, .82, 1, 1) if night else (1, .935, .84, 1))))
        props(comp, atmosphere_sun_light=not night, atmosphere_sun_light_index=int(night),
              cast_shadows=not night, cast_cloud_shadows=not night, cloud_shadow_strength=.34,
              contact_shadow_length=.045, light_source_angle=1.8 if night else .535,
              enable_light_shaft_bloom=not night, bloom_scale=.22, bloom_threshold=.42,
              dynamic_shadow_distance_movable_light=45000, dynamic_shadow_cascades=3)
    sky = sky_actor(ue.SkyAtmosphere, 'EstuarySky', 0).get_component_by_class(ue.SkyAtmosphereComponent)
    props(sky, mie_scattering_scale=.0022, mie_anisotropy=.68, rayleigh_scattering_scale=.036,
          aerial_pespective_view_distance_scale=2.1)  # UE 5.8 reflected spelling
    fill = sky_actor(ue.SkyLight, 'EstuaryBounce', 4200).light_component
    fill.set_mobility(ue.ComponentMobility.MOVABLE)
    props(fill, real_time_capture=True, lower_hemisphere_is_black=False, sky_distance_threshold=40000.,
          indirect_lighting_intensity=1.75)
    fill.set_intensity(.92)
    # Phase intensities are owned by the runtime. A diffuse-only, unshadowed
    # return from the estuary keeps gallery soffits legible on both GI tiers.
    bounce = sky_actor(ue.DirectionalLight, 'EstuaryDiffuseReturn', 4100)
    bounce.set_actor_rotation(ue.Rotator(pitch=-28, yaw=31), False)
    b = bounce.light_component
    b.set_mobility(ue.ComponentMobility.MOVABLE)
    b.set_intensity(.48)
    b.set_light_color(ue.LinearColor(.71,.82,1.,1.))
    props(b, cast_shadows=False, atmosphere_sun_light=False, specular_scale=0., volumetric_scattering_intensity=0.)
    sphere = load('/Engine/EngineSky/SM_SkySphere')
    for mode, radius in (('Visible', 4500000), ('SkyCapture', 4300000)):
        dome = place(sphere, 'NightSkyDome_' + mode, (0, 0, 0), folder='Sky', permanent=True, solid=False)
        dome.set_material(0, load(shared.LIGHTING_DIR + '/MI_NightSkyDome_' + mode))
        scale = radius / sphere.get_bounds().box_extent.x
        dome.get_owner().set_actor_scale3d(ue.Vector(scale, scale, scale))
        props(dome, cast_shadow=False, affect_distance_field_lighting=False,
              render_in_main_pass=mode=='Visible', visible_in_real_time_sky_captures=mode!='Visible')
    cloud = sky_actor(ue.VolumetricCloud, 'EstuaryClouds', 0).get_component_by_class(ue.VolumetricCloudComponent)
    props(cloud, material=load(shared.LIGHTING_DIR + '/MI_SkyCloud_HomeValley'),
          layer_bottom_altitude=4.6, layer_height=1.6, view_sample_count_scale=.7, reflection_view_sample_count_scale_value=.3)
    bank = load('/Game/VFX/SM_RidgeCloudBank_01')
    shared._mesh_unit_scale(bank, 85.)
    for angle in range(0, 360, 30):
        t = math.radians(angle)
        p = (196000*math.cos(t), 196000*math.sin(t), 19500 + 2800*math.sin(3*t))
        strip = place(bank, f'DeltaCloud_{angle}', p, angle+90, 'Sky', permanent=True, solid=False)
        strip.set_material(0, load('/Game/VFX/MI_RidgeCloud'))
        strip.set_cast_shadow(False)
    shaft = place(load('/Engine/BasicShapes/Cylinder'), shared.TAG_CANOPY_SHAFTS, (-8000, -5200, 1150),
                  folder='Sky', permanent=True, solid=False)
    shaft.get_owner().tags = [shared.TAG_CANOPY_SHAFTS]
    shaft.set_mobility(ue.ComponentMobility.MOVABLE)
    shaft.get_owner().set_actor_scale3d(ue.Vector(1.8, 1.8, 26))
    shaft.set_material(0, load('/Game/VFX/MI_CanopyLightShaft'))
    shaft.set_cast_shadow(False)
    fog = sky_actor(ue.ExponentialHeightFog, 'EstuaryHaze', 650, shared.TAG_HEIGHT_FOG).component
    props(fog, fog_density=.008, fog_height_falloff=.035, start_distance=5000., fog_max_opacity=.54,
          fog_inscattering_luminance=ue.LinearColor(.67, .79, .89, 1.), enable_volumetric_fog=True,
          volumetric_fog_distance=75000., volumetric_fog_extinction_scale=.58)
    for i, (x, y) in enumerate(((-33500, 0), (-6100, -6400), (-5200, 7200), (-94000, 8000))):
        pocket = spawn(ue.LocalFogVolume, f'CanalMist_{i}', (x, y, 80), folder='Sky',
                       tags=[shared.TAG_LOCAL_FOG], permanent=True)
        pocket.set_actor_scale3d(ue.Vector(240 if i in (0, 3) else 75, 110, 7))
        props(pocket.get_component_by_class(ue.LocalFogVolumeComponent), radial_fog_extinction=0.,
              height_fog_extinction=0., height_fog_falloff=1.35, fog_albedo=ue.LinearColor(.76, .84, .92, 1.))
    post = sky_actor(ue.PostProcessVolume, 'HarborACES', 0)
    settings = post.get_editor_property('settings')
    for k, v in dict(auto_exposure_min_brightness=-2.4, auto_exposure_max_brightness=3.1, auto_exposure_bias=.12,
                     auto_exposure_speed_up=20., auto_exposure_speed_down=20., color_grading_intensity=0.,
                     # Oiled-paper lattice admits diffuse sky but the opaque
                     # mesh blocks GI. Preserve contact falloff at joinery.
                     lumen_skylight_leaking=.66, lumen_full_skylight_leaking_distance=84.,
                     lumen_diffuse_color_boost=1.45, indirect_lighting_intensity=1.9,
                     film_toe=.39, bloom_intensity=.11, bloom_threshold=2.45, vignette_intensity=.1).items():
        settings.set_editor_property('override_' + k, True)
        settings.set_editor_property(k, v)
    props(post, unbound=True, enabled=True, settings=settings)
    fill.recapture_sky()


def effect(name, tag, pos, label=''):
    a = spawn(ue.NiagaraActor, 'NS_' + name + label, pos, folder='VFX', tags=[tag], permanent=True)
    nc = a.niagara_component
    nc.set_asset(load('/Game/VFX/NS_' + name))
    props(nc, auto_activate=False, bounds_scale=8.)


def weather():
    # Runtime pushes the 90 Float4 roof entries before activating these slots.
    for name, tag, pos in (
        ('ValleyMist', shared.TAG_VALLEY_MIST_VFX, (-9400, -6400, 80)),
        ('RainPrecipitation', shared.TAG_RAIN_VFX, (-17200, -1800, 2400)),
        ('SnowPrecipitation', shared.TAG_SNOW_VFX, (-17200, -1800, 1900)),
        ('AutumnLeaves', shared.TAG_AUTUMN_LEAVES_VFX, (-7600, -5400, 920)),
        ('SpringBlossomPetals', shared.TAG_BLOSSOM_PETALS_VFX, (-6900, -5400, 1120)),
        ('SunlitMotes', shared.TAG_SUNLIT_MOTES_VFX, (-15000, -1800, 510)),
        ('Fireflies', shared.TAG_FIREFLIES_VFX, (-7300, 7200, 165)),
        ('WindGustStreaks', shared.TAG_WIND_GUST_VFX, (-17200, -1800, 830)),
    ):
        effect(name, tag, pos)


def lamplight(meshes):
    counts = Counter()

    def light(name, pos, intensity, radius, shadow=False, low=False):
        tag = 'MurimLowTierInteriorFill' if low else 'MurimUrbanLight'
        a = spawn(ue.PointLight, name, pos, folder='Lighting', tags=[tag], permanent=True)
        c = a.light_component
        c.set_mobility(ue.ComponentMobility.MOVABLE)
        c.set_cast_shadows(shadow)
        c.set_intensity(intensity)
        c.set_light_color(ue.LinearColor(1., .79 if low else .62, .58 if low else .32, 1.))
        props(c, attenuation_radius=radius, source_radius=24., max_draw_distance=6000. if shadow else 4500.,
              indirect_lighting_intensity=1.55, max_distance_fade_range=1500., volumetric_scattering_intensity=.16)
        c.set_visibility(False)  # subsystem caches intensity, then switches by phase / Lumen tier
        counts['low' if low else 'hero' if shadow else 'fill'] += 1

    def fixture(kind, name, pos, dry=False):
        comp = place(meshes['SM_Light_' + kind + '_01'], name, pos, folder='Lighting/Fixtures',
                     dry=dry, solid=kind=='SignalBeacon')
        comp.set_cast_shadow(kind=='SignalBeacon')
        return comp

    hangers = []
    for row in manifest()[0]:
        key, xyz = row['id'], row['centerCm']
        district = row['districtId'][:2]
        hero = row['kind'] == 'Landmark'
        west = row['shelterBox']['minXCm']
        for sign in (-1, 1):
            base = (west-44, xyz[1]+sign*235, xyz[2]+213)
            fixture('StreetLantern', f'Lantern_{key}_{sign}', base)
            # Connect the hoop (1.026 m) to the wall/header, even on
            # frontages without an overhanging balcony at this height.
            hangers.append((west-24, base[1], base[2]+103, 0))
            if sign == 1 and (district in ('D4','D6') if hero else district != 'D6'):
                cast = hero or district in ('D2', 'D4', 'D1')
                light(f'Entry_{key}', offset(base, (-.35, 0, .48)), 20., 870., cast)
        if hero:
            for sign in (-1, 1):
                center = offset(xyz, compound_offset('HarborShrine')) if 'secondaryExtMesh' in row else xyz
                x = 3.5 if district == 'D6' else 4.4
                pos = offset(center, (sign*x, 2.62 if key == 'LM_CustomsHouse' else 3.1, .012))
                fixture('InteriorLamp', f'GalleryLamp_{key}_{sign}', pos, True)
                light(f'Gallery_{key}_{sign}', offset(pos, (0, 0, 1.45)), 48., 1450., sign==1)
                light(f'Bounce_{key}_{sign}', offset(center, (sign*3.8, -1.85, 3)), 18., 1100., low=True)
            light('UpperBounce_' + key, offset(center, (0, 1.3, 5.5)), 16., 1050., low=True)
        else:
            parts = list(furnished_rooms(row))
            require(len(parts)==2*len(row['roomPresets']), key+' missing furniture pair')
            for i, preset in enumerate(row['roomPresets']):
                stem, x, y, z, yaw = parts[2*i]
                label = f'{key}_{i}'
                if 'ClayHearth' in stem:
                    require(yaw == 180, 'Recalculate stove socket for ' + preset)
                    # Recess the .89 m tray into the .64 m iron reveal; the
                    # solid ash door closes the back of this shallow firebox.
                    embers = offset(xyz, (x+.39, y+.51, z+.25))
                    tray = fixture('HearthEmbers', 'Coals_' + key, embers, True)
                    tray.get_owner().set_actor_scale3d(ue.Vector(.68,.32,.63))
                    flame = offset(embers, (0,.12,.18))
                    effect('HearthFlame', 'MurimHearthFlameVfx', flame, key)
                    _, tx, ty, tz, angle = parts[2*i+1]
                    # Clear the jar row and sit on the front corner of the prep table.
                    lamp = offset(xyz, (tx-.79,ty+.18,tz+.842) if angle==180 else (tx-.18,ty-.79,tz+.842))
                else:
                    lamp = offset(xyz, (1.44, math.copysign(1.45,y), z))
                fixture('InteriorLamp', 'Lamp_'+label, lamp, True)
                light('Inside_'+label, offset(lamp, (0,0,.98)), 23., 980.)
        if 'secondaryExtMesh' in row:
            tower = offset(xyz, compound_offset('SignalTower'))
            # Leave a clear east-west inspection lane across the open deck.
            # North of the centreline the full basket hull and its lifting
            # bail clear both the stair canopy and the eastern balustrade.
            beacon = offset(tower, (2.95, -1.85, 20))
            require(beacon[2] == 4400, 'Beacon must be exposed at +44m')
            fixture('SignalBeacon', 'SignalBasket', beacon)
            flame = offset(beacon, (0, 0, .8))
            light('SignalFire', flame, 45., 1100., True)
            effect('BeaconFlame', 'MurimBeaconFlameVfx', flame)
    for side in (-1,1):
        bowl = (-5400+side*505.3,19900,2507.)
        effect('HearthFlame', 'MurimHearthFlameVfx', bowl, f'_Shrine{side}')
        light(f'Brazier_{side}', offset(bowl,(0,0,.26)), 22., 720.)
    brackets = instances(load('/Engine/BasicShapes/Cube'), 'LanternCorbels', hangers,
                         folder='Lighting/Fixtures', solid=False, size=(.68, .085, .085))
    brackets.set_material(0, load(CITY + 'Architecture/MI_Arch_TimberLacquered'))
    brackets.set_cull_distances(0, 0)
    require(counts['hero'] <= 32 and counts['fill'] <= 96 and counts['low'] <= 24, str(counts))
    ue.log(f'[SJ7] Urban lighting: {dict(counts)}')


def assemble():
    level = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
    world = new_level(level)
    meshes = {}
    for stem, (item, nanite, kind) in batch.manifest()[1].items():
        mesh = load(item.ue_package_dir + '/' + stem)
        batch.check_mesh(mesh, item, nanite, batch.expected_hulls(ROOT / item.rel_path, kind),
                         ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem))
        for i in range(len(mesh.get_editor_property('static_materials'))):
            mat = mesh.get_material(i)
            require(mat and mat.get_path_name().startswith('/Game/'), f'{stem} slot {i}: {mat}')
        meshes[stem] = mesh
    ue.log(f'[SJ7] {len(meshes)} meshes: height, hulls, Nanite and project materials verified')
    landscape(world, meshes)
    architecture(meshes)
    plan = json.loads((ROOT / 'Saved' / PLAN).read_text(encoding='utf-8'))
    waterfront(meshes, plan)
    atmosphere()
    weather()
    lamplight(meshes)
    foliage(plan['sites'])
    # Drain pending Niagara graph compilation before editor teardown.
    ue.SystemLibrary.execute_console_command(world, 'Editor.AsyncAssetCompilationFinishAll')
    require(level.save_current_level(), 'Map save failed')
    level.save_all_dirty_levels()
    ue.log(f'[SJ7] Saved {len(actors())} actors')


def check_positions(components, expected, label):
    actual = Counter()
    for comp in components:
        mesh = comp.get_editor_property('static_mesh')
        if not mesh:
            continue
        key = mesh.get_name()
        dry = key.startswith('SM_Prop_Int') or key.endswith('_Int')
        values = comp.get_editor_property('custom_primitive_data').get_editor_property('data')
        require(len(values) >= 4 and values[3] == float(dry), f'{key}: incorrect CPD[3]')
        if isinstance(comp, ue.InstancedStaticMeshComponent):
            for i in range(comp.get_instance_count()):
                p = comp.get_instance_transform(i, world_space=True).translation
                actual[key, round(p.x, 1), round(p.y, 1), round(p.z, 1)] += 1
        else:
            p = comp.get_owner().get_actor_location()
            actual[key, p.x, p.y, p.z] += 1
    require(actual == expected, f'{label} mismatches: {(actual-expected).most_common(3)}, {(expected-actual).most_common(3)}')
    ue.log(f'[SJ7] Verified {actual.total()} {label} transforms and CPD[3]')


def verify_rooms(snapshot):
    rows, _, _ = manifest()
    expected = Counter()
    for r in rows:
        if r['kind'] == 'Modular':
            for name, x, y, z, _ in furnished_rooms(r):
                expected[name, *(round(v, 1) for v in offset(r['centerCm'], (x, y, z)))] += 1
        else:
            for field in ('extMesh', 'intMesh', 'secondaryExtMesh', 'secondaryIntMesh'):
                if field in r:
                    name = r[field].split('.')[-1]
                    expected[name, *offset(r['centerCm'], compound_offset(name.split('_')[2]))] += 1
    comps = [c for a in snapshot for c in a.get_components_by_class(ue.StaticMeshComponent)
             if c.get_editor_property('static_mesh') and c.get_editor_property('static_mesh').get_name().startswith(
                 ('SM_Prop_Int_', 'SM_Landmark_'))]
    check_positions(comps, expected, 'landmark/furniture')


def verify_saved(lock=False):
    # No explicit load_actors call: prove the saved non-spatial city is
    # present on a cold open, not just pinned in one editor session.
    snapshot = list(actors())
    sheets = {'SM_ShuangjinCanalNetwork', 'SM_ShuangjinEstuaryWater', 'SM_YunchuanDeltaHorizon'}
    for actor in snapshot:
        if actor.get_actor_label() in sheets:
            require(actor.static_mesh_component.get_editor_property('reverse_culling'), actor.get_actor_label())
            sheets.remove(actor.get_actor_label())
    require(not sheets, f'Missing estuary sheets: {sheets}')
    doors = [a for a in snapshot if isinstance(a, ue.MurimDoorActor)]
    volumes = [a for a in snapshot if isinstance(a, ue.MurimInteriorShelterVolume)]
    require(len(doors) == 84 and len(volumes) == 45, f'Door/shelter reload {len(doors)}/{len(volumes)}')
    verify_rooms(snapshot)
    expected_doors = {d['doorId']: d for d in manifest()[1]}
    for door in doors:
        name = door.get_editor_property('door_id')
        record = expected_doors.pop(name)
        require(record['variant'] in door.tags and record['buildingId'] == door.get_editor_property('building_id'), name)
        meshes = [c for c in door.get_components_by_class(ue.StaticMeshComponent) if c.get_editor_property('static_mesh')]
        paired = record['variant'] in ('DoubleHinged', 'CourtyardGate')
        require(len(meshes) == 1 + paired and all(c.get_world_scale() == ue.Vector(1,1,1) for c in meshes), name)
    require(not expected_doors, 'Missing doors')
    ue.log('[SJ7] Reloaded 84 doors, 45 shelters and 144 furniture instances')
    volume, = [a for a in snapshot if isinstance(a, ue.PCGVolume)]
    plan = json.loads((ROOT / 'Saved' / PLAN).read_text(encoding='utf-8'))
    expected = Counter(('SM_' + k, round(x, 2), round(y, 2), round(z, 2))
                       for k, pts in plan['sites'].items() for x, y, z, _ in pts)
    actual = Counter()
    for mesh, xf in shared._instances(volume):
        p = xf.translation
        actual[mesh.get_name(), round(p.x, 2), round(p.y, 2), round(p.z, 2)] += 1
    require(actual and not (actual-expected), f'Unexpected PCG points: {len(actual)}; {(actual-expected).most_common(3)}')
    require(actual == expected, f'Missing PCG sites: {(expected-actual).most_common(3)}')
    ue.log(f'[SJ7] Reloaded {actual.total()} PCG instances, {len(PLANTS)} meshes, 0 outside screened sites')
    # Deactivating a generated graph can queue an editor cleanup on the
    # next frame. Save the generated state and reopen before inspecting it.
    pcg = volume.get_editor_property('pcg_component')
    if lock:
        volume.modify()
        props(pcg, activated=False)
        require(ue.get_editor_subsystem(ue.LevelEditorSubsystem).save_current_level(), 'Cannot lock generated foliage')
    else:
        require(not pcg.get_editor_property('activated'), 'Run -SJLock before the preview')
    return volume, actual.total()


def preview():
    # Slate callbacks can log Python exceptions without changing the process
    # exit code. Never let a failed/cancelled run stitch stale mirror tiles.
    out = ROOT / 'Saved/Previews/Materials/Port'
    out.mkdir(parents=True, exist_ok=True)
    (out / 'complete').unlink(missing_ok=True)
    for key in VIEWS:
        (out / (key + '.png')).unlink(missing_ok=True)
    # Streaming, GPU scene updates, skylight time slicing and shader installation
    # need distinct editor frames. Repeated CaptureScene calls in one tick do not
    # advance any of them. Keep the unattended editor alive only for this job.
    from build_shuangjin_materials_vfx import run_preview
    run_preview(preview_frames(out), 'SJ7')


def preview_frames(out):
    import build_materials_vfx as graph
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    require(world.get_name() == 'L_Shuangjin', 'Load the assembled partition for preview')
    volume, population = verify_saved()
    editor = ue.get_editor_subsystem(ue.UnrealEditorSubsystem)
    sky, = [a.light_component for a in actors() if isinstance(a, ue.SkyLight)]
    require(sky.get_editor_property('real_time_capture'), 'Real-time estuary bounce disabled')
    for command in ('Editor.AsyncAssetCompilationFinishAll', 'r.SkyLight.RealTimeReflectionCapture.TimeSlice 0'):
        ue.SystemLibrary.execute_console_command(world, command)
    camera = spawn(ue.SceneCapture2D, 'Inspect', (0, 0, 0), permanent=False)
    cap = camera.capture_component2d
    rt = ue.RenderingLibrary.create_render_target2d(world, 1280, 720, ue.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    graph._configure_preview_capture(cap, rt, 75.)
    settings = cap.get_editor_property('post_process_settings')
    props(settings, override_dynamic_global_illumination_method=True,
          dynamic_global_illumination_method=ue.DynamicGlobalIlluminationMethod.LUMEN,
          override_reflection_method=True, reflection_method=ue.ReflectionMethod.LUMEN)
    props(cap, post_process_settings=settings)
    sun, = [a for a in actors() if shared.TAG_SUN_LIGHT in a.tags]
    mpc = load(graph.MPC_PATH)
    # Afternoon on the west-facing port. Only the transient editor view
    # changes time; the map and runtime retain their morning start.
    sun.set_actor_rotation(ue.Rotator(pitch=-37., yaw=-29.), False)
    graph._set_mpc_state(world, mpc, dict(TimeOfDay01=16/24, WindTime=2., SpringBlossomWeight=1.),
                         {'SeasonalFoliageTint': (1.06, 1.14, .72, 1.),
                          'SunDirection': (*(-sun.get_actor_forward_vector()).to_tuple(), 0.)})
    sky.recapture_sky()
    library = getattr(ue, 'MaterialLibrary', getattr(ue, 'KismetMaterialLibrary', None))
    for key, (origin, target) in VIEWS.items():
        loc = ue.Vector(*origin)
        rotation = ue.MathLibrary.find_look_at_rotation(loc, ue.Vector(*target))
        camera.set_actor_location_and_rotation(loc, rotation, False, True)
        editor.set_level_viewport_camera_info(loc, rotation)
        cap.fov_angle = 102. if key == 'atrium' else 75.
        if key in ('vista', 'dusk'):
            morning = key == 'vista'
            sun.set_actor_rotation(ue.Rotator(pitch=-35., yaw=158.) if morning
                                   else ue.Rotator(pitch=-3., yaw=-12.), False)
            sun.light_component.set_intensity(9.4 if morning else 1.6)
            library.set_scalar_parameter_value(world, mpc, 'TimeOfDay01', (8 if morning else 19)/24)
            library.set_vector_parameter_value(world, mpc, 'SunDirection',
                ue.LinearColor(*(-sun.get_actor_forward_vector()).to_tuple(), 0.))
            sky.recapture_sky()
        if key == 'dusk':
            library.set_scalar_parameter_value(world, mpc, 'UrbanLightWeight', 1.)
            for a in actors():
                if 'MurimUrbanLight' in a.tags:
                    a.light_component.set_visibility(True)
        for _ in range(150 if key == 'wharf' else 50):
            yield
        for _ in range(48):
            cap.capture_scene()
            yield
        ue.RenderingLibrary.export_render_target(world, rt, str(out), key+'.png')
        ue.log('[SJ7] RHI ' + key)
    ue.get_editor_subsystem(ue.EditorActorSubsystem).destroy_actor(camera)
    require(sum(1 for _ in shared._instances(volume)) == population, 'PCG population changed during preview')
    (out / 'complete').write_text('\n'.join(VIEWS), encoding='utf-8')


def stitch(saved):
    from PIL import Image
    out = ROOT / 'Saved/Previews/Materials'
    out.mkdir(parents=True, exist_ok=True)
    marker = saved / 'Previews/Materials/Port/complete'
    require(marker.is_file() and marker.read_text(encoding='utf-8').splitlines() == list(VIEWS),
            'Incomplete editor preview; inspect the [SJ7] log')
    sheet = Image.new('RGB', (2560, 2160))
    for i, key in enumerate(VIEWS):
        with Image.open(saved / 'Previews/Materials/Port' / (key+'.png')) as tile:
            require(tile.size == (1280, 720), key)
            sheet.paste(tile.convert('RGB'), (1280*(i%2), 720*(i//2)))
    sheet.save(out / 'v020-shuangjin-city-preview.png')


if __name__ == '__main__':
    if '--plan' in sys.argv:
        plan_sites(Path(sys.argv[-1]))
    elif '--stitch' in sys.argv:
        stitch(Path(sys.argv[-1]))
    elif '-SJLock' in ue.SystemLibrary.get_command_line():
        verify_saved(lock=True)
    elif '-SJPreview' in ue.SystemLibrary.get_command_line():
        preview()
    else:
        assemble()
