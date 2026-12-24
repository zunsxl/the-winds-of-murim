#!/usr/bin/env python3
"""SJ022 authoring contract. Standard library only (also imported by Blender and UE).

All points, bounds and socket positions are in UE cm, X east, Y south. A variant
is the exact mesh stem. `boundsCm` is [minX,minY,minZ,maxX,maxY,maxZ] about its
pivot; `spanCm` is the nominal size, not an AQ ceiling. `slots` are ordered FBX
slot names (Wrap or Clamp); suffix Dry means a sheltered surface. The catalog
is pre-production input, never inferred from exported vertices.

Use write_table(path, rows) for Rooms, Scenes and Placement_Dn as well. Each row
has a unique `id`. Room/scene `items` and individual placement rows use variant,
offsetCm, yawDeg, supportId (Ground or earlier item id) and layer. Placement
rows also carry ownerId, spaceId and world locationCm. Keep all pivots at scale 1.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
import math
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
REVISION = 20261221
COMPAT_PLACEMENT_REVISIONS = (REVISION, 20261220)
SHADE_POSTS = ((-178, 120), (178, -120))

# Authenticate the frozen indices too: rehashing a changed page into a local
# descriptor must not permit a second layout at the same revision.
INDEX_SHA256 = {
    # SJ0220 combines all six districts.
    'Buildings': '7a7cbfe93de7dfa4b6f3e9ddbcc935cf7d7b76f7ce4a5e41ff02efe7113474c7',
    'Doors': '30fa0a512897a5874cec4147652f965e5c2ef1f467197242b07bffa3e1117b3f',
    'Motion': '3f752e8fe2c72d58ebea87899bf173c35d3895c02635c6b2e89cc8bf95416b6d',
}
PAGE_BYTES = 65536
EXPECTED_STANDING = 463
EXPECTED_FRONTS = 186
EXPECTED_ROOMS = 877
EXPECTED_DOORS = 441
EXPECTED_COVERS = 511
ID = re.compile(r'[A-Za-z0-9_]{1,64}')
KINDS = ('Lots', 'Spaces', 'Links', 'Cover', 'Berths', 'Scenes', 'Connectives', 'Stalls', 'Doors')
SEAM_X_CM = -14000
# North stair return projects past the tower face but stays in the shrine lot.
TOWER_RETURN_CM = 622
# West of the South Canal bend, clear of the arcade, towpath and through-channel.
# This is a second placement of the D2 curb, not another connective design.
CANAL_BED_CM = (0, 6100)
# Four by eight 1 m cells inside each reserved garden, east of the round opening.
MOON_BEDS = {'CONN_D5_011': (198, -179), 'CONN_D5_017': (199, 52)}
# Primary hips of the seven simple roof plans. The same proportions
# locate the finials that support two short spans above the D4 eaves.
KIT_HIPS = (.28,.65,.52,.78,.23,.44,.57)

# Style indices select traditional apron setbacks, hips and joinery families.
# Each east-rim house has a longer spine and its own pair of level landings.
RIM_STYLES = {'SM_Kit_D3_11': 5, 'SM_Kit_D3_12': 4, 'SM_Kit_D3_13': 6}
# Courtyard wings, two stacked galleries and a pair of low workrooms.
COURT_STYLES = {'SM_Kit_D4_11': 7, 'SM_Kit_D4_12': 6, 'SM_Kit_D4_13': 0, 'SM_Kit_D4_14': 1,
                'SM_Kit_D4_15': 9, 'SM_Kit_D4_16': 2}
DEEP_SHOPS = ('SM_Kit_D4_03', 'SM_Kit_D4_16')
SHORT_COURTS = ('SM_Kit_D4_10', 'SM_Kit_D4_15')
COURT_BOARDS = {f'BLD_D4_{n:03d}': sign for n, sign in enumerate(range(57, 63), 65)}
COURT_LOTS = frozenset(COURT_BOARDS)
LANTERN_TOWERS = ('SM_Kit_D4_07', 'SM_Kit_D4_12')
# Sign variant and the two suspension points relative to the door sill.
# Hang the tall cloth signs forward of the column. Keep each lantern
# behind the wind braces or on a dedicated exterior cleat.
RIM_FITTINGS = {
    'BLD_D3_059': (52, (-219, -47, 314), (259, 30, 321)),     # 舟 · manifests
    'BLD_D3_060': (53, (-332, -47, 301), (332, -49, 301)),   # 茶行 · bonded tea
    'BLD_D3_061': (54, (-321, -47, 290), (321, -49, 290)),   # 舟行 · freight weighing
    'BLD_D3_062': (55, (-223, -47, 314), (247, 16, 321)),     # 南行 · courier
    'BLD_D3_063': (56, (-303, -47, 292), (303, -49, 292)),   # 福 · household
}
RIM_STAIRS = {
    'SM_Kit_D3_11': (-178,224),
    'SM_Kit_D3_12': (-198,216),
    'SM_Kit_D3_13': (-158,242),
}


def kit_style(stem):
    if stem in COURT_STYLES:
        return COURT_STYLES[stem]
    return RIM_STYLES.get(stem, int(stem[-2:])-1)


LANTERN_RIDGES = {
    'LNK_D4_LanternStreetWest_Arc_4_3': ('Left','BLD_D4_034',-1),
    'LNK_D4_TeahouseRidgeLane_Arc_2_3': ('Right','BLD_D4_046',1),
}

# The close west row shares these kits with the fork. On a 21 cm
# party line the roof crocks can project 8 cm on each side. Front and
# rear drip tiles still stand 55 cm off their walls. The three-storey
# roof of 07 stands clear above its lower neighbours on both sides.
LANTERN_SIDES = tuple(f'SM_Kit_D4_{n:02d}' for n in (1,2,3,5,6,7,8,9,10)) + tuple(COURT_STYLES)

# Non-PartyShophouse D2 kits whose tight side elevations cap roof/trim
# reach at 8 cm to clear all 32 close building pairs (incl. BLD_D2_064--065)
# while preserving side==0 front facades verbatim (DEC-136).
CANAL_MARKET_SIDES = tuple(f'SM_Kit_D2_{n:02d}' for n in (1,2,5,6,7,8,9,10,12,13))
CARTWAY_SHOPS = ('BLD_D2_102', 'BLD_D2_103', 'BLD_D2_104')
SHIPYARD_LOTS = tuple(f'BLD_D1_{n:03d}' for n in range(66, 71))
SHIPYARD_ROADS = ('LNK_D1_KeelLane', 'LNK_D1_LoftCross')
SHIPYARD_CLEATS = {
    'SM_Kit_D1_14': (246, -41),
    'SM_Kit_D1_15': (281, -48),
    'SM_Kit_D1_16': (230, -47),
    'SM_Kit_D1_17': (243, -35),
    'SM_Kit_D1_18': (294, -42),
}
# Bay axis and offset from Door_01. A forward cleat clears the narrowest
# arcade's pier. All three lanterns hang under the same 315 cm bearing.
CARTWAY_CLEATS = {
    'SM_Kit_D2_11': (220, -48),
    'SM_Kit_D2_12': (256, -37),
    'SM_Kit_D2_13': (242, -40),
}

# Non-PartyShophouse D5 kits whose tight side elevations cap roof/trim
# reach at 8 cm to clear all 30 close building pairs + BLD_D5_045--077
# while preserving side==0 front facades verbatim (DEC-141).
TERRACE_LANE_SIDES = tuple(f'SM_Kit_D5_{n:02d}' for n in (1,2,5,6,7,8,9,10))

# Non-PartyShophouse D1/D3/D6 kits + SM_Kit_D4_04 whose tight side elevations cap
# roof/trim reach at 8 cm to clear all 35+ citywide close pairs while keeping
# LANTERN_SIDES and side==0 front facades untouched (DEC-146).
WHARF_SIDES = tuple(f'SM_Kit_D1_{n:02d}' for n in (1,2,5,6,7,8,9,10))
GUILD_CUSTOMS_SIDES = tuple(f'SM_Kit_D3_{n:02d}' for n in (1,2,5,6,7,8,9,10))
# Finished ridge heights at the east cross, in centimetres.
CREST_HOUSES = {
    'SM_Kit_D6_11': 508,  # votive workshop
    'SM_Kit_D6_12': 542,  # pilgrim rest
    'SM_Kit_D6_13': 529,  # scripture room
    'SM_Kit_D6_14': 503,  # incense shop
}
# Depth of the plaster return from the sill, shared by the shell and
# the furniture keep-out (add the rail depth and a fitting allowance).
CREST_RETURNS = {'SM_Kit_D6_11': 52, 'SM_Kit_D6_12': 40,
                 'SM_Kit_D6_13': 22, 'SM_Kit_D6_14': 47}
# Left cheek suspension sockets relative to the sill. The short
# projecting arm on 034 clears both folded leaves and the corner post.
CREST_SIGNS = {
    'SM_Kit_D6_11': ('SM_Trade_CrestSign_01', (-249, -49, 326)),  # blessing
    'SM_Kit_D6_12': ('SM_Trade_CrestSign_02', (-233, -26, 326)),  # tea
    'SM_Kit_D6_14': ('SM_Trade_CrestSign_03', (-282, -26, 326)),  # incense
}
# A cup waiting on the repaired bench and the kettle inside. Locations
# are local to the fitted FBX, at the liquid surface and the mouth of the
# spout. Contain each plume well inside the neighbouring door jambs.
CREST_TEA = {
    'SM_Trade_CrestWork_02': ((-44.29, -11.13, 53.21), (6, 6, 24)),
    'SM_Int_CrestCraft_03': ((-55.55, 2, 76.26), (12, 12, 45)),
}


SHRINE_HEADLAND_SIDES = tuple(f'SM_Kit_D6_{n:02d}' for n in (1,2,5,6,7,8,9,10)) + tuple(CREST_HOUSES)
D4_SIDE_EXTRA = ('SM_Kit_D4_04',)
TIGHT_SIDE_KITS = (
    CANAL_MARKET_SIDES + TERRACE_LANE_SIDES + WHARF_SIDES
    + GUILD_CUSTOMS_SIDES + SHRINE_HEADLAND_SIDES + D4_SIDE_EXTRA
)

# West stairs at the Lantern Street fork. Local Y of first riser and
# upper landing, shared by the kit and the furnished-room reservations.
LANTERN_STAIRS = {
    'SM_Kit_D4_05': (-164,216),
    'SM_Kit_D4_06': (-153,227),
    'SM_Kit_D4_07': (-136,244),
    'SM_Kit_D4_08': (-141,245),
    'SM_Kit_D4_09': (-142,248),
    'SM_Kit_D4_10': (-122,258),
    'SM_Kit_D4_11': (-172,208),
    'SM_Kit_D4_12': (-155,225),
    'SM_Kit_D4_15': (-158,222),
}

# Stacked quarter turns on the two hillside three-storey plans.
# West edge, first riser, rear turn and clear tread span, in local cm.
HILL_STAIRS = ('SM_Kit_D5_07', 'SM_Kit_D6_07')
HILL_STAIR = (-367, -101, 165, 202)

# Tread elevations above each v3 connective socket. Level plazas have a
# walk-through raised dais with a return flight. On D4 the uphill flank
# rises faster than the centre line. Shorten the middle runs to clear it.
FORK_EDGES = (-490,-330,-220,-110,-15,52,126,200,300,490)
FORK_CURB = 4
STAIR_LEVELS = {
    3: (-8, 7, 22, 37, 52, 52, 52, 52, 37, 22, 7, -8),
    5: (-9, 6, 21, 36, 51, 66, 81, 81, 81, 81, 66, 51, 36, 21, 9),
    6: (12, 26, 40, 54, 68, 82, 96, 110, 110, 110, 110, 96, 82, 68, 54, 40, 26, 12),
    10: (-12, 2, 16, 30, 44, 57, 70, 82, 92),
}


def transform_cm(point, center, yaw_deg):
    """Local to world, no second coordinate conversion or intermediate rounding."""
    a = math.radians(yaw_deg)
    c, s = math.cos(a), math.sin(a)
    x, y, z = point
    return [round(center[0] + c*x - s*y, 6), round(center[1] + s*x + c*y, 6), center[2] + z]


def local_cm(point, center, yaw_deg):
    return transform_cm([a-b for a, b in zip(point, center, strict=True)], (0, 0, 0), -yaw_deg)


def footprint_bounds(lot):
    points = [transform_cm((*p, 0), lot['centerCm'], lot['yawDeg']) for p in lot['footprintCm']]
    x, y, _ = zip(*points)
    return min(x), min(y), max(x), max(y)


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError('duplicate JSON key')
    return result


def _validate(value, depth=0):
    if depth > 16:
        raise ValueError('JSON nesting exceeds 16')
    if isinstance(value, (dict, list)):
        if len(value) > 512:
            raise ValueError('unbounded JSON collection')
        for child in value.values() if isinstance(value, dict) else value:
            _validate(child, depth+1)
    elif isinstance(value, float) and not math.isfinite(value):
        raise ValueError('non-finite JSON number')


def read_json(path, digest=None):
    if path.is_symlink() or path.stat().st_size > PAGE_BYTES:
        raise ValueError(f'{path.name}: link or oversized input')
    with path.open('rb') as handle:
        raw = handle.read(PAGE_BYTES + 1)
    if len(raw) > PAGE_BYTES:
        raise ValueError(f'{path.name}: oversized input')
    if digest is not None and sha256(raw).hexdigest() != digest:
        raise ValueError(f'{path.name}: digest mismatch')
    data = json.loads(raw.decode('utf8'), object_pairs_hook=_unique)
    _validate(data)
    if not isinstance(data, dict) or type(data.get('schemaVersion')) is not int:
        raise ValueError(f'{path.name}: missing schema version')
    return data


def load_layout(root=ROOT):
    """Read and authenticate both indices and every page, without running a builder."""
    folder = root / 'Content/Data'
    folder.resolve().relative_to(root.resolve())
    layout = {k: [] for k in KINDS}
    layout['DistrictById'] = {}
    pages, ids = set(), set()
    for name in ('Buildings', 'Doors'):
        index = read_json(folder / f'Shuangjin{name}.json', INDEX_SHA256[name])
        if index['schemaVersion'] != 3 or index['revision'] != REVISION:
            raise ValueError(f'{name}: wrong SJ022 revision')
        layout[name+'Index'] = index
        for desc in index['parts']:
            k, d, n = (desc[key] for key in ('kind', 'district', 'page'))
            if (k not in KINDS or (k == 'Doors') != (name == 'Doors') or type(d) is not int
                    or type(n) is not int or not 1 <= d <= 6 or not 1 <= n <= 32):
                raise ValueError('invalid SJ022 descriptor')
            path = folder / f'SJ_{k}_D{d}_{n:02}.json'
            if path in pages or len(pages) >= 384:
                raise ValueError('duplicate or excess layout page')
            pages.add(path)
            page = read_json(path, desc['sha256'])
            rows = page['rows']
            if (page['schemaVersion'] != 3 or type(page['revision']) is not int or page['revision'] != REVISION
                    or any(type(page[key]) is not int for key in ('district','page'))
                    or type(desc['count']) is not int
                    or any(page[key] != desc[key] for key in ('kind', 'district', 'page'))
                    or not isinstance(rows, list) or not 1 <= len(rows) == desc['count'] <= 256):
                raise ValueError(f'{path.name}: descriptor mismatch')
            keys = [r['doorId' if k == 'Doors' else 'id'] for r in rows]
            if (sorted(set(keys)) != keys or ids.intersection(keys)
                    or not all(ID.fullmatch(key) for key in keys)):
                raise ValueError(f'{path.name}: invalid IDs')
            ids.update(keys)
            layout['DistrictById'].update(dict.fromkeys(keys,d))
            layout[k].extend(rows)
    if pages != set(folder.glob('SJ_*.json')):
        raise ValueError('unindexed SJ022 pages')
    lots = layout['Lots']
    standing = {l['id'] for l in lots if l['kind'] != 'OpenAir'}
    fronts = {l['id'] for l in lots if l['apertureKind'] == 'OpenStorefront'}
    arcades = {r['id'] for r in layout['Connectives'] if r['subfamily'] == 'MarketArcade'}
    primary = {d['buildingId'] for d in layout['Doors'] if d['from'].startswith('PUB_')}
    index = layout['BuildingsIndex']
    modular = {lot['id'] for lot in lots if lot['kind'] == 'Modular'}
    rooms = layout['Spaces']
    if (len(standing) != EXPECTED_STANDING or index['standingBuildingCount'] != len(standing)
            or len(lots) != 468 or len(lots)-len(standing) != index['openAirStructureCount']
            or len(fronts) != EXPECTED_FRONTS or index['openStorefrontCount'] != len(fronts)
            or primary != standing-fronts or len(arcades) != 21
            or not 240 <= len(layout['Doors']) == layout['DoorsIndex']['doorCount'] == EXPECTED_DOORS <= 1024
            or len(rooms) != EXPECTED_ROOMS or {r['buildingId'] for r in rooms} != standing
            or sum(r['buildingId'] in modular for r in rooms) != index['modularRoomCount']
            or len(modular) != 456 or index['modularRoomCount'] != 847
            or not 1 <= len(layout['Cover']) == EXPECTED_COVERS <= 4096
            or {r['ownerId'] for r in layout['Cover']} != {l['id'] for l in lots} | arcades
            or len(layout['Connectives']) != 131 or len(layout['Stalls']) != 290
            or len(layout['Scenes']) != 250 or len(layout['Berths']) != 84):
        raise ValueError('incomplete SJ0220 layout')
    layout['Motion'] = read_json(folder / 'ShuangjinMotion.json', INDEX_SHA256['Motion'])
    if layout['Motion']['schemaVersion'] != 1 or len(layout['Motion']['speedCmSec']) != 6:
        raise ValueError('Invalid motion controls')
    return layout


def _encode(data):
    _validate(data)
    return (json.dumps(data, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode('utf8')


def _page(path, number):
    return path.with_name(f'{path.stem}_{number:03}.json')


# Columnar wire format for the enriched placement tables. Store the common
# field names once per shard; the last cell holds variant-specific fields.
PLACEMENT_FIELDS = ('id', 'ownerId', 'spaceId', 'variant', 'layer', 'locationCm', 'offsetCm',
                    'yawDeg', 'supportId', 'shelteredInterior', 'materialClass', 'motionIds',
                    'sourceId', 'connectorIds')


def _header(path):
    header = dict(schemaVersion=1, revision=REVISION, table=path.stem)
    if re.fullmatch('Placement_D[1-6]', path.stem):
        header['columns'] = [*PLACEMENT_FIELDS, 'extra']
    return header


def _unpack_placement(cells):
    if not isinstance(cells, list) or len(cells) != len(PLACEMENT_FIELDS)+1:
        raise ValueError('bad placement column count')
    extra = cells[-1]
    if not isinstance(extra, dict) or extra.keys() & set(PLACEMENT_FIELDS):
        raise ValueError('ambiguous placement fields')
    return dict(zip(PLACEMENT_FIELDS, cells[:-1], strict=True)) | extra


def _safe_table_path(path):
    if path.suffix != '.json' or not ID.fullmatch(path.stem) or '..' in path.parts:
        raise ValueError('unsafe table path')
    if path.is_symlink() or any(parent.is_symlink() for parent in path.parents):
        raise ValueError('table path must not cross symlinks')


def write_table(path, rows):
    """Canonical sorted, hash-bound shards; publish the index last."""
    _safe_table_path(path)
    header = _header(path)
    records = sorted(rows, key=lambda r: r['id'])
    if not records or len({r['id'] for r in records}) != len(records):
        raise ValueError('empty or duplicate table IDs')
    # Count the serialized envelope (including the final LF) and each comma.
    # Recompute it as page numbers acquire more digits, not for every row.
    pages, batch = [], []
    size = len(_encode(dict(header, page=1, rows=[])))
    for row in records:
        if not ID.fullmatch(row['id']):
            raise ValueError('invalid table ID')
        if 'columns' in header:
            extra = {k:v for k,v in row.items() if k not in PLACEMENT_FIELDS}
            row = [*(row[k] for k in PLACEMENT_FIELDS), extra]
        length = len(_encode(row)) - 1  # no per-row LF inside the array
        if batch and (len(batch) == 256 or size + 1 + length > PAGE_BYTES):
            pages.append(batch)
            if len(pages) >= 512:
                raise ValueError('table exceeds page budget')
            batch = []
            size = len(_encode(dict(header, page=len(pages)+1, rows=[])))
        size += length + int(bool(batch))
        if size > PAGE_BYTES:
            raise ValueError('oversized record')
        batch.append(row)
    pages.append(batch)
    outputs, parts = {}, []
    for i, rows in enumerate(pages, 1):
        raw = _encode(dict(header, page=i, rows=rows))
        if not rows or len(raw) > PAGE_BYTES:
            raise ValueError('oversized record')
        outputs[_page(path, i)] = raw
        parts.append(dict(page=i, count=len(rows), sha256=sha256(raw).hexdigest()))
    outputs[path] = _encode(dict(header, count=len(records), parts=parts))
    if len(outputs[path]) > PAGE_BYTES or any(p.is_symlink() for p in outputs):
        raise ValueError('unsafe output or oversized index')
    path.parent.mkdir(parents=True, exist_ok=True)
    for p, raw in outputs.items():
        p.write_bytes(raw)
    return len(parts)


def read_table(path):
    _safe_table_path(path)
    index = read_json(path)
    header = _header(path)
    if (re.fullmatch('Placement_D[1-6]', path.stem)
            and type(index.get('revision')) is int
            and index['revision'] in COMPAT_PLACEMENT_REVISIONS):
        header = dict(header, revision=index['revision'])
    if (not header.items() <= index.items() or not isinstance(index['parts'], list)
            or not 1 <= len(index['parts']) <= 512
            or type(index['count']) is not int or type(index['revision']) is not int):
        raise ValueError(f'{path.name}: bad index')
    rows = []
    for i, desc in enumerate(index['parts'], 1):
        if not isinstance(desc['sha256'], str) or not re.fullmatch(r'[a-f0-9]{64}', desc['sha256']):
            raise ValueError(f'{path.name}: invalid digest')
        page = read_json(_page(path, i), desc['sha256'])
        if (not header.items() <= page.items() or type(page['revision']) is not int
                or i != desc['page'] or i != page['page']
                or not isinstance(page['rows'], list) or type(page['page']) is not int
                or type(desc['page']) is not int or type(desc['count']) is not int
                or not 1 <= len(page['rows']) == desc['count'] <= 256):
            raise ValueError(f'{path.name}: bad shard {i}')
        if 'columns' in header:
            rows.extend(_unpack_placement(r) for r in page['rows'])
        else:
            rows.extend(page['rows'])
    ids = [row['id'] for row in rows]
    if (len(rows) != index['count'] or ids != sorted(set(ids)) or not all(ID.fullmatch(k) for k in ids)
            or set(path.parent.glob(f'{path.stem}_[0-9][0-9][0-9].json')) !=
            {_page(path, i+1) for i in range(len(index['parts']))}):
        raise ValueError(f'{path.name}: incomplete, stale or duplicate rows')
    return rows


# One count home per stem. Each set of alternative envelopes describes different
# physical functions (e.g. tables, benches, wardrobes, screens), in cm.
OBJECTS = {
    # A foot loom, winding wheel, spools, swift, thread frame and basket.
    'Weaving': (6, [(150, 158, 178), (103, 56, 111), (56, 31, 29),
                    (71, 55, 72), (122, 45, 182), (65, 59, 47)]),
    # Draper's counter and fittings, display rails, sewing and packing.
    'SilkShop': (7, [(151, 78, 94), (83, 54, 38), (47, 58, 13),
                     (155, 59, 206), (138, 45, 123), (57, 34, 56),
                     (148, 65, 82)]),
    'CrestCraft': (13, [
        (148, 74, 83), (94, 46, 31),    # paper counter and cutting board
        (124, 61, 94), (142, 63, 87),   # kettle range and travel bench
        (123, 66, 149), (136, 54, 196), # book press and scripture cabinet
        (142, 73, 138), (184, 50, 216), # weighing desk and incense cases
        (183, 87, 96), (84, 45, 32),    # packing counter and mixing set
        (164, 68, 151), (132, 53, 198),  # ventilated rack and votive case
        (94, 53, 178),                   # pack and travelling hat
    ]),
    'Furniture': (65, [(150,80,78),(62,58,46),(184,92,55),(130,52,198),(115,42,96),(140,34,176)]),
    'Registry': (35, [(156,66,96), (54,36,16), (132,80,197), (198,70,96),
                      (151,90,176), (168,62,156), (33,28,43), (176,80,198),
                      (156,64,62), (152,72,96), (66,44,32), (143,54,192),
                      (190,94,194), (108,77,86), (142,63,117), (194,84,93),
                      (72,46,26), (176,58,194), (174,74,157), (192,88,80),
                      (106,58,10), (196,98,160), (152,44,16),
                      (119,44,96), (119,44,96), (119,44,96), (119,44,96),
                      (119,44,96), (119,44,96), (133,53,198), (134,54,198),
                      (136,55,198), (136,55,198), (136,55,198), (133,53,198)]),
    'Atelier': (45, [(158,78,94), (45,42,72), (74,43,48),
                     (176,68,194), (112,38,45), (175,76,77),
                     (81,47,26), (172,68,98), (78,46,10),
                     (54,33,57), (151,43,195), (108,48,179),
                     (194,98,158), (75,37,61), (150,45,184),
                     (127,68,164), (118,65,79), (64,39,24),
                     (78,48,20), (66,52,55), (85,49,25),
                     (139,76,125), (173,68,99), (71,43,36),
                     (51,47,85), (146,49,166), (113,46,189),
                     (176,72,79), (119,48,149), (64,42,18), (197,74,72),
                     (70,38,82), (74,39,31), (132,54,196),
                     (82,49,26), (88,48,26), (148,69,96),
                     (105,40,82), (132,56,198), (78,43,46),
                     (49,39,65), (135,54,196), (132,54,197),
                     (77,41,23), (85,51,24)]),
    'Decor': (62, [(31,25,42),(55,36,24),(24,24,35),(64,14,48),(48,35,12),(35,22,28)]),
    'Stall': (36, [(240,160,265),(180,92,96),(132,74,138),(170,120,218)]),
    'Goods': (56, [(38,26,18),(62,38,30),(34,34,52),(48,36,15),(28,22,25),(40,28,20)]),
    'Freight': (45, [(105,69,75),(85,58,55),(64,64,96),(120,80,74)]),
    'Fishing': (26, [(88,62,52),(42,42,96),(175,26,18),(70,45,38)]),
    'Amenity': (30, [(150,48,50),(102,66,88),(60,60,110),(95,95,85)]),
    'Sign': (62, [(72,12,130),(148,14,52),(52,9,170),(85,18,86),(190,10,48)]),
    'Domestic': (29, [(62,62,55),(88,56,104),(130,55,160),(50,45,48)]),
    'Garden': (30, [(46,46,92),(92,58,145),(64,64,160),(128,80,94)]),
    'Ritual': (22, [(64,64,126),(95,55,96),(45,45,88),(80,80,110)]),
    # Framed shuttle and plum samples under the D5 eaves.
    'SilkBanner': (2, [(86, 14, 110), (91, 16, 112)]),
    # Individually sized pieces on the dry stones outside 034–037.
    'CrestSign': (3, [(71, 11, 101), (82, 14, 107), (70, 14, 120)]),
    'CrestWork': (7, [
        (96, 44, 116), (132, 56, 133), (91, 46, 163), (150, 177, 64),
        (208, 91, 112), (201, 85, 149), (154, 59, 90),
    ]),
    # South Orchard Cross. The hanging fruit is part of the tree or
    # rack, not a field of separately instanced loose pieces.
    'Persimmon': (4, [(460, 445, 427), (412, 450, 475), (365, 405, 415), (370, 320, 340)]),
    'Orchard': (5, [(184, 95, 69), (126, 74, 74), (198, 90, 165), (118, 56, 63), (74, 66, 88)]),
    'Harvest': (6, [
        (82, 106, 237), (177, 56, 89), (114, 107, 50),
        (153, 70, 119), (199, 76, 215), (101, 90, 119),
    ]),
    # Garland Z is the complete catenary drop, not the paper lantern height.
    'LanternGarland': (4, [(520,38,96),(640,41,114),(760,44,128),(880,48,138)]),
    'StreetLantern': (6, [(40,40,63),(46,46,59),(37,37,65),(49,44,62)]),
    'InteriorLamp': (6, [(28,28,42),(40,28,36),(34,34,52),(26,26,46)]),
    'HearthEmbers': (4, [(74,58,34),(89,72,45),(52,52,55),(95,65,36)]),
    'SignalBeacon': (4, [(170,170,220),(180,180,196),(142,142,260),(165,165,284)]),
    'Ceramic': (32, [(10,10,8),(22,22,12),(28,22,4),(16,16,23),(9,9,13),(26,5,3),(24,18,7),(14,14,9)]),
    'Document': (24, [(24,18,4),(31,9,9),(34,24,1),(18,12,3)]),
    'Textile': (24, [(48,34,10),(64,38,15),(85,52,16),(38,32,9)]),
    'Personal': (24, [(16,12,8),(24,10,5),(12,12,14),(20,14,6)]),
    'Meal': (20, [(22,18,9),(28,22,8),(16,14,6),(34,24,12)]),
    'Medicine': (20, [(8,8,14),(12,12,18),(18,11,7),(10,10,16)]),
    'Wear': (50, [(46,24,0.4),(32,22,0.3),(65,14,0.5),(28,18,0.6)]),
}
# Thin bound floor covers. They span the walk only as fitted, non-blocking
# contact surfaces. The DCC room and FBX checks enforce the original floor.
FLOOR_MATS = {
    'SM_Trace_Wear_33': (192, 526, .7),
    'SM_Trace_Wear_34': (158, 264, .7),
    'SM_Trace_Wear_35': (174, 342, .7),
    'SM_Trace_Wear_36': (186, 342, .7),
    'SM_Trace_Wear_37': (192, 578, .7),
    'SM_Trace_Wear_38': (168, 460, .7),
    'SM_Trace_Wear_39': (194, 580, .7),
    'SM_Trace_Wear_40': (194, 500, .7),
    'SM_Trace_Wear_41': (180, 314, .7),
    'SM_Trace_Wear_42': (192, 330, .7),
    'SM_Trace_Wear_43': (186, 492, .7),
    'SM_Trace_Wear_44': (192, 528, .7),
    'SM_Trace_Wear_45': (140, 592, .7),
    'SM_Trace_Wear_46': (132, 554, .7),
    'SM_Trace_Wear_47': (132, 576, .7),
    'SM_Trace_Wear_48': (142, 616, .7),
    'SM_Trace_Wear_49': (174, 308, .7),
    'SM_Trace_Wear_50': (188, 332, .7),
}
# One-off commissions do not take the dimensions of the repeating six-piece sets.
CUSTOM_SPANS = {
    **FLOOR_MATS,
    'SM_Trade_Sign_52': (52, 8, 143),   # indigo boat banner
    'SM_Trade_Sign_53': (150, 15, 63),  # bonded tea
    'SM_Trade_Sign_54': (145, 14, 58),  # shipping guild
    'SM_Trade_Sign_55': (51, 8, 158),   # southbound courier
    'SM_Trade_Sign_56': (85, 16, 89),   # household blessing
    'SM_Trade_Sign_57': (76, 12, 143),
    'SM_Trade_Sign_58': (116, 14, 89),
    'SM_Trade_Sign_59': (76, 16, 99),
    'SM_Trade_Sign_60': (56, 10, 148),
    'SM_Trade_Sign_61': (102, 14, 82),
    'SM_Trade_Sign_62': (49, 9, 150),
    'SM_Int_Furniture_49': (108, 58, 63),  # low drawer chest
    'SM_Int_Furniture_50': (116, 56, 76),  # folio cabinet
    'SM_Int_Furniture_51': (168, 80, 96),  # two-compartment grain coffer
    'SM_Int_Furniture_52': (160, 78, 96),  # split-cane sales counter
    'SM_Int_Furniture_53': (164, 50, 84),  # tea parcel return
    'SM_Int_Furniture_54': (176, 68, 236),  # hoop and sieve rack
    'SM_Int_Furniture_55': (172, 88, 78),  # split-cane bench
    'SM_Int_Furniture_56': (68, 72, 219),  # reed cradle
    'SM_Int_Furniture_57': (158, 112, 213),  # open millet bins
    'SM_Int_Furniture_58': (172, 55, 236),  # potter's display rack
    'SM_Int_Furniture_59': (154, 128, 214),  # foot-treadle loom
    'SM_Int_Decor_49': (65, 64, 63),  # unfinished basket
    'SM_Int_Decor_50': (66, 46, 19),  # spice measures
    'SM_Int_Decor_51': (70, 42, 49),  # open tea case
    'SM_Int_Decor_52': (68, 36, 10),  # weaving tools and spare splints
    'SM_Int_Decor_53': (54, 42, 54),  # handled market basket
    'SM_Int_Decor_54': (76, 36, 79),  # merchant's balance
    'SM_Int_Decor_55': (78, 36, 39),  # stapled bowl and repair tools
    'SM_Int_Decor_56': (104, 66, 26),  # pinned bolt and shears
    'SM_Int_Furniture_60': (188, 84, 178),  # rope jack
    'SM_Int_Furniture_61': (232, 86, 88),   # carved rib and spar bench
    'SM_Int_Furniture_62': (167, 74, 187),  # sailcloth roller rack
    'SM_Int_Furniture_63': (176, 90, 196),  # net frame
    'SM_Int_Furniture_64': (168, 77, 96),   # divided chandler's counter
    'SM_Int_Furniture_65': (190, 103, 74),  # sailmaker's box bed
    'SM_Int_Decor_57': (70, 37, 43),   # splicing fid and coil
    'SM_Int_Decor_58': (117, 58, 31),  # adze and scarf joint
    'SM_Int_Decor_59': (80, 48, 21),   # palm and patch kit
    'SM_Int_Decor_60': (86, 42, 36),   # floats and shuttles
    'SM_Int_Decor_61': (66, 44, 54),   # rigging blocks on a bight
    'SM_Int_Decor_62': (74, 42, 39),   # open personal sewing chest
    'SM_Trade_Sign_44': (448, 70, 117),  # grain pendant and sheaf
    'SM_Trade_Sign_45': (112, 98, 142),  # porcelain roundel
    'SM_Trade_Sign_46': (420, 41, 109),  # dyer's cloth samples
    'SM_Trade_Sign_47': (120, 72, 135),  # loop and splice
    'SM_Trade_Sign_48': (141, 88, 154),  # rib and caulking flag
    'SM_Trade_Sign_49': (118, 61, 136),  # sailmaker's panel
    'SM_Trade_Sign_50': (140, 84, 149),  # net with floats
    'SM_Trade_Sign_51': (476, 86, 119),  # chandler's valance
    'SM_Trade_Freight_44': (554, 246, 187),  # sampan under repair
    'SM_Trade_Freight_45': (512, 148, 643),  # sail on a drying frame
    'SM_Trade_Sign_43': (572, 110.16, 178.09),  # lettered shop shade with woven roundel
    'SM_Trade_Domestic_29': (56, 56, 130),  # soaking vat with bent splints
    'SM_Trade_Freight_41': (782.54, 210, 567.05),  # spanning derrick and wet sling
    'SM_Trade_Freight_42': (264.62, 140, 88),      # chocked handcart
    'SM_Trade_Freight_43': (120.82, 82.10, 68),    # slatted tea case
}
# Actual bearings in the bottom-centred local frame. A cart's load bears on
# the deck, below the top of its tyres. The derrick straddles the promenade.
CUSTOM_SOCKETS = {
    'SM_Trade_Freight_41': dict(Support=[10.22,0,0], Inland=[-337.78,0,0],
                                Sheave=[340.22,0,548], Top=[340.22,-7,567.05],
                                Lantern=[-358.78,-81,303]),
    'SM_Trade_Freight_42': dict(Support=[-57.31,58,0], Top=[-62.31,-1.05,55]),
    'SM_Trade_Freight_43': dict(Support=[0,-25.95,0], Top=[-39,1.05,68]),
}
# Authored on specific public structures, independently of the generated
# stall and scene pitches. Both the writer and the reader check these IDs.
SITE_TRADES = {
    'Slipway_Skiff': 'SM_Trade_Freight_44',
    'Slipway_Sail': 'SM_Trade_Freight_45',
    'QuayLift_Derrick': 'SM_Trade_Freight_41',
    'QuayLift_Cart': 'SM_Trade_Freight_42',
    'QuayLift_Case': 'SM_Trade_Freight_43',
    'Basketry_SoakTub': 'SM_Trade_Domestic_29',
}
# Hung from the fascia face. The mesh extends toward -Y from the socket.
FITTED_SIGNS = {
    'BLD_D1_066_Sign': ('SM_Trade_Sign_47', (-239, -323, 344)),
    'BLD_D1_067_Sign': ('SM_Trade_Sign_48', (-268, -384, 344)),
    'BLD_D1_068_Sign': ('SM_Trade_Sign_49', (-221, -520, 333)),
    'BLD_D1_069_Sign': ('SM_Trade_Sign_50', (-252, -339, 344)),
    'BLD_D1_070_Sign': ('SM_Trade_Sign_51', (0, -327, 344)),
    'BLD_D2_097_Sign': ('SM_Trade_Sign_43', (0, -325, 344)),
    'BLD_D2_102_Sign': ('SM_Trade_Sign_44', (0, -283, 344)),
    'BLD_D2_103_Sign': ('SM_Trade_Sign_45', (-206, -520, 333)),
    'BLD_D2_104_Sign': ('SM_Trade_Sign_46', (0, -252, 344)),
}
# Side saddles reach 1.82 cm behind the centre fascia cleat.
CUSTOM_MIN_XY = {
    'SM_Trade_Sign_43': (-286, -108.34),
    'SM_Trade_Sign_44': (-224, -70),
    'SM_Trade_Sign_45': (-56, -98),
    'SM_Trade_Sign_46': (-210, -41),
    'SM_Trade_Sign_47': (-60, -72),
    'SM_Trade_Sign_48': (-70.5, -88),
    'SM_Trade_Sign_49': (-59, -61),
    'SM_Trade_Sign_50': (-70, -84),
    'SM_Trade_Sign_51': (-238, -86),
}
EXPECTED_MODELS = 1036
EXPECTED_COUNTED = 814
EXPECTED_ART_RULES = 1277
FAMILIES = {
    'Interiors': (26, 'Int', 'Furniture Decor Registry Atelier CrestCraft Weaving SilkShop', 'FurnitureWoodWrapDry HouseholdClampDry TextilesCeramicsClampDry'),
    'Props': (27, 'Trade', 'Stall Goods Freight Fishing Amenity Sign Domestic Garden Ritual CrestSign CrestWork Persimmon Orchard Harvest SilkBanner',
              'TimberWrap TradeClamp StreetDressingClamp'),
    'Lighting': (28, 'Light', 'StreetLantern LanternGarland InteriorLamp HearthEmbers SignalBeacon',
                 'LanternFixturesClamp LanternEmissiveClamp'),
    'Details': (30, 'Trace', 'Ceramic Document Textile Personal Meal Medicine Wear', 'HouseholdClamp'),
}
HULLS = {  # length, beam, draft, rig height above waterline
    'Junk': [(1280,416,108,1240),(1190,382,96,1090),(1380,420,112,1370),(1230,400,108,1170)],
    'Merchant': [(970,310,86,815),(1030,325,92,870),(940,302,80,752),(1050,342,90,890)],
    'Fishing': [(650,213,54,380),(705,230,60,410),(685,218,55,320),(620,198,52,278)],
    'Sampan': [(410,142,34,105),(438,150,38,128),(384,132,32,92),(424,144,36,112)],
    'Utility': [(374,146,36,124),(398,150,38,136)],
}


def _row(folder, art, category, stem, span, slots, *, low_z=0, low_xy=None, pivot='BottomCenter',
         sockets=None, collision='UBX', **fields):
    x, y, z = span
    u, v = low_xy if low_xy is not None else (-x/2, -y/2)
    return dict(id=stem, variant=stem, artId=f'ART-{art:03}', category=category,
                mesh=f'Staging/Meshes/Shuangjin/{folder}/{stem}.fbx', slots=slots.split(),
                boundsCm=[u,v,low_z,u+x,v+y,low_z+z], spanCm=list(span), pivot=pivot,
                sockets=sockets or {}, collision=collision, counted=folder in FAMILIES, **fields)


def _objects():
    for folder, (art, prefix, categories, materials) in FAMILIES.items():
        for category in categories.split():
            count, envelopes = OBJECTS[category]
            slots = materials
            if folder == 'Details':
                slots = {'Document':'LetteringClamp','Textile':'TextileClamp','Wear':'ContactClamp',
                         'Meal':'TradeClamp'}.get(category, materials)
            if category in ('Weaving', 'SilkShop'):
                # Hang the same patterned lengths inside and out. Keep
                # the sheltered copies dry through the existing master.
                slots = 'FurnitureWoodWrapDry TextileClampDry TextilesCeramicsClampDry'
            if category == 'SilkBanner':
                slots = 'TimberWrap TradeClamp TextileClamp'
            if category in ('Persimmon', 'Orchard', 'Harvest'):
                # Household carries the leaf greens and ripe amber skins.
                slots = 'TimberWrap TradeClamp HouseholdClamp'
            if category in ('Sign', 'CrestSign'):
                slots += ' LetteringClamp'
            for i in range(count):
                series, shape = divmod(i, len(envelopes))
                x, y, z = envelopes[shape]
                stem = f'SM_{prefix}_{category}_{i+1:02}'
                span = CUSTOM_SPANS.get(stem, (x + series, y + series//2, z))
                x, y, z = span
                if stem in FLOOR_MATS:
                    slots = 'HouseholdClampDry' if stem in ('SM_Trace_Wear_35', 'SM_Trace_Wear_40') else 'TextileClampDry'
                if category == 'Atelier':
                    if i+1 in (2, 4, 6, 11, 13, 27, 31, 38, 39, 41, 42):
                        detail = 'TextileClampDry'
                    elif i+1 in (3, 5, 7, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 29,
                                  32, 33, 34, 35, 36, 37, 40, 43, 44, 45):
                        detail = 'TradeClampDry'
                    else:
                        detail = 'JoineryClampDry'
                    slots = f'FurnitureWoodWrapDry {detail} TextilesCeramicsClampDry'
                if category == 'Registry':
                    if i+1 in (5, 22):
                        detail = 'TextileClampDry'
                    elif i+1 in (13, 14, 15, 17):
                        detail = 'TradeClampDry'
                    else:
                        detail = 'JoineryClampDry'
                    slots = f'FurnitureWoodWrapDry {detail} TextilesCeramicsClampDry'
                hanging = category in ('StreetLantern', 'Sign', 'CrestSign', 'SilkBanner', 'LanternGarland')
                pivot = 'Suspension' if hanging else 'ContactPlane' if category == 'Wear' else 'BottomCenter'
                # The fitted boards keep their original wind bindings after renumbering.
                cloth_sign = shape in (0,2) if i+1 <= 51 else i+1 in (52,55,57,60,62)
                fabric = ((category=='Sign' and cloth_sign) or (category=='Stall' and shape in (0,3))
                          or (category=='Domestic' and shape==2) or category=='LanternGarland'
                          or (category=='Goods' and i>=48) or stem=='SM_Trade_Freight_45')
                anchors = {'Suspension':[0,0,0]} if hanging else {'Support':[0,0,0], 'Top':[0,0,z]}
                if stem in CREST_TEA:
                    anchors['Steam'] = list(CREST_TEA[stem][0])
                if category == 'LanternGarland':
                    anchors = {'Left':[-x/2,0,0], 'Right':[x/2,0,0]}
                # Reuse the dark quayside granite for the tray weights.
                faces = slots+' CanalMasonryWrap' if stem == 'SM_Trade_CrestWork_04' else slots
                yield _row(folder, art, category, stem, span, faces, fabric=fabric,
                           pivot=pivot, low_z=-z if hanging else 0,
                           low_xy=CUSTOM_MIN_XY.get(stem),
                           sockets=CUSTOM_SOCKETS.get(stem, anchors),
                           collision='none' if art == 30 else 'UBX')


LANTERN_CLEAT_Z = 315


def lantern_mounts(half):
    """Bay axis and sign setback, shared by the model and its fixtures."""
    if half<=330:
        return (half-20+181)/2, -19
    return (half-27+218)/2, -10


def kit_side_reach(stem,typology):
    if typology=='PartyShophouse':
        return 0
    if stem in TIGHT_SIDE_KITS:
        return 8
    return 8 if stem in LANTERN_SIDES and stem not in LANTERN_TOWERS else 55


def _buildings(layout):
    grouped = defaultdict(list)
    for lot in layout['Lots']:
        if lot['kind'] != 'OpenAir':
            grouped[lot['design']].append(lot)
    for stem, lots in grouped.items():
        lot = lots[0]
        width, depth = (max(axis)-min(axis) for axis in zip(*lot['footprintCm']))
        # In v3 a single kit can host both a storefront and a working door.
        # Quantize only after rotating the common local mount into world cm.
        sockets = {'Door_01':[0,-depth/2,0]}
        for instance in lots:
            if instance['footprintCm'] != lot['footprintCm']:
                raise ValueError(f'{stem}: inconsistent local footprint')
            for door in layout['Doors']:
                if door['buildingId'] == instance['id']:
                    key = door['doorId'].removeprefix(instance['id']+'_')
                    if key == 'UpperDoor_01':
                        # A west-running screen on the deep Lantern Street
                        # row leaves the full 160 cm approach beside the well.
                        sockets[key] = {
                            'SM_Kit_D4_03': [40, 140, 360],
                            'SM_Kit_D4_16': [40, 140, 360],
                            'SM_Kit_D2_11': [45, 221, 360],
                            'SM_Kit_D1_16': [45, 221, 360],
                        }.get(stem, [0, 140, 360])
                    elif key == 'Door_02':
                        sockets[key] = [0,-200,0]
                    pos = transform_cm(sockets[key], instance['centerCm'], instance['yawDeg'])
                    if math.dist(pos,door['locationCm']) > 1:
                        raise ValueError(f'{stem}: inconsistent {key}')
        rooms = [r for r in layout['Spaces'] if r['buildingId'] == lot['id']]
        # Exterior pegs and fretwork are carved timber; reserve a dedicated
        # section for the transmission mask without merging dry and wet wood.
        slots = 'TimberWrap PlasterWrap RoofTileWrap StoneWrap LatticeClamp TimberWrapDry'
        if lot['kind'] == 'Modular':
            if stem in CREST_HOUSES:
                peak = CREST_HOUSES[stem]
                if stem in CREST_SIGNS:
                    _, (x, back, z) = CREST_SIGNS[stem]
                    sockets['TradeSign'] = [x, -depth/2+back, z]
            else:
                roof_rise = (155, 185, 186, 212, 225, 243, 264, 190, 210, 235, 225, 150, 206,
                             214, 252, 270, 186, 231)
                peak = max(r['clearBoxCm'][5] for r in rooms) + roof_rise[kit_style(stem)]
            sockets.update({f"Floor_{r['floor']}":r['anchorCm'] for r in rooms})
            if any(l['storefrontFrame'] for l in lots):
                sockets['Storefront'] = sockets['Door_01']
            # Stop gable returns at party walls. Allow stepped footings where
            # adjacent lots of unequal elevation share a Landscape vertex.
            extra = 2*kit_side_reach(stem,lot['typology'])
            # The short court drains behind its rear hip, with a tight
            # back wall in the slot under the Martial Hall. Keep the
            # storefront and every finished floor at the lot origin.
            rear = 8 if stem in SHORT_COURTS else 55
            yield _row('Kits',22,'Kit',stem,(width+extra,depth+55+rear,peak+105),slots,
                       low_xy=(-(width+extra)/2,-depth/2-55),low_z=-105,
                       pivot='FinishedGround',sockets=sockets,typology=lot['typology'])
            continue
        names = [stem]
        if stem.endswith('HarborShrine'):
            names.append('SM_Landmark_SignalTower')
        for name in names:
            tower = name.endswith('SignalTower')
            subset = [r for r in rooms if (r['layout'] in ('LM_BeaconDeck','LM_TowerStairs')) == tower]
            anchors = {r['layout']:r['anchorCm'] for r in subset}
            x, y = (540,540) if tower else (width,depth)
            pos = (560,340) if tower else (0,0)
            top = max(r['clearBoxCm'][5] for r in subset)
            for part in ('Ext','Int'):
                if not tower:
                    key = 'Door_01' if part == 'Ext' else 'Door_02'
                    anchors = {**{k:v for k,v in anchors.items() if k.startswith('LM_')},key:sockets[key]}
                overhang = 75 if part == 'Ext' else -10
                dx, dy = x+2*overhang, y+2*overhang
                north = pos[1]-dy/2
                if tower:
                    north = pos[1]-TOWER_RETURN_CM-(75 if part == 'Ext' else 0)
                    dy = pos[1]+dy/2-north
                height = top + (240 if part == 'Ext' else 0)
                if name == 'SM_Landmark_CanalWarehouse' and part == 'Ext':
                    height = 1300
                mats = slots if part == 'Ext' else 'TimberWrapDry PlasterWrapDry StoneWrapDry HouseholdClampDry JoineryClampDry'
                yield _row('Landmarks',25,name.split('_')[-1],f'{name}_{part}',(dx,dy,height+40),mats,
                           low_z=-40,low_xy=(pos[0]-dx/2,north),pivot='FinishedGround',sockets=anchors)
    for variant, rule in layout['DoorsIndex']['variants'].items():
        paired = variant in ('DoubleHinged','CourtyardGate')
        w = rule['clearWidthCm']/(2 if paired else 1)
        sliding = variant == 'SlidingLattice'
        yield _row('Doors',24,variant,f'SM_Door_{variant}_01',(w,12,rule['clearHeightCm']),
                   'TimberWrap TimberWrapDry HardwareClamp',low_xy=(-w/2 if sliding else 0,-6),
                   pivot='RailCenter' if sliding else 'LeftHinge',sockets={'Mount':[0,0,0]})


    for style, width in [('ArcadeBay',400),('FoldedShutter',420)]:
        yield _row('Doors',24,style,f'SM_Storefront_{style}_01',(width,72,340),
                   'TimberWrap TimberWrapDry JoineryClamp',pivot='Sill',
                   sockets={'Sill':[0,0,0],'Serving':[-width/2+40,0,100]},
                   clearWidthCm=240,clearHeightCm=280)


def _connectives(layout):
    """X follows the serving spline. Spans cross Y; street gates open along X.

    Deduplicate placements by design anchored on the canonical lowest-ID
    placement so all 60 baseline stems retain byte-identical catalog spans.
    """
    links = {r['id']:r for r in layout['Links']}
    by_design = defaultdict(list)
    for r in layout['Connectives']:
        by_design[r['design']].append(r)
    canonical = [
        min(group, key=lambda row: int(row['id'].rsplit('_', 1)[1]))
        for _, group in sorted(by_design.items())
    ]
    for r in canonical:
        category, stem = r['subfamily'], r['design']
        i = int(stem[-2:])
        clear = r['headroomClearCm']
        lane = links[r['linkId']]['widthCm']
        if category in ('Paifang', 'MarketArcade', 'OverheadSpan'):
            # Some cross-street spans specify less than the serving link.
            # Build to the stricter of the two, never lower a street ceiling.
            clear = max(clear, links[r['linkId']]['headroomMinCm'])
        sockets = {'Foot':[0,0,0]}
        low_z = 0
        slots = 'ConnectiveStoneClamp WeatheredPlasterClamp RoofTileWrap TimberWrap'
        if category == 'Paifang':
            if i == 7:
                low_z = -40
                clear = 420
                span = (600, 240, 620)
            else:
                span = (235+i*15,lane+420,740+35*i)
        elif category == 'MarketArcade':
            if i == 11:
                low_z = -40
                clear = 360
                span = (840, 520, 595)
            elif i in (9, 10):
                low_z = -48
                span = (840, 520, 601)
            else:
                span = (840,520,490+i*7)
            if i==1:
                # Rigid reed screens, copper fittings and fibre lashings.
                slots += ' TradeClamp StreetDressingClamp'
        elif category == 'OverheadSpan':
            if i == 13:
                low_z = -24
                clear = 355
                span = (560, 280, 440 - low_z)
            else:
                span = (180+35*(i%5),lane+160,clear+96+5*i)
            slots = 'TimberWrap BazaarClothClamp'
            if i == 13:
                slots += ' ConnectiveStoneClamp'
                # The eave sockets stay on the cloth rails inside the new posts.
                sockets.update(Left=[0,-90,440], Right=[0,90,440])
            else:
                sockets.update(Left=[0,-span[1]/2,span[2]],Right=[0,span[1]/2,span[2]])
        elif category == 'CourtyardWall':
            span = (450+30*i,96+5*i,352+6*i)
        elif category == 'MasonryRetain':
            if i in (11, 12):
                low_z = -240
                span = (960, 140, 385)
                slots = 'ConnectiveStoneClamp CurvedFlagstoneClamp TimberWrap'
            else:
                span = (280,280,45+i) if r['treePitBoundsCm'] else (480+50*i,180+22*i,165+35*i)
                if i in STAIR_LEVELS:
                    low_z = -48
                    curb = FORK_CURB if i==10 else 10
                    span = (*span[:2],max(STAIR_LEVELS[i])+curb-low_z)
                slots = 'ConnectiveStoneClamp CurvedFlagstoneClamp' + (' SoilWrap' if r['treePitBoundsCm'] else '')
        else:
            if i == 13:
                low_z = -20
                span = (188, 188, 265)
            else:
                span = [(192,192,223),(246,92,285),(135,140,205),(100,145,165),
                        (188,188,142),(62,62,137),(273,125,102),(175,175,129),
                        (220,80,239),(113,121,205),(95,108,153),(154,154,96)][i-1]
            slots = 'ConnectiveStoneClamp TimberWrap JoineryClamp'
        if clear:
            sockets['Clearance'] = [0,0,clear]
        yield _row('Connectives',33,category,stem,span,slots,sockets=sockets,low_z=low_z,
                   headroomClearCm=clear,fabric=category=='OverheadSpan')


def _waterfront(layout):
    for family, designs in HULLS.items():
        for i, (length, beam, draft, top) in enumerate(designs, 1):
            z = round(beam*0.4)
            sockets = {'LineA':[-length*0.35,0,z], 'LineB':[length*0.35,0,z], 'RigRoot':[0,0,z]}
            yield _row('Vessels',27,family,f'SM_Vessel_{family}_{i:02}',(length,beam,draft+top),
                       'WharfTimberWrap VesselsCanvasClamp TradeClamp',low_z=-draft,pivot='Waterline',
                       sockets=sockets,collision='UCX',fabric=family in ('Junk','Merchant'))
    mats = 'WharfTimberWrap CanalMasonryWrap JoineryClamp'
    for link in layout['Links']:
        stem = link['design']
        if not stem.startswith('SM_Port_'):
            continue
        a, b = link['pointsCm']
        category = stem.split('_')[2]
        # Long embankments are edge-to-edge repeat runs, never over-scale meshes.
        distance = math.dist(a[:2], b[:2])
        repeats = math.ceil(distance/4800)
        length = round(distance/repeats, 5)
        width = link['widthCm']+60
        top = max(a[2],b[2])+120+(220 if link['kind']=='bridge' else 0)
        sockets = {'Approach':[0,0,a[2]],'Exit':[length,0,b[2]]}
        if category in ('FreightPier','Landing','TimberBridge','StoneArch','WaterStair'):
            stations = (0.21,0.79) if link['kind']=='bridge' else (0.22,0.53,0.89)
            for i, t in enumerate(stations):
                for side in (-1,1):
                    sockets[f'Pile_{2*i+(1 if side<0 else 2):02}'] = [round(t*length,2),side*(width/2-35),0]
        yield _row('Waterfront',23,category,stem,(length,width,top+340),mats,
                   low_xy=(0,-width/2),low_z=-340,pivot='WaterDatum',sockets=sockets,repeats=repeats)
    for i in range(1,4):
        low_z = {1: -270, 2: -225, 3: -170}[i]
        top_z = 560 + 20 * i
        yield _row('Waterfront',23,'BoatShed',f'SM_Port_BoatShed_{i:02}',(690,530,top_z-low_z),
                   mats+' RoofTileWrap',low_z=low_z,pivot='WaterDatum',sockets={'Floor':[0,0,0]})
    yield _row('Water',21,'Estuary','SM_ShuangjinEstuaryWater',(247799,460000,0),'WaterWrap',
               low_xy=(-239799,-230000),pivot='World',collision='none')
    yield _row('Water',21,'Canal','SM_ShuangjinCanalNetwork',(17900,15500,0),'WaterWrap',
               low_xy=(SEAM_X_CM,-7200),pivot='World',collision='none')


def turning_lots(lots):
    """Keep the old public guard returns. These infill lots have their own
    sill stones, with no rear road to mark on the adjoining streets.
    """
    return [lot for lot in lots if lot['id'] not in COURT_LOTS and lot['id'] not in CARTWAY_SHOPS + SHIPYARD_LOTS]


def turning_links(links):
    """The new interior crossing shares the bridge's existing headstone.
    Its surveyed high point must not move the guard to the bridge mouth.
    """
    return [link for link in links if link['id'] not in SHIPYARD_ROADS]


def _streets(layout):
    for d in range(1,7):
        district = f'D{d}'
        lots = [r for r in layout['Lots'] if r['districtId'].startswith(district+'_')]
        turns = turning_lots(lots)
        bounds = [footprint_bounds(lot) for lot in turns]
        points = [(x+side*r['widthCm']/2,y+side*r['widthCm']/2,z) for r in turning_links(layout['Links'])
                  if r['ownerId']==district and r['kind'] in ('street','alley','quay','stair_street')
                  for x,y,z in r['pointsCm'] for side in (-1,1)]
        points.extend(p for r in layout['Links'] if r['ownerId']==district and r['kind']=='hub'
                      for p in r['pointsCm'])
        bollards = {f"{r['id']}_Bollard{side}":r[f'shore{side}Cm'] for r in layout['Berths']
                    if layout['DistrictById'][r['id']] == d for side in ('A','B')}
        points.extend(bollards.values())
        x,y,z = zip(*(points+[(a,b,lot['centerCm'][2]) for box,lot in zip(bounds,turns)
                              for a,b in (box[:2],box[2:])]))
        left, north, bottom = min(x)-240, min(y)-240, min(z)-220
        span = (max(x)+240-left,max(y)+240-north,max(z)+110-bottom)
        if d == 3:
            # Include the retained bench behind the east balustrade.
            span = (15000-left, span[1], 1340-bottom)
        anchors = {f"Sill_{r['id']}":transform_cm((0,r['footprintCm'][0][1],0),r['centerCm'],r['yawDeg'])
                   for r in lots if r['kind'] != 'OpenAir'}
        anchors.update(bollards)
        yield _row('Streets',20,'Street',f'SM_Street_{district}_Connections',span,
                   'StoneWrap WharfTimberWrap CanalMasonryWrap ContactClamp CurvedFlagstoneClamp'
                   + {4: ' RoofTileWrap', 5: ' SoilWrap'}.get(d, ''),low_xy=(left,north),
                   low_z=bottom,pivot='World',sockets=anchors)


def build_catalog(layout):
    rows = [*_objects(), *_buildings(layout), *_waterfront(layout), *_streets(layout), *_connectives(layout)]
    counts = Counter(r['category'] for r in rows if r['counted'])
    if (len(rows) != EXPECTED_MODELS or len({r['id'] for r in rows}) != EXPECTED_MODELS
            or sum(counts.values()) != EXPECTED_COUNTED
            or counts != {k:v[0] for k,v in OBJECTS.items()}):
        raise ValueError('SJ0220 catalog coverage mismatch')
    for row in rows:
        lo, hi = row['boundsCm'][:3], row['boundsCm'][3:]
        for point in row['sockets'].values():
            if any(not a <= v <= b for a, v, b in zip(lo, point, hi, strict=True)):
                raise ValueError(f"{row['id']}: socket outside nominal bounds")
    return {r['id']: r for r in sorted(rows, key=lambda r:r['id'])}


def validate_editor_readback(asset, *, row=None, settings=None, materials=None):
    """LINT-ART-08 editor half: pass a *reopened* asset after wiring, never the import task.

    `settings` maps editor property names to expected typed values, `materials`
    is the ordered set of expected material object paths from the wiring plan.
    Duck typing keeps this module usable without an editor or an engine import.
    """
    if not settings and row is None:
        raise ValueError('missing readback contract')
    for key, expected in (settings or {}).items():
        if asset.get_editor_property(key) != expected:
            raise ValueError(f'{asset.get_name()}: mismatched {key}')
    if row is None:
        if asset.get_name() in ('T_Shuangjin_Mask_PavingExclude','T_Shuangjin_Mask_InteriorDry'):
            # Compare typed enums here, not display strings or import-task defaults.
            import unreal as ue
            dry = asset.get_name().endswith('_InteriorDry')
            compression = ue.TextureCompressionSettings
            contract = dict(srgb=False, filter=ue.TextureFilter.TF_NEAREST,
                            compression_settings=compression.TC_VECTOR_DISPLACEMENTMAP if dry else compression.TC_GRAYSCALE,
                            mip_gen_settings=ue.TextureMipGenSettings.TMGS_NO_MIPMAPS,
                            lod_group=ue.TextureGroup.TEXTUREGROUP_WORLD,
                            address_x=ue.TextureAddress.TA_CLAMP, address_y=ue.TextureAddress.TA_CLAMP)
            if dry:
                contract['never_stream'] = True
            for key, expected in contract.items():
                if asset.get_editor_property(key) != expected:
                    raise ValueError(f'{asset.get_name()}: violated mask setting {key}')
        return
    if asset.get_name() != row['variant'] or not asset.get_path_name().startswith('/Game/Environment/Shuangjin/'):
        raise ValueError('unexpected mesh or engine primitive')
    nanite = row['artId'] in ('ART-020','ART-022','ART-023','ART-025') or (
        row['artId']=='ART-033' and row['category']!='OverheadSpan')
    import unreal as ue
    editor = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem)
    if editor.get_nanite_settings(asset).enabled != nanite:
        raise ValueError(f"{row['id']}: wrong Nanite flag")
    box = asset.get_bounding_box()
    for axis, nominal in zip('xyz', row['spanCm']):
        span = getattr(box.max, axis) - getattr(box.min, axis)
        if not math.isfinite(span) or abs(span - nominal) > max(1, nominal*0.01):
            raise ValueError(f"{row['id']}: imported {axis} span {span} cm")
    slots = asset.get_editor_property('static_materials')
    if not materials or len(slots) != len(row['slots']) or len(slots) != len(materials):
        raise ValueError(f"{row['id']}: missing material assignment")
    for slot, expected in zip(slots, materials):
        material = slot.get_editor_property('material_interface')
        if not material or not expected.startswith('/Game/') or material.get_path_name() != expected:
            raise ValueError(f"{row['id']}: default or unexpected material")
    for name, target in row['sockets'].items():
        socket = asset.find_socket(name)
        if not socket:
            raise ValueError(f"{row['id']}: missing imported {name}")
        pos = socket.get_editor_property('relative_location')
        delta = math.dist((pos.x,pos.y,pos.z),target)
        if not math.isfinite(delta) or delta > 1:
            raise ValueError(f"{row['id']}: displaced imported {name}")


def load_catalog(root=ROOT):
    """SJ022 is built against the final berth pins. No legacy refits."""
    path = root / 'Staging/City/Catalog.json'
    rows = read_table(path)
    expected = build_catalog(load_layout(root))
    if rows != list(expected.values()):
        raise ValueError('stale SJ022 catalog')
    return {row['id']:row for row in rows}


REFIT = ROOT / 'Saved/ShuangjinRefit'


def refit_streets():
    """Blender -b --factory-startup -P shuangjin_common.py -- --refit-streets.

    Rebuild the physical piles, rope turns, UBX and sockets together, never
    just override the socket at import. Keep the source FBXs immutable.
    """
    import build_shuangjin_world_infra as infra
    layout = load_layout()
    stock = load_catalog()
    infra.SHEETS = ROOT/'Saved/Previews/REM1-TA-IMPORT-MATS'
    for name, row in build_catalog(layout).items():
        if row == stock[name]:
            continue
        if row['category'] != 'Street':
            raise ValueError(f'unexpected refit {name}')
        infra.fbx.reset_scene_cm()
        asset = infra.PortMesh(row)
        infra.street(asset, layout, infra.terrain())
        obj = asset.create()
        infra.fbx.export_shuangjin_fbx(row, REFIT)
        infra.render(obj, 'Streets', 3, asset)


if __name__ == '__main__':
    import sys
    if '--' in sys.argv and '--refit-streets' in sys.argv[sys.argv.index('--')+1:]:
        sys.path.insert(0, str(Path(__file__).parent))
        refit_streets()
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument('--catalog', action='store_true', required=True)
        parser.parse_args()
        catalog = build_catalog(load_layout())
        count = write_table(ROOT / 'Staging/City/Catalog.json', catalog.values())
        load_catalog()
        print(f'SJ0220 revision {REVISION}: {len(catalog)} meshes, {EXPECTED_COUNTED} counted variants, {count} catalog pages')
