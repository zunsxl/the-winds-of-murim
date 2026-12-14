"""SJ021: resolve district shards with project Python, lint, then import on Template_Default.

The expanded contract is authoritative. Never run the valley batch, or infer the
required asset set from the contents of an existing Content or Staging tree.

REM1: after --resolve-plan, run Blender 5.2.5 on tools/dcc/shuangjin_common.py
with -- --refit-streets. Run --lint-refits with project Python before UE.
Saved/ShuangjinRefit/ is a disposable derived input on the build mirror;
regenerate it there (or copy the verified subtree) before import/readback.
Neither a bare mirror sync nor a re-export of the unchanged stock is a refit.
"""
from __future__ import annotations

import gc
import itertools
import json
import math
import struct
import sys
from hashlib import md5, sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'tools' / d) for d in ('ue_import', 'dcc')]
import import_all_assets as legacy
import shuangjin_common as sj
from gates.art_quality_gate import parse_art_contract

ue = legacy.unreal
CITY = '/Game/Environment/Shuangjin/'
DRY = 'T_Shuangjin_Mask_InteriorDry'
CONTACT = 'T_Shuangjin_ContactMap'
STAGE = ROOT / 'Staging/City'
MOTION = CITY + 'Motion/'
AUDIT = ROOT / 'Saved/Previews/REM1-TA-IMPORT-MATS'
# Blender 5.2.5, shuangjin_common.py --refit-streets. Pin both generated
# intermediates so a stale mirror cannot provide a different set of piles.
REFITS = {
    'SM_Street_D1_Connections': 'e47c28c00509dca23b09eb6f8e269809d8d4436f58053a7c22dce27ea84c2980',
    'SM_Street_D2_Connections': '5680de84881c82e85f29dc0b47cc017b853a07a459bd7d0db66af770abc04082',
}
PROTECTED = ('LanternWard', 'YunchuanDeltaHorizon', 'MI_Ground_Meadow')
MASTERS = ('Architecture', 'CoastalBank', 'Fixture', 'InteriorProp', 'LanternEmissive', 'RoofTile',
           'ShuangjinLandscape', 'StreetFabric', 'WindowGlow')


def manifest():
    text = (ROOT / 'docs/specs/v0.2.1-technical-spec.md').read_text(encoding='utf-8')
    rules = parse_art_contract(text).deliverables
    stock = sj.load_catalog()
    catalog = sj.build_catalog(sj.load_layout())
    for name, row in catalog.items():
        if stock[name] != row and name not in REFITS:
            raise ValueError(f'Unexpected socket changes: {name}')
    textures, meshes = {}, {}
    if len(rules) != 877 or len({r.rel_path for r in rules}) != 877:
        raise ValueError('Incomplete SJ021 expansion')
    for item in rules:
        stem = Path(item.filename).stem
        if not (item.ue_package_dir.startswith(CITY) or stem == DRY) or any(k in stem for k in PROTECTED):
            continue
        if stem in textures or stem in meshes:
            raise ValueError(f'Duplicate city output {stem}')
        if item.texture_rule:
            textures[stem] = item
        else:
            row = catalog[stem]
            if row['mesh'] != item.rel_path or not item.model_rule.max_span_xyz_m:
                raise ValueError(f'Unexpected mesh rule: {stem}')
            nanite = row['artId'] in ('ART-020', 'ART-022', 'ART-023', 'ART-025')
            meshes[stem] = (item, nanite, row)
    if len(textures) != 105 or meshes.keys() != catalog.keys():
        raise ValueError(f'Incomplete city: {len(textures)} textures, {len(meshes)} meshes')
    return textures, meshes


def changed_texture(name):
    # SJ021 delta against the approved staging baseline. No UI, shared FX or vista.
    return (name.startswith(('T_SJ_', 'T_Door_HardwareTrim_')) or name in (
        DRY, CONTACT, 'T_Shuangjin_H16', 'T_Shuangjin_WaterFlowMap', 'T_Shuangjin_Mask_Cavity',
        'T_Shuangjin_Mask_Flow', 'T_Shuangjin_Mask_Puddle'))


def angle(yaw):
    return (yaw + 180) % 360 - 180


def motion_tags(row):
    category = row['category']
    if row.get('fabric'):
        if category in ('Junk', 'Merchant'):
            return ['M06', 'M07', 'M08']
        return [{'Sign': 'M01', 'Domestic': 'M02', 'Stall': 'M03'}[category], 'W09']
    if row['pivot'] == 'Waterline':
        return ['M06', 'M07']
    if category in ('Estuary', 'Canal'):
        return ['M09', 'W10', 'W11', 'W12']
    if category == 'BoatShed':
        return ['W06', 'W08']
    if category in ('StreetLantern', 'HearthEmbers', 'SignalBeacon'):
        return ['M04'] if category == 'StreetLantern' else ['M13']
    if category == 'Street':
        return ['M05', 'W02', 'W04']
    if category == 'Kit' or row['id'].endswith('_Ext'):
        return ['W01', 'W03', 'W05', 'W07']
    return []


class Plan:
    def __init__(self, layout, catalog):
        self.layout = layout
        self.catalog = catalog
        self.lots = {r['id']: r for r in layout['Lots']}
        self.rows = {}
        self.districts = {d: [] for d in range(1, 7)}

    def add(self, district, key, owner, variant, center, yaw, offset=(0, 0, 0), local_yaw=0,
            support='Ground', layer='Structure', space='', dry=False, connectors=(), **extra):
        if key in self.rows or (support != 'Ground' and support not in self.rows):
            raise ValueError(f'{key}: duplicate placement or missing parent {support}')
        stock = self.catalog[variant]
        tags = motion_tags(stock)
        if space and layer == 'Primary':
            tags.append('M14')
        record = dict(id=key, ownerId=owner, spaceId=space, variant=variant, layer=layer,
                      locationCm=sj.transform_cm(offset, center, yaw), offsetCm=list(offset),
                      yawDeg=angle(yaw + local_yaw), supportId=support, shelteredInterior=dry,
                      materialClass='Dry' if dry else 'Mixed' if any(x.endswith('Dry') for x in stock['slots']) else 'Exterior',
                      motionIds=tags, sourceId=key if tags else '', connectorIds=list(connectors), **extra)
        self.rows[key] = record
        self.districts[district].append(record)
        return record

    def infrastructure(self):
        for d in self.districts:
            links = [r for r in self.layout['Links'] if r['ownerId'] == f'D{d}']
            sources = {r['kind']: r['id'] for r in links if r['kind'] in ('planting_edge', 'drainage')}
            self.add(d, f'Street_D{d}', f'D{d}', f'SM_Street_D{d}_Connections', (0, 0, 0), 0,
                     connectors=[r['id'] for r in links], vegetationLink=sources['planting_edge'],
                     drainLink=sources['drainage'])
        for d, name in enumerate(('EstuaryWater', 'CanalNetwork'), 1):
            self.add(d, name, f'D{d}', 'SM_Shuangjin' + name, (0, 0, 0), 0, connectors=('WaterSeam',))
        for link in self.layout['Links']:
            variant = link['design']
            if variant == 'None':
                continue
            ident = link['id']
            d = self.layout['DistrictById'][ident]
            a, b = link['pointsCm']
            heading = math.degrees(math.atan2(b[1]-a[1], b[0]-a[0]))
            count = self.catalog[variant]['repeats']
            for i in range(count):
                center = [p + (q-p)*i/count for p, q in zip(a[:2], b[:2])] + [0]
                self.add(d, f'{ident}_{i+1:02}', ident, variant, center, heading,
                         connectors=(link['from'], link['to']))
            if self.catalog[variant]['category'] == 'FreightPier':
                # A marker brazier on the seaward outside of the freight route.
                self.add(d, ident+'_Signal', ident, 'SM_Light_SignalBeacon_'+variant[-2:], b, heading,
                         (-122, 145, 0), support=ident+'_01', layer='Fixture', connectors=(link['to'],))
        for berth in self.layout['Berths']:
            key = berth['id']
            d = self.layout['DistrictById'][key]
            self.add(d, key, key, berth['design'], berth['centerCm'], berth['yawDeg'], layer='Vessel',
                     connectors=(key+'_BollardA', key+'_BollardB', 'LineA', 'LineB', 'RigRoot'),
                     loadId=berth['loadId'], waterSetting=berth['waterSetting'])

    def buildings(self, grade):
        from build_shuangjin_kits import door_mount
        signs = [k for k, v in self.catalog.items() if v['category'] == 'Sign']
        for key, lot in self.lots.items():
            d = self.layout['DistrictById'][key]
            xyz, yaw, design = lot['centerCm'], lot['yawDeg'], lot['design']
            if lot['kind'] == 'OpenAir':
                # Never move the shed independently from its foundation and dry volume.
                x, y, z = xyz
                ground = grade(x, y)
                cut = round(max(0, ground - z + 2), 2)
                self.add(d, key, key, design, xyz, yaw, support=f'Street_D{d}', connectors=('Floor',),
                         terrainCm=ground, padCutCm=cut, seatBoxCm=[x-305, y-228, x+305, y+228, z-2])
                if cut:
                    raise ValueError(f'{key}: terrain exceeds pad clearance by {cut} cm')
                continue
            if lot['kind'] == 'Landmark':
                parts = [design] + (['SM_Landmark_SignalTower'] if design.endswith('HarborShrine') else [])
                for part in parts:
                    for suffix in ('Ext', 'Int'):
                        variant = part + '_' + suffix
                        self.add(d, variant, key, variant, xyz, yaw, dry=suffix == 'Int' and not part.endswith('Tower'),
                                 connectors=self.catalog[variant]['sockets'])
                continue
            shell = self.add(d, key, key, design, xyz, yaw, connectors=self.catalog[design]['sockets'])
            if any(s['buildingId'] == key and s['purpose'] == 'Kitchen' and s['floor'] == 0
                   for s in self.layout['Spaces']):
                shell['motionIds'].append('M10')
            # The registration beam underside is z=326, y=-half-26. Fit the
            # hanging stock between posts, never across the clear doorway.
            half = -lot['footprintCm'][0][1]
            style = int(design[-2:]) - 1
            inner = 186 + 14*(style % 3)
            gap = half - 17 - inner
            bay = inner + gap/2
            number = int(key[-3:])
            if d != 5 or number % 3 == 0:
                self.add(d, key+'_Lantern', key, f'SM_Light_StreetLantern_{1+number%4:02}', xyz, yaw,
                         (bay, -half-26, 326), support=key, layer='Fixture')
            if d in (1, 2, 3, 4):
                variant = next((s for s in signs if self.catalog[s]['spanCm'][0]+32 <= gap), None)
                if variant:
                    self.add(d, key+'_Sign', key, variant, xyz, yaw, (-bay, -half-26, 326),
                             support=key, layer='Fixture')
                    signs.remove(variant)
                    signs.append(variant)
        for door in self.layout['Doors']:
            key, owner = door['doorId'], door['buildingId']
            mount, yaw = door_mount(door, self.layout['DoorsIndex']['variants'])
            self.add(self.layout['DistrictById'][key], key, owner, 'SM_Door_'+door['variant']+'_01',
                     mount, yaw, layer='Door', connectors=(door['from'], door['to']), hingeSign=door['hingeSign'])

    def floor_fixture(self, space, variant, door, furnishings):
        """Keep the front side bay clear of the ARCH-005 swing + camera envelope."""
        from build_shuangjin_interiors import envelope, overlaps
        lot = self.lots[space['buildingId']]
        sill = sj.local_cm(door['locationCm'], lot['centerCm'], lot['yawDeg'])
        x, y, z = sj.local_cm(sill, space['anchorCm'], space['yawDeg'])
        if angle(door['yawDeg'] - lot['yawDeg'] - space['yawDeg']) % 180:
            raise ValueError(f"{door['doorId']}: expected front-facing aperture")
        rule = self.layout['DoorsIndex']['variants'][door['variant']]
        half, slide = rule['clearWidthCm']/2, rule['slideDistanceCm']
        reach = half*2 if door['variant'] == 'SingleHinged' else half
        w = half + slide + 7 if slide else half + reach*.27 + 46
        d = 52 if slide else reach + 46
        swing = (x-w, y-d, z, x+w, y+d, z+320)
        width, depth, _ = self.catalog[variant]['spanCm']
        left = -238
        if -220-depth/2 < y+d and -220+depth/2 > y-d:
            left = min(left, math.floor(x-w-width/2-1))
        offset = (left, -220, 0)
        box = envelope(dict(variant=variant, offsetCm=offset, yawDeg=0), self.catalog)
        room = [v-space['anchorCm'][i%3] for i,v in enumerate(space['clearBoxCm'])]
        if (any(box[i]<room[i] or box[i+3]>room[i+3] for i in range(3)) or box[3]>-100
                or overlaps(box, swing) or any(overlaps(box, envelope(obj, self.catalog)) for obj in furnishings)):
            raise ValueError(f"{space['id']}: no clear fixture bay for {variant}")
        return offset

    def dressing(self):
        from build_shuangjin_interiors import furnished_rooms
        doors = {door['buildingId']: door for door in self.layout['Doors'] if door['doorId'].endswith('_01')}
        lights = {'InteriorLamp': 0, 'HearthEmbers': 0}
        for space in self.layout['Spaces']:
            key, owner = space['id'], space['buildingId']
            lot = self.lots[owner]
            center = sj.transform_cm(space['anchorCm'], lot['centerCm'], lot['yawDeg'])
            yaw = angle(lot['yawDeg'] + space['yawDeg'])
            dry = space['layout'] != 'LM_BeaconDeck'
            d = self.layout['DistrictById'][key]
            furnishings = furnished_rooms(space)
            for item in furnishings:
                support = item['supportId']
                if support != 'Ground':
                    support = key+'_'+support
                obj = self.add(d, key+'_'+item['id'], owner, item['variant'], center, yaw, item['offsetCm'],
                               item['yawDeg'], support, item['layer'], key, dry, (space['detailId'],))
                if dry and item['id'] == 'Tools' and space['purpose'] in ('AncestralHall','ShrineChamber'):
                    obj['motionIds'].append('M12')
                    obj['sourceId'] = obj['id']
            if not dry:
                self.add(d, key+'_Signal', owner, 'SM_Light_SignalBeacon_03', center, yaw,
                         (116, 100, 0), layer='Fixture', space=key)
            elif lot['kind'] == 'Modular' and space['floor'] == 0:
                # In the recessed front side bay. Keep the central 200 cm clear.
                hearth = space['purpose'] in ('Kitchen', 'Dining', 'Workshop', 'TeaParlor')
                family = 'HearthEmbers' if hearth else 'InteriorLamp'
                variant = f'SM_Light_{family}_{1+lights[family]%4:02}'
                lights[family] += 1
                offset = self.floor_fixture(space, variant, doors[owner], furnishings)
                light = self.add(d, key+'_Light', owner, variant, center, yaw, offset, layer='Fixture',
                                 space=key, dry=True, connectors=(space['detailId'],))
                if space['purpose'] == 'Kitchen':
                    light['motionIds'].append('M11')
        scenes = sj.read_table(STAGE / 'Scenes/Scenes.json')
        seeds = {s['id']:s for s in self.layout['Scenes']}
        if len(scenes) != 72 or {r['id'] for r in scenes} != seeds.keys():
            raise ValueError('Incomplete outdoor scenes')
        for scene in scenes:
            key = scene['id']
            if any(scene[k] != v for k, v in seeds[key].items() if k != 'items'):
                raise ValueError(f'{key}: stale scene anchor')
            for item in scene['items']:
                self.add(scene['district'], item['id'], key, item['variant'], scene['centerCm'], scene['yawDeg'],
                         item['offsetCm'], item['yawDeg'], item['supportId'], item['layer'],
                         connectors=(scene['lotId'], scene['linkId']))


def check_seats(plan):
    """Check the exposed lookout against upward deck triangles, not its envelope."""
    import numpy as np
    sys.path.insert(0, str(ROOT))
    from tools.art.lint_art import inspect_fbx_extended
    row = plan.catalog['SM_Landmark_SignalTower_Ext']
    tower = plan.rows[row['id']]
    surface = inspect_fbx_extended(ROOT/row['mesh'])
    stone = surface.material_names.index('StoneWrap')
    faces = np.asarray(surface.render_polys)[np.asarray(surface.poly_material_indices) == stone]
    triangles = np.asarray(surface.render_verts_m)[faces]*100
    deck = next(s for s in plan.layout['Spaces'] if s['layout']=='LM_BeaconDeck')
    contacts = [r for r in plan.rows.values() if r['spaceId']==deck['id'] and r['supportId']=='Ground']
    for obj in contacts:
        x,y,z = sj.local_cm(obj['locationCm'],tower['locationCm'],tower['yawDeg'])
        top = triangles[np.all(abs(triangles[:,:,2]-z)<.001,axis=1),:,:2]
        edge = np.roll(top,-1,axis=1)-top
        delta = (x,y)-top
        cross = edge[:,:,0]*delta[:,:,1]-edge[:,:,1]*delta[:,:,0]
        if not ((cross>=-.001).all(axis=1) & (cross.sum(axis=1)>0)).any():
            raise ValueError(f"{obj['id']}: no upward StoneWrap bearing at {(x,y,z)}")
    pads = sum('padCutCm' in r for r in plan.rows.values())
    if pads != plan.layout['BuildingsIndex']['openAirStructureCount'] or len(contacts)!=3:
        raise ValueError('Incomplete OpenAir or BeaconDeck placement')
    print(f'[SJ] OpenAir seated={pads} cuts=0; BeaconDeck bearings={len(contacts)} failures=0')


def resolve_plan():
    from PIL import Image
    textures, meshes = manifest()
    layout = sj.load_layout()
    plan = Plan(layout, {k:v[2] for k,v in meshes.items()})
    plan.infrastructure()
    with Image.open(ROOT/'Staging/Terrain/T_Shuangjin_H16.png') as height:
        def grade(x, y):
            return round((height.getpixel((504+round(x/100), 504+round(y/100)))-32768)*100/128, 3)
        plan.buildings(grade)
    plan.dressing()
    check_seats(plan)
    windows = [row for _,_,row in meshes.values() if row['category']=='Kit' or row['id'].endswith('_Ext')]
    if len(windows)!=56 or any(row['slots'].count('LatticeClamp')!=1 for row in windows):
        raise ValueError('Missing or ambiguous window slot')
    print(f'[SJ] LatticeClamp catalog slots={len(windows)}/56')
    missing = meshes.keys() - {r['variant'] for r in plan.rows.values()}
    if missing:
        raise ValueError(f'Unplaced: {sorted(missing)}')
    tags = {tag for r in plan.rows.values() for tag in r['motionIds'] if r['sourceId']}
    expected = {f'{k}{i:02}' for k,n in (('M',14),('W',12)) for i in range(1,n+1)}
    if tags != expected:
        raise ValueError(f'Unresolved motion and weather register: {tags ^ expected}')
    for d, records in plan.districts.items():
        path = STAGE/f'Placement_D{d}.json'
        count = sj.write_table(path, records)
        if sj.read_table(path) != sorted(records, key=lambda r:r['id']):
            raise ValueError(f'D{d} readback mismatch')
        print(f'[SJ] D{d}: {len(records)} placements / {count} pages')
    print(f'[SJ] 877 rules, {len(meshes)} designs, {sum(map(changed_texture, textures))} changed textures, {len(plan.rows)} placements')


def owned(package):
    if not package.startswith('/Game/') or any(not part.isidentifier() for part in package[6:].split('/')):
        return False
    folder, name = package.rsplit('/', 1)
    if package.startswith(CITY):
        return not any(k in name for k in PROTECTED) and not package.startswith(CITY+'Vista/')
    if folder == '/Game/VFX':
        return name in ('M_VFX_ShuangjinFlame', 'NS_BeaconFlame', 'NS_HearthFlame', 'NS_Fireflies',
                        'NS_AutumnLeaves', 'NS_RainPrecipitation', 'NS_SnowPrecipitation', 'NS_ValleyMist',
                        'NS_SpringBlossomPetals', 'NS_SunlitMotes', 'NS_WindGustStreaks')
    return folder == '/Game/Core' and (name in (DRY, 'MPC_SJMotion') or name in {'M_Murim'+k for k in MASTERS})


def begin_editor_step():
    # A failed import/reopen must not leave the previous run eligible for stitching.
    for marker in ('complete', 'tiles-ready'):
        (AUDIT/'RHI'/marker).unlink(missing_ok=True)
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    if not world or world.get_path_name().split('.')[0] != '/Engine/Maps/Templates/Template_Default':
        raise RuntimeError('SJ021 requires the disposable Template_Default world')
    audit_dirty()


def audit_dirty():
    dirty = ue.EditorLoadingAndSavingUtils.get_dirty_content_packages()
    unexpected = [p.get_name() for p in dirty if p.get_name().startswith('/Game/') and not owned(p.get_name())]
    if unexpected:
        raise RuntimeError(f'Unowned dirty packages: {unexpected}')


def protected_hashes(start=False):
    """Independent of source control (the NTFS build mirror has no .git)."""
    AUDIT.mkdir(parents=True, exist_ok=True)
    index = AUDIT/'protected.json'
    files = {}
    for directory in ('Core', 'VFX', 'Environment/Shuangjin'):
        for p in (ROOT/'Content'/directory).rglob('*.uasset'):
            package = '/Game/'+p.relative_to(ROOT/'Content').with_suffix('').as_posix()
            if not owned(package):
                files[package] = sha256(p.read_bytes()).hexdigest()
    if start:
        index.write_text(json.dumps(files, sort_keys=True), encoding='utf8')
    elif files != json.loads(index.read_text(encoding='utf8')):
        raise RuntimeError('Protected packages changed between processes')
    ue.log(f'[SJ] {len(files)} protected package hashes')


def save(asset):
    package = asset.get_path_name().split('.')[0]
    if not owned(package):
        raise RuntimeError(f'Refusing to save {package}')
    audit_dirty()
    if not ue.EditorAssetLibrary.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError(f'Could not save {package}')


def task_for(item, source):
    if not owned(item.ue_package_dir+'/'+source.stem):
        raise ValueError(f'Unowned import {source.name}')
    legacy._ensure_dir(item.ue_package_dir)
    task = ue.AssetImportTask()
    task.filename = str(source)
    task.destination_path = item.ue_package_dir
    task.destination_name = source.stem
    task.replace_existing = task.replace_existing_settings = True
    task.automated = True
    task.save = False
    return task


def result(task, cls):
    path = f'{task.destination_path}/{task.destination_name}'
    if not task.imported_object_paths:
        raise RuntimeError(f'{path}: no objects imported')
    obj = ue.EditorAssetLibrary.load_asset(path)
    if not isinstance(obj, cls):
        raise RuntimeError(f'{path}: expected {cls}, imported {task.imported_object_paths}')
    return obj


def texture_settings(item):
    name = Path(item.filename).stem
    s = item.texture_rule.import_settings
    vector = name in (DRY, CONTACT)
    compression = (ue.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP if vector
                   else legacy._compression_enum(s['compression']))
    mip = s.get('mipmaps', s.get('mip_gen') == 'Full')
    filtering = s.get('filter', 'Trilinear' if mip else 'Bilinear')
    return dict(compression_settings=compression, srgb=s['srgb'],
                lod_group=legacy._group_enum(s.get('texture_group') or s['lod_group']),
                mip_gen_settings=legacy._mip_enum(mip), address_x=legacy._address_enum(s['address_x']),
                address_y=legacy._address_enum(s['address_y']), compression_no_alpha=False,
                never_stream=not mip,
                filter=ue.TextureFilter.TF_NEAREST if name == DRY else legacy._filter_enum(filtering))


def import_source(relative):
    name = Path(relative).stem
    if name not in REFITS:
        return ROOT/relative
    if sha256((ROOT/relative).read_bytes()).hexdigest() == REFITS[name]:
        return ROOT/relative  # A subsequent DCC ticket has published the refit.
    path = sj.REFIT/relative
    if not path.is_file() or sha256(path.read_bytes()).hexdigest() != REFITS[name]:
        raise ValueError(f'{name}: rerun Blender shuangjin_common.py --refit-streets and lint the refit')
    return path


def lint_refits():
    sys.path.insert(0, str(ROOT/'tools/art'))
    import lint_art
    _, meshes = manifest()
    for name in REFITS:
        item, _, row = meshes[name]
        ext = lint_art.inspect_fbx_extended(import_source(item.rel_path))
        issues = lint_art.check_catalog_mesh(ext, row, item.model_rule)
        issues.extend(lint_art.check_apertures(ext, name, sj.load_layout()))
        if issues:
            raise ValueError(f'{name}: {issues}')
        print(f'[SJ] {name}: LINT-ART refit OK ({len(ext.sockets_cm)} sockets)')


def source_matches(name, item):
    """Compare the UE importer fingerprint without loading a mesh due for replacement."""
    path = item.ue_package_dir+'/'+name
    if not ue.EditorAssetLibrary.does_asset_exist(path):
        return False  # interrupted between backup and replacement
    data = ue.EditorAssetLibrary.find_asset_data(path)
    if not data.is_valid():
        return False
    info = json.loads(data.get_tag_value('AssetImportData') or '[]')
    source = import_source(item.rel_path)
    if len(info)!=1 or Path(info[0]['RelativeFilename']).name != source.name:
        return False
    raw = source.read_bytes() if item.texture_rule else reflected_fbx(source)
    # UE records FileMD5 (not a security or provenance check).
    return md5(raw, usedforsecurity=False).hexdigest() == info[0]['FileMD5'].lower()


def import_textures(textures, delta):
    tasks = {name: task_for(item, ROOT/item.rel_path) for name, item in textures.items()
             if changed_texture(name) and not (delta and source_matches(name, item))}
    if tasks:
        ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks(list(tasks.values()))
    for name, task in tasks.items():
        tex = result(task, ue.Texture2D)
        settings = texture_settings(textures[name])
        for key, value in settings.items():
            tex.set_editor_property(key, value)
        sj.validate_editor_readback(tex, settings=settings)
        save(tex)
    ue.log(f'[SJ] Imported {len(tasks)} changed textures')


def reflected_fbx(source):
    # FBX SDK reflects Y even with Convert Scene off. Invert once at the
    # identity Model template, leaving the staged file and actor scale intact.
    raw = source.read_bytes()
    scale = b'Lcl ScalingS\x00\x00\x00\x00S\x01\x00\x00\x00A'
    unit = b'D' + struct.pack('<d', 1.0)
    if raw.count(b'Lcl Scaling') != 2 or raw.count(scale + unit * 3) != 1:
        raise ValueError(f'{source.name}: expected one identity scale template')
    return raw.replace(scale + unit * 3, scale + unit + b'D' + struct.pack('<d', -1.0) + unit)


def city_fbx(source):
    target = ROOT / 'Saved/ShuangjinImport' / source.name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(reflected_fbx(source))
    return target


def box_from_corners(points):
    """Recover orthogonal edges; never replace pitched stair boxes by their AABB."""
    if len(points) != 8:
        raise ValueError('UBX must have eight corners')
    origin = points[0]
    vectors = [tuple(v-o for v,o in zip(p, origin)) for p in points[1:]]
    for axes in itertools.combinations(vectors, 3):
        sizes = [math.hypot(*a) for a in axes]
        if min(sizes) <= 0 or any(abs(sum(x*y for x,y in zip(a,b))) > .0005 * math.hypot(*a) * math.hypot(*b)
                                  for a,b in itertools.combinations(axes,2)):
            continue
        corners = [tuple(o+a*i+b*j+c*k for o,a,b,c in zip(origin,*axes))
                   for i,j,k in itertools.product((0,1),repeat=3)]
        if all(min(math.dist(p,c) for c in corners) < .002 for p in points):
            return tuple(sum(a)/8 for a in zip(*points)), axes, sizes
    raise ValueError(f'Non-rectangular UBX: {points}')


def geometry(row):
    raw = import_source(row['mesh']).read_bytes()
    nodes = legacy._parse_fbx_nodes(raw, 27, len(raw), struct.unpack_from('<I', raw, 23)[0])
    hulls, sockets = [], {}
    prefix = 'SOCKET_'+row['id']+'_'
    for obj in next(n for n in nodes if n.name == 'Objects').children:
        if obj.name not in ('Geometry', 'Model'):
            continue
        name = obj.props[1].split('\0')[0]
        if obj.name == 'Model' and name.startswith(prefix):
            sockets[name[len(prefix):]] = next((p.props[4:7] for n in obj.children if n.name == 'Properties70'
                                                for p in n.children if p.props[0] == 'Lcl Translation'), (0,0,0))
        elif obj.name == 'Geometry':
            coords = next(n.props[0] for n in obj.children if n.name == 'Vertices')
            points = list(zip(*[iter(coords)] * 3))
            kind = name.split('_')[0]
            if kind in legacy._PRIMITIVES:
                hulls.append((kind, points))
            else:
                check_bounds(row, legacy._envelope(points))
    if {k for k,_ in hulls} != (set() if row['collision']=='none' else {row['collision']}):
        raise ValueError(f"{row['id']}: collision type mismatch")
    if sockets.keys() != row['sockets'].keys() or any(math.dist(p, row['sockets'][k])>1 for k,p in sockets.items()):
        raise ValueError(f"{row['id']}: staged sockets differ")
    return hulls, sockets


def check_bounds(row, axes):
    for i, (lo, hi) in enumerate(axes):
        target = row['spanCm'][i]
        tolerance = max(1., target*.01)
        error = max(abs(hi-lo-target), abs(lo-row['boundsCm'][i]), abs(hi-row['boundsCm'][i+3]))
        if not math.isfinite(error) or error > tolerance or (target == 0 and max(abs(lo),abs(hi)) > .01):
            raise ValueError(f"{row['id']}: {'xyz'[i]} [{lo},{hi}] vs {row['boundsCm']}")


def import_boxes(mesh, hulls):
    # 5.8 AddBoxGeomFromTris rejects thin/rotated UBX planes on this kit.
    boxes = []
    for _, points in hulls:
        center, axes, sizes = box_from_corners(points)
        box = ue.KBoxElem()
        box.set_editor_property('center', ue.Vector(*center))
        box.set_editor_property('rotation', ue.MathLibrary.make_rot_from_xy(ue.Vector(*axes[0]), ue.Vector(*axes[1])))
        for key, size in zip('xyz', sizes):
            box.set_editor_property(key, size)
        boxes.append(box)
    body = mesh.get_editor_property('body_setup')
    agg = body.get_editor_property('agg_geom')
    agg.set_editor_property('box_elems', boxes)
    body.set_editor_property('agg_geom', agg)


def import_sockets(mesh, sockets):
    # Legacy FBX keeps the mesh name prefix on SOCKET_ helpers. Canonical
    # names are local to this mesh. Use the validated staged translations.
    for name, pos in sockets.items():
        socket = mesh.find_socket(name) or mesh.find_socket(mesh.get_name()+'_'+name)
        new = not socket
        if new:
            socket = ue.new_object(ue.StaticMeshSocket, outer=mesh)
        socket.set_editor_property('socket_name', name)
        socket.set_editor_property('relative_location', ue.Vector(*pos))
        socket.set_editor_property('relative_rotation', ue.Rotator())
        socket.set_editor_property('relative_scale', ue.Vector(1,1,1))
        if new:
            mesh.add_socket(socket)


def profile(row):
    if row['pivot'] == 'Waterline' or row['collision'] == 'none':
        return 'NoCollision'
    return 'MurimDoorLeaf' if row['id'].startswith('SM_Door_') else 'BlockAll'


def read_lod(mesh, index, scratch, *, source=False):
    """Read a built buffer (or Nanite source) in cm, retaining asset material IDs."""
    kind = ue.GeometryScriptLODType.SOURCE_MODEL if source else ue.GeometryScriptLODType.RENDER_DATA
    request = ue.GeometryScriptMeshReadLOD(lod_type=kind, lod_index=index)
    scratch.reset()
    data, result = ue.GeometryScript_AssetUtils.copy_mesh_from_static_mesh_v2(
        mesh, scratch, ue.GeometryScriptCopyMeshFromAssetOptions(), request, False)
    if result != ue.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError(f'{mesh.get_name()}: cannot read render LOD{index}')
    return ue.GeometryScript_MeshQueries.get_mesh_bounding_box(data)


def check_mesh(mesh, item, nanite, row, hulls, *, before_binding=False):
    editor = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem)
    mesh.get_num_vertices(0)
    # UE's aggregate can already include a protruding auto-LOD at import.
    # Validate LOD0 independently, then enforce the union again after binding.
    if before_binding:
        scratch = ue.DynamicMesh()
        box = read_lod(mesh, 0, scratch, source=nanite)
        scratch.reset()
    else:
        box = mesh.get_bounding_box()
    check_bounds(row, zip(box.min.to_tuple(), box.max.to_tuple()))
    name = mesh.get_name()
    slots = list(legacy.get_static_mesh_slot_names(mesh))
    if sorted(slots) != sorted(row['slots']) or len(slots)>item.model_rule.max_materials:
        raise ValueError(f'{name}: invalid material slots {slots}')
    if editor.get_nanite_settings(mesh).enabled != nanite:
        raise ValueError(f'{name}: Nanite mismatch')
    body = mesh.get_editor_property('body_setup').get_editor_property('default_instance')
    if str(body.get_editor_property('collision_profile_name')) != profile(row):
        raise ValueError(f'{name}: expected collision profile {profile(row)}')
    if hulls:
        legacy._verify_collision(mesh, editor, [(k, legacy._envelope(p)) for k,p in hulls])
    elif editor.get_simple_collision_count(mesh) or editor.get_convex_collision_count(mesh):
        raise ValueError(f'{name}: unexpected collision')
    if not nanite and row['pivot'] != 'World' and editor.get_lod_count(mesh) != 3:
        raise ValueError(f'{name}: missing authored LOD reductions')
    for key, pos in row['sockets'].items():
        socket = mesh.find_socket(key)
        if not socket or math.dist(socket.get_editor_property('relative_location').to_tuple(), pos)>1:
            raise ValueError(f'{name}: missing or displaced socket {key}')
    ue.log(f'[SJ] {name}: XYZ OK hulls={len(hulls)} sockets={len(row["sockets"])} Nanite={nanite}')


def configure_lods(editor, mesh, row):
    opts = ue.StaticMeshReductionOptions()
    opts.auto_compute_lod_screen_size = False
    distance = 1200 if row['artId']=='ART-024' else 600
    size = min(.5, math.hypot(*row['spanCm']) / (distance*2))
    tiers = []
    for fraction, screen in ((1.,1.), (.49,size), (.19,size*.4)):
        tier = ue.StaticMeshReductionSettings()
        tier.percent_triangles, tier.screen_size = fraction, screen
        tiers.append(tier)
    opts.reduction_settings = tiers
    editor.set_lods(mesh, opts)


def import_mesh(name, item, nanite, row):
    source = import_source(item.rel_path)
    hulls, sockets = geometry(row)
    path = f'{item.ue_package_dir}/{name}'
    if ue.EditorAssetLibrary.does_asset_exist(path) and not legacy._clear_stale_mesh_for_fresh_import(path):
        raise RuntimeError(f'{path}: cannot replace loaded mesh; start on Template_Default')
    task = task_for(item, city_fbx(source))
    spec = legacy.MeshSpec(item.rel_path, item.ue_package_dir, item.model_rule.height_m, nanite)
    opts = legacy._build_fbx_import_options(spec, defer_nanite=True)
    opts.static_mesh_import_data.set_editor_property('convert_scene', False)
    opts.static_mesh_import_data.set_editor_property('import_uniform_scale', 1.0)
    opts.static_mesh_import_data.set_editor_property('normal_import_method', ue.FBXNormalImportMethod.FBXNIM_COMPUTE_NORMALS)
    task.options = opts
    ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    mesh = result(task, ue.StaticMesh)
    editor = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem)
    if row['collision'] == 'UBX':
        import_boxes(mesh, hulls)
    import_sockets(mesh, sockets)
    if not nanite and row['pivot'] != 'World':
        configure_lods(editor, mesh, row)
    legacy._enforce_lod_build_settings(editor, mesh, False, float(bool(hulls)))
    settings = editor.get_nanite_settings(mesh)
    settings.enabled = nanite
    if nanite:
        settings.set_editor_property('max_edge_length_factor', 1.)
        settings.set_editor_property('fallback_relative_error', 0.)
    editor.set_nanite_settings(mesh, settings, apply_changes=True)
    legacy._configure_collision_profile(mesh, profile(row))
    check_mesh(mesh, item, nanite, row, hulls, before_binding=True)
    save(mesh)


def resume_mesh(name, item, nanite, row):
    """Resume an interrupted run in the same disposable mirror, never across changed inputs."""
    package = ROOT/'Content'/item.ue_package_dir.removeprefix('/Game/')/(name+'.uasset')
    source = import_source(item.rel_path)
    intermediate = ROOT/'Saved/ShuangjinImport'/source.name
    if not package.is_file() or not intermediate.is_file():
        return False
    start = (AUDIT/'protected.json').stat().st_mtime_ns
    if not start <= intermediate.stat().st_mtime_ns <= package.stat().st_mtime_ns:
        return False
    if source.stat().st_mtime_ns > start:
        raise ValueError(f'Input changed during import: {source.name}')
    if reflected_fbx(source) != intermediate.read_bytes():
        raise ValueError(f'Stale import intermediate: {name}')
    asset = ue.EditorAssetLibrary.load_asset(item.ue_package_dir+'/'+name)
    hulls,_ = geometry(row)
    check_mesh(asset, item, nanite, row, hulls, before_binding=True)
    return True


def check_imports(textures, meshes):
    """Fresh-process readback, including any packages retained by a delta import."""
    for name,item in textures.items():
        tex = ue.EditorAssetLibrary.load_asset(item.ue_package_dir+'/'+name)
        if not isinstance(tex,ue.Texture2D):
            raise RuntimeError(f'Missing texture: {name}')
        if changed_texture(name):
            sj.validate_editor_readback(tex,settings=texture_settings(item))
            if not source_matches(name,item):
                raise ValueError(f'Stale texture: {name}')
    for name,(item,_,_) in meshes.items():
        if not source_matches(name,item):
            raise ValueError(f'Stale mesh: {name}')
    ue.log(f'[SJ] Import sources verified: {len(meshes)} meshes, {sum(map(changed_texture,textures))} textures')


def check_windows(meshes):
    path = CITY+'Architecture/MI_SJ_WindowGlow_LatticeClamp'
    mi = ue.EditorAssetLibrary.load_asset(path)
    if not mi or mi.get_editor_property('parent') != ue.EditorAssetLibrary.load_asset('/Game/Core/M_MurimWindowGlow'):
        raise ValueError('Missing window glow master or instance')
    count = 0
    for name,(item,_,row) in meshes.items():
        if row['category']=='Kit' or name.endswith('_Ext'):
            mesh = ue.EditorAssetLibrary.load_asset(item.ue_package_dir+'/'+name)
            slots = list(legacy.get_static_mesh_slot_names(mesh))
            if slots.count('LatticeClamp')!=1 or mesh.get_material(slots.index('LatticeClamp'))!=mi:
                raise ValueError(f'{name}: incorrect window binding')
            count += 1
    if count!=56:
        raise ValueError('Incomplete window bindings')
    ue.log(f'[SJ] LatticeClamp -> MI_SJ_WindowGlow_LatticeClamp: {count}/56')


def make_grid():
    boxes, indices, offsets = [], [], [0]
    cells = [[] for _ in range(64*72)]
    def index(x, origin, n):
        return min(n-1,max(0,(x-origin)//800))
    for i,r in enumerate(sorted(sj.load_layout()['Cover'],key=lambda c:c['id'])):
        x,y,z,u,v,w = r['boxCm']
        boxes.extend((ue.Vector4(x,y,u,v),ue.Vector4(z,w,0,0)))
        for j in range(index(y,-28800,72),index(v,-28800,72)+1):
            for k in range(index(x,-26400,64),index(u,-26400,64)+1):
                cells[64*j+k].append(i)
    for cell in cells:
        if len(cell)>32:
            raise ValueError('Cover grid overflow')
        indices.extend(cell)
        offsets.append(len(indices))
    return boxes,offsets,indices


def check_placements(meshes):
    layout = sj.load_layout()
    districts = layout['DistrictById'] | {f'D{d}': d for d in range(1, 7)}
    placed, seen = set(), set()
    for district in range(1, 7):
        rows = sj.read_table(STAGE/f'Placement_D{district}.json')
        parents = {r['id']: r['supportId'] for r in rows}
        if seen.intersection(parents):
            raise ValueError(f'D{district}: duplicate instance ID across districts')
        seen.update(parents)
        for row in rows:
            key = row['id']
            if districts.get(row['ownerId']) != district:
                raise ValueError(f'{key}: unknown or cross-district owner')
            chain = set()
            while key != 'Ground':
                if key in chain or key not in parents:
                    raise ValueError(f'{key}: cyclic or missing support')
                chain.add(key)
                key = parents[key]
            placed.add(row['variant'])
    if placed != meshes.keys():
        raise ValueError('Resolve and lint the complete placement before import')


def axes(box):
    return tuple(zip(box.min.to_tuple(), box.max.to_tuple()))


def pin_silhouette(data, reduced, original):
    """Pin QEM's outermost rings back to the six LOD0 support planes.

    Attenuate inward, keeping the interior stationary and the mapping strictly
    monotonic (no collapsed triangles). Coincident UV splits move together;
    topology, vertex colours, sockets, collision and LOD0 are untouched.
    """
    _, positions, gaps = ue.GeometryScript_MeshQueries.get_all_vertex_positions(data, False)
    if gaps:
        raise ValueError('Noncompact render buffer')
    points = list(ue.GeometryScript_List.convert_vector_list_to_array(positions))
    for axis, (lo, hi), (left, right) in zip('xyz', axes(reduced), axes(original)):
        if hi <= lo or right <= left:
            raise ValueError(f'Degenerate reduction on {axis}')
        # Ease an overshoot back over at least twice the lost support depth.
        band = min((hi-lo)*.5, max((hi-lo)*.08, 2*abs(lo-left), 2*abs(hi-right)))
        for p in points:
            v = getattr(p, axis)
            if 2*max(left-lo, hi-right) >= hi-lo:
                # Very thin relief with no stationary interior left. Interpolate
                # between supports instead of folding the two bands over.
                setattr(p, axis, left+(v-lo)*(right-left)/(hi-lo))
            elif v < lo+band:
                setattr(p, axis, v+(left-lo)*(1-(v-lo)/band))
            elif v > hi-band:
                setattr(p, axis, v+(right-hi)*(1-(hi-v)/band))
    vectors = ue.GeometryScript_List.convert_array_to_vector_list(points)
    ue.GeometryScript_MeshEdits.set_all_mesh_vertex_positions(data, vectors)


def face_normal(face):
    a, b, c = face
    x,y,z = (u-v for u,v in zip(b,a))
    i,j,k = (u-v for u,v in zip(c,a))
    return y*k-z*j, z*i-x*k, x*j-y*i


def collapse_cost(faces, start, end, supports):
    """Prefer short edges at shallow angles. Never flip a surviving face."""
    loss = 0.
    for face in faces:
        if end in face:
            continue
        old = face_normal(face)
        new = face_normal([end if v==start else v for v in face])
        dot = sum(a*b for a,b in zip(old,new))
        if dot <= 0.:
            return math.inf
        loss += math.hypot(*old)-dot/math.hypot(*new)
    # Penalize losing a silhouette plane, including the base of the support.
    penalty = sum(a in bounds and a!=b for a,b,bounds in zip(start,end,supports))
    return (1+8*penalty)*(math.dist(start,end)**2+loss)


def reduce_small_mesh(data, limit):
    """Finish the engine's 64-triangle minimum on tiny rigid props only.

    Move coincident wedges together but never weld their UV/normal seams.
    Collapse existing edges, not spatial neighbours across an opening.
    """
    query = ue.GeometryScript_MeshQueries
    _, positions, gaps = query.get_all_vertex_positions(data, False)
    if gaps or data.get_triangle_count() > 64:
        raise ValueError('Expected compact small-mesh reduction')
    points = [v.to_tuple() for v in ue.GeometryScript_List.convert_vector_list_to_array(positions)]
    faces = {}
    for i in range(data.get_triangle_count()):
        ids, valid = query.get_triangle_indices(data, i)
        if not valid:
            raise ValueError('Missing render triangle')
        faces[i] = (ids.x, ids.y, ids.z)
    while len(faces) > limit:
        supports = [(min(v),max(v)) for v in zip(*points)]
        fans = {}
        for indices in faces.values():
            face = tuple(points[i] for i in indices)
            for p in face:
                fans.setdefault(p, []).append(face)
        cost, start, end = min((collapse_cost(fan,p,q,supports),p,q) for p,fan in fans.items()
                               for q in {v for face in fan for v in face if v!=p})
        if not math.isfinite(cost):
            raise ValueError('No non-inverting edge contraction')
        points = [end if v==start else v for v in points]
        for key, indices in list(faces.items()):
            if len({points[i] for i in indices}) < 3:
                ue.GeometryScript_MeshEdits.delete_triangle_from_mesh(data, key)
                del faces[key]
    vectors = ue.GeometryScript_List.convert_array_to_vector_list([ue.Vector(*v) for v in points])
    ue.GeometryScript_MeshEdits.set_all_mesh_vertex_positions(data, vectors)
    ue.GeometryScript_MeshRepair.remove_unused_vertices(data)
    ue.GeometryScript_MeshRepair.compact_mesh(data)
    return query.get_mesh_bounding_box(data)


def bake_lod(mesh, index, data):
    # Use material IDs, not section indices: a reduced LOD may omit a section.
    opts = ue.GeometryScriptCopyMeshToAssetOptions(emit_transaction=False, enable_recompute_tangents=True)
    target = ue.GeometryScriptMeshWriteLOD(lod_index=index)
    _, result = ue.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(data, mesh, opts, target, False)
    if result != ue.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError(f'{mesh.get_name()}: failed to write LOD{index}')
    editor = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem)
    settings = editor.get_lod_reduction_settings(mesh, index)
    if settings.percent_triangles != 1. or settings.base_lod_model != index or settings.welding_threshold:
        settings.base_lod_model = index
        settings.percent_triangles = 1.
        settings.welding_threshold = 0.
        editor.set_lod_reduction_settings(mesh, index, settings)


def verify_nanite(mesh, row, scratch, repair):
    # UE exposes the Nanite fallback as render LOD0. Independently verify
    # the unreduced source, then constrain fallback edges if necessary.
    check_bounds(row, axes(read_lod(mesh, 0, scratch, source=True)))
    def check_fallback():
        check_bounds(row, axes(read_lod(mesh, 0, scratch)))
        check_bounds(row, axes(mesh.get_bounding_box()))
    try:
        check_fallback()
    except ValueError:
        if not repair:
            raise
        # Auto can discard the ends of rafters even with RelativeError=0.
        # Retain full triangles only on actual failures; keep Nanite enabled.
        editor = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem)
        settings = editor.get_nanite_settings(mesh)
        settings.set_editor_property('fallback_target', ue.NaniteFallbackTarget.PERCENT_TRIANGLES)
        settings.set_editor_property('fallback_percent_triangles', 1.)
        editor.set_nanite_settings(mesh, settings, apply_changes=True)
        check_fallback()
        save(mesh)
        ue.log(f"[SJ] Full Nanite fallback: {row['id']}")


def tune_reduction(mesh, row, nanite, scratch, repair):
    """Read built buffers, not the union across LODs reported by StaticMesh."""
    full = mesh.get_num_triangles(0)
    if nanite:
        return verify_nanite(mesh, row, scratch, repair)
    original = read_lod(mesh, 0, scratch)
    check_bounds(row, axes(original))
    if row['pivot'] == 'World':
        return
    changed = False
    envelope = axes(original)
    for index, cap in ((1, .5), (2, .2)):
        reduced = read_lod(mesh, index, scratch)
        over_limit = mesh.get_num_triangles(index) > full*cap
        try:
            check_bounds(row, axes(reduced))
            combined = [(min(a,c), max(b,d)) for (a,b),(c,d) in zip(envelope, axes(reduced))]
            check_bounds(row, combined)
            outside = False
        except ValueError:
            if not repair:
                raise
            outside = True
        if repair and (outside or over_limit):
            if over_limit:
                reduced = reduce_small_mesh(scratch, int(full*cap))
            pin_silhouette(scratch, reduced, original)
            bake_lod(mesh, index, scratch)
            actual = read_lod(mesh, index, scratch)
            check_bounds(row, axes(actual))
            changed = True
        else:
            envelope = combined
        count = mesh.get_num_triangles(index)
        if not 0 < count <= full*cap:
            raise ValueError(f"{row['id']} LOD{index}: {count}/{full} exceeds {cap}")
    check_bounds(row, axes(mesh.get_bounding_box()))
    if changed:
        save(mesh)
        ue.log(f"[SJ] Constrained LODs: {row['id']}")


def main():
    begin_editor_step()
    textures, meshes = manifest()
    check_placements(meshes)
    resume = '-SJResumeImport' in ue.SystemLibrary.get_command_line()
    protected_hashes(start=not resume)
    ue.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.FBX 0')
    gc.collect()
    ue.SystemLibrary.collect_garbage()
    delta = '-SJDeltaImport' in ue.SystemLibrary.get_command_line()
    import_textures(textures, delta or resume)
    count = 0
    for name, spec in sorted(meshes.items()):
        if delta and source_matches(name, spec[0]):
            continue
        if not resume or not resume_mesh(name, *spec):
            import_mesh(name, *spec)
            count += 1
    protected_hashes()
    ue.log(f'[SJ] Batch import complete: {count} meshes imported, {len(meshes)-count} retained')


if __name__ == '__main__':
    if ue:
        main()
    elif sys.argv[1:] == ['--resolve-plan']:
        resolve_plan()
    elif sys.argv[1:] == ['--lint-refits']:
        lint_refits()
    else:
        raise SystemExit('Use --resolve-plan or --lint-refits outside Unreal Editor')
