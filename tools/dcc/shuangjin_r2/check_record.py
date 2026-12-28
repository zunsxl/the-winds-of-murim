"""Write CHECKS.md, one column of measured numbers per person, from every report of check.py.

    python -B check_record.py [folder with checks/ and khronos.json] [folder for CHECKS.md, with notes.json {"24": ["..."]}]
"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import core
import check_status
ART = Path(sys.argv[1]) if len(sys.argv) > 1 else core.ART
HERE = Path(sys.argv[2]) if len(sys.argv) > 2 else ART
# Hua Yan has separate mesh, material and lock reports in hero_deliver.
files = sorted((ART/'checks').glob('SK_SJ2_*.json'))
D = {f.stem[7:9]: (f, json.loads(f.read_text(encoding='utf-8'))) for f in files if not f.stem.endswith('_HuaYan')}
KH = {r['file'][7:9]: r for r in json.loads((ART/'khronos.json').read_text(encoding='utf8'))['files']} if (ART/'khronos.json').is_file() else {}
OTHER = lambda n: {r['asset'][7:9]: r for r in json.loads((ART/f'{n}.json').read_text(encoding='utf8'))['residents']} if (ART/f'{n}.json').is_file() else {}
HEAD, CARDS, SEEN = OTHER('head'), OTHER('hair'), OTHER('seen')
results = {i: check_status.result(d, CARDS.get(i), HEAD.get(i), SEEN.get(i), KH.get(i)) for i, (_, d) in D.items()}


def seen(k, limit):
    """The worst single view of check_seen.py: mm2, whether it is over the limit, pose, side, what shows through what, and where."""
    def show(d):
        whole = SEEN[Path(d['asset']).name[7:9]]; r = whole[k]; counts = r.get('counts_mm2', r['mm2'])
        known = '; '.join(f"declared {q['mm2']} of {q['limit_mm2']}, {q['pose']} from {q['view_degrees']}: {q['why']}" for q in whole.get('declared', []) if q['mm2'] and not q['over_its_limit'] and q['pose'].startswith('stride') == (k == 'strides'))
        return f"{r['mm2']}{' **FAIL**' if limit and r['mm2'] > limit else ''}" + (f' [{known}. Without it {counts}]' if known and 'counts_mm2' in r else f' [{known}]' if known else '') + (f" ({r['pose']} from {r['view_degrees']} degrees, {r['piece']} through {r['through']} at {', '.join(f'{x:.2f}' for x in r['at'])})" if r['mm2'] else '')
    return show
notes = json.loads((HERE/'notes.json').read_text(encoding='utf8')) if (HERE/'notes.json').is_file() else {}
N = lambda d: d['native']; calm = lambda d: {k: v for k, v in N(d)['poses'].items() if k != 'overhead'}; hands = lambda d: N(d).get('hands', {})
LIM = lambda n: next((f"{v['limit']:g} (team)" for _, d in D.values() for k, v in d['limits'].items() if k.startswith(f'LOD{n} ') and 'outline' in k), '-')
def pose(*names): return lambda d: max(N(d)['poses'][n]['stretched_percent'] for n in names)
ROWS = [('Stretched, stance, %', '0.2', pose('stance')), ('Stretched, walk pose and six steps, %', '0.2', pose('walk', *(f'step_{k}' for k in range(1, 7)))), ('Stretched, long strides, %', '0.7', pose('stride_l', 'stride_r')),
 ('Stretched, reach, %', '0.2', pose('reach')), ('Stretched, elbow, %', '0.2', pose('elbow')), ('Stretched, crouch, %', '0.2', pose('crouch')), ('Stretched, twist, %', '0.2', pose('twist')), ('Stretched, arms overhead, %', 'report', pose('overhead')),
 ('Worst of these with the equipment in the share, %', 'report', lambda d: max(v['stretched_with_equipment_percent'] for k, v in calm(d).items() if not k.startswith('stride'))),
 ('Torn seam, mm', '180 (team)', lambda d: max(v['abrupt_seam_mm'] for v in calm(d).values())), ('Through a layer, %', '1.5, crouch and strides 2.5 (team)', lambda d: (lambda v, w: f'{v:g} (without ' + ', '.join(w) + ')' if w else v)(max(v['through_percent'] for v in calm(d).values()), N(d).get('layers_without'))), ('Folded over, %', '1, crouch and strides 2.5 (team)', lambda d: max(v['folded_percent'] for v in calm(d).values())),
 ('Weight from the other leg', '0.02', lambda d: N(d)['opposite_leg']), ('Soles in the bind pose, mm', '0.1', lambda d: max(N(d)['sole_error_mm'])), ('Height of body, clothes and hair against the first pass, mm', '5, hair knot 12 (team)', lambda d: f"{N(d)['height']['error_mm']:g} {N(d)['height'].get('reason', '')}".strip()),
 ('Open skin edge in view, mm', '25 (team)', lambda d: (lambda e: f"{e['in_view_mm']:g} (without the hem of {e['without']})" if e.get('without') else e['in_view_mm'])(N(d)['open_body_edge'])), ('Open skin edge in view in the walk, worse of two steps, mm', 'report', lambda d: max(q['in_view_mm'] for q in N(d)['open_body_edge_walk'].values())), ('Open skin edge from any direction, mm', 'report', lambda d: N(d)['open_body_edge']['from_any_direction_mm']),
 *[(f'{side} hand, gap of thumb / nearest finger, mm', '0.8 (team)', lambda d, t=t: (lambda g: f"{g['thumb']:.2f} / {min(v for k, v in g.items() if k in ('index', 'middle', 'ring', 'pinky')):.2f}")(hands(d)[t]['gap_mm'])) for side, t in (('Left', 'l'), ('Right', 'r'))],
 ('Deepest digit in a prop or belt, mm', '3 (team)', lambda d: max(h['inside_clothing_mm'] if h.get('grip') == 'rests' else h['deepest_mm'] for h in hands(d).values() if 'deepest_mm' in h)), ('Left arm in trunk or clothes, elbow / forearm / hand, mm', '20 (team)', lambda d: ' / '.join(f"{N(d)['arms']['l'].get(k, {}).get('mm', 0):g}" for k in ('elbow', 'forearm', 'hand'))), ('Right arm in trunk or clothes, elbow / forearm / hand, mm', '20 (team)', lambda d: ' / '.join(f"{N(d)['arms']['r'].get(k, {}).get('mm', 0):g}" for k in ('elbow', 'forearm', 'hand'))), ('Arms in trunk or clothes in the walk, left / right, mm', '25 (team)', lambda d: ' / '.join(f"{max(N(d)['arms'][t]['walk_mm'].values()):g}" for t in 'lr')), ('Gear of the body in a sleeve, stance and walk, left / right, mm (minus: free way)', '3 (team)', lambda d: ' / '.join(str(N(d)['arms'][t]['gear_mm_with_walk']) for t in 'lr')), ('Touching pieces of gear come apart, mm', '6 (team)', lambda d: N(d)['gear']['comes_apart']['mm']), ('Cords of the clothes leave the gear they are tied to, walk / test poses, mm', '6 / report (team)', lambda d: ' / '.join(f"{max((q[k] for q in N(d)['gear']['cords']), default=0):g}" for k in ('walk_mm', 'test_mm'))), ('Groups of gear that touch no body, clothes or hand', '0 (team)', lambda d: len(N(d)['gear']['groups_without_hold'])), ('Clothes, triangles across the fold border, full / LOD1 / LOD2', '0 (team)', lambda d: ' / '.join(str(q) for q in (N(d)['fold_border'], d['levels']['LOD1']['fold_border'], d['levels']['LOD2']['fold_border']))), ('Loose parts of gear and clothes in any pose, number / farthest mm', '0 (team)', lambda d: (lambda q: f"{len(q)} / {max([k['mm'] for k in q] or [0]):g}")([k for k in N(d)['loose_parts'] if k['fault']])), ('Pieces of gear in the air', '0 (team)', lambda d: len(N(d)['gear']['in_the_air'])), ('Lowest foot in the clips, mm', '-2 (team)', lambda d: min(v['lowest_foot_mm'] for v in N(d)['clips'].values())),
 ('Stretched, worst clip, %', '0.2, raised arms 0.4 (team)', lambda d: max(v['most_stretched_percent'] for v in N(d)['clips'].values())), ('Clip files, joints, mm', '1 (team)', lambda d: max(v['joint_error_mm'] for v in d['clip_files'].values())), ('Clip files, face curve error', '0.01 (team)', lambda d: max(v.get('face_curve_error', 0) for v in d['clip_files'].values())),
 ('GLB size, mm', '0.25', lambda d: max(v['bounds_error_mm'] for v in d['glb']['parts'].values())), ('FBX size, mm', '0.2 (team)', lambda d: max(v['bounds_error_mm'] for v in d['fbx']['parts'].values())), ('FBX, surface with a turned normal, % / largest turned spot, cm2, worst part', '0.2 / 0.03 (team)', lambda d: ' / '.join(f"{max(p['turned_normals'][k] for p in d['fbx']['parts'].values()):g}" for k in ('area_percent', 'spot_cm2'))), ('Detail levels, body size, mm', '2', lambda d: max(d['levels'][f'LOD{n}']['body_bounds_change_mm'] for n in (1, 2))),
 *[(f'LOD{n}, outline without flying hairs in five poses, mm', d0, lambda d, n=n: d['levels'][f'LOD{n}']['outline_mm']) for n, d0 in ((1, LIM(1)), (2, LIM(2)))],
 *[(f'LOD{n}, stretched in these poses, %', 'report', lambda d, n=n: max(v['stretched_percent'] for v in d['levels'][f'LOD{n}']['poses'].values())) for n in (1, 2)],
 ('LOD1 / LOD2, eyeball seen more than in full, %', '10 (team)', lambda d: ' / '.join(f"{d['levels'][k]['eyes_open_percent']:g}" for k in ('LOD1', 'LOD2'))), ('LOD1, eyeball seen with Blink at 1, right / left, mm2', '1 more than full, at most 5 (team)', lambda d: ' / '.join(f'{v:g}' for v in d['levels']['LOD1']['eyeballs_mm2']['level']['blink'])), ('Khronos validator, errors / warnings', '0 / 0', lambda d: (lambda k: f"{k['errors']} / {k['warnings']}")(KH[Path(d['asset']).name[7:9]])),
 ('Head against the first pass, faults', '0', lambda d: len(HEAD[Path(d['asset']).name[7:9]]['faults'])),
 ('Hair cards, floating / sunk / reversed / warnings', '0 / 0 / 0 / 0', lambda d: (lambda r: f"{r['floating_roots']} / {r['sunk_roots']} / {r['reversed_normals']} / {sum(r['warnings'].values())}")(CARDS[Path(d['asset']).name[7:9]])),
 ('Leg or skin seen through cloth, stance and walk, mm2', '300 (team)', seen('stance_walk', 300)), ('Leg or skin seen through cloth, long strides, mm2', 'report', seen('strides', None)),
 ('Triangles, full', '-', lambda d: sum(v['triangles'] for v in N(d)['parts'].values())), ('Triangles, LOD1', '-', lambda d: d['levels']['LOD1']['triangles']), ('Triangles, LOD2', '-', lambda d: d['levels']['LOD2']['triangles']),
 ('Shared skeleton, wrists, mm', '5', lambda d: N(d)['retarget']['check']['wrist_difference_mm'])]
def cell(f, d):
    try: v = f(d)
    except (KeyError, ValueError, TypeError): return '-'
    return f'{v:.3f}'.rstrip('0').rstrip('.') if isinstance(v, float) else str(v)
out = ['# Measured checks per person', '', 'This report covers the 24 resident roles. Hua Yan has a separate delivery report. Missing or mismatched checks are incomplete. Record visual reviews separately.', '', 'A check passes only when every limit holds. Limits come from `docs/character-model-standard.md`. Those marked "team" are our own, because the standard names no number there. Rows marked "report" have no limit. Stretch is a share of body and clothes together.', '',
 '| Check | Limit | ' + ' | '.join(D) + ' |', '|---|---|' + '---|' * len(D), '| **Result** | | ' + ' | '.join(f'**{status}**' for status, _ in results.values()) + ' |', '| Blender, computer | | ' + ' | '.join((lambda m: f"{m.get('built_with') or 'unknown'}, {m.get('role') or 'unknown'}")(d.get('made_with', {})) for _, d in D.values()) + ' |']
out += [f'| {n} | {lim} | ' + ' | '.join(cell(f, d) for _, d in D.values()) + ' |' for n, lim, f in ROWS] + ['', '## Open surfaces', '', 'Costume cuts away the skin that clothes cover. The checks above measure any exposed edges.', '', '| Part | Why | ' + ' | '.join(f'{i}, edges / m' for i in D) + ' |', '|---|---|' + '---|' * len(D)]
WHY = {n: r['intended'] for _, d in D.values() for n, r in N(d).get('open_edges', {}).items()}
out += [f'| {n} | {w} | ' + ' | '.join((lambda r: f"{r['edges']} / {r['mm'] / 1000.:.1f}" if r else '-')(N(d).get('open_edges', {}).get(n)) for _, d in D.values()) + ' |' for n, w in WHY.items()] + ['', '## Faults and notes', '']
for i, (_, d) in D.items(): out += [f'**{i}**', ''] + [f'- {x}' for x in [*d['faults'], *results[i][1]]] + [f'- {x}' for x in notes.get(i, [])] + ['']
(HERE/'CHECKS.md').write_text('\n'.join(out), encoding='utf8', newline='\n'); print('\n'.join(out))
