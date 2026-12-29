"""One command from delivered files to Unreal pictures.

    python -B tools/dcc/shuangjin_r2/engine/capture.py --ids 10 19 24 --source pinned
    python -B tools/dcc/shuangjin_r2/engine/capture.py --ids 24 --source r2 --sets look close turn
    python -B tools/dcc/shuangjin_r2/engine/capture.py --ids 24 --source r2 --scenes Saved/ShuangjinR2/stage

It measures skin and builds fallback maps, exports poses from Blender, imports and binds
people in one lab session, then reopens the project in a second session, verifies every
asset against the import report and takes the pictures. Steps whose inputs did not change
are skipped. Pictures and boards go to Saved/ShuangjinR2/engine/shots, and the full record
with settings and hashes to record_<label>.json beside that folder.

Sets, or all of them. Without another word they are taken in all four lights at Epic:
  look      portrait at 2 m                  shoulder  the game's camera at 2 m and 6 m
  close     face, three hair views, both hands and torso, and more angles in shade
  turn      twelve angles in shade, four in each other light
  hair      the three hair views before pale sky and before dark timber, in shade
  bald      the hair hidden and the brows left: four views of the face under a low sun that swings round
  bind      front and portrait in the bind pose, in shade
  clay      twelve angles in untextured grey clay, in sun
  light     the sun and the lantern swing round the portrait
  lod       every detail level from 3 m to 38 m, in shade
  approach  walking up from 9.5 m to 3.5 m, across the distances at which the levels change
  clip      every clip of the person       walk      out of the sun into shelter and back
  steps     six phases of the imported walk from three sides, plus collar, sleeves and waist in shade
  group     all people together: from afar, and with the game's camera at 2 m and 6 m. Again without equipment
  low       the game's camera at 2 m at the Low preset in 1920 x 1080, for completeness only
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent))
import core  # noqa: E402  It puts the first pass on the path, so this folder goes in front afterwards.
sys.path.insert(0, str(HERE))
import boards  # noqa: E402
import cameras  # noqa: E402
import guest  # noqa: E402
import lab  # noqa: E402

STATES = ('noon', 'shade', 'rain', 'night')
DISTANCES = (3, 5, 8, 12, 18, 26, 38)
HAIR = ('hair', 'hair_side', 'hair_back')
SETS = ('look', 'close', 'turn', 'shoulder', 'hair', 'bald', 'bind', 'clay', 'light', 'lod', 'approach', 'clip', 'walk',
        'group', 'low', 'steps')
STAMPS = lab.OUT / 'stamps.json'
FBX = lab.OUT / 'fbx'


def light_shots(add, i, sets, states, guide, kinds):
    """The sets that are taken in every light. guide: Hua Yan's first pass guides face, hair and finish only."""
    for state in states:
        if 'look' in sets and not guide:
            for kind in kinds:
                add(f'portrait_{state}_{kind}', i, 'portrait', state, kind)
        if 'shoulder' in sets and not guide:
            for view in ('shoulder_2m', 'shoulder_6m'):
                add(f'{view}_{state}', i, view, state)
        if 'close' in sets:
            add(f'face_{state}_{kinds[0]}', i, 'face', state)
            for view in HAIR if guide else (*HAIR, 'hand_l', 'hand_r', 'torso'):
                add(f'{view}_{state}', i, view, state)
        if 'turn' in sets:           # the person turns, or the wall would hide them
            for a in range(0, 360, 30 if state == 'shade' else 90):
                add(f'turn_{state}/{a:03d}', i, 'turn_0', state, spin=float(a))
    if 'low' in sets:
        for state in states:
            add(f'low_{state}', i, 'shoulder_2m', state, preset='Low', level=None, size=[1920, 1080])


def close_shots(add, i, sets, source, guide):
    """Close angles for which one light is enough."""
    if 'close' in sets:
        for view in ('face_34', 'face_l', 'face_r', 'eyes', *(() if guide else ('torso_back', 'legs'))):
            add(f'{view}_shade', i, view, 'shade')
    if 'hair' in sets:
        for behind in ('sky', 'timber'):
            for view in HAIR:
                add(f'{view}_shade_{behind}', i, view, 'shade', behind=behind)
    if 'bald' in sets and source == 'r2':            # a low sun swings from one side of the face to the other
        for view in ('face', 'face_34', 'face_l', 'face_r'):
            for k in range(9):
                add(f'bald/{view}_{k}', i, view, 'noon', who='bare', hide=['M_SJ2_Hair'], turn=-52. + 22.5 * k, pitch=-25.)
    if 'bind' in sets:
        for name, view in (('bind_front', 'turn_0'), ('bind_portrait', 'portrait')):
            add(name, i, view, 'shade', clip='Bind', at=0.)


def round_shots(add, i, sets):
    """The figure in clay from all sides, and a light that swings round the head."""
    if 'clay' in sets:
        for a in range(0, 360, 30):
            add(f'clay/{a:03d}', i, 'turn_0', 'noon', 'clay', spin=float(a))
    if 'light' in sets:
        for state, view in (('noon', 'portrait'), ('night', 'portrait')):
            for k in range(25):
                add(f'light_{state}/{k:03d}', i, view, state, turn=-84. + 7. * k, size=[960, 960],
                    hold=60 if k == 0 else 16)


def distance_shots(add, i, sets):
    """Detail levels by distance."""
    if 'lod' in sets:
        for metres in DISTANCES:
            for level in range(3):
                add(f'lod/{metres:g}m_{level}', i, f'game_{metres:g}', 'shade', level=level, hold=40, away=True)
    if 'approach' in sets:           # a player walks up at 1.5 m a second, 15 pictures a second
        for k in range(61):
            metres = round(9.5 - .1 * k, 2)
            add(f'approach/{k:03d}', i, f'game_{metres}', 'shade', level=cameras.level(metres), away=True,
                hold=40 if k == 0 else 10)


def moving_shots(add, i, sets, guide, marks):
    """The clips, and the walk out of the sun and back. marks: what export.py measured of this person."""
    if 'steps' in sets and not guide:
        for view in ('collar', 'sleeve_l', 'sleeve_r', 'waist'):
            add(f'{view}_shade', i, view, 'shade')
        # The last key repeats the first. Sample fractions of the cycle, just
        # like rig.paces, letting Unreal interpolate between imported keys.
        frames = marks.get('frames', {}).get('Walk', 0)
        if frames > 1:
            for angle in (0, 90, 180):
                for k in range(6):
                    add(f'steps_{angle:03d}/{k + 1}', i, 'turn_0', 'shade', spin=float(angle),
                        clip='Walk', at=(frames - 1) * k / (6 * 30.), hold=36 if not k else 18)
    if 'clip' in sets:
        for name, frames in marks.get('frames', {}).items():
            view, size = ('turn_30', [720, 1080]) if name in ('Walk', 'Raise', 'Crouch') else ('hair' if guide else 'portrait', [960, 960])
            for k in range(0, frames, 2):
                add(f'clip_{name}/{k:04d}', i, view, 'shade', clip=name, at=k / 30., size=size, hold=30 if k == 0 else 10)
    if 'walk' in sets and marks.get('pace'):
        for k, step in enumerate(cross(marks)):
            add(f'walk/{k:03d}', i, 'walk', 'shade', clip='Walk', hold=40 if k == 0 else 10, **step)


def shots(ids, source, sets, states, marks):
    """The full list, ordered so the preset, the light and the cast change as seldom as possible."""
    out = []

    def add(name, i, view, state, kind=None, who=source, **more):
        out.append(dict(file=f'{source}/{i:02d}/{name}.png', who=[[i, who]], view=view, state=state,
                        set=kind or kinds[0], **more))

    for i in ids:
        # The first pass as it was delivered, and under the new surfaces for comparison. The candidate has only its own.
        guide = i == guest.HUA_YAN.i             # she guides face, hair and finish only, so no pictures of her body
        kinds = ('new',) if source != 'pinned' else ('plain',) if guide else ('plain', 'new')
        light_shots(add, i, sets, states, guide, kinds)
        close_shots(add, i, sets, source, guide)
        round_shots(add, i, sets)
        distance_shots(add, i, sets)
        moving_shots(add, i, sets, guide, marks[i])
    if 'meter' in sets:
        for state in states:
            low, high = cameras.METER[state]
            for ev in ('auto', *(round(low - .5 + .25 * k, 2) for k in range(round((high - low) * 4) + 5))):
                add(f'meter/{state}_{ev}', ids[0], 'shoulder_6m', state, ev=ev, size=[1280, 720], hold=70 if ev == 'auto' else 14)
    if 'group' in sets:
        for state in states:
            for kind, who, views in ((kinds[0], source, ('group', 'group_2m', 'group_6m')), ('bare', 'bare', ('group', 'group_6m'))):
                for view in views if who != 'bare' or source == 'r2' else ():
                    out.append(dict(file=f'{source}/group/{view[6:] or "all"}_{state}_{kind}.png', view=view, state=state,
                                    set=kinds[0], who=[[i, who] for i in ids]))
    return sorted(out, key=lambda s: (s.get('preset') == 'Low', STATES.index(s['state']), s['view'].startswith('group')))


def cross(marks, sun=520., shade=40.):
    """From the sunlit court into the shade of the house, a turn on the spot and back, 15 pictures a second."""
    steps, frames = round((sun - shade) / marks['pace'] * 15), marks['frames']['Walk'] - 1
    path = [(sun + (shade - sun) * k / steps, 180.) for k in range(steps)]
    path += [(shade, 180. + 180. * k / 10) for k in range(10)] + [(shade + (sun - shade) * k / steps, 0.) for k in range(steps + 1)]
    return [dict(stand=[0., round(y, 2)], spin=spin, at=k * 2 % frames / 30.) for k, (y, spin) in enumerate(path)]


def digest(paths):
    files = ''.join(guest.source_stamp(p) for p in sorted(paths) if p.is_file())
    return hashlib.sha256(files.encode()).hexdigest()[:20]


def python(*args):
    subprocess.run([sys.executable, '-B', *map(str, args)], cwd=core.ROOT, check=True)


def arguments():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--ids', type=int, nargs='+', default=[10, 19, 24])
    ap.add_argument('--source', choices=('pinned', 'r2'), default='pinned')
    ap.add_argument('--sets', nargs='+', choices=(*SETS, 'all'), default=['look'])
    ap.add_argument('--states', nargs='+', choices=STATES, default=list(STATES))
    ap.add_argument('--scenes', type=Path, default=guest.RIGS, help='Folder of numbered scenes that use the working maps')
    ap.add_argument('--stage', type=Path, default=core.STAGE, help='Delivered FBX, LOD1 and LOD2 folders')
    ap.add_argument('--act', type=int, nargs='*', default=[], help='People who perform the acting clip of face_act.py')
    ap.add_argument('--meter', action='store_true', help='Find the locked exposure of each light again')
    ap.add_argument('--prepare', action='store_true', help='Export and import only, without pictures')
    ap.add_argument('--label', help='Name of the record. The default is the source and the ids')
    ap.add_argument('--force', action='store_true', help='Rebuild the masters and import again')
    return ap.parse_args()


def export_poses(args, known, fresh):
    """Export the poses of everybody whose scene changed. known: the stamps of the last run. fresh takes the new ones."""
    stale = []
    for i in args.ids:
        stem = guest.stem(i, args.source)
        key, stamp = f'pose {stem}', digest([guest.scene(i, args.source, args.scenes), HERE / 'export.py']) + 'act' * (i in args.act)
        fresh[key] = stamp
        if known.get(key) != stamp or not (FBX / f'{stem}.json').is_file():
            stale.append(i)
    extra = ['--pinned'] if args.source == 'pinned' else ['--scenes', args.scenes.resolve(), '--mesh']
    for ids, more in ((sorted(set(stale) - set(args.act)), []), (sorted(set(stale) & set(args.act)), ['--act'])):
        if ids:
            python(HERE.parent / 'slot.py', 'blender', HERE / 'export.py', '--', '--ids', *ids, *extra, *more)


def thin_levels(args, known, fresh):
    """Make the detail levels of people without a delivery."""
    thin = []
    for i in args.ids:
        name = guest.stem(i, 'r2')
        key, stamp = f'levels {name}', digest([guest.scene(i, 'r2', args.scenes), HERE.parent / 'levels_r2.py'])
        fresh[key] = stamp
        if not (core.STAGE / 'FBX' / f'{name}.fbx').is_file() and known.get(key) != stamp:
            thin.append(i)
    if thin:
        python(HERE.parent / 'slot.py', 'blender', HERE / 'levels.py', '--', '--ids', *thin, '--scenes', args.scenes.resolve())


def import_people(args, sets, label, known, fresh):
    """Import and bind whatever changed, and write the stamps. Returns the job for the lab."""
    tiles = list(core.MAPS.glob('T_SJ2_*')) + [core.MAPS / 'tiles.json']
    fresh['masters'] = digest([HERE / 'materials.py', HERE / 'graph.py', HERE / 'stage.py', *tiles, *(lab.OUT / 'maps').glob('T_*')])
    people = [[i, args.source] for i in args.ids] + [[i, 'bare'] for i in args.ids if args.source == 'r2' and {'bald', 'group'} & {*sets}]
    for i, source in people:
        stem, (folder, stage) = guest.stem(i, args.source), guest.delivery(i, args.source)
        fresh[f'person {source} {i}'] = digest([
            folder / f'{stem}.fbx', *stage.glob(f'LOD?/{stem}.fbx'), *stage.glob(f'Clips/A_{stem}_*.fbx'),
            *(lab.OUT / 'levels').glob(f'*/{stem}.fbx'), *FBX.glob(f'*{stem}*'), *guest.textures(i, args.source).glob('*.png'),
            HERE / 'people.py', HERE / 'guest.py', core.CAST / f'{i:02d}' / 'engine.json',
            lab.OUT / 'maps' / 'people' / f'{i:02d}.json']) + fresh['masters']
    job = dict(people=people, label=label, stage=str(core.STAGE), maps=str(core.MAPS))
    steps = ['materials', 'stage'] if known.get('masters') != fresh['masters'] else []
    if steps or any(known.get(k) != v for k, v in fresh.items() if k.startswith('person')):
        lab.launch(steps + ['people'], job, f'import_{label}')
    known = json.loads(STAMPS.read_text(encoding='utf-8')) if STAMPS.exists() else {}      # another run may have added some
    STAMPS.write_text(json.dumps({**known, **fresh}, indent=1), encoding='utf-8')
    return job


def main():
    args = arguments()
    core.STAGE = args.stage.resolve()
    core.MAPS = core.STAGE / 'Textures' if args.scenes.resolve() == guest.RIGS else core.WORK / 'maps'
    sets = ['meter'] if args.meter else SETS if 'all' in args.sets else args.sets
    label = args.label or f'{args.source}_' + '_'.join(f'{i:02d}' for i in args.ids)
    known = json.loads(STAMPS.read_text(encoding='utf-8')) if STAMPS.exists() and not args.force else {}
    fresh = {}

    python(HERE / 'maps.py', '--ids', *args.ids)
    export_poses(args, known, fresh)
    if args.source == 'r2' and {'lod', 'approach'} & {*sets}:
        thin_levels(args, known, fresh)
    job = import_people(args, sets, label, known, fresh)
    if args.prepare:
        return

    marks = {i: json.loads((FBX / f'{guest.stem(i, args.source)}.json').read_text(encoding='utf-8')) for i in args.ids}
    job['shots'] = shots(args.ids, args.source, sets, args.states, marks)
    label = 'meter' if args.meter else label
    job['label'] = label
    lab.launch(['verify', 'shoot'], job, f'shoot_{label}', timeout=7200)
    for path in boards.make(lab.OUT / f'record_{label}.json'):
        print(path)


if __name__ == '__main__':
    main()
