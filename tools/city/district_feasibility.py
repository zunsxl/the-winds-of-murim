"""Fail-closed offline feasibility checks for settled Shuangjin designs."""
from collections import Counter
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT/'tools/city'), str(ROOT/'tools/dcc')]
import city_surface as surface
import district_design as rules
from tools.ue_import import assemble_shuangjin as city
from build_shuangjin_scenes import box, reservations


def bearing(lo, hi):
    if not surface.outside(lo, hi):
        return None
    return dict(minCm=round(lo, 4), maxCm=round(hi, 4),
                shiftCm=round(-(lo + hi)/2, 6) if hi-lo <= 2*surface.CONTACT_CM else None)


def paved(mask, x, y):
    i, j = 504 + round(x/100), 504 + round(y/100)
    return not (0 <= i < mask.shape[1] and 0 <= j < mask.shape[0]) or bool(mask[j, i])


def aisle(place, catalog, lane):
    points = []
    for item in place['items']:
        size = catalog[item['object']]['spanCm']
        points.extend(rules.corners(item['at'], item.get('yaw', 0), size))
    xs, ys = zip(*points)
    w, d = [max(80, math.ceil(max(v)-min(v))) for v in (xs, ys)]
    yaw = place['yawDeg']
    anchor = city.sj.transform_cm(((min(xs)+max(xs))/2, (min(ys)+max(ys)+d)/2, 0),
                                  place['centerCm'], yaw)
    center = city.sj.transform_cm((0, -d-lane/2, 0), list(map(round, anchor)), yaw)
    return box(center, w, lane, yaw)


def inspect_design(design, *, require_meshes=False):
    area = design['area']
    if area not in {f'D{i}' for i in range(1, 7)}:
        raise ValueError('Unknown city district')
    layout, catalog = city.sj.load_layout(ROOT), city.sj.load_catalog(ROOT)
    static = reservations(layout, catalog)
    # Approved new objects have dimensions before their FBX is built. Use the
    # declared footprint for planning only. Integration requires the real mesh.
    if not require_meshes:
        for name, spec in design['newObjects'].items():
            catalog.setdefault(name, dict(spanCm=spec['sizeCm'], provisional=True))
    lanes = {r['id']: r['walkLaneClearCm'] for r in layout['Stalls']}
    mask = city.paving_mask()
    if surface.height_map(ROOT) is None or surface.street_surface(ROOT, area) is None:
        raise ValueError(f'{area}: hydrate terrain and street mesh before review')
    issues, feet, footprints = [], {}, []
    for key, group in design['planting'].items():
        for n, (_, x, y, _) in enumerate(group['points']):
            if paved(mask, x, y):
                issues.append(dict(kind='paving', id=f'{key}[{n}]', xy=[x,y]))
    for key, place in design['places'].items():
        items = place.get('items', [])
        missing = {i['object'] for i in items} - catalog.keys()
        for name in sorted(missing):
            issues.append(dict(kind='missingMesh', id=key, variant=name))
        if items and not missing and key.startswith(('STL_', 'SCN_')):
            lane = lanes.get(key, 220)
            if lane < 200 or static.blocked(aisle(place, catalog, lane), aisle=True):
                issues.append(dict(kind='aisle', id=key))
        for n, item in enumerate(items):
            name = item['object']
            if name in missing or not rules.grounded(item):
                continue
            ident = f'{key}_Item_{n}'
            at = list(item['at'])
            xyz = city.sj.transform_cm(at if len(at)==3 else [*at,0], place['centerCm'], place['yawDeg'])
            yaw = place['yawDeg'] + item.get('yaw', 0)
            shape = rules.corners(xyz, yaw, catalog[name]['spanCm'])
            for other, owner, pos, poly in footprints:
                if owner != key and math.dist(xyz[:2], pos[:2]) < 3000 and rules.polygons_hit(shape, poly, 1):
                    issues.append(dict(kind='overlap', id=ident, other=other))
            footprints.append((ident, key, xyz, shape))
            if name not in feet:
                if catalog[name].get('provisional'):
                    feet[name] = [(x,y,0) for x,y in rules.corners((0,0), 0, catalog[name]['spanCm'])]
                else:
                    feet[name] = surface.contacts(name, catalog[name], ROOT, city.batch)
            points = [city.sj.transform_cm(p, xyz, yaw) for p in feet[name]]
            if any(max(abs(x), abs(y)) > 50400 for x,y,z in points):
                raise ValueError(ident+' outside terrain')
            gaps = [z-surface.sample(x,y,z,ROOT,area) for x,y,z in points]
            problem = bearing(min(gaps), max(gaps))
            if problem:
                issues.append(dict(kind='contact', id=ident, **problem))
    return issues


def inspect_stage(design):
    import numpy as np
    from PIL import Image
    from tools.art import lint_art
    layout, catalog = city.sj.load_layout(ROOT), city.imported_catalog()
    area = design['area']
    rows = {r['id']:r for r in city.sj.read_table(city.STAGE/f'Placement_{area}.json')}
    issues = []
    for key, _, lo, hi in city.ground_probe_ranges(rows, catalog, design['places'], area):
        problem = bearing(lo, hi)
        if problem:
            issues.append(dict(kind='stagedContact', id=key, **problem))
    try:
        city.placements(layout, catalog)
    except (RuntimeError, ValueError) as exc:
        issues.append(dict(kind='assembly', id=str(exc)))
    covers = city._normalize_cover_boxes(layout['Cover'])
    with Image.open(city.TERRAIN/'T_Shuangjin_Mask_InteriorDry.png') as image:
        if image.size != (2048, 2048) or image.mode not in ('RGB', 'RGBA'):
            raise ValueError('Invalid interior dry mask')
        mask = np.asarray(image)
    for key, row in rows.items():
        roof = bool(city.effective_sheltered(row, covers))
        # A street mesh is authored in world space. Its pivot at city (0,0)
        # lies under a D2 building. Check occupied locations, not that origin.
        if row['variant'] == f'SM_Street_{area}_Connections':
            if any(row['locationCm']):
                issues.append(dict(kind='streetOrigin', id=key))
            continue
        if row['variant'] == 'SM_Landmark_SignalTower_Int':
            # T-ENG-25 explicitly exposes the upper deck. The shell pivot
            # coincides with the shrine below, so probe the deck itself.
            if roof or city.sample_dry_mask((-5760,22160,4440), mask):
                issues.append(dict(kind='exposedDeck', id=key))
            continue
        if roof != bool(city.sample_dry_mask(row['locationCm'], mask)):
            issues.append(dict(kind='shelter', id=key, roof=roof, at=row['locationCm']))
    for error in lint_art.check_assignments(city.STAGE, catalog, layout):
        issues.append(dict(kind='inventory', id=error))
    return issues


def check(plan_path, staged=False):
    plan = json.loads(plan_path.read_text(encoding='utf-8-sig'))
    design = json.loads(plan_path.with_name(plan['design']).read_text(encoding='utf-8-sig'))
    if not design.get('places') or not design.get('previews', {}).get('views'):
        raise ValueError('Missing planned geometry or preview evidence')
    if design['area'] != plan['area']:
        raise ValueError('District mismatch')
    issues = inspect_design(design, require_meshes=staged)
    if staged:
        issues += inspect_stage(design)
    return issues


def enforce(path, staged=False):
    findings = check(path, staged)
    if findings:
        report = ROOT/'Saved/Feasibility'/(path.stem + '.json')
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text(json.dumps(findings, indent=2, allow_nan=False), encoding='utf8')
        counts = dict(Counter(f['kind'] for f in findings))
        raise ValueError(f'{path.name} infeasible: {counts}. Details in {report}')


def check_revision(path, revision):
    import subprocess
    import re
    if not re.fullmatch('[0-9a-f]{40}', revision):
        raise ValueError('Invalid review revision')
    plan = json.loads(path.read_text(encoding='utf-8-sig'))
    inputs = [path, path.with_name(plan['design'])]
    paths = [str(p.resolve().relative_to(ROOT)) for p in inputs]
    paths.extend(['Content/Data', 'Staging/City', 'Staging/Terrain', 'Staging/Meshes/Shuangjin',
                  'docs/references/shuangjin-object-library.json'])
    if subprocess.run(['git','diff','--quiet',revision,'--',*paths],cwd=ROOT).returncode:
        raise ValueError('Review predates changes to design, placements, terrain or meshes')


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('plans', nargs='+', type=Path)
    parser.add_argument('--staged', action='store_true')
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    results = {}
    for path in args.plans:
        try:
            findings = check(path, args.staged)
        except (OSError, ValueError, KeyError, RuntimeError, IndexError, TypeError) as exc:
            findings = [dict(kind='invalidInput', id=str(exc))]
        results[path.name] = findings
        print(path.name, Counter(f['kind'] for f in findings), findings[:1], flush=True)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(results, indent=2, allow_nan=False), encoding='utf8')
    sys.exit(int(any(results.values())))
