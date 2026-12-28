"""Check the hair, brow and beard cards of delivered GLB files. No Blender, no working caches.

    python -B tools/dcc/shuangjin_r2/check_hair.py                     every GLB in Staging, writes hair.json
    python -B tools/dcc/shuangjin_r2/check_hair.py --ids 10 19 24      some people, the other rows stay while their GLB does
    python -B tools/dcc/shuangjin_r2/check_hair.py --worst 5           also print the five worst cards of each person
    python -B tools/dcc/shuangjin_r2/check_hair.py --folder DIR --out FILE.json      GLB files somewhere else

Python 3.12 with NumPy and SciPy. The exit code is 1 on any fault. hair.json has the form of the first pass.

The rule is in "Technical checks" of docs/character-model-standard.md: the nearest point of each card's root row lies
under 1 mm from the body, no card is reversed and no card has a warning. Distance is measured to the Body mesh in the
bind pose. **max_root_mm counts both directions**, as in the first pass. Two more numbers tell them apart:
floating_roots stand 1 mm or more off the skin, where a gap can be seen. sunk_roots lie 1 mm or more under it. hair_groom.py
sinks roots on purpose. How deep they may lie is audit_r2.UNDER_SKIN, 8 mm. The standard allows 1 mm and the
owner has not approved 8 mm yet.
sunk_roots are counted and printed whatever that limit is.

Warnings, with the limits of the first pass's hair_check.py:
floating-root  the first two rows stand off the skin by more than 4 mm
scalp-gap      both ends lie on the skin and the middle stands off by more than 12 mm. Free locks do not count
buried         no point of the card reaches the skin
clipping       more than 40% of the rows lie deeper than 10 mm
stretched      one step is longer than 20 mm and 2.5 times the usual step
fold           the card turns back on itself, or a triangle faces against its normals
collapsed-uv   a triangle without area on the map
lane           the card leaves its lane in the strand atlas
unreadable     a triangle does not stand between two neighbouring rows, or nothing shows which end is the root. The root is
               then the nearest point of the card, and no row is judged. No card of hair.py should give this

**Hua Yan (25) has rules of her own**, set by the coordinator on 26 December 2026. OWN holds them with the reason, and
hair.json repeats them in her row. Everybody else is measured as before.
surface        her skin and the moulded hair (bun and front), which share the slot M_SJ_HuaYan_Body. Her dress and the
               ornaments sculpted into the body share it too, so a root counts as standing on it only above the neck.
               Jewellery and the locked strips have other slots and hold no root
start on card  a root may lie within 3 mm of another card, if that card leads to the surface, directly or through others.
               A chain that ends in the air, or two cards that only hold each other, are floating roots. Such a card counts
               as floating-root whatever its distance is
scalp-gap      only when both ends lie above the neck, the joint neck_01. Tips may rest on her back
stretched      from 40 mm
sunk roots     at most audit_r2.HER_ROOTS, 6 mm, and never more than UNDER_SKIN allows
Only cards with the slot M_SJ2_HuaYan_Hair are measured. Her fine loose strands belong to the locked source (M_SJ_Damask).
"""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
from pathlib import Path
import struct
import sys

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_r2  # noqa: E402
import check_gltf  # noqa: E402
import core  # noqa: E402
import hair_atlas  # noqa: E402

first = core.first_pass('hair_check')           # its exact distance to a surface, signed, in mm
SLOT = 'M_SJ2_Hair'                             # straw and lashes have slots of their own
HER_SLOT, HER_SURFACE = 'M_SJ2_HuaYan_Hair', 'M_SJ_HuaYan_Body'
OWN = {'why': 'Her hair hangs to the waist in locks, and strands leave a lock along its whole length. The rule of the residents '
              'wants every card to start on the skin. The standard asks models outside the resident pipeline for a documented '
              'check with the same visible result: no root in the air, no gap at the scalp, no torn card.',
       'set_by': 'the coordinator, 26 December 2026', 'start_on_card_mm': 3., 'stretched_mm': 40., 'sunk_mm': audit_r2.HER_ROOTS,
       'surface': 'skin and moulded hair (bun and front)', 'scalp_gap': 'only when both ends lie above the neck'}
SAME = .0005                                    # repair_uv moves a corner by .0001, and rails and rows lie further apart


def lanes():
    """(kind, left, right, V of the root, V of the tip) of every lane. glTF counts V from the top."""
    return [(kind, a, b, 1. - top, 1. - foot) for kind in hair_atlas.LAYOUT for a, b, top, foot in hair_atlas.lanes(kind)]


LANES = lanes()


def lane_of(uv):
    """The lane that holds a card, or None."""
    for kind, a, b, root, tip in LANES:
        if a - SAME <= uv[:, 0].min() and uv[:, 0].max() <= b + SAME and root - SAME <= uv[:, 1].min() and uv[:, 1].max() <= tip + SAME:
            return kind, root, tip


def grid(uv, tri):
    """The points of a card row by row, in the order in which hair.py wrote them, or None.

    uv holds the points of one card in file order, tri its triangles as numbers of these points. Rows may be short, where
    the delivery took away a face without area. Every triangle has to stand between two neighbouring rows.
    """
    order = np.argsort(uv[:, 0])
    rail = np.empty(len(uv), 'i8')
    rail[order] = np.cumsum(np.r_[0, np.diff(uv[order, 0]) > SAME])
    row, seen, number = np.zeros(len(uv), 'i8'), set(), 0
    for k in range(len(uv)):
        if k and (rail[k] in seen or abs(uv[k, 1] - uv[k - 1, 1]) > SAME):
            seen, number = set(), number + 1
        seen.add(rail[k])
        row[k] = number
    if not number or not (np.ptp(row[tri], axis=1) == 1).all():
        return None
    return np.split(np.arange(len(uv)), np.flatnonzero(np.diff(row)) + 1)


def read(doc, buf, prim):
    """Positions, UVs, normals and the most influences of a primitive, and its triangles."""
    report = check_gltf.Report()
    a = {k: check_gltf.accessor(doc, buf, i, report) for k, i in prim['attributes'].items()}
    faces = check_gltf.accessor(doc, buf, prim['indices'], report).reshape(-1, 3).astype('i8')
    if report.errors or 'WEIGHTS_0' not in a or 'JOINTS_1' in a:
        raise ValueError('; '.join(report.errors[:3]) or 'hair without weights, or with more than four influences')
    return a['POSITION'].astype('d'), a['TEXCOORD_0'].astype('d'), a['NORMAL'].astype('d'), int((a['WEIGHTS_0'] > 0).sum(axis=1).max()), faces


def weld(xyz, uv):
    """One number per point. The export writes a point again where the tangent turns or where repair_uv moved a corner."""
    _, place = np.unique(xyz.astype('f4'), axis=0, return_inverse=True)
    place = place.ravel()
    order = np.lexsort((uv[:, 1], uv[:, 0], place))
    new = (np.diff(place[order]) > 0) | (np.abs(np.diff(uv[order], axis=0)) > SAME).any(axis=1)
    group = np.empty(len(xyz), 'i8')
    group[order] = np.cumsum(np.r_[0, new])
    _, at, same = np.unique(group, return_index=True, return_inverse=True)
    order = np.argsort(at)
    rank = np.empty(len(order), 'i8')
    rank[order] = np.arange(len(order))
    return at[order], rank[same.ravel()]


def judge(xyz, gaps, rows, against, buried, neck):
    """(names of the faults in the run of one card from root to tip, gap at its root, widest gap). rows: its points, root first."""
    warnings = []
    line = np.array([xyz[r].mean(axis=0) for r in rows]) * 1000.
    step = np.linalg.norm(np.diff(line, axis=0), axis=1)
    way = np.diff(line, axis=0) / np.maximum(step, 1e-9)[:, None]
    turn = np.degrees(np.arccos(np.einsum('ij,ij->i', way[:-1], way[1:]).clip(-1., 1.)))
    near = np.array([gaps[r].min() for r in rows])
    root = gaps[rows[0]][np.abs(gaps[rows[0]]).argmin()]
    if neck is None and near[:2].min() > 4.:
        warnings.append('floating-root')
    if len(near) > 2 and max(near[0], near[-1]) < 4. and near[1:-1].max() > 12. and (neck is None or min(line[0, 1], line[-1, 1]) > 1000. * neck):
        warnings.append('scalp-gap')
    if not buried and np.mean([gaps[r].max() < -10. for r in rows]) > .4:
        warnings.append('clipping')
    if step.max() > (20. if neck is None else OWN['stretched_mm']) and step.max() > 2.5 * np.median(step):
        warnings.append('stretched')
    if turn.max(initial=0.) > 125. or against:
        warnings.append('fold')
    return warnings, root, near.max()


def card(xyz, uv, normals, gaps, ids, tri, flat, at, ordered, neck=None):
    """Measure one card. ids are its points in file order, tri its triangles, flat their corners on the map, at its rows from
    grid(), ordered whether the file writes roots first. neck is the height of the neck in metres, for Hua Yan's rules only.
    chain() then judges her roots."""
    warnings, lane = [], lane_of(uv[ids])
    if lane is None:
        warnings.append('lane')
    where = xyz[tri] * 1000.
    cross = np.cross(where[:, 1] - where[:, 0], where[:, 2] - where[:, 0])
    against = int((np.einsum('ij,ij->i', cross, normals[tri].mean(axis=1)) < 0.).sum())
    if (np.abs(np.linalg.det(flat[:, 1:] - flat[:, :1])) < 1e-10).any():
        warnings.append('collapsed-uv')
    if gaps[ids].max() < -.25:
        warnings.append('buried')
    result = dict(kind=lane[0] if lane else 'other', triangles=len(tri), reversed_normals=against)
    if neck is not None:
        result['faces'] = xyz[tri]
    side = ends(uv, [ids[r] for r in at], lane) if at else 0
    if not at or not side and not ordered:
        # Say nothing about rows that nobody can name. The nearest point is the best that the root can be.
        best = ids[np.abs(gaps[ids]).argmin()]
        if neck is not None:
            result['root'] = xyz[[best]]
        return dict(result, root_mm=round(float(gaps[best]), 3), max_gap_mm=round(float(gaps[ids].max()), 3), at=np.round(xyz[best], 3).tolist(),
                    warnings=sorted({*warnings, 'unreadable', *(['fold'] if against else [])}))
    rows = [ids[r] for r in at][::side or 1]
    if neck is not None:
        result['root'] = xyz[rows[0]]
    more, root, widest = judge(xyz, gaps, rows, against, 'buried' in warnings, neck)
    return dict(result, root_mm=round(float(root), 3), max_gap_mm=round(float(widest), 3), warnings=sorted({*warnings, *more}),
                at=np.round(xyz[rows[0]].mean(axis=0), 3).tolist())


def ends(uv, rows, lane):
    """1 when only the first row lies at the root of the lane, -1 when only the last does, 0 when the map does not say."""
    if lane is None:
        return 0
    head, foot = ((uv[r, 1].mean() - lane[1]) / (lane[2] - lane[1]) < .1 for r in (rows[0], rows[-1]))
    return int(head) - int(foot)


def chain(cards, neck):
    """Hua Yan's roots. step is 0 for a card that starts on the surface, 1 for one that starts on such a card, and so on.

    The search begins at the surface, so cards that only hold each other are never reached. They stay without a step.
    """
    roots, faces = [c.pop('root') for c in cards], [c.pop('faces') for c in cards]
    owner = np.repeat(np.arange(len(cards)), [len(f) for f in faces])
    faces, reach = np.concatenate(faces), OWN['start_on_card_mm']
    low, high = faces.min(axis=1) - reach / 1000., faces.max(axis=1) + reach / 1000.
    step = {k: 0 for k, c in enumerate(cards) if c['root_mm'] < audit_r2.OFF_SKIN and roots[k][:, 1].mean() > neck}
    near = {k: {} for k in range(len(cards)) if k not in step}
    for k, found in near.items():
        for point in roots[k]:
            hit = np.flatnonzero(((low <= point) & (point <= high)).all(axis=1) & (owner != k))
            far = 1000. * first.distance(np.tile(point, (len(hit), 1)), faces[hit])
            for other, mm in zip(owner[hit].tolist(), far.tolist()):
                if mm <= reach:
                    found[other] = min(found.get(other, reach), mm)
    while new := {k: 1 + min(step[o] for o in found if o in step) for k, found in near.items() if k not in step and found.keys() & step.keys()}:
        step |= new
    for k, c in enumerate(cards):
        c['step'] = step.get(k)
        if k not in step:
            c['warnings'] = sorted({*c['warnings'], 'floating-root'})
        elif step[k]:
            c['on_card_mm'] = round(min(mm for o, mm in near[k].items() if step.get(o, step[k]) < step[k]), 3)
    return cards


def inspect(path):
    """Every hair card of one GLB."""
    doc, buf = check_gltf.load(path)
    her = path.stem == core.stem(audit_r2.HERO)
    slot = HER_SLOT if her else SLOT
    hair = [k for k, m in enumerate(doc['materials']) if m['name'].startswith(slot)]
    body = [p for m in doc['meshes'] if m['name'].endswith('_Body') for p in m['primitives']
            if not her or doc['materials'][p['material']]['name'] == HER_SURFACE]
    cards = [p for m in doc['meshes'] for p in m['primitives'] if p.get('material') in hair]
    if not body or not cards:
        raise ValueError(f'no cards with the slot {slot}' if body else f'no Body mesh with the slot {HER_SURFACE}' if her else 'no Body mesh')
    neck = None
    if her:
        joints = doc['skins'][0]
        at = [doc['nodes'][j]['name'] for j in joints['joints']].index('neck_01')
        neck = float(np.linalg.inv(check_gltf.accessor(doc, buf, joints['inverseBindMatrices'], check_gltf.Report())[at].reshape(4, 4).T.astype('d'))[1, 3])
    skin = np.vstack([check_gltf.accessor(doc, buf, p['attributes']['POSITION'], check_gltf.Report())[
        check_gltf.accessor(doc, buf, p['indices'], check_gltf.Report())[:, 0].astype('i8')].reshape(-1, 3, 3) for p in body]).astype('d')
    out, most = [], 0
    for prim in cards:
        xyz, uv, normals, influences, faces = read(doc, buf, prim)
        out += measure(xyz, uv, normals, faces, skin, neck)
        most = max(most, influences)
    return chain(out, neck) if her else out, most


def measure(xyz, uv, normals, faces, skin, neck=None):
    """Every card of one mesh against the triangles of the skin."""
    used, faces = np.unique(faces, return_inverse=True)
    faces = faces.reshape(-1, 3)
    xyz, uv, normals = xyz[used], uv[used], normals[used]
    keep, number = weld(xyz, uv)
    flat = uv[faces]
    xyz, uv, normals, faces = xyz[keep], uv[keep], normals[keep], number[faces]
    close = ((skin.max(axis=1) > xyz.min(axis=0) - .05) & (skin.min(axis=1) < xyz.max(axis=0) + .05)).all(axis=1)
    gaps = first.proximity(xyz, skin[close] if close.any() else skin)
    edge = faces.ravel(), np.roll(faces, 1, axis=1).ravel()
    count, label = connected_components(csr_matrix((np.ones(faces.size), edge), shape=(len(xyz),) * 2), directed=False)
    by_card = np.argsort(label, kind='stable')
    points = np.split(by_card, np.cumsum(np.bincount(label, minlength=count))[:-1])
    owner = label[faces[:, 0]]
    by_face = np.argsort(owner, kind='stable')
    tris, flats = (np.split(q[by_face], np.cumsum(np.bincount(owner, minlength=count))[:-1]) for q in (faces, flat))
    grids = [grid(uv[ids], np.searchsorted(ids, tri)) for ids, tri in zip(points, tris)]
    # Cards that begin with fine tips do not show their root on the map. The order of the points does, if no card denies it.
    told = [ends(uv, [ids[r] for r in at], lane_of(uv[ids])) for ids, at in zip(points, grids) if at]
    return [card(xyz, uv, normals, gaps, *one, 1 in told and -1 not in told, neck) for one in zip(points, tris, flats, grids)]


def row(path):
    """The entry of one GLB in hair.json, and its cards."""
    cards, influences = inspect(path)
    # A card that starts on another card does not float. It may still lie too deep under the surface.
    roots = np.array([min(c['root_mm'], 0.) if c.get('step') else c['root_mm'] for c in cards])
    air = np.array(['step' in c and c['step'] is None for c in cards])
    own = {}
    if 'step' in cards[0]:
        held = [c for c in cards if c['step']]
        own = dict(start_on_cards=len(held), longest_chain=max((c['step'] for c in held), default=0),
                   max_on_card_mm=max((c['on_card_mm'] for c in held), default=0.), own_rules=OWN)
    return dict(asset=path.stem, sha256=hashlib.sha256(path.read_bytes()).hexdigest(), strips=len(cards),
                triangles=sum(c['triangles'] for c in cards), max_root_mm=float(np.abs(roots).max()),
                max_gap_mm=max(c['max_gap_mm'] for c in cards), reversed_normals=sum(c['reversed_normals'] for c in cards),
                max_influences=influences, warnings=dict(Counter(w for c in cards for w in c['warnings'])),
                floating_roots=int((air | (roots >= 1.)).sum()), sunk_roots=int((roots <= -1.).sum()),
                max_floating_mm=max(float(roots.max()), 0.), max_sunk_mm=max(-float(roots.min()), 0.), kinds=dict(Counter(c['kind'] for c in cards)), **own), cards


def attempt(path):
    try:
        return row(path)
    except (ValueError, KeyError, IndexError, OSError, struct.error) as error:
        return str(error), []


def clean(r):
    return r['max_floating_mm'] < audit_r2.OFF_SKIN and r['max_sunk_mm'] < audit_r2.under_skin(r['asset']) and not r['reversed_normals'] and not r['warnings'] and r['max_influences'] <= 4


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--ids', type=int, nargs='+', help='Numbers of the people. Without it, every GLB in the folder')
    ap.add_argument('--folder', type=Path, default=core.STAGE / 'GLB')
    ap.add_argument('--out', type=Path, default=core.ART / 'hair.json')
    ap.add_argument('--worst', type=int, default=0, help='Print this many cards per person')
    ap.add_argument('--workers', type=int, default=4)
    args = ap.parse_args()
    paths = sorted(args.folder.glob('SK_SJ2_*.glb'))
    if args.ids:
        paths = [p for p in paths if int(p.stem.split('_')[2]) in args.ids]
        if len(paths) != len(set(args.ids)):
            sys.exit(f'Only {[p.stem for p in paths]} of {args.ids} are in {args.folder.name}')
    if not paths:
        sys.exit(f'No SK_SJ2_*.glb in {args.folder.as_posix()}')
    with ProcessPoolExecutor(min(args.workers, len(paths))) as pool:
        found = dict(zip(paths, pool.map(attempt, paths)))
    rows, bad = {}, False
    if args.out.is_file():
        for old in json.loads(args.out.read_text(encoding='utf-8'))['residents']:
            glb = args.folder / f'{old["asset"]}.glb'
            if glb.is_file() and glb not in found and hashlib.sha256(glb.read_bytes()).hexdigest() == old['sha256']:
                rows[old['asset']] = old
    for path, (r, cards) in found.items():
        if isinstance(r, str):
            print(f'FAIL  {path.stem}: {r}')
            bad = True
            continue
        rows[path.stem] = r
        bad |= not clean(r)
        print(f'{"ok  " if clean(r) else "FAIL"}  {path.stem}: {r["strips"]} cards, root {r["max_root_mm"]} mm, {r["floating_roots"]} floating, '
              f'{r["sunk_roots"]} sunk, the deepest {r["max_sunk_mm"]} mm of {audit_r2.under_skin(path.stem):g} allowed, {r["reversed_normals"]} reversed triangles, warnings {r["warnings"] or "none"}'
              + (f', {r["start_on_cards"]} start on other cards, {r["max_on_card_mm"]} mm at most, {r["longest_chain"]} in a row at most' if 'own_rules' in r else ''))
        for c in sorted(cards, key=lambda c: (-len(c['warnings']), -abs(c['root_mm'])))[:args.worst]:
            print(f'      {c["kind"]} at {c["at"]}, root {c["root_mm"]} mm, {", ".join(c["warnings"]) or "no warning"}')
    rows = [rows[k] for k in sorted(rows)]
    report = dict(space='GLB bind pose', excluded='Straw and lashes', strips=sum(r['strips'] for r in rows),
                  triangles=sum(r['triangles'] for r in rows), residents=rows)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=1) + '\n', encoding='utf-8', newline='\n')
    sys.exit(bad)


if __name__ == '__main__':
    main()
