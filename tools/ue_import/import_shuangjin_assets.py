"""SJ022: resolve district shards with project Python, lint, then import on Template_Default.

The expanded contract is authoritative. Never run the valley batch, or infer the
required asset set from the contents of an existing Content or Staging tree.

Use -SJDeltaImport for unchanged stock or -SJResumeImport after an interruption.
Use -SJCitySurfaces on all editor steps for isolated city rebuilds without Core
ownership. The isolated shader family and dry map live in /Game/Materials/Shuangjin;
the canonical /Game/Core dry texture must be refreshed separately by its owner.
All geometry including the waterfront comes directly from the linted v3 staging tree.
"""
from __future__ import annotations

from dataclasses import replace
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
from regions.shuangjin.d1.wharf_rigging import YARD_STRINGS
from gates.art_quality_gate import parse_art_contract

ue = legacy.unreal
CITY = '/Game/Environment/Shuangjin/'
DRY = 'T_Shuangjin_Mask_InteriorDry'
CONTACT = 'T_Shuangjin_ContactMap'
STAGE = ROOT / 'Staging/City'
MOTION = CITY + 'Motion/'
# REM1 owns the city but not /Game/Core. Opt in consistently at import,
# graph build, assembly and preview; leave shared project ABI assets intact.
CITY_SURFACES = bool(ue and '-SJCitySurfaces' in ue.SystemLibrary.get_command_line())
MASTER_ROOT = '/Game/Materials/Shuangjin/' if CITY_SURFACES else '/Game/Core/'
DRY_PATH = MASTER_ROOT + DRY
FACING_REVISION = 'OutwardV1'
WINDOW_MESH_COUNT = 89  # 81 kit shells and eight landmark exteriors
AUDIT = ROOT / 'Saved/Previews/ARCH-009'
SPEC = ROOT / 'docs/specs/v0.2.16-technical-spec.md'
PROTECTED = ('LanternWard', 'YunchuanDeltaHorizon', 'MI_Ground_Meadow')
MASTERS = ('Architecture', 'CoastalBank', 'Fixture', 'InteriorProp', 'LanternEmissive', 'RoofTile',
           'ShuangjinLandscape', 'StreetFabric', 'WindowGlow')


def manifest():
    text = SPEC.read_text(encoding='utf-8')
    rules = parse_art_contract(text).deliverables
    stock = sj.load_catalog()
    catalog = sj.build_catalog(sj.load_layout())
    if stock != catalog:
        raise ValueError('Stale SJ022 catalog or socket changes')
    textures, meshes = {}, {}
    if len(rules) != sj.EXPECTED_ART_RULES or len({r.rel_path for r in rules}) != sj.EXPECTED_ART_RULES:
        raise ValueError('Incomplete SJ0221 expansion')
    for item in rules:
        if item.font_rule:
            fonts = sorted(p.stem for p in (ROOT/item.rel_path).iterdir() if p.suffix in item.font_rule.allowed_exts)
            if fonts != ['MurimBody', 'MurimDisplay']:
                raise ValueError(f'Unexpected font set: {fonts}')
            continue
        with (ROOT/item.rel_path).open('rb') as stream:
            prefix = stream.read(42)
            if not prefix or prefix.startswith(b'version https://git-lfs'):
                raise ValueError(f'Empty or unhydrated input: {item.rel_path}')
        stem = Path(item.filename).stem
        if not (item.ue_package_dir.startswith(CITY) or stem == DRY) or any(k in stem for k in PROTECTED):
            continue
        if stem in textures or stem in meshes:
            raise ValueError(f'Duplicate city output {stem}')
        if item.texture_rule:
            if stem == DRY and CITY_SURFACES:
                # Companion shelter map for the isolated city master set.
                # The shared /Game/Core mask still requires a Core-owned sync.
                item = replace(item, ue_package_dir=MASTER_ROOT.rstrip('/'))
            textures[stem] = item
        else:
            row = catalog[stem]
            if row['mesh'] != item.rel_path or not item.model_rule.max_span_xyz_m:
                raise ValueError(f'Unexpected mesh rule: {stem}')
            nanite = (row['artId'] in ('ART-020', 'ART-022', 'ART-023', 'ART-025', 'ART-033')
                      and row['category'] != 'OverheadSpan')
            meshes[stem] = (item, nanite, row)
    if len(textures) != 118 or len(meshes) != sj.EXPECTED_MODELS or meshes.keys() != catalog.keys():
        raise ValueError(f'Incomplete city: {len(textures)} textures, {len(meshes)} meshes')
    return textures, meshes


def changed_texture(name):
    return name.startswith(('T_SJ_', 'T_Arch_TimberWeathered_', 'T_Arch_RoofClayTile_', 'T_Shuangjin_'))


def angle(yaw):
    return (yaw + 180) % 360 - 180


def motion_tags(row):
    category = row['category']
    if row.get('fabric'):
        if category == 'QuayShop':
            return ['M02', 'W09'] if row['id'].endswith('_12') else ['M03', 'W09', 'W07']
        if category == 'Quayside':
            return (['M01', 'W09'] if row['id'].endswith('_01')
                    else ['M03', 'W09', 'W07'])
        if category == 'Shipyard':
            # Only the two pennants and the sailmaker's awning take wind.
            return (['M01', 'W09'] if row['id'].endswith('_02')
                    else ['M03', 'W09', 'W07'])
        if category in ('Junk', 'Merchant'):
            return ['M06', 'M07', 'M08']
        # The sail is drying on shore. Only its cloth takes the laundry
        # wind response, with no phase or buoyancy from a moored vessel.
        motion = {'Sign': 'M01', 'Domestic': 'M02', 'Freight': 'M02',
                  'Stall': 'M03', 'LanternGarland': 'M04',
                  'OverheadSpan': 'M15', 'Goods': 'M16'}[category]
        return [motion, 'W09'] + (['W07'] if category in ('OverheadSpan', 'Stall') else [])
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


# Surveyed light runs over the two stepped shopping streets. Keep the
# named strings and their rhythm, with shorter drops between opposing
# galleries. Values are stock span in cm, transverse adjustment along
# the cord, and advance along the street. Step clear of the three
# covered arcades and bring the first span back from the gate crown.
D4_STRINGS = {
    'LNK_D4_LanternStreetWest': {
        (0,1):(640,86,-82), (0,2):(760,-144,0),
        (2,6):(640,85,0), (3,1):(760,-106,-100),
        (3,2):(640,-84,0), (3,4):(760,144,-366),
        (3,5):(640,-82,0), (4,1):(760,-148,0),
    },
    'LNK_D4_TeahouseRidgeLane': {
        (0,0):(640,105,0), (0,2):(760,-144,0), (0,5):(760,156,0),
        (1,1):(880,0,173), (1,3):(760,149,0),
        (1,4):(640,-38,-190), (1,5):(640,-110,0),
        (2,1):(640,-105,0), (2,5):(640,80,0), (2,6):(880,0,250),
        (3,1):(760,0,145), (3,3):(640,105,0),
        (3,5):(760,-136,0), (3,8):(880,0,180),
    },
}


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
        if variant in sj.CREST_TEA:
            source = stock['sockets']['Steam']
            record['steamSourceCm'] = sj.transform_cm(source, record['locationCm'], record['yawDeg'])
            record['motionIds'].append('M11')
            record['sourceId'] = key
        self.rows[key] = record
        self.districts[district].append(record)
        return record

    def infrastructure(self):
        for d in self.districts:
            links = [r for r in self.layout['Links'] if r['ownerId'] == f'D{d}']
            self.add(d, f'Street_D{d}', f'D{d}', f'SM_Street_D{d}_Connections', (0, 0, 0), 0,
                     connectors=[r['id'] for r in links])
        # D2 hub flags are level by course. Seat each pair of trestles at
        # the lower of its two actual street-mesh bearings (cm, H16 grid).
        from build_shuangjin_scenes import BAZAAR_SHADES
        shade_beds = {key:(dx,z) for key,dx,_,z in BAZAAR_SHADES}
        for part in self.layout['Connectives']:
            key = part['id']
            d = self.layout['DistrictById'][key]
            center = part['centerCm']
            dx,z = shade_beds.get(key,(0,center[2]))
            self.add(d, key, key, part['design'], center, part['yawDeg'], (dx,0,z-center[2]),
                     support=f'Street_D{d}', connectors=(part['linkId'],), layer='Connective')
        # Leave daylight between the eastern headers (125 + 142.5 cm).
        for index,(_,_,x,z) in enumerate(BAZAAR_SHADES,1):
            self.add(2,f'Bazaar_Shade_{index}','D2','SM_Conn_OverheadSpan_02',
                     (x,140,z),180,layer='Connective',support='Street_D2',
                     connectors=('LNK_D2_BazaarCenterLane',))
        gate = self.rows['CONN_D6_006']
        self.add(6,'Shrine_OfferingSteps','D6','SM_Conn_MasonryRetain_06',gate['locationCm'],
                 gate['yawDeg'],(538,0,0),layer='Connective',support='Street_D6',
                 connectors=('LNK_D6_ShrineProcession',))
        # Reuse the D2 curb on the planted shelf opposite the arcade. Its
        # bearing is the exact H16 quantization of the 3.48 m bed minus 5 cm.
        self.add(2, 'SouthCanal_Pit', 'D2', 'SM_Conn_MasonryRetain_08',
                 (*sj.CANAL_BED_CM, round(3.43*128)*100/128), 0, layer='Connective',
                 support='Street_D2', connectors=('LNK_Canal_South',))
        self.garlands()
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

    def garlands(self):
        # The suspension axis is local X; run across the lane, not down it.
        for link in self.layout['Links']:
            if link['kind'] not in ('street', 'alley', 'quay'):
                continue
            d = self.layout['DistrictById'][link['id']]
            if d not in (1, 2, 4):
                continue
            spans = [r for r in self.catalog.values() if r['category']=='LanternGarland'
                     and r['spanCm'][0] >= link['widthCm']]
            for i, (a,b) in enumerate(itertools.pairwise(link['pointsCm'])):
                yaw = math.degrees(math.atan2(b[1]-a[1], b[0]-a[0])) + 90
                count = max(1, round(math.dist(a,b)/(870 if d==4 else 2300)))
                for j in range(count):
                    span = spans[(i+j)%len(spans)]
                    key = f"{link['id']}_Arc_{i}_{j}"
                    # Carry these two spans along the street toward the
                    # ridge ends, outside the air links at 034 and 046.
                    shift = .17 if key in sj.LANTERN_RIDGES else 0
                    center = [round(p+(q-p)*(j+.5+shift)/count) for p,q in zip(a,b)]
                    stations = YARD_STRINGS if d==1 else D4_STRINGS
                    station = stations.get(link['id'],{}).get((i,j))
                    if link['id'] in sj.WHARF_ROADS and station is None:
                        continue
                    if station:
                        length,lateral,advance = station
                        span = next(s for s in spans if s['spanCm'][0]==length)
                        center = sj.transform_cm((lateral,-advance,0),center,yaw)
                    center[2] += max(480, link['headroomMinCm']+span['spanCm'][2]+40)
                    self.add(d, key, link['id'], span['id'], center, yaw, layer='Fixture',
                             connectors=('Left','Right',link['id']))

    def _is_additive_d2_lot(self, lot):
        return (self.layout['DistrictById'][lot['id']] == 2
                and lot['kind'] == 'Modular'
                and int(lot['id'][-3:]) >= 82)

    def _is_additive_d5_lot(self, lot):
        return (self.layout['DistrictById'][lot['id']] == 5
                and lot['kind'] == 'Modular'
                and int(lot['id'][-3:]) >= 93)

    def _is_additive_v0214_lot(self, lot):
        if lot['kind'] != 'Modular':
            return False
        d = self.layout['DistrictById'][lot['id']]
        num = int(lot['id'][-3:])
        return num >= {1: 54, 2: 98, 3: 37, 4: 53, 5: 111, 6: 20}[d]

    def _is_additive_v0216_lot(self, lot):
        return (self.layout['DistrictById'][lot['id']] == 3
                and lot['kind'] == 'Modular'
                and int(lot['id'][-3:]) >= 51)

    def buildings(self, grade):
        from build_shuangjin_kits import door_mount
        from regions.shuangjin.d5.weaver_rooms import BANNERS
        from regions.shuangjin.d6.crest import WORK_BAYS
        reserved = {f'SM_Trade_Sign_{n:02}' for n, _, _ in sj.RIM_FITTINGS.values()}
        reserved.update(f'SM_Trade_Sign_{n:02}' for n in sj.COURT_BOARDS.values())
        reserved.update(key for key, _ in sj.FITTED_SIGNS.values())
        signs = [k for k, v in self.catalog.items() if v['category'] == 'Sign' and k not in reserved]
        ordered_lots = sorted(
            self.lots.items(),
            key=lambda pair: (
                pair[0] in sj.WHARF_LOTS,
                pair[0] in sj.SHIPYARD_LOTS,
                pair[0] in sj.CARTWAY_SHOPS,
                self._is_additive_v0216_lot(pair[1]),
                self._is_additive_v0214_lot(pair[1]),
                self._is_additive_d5_lot(pair[1]),
                self._is_additive_d2_lot(pair[1]),
            ),
        )
        for key, lot in ordered_lots:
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
            if lot['storefrontFrame']:
                self.add(d, key+'_Front', key, lot['storefrontFrame'], xyz, yaw,
                         self.catalog[design]['sockets']['Storefront'], support=key,
                         layer='Storefront', connectors=('Storefront','Sill'))
            if any(s['buildingId'] == key and s['purpose'] == 'Kitchen' and s['floor'] == 0
                   for s in self.layout['Spaces']):
                shell['motionIds'].append('M10')
            # The registration beam underside is z=326, y=-half-26. Fit the
            # hanging stock between posts, never across the clear doorway.
            half = -lot['footprintCm'][0][1]
            inner = 210 if lot['storefrontFrame'] else 165
            gap = lot['footprintCm'][1][0] - 17 - inner
            bay = inner + gap/2
            # The D4 side bays have a separate pair of hanging
            # cleats. Seat the loop 6 mm into the timber.
            fitted = design in sj.LANTERN_SIDES
            top,back = 326,-26
            lamp_y = -58 if design in sj.DEEP_SHOPS else -26
            if fitted:
                width = lot['footprintCm'][1][0]
                bay,back = sj.lantern_mounts(width)
                top = sj.LANTERN_CLEAT_Z+.6
            cleats = sj.SHIPYARD_CLEATS if d==1 else sj.CARTWAY_CLEATS
            if design in cleats:
                bay,lamp_y = cleats[design]
                top = sj.LANTERN_CLEAT_Z+.6
            number = int(key[-3:])
            if key in sj.RIM_FITTINGS:
                # Keep the original trading signs in their assigned order.
                # Both fixtures on the new row bear on the actual timber.
                sign, (sx, sy, sz), (lx, ly, lz) = sj.RIM_FITTINGS[key]
                self.add(d, key+'_Lantern', key, f'SM_Light_StreetLantern_{1+number%6:02}', xyz, yaw,
                         (lx, -half+ly, lz), support=key, layer='Fixture')
                self.add(d, key+'_Sign', key, f'SM_Trade_Sign_{sign:02}', xyz, yaw,
                         (sx, -half+sy, sz), support=key, layer='Fixture')
                continue
            if key in sj.COURT_BOARDS:
                # The narrow painter's bay has a shorter lamp arm and a
                # curtain loop just inboard of the return at the party wall.
                if design == 'SM_Kit_D4_16':
                    lamp_y = -47
                    bay_shift = 6
                else:
                    bay_shift = 0
                self.add(d, key+'_Lantern', key, f'SM_Light_StreetLantern_{1+number%6:02}', xyz, yaw,
                         (bay, -half+lamp_y, top), support=key, layer='Fixture')
                self.add(d, key+'_Sign', key, f'SM_Trade_Sign_{sj.COURT_BOARDS[key]:02}', xyz, yaw,
                         (-bay+bay_shift, -half+back, top), support=key, layer='Fixture')
                continue
            if d != 5 or number % 3 == 0:
                self.add(d, key+'_Lantern', key, f'SM_Light_StreetLantern_{1+number%6:02}', xyz, yaw,
                         (bay, -half+lamp_y, top), support=key, layer='Fixture')
            if key in BANNERS:
                index, anchor = BANNERS[key]
                self.add(d, key+'_Silk', key, f'SM_Trade_SilkBanner_{index:02}', xyz, yaw,
                         anchor, support=key, layer='Fixture', connectors=('Suspension',))
            for name, index, offset, turn in WORK_BAYS.get(key, ()):
                sill = 'Sill_'+key
                origin = self.catalog['SM_Street_D6_Connections']['sockets'][sill]
                self.add(d, f'{key}_{name}', key, f'SM_Trade_CrestWork_{index:02}', origin, yaw,
                         offset, turn, support='Street_D6', layer='Functional', connectors=(sill, 'Support'))
            if design in sj.CREST_SIGNS:
                variant = sj.CREST_SIGNS[design][0]
                self.add(d, key+'_Sign', key, variant, xyz, yaw, self.catalog[design]['sockets']['TradeSign'],
                         support=key, layer='Fixture', connectors=('TradeSign', 'Suspension'))
            if d in (1, 2, 3, 4):
                variant = next((s for s in signs if self.catalog[s]['spanCm'][0]+32 <= gap), None)
                sign_id = key+'_Sign'
                if variant or sign_id in sj.FITTED_SIGNS:
                    if fitted and variant:
                        # Stand outside the sliding panel at 027. Leave
                        # space for the return jamb at both ends of 10.
                        edge = width-(37 if width<=330 else 24)
                        bay = min(bay,edge-self.catalog[variant]['spanCm'][0]/2)
                    # Retain the original rotation of stock at all later sites.
                    design, anchor = sj.FITTED_SIGNS.get(sign_id, (variant, (-bay, -half+back, top)))
                    if key in sj.WHARF_LOTS:
                        from regions.shuangjin.d1.shop_sites import board
                        design = board(key)
                        if self.catalog[design]['spanCm'][0]+32 > gap:
                            raise ValueError(f'{sign_id} does not fit between posts')
                    self.add(d, sign_id, key, design, xyz, yaw, anchor, support=key, layer='Fixture')
                    if variant:
                        signs.remove(variant)
                        signs.append(variant)
        for door in self.layout['Doors']:
            key, owner = door['doorId'], door['buildingId']
            mount, yaw = door_mount(door, self.layout['DoorsIndex']['variants'])
            self.add(self.layout['DistrictById'][key], key, owner, 'SM_Door_'+door['variant']+'_01',
                     mount, yaw, layer='Door', connectors=(door['from'], door['to']), hingeSign=door['hingeSign'])

    def floor_fixture(self, space, variant, door, furnishings, fixture_yaw=0):
        """Keep the front side bay clear of the ARCH-005 swing + camera envelope."""
        from build_shuangjin_interiors import envelope, overlaps, exclusion_boxes
        lot = self.lots[space['buildingId']]
        left, front, _, right, back, _ = [v-space['anchorCm'][i%3] for i,v in enumerate(space['clearBoxCm'])]
        blocked = [envelope(obj, self.catalog) for obj in furnishings]
        blocked.append((-120, front, 0, 120, back, 340))
        blocked.extend(exclusion_boxes(space, lot, furnishings))
        if lot['design'] in sj.DEEP_SHOPS:
            # Leave both faces of the serving counter accessible.
            # The hearth turns lengthwise at the end of the tasting rail.
            low = 52 if space['hasOpenFrontCounter'] else 112
            blocked.append((left,front,0,right,low,340))
            # At the painter's return the aisle runs from x=-40 to
            # x=160. Keep its lamp alongside the table on the far wall.
            east = 164 if lot['design']=='SM_Kit_D4_16' else 150
            blocked.append((left,low,0,east,back,340))
        if lot['design'] in sj.SHORT_COURTS and variant.startswith('SM_Light_HearthEmbers_'):
            # Seat the hearth beside the return under the high end.
            # Keep the whole depth of the working aisle behind the counter.
            blocked.append((100,front,0,right,back,340))
        if door:
            rule = self.layout['DoorsIndex']['variants'][door['variant']]
            half, slide = rule['clearWidthCm']/2, rule['slideDistanceCm']
            reach = half*2 if door['variant'] == 'SingleHinged' else half
            w = half + slide + 7 if slide else half + reach*.27 + 46
            y = lot['footprintCm'][0][1]
            blocked.append((-w, y, 0, w, y+(52 if slide else reach+46), 320))
        if lot['design'] in sj.CREST_HOUSES:
            from regions.shuangjin.d6.crest_rooms import LIGHTS
            design, offset = LIGHTS[space['id']]
            if variant != design:
                return None
            box = envelope(dict(variant=variant, offsetCm=offset, yawDeg=fixture_yaw), self.catalog)
            if any(overlaps(box, other) for other in blocked):
                return None
            return offset
        if lot['design']=='SM_Kit_D5_07' and variant.startswith('SM_Light_HearthEmbers_'):
            # Keep a clear tending space around the brazier. The east window
            # serves the kitchen and open counter. In the house with a bed
            # there, use the vacant back bay beside the stair instead.
            for offset in ((262, 81, 0), (-272, 264, 0)):
                box = envelope(dict(variant=variant, offsetCm=offset, yawDeg=fixture_yaw), self.catalog)
                x, y, z, u, v, h = box
                space_to_tend = (x-60, y-60, z, u+60, v+60, h+100)
                if not any(overlaps(space_to_tend, other) for other in blocked):
                    return offset
            return None
        width, depth, _ = self.catalog[variant]['spanCm']
        if fixture_yaw%180:
            width,depth = depth,width
        for y in range(math.ceil(front+depth/2)+4, math.floor(back-depth/2), 10):
            for x in range(math.ceil(left+width/2)+4, -120, 10):
                for side in (x,-x):
                    offset = (side, y, 0)
                    box = envelope(dict(variant=variant, offsetCm=offset, yawDeg=fixture_yaw), self.catalog)
                    if not any(overlaps(box, other) for other in blocked):
                        return offset
        return None

    def dressing(self):
        from build_shuangjin_interiors import furnished_rooms
        doors = {door['buildingId']: door for door in self.layout['Doors'] if door['doorId'].endswith('_Door_01')}
        lights = {'InteriorLamp': 0, 'HearthEmbers': 0}
        ordered_spaces = sorted(
            self.layout['Spaces'],
            key=lambda space: (
                # Keep previously issued hearth and floor lamp cycles.
                space['buildingId'] in sj.WHARF_LOTS,
                self.lots[space['buildingId']]['design'] in sj.CREST_HOUSES,
                space['buildingId'] in sj.COURT_LOTS,
                space['buildingId'] in sj.SHIPYARD_LOTS,
                space['buildingId'] in sj.CARTWAY_SHOPS,
                self._is_additive_v0216_lot(self.lots[space['buildingId']]),
                self._is_additive_v0214_lot(self.lots[space['buildingId']]),
                self._is_additive_d5_lot(self.lots[space['buildingId']]),
                self._is_additive_d2_lot(self.lots[space['buildingId']]),
            ),
        )
        for space in ordered_spaces:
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
                if space['hasOpenFrontCounter'] and item['id']=='Shelves':
                    lamp = f"SM_Light_InteriorLamp_{1+int(owner[-3:])%6:02}"
                    self.add(d,key+'_ShelfLamp',owner,lamp,obj['locationCm'],obj['yawDeg'],
                             (37,0,self.catalog[item['variant']]['spanCm'][2]),
                             support=obj['id'],layer='Fixture',space=key,dry=True)
                if dry and item['id'] == 'Tools' and space['purpose'] in ('AncestralHall','ShrineChamber'):
                    obj['motionIds'].append('M12')
                    obj['sourceId'] = obj['id']
            if space['layout']=='LM_Atrium':
                # Hang paired parchment drums from the three transverse beams
                # above the double-height reveal, not across the stair flight.
                for index,v in enumerate((80,346,630)):
                    for side in (-1,1):
                        self.add(d,f'{key}_Stage_{index}_{side+1}',owner,'SM_Light_StreetLantern_05',
                                 center,yaw,(side*296,v,703),layer='Fixture',space=key,dry=True)
            if not dry:
                self.add(d, key+'_Signal', owner, 'SM_Light_SignalBeacon_03', center, yaw,
                         (116, 100, 0), layer='Fixture', space=key)
            elif lot['kind'] == 'Modular' and space['floor'] == 0:
                # In the recessed front side bay. Keep the central 200 cm clear.
                hearth = space['purpose'] in ('Kitchen', 'Dining', 'Workshop', 'TeaParlor')
                if owner in sj.COURT_LOTS and space['purpose']=='Workshop':
                    # Rice paper dries on the rails beside the bench.
                    hearth = False
                family = 'HearthEmbers' if hearth else 'InteriorLamp'
                count = 4 if hearth else 6
                turn = -90 if lot['design'] in sj.DEEP_SHOPS and space['hasOpenFrontCounter'] else 0
                for i in range(count):
                    variant = f'SM_Light_{family}_{1+(lights[family]+i)%count:02}'
                    offset = self.floor_fixture(space, variant, doors.get(owner), furnishings, turn)
                    if offset:
                        break
                else:
                    raise ValueError(f'{key}: no clear fixture bay for {family}')
                lights[family] += 1
                light = self.add(d, key+'_Light', owner, variant, center, yaw, offset, turn, layer='Fixture',
                                 space=key, dry=True, connectors=(space['detailId'],))
                if space['purpose'] == 'Kitchen':
                    light['motionIds'].append('M11')
                    light['sourceId'] = light['id']
        self.outdoor('Scenes', 250)
        self.outdoor('Stalls', 290)
        self.wharf_goods()
        self.pier_cargo()
        self.tailor_lane()
        self.customs_goods()
        self.customs_yard()
        self.shrine_approach()
        self.lantern_fork()
        self.night_tables()
        self.veranda()
        import regions.shuangjin as sj_hooks
        sj_hooks.apply_site_items(self)

    def site_items(self, district, prefix, frame, variant, bed=None, *, dry=False):
        """Dress an authored support in its local frame. A ledge can be
        part of the street below a gate. Stacked pieces use their parent."""
        anchor = self.rows[frame]
        if anchor['variant']!='SM_'+variant:
            raise ValueError(f'{prefix} needs the original {frame} support')

        def place(name, model, xyz, turn=0, support=None):
            ref = support or anchor
            base = bed if bed and support is None else ref['id']
            layer = ('Connective' if model.startswith('Conn_') else
                     'Incidental' if model.startswith('Trace_') else
                     'Fixture' if model.startswith('Light_') else 'Functional')
            return self.add(district, prefix+'_'+name, ref['ownerId'], 'SM_'+model,
                            ref['locationCm'], ref['yawDeg'], xyz, turn,
                            base, layer, dry=dry, connectors=ref['connectorIds'])
        return place

    def veranda(self):
        """The canalside waiting bench and covered tea hatch at the silk shop."""
        shop = self.site_items(2,'SilkBay','BLD_D2_065_Front','Storefront_ArcadeBay_01',dry=True)
        shop('Counter','Light_StreetLantern_05',(133,17,311))
        shop('Stair','Light_StreetLantern_05',(-133,17,311))
        serve = self.site_items(2,'QuayTea','CONN_D2_022','Conn_MarketArcade_04',dry=True)
        bay = 676/3
        serve('East','Light_StreetLantern_01',(-bay,158,332))
        serve('West','Light_StreetLantern_05',(bay,158,332))
        serve('Shawl','Trace_Textile_10',(42,180,55),-4)
        serve('Jar','Trade_Goods_09',(-bay-42,-180,102),-12)
        serve('Tray','Trade_Goods_04',(-bay+13,-179,102),6)
        serve('Pot','Trace_Ceramic_04',(-bay-11,-142,102),23)
        serve('Saucer','Trace_Ceramic_02',(-bay+34,-141,102),-6)
        serve('Cup','Trace_Ceramic_09',(-bay+15,-145,102),10)
        serve('Basket','Trade_Goods_31',(39,-174,102),-3)
        serve('Pancakes','Trace_Meal_08',(-44,-148,102),13)
        serve('Bowl','Trace_Meal_06',(0,-183,102),-5)
        serve('Cloth','Trace_Textile_12',(-40,-186,102),2)
        serve('Pair','Trace_Ceramic_06',(6,-145,102),5)

    def night_tables(self):
        """Street-edge tea service, with the covered tables out of the lane."""
        anchor = 'CONN_D4_030'
        hang = self.site_items(4,'NightMarket',anchor,'Conn_OverheadSpan_04')
        for label,y in (('Kitchen',-269),('Shop',269)):
            hang(label+'Paper','Light_StreetLantern_02',(-83,y,287))
            hang(label+'Silk','Light_StreetLantern_05',(83,y,287))

        place = self.site_items(4,'NightMarket',anchor,'Conn_OverheadSpan_04','Street_D4')
        # In the span frame these stands sit on three different flag courses.
        table = place('Tea','Trade_Amenity_06',(-118,-397,4.8125),180)
        place('Seat','Trade_Amenity_01',(-116,-321,4.8125),180)
        place('Pot','Trace_Ceramic_04',(26,9,88),21,table)
        place('Cup','Trace_Ceramic_01',(19,-15,88),3,table)
        place('Guest','Trace_Ceramic_09',(39,-10,88),-7,table)
        place('Buns','Trace_Meal_04',(-17,1,88),-6,table)
        place('Pair','Trace_Ceramic_06',(-18,-20,88),-3,table)
        bench = place('Rest','Trade_Amenity_09',(394,368,3.25))
        place('Wrap','Trace_Textile_08',(45,0,50),-8,bench)
        side = place('Pickup','Trade_Amenity_10',(936,-301,9.5),180)
        place('Tray','Trace_Meal_06',(-28,12,88),4,side)
        place('Bowl','Trace_Ceramic_02',(-27,-14,88),7,side)
        place('ToGo','Trade_Goods_07',(18,11,88),-3,side)
        place('Dish','Trace_Meal_03',(10,-18,88),-2,side)
        place('Slip','Trace_Document_04',(34,-19,88),13,side)

    def lantern_fork(self):
        place = self.site_items(4,'LanternFork','CONN_D4_048','Conn_MasonryRetain_10','Street_D4')
        place('Screen','Conn_CourtyardWall_02',(324,-551,73),180)
        place('West','Light_StreetLantern_03',(-389,-323,271),90)
        place('East','Light_StreetLantern_03',(-462,312,271),90)
        place('Shrub','Trade_Garden_02',(-236,-313,28),180)
        place('Fern','Trade_Garden_13',(-154,-315,28),9)
        place('Reeds','Trade_Garden_11',(-34,-314,53),-24)
        place('Pot','Trade_Garden_19',(-363,274,22),17)
        place('Bowl','Trade_Garden_09',(-289,277,22),-21)
        place('Box','Trade_Garden_16',(160,-349,82),177)
        place('Spray','Trade_Garden_15',(437,-390,102),3)

        # Finished lanterns on the public sample rails and the maker's
        # drying pegs. Suspension sockets are at the top of the fixture.
        place('BackWall','Conn_CourtyardWall_10',(590,-1383,148))
        place('WindWall','Conn_CourtyardWall_07',(148,-970,148),90)
        for label,x,y,head,style in (
            ('PairWest',705,-338,395,5),('PairEast',1045,-338,395,6),
            ('Small',685,-440,355,2),('Long',1065,-440,355,3),
            ('HungA',368,-1248,384,6),('HungB',468,-1248,384,5),
            ('HungC',674,-1248,384,6),('HungD',774,-1248,384,5),
            ('Pattern',1127,-896,372,4)):
            place(label,f'Light_StreetLantern_{style:02}',(x,y,head))
        place('Bindings','Trace_Textile_04',(436,-924,232),-6)
        place('Order','Trace_Document_03',(551,-911,232),8)
        place('Thread','Trade_Domestic_26',(1102,-971,148),-90)
        place('Splints','Trade_Domestic_16',(1115,-1067,148),-64)
        place('Silk','Trade_Domestic_03',(1092,-776,148),-90)
        place('Leaves','Trade_Garden_26',(1052,-1296,148),9)
        place('Soak','Trade_Domestic_09',(268,-732,148),-12)
        place('Roll','Trace_Document_02',(607,-957,232),-12)
        place('Spool','Trace_Personal_03',(639,-951,232),13)
        place('Bobbins','Trace_Personal_16',(336,-895,232),-7)


    def shrine_approach(self):
        from build_shuangjin_scenes import SHRINE_GALLERIES
        hang = self.site_items(6,'TideGate','CONN_D6_006','Conn_Paifang_06')
        for label,x in (('Entry',-103),('Return',103)):
            for end,y in (('West',-319),('East',319)):
                hang(label+end,'Light_StreetLantern_04',(x,y,354))
        set_out = self.site_items(6,'Pilgrim','CONN_D6_006','Conn_Paifang_06','Street_D6')
        for bank,x,side,index,z in SHRINE_GALLERIES:
            turn = 180 if side<0 else 0
            porch = set_out(bank,'Conn_MarketArcade_'+index,(x,side*790,z),turn)
            set_out(bank+'Wall','Conn_CourtyardWall_07',(x,side*1057,z),turn)
            across = 181+6*(int(index)%3)
            # Keep the three west lamps between posts. Leave the bay
            # beside the folded cloth open on the four-bay porch.
            lamps = (-248,-94,248) if side<0 else (-248,-94,94,248)
            for i,u in enumerate(lamps,1):
                hang(bank+str(i),'Light_StreetLantern_01',(u,-across,375),0,porch)
            # A quiet writing bay in the west gallery and a place to lay
            # trays beside the censer in the east. Leave the opposite ends
            # of both benches free, and every central floorboard clear.
            if side<0:
                set_out('Papers','Trace_Document_07',(-264,across,61),-4,porch)
                set_out('Roll','Trace_Document_02',(-210,across+7,61),6,porch)
                set_out('Seal','Trace_Document_08',(-205,across-10,61),2,porch)
                # Keep the folded cloth and planter between the 169 and 338 cm posts.
                set_out('Shoots','Trade_Garden_05',(287,-across,61),6,porch)
                set_out('Fold','Trace_Textile_06',(223,-across,61),0,porch)
            else:
                set_out('Ash','Trade_Ritual_07',(-276,across,61),-10,porch)
                set_out('Gift','Trade_Goods_12',(-216,across,61),0,porch)
                set_out('Dish','Trace_Ceramic_03',(221,across,61),4,porch)
                set_out('Wrap','Trade_Goods_01',(268,across,61),0,porch)
                set_out('Leaf','Trade_Garden_01',(-247,-across,61),21,porch)

    def customs_goods(self):
        place = self.site_items(3,'CustomsScale','CONN_D3_057','Conn_CivicFocal_09')
        # Pan floor follows the right arm of customs_balance in the DCC.
        place('Sample','Trace_Ceramic_04',(54,-13,111-54*.05),-15)
        place('Book','Trace_Document_03',(-6,-17,86),8)
        place('Stamp','Trace_Document_04',(26,-23,86),-8)
        place('Tickets','Trace_Document_01',(-51,-19,86),-2)
        place('Lot','Trade_Goods_01',(-39,-14,33),6)
        place('Record','Trace_Document_07',(25,-16,33),-8)

    def customs_yard(self):
        """HUB_D3_01 hanging paifang lanterns & bonded cargo queue flanking CONN_D3_041."""
        hang = self.site_items(3,'CustomsGate','CONN_D3_003','Conn_Paifang_03')
        for label,x in (('North',-102),('South',102)):
            for end,y in (('West',-379),('East',379)):
                hang(label+end,'Light_StreetLantern_05',(x,y,363.5))
        place = self.site_items(3,'CustomsYard','CONN_D3_041','Conn_MasonryRetain_03','Street_D3')
        # West bonded-cargo queue paused south of Astra's balance (440+ cm central axis clear, >=135 cm prop spacing!)
        place('Handcart','Trade_Freight_32',(130,440,-12.91),-24)
        chest = place('Chest','Trade_Freight_06',(-10,470,-12.91),14)
        top = self.catalog[chest['variant']]['sockets']['Top']
        place('Canvas','Trace_Textile_22',top,-6,chest)
        place('Hamper','Trade_Freight_09',(-100,560,-12.91),-12)
        # East waiting merchant bench & bonded cargo crates flanking CONN_D3_041 (>=135 cm separation!)
        bench = place('Bench','Trade_Amenity_05',(-8,-430,-12.91),90)
        place('SilkBolt','Trace_Textile_08',(-34,0,50),-5,bench)
        place('Ledger','Trace_Document_03',(18,2,50),8,bench)
        place('Docket','Trace_Document_04',(56,-2,50),-7,bench)
        place('Jar','Trade_Goods_12',(-88,-415,-12.91),18)
        place('Bales','Trade_Freight_08',(138,-485,-12.91),-14)
        # North-west freight sled & barrel queued just north of CONN_D3_057
        place('Sled','Trade_Freight_04',(675,535,-5.09),8)
        place('Drum','Trade_Freight_11',(695,430,-5.09),-14)

    def tailor_lane(self):
        # Pots on the two gate ledges, then linen laid out opposite the
        # lintel. The bench bay is beyond the path and door swing.
        place = self.site_items(5,'TailorLane','CONN_D5_011','Conn_CourtyardWall_05','Street_D5')
        place('Fern','Trade_Garden_09',(184,-96,26),-9)
        place('Pot','Trade_Garden_11',(251,-93,26),18)
        place('Leaf','Trade_Garden_17',(163,288,100),24)
        place('Bed','Trade_Garden_22',(164,392,100),-90)
        place('Wash','Trade_Domestic_01',(-703,564,89.5),-11)
        bench = place('Bench','Trade_Amenity_05',(-697,692,89.5),-90)
        place('Fold','Trace_Textile_08',(-35,0,50),-4,bench)
        place('Thread','Trade_Domestic_04',(-704,811,89.5),15)
        place('Spray','Trade_Garden_15',(-701,892,89.5),22)

    def pier_cargo(self):
        load = self.site_items(1,'PierCargo','LNK_Port_FreightPier_03_01','Port_FreightPier_03')
        # Carry the first pair towards the inspection arcade. The skids
        # past the shallow break are 20 cm lower, beside the two junks.
        load('Handcart','Trade_Freight_32',(397,-179,180),-3)
        load('Sled','Trade_Freight_04',(676,177,193),-4)
        load('Hamper','Trade_Freight_09',(814,177,193),2)
        crate = load('Crate','Trade_Freight_02',(1463,179,173),90)
        load('Canvas','Trace_Textile_22',self.catalog[crate['variant']]['sockets']['Top'],0,crate)
        load('Drum','Trade_Freight_11',(1559,177,173),13)
        load('Bundles','Trade_Freight_08',(1780,-178,173),176)
        chest = load('Chest','Trade_Freight_06',(1918,-177,173),177)
        top = self.catalog[chest['variant']]['sockets']['Top']
        load('Parcel','Trade_Goods_13',(top[0]-11,top[1],top[2]),-4,chest)
        load('Copy','Trace_Document_04',(top[0]+23,top[1]-8,top[2]),7,chest)
        load('Cask','Trade_Freight_07',(2049,-179,173),-12)

    def wharf_goods(self):
        """Receive the tea under the D1 arcade and carry one order to inspection."""
        checked = self.rows['SCN_D1_01_Item_5']
        if checked['variant'] != 'SM_Trade_Freight_02':
            raise ValueError('Twin-Ford tea bays need their original supports')
        place = self.site_items(1,'WharfTea','CONN_D1_019','Conn_MarketArcade_01')

        # Local centimetres on the chest rest, wrapping mat, desk and shelf
        # in build_shuangjin_connectives.quay_tables and packing_apron.
        place('Chest', 'Trade_Freight_09', (-243,-183,58))
        place('Wrapped', 'Trade_Goods_13', (-136,-158,93.45), -4)
        place('Cord', 'Trace_Personal_07', (-125,-202,93.45))
        place('Slip', 'Trace_Document_03', (-74,-158,93), 9)
        place('Sample', 'Trade_Goods_05', (-83,-204,93), -5)
        place('Cup', 'Trace_Ceramic_01', (-50,-193,93), -7)
        place('Linen', 'Trace_Textile_05', (-98,-182,37), 4)

        # Use each crate's own top socket and bearing for the upper load.
        place('Hamper', 'Trade_Freight_19', (72,181,36), -2)
        place('Parcels', 'Trade_Freight_04', (175,179,36))
        crate = place('Crate', 'Trade_Freight_02', (272,178,36), 90)
        top = self.catalog[crate['variant']]['sockets']['Top']
        place('Cover', 'Trace_Textile_22', top, -4, crate)
        # Keep the checked tray on the exposed side of the shelter cut.
        place('Checked', 'Trade_Goods_14', (top[0]-5,top[1]-6,top[2]), -2, checked)

    def outdoor(self, family, expected):
        scenes = sj.read_table(STAGE / f'Scenes/{family}.json')
        seeds = {s['id']:s for s in self.layout[family]}
        if len(scenes) != expected or {r['id'] for r in scenes} != seeds.keys():
            raise ValueError(f'Incomplete outdoor {family}')
        for scene in scenes:
            key = scene['id']
            if any(scene[k] != v for k, v in seeds[key].items() if k != 'items'):
                raise ValueError(f'{key}: stale scene anchor')
            anchor = scene['lotId'] if family=='Scenes' else scene['hubId']
            for item in scene.get('backStock',()):
                self.add(scene['district'],item['id'],key,item['variant'],item['locationCm'],
                         scene['workYawDeg'],local_yaw=item['yawDeg'],support=item['supportId'],
                         layer=item['layer'],connectors=(anchor,scene['linkId']))
            for item in scene['items']:
                offset = item['offsetCm']
                if key == 'SCN_D1_01':
                    # Seat the whole stack on the finished 192 cm course.
                    # Keep offsets relative to the published scene seed.
                    x,y,z = offset
                    if item['id'] == 'SCN_D1_01_Item_5':
                        # Bring the end crate flush with the ledger desk,
                        # leaving the full aisle and its 5 cm margin.
                        y -= 20
                    offset = (x,y,z+192-scene['workAnchorCm'][2])
                placed = self.add(scene['district'], item['id'], key, item['variant'], scene['centerCm'],
                                  scene['yawDeg'], offset, item['yawDeg'], item['supportId'],
                                  item['layer'], connectors=(anchor, scene['linkId']))
                if scene.get('steamSource') and item['layer']=='Primary':
                    placed['steamSourceCm'] = scene['steamSourceCm']
                    placed['motionIds'].append('M11')
                    placed['sourceId'] = placed['id']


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


def check_site_trades(rows):
    misplaced = [key for key, stem in sj.SITE_TRADES.items()
                 if key not in rows or rows[key]['variant'] != stem]
    for key, (stem, anchor) in sj.FITTED_SIGNS.items():
        row = rows.get(key, {})
        if (row.get('variant') != stem or tuple(row.get('offsetCm', ())) != anchor
                or row.get('supportId') != key.removesuffix('_Sign')):
            misplaced.append(key)
    if misplaced:
        raise ValueError(f'Missing or misplaced site trades: {misplaced}')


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
    check_site_trades(plan.rows)
    check_seats(plan)
    windows = [row for _,_,row in meshes.values() if row['category']=='Kit' or row['id'].endswith('_Ext')]
    if len(windows)!=WINDOW_MESH_COUNT or any(row['slots'].count('LatticeClamp')!=1 for row in windows):
        raise ValueError('Missing or ambiguous window slot')
    print(f'[SJ] LatticeClamp catalog slots={len(windows)}/{WINDOW_MESH_COUNT}')
    missing = meshes.keys() - {r['variant'] for r in plan.rows.values()}
    if missing:
        raise ValueError(f'Unplaced: {sorted(missing)}')
    tags = {tag for r in plan.rows.values() for tag in r['motionIds'] if r['sourceId']}
    expected = {f'{k}{i:02}' for k,n in (('M',16),('W',12)) for i in range(1,n+1)}
    if tags != expected:
        raise ValueError(f'Unresolved motion and weather register: {tags ^ expected}')
    for d, records in plan.districts.items():
        path = STAGE/f'Placement_D{d}.json'
        count = sj.write_table(path, records)
        if sj.read_table(path) != sorted(records, key=lambda r:r['id']):
            raise ValueError(f'D{d} readback mismatch')
        print(f'[SJ] D{d}: {len(records)} placements / {count} pages')
    print(f'[SJ] {sj.EXPECTED_ART_RULES} rules, {len(meshes)} designs, '
          f'{sum(map(changed_texture, textures))} changed textures, {len(plan.rows)} placements')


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
    if package == DRY_PATH or (folder+'/' == MASTER_ROOT and name in {'M_Murim'+k for k in MASTERS}):
        return True
    return not CITY_SURFACES and package == '/Game/Core/MPC_SJMotion'


def begin_editor_step(*, invalidate=True):
    # A failed import/reopen must not leave the previous run eligible for stitching.
    if invalidate:
        for marker in ('complete', 'tiles-ready'):
            (AUDIT/'RHI'/marker).unlink(missing_ok=True)
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    if not world or world.get_path_name().split('.')[0] != '/Engine/Maps/Templates/Template_Default':
        raise RuntimeError('SJ022 requires the disposable Template_Default world')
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
    s = dict(item.texture_rule.import_settings)
    if item.ue_package_dir == CITY+'Connectives':
        # Designer's trim contract: tile lengthwise, never across band boundaries.
        s.update(address_x='Wrap', address_y='Wrap' if name.startswith('T_SJ_CurvedFlagstone_') else 'Clamp')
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
                filter=ue.TextureFilter.TF_NEAREST if name == DRY or filtering == 'Nearest' else legacy._filter_enum(filtering))


def import_source(relative):
    return ROOT/relative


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
    if not item.texture_rule and FACING_REVISION not in Path(info[0]['RelativeFilename']).parts:
        return False  # identical coordinate bytes can still have the old inward winding
    raw = source.read_bytes() if item.texture_rule else reflected_fbx(source)
    # UE records FileMD5 (not a security or provenance check).
    return md5(raw, usedforsecurity=False).hexdigest() == info[0]['FileMD5'].lower()


def import_textures(textures, delta):
    tasks = {name: task_for(item, ROOT/item.rel_path) for name, item in textures.items()
             if changed_texture(name) and not (delta and source_matches(name, item))}
    if tasks:
        ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks(list(tasks.values()))
    configured = 0
    for name,item in textures.items():
        if not changed_texture(name):
            continue
        # AssetImportData hashes cover pixels, not sampler or residency policy.
        tex = (result(tasks[name], ue.Texture2D) if name in tasks else
               ue.EditorAssetLibrary.load_asset(item.ue_package_dir+'/'+name))
        settings = texture_settings(item)
        dirty = name in tasks
        for key, value in settings.items():
            if tex.get_editor_property(key) != value:
                tex.set_editor_property(key, value)
                dirty = True
        sj.validate_editor_readback(tex, settings=settings)
        if dirty:
            save(tex)
            configured += 1
        if item.ue_package_dir == CITY+'Connectives':
            ue.log(f"[SJ] {name}: {settings['address_x']} U, {settings['address_y']} V")
    ue.log(f'[SJ] Imported {len(tasks)} changed textures; configured {configured}')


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
    target = ROOT / 'Saved/ShuangjinImport' / FACING_REVISION / source.name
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
        # World-pivot streets reach 28000 cm; FBX float32 rounds each
        # corner independently. Fit all four parallel edges symmetrically
        # rather than adding the errors of three edges at the far corner.
        center = tuple(sum(a)/8 for a in zip(*points))
        signs = [tuple(1 if sum((x-y)*v for x,y,v in zip(p,center,axis))>0 else -1
                       for axis in axes) for p in points]
        if len(set(signs))!=8:
            continue
        fitted = [tuple(sum(s[i]*x for s,x in zip(signs,coord))/4 for coord in zip(*points))
                  for i in range(3)]
        corners = [tuple(o+(a*i+b*j+c*k)/2 for o,a,b,c in zip(center,*fitted)) for i,j,k in signs]
        if all(math.dist(p,c) < .002 for p,c in zip(points,corners)):
            return center, fitted, [math.hypot(*v) for v in fitted]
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


def restore_unused_slots(mesh, row):
    """FBX drops empty kit slots. Restore the shared ABI, never a lost face binding."""
    present = set(legacy.get_static_mesh_slot_names(mesh))
    missing = set(row['slots']) - present
    if not missing:
        return
    raw = (ROOT/row['mesh']).read_bytes()
    nodes = legacy._parse_fbx_nodes(raw, 27, len(raw), struct.unpack_from('<I',raw,23)[0])
    objects = next(n for n in nodes if n.name=='Objects').children
    names = [obj.props[1].split('\0')[0] for obj in objects if obj.name=='Material']
    used = {names[i] for obj in objects if obj.name=='Geometry' for layer in obj.children
            if layer.name=='LayerElementMaterial' for n in layer.children if n.name=='Materials' for i in n.props[0]}
    if not used or not used <= present or set(names)!=set(row['slots']):
        raise ValueError(f"{row['id']}: FBX {names} uses {used}, imported {present}")
    slots = list(mesh.get_editor_property('static_materials'))
    for name in sorted(missing):
        slot = ue.StaticMaterial()
        slot.set_editor_property('material_slot_name',name)
        slots.append(slot)
    mesh.set_editor_property('static_materials',slots)


def orient_city_mesh(mesh, row):
    """Correct the parity of the identity-template Y reflection before LODs.

    With ConvertScene disabled the classic SDK preserves the authored XYZ,
    but UE recomputes inward normals from the mirrored triangle order. Flip
    the source once (not the component or collision), carrying corner UVs,
    vertex colours and material IDs with it. Nanite and fallback agree.
    """
    data = ue.DynamicMesh()
    read_lod(mesh, 0, data, source=True)
    before = data.get_triangle_count()
    ue.GeometryScript_Normals.flip_normals(data)
    bake_lod(mesh, 0, data)
    check_bounds(row, axes(read_lod(mesh, 0, data, source=True)))
    if data.get_triangle_count() != before or not before:
        raise ValueError(f"{row['id']}: orientation changed triangle count")
    check_facing(data, row)
    data.reset()


def check_facing(data, row):
    queries = ue.GeometryScript_MeshQueries
    if row['artId']=='ART-021':
        normal, valid = queries.get_triangle_face_normal(data, 0)
        if not valid or normal.z < .999:
            raise ValueError(f"{row['id']}: water faces below the datum")
    elif row['artId']!='ART-020':
        # Street aprons include open slope-cladding sheets; signed enclosed
        # volume has no meaning for those. The other meshes are solid stock.
        _, volume = queries.get_mesh_volume_area(data)
        if not math.isfinite(volume) or volume <= 0:
            raise ValueError(f"{row['id']}: inward mesh volume {volume}")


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
    restore_unused_slots(mesh,row)
    orient_city_mesh(mesh,row)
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
    intermediate = ROOT/'Saved/ShuangjinImport'/FACING_REVISION/source.name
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


def check_stall_uvs(meshes):
    """Inspect built render buffers, not source maps or the lightmap channel count."""
    query = ue.GeometryScript_MeshQueries
    scratch = ue.DynamicMesh()
    totals = [0, 0]
    for name,(item,_,row) in meshes.items():
        if row['category'] != 'Stall' or not row['fabric']:
            continue
        mesh = ue.EditorAssetLibrary.load_asset(item.ue_package_dir+'/'+name)
        section = list(legacy.get_static_mesh_slot_names(mesh)).index('StreetDressingClamp')
        mi = mesh.get_material(section)
        if ue.MaterialEditingLibrary.get_material_instance_scalar_parameter_value(mi,'UseBazaarCloth') != 1.:
            raise ValueError(f'{name}: no LD2 overlay')
        formal = int(name[-2:]) in (8,16,24,32)
        for lod in range(3):
            read_lod(mesh, lod, scratch)
            covered = stock = 0
            for tri in range(scratch.get_triangle_count()):
                a,b,c,valid = query.get_triangle_u_vs(scratch,1,tri)
                if not valid:
                    raise ValueError(f'{name} LOD{lod}: missing UV1')
                if max(a.x,b.x,c.x) <= 0:
                    stock += 1
                    continue
                if not all(v.x>0 and (v.y>.5)==formal for v in (a,b,c)):
                    raise ValueError(f'{name} LOD{lod}: crossed LD2 trim boundary')
                u,v,w,valid = query.get_triangle_u_vs(scratch,0,tri)
                if not valid or all(p.x==0 and p.y==0 for p in (u,v,w)):
                    raise ValueError(f'{name} LOD{lod}: missing UV0')
                covered += 1
            if not covered or not stock:
                raise ValueError(f'{name} LOD{lod}: lost stock or canopy faces')
            ue.log(f'[SJ] LD2 {name} LOD{lod} formal={formal} canopy={covered} stock={stock}')
        totals[formal] += 1
    scratch.reset()
    if totals != [14,4]:
        raise ValueError(f'Incomplete LD2 coverage: {totals}')


def check_windows(meshes):
    path = CITY+'Architecture/MI_SJ_WindowGlow_LatticeClamp'
    mi = ue.EditorAssetLibrary.load_asset(path)
    master = ue.EditorAssetLibrary.load_asset(MASTER_ROOT+'M_MurimWindowGlow')
    if not isinstance(master,ue.Material) or not mi or mi.get_editor_property('parent') != master:
        raise ValueError('Missing window glow master or instance')
    count = 0
    for name,(item,_,row) in meshes.items():
        if row['category']=='Kit' or name.endswith('_Ext'):
            mesh = ue.EditorAssetLibrary.load_asset(item.ue_package_dir+'/'+name)
            slots = list(legacy.get_static_mesh_slot_names(mesh))
            if slots.count('LatticeClamp')!=1 or mesh.get_material(slots.index('LatticeClamp'))!=mi:
                raise ValueError(f'{name}: incorrect window binding')
            count += 1
    if count!=WINDOW_MESH_COUNT:
        raise ValueError('Incomplete window bindings')
    ue.log(f'[SJ] LatticeClamp -> MI_SJ_WindowGlow_LatticeClamp: {count}/{WINDOW_MESH_COUNT}')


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
    site_trades = {}
    for district in range(1, 7):
        rows = sj.read_table(STAGE/f'Placement_D{district}.json')
        parents = {r['id']: r['supportId'] for r in rows}
        if len(parents) != len(rows) or seen.intersection(parents):
            raise ValueError(f'D{district}: duplicate instance ID')
        seen.update(parents)
        for row in rows:
            key = row['id']
            if key in sj.SITE_TRADES or key in sj.FITTED_SIGNS:
                site_trades[key] = row
            if districts.get(row['ownerId']) != district:
                raise ValueError(f'{key}: unknown or cross-district owner')
            chain = set()
            while key != 'Ground':
                if key in chain or key not in parents:
                    raise ValueError(f'{key}: cyclic or missing support')
                chain.add(key)
                key = parents[key]
            placed.add(row['variant'])
    check_site_trades(site_trades)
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
    check_facing(scratch,row)
    source_triangles = scratch.get_triangle_count()
    def check_fallback():
        check_bounds(row, axes(read_lod(mesh, 0, scratch)))
        check_bounds(row, axes(mesh.get_bounding_box()))
        # Auto drops the west shrine screen while preserving the district
        # bounds and its blocking boxes. Keep the fitted D6 street intact.
        if row['id']=='SM_Street_D6_Connections' and scratch.get_triangle_count()!=source_triangles:
            raise ValueError(f"{row['id']}: reduced shrine screen fallback")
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


def check_mat_tangents(mesh, scratch, repair):
    """UE 5.8 MikkTSpace leaves zero vectors on the narrow woven edges of these mats."""
    def valid():
        for lod in range(3):
            read_lod(mesh, lod, scratch)
            for tri in range(scratch.get_triangle_count()):
                _, ok, normal, tangent, bitangent = ue.GeometryScript_MeshQueries.get_triangle_normal_tangents(
                    scratch, tri)
                if not ok or any(not v.length() > .0001 for frame in (normal, tangent, bitangent)
                                 for v in (frame.vector0, frame.vector1, frame.vector2)):
                    return False
        return True

    if valid():
        return
    if repair:
        # A different tangent basis changes automatic reduction. Freeze the
        # existing triangles and UVs before switching to UE's built-in basis.
        for lod in (2, 1):
            read_lod(mesh, lod, scratch)
            bake_lod(mesh, lod, scratch)
        editor = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem)
        for lod in range(3):
            settings = editor.get_lod_build_settings(mesh, lod)
            settings.set_editor_property('use_mikk_t_space', False)
            settings.set_editor_property('recompute_tangents', True)
            editor.set_lod_build_settings(mesh, lod, settings)
        if valid():
            save(mesh)
            return
    raise ValueError(f'{mesh.get_name()}: invalid render tangent basis')


def tune_reduction(mesh, row, nanite, scratch, repair):
    """Read built buffers, not the union across LODs reported by StaticMesh."""
    full = mesh.get_num_triangles(0)
    if nanite:
        return verify_nanite(mesh, row, scratch, repair)
    original = read_lod(mesh, 0, scratch)
    check_bounds(row, axes(original))
    check_facing(scratch,row)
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
    if row['id'] in ('SM_Trace_Wear_42', 'SM_Trace_Wear_44'):
        check_mat_tangents(mesh, scratch, repair)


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
    audit_dirty()
    protected_hashes()
    ue.log(f'[SJ] Batch import complete: {count} meshes imported, {len(meshes)-count} retained')


if __name__ == '__main__':
    if ue:
        main()
    elif sys.argv[1:] == ['--resolve-plan']:
        resolve_plan()
    else:
        raise SystemExit('Use --resolve-plan outside Unreal Editor')
