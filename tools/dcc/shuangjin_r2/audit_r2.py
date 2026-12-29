"""Check a finished second pass without Blender or Unreal. It only reads. The exit code is 1 on any fault.

    python -B tools/dcc/shuangjin_r2/audit_r2.py                  the whole cast and Hua Yan
    python -B tools/dcc/shuangjin_r2/audit_r2.py --ids 10 19 24   some people, everything else as usual
    python -B tools/dcc/shuangjin_r2/audit_r2.py --list           print a new manifest, check nothing

Limits come from "Technical checks" in docs/character-model-standard.md, material slots from README.md, people from
the roster of the first pass. A clean run proves files and numbers. It does not prove that anybody looks right.
The stretch limits count for full detail only. For LOD1 and LOD2 the outline has to stay, see OUTLINE.

Reports expected in ArtSource/Characters/ShuangjinR2, in the form of the first pass:
checks/<stem>.json, retarget.json, khronos.json, hair.json, unreal.json, poses.json and files.sha256. Also head.json, from
check_head.py: the head of every GLB compared with the first pass.

Hua Yan (25) is not in the resident pipeline. Her checks/<stem>.json is the delivery.json of hero_deliver.py with the two
sections "native" and "levels" added, see heroine(). Her game animation is a task of its own, so she needs no row in
retarget.json and no Idle, Walk or Raise. Her hair has rules of its own, see check_hair.py. The stretch of her skin and of
her locked costume is judged separately. DRESS_EXEMPT covers that costume and the soles of her locked sandals.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_gltf  # noqa: E402
import core  # noqa: E402

# Hua Yan is not in the pinned roster. Her files follow the naming rule of README.md.
HERO = SimpleNamespace(i=len(core.PEOPLE) + 1, key='HuaYan', role='Hua Yan')
JOINTS = 89
POSES = {'rest', 'stance', 'walk', 'stride_l', 'stride_r', 'reach', 'elbow', 'crouch', 'twist', 'overhead', 'flexed'}
STRETCH = {'stride_l': .7, 'stride_r': .7, 'overhead': 100.}      # percent, .2 for every other pose
CLIPS = {'Idle', 'Walk', 'Raise'}                                 # pose_clips.py makes these for everybody
ACT = (10., 15.)                                                  # seconds of the acting clip
OFF_SKIN = 1.                                                     # mm, strictly below this on either side of the skin
UNDER_SKIN = OFF_SKIN
HER_ROOTS = 6.                                                    # the study's own ceiling, capped by the common limit below
DRESS_EXEMPT = True                                               # Hua Yan's locked costume: its stretch and its soles are notes, no faults. The owner has NOT approved this yet
RATIO = {'LOD1': (.35, .50), 'LOD2': (.10, .18)}                  # levels_r2.py aims at 45% and 15%
OUTLINE = {'LOD1': 3., 'LOD2': 7.2}                               # mm, one pixel of the game's lens at 5 m and at 12 m, without flying hairs
GEAR = {'comes_apart': 6., 'in_the_air': 0}                       # mm between pieces that touch, and pieces that hang free
BLINK, HEIGHT = 'LOD1: eyeball seen with Blink at 1, mm2', 'height error, mm'
KNOT = 'hair knot', 12.                                           # the reason in the height row that allows 12 mm
CARRIED = 'gear: what an arm carries goes with it'                 # yes or no
CORDS = 'gear: cords of the clothes leave the gear they are tied to, walk, mm'     # 0 with an empty list in native.gear.cords: nobody's cord touches gear
FOLD = '{}lothes: triangles across the fold border'
ROWS = {                                                          # rows of check.py that every resident needs, and the loosest limit they may name
    **{f'{level}: eyeball seen {way} than in full, %': 10. for level in ('LOD1', 'LOD2') for way in ('more', 'less')},
    BLINK: 5.,                                                    # 1 as a rule, more if the closed eye shows something at full detail already
    HEIGHT: 5.,                                                   # body, clothes and hair cards together, see KNOT
    'gear: touching pieces come apart, mm': 6., 'gear: pieces in the air': 0., 'loose parts of gear and clothes': 0.,
    'gear: groups that touch no body, clothes or hand, stance and walk': 0., CARRIED: None, CORDS: 6.,
    **{FOLD.format(level): 0. for level in ('C', 'LOD1, c', 'LOD2, c')},
    **{f'arm {side}: {part} in the trunk or its clothes{pose}, mm': most for side in 'lr' for pose, most in (('', 20.), (' in the walk', 25.)) for part in ('elbow', 'forearm', 'hand')},
    **{f'arm {side}: gear of the body in the sleeve, stance and walk, mm': 3. for side in 'lr'},
}
NOTED = {BLINK: (1., 'because the closed eye shows something at full detail'), HEIGHT: (5., 'because only the hair knot is higher')}
TURNED = {'FBX {}: surface with a normal turned by more than 1 degree, %': .2,     # these rows for each part of the FBX
          'FBX {}: largest spot turned by more than 5 degrees, cm2': .03,
          'FBX {}: normals can be compared': None}                # yes or no. If not, the two numbers are 0 and say nothing
BUILD, CHECK = 'built_with', 'blender'                            # in made_with of a check report: Blender of the build, and of check.py
ROLE = 'render station'                                           # in made_with: a computer of the last builds
SAME = {'point_mm': .001, 'uv': 1e-6, 'normal_degrees': .05}      # how far Hua Yan's FBX may differ from her scene, as in hero_deliver.py
FOLDS = {f'T_SJ2_{t}_{m}.png' for t in ('Drape', 'Hide') for m in ('N', 'ORM')}     # no slot names them, cloth needs them
HEADS = {'.glb': (b'glTF',), '.fbx': (b'Kaydara FBX Binary',), '.png': (b'\x89PNG\r\n\x1a\n',),
         '.blend': (b'BLENDER', b'\x28\xb5\x2f\xfd', b'\x1f\x8b')}                 # plain, zstd or gzip
TEXT = {'.json', '.md', '.html', '.txt', '.sha256'}
POINTER = b'version https://git-lfs'

faults = []
notes = []               # numbers that nobody judges
bones = {}               # joints per person in the GLB, helpers included
built = {}               # version of Blender per resident, from the check reports


def need(ok, who, text):
    if not ok:
        faults.append((who, text))
    return bool(ok)


def head(path, count=200):
    with path.open('rb') as f:
        return f.read(count)


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def digests(paths):
    paths = list(paths)
    with ThreadPoolExecutor(8) as pool:
        return dict(zip(paths, pool.map(digest, paths)))


def files(*folders):
    return sorted(p for folder in folders for p in folder.rglob('*') if p.is_file())


def name(path):
    return path.relative_to(core.ROOT).as_posix()


def read(path):
    """A JSON report, or None with a fault."""
    if not need(path.is_file(), 'reports', f'{name(path)} is missing'):
        return None
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except ValueError as error:
        need(False, 'reports', f'{name(path)} is not valid JSON: {error}')


def rows(file, key='residents'):
    """The rows of a report for the whole cast, by asset."""
    data = read(core.ART / file)
    data = data.get(key, []) if isinstance(data, dict) else data or []
    return {Path(r.get('asset') or r.get('file', '')).stem: r for r in data}


def slots():
    """{slot: [sets of maps, any one of which will do]} from the table in README.md."""
    out = {}
    for line in Path(__file__).with_name('README.md').read_text(encoding='utf-8').splitlines():
        if line.startswith('| `M_SJ'):
            names, _, maps = (c.strip() for c in line.strip('| ').split('|'))
            ways = [set(re.findall(r'`([A-Z]+)`(?! optional)', way)) for way in maps.split(' or ')]
            out.update({n: ways for n in re.findall(r'`(?:M_SJ2_)?([\w<>]+)`', names)})
    out['EyeWet'] = [set()]              # the tear line is clear and has no map, whatever its row says
    return out


def dig(report, *keys):
    """A value deep inside a report, or None."""
    for key in keys:
        report = report.get(key) if isinstance(report, dict) else None
    return report


def measured(report):
    """{"FBX/<file>": hash} of the files that check.py measured. It may have run in the build folder: the hash is the proof, not the path."""
    return {'/'.join(k.split('/')[-2:]): v for k, v in report['sha256'].items()}


def worst(value, row=''):
    """The one number of a row that counts: the largest of a number or of a plain list or table of numbers. None if it is anything else.

    `comes_apart` also says where and in which pose: its "mm" counts. `in_the_air` lists the pieces: their number counts.
    """
    if row == 'comes_apart' and isinstance(value, dict):
        value = value.get('mm')
    if row == 'in_the_air' and isinstance(value, list):
        return len(value)
    some = list(value.values()) if isinstance(value, dict) else value if isinstance(value, list) else [value]
    if all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in some):
        return max(map(abs, some), default=None)
    return None


def asked(report):
    """{row of check.py: the loosest limit it may name} for this report. None: a row that says yes or no."""
    return ROWS | {row.format(part): most for row, most in TURNED.items() for part in report['fbx']['parts']}


def found_rows(report, name):
    """Every row of that name. check.py may add the pose in brackets."""
    return {label: row for label, row in report['limits'].items() if re.sub(r' \([^()]*\)', '', label) == name}


def judge(label, row, loosest):
    """What is wrong with one row of check.py, None if it cannot be read, or '' if nothing is."""
    if label == HEIGHT and row.get('reason') == KNOT[0]:
        loosest = KNOT[1]
    value, limit = row.get('value'), row.get('limit')
    if loosest is None:
        return None if not isinstance(row.get('ok'), bool) else '' if row['ok'] and value in (None, True) else 'is not so'
    if any(isinstance(x, bool) or not isinstance(x, (int, float)) for x in (value, limit)):
        return None
    if not limit <= loosest:
        return f'has the limit {limit:g}, at most {loosest:g} is agreed'
    return '' if row.get('ok') is True and value <= limit else f'is {value:g}, limit {limit:g}'


def under_skin(who):
    """How many mm the hair roots of this asset may lie under the skin."""
    return min(UNDER_SKIN, HER_ROOTS) if who == core.stem(HERO) else UNDER_SKIN


# ------------------------------------------------------------------ one person

def hers():
    """Hua Yan's own slots: the folder and the first part of the names of their maps.

    M_SJ_ marks what the owner locked. Those slots keep the files of the first pass. Only the body has new maps, because its
    skin was cleaned. Her hair uses the shared strands with values of its own.
    """
    mine, first = core.STAGE / 'Textures', core.PINNED_STAGE
    return {'M_SJ2_HuaYan_Hair': (mine, 'T_SJ2_Hair'), 'M_SJ_HuaYan_Body': (mine / HERO.key, 'T_HuaYan_Body'),
            'M_SJ_HuaYan_Jewelry': (first / 'HuaYan' / 'Textures', 'T_HuaYan_Jewelry'),
            'M_SJ_HuaYan_HairCard': (first / 'HuaYan' / 'Textures', 'T_HuaYan_HairCard'),
            'M_SJ_Damask': (first / 'Textures', 'T_SJ_Damask')}


def expected(p):
    stem = core.stem(p)
    return {'native': core.ART / 'rig' / f'{stem}.blend', 'checks': core.ART / 'checks' / f'{stem}.json',
            'GLB': core.STAGE / 'GLB' / f'{stem}.glb', **{k: core.STAGE / k / f'{stem}.fbx' for k in ('FBX', 'LOD1', 'LOD2')}}


def first_glb(p):
    return core.PINNED_STAGE / ('HuaYan/SK_HuaYan_Shuangjin.glb' if p.i == HERO.i else f'GLB/{p.stem}.glb')


def skeleton(doc):
    """{joint: parent joint} of a GLB."""
    ids = set(doc['skins'][0]['joints'])
    parent = {kid: k for k, node in enumerate(doc['nodes']) for kid in node.get('children', ())}
    return {doc['nodes'][j]['name']: doc['nodes'][parent[j]]['name'] if parent.get(j) in ids else None for j in ids}


def joints(p, who, doc):
    """The shared joints with their parents as in the first pass, and helpers that carry no shared joint."""
    pinned = first_glb(p)
    if not need(pinned.is_file() and head(pinned, 4) == b'glTF', who, f'{name(pinned)} is needed to compare joints. Fetch it from LFS'):
        return
    shared, mine = skeleton(check_gltf.load(pinned)[0]), skeleton(doc)
    extra = mine.keys() - shared.keys()
    need(len(shared) == JOINTS and shared.items() <= mine.items(), who,
         f'shared joints missing or moved: {sorted(k for k in shared if mine.get(k, "") != shared[k])[:4]}')
    need(all(n.startswith('aux_') for n in extra), who, f'joints without the name aux_: {sorted(n for n in extra if not n.startswith("aux_"))}')


def maps_of(p, who, doc, own, have, known):
    """The files that the slots of this GLB need. A slot has to be on the README's list and its maps among `have`. own: see hers()."""
    want, inside = set(), {image['name'] for image in doc['images']}
    for slot in (m['name'] for m in doc['materials']):
        short = slot.removeprefix('M_SJ2_')
        ways = known.get(short.replace(p.key, '<Key>') if short in (p.key, p.key + '_Face') else short)
        if not need(ways is not None and (p is HERO if slot in own else slot.startswith('M_SJ2_')), who, f'slot {slot} is not on the list in README.md'):
            continue
        folder, start = own.get(slot) or (core.STAGE / 'Textures' / (p.key if short.startswith(p.key) else ''), f'T_SJ2_{short}')
        found = [{folder / f'{start}_{tag}.png' for tag in way} for way in ways]
        best = min(found, key=lambda way: sum(f not in have for f in way))
        for f in sorted(best):
            need(f in have, who, f'{slot} lacks {name(f)}')
            need(not slot.startswith('M_SJ_') or f.stem in inside, who, f'the GLB lacks {f.stem} of the locked slot {slot}')
        want |= best
    return want


def sized(who, maps):
    """Square maps with a power of two, and no fewer pixels than the first pass."""
    for f in maps:
        w, h = struct.unpack('>II', head(f, 24)[16:24]) if head(f, 8) == HEADS['.png'][0] else (0, 0)
        need(w == h and w and not w & (w - 1), who, f'{f.name} is {w} x {h}')
        need(w >= 2048 or '_Face_' not in f.name, who, f'{f.name} is under the 2K of the first face maps')
        need(w >= 4096 or f.name != f'T_{HERO.key}_Body_D.png', who, f'{f.name} is under the 4K of the first body atlas')


def textures(p, who, doc, buf, known, sums):
    """Every slot is on the README's list, has its maps in Staging, and the GLB holds the same maps."""
    own, have = hers(), sums
    if p is HERO:
        # The locked maps are those of the first pass. pinned() compares its files with this manifest.
        manifest = core.PINNED_ART / 'files.sha256'
        have = {**sums, **(manifest_of(manifest) if manifest.is_file() else {})}
        gone = own.keys() - {m['name'] for m in doc['materials']}
        need(not gone, who, f'slots missing in the GLB: {sorted(gone)}')
    want = maps_of(p, who, doc, own, have, known)
    sized(who, want & sums.keys())
    stage = {f.stem: s for f, s in sums.items() if f.suffix == '.png'} | {f.stem: have[f] for f in want & have.keys() - sums.keys()}
    for image in doc['images']:
        view = doc['bufferViews'][image['bufferView']]
        at = view.get('byteOffset', 0)
        need(hashlib.sha256(buf[at:at + view['byteLength']]).hexdigest() == stage.get(image['name']), who,
             f'the GLB holds another {image["name"]} than Staging')


def gear_numbers(who, native):
    """What GEAR asks of the gear, from the report of check.py."""
    for name, limit in GEAR.items():
        label, found = f'native / gear / {name}', dig(native, 'gear', name)
        number = worst(found, name)
        if need(found is not None, who, f'check.py has not measured {label}. An older check.py wrote this report') and \
                need(number is not None, who, f'{label} has a form that the audit cannot read'):
            top(who, label + (f' in {found["pose"]}' if isinstance(found, dict) and found.get('pose') else ''), round(number, 6), limit)


def height_row(report, row):
    """check.tall records the knot on the native measurement, not in the limits table."""
    height = dig(report, 'native', 'height') or {}
    if (height.get('reason') == KNOT[0] and height.get('highest') == 'Hair'
            and height.get('error_mm') == row.get('value')):
        return {**row, 'reason': KNOT[0]}
    return row


def named_rows(who, report):
    """Every row that ROWS and TURNED ask for is in the report, with a limit no looser than theirs."""
    lacking = []
    for name, loosest in asked(report).items():
        some = found_rows(report, name)
        lacking += [] if some else [name]
        for label, row in some.items():
            if name == HEIGHT:
                row = height_row(report, row)
            wrong = judge(label, row, loosest)
            need(wrong is not None, who, f'check.py: {label} has no value or no limit')
            need(not wrong or not wrong.startswith(('has', 'is not so')), who, f'check.py: {label} {wrong}')      # a value over its limit is named above
            if wrong == '' and name in NOTED and row['limit'] > NOTED[name][0]:
                notes.append((who, f'{label} is {row["value"]:g}. The report allows {row["limit"]:g} and not {NOTED[name][0]:g}, {NOTED[name][1]}'))
    need(not lacking, who, f'an older check.py wrote this report, {len(lacking)} rows are missing: {"; ".join(lacking)}')


def top(who, name, value, limit):
    return need(value <= limit, who, f'{name} is {value}, limit {limit}')


def numbers(who, report, doc, paths, sums):
    """The measured limits, read again from the values and not from the word PASS."""
    native, levels = report['native'], report['levels']
    need(report['passed'] and not report['faults'], who, f'check.py says FAIL, {len(report["faults"])} faults')
    for label, row in report['limits'].items():
        need(row['ok'] and (row.get('value') is True or row.get('value', 0) <= row.get('limit', 0)), who,
             f'check.py: {label} is {row["value"]}, limit {row.get("limit")}' if 'value' in row else f'check.py: {label} fails {row.get("detail", "")}'.strip())
    for f in paths.values():
        if f in sums and f != paths['checks']:
            said = measured(report).get(f'{f.parent.name}/{f.name}')
            need(said == sums[f], who, f'{f.parent.name} file {"changed after check.py measured it" if said else "was not measured by check.py"}')
    top(who, 'bind sole, mm', max(native['sole_error_mm']), .1)
    top(who, 'weight from the other leg', native['opposite_leg'], .02)
    need(POSES <= native['poses'].keys(), who, f'poses not measured: {sorted(POSES - native["poses"].keys())}')
    for pose, row in native['poses'].items():
        top(who, f'stretch in {pose}, %', row['stretched_percent'], STRETCH.get(pose, .2))
    need(not native['twists_without_skin'], who, 'twist joints without weight')
    for kind in ('glb', 'fbx'):
        top(who, f'{kind.upper()} bounds, mm', max(r['bounds_error_mm'] for r in report[kind]['parts'].values()), .25)
    top(who, 'retarget wrists, mm', native['retarget']['check']['wrist_difference_mm'], 5.)
    top(who, 'retarget stretch, %', native['retarget']['check']['stretched_percent'], .2)
    full = sum(r['triangles'] for r in native['parts'].values())
    real = sum(doc['accessors'][q['indices']]['count'] // 3 for m in doc['meshes'] for q in m['primitives'])
    need(full == real, who, f'the GLB has {real} triangles, the report {full}')
    for level, (low, high) in RATIO.items():
        share = levels[level]['triangles'] / full
        need(low <= share <= high, who, f'{level} keeps {share:.1%} of the triangles, expected {low:.0%} to {high:.0%}')
        top(who, f'{level} body bounds, mm', levels[level]['body_bounds_change_mm'], 2.)
        if need('outline_mm' in levels[level], who, f'{level}: check.py has not measured how far the outline moves (outline_mm)'):
            top(who, f'{level} outline, mm', levels[level]['outline_mm'], OUTLINE[level])
    gear_numbers(who, native)
    named_rows(who, report)


def clips(p, who, report, sums):
    """Files and report agree, and a featured person has a face, a mouth and one clip of the right length."""
    folder, start = core.STAGE / 'Clips', f'A_{who}_'
    found = {f.stem.removeprefix(start) for f in sums if f.parent == folder and f.name.startswith(start)}
    said = report['native']['clips']
    need(CLIPS <= found, who, f'clips missing: {sorted(CLIPS - found)}')
    need(found == set(said) == set(report['clip_files']), who, f'clips differ between files and report: {sorted(found ^ set(said))}')
    if core.settings(p.i, 'pose').get('clips', {}).get('act'):
        acts = [(said[c]['frames'] - 1) / 30. for c, row in report['clip_files'].items() if row and row.get('face_curves') and c in said]
        need(any(ACT[0] <= s <= ACT[1] for s in acts), who, f'no acting clip of 10 to 15 s with face curves, found {acts}')
        parts = report['glb']['parts']
        need(parts.get('Body', {}).get('shapes') and 'Mouth' in parts, who, 'no face shapes or no modelled mouth')


class Delivery:
    """Hua Yan's delivery.json, read value by value. What is missing is a fault."""

    def __init__(self, who, report):
        self.who, self.report = who, report

    def value(self, *keys):
        found = dig(self.report, *keys)
        need(found is not None, self.who, f'delivery.json lacks {" / ".join(keys)}')
        return found

    def top(self, label, limit, *keys):
        found = self.value(*keys)
        if found is not None:
            worst = max(found) if isinstance(found, list) else found
            need(worst <= limit, self.who, f'{label} is {worst}, limit {limit}')


def her_files(her, doc, paths, sums):
    """The files are those that were measured, and the detail levels keep the scene and the outline."""
    who, value, top = her.who, her.value, her.top
    file = {k: f'{k}/{paths[k].name}' for k in ('FBX', 'LOD1', 'LOD2', 'GLB')}
    for kind, keys in {**{k: (f, 'sha256') for k, f in file.items()}, 'native': ('native', 'sha256')}.items():
        said = value(*keys)
        need(said is None or paths[kind] not in sums or said == sums[paths[kind]], who, f'{kind} file is not the one that delivery.json measured')
    for kind in ('FBX', 'LOD1', 'LOD2'):
        for key, limit in SAME.items():
            top(f'{kind} against the scene, {key},', limit, file[kind], 'difference', key)
        joint = value(file[kind], 'bones')
        need(joint is None or joint == JOINTS, who, f'{kind} has {joint} joints')
    top('GLB bounds, mm', .25, file['GLB'], 'bounds_error_mm')
    real = {m['name']: sum(doc['accessors'][q['indices']]['count'] // 3 for q in m['primitives']) for m in doc['meshes']}
    parts = value(file['FBX'], 'parts') or {}
    need(real == parts, who, f'the triangles of the GLB and of the FBX differ: {sorted(k for k in real.keys() | parts.keys() if real.get(k) != parts.get(k))}')
    need(value(file['FBX'], 'face_shapes') and f'{who}_Mouth' in parts, who, 'no face shapes or no modelled mouth')
    for level, (low, high) in RATIO.items():
        share = sum((value(file[level], 'parts') or {}).values()) / max(sum(real.values()), 1)
        need(low <= share <= high, who, f'{level} keeps {share:.1%} of the triangles, expected {low:.0%} to {high:.0%}')
        top(f'{level} body bounds, mm', 2., 'levels', level, 'body_bounds_change_mm')
        top(f'{level} outline, mm', OUTLINE[level], 'levels', level, 'outline_mm')


def her_body(her):
    """Soles, weights, stretch in every pose and the locked costume."""
    who, value, top = her.who, her.value, her.top
    if not DRESS_EXEMPT:
        top('bind sole, mm', .1, 'native', 'sole_error_mm')
    elif soles := value('native', 'sole_error_mm'):
        notes.append((who, f'the soles stand {max(soles)} mm off the ground in the bind pose. Locked by the owner, not judged'))
    top('weight from the other leg', .02, 'native', 'opposite_leg')
    need(not value('native', 'twists_without_skin'), who, 'twist joints without weight')
    poses = value('native', 'poses') or {}
    need(not poses or POSES <= poses.keys(), who, f'poses not measured: {sorted(POSES - poses.keys())}')
    for pose in poses:
        top(f'stretch of the skin in {pose}, %', STRETCH.get(pose, .2), 'native', 'poses', pose, 'skin_percent')
        if DRESS_EXEMPT:
            value('native', 'poses', pose, 'costume_percent')
        else:
            top(f'stretch of the locked costume in {pose}, %', STRETCH.get(pose, .2), 'native', 'poses', pose, 'costume_percent')
    worn = {pose: found for pose in poses if pose != 'overhead' and (found := dig(poses, pose, 'costume_percent')) is not None}
    if DRESS_EXEMPT and worn:
        worst = max(worn, key=worn.get)
        notes.append((who, f'the costume stretches by {worn[worst]}% at most, in {worst}. Locked by the owner, not judged'))
    for proof in ('mesh', 'touching', 'texels'):
        wrong = value('native', 'locked', proof, 'faults')
        need(not wrong, who, f'the locked costume changed, {proof}: {wrong}')
    value('native', 'locked', 'mesh', 'changed_skin_points')
    top('changed skin points on a costume face', 0, 'native', 'locked', 'mesh', 'touching_costume')
    points = value('native', 'locked', 'touching', 'points')
    need(points is None or points > 0, who, 'the test of the points that touch the costume covered none')


def her_clips(her, sums):
    """The clips on disk are those of the report, and one of them acts."""
    who, report, top = her.who, her.report, her.top
    folder, start = core.STAGE / 'Clips', f'A_{who}_'
    have = {f'Clips/{f.name}': s for f, s in sums.items() if f.parent == folder and f.name.startswith(start)}
    said = {k: v for k, v in report.items() if k.startswith('Clips/')}
    need(have == {k: v.get('sha256') for k, v in said.items()}, who, f'clips differ between files and delivery.json: {sorted(k for k in have.keys() | said.keys() if have.get(k) != said.get(k, {}).get("sha256"))}')
    acts = [(v['frames'] - 1) / v['fps'] for v in said.values() if v.get('face_curves')]
    need(any(ACT[0] <= s <= ACT[1] for s in acts), who, f'no acting clip of 10 to 15 s with face curves, found {acts}')
    for key in said:
        top(f'{key}, joints, mm', 1., key, 'joint_error_mm')
        top(f'{key}, face curves', .01, key, 'face_curve_error')


def heroine(who, report, doc, paths, sums):
    """Hua Yan's delivery.json, the limits of the residents wherever the standard has the same rule.

    hero_deliver.py writes made_with and one entry for each file, named "FBX/<file>" and so on. Her artist adds:
    native   sha256 of the .blend, sole_error_mm, opposite_leg and twists_without_skin, as check.py names them,
             poses: for each pose skin_percent and costume_percent, the stretched share of the skin and of the costume, each
             of its own surface, so that both together are never looser than one number for the whole,
             locked: the three reports of hero_lock.py. mesh is the strict test of everything. It lists the bare skin whose
             weights were repaired in changed_skin_points and counts those on a costume face in touching_costume, which
             must be 0. Anything else it finds is a fault. touching tests every point of a costume face, texels the maps
    levels   LOD1 and LOD2, each with body_bounds_change_mm and outline_mm
    bounds_error_mm in the entry of the GLB: the largest of its parts, reopened, against the scene
    """
    her = Delivery(who, report)
    her_files(her, doc, paths, sums)
    her_body(her)
    her_clips(her, sums)


def person(p, known, sums):
    who, paths = core.stem(p), expected(p)
    for kind, path in paths.items():
        need(path in sums, who, f'{kind} is missing: {name(path)}')
    doc = buf = None
    if paths['GLB'] in sums:
        checked = check_gltf.check(paths['GLB'])
        for text in checked['errors'] + checked['warnings']:
            need(False, who, f'GLB: {text}')
        if 'materials' in checked:
            doc, buf = check_gltf.load(paths['GLB'])
            joints(p, who, doc)
            textures(p, who, doc, buf, known, sums)
    report = read(paths['checks']) if paths['checks'] in sums else None
    if doc:
        bones[who] = len(doc['skins'][0]['joints'])
    if report:
        blender(p, who, report.get('made_with'))
    if report and doc:
        try:
            if p is HERO:
                heroine(who, report, doc, paths, sums)
            else:
                numbers(who, report, doc, paths, sums)
                clips(p, who, report, sums)
        except (KeyError, TypeError, ValueError, AttributeError) as gap:
            need(False, who, f'the check report is incomplete: {gap!r}. Run check.py for all sections')


# ------------------------------------------------------------------ the whole set

def blender(p, who, made):
    """The model was built and measured in one known version of Blender."""
    if not need(isinstance(made, dict) and BUILD in made and CHECK in made, who,
                f'the check report needs made_with with "{BUILD}" and "{CHECK}", found {sorted(made) if isinstance(made, dict) else made}'):
        return
    build, check = (str(made[k]) for k in (BUILD, CHECK))
    if need(re.match(r'\d+\.\d+\.\d+', build), who, f'made_with does not name the version of Blender: {build}'):
        need(build == check, who, f'built in Blender {build}, but measured in {check}')
        need(made.get('role') == ROLE, who, f'built in the role "{made.get("role")}". A delivery comes from the {ROLE}')
        if p is not HERO:
            built[who] = build


def one_build():
    """Another version of Blender settles the simulated cloth differently, so all residents come from the same one.
    Hua Yan was built with an earlier one and stays so. She only has to be measured in the version that built her."""
    usual = Counter(built.values()).most_common(1)
    for who, version in built.items():
        need(version == usual[0][0], who, f'built in Blender {version}, most residents in {usual[0][0]}')


def same_skeleton(row, total):
    """The R2 lab reports shared and helper joints separately. Earlier reports gave the total."""
    if 'helpers' not in row:
        return row.get('joints') == total
    return (row.get('joints') == JOINTS and type(row['helpers']) is int
            and row['helpers'] >= 0 and JOINTS + row['helpers'] == total)


def import_matches(p, mesh, poses, sums):
    """An old lab result with the same skeleton can describe a different mesh or Walk."""
    paths = expected(p)
    prefix = f'A_{core.stem(p)}_'
    clips = [f for f in sums if f.parent == core.STAGE / 'Clips' and f.name.startswith(prefix)]

    def tested(row, files):
        hashes = row.get('fbx_sha256')
        return isinstance(hashes, dict) and all(f in sums and hashes.get(name(f)) == sums[f] for f in files)

    # Stand and Bind are lab-only files. Require every delivered animation,
    # including the watchman's acting clip, regardless of the lab extras.
    return (tested(mesh, [paths[k] for k in ('FBX', 'LOD1', 'LOD2')])
            and bool(clips) and tested(poses, clips))


def evidence(people, sums):
    """Reports by other tools: Khronos, hair roots, the head against the first pass, retarget and Unreal."""
    khronos, hair, turn = rows('khronos.json', 'files'), rows('hair.json'), rows('retarget.json')
    unreal, poses, heads = rows('unreal.json'), rows('poses.json'), rows('head.json')
    for p in people:
        who = core.stem(p)
        glb = sums.get(expected(p)['GLB'])
        k, h, u, m, f = (t.get(who, {}) for t in (khronos, hair, unreal, poses, heads))
        need(k.get('errors') == k.get('warnings') == 0 and k.get('sha256') == glb, who, 'no clean Khronos result for this GLB')
        need(h.get('max_floating_mm', 99.) < OFF_SKIN and h.get('max_sunk_mm', 99.) < under_skin(who) and h.get('reversed_normals') == 0 and not h.get('warnings') and h.get('sha256') == glb,
             who, 'no clean hair root result for this GLB')
        same = f.get('sha256') == glb and first_glb(p).is_file() and f.get('first_pass_sha256') == digest(first_glb(p))
        need(same, who, 'no comparison of the head of this GLB with the first pass. Run check_head.py')
        need(not same or f.get('faults') == [], who, f'the head differs from the first pass: {"; ".join(f.get("faults") or ["no list of faults"])}')
        need(who in turn or p is HERO, who, 'no entry in retarget.json')
        need(same_skeleton(u, bones.get(who, 0)) and u.get('lods') == 3 and (u.get('material_slots') or u.get('slots')), who,
             f'no reopened Unreal import with the {bones.get(who, "")} joints of the GLB and three levels')
        need(m.get('max_joint_error_mm', 9.) <= 1., who, 'no Unreal joint sample within 1 mm')
        if p is not HERO:
            need(import_matches(p, u, m, sums), who, 'Unreal evidence does not match the delivered FBX meshes and clips')


def package(everybody, sums):
    """No empty, foreign or stray file, and nothing that Git would change."""
    stems = {core.stem(p) for p in everybody}
    for f in sums:
        start, label = head(f), name(f)
        need(start.strip(), 'package', f'{label} is empty')
        need(not start.startswith(POINTER), 'package', f'{label} is an LFS pointer, not the file')
        need(f.suffix not in HEADS or start.startswith(HEADS[f.suffix] + (POINTER,)), 'package', f'{label} is not a {f.suffix} file')
        if f.parent.name in ('rig', 'checks', 'GLB', 'FBX', 'LOD1', 'LOD2', 'Clips'):
            owner = f.stem[2:].rsplit('_', 1)[0] if f.parent.name == 'Clips' else f.stem
            need(owner in stems, 'package', f'{label} belongs to nobody')
        if f.suffix in TEXT:
            text = f.read_bytes()
            need(b'\r\n' not in text, 'package', f'{label} has Windows line ends. Git stores others, and the manifest would break')
            need(not re.search(rb'[A-Za-z]:[\\/]+Users[\\/]|/(home|Users)/\w', text), 'package', f'{label} holds a personal path')
    for shared in sorted(FOLDS | {'tiles.json'}):
        need(core.STAGE / 'Textures' / shared in sums, 'package', f'Textures/{shared} is missing. The folds and widths of new cloth need it')


def manifest_of(path):
    return {core.ROOT / file: sha for sha, file in (line.split('  ', 1) for line in path.read_text(encoding='utf-8').splitlines())}


def compare(who, want, have):
    for label, some in (('missing', want.keys() - have.keys()), ('not in the manifest', have.keys() - want.keys()),
                        ('changed', {f for f in want.keys() & have.keys() if want[f] != have[f]})):
        need(not some, who, f'{len(some)} files {label}: {", ".join(sorted(map(name, some))[:4])}')


def pinned():
    """The first pass is as the owner froze it. The standard names the hash of its manifest."""
    path = core.PINNED_ART / 'files.sha256'
    text = (core.ROOT / 'docs' / 'character-model-standard.md').read_text(encoding='utf-8')
    known = re.search(r'files\.sha256\) has SHA-256 `([0-9a-f]{64})`', text)
    if not need(path.is_file() and known, 'first pass', 'its manifest or the hash in the standard is missing'):
        return ''
    if not need(digest(path) == known[1], 'first pass', 'files.sha256 is not the one that the standard names'):
        return ''
    want, have = manifest_of(path), digests(f for f in files(core.PINNED_ART, core.PINNED_STAGE) if f != path)
    pointers = ends = 0
    for f in want.keys() & have.keys():
        if want[f] != have[f] and head(f).startswith(POINTER):
            have[f] = re.search(rb'oid sha256:([0-9a-f]{64})', head(f))[1].decode()       # the hash of the real file
            pointers += 1
        elif want[f] != have[f] and f.suffix in TEXT:
            # The manifest was written from a Windows checkout. Git stores and returns these files with other line ends.
            windows = hashlib.sha256(f.read_bytes().replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')).hexdigest()
            if windows == want[f]:
                have[f] = windows
                ends += 1
    compare('first pass', want, have)
    return f'{len(want)} pinned files compared, {pointers} by their LFS pointer, {ends} equal except for line ends'


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--ids', type=int, nargs='+', help='Check these people only')
    ap.add_argument('--list', action='store_true', help='Print the manifest of the present files')
    args = ap.parse_args()
    manifest = core.ART / 'files.sha256'
    sums = digests(f for f in files(core.ART, core.STAGE) if f != manifest)
    if args.list:
        sys.stdout.reconfigure(encoding='utf-8', newline='\n')
        print(''.join(f'{sha}  {name(f)}\n' for f, sha in sums.items()), end='')
        return
    everybody = [*core.PEOPLE, HERO]
    people = [p for p in everybody if not args.ids or p.i in args.ids]
    need(people, 'cast', 'nobody has these numbers')
    known = slots()
    for p in people:
        person(p, known, sums)
    one_build()
    evidence(people, sums)
    package(everybody, sums)
    if need(manifest.is_file(), 'manifest', f'{name(manifest)} is missing'):
        compare('manifest', manifest_of(manifest), sums)
    print(pinned())
    print(f'{len(people)} people and {len(sums)} files, {sum(f.stat().st_size for f in sums) / 1e9:.2f} GB')
    for who, text in faults:
        print(f'FAULT  {who}: {text}')
    for who, text in notes:
        print(f'NOTE   {who}: {text}')
    print(f'{len(faults)} faults' if faults else 'PASS')
    sys.exit(bool(faults))


if __name__ == '__main__':
    main()
