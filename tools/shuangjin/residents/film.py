"""Film the residents' movements in the running city, and measure where both soles are in every frame.

  python -B -m tools.shuangjin.residents.film --ids 1 15 --moves Sit Eat        frame strips and soles, one game session
  python -B -m tools.shuangjin.residents.film --ids 3 --moves Loaded --sides front side --frames 10
  python -B -m tools.shuangjin.residents.film --ids 3 --moves Sit Turn Snow --live      the game itself performs, see LIVE
  python -B -m tools.shuangjin.residents.film --dry-run                         takes, places and length, no game
  python -B -m tools.shuangjin.residents.film --sheets                          sheets and soles again from the last frames
  python -B -m tools.shuangjin.residents.film --ids 1 --moves Sit --trial       allows modules older than Source. Never evidence

A sheet per person and move goes to Saved/ResidentMoves/film/<NN>_<Key>/<Move>.jpg: one row per side, frames evenly over the
clip. A gait gets one more row, a fixed camera that the person walks past. Beside it <Move>.json holds the soles per frame, how
far each planted point slides, and the record of the capture hook. summary.json lists the worst of the run.

Without --live the resident's own mesh plays the sequence, and this tool carries the person along at the speed of the gait.
That judges the clips. With --live the game gets orders (`murim.Residents.Do`) and nothing else touches the person after the
start. That judges the game, and `murim.Residents.Feet` tells in every frame which foot it means to keep still. The capture hook opens the city, sets hour and sky and waits until it has settled. The Python side
starts through -ExecCmds and runs the takes when the hook's first picture of the session exists.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import time
import traceback
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'Saved/ResidentMoves/film'
JOB = OUT / 'job.json'
RAW = OUT / 'raw'
CLIPS = ROOT / 'Saved/ResidentMoves/clips'
BOUNDS = ROOT / 'Saved/ResidentMoves/bounds.json'
DATA = ROOT / 'Content/Data/Residents.json'
DEV = ROOT / 'Source/MurimGame/Private/Residents'
MAP = '/Game/Maps/L_ShuangjinCrossings'
FPS = 30
SIZE = 1280, 720
FAR = 320.                                       # cm from the person
SIDES = {'front': 25., 'side': 90., 'back': 150., 'other': -70.}      # degrees from the way the person faces, to their right
USUAL_SIDES = 'front', 'side', 'back'
SETTLE = 24                                      # frames after a cut, for TSR and Lumen
FIRST_SETTLE = 90                                # after a change of place
PASS_CM = 360.                                   # the way of the walk past a fixed camera
SEGMENT = 3000                                   # frames per session of the hook. Forced weather holds for longer
SPARE = 240                                      # frames the hook waits beyond the planned ones
JOINTS = 'foot_l', 'ball_l', 'foot_r', 'ball_r', 'hand_l', 'hand_r', 'pelvis', 'head'
GROUNDED_CM = .5                                 # a sole point below this height may bear weight
EYE_CM = 5.                                      # a camera that follows is one frame behind
SLIDE_MM = 2.                                    # a planted point that wanders further counts as sliding
PROBE_CM = 25.                                   # up and down from a sole point, to find the floor
SINK_CM = .3                                     # a standing foot whose sole is deeper in the floor counts as clipping
TILE = 240, 360
# What --live can show: orders by frame, the clip whose seat or bed decides where the person stands, and the length.
# Whoever carries a load sets it down before a meal or for the night. An order with ? takes it up again for the next side, and
# the game may refuse that. With `bare` the hands must be free first, so what follows waits for that person's own TakeOff.
# `walk` is the frame of the order to go to the goal of the place, and the pictures cover the `shown` frames from there on. The rest
# is for the door to close again. With `bundle` only those take part who carry it on a walk. The others have a load of their own.
GOAL = 'D4-02_Training'                          # where walkers head for, another with --to
LIVE = {
    'Sit': dict(top='Sit', length=640, orders=((0, 'Sit'), (110, 'Eat'), (440, 'Rest'), (480, 'GetUp'), (560, '?PutOn'))),
    'Sleep': dict(top='Sleep', bare=True, length=560, orders=((0, 'Sleep'), (330, 'GetUp'), (480, '?PutOn'))),
    'Turn': dict(length=130, orders=((0, 'Turn {back}'),)),
    'StepAside': dict(length=200, orders=((0, 'StepAside left'), (100, 'StepAside right'))),
    'Stumble': dict(length=360, orders=tuple((90 * k, f'Stumble {side}') for k, side in enumerate(('front', 'back', 'left', 'right')))),
    'Work': dict(length=190, orders=((0, 'Work'), (140, 'Rest'))),
    'Sweep': dict(bare=True, length=240, orders=((0, 'Sweep'), (140, 'Rest'), (230, '?PutOn'))),
    'PickUp': dict(bare=True, length=200, orders=((0, 'PickUp'), (100, 'PutDown'), (190, '?PutOn'))),
    'TakeOff': dict(bare=True, length=120, orders=((0, 'TakeOff'), (20, 'PutOn'))),
    'Door': dict(spot='door', length=250, walk=5, shown=60, orders=()),
    'DoorBundle': dict(spot='door', bare=True, bundle=True, length=420, walk=100, shown=95, orders=((0, 'PickUp'),)),
    'Salute': dict(length=90, orders=((0, 'Salute'),)),
    'GestureOut': dict(length=190, orders=((0, 'GestureOut'), (140, 'Rest'))),
    **{gait: dict(length=270, gait=gait, orders=((0, f'Gait {gait}'),)) for gait in ('Walk', 'Loaded', 'Frail', 'Snow')},
}
FEET = re.compile(r' (left|right) (stands|swings) at X=(\S+) Y=(\S+) Z=(\S+) yaw')
REFUSED = 'Move refused', 'Walk refused'
# Real places in the city. `ground` is the floor between the feet, `yaw` the way the person faces. For a seat or bed `at` is the
# placed piece, and the clip's own `top` says where the person stands from its middle.
SPOTS = {
    'open': dict(at=(-4700., 900., 400.), yaw=-90., what='middle of the crossing of ST-02 and ST-08, 3.8 m clear all round, its stones up to 2.4 cm off the level'),
    'stool': dict(at=(6036.23, -6006.8, 1078.84), yaw=93.44, piece='SM_Stool_Square', side=(25., 90., -75.),
                  what='stool of Yard-TeaTerrace, the person faces away from the table'),
    'bed': dict(at=(-7105.0, 3469.1, 855.0), yaw=21.32, piece='SM_Bed_Plank', bed='D2-03_R6_B2', side=(5., 60., -40.), far=300., high=165., aim=75.,
                what='bed in room 6 of D2-03, the open long side lies ahead of the person'),
    # Seen from both sides, as some reach with the left hand and some with the right, and over the shoulder.
    'door': dict(at=(9830., 930., 1225.), yaw=31.6, side=(100., -100., 165.), far=300., high=150., aim=105., goal='D4-11_Door_01/in',
                 what='landing outside D4-11_Door_01, closed double leaves that open inwards'),
}


def spot_of(facts):
    """By what lies under the person: a seat, a bed or nothing."""
    top = facts.get('top')
    return 'open' if not top else 'bed' if max(top['half']) > .5 else 'stool'


def ahead(yaw, along, right=0.):
    """An offset in the plane, from the way somebody faces. Unreal's +y is to the right of +x."""
    a = math.radians(yaw)
    return along * math.cos(a) - right * math.sin(a), along * math.sin(a) + right * math.cos(a)


def aim(eye, target):
    gap = [b - a for a, b in zip(eye, target)]
    return math.degrees(math.atan2(gap[1], gap[0])), math.degrees(math.atan2(gap[2], math.hypot(gap[0], gap[1])))


# Plan -------------------------------------------------------------------------------------------------------------------

def start_of(spot, facts):
    """Where the feet stand before the move."""
    x, y, z = spot['at']
    if 'piece' in spot:
        top = facts['top']                       # its middle in the packed rig, metres, the person faces -y and their left is +x
        dx, dy = ahead(spot['yaw'], 100. * top['y'], 100. * top['x'])
        x, y = x + dx, y + dy
    return x, y, z


def cameras(spot, start, sides, far, tall):
    """{side: pose} round the person, or round the middle of a bed."""
    out = {}
    angles = dict(zip(USUAL_SIDES, spot['side'])) if 'side' in spot else SIDES
    for side in sides:
        dx, dy = ahead(spot['yaw'] + angles.get(side, SIDES[side]), spot.get('far', far))
        x, y, z = spot['at'] if 'far' in spot else start
        eye = x + dx, y + dy, z + spot.get('high', 140.)
        out[side] = [*eye, *aim(eye, (x, y, z + spot.get('aim', .5 * tall)))]
    return out


def shots_of(length, count):
    """Frames of the pictures, evenly over a clip, the first and last included."""
    count = max(2, min(count, length + 1))
    return [round(k * length / (count - 1)) for k in range(count)]


def take(person, move, facts, sides, args, scale):
    """Everything the game needs for one person and move."""
    spot = SPOTS[spot_of(facts)]
    start = start_of(spot, facts)
    frames, gait = facts['frames'], facts['kind'] == 'Gait'
    speed = facts.get('cycleCm', 0.) / frames if gait else 0.
    length = frames
    parts = []
    for side, pose in cameras(spot, start, sides, args.far, person['tall']).items():
        parts.append(dict(side=side, camera=pose, start=start, yaw=spot['yaw'], follow=gait, length=length, shots=shots_of(length, args.frames)))
    if gait and speed > 0.:
        length = min(round(PASS_CM / speed), 10 * FPS)
        back = ahead(spot['yaw'], -.5 * speed * length)
        off = ahead(spot['yaw'], 0., args.far)
        eye = start[0] + off[0], start[1] + off[1], start[2] + 90.
        parts.append(dict(side='pass', camera=[*eye, *aim(eye, (start[0], start[1], start[2] + 80.))],
                          start=(start[0] + back[0], start[1] + back[1], start[2]), yaw=spot['yaw'], follow=False, length=length,
                          shots=shots_of(length, args.frames)))
    name = f"A_SJ2_{person['id']:02d}_{person['key']}_{move}"
    return dict(id=person['id'], key=person['key'], move=move, spot=spot_of(facts), frames=frames, loop=facts['loop'], speed=speed,
                live=False, bounds=scale, mesh=f"SK_SJ2_{person['id']:02d}_{person['key']}",
                asset=f"/Game/Characters/Residents/{person['key']}/{name}", floor=start[2], parts=parts)


def live_take(person, name, args, helped=True):
    """The same for something the game performs by itself. Without help, clothes come through each other as the clip has them."""
    act = LIVE[name]
    top = person['moves'][act['top']] if 'top' in act else dict()
    where, gait = act.get('spot') or spot_of(top), act.get('gait')
    spot = SPOTS[where]
    start = start_of(spot, top)
    back = round(math.remainder(spot['yaw'] + 170., 360.), 1)
    wait = person['moves'].get('TakeOff', {}).get('frames', 0) if act.get('bare') else 0
    length = act['length'] + wait + any('PutOn' in text for _, text in act['orders']) * person['moves'].get('PutOn', {}).get('frames', 0)
    orders = [(frame + wait * (frame > 0), '?' * text.startswith('?') + f"murim.Residents.Do {person['id']} " + text.lstrip('?').format(back=back))
              for frame, text in act['orders']]
    orders.insert(0, (0, f'murim.Residents.SurfaceHelp {int(helped)}'))
    last = []
    if gait:
        orders.append((1, f"murim.Residents.Walk {person['id']} {args.to}"))
        last = [f"murim.Residents.Walk {person['id']} stop", f"murim.Residents.Do {person['id']} Gait Walk"]
    shots = shots_of(length, args.frames)
    if 'walk' in act:
        orders.append((act['walk'] + wait, f"murim.Residents.Walk {person['id']} {spot['goal']}"))
        last = [f"murim.Residents.Walk {person['id']} stop"]
        shots = [act['walk'] + wait + frame for frame in shots_of(act['shown'], args.frames)]
    parts = [dict(side=side, camera=pose, start=start, yaw=spot['yaw'], follow=bool(gait), length=length,
                  shots=shots, orders=orders, last=last)
             for side, pose in cameras(spot, start, args.sides, args.far, person['tall']).items()]
    return dict(id=person['id'], key=person['key'], move=name + '-before' * (not helped), spot=where, live=True, speed=0., floor=start[2], parts=parts,
                mesh=f"SK_SJ2_{person['id']:02d}_{person['key']}")


def takes_part(person, name):
    """Whoever has a load of their own sets the bundle down before a walk."""
    return not LIVE[name].get('bundle') or 'Bundle' in person['moves'].get('Loaded', {}).get('carry', {}).values()


def cost(one):
    return FIRST_SETTLE + sum(SETTLE + part['length'] + 2 for part in one['parts'])


def segments(takes):
    """Takes per session of the hook."""
    out, spent = [], SEGMENT
    for one in takes:
        if spent + cost(one) > SEGMENT:
            out.append([])
            spent = 0
        out[-1].append(one)
        spent += cost(one)
    return out


def people(ids, folder):
    """The chosen residents with their clip facts and height."""
    from tools.shuangjin.residents import capture
    bodies, out = capture.bodies(), []
    for row in json.loads(DATA.read_text(encoding='utf8'))['residents']:
        told = folder / f"{row['id']:02d}" / 'moves.json'
        if (not ids or row['id'] in ids) and told.is_file():
            facts = json.loads(told.read_text(encoding='utf8'))
            out.append(dict(id=row['id'], key=row['key'], tall=bodies[row['key']]['maxCm'][2], moves=facts['moves']))
    if lacking := set(ids) - {p['id'] for p in out}:
        raise SystemExit(f'No clip facts for {sorted(lacking)} in {folder}')
    return out


def plan(args):
    scales = {}
    if BOUNDS.is_file():
        for row in json.loads(BOUNDS.read_text(encoding='utf8'))['residents']:
            scales.update({(row['id'], move): m['scale'] for move, m in row['moves'].items()})
    takes, lacking = [], []
    if args.live:
        if unknown := set(args.moves) - set(LIVE):
            raise SystemExit(f'The game has no act {sorted(unknown)}. Known: {", ".join(LIVE)}')
        takes = [live_take(person, name, args, helped) for person in people(args.ids, args.clips) for name in args.moves or LIVE
                 if takes_part(person, name) for helped in ((False, True) if args.before else (True,))]
        return in_order(takes)
    for person in people(args.ids, args.clips):
        for move in args.moves or person['moves']:
            if move not in person['moves']:
                lacking.append(f"{person['id']:02d} {move}")
                continue
            one = take(person, move, person['moves'][move], args.sides, args, scales.get((person['id'], move), 1.))
            one.update(helped=True, aside=person['moves'][move].get('aside', False))
            if not (ROOT / 'Content' / (one['asset'].removeprefix('/Game/') + '.uasset')).is_file():
                lacking.append(one['asset'])
            else:
                takes += [dict(one, helped=False, move=move + '-before')] * args.before + [one]
    if lacking:
        print('Not imported or not made:', ', '.join(lacking))
    return in_order(takes)


def in_order(takes):
    """One place after the other, so that the light settles less often."""
    return sorted(takes, key=lambda t: (list(SPOTS).index(t['spot']), t['id']))


# The run ----------------------------------------------------------------------------------------------------------------

def signal(index):
    return f'XF-film-{index}-ready.png'


def script(index, takes, city):
    """The hook opens the city, settles at the first camera, takes a picture as the signal, and waits for the takes."""
    label, _, _ = city.PRESETS['epic']
    hour, season, day, weather = city.CONDITIONS['noon']
    clock = dict(op='force_clock', year=1, season=season, day=day, tickInDay=round(hour * city.TICKS_PER_HOUR), speed=1, flag=False)
    x, y, z, yaw, pitch = takes[0]['parts'][0]['camera']
    begin, *rest = city.open_session()
    steps = [begin, dict(op='ui_set_graphics_preset', target=label, upscaler='TSR', renderScale=100., sharpness=.35), *rest, clock,
             dict(op='force_weather', speed=weather, flag=True),
             dict(op='set_camera_pose', x=x, y=y, z=z, yaw=yaw, pitch=pitch), *city.settle_light(clock, city.FIRST_SETTLE_FRAMES),
             dict(op='capture_screenshot', output=signal(index)),
             dict(op='wait_frames', frames=sum(map(cost, takes)) + SPARE), dict(op='quit_app')]
    return dict(schemaVersion=1, id=f'XF-film-{index}', kind='Capture', resolution=list(SIZE), evidence=[signal(index)], steps=steps)


def has_live_command():
    return any('murim.Residents.Do' in path.read_text(encoding='utf8') for path in DEV.glob('*.cpp'))


def run(takes, args):
    """One start of the game for all takes. True when the hook passed and every take was filmed."""
    from tools.shuangjin.engine import capture as city, run as engine
    parts, paths = segments(takes), []
    RAW.mkdir(parents=True, exist_ok=True)
    for old in RAW.iterdir():
        old.unlink()
    for index, some in enumerate(parts):
        (city.HOOK_OUT / signal(index)).unlink(missing_ok=True)
        path = OUT / f'script-{index}.json'
        city.write(path, script(index, some, city))
        paths.append(path.relative_to(ROOT).as_posix())
    source = f'-PlaytestScript={paths[0]}'
    if len(paths) > 1:
        city.write(OUT / 'batch.json', dict(schemaVersion=1, scripts=paths))
        source = f"-PlaytestBatch={(OUT / 'batch.json').relative_to(ROOT).as_posix()}"
    points = {one['id']: {f'{side} {name}': [joint, [float(v) for v in at[:3]]] for side, both in sole_points(one['id']).items()
                          for name, (joint, at) in both.items()} for one in takes}
    write(JOB, dict(raw=str(RAW), points=points, signals=[str(city.HOOK_OUT / signal(k)) for k in range(len(parts))], segments=parts))
    me = Path(__file__).resolve().as_posix()       # a relative one is looked for beside the editor
    command = [MAP, '-game', source, '-ForceSeed=20260101', '-MurimNoLane',
               '-MurimPlaytestIni=Saved/Playtest/film.ini', '-RenderOffscreen',
               '-MurimNoCursorWarp', '-Windowed', f'-ResX={SIZE[0]}', f'-ResY={SIZE[1]}', '-ForceRes', '-nosound', '-nosplash',
               '-unattended', '-usefixedtimestep', f'-fps={FPS}', '-Deterministic', '-devlog', '-stdout', '-FullStdOutLogOutput',
               f'-PlaytestRunId={uuid.uuid4().hex}', f'-ExecCmds=py {me}']
    go = engine.run_editor if args.trial else engine.launch
    engine.LOGS.mkdir(parents=True, exist_ok=True)
    start = time.monotonic()
    code = go(command, 'residents-film.log', dict(FILM_JOB=str(JOB), PYTHONDONTWRITEBYTECODE='1'), 'Playtest script finished: PASS')
    engine.strip_editor_litter()
    log = (engine.LOGS / 'residents-film.log').read_text(encoding='utf8', errors='replace')
    done = [k for k in range(len(takes)) if (RAW / f'{k:03d}.json').is_file()]
    print(f'{len(done)} of {len(takes)} takes filmed in {time.monotonic() - start:.0f} s', flush=True)
    for line in log.splitlines():
        if '[FILM] failed' in line or 'LogPython: Error' in line:
            print(line[-300:])
    if refused := refusals(log.splitlines()):
        print(f'The game refused {len(refused)} orders: {", ".join(refused[:8])}')
    write(OUT / 'feet.json', feet_told(log.splitlines()))
    return not code and len(done) == len(takes) and '[FILM] failed' not in log and not refused


# Soles --------------------------------------------------------------------------------------------------------------------

def sole_points(i):
    """{side: {'heel' or 'ball': (joint, point from that joint's bind pose in Unreal cm)}} measured on the person's own shoes."""
    import numpy as np
    sys.path.insert(0, str(ROOT / 'tools/ue_import'))
    import import_resident_moves as writer
    person = writer.packed_person(i)
    bind = writer.bind_pose(person)
    out = {}
    for side in 'lr':
        ids = [person.rig.ids[f'foot_{side}'], person.rig.ids[f'ball_{side}']]
        low = []
        for part in person.parts.values():
            mine = (np.isin(part.ids, ids) * part.w).sum(1) > .5
            shoe = part.posed(person.rig.world())[mine]
            low.append(part.v[mine][shoe[:, 2] < .008])
        sole = np.concatenate(low) * (100., -100., 100.)
        foot, ball = (bind[k, :3, 3] for k in ids)
        way = (ball - foot) * (1, 1, 0)
        way /= np.linalg.norm(way)
        along = (sole - foot) @ way
        heel = sole[along < along.min() + 1.5].mean(0)
        tread = sole[abs((sole - ball) @ way) < 1.5].mean(0)
        heel[2] = tread[2] = sole[:, 2].min()                      # the bottom of the shoe, not the middle of its rounded edge
        local = lambda k, p: np.linalg.inv(bind[k]) @ np.append(p, 1.)
        out[side] = dict(heel=(f'foot_{side}', local(ids[0], heel)), ball=(f'ball_{side}', local(ids[1], tread)))
    return out


def soles(points, rows):
    """{'l heel': (frames, 3) in the world} from the joints that the game wrote down."""
    import numpy as np
    import import_resident_moves as writer
    out = {}
    for side, both in points.items():
        for name, (joint, at) in both.items():
            world = writer.placed(np.array([row['joints'][joint] for row in rows], 'd'))
            out[f'{side} {name}'] = np.einsum('kab,b->ka', world, at)[:, :3]
    return out


def refusals(lines):
    """The orders that the game turned down, without those that it may."""
    out, last = [], ''
    for line in lines:
        if '[FILM] order ' in line:
            last = line.split('[FILM] order ', 1)[1].strip()
        elif any(mark in line for mark in REFUSED) and not last.startswith('?'):
            out.append(last or 'one that is not from this tool')
    return out


def feet_told(lines):
    """{'take part frame': {'l' or 'r': [whether the game keeps this foot still, height of its print]}} from the log."""
    out, now = {}, None
    for line in lines:
        if '[FILM] feet ' in line:
            now = out.setdefault(line.split('[FILM] feet ', 1)[1].strip(), {})
        elif now is not None and (found := FEET.search(line)):
            now[found[1][0]] = [found[2] == 'stands', float(found[5])]
            now = None if len(now) == 2 else now
    return out


def stretches(down):
    """[(first, last)] of the frames in a row that are true."""
    out, first = [], None
    for k, yes in enumerate([*down, False]):
        if yes and first is None:
            first = k
        elif not yes and first is not None:
            out.append((first, k - 1))
            first = None
    return out


def slides(path, floor, stands=None):
    """How far one sole point wanders while it bears weight: worst distance in mm from where it came down, with its frames.

    floor: one height, or one per frame. stands: whether the game means the foot to stay, where it said so. The frame in which
    a point lands or leaves still belongs to the step, so it does not count."""
    import numpy as np
    down = path[:, 2] < np.asarray(floor) + GROUNDED_CM
    if stands is not None:
        down = down & np.asarray(stands, bool)
    worst = dict(mm=0., frames=None)
    for first, last in stretches(down):
        first, last = first + (first > 0), last - (last < len(path) - 1)
        if last <= first:
            continue
        gone = 10. * np.linalg.norm(path[first:last + 1, :2] - path[first, :2], axis=1).max()
        if gone > worst['mm']:
            worst = dict(mm=round(float(gone), 2), frames=[first, last])
    return worst


def filmed(rows):
    """Whether the person was drawn in every frame and the camera was where it should be. A body that nobody sees keeps its
    last pose, and its soles would look perfectly still."""
    return all(row['seen'] and row['eyeOffCm'] < EYE_CM for row in rows)


def judge(one, index, raw, points, told):
    """The soles of one take, part by part. `told` is what the game said about its feet, empty without --live."""
    import numpy as np
    out = []
    for n, (part, rows) in enumerate(zip(one['parts'], raw['parts'])):
        found, slid, height, stood = soles(points, rows), {}, {}, {}
        feet = [told.get(f"{index} {n} {row['frame']}", {}) for row in rows]
        heard = all(len(both) == 2 for both in feet)
        for name, path in found.items():
            # Paving is uneven, so in play every point has a floor of its own. Without one it hangs in the air. A clip alone
            # knows only a level floor and is judged on that.
            drawn = [row['ground'][name] if one['live'] else one['floor'] for row in rows]
            floor = np.array([path[k, 2] - PROBE_CM if z is None else z for k, z in enumerate(drawn)])
            slid[name] = slides(path, floor, [both[name[0]][0] for both in feet] if heard else None)
            height[name] = path[:, 2] - floor
            stood[name] = np.array([both[name[0]][0] for both in feet]) if heard else np.full(len(rows), True)
        out.append(dict(side=part['side'], filmed=filmed(rows), feetFromTheGame=heard, slide=slid, worstMm=max(s['mm'] for s in slid.values()),
                        lowestCm=round(min(float(h.min()) for h in height.values()), 3),
                        sunkCm=round(max(0., *(float(-h[stood[name]].min(initial=0.)) for name, h in height.items())), 3),
                        frames=[dict(frame=row['frame'], **{name: [round(float(v), 3) for v in path[k]] for name, path in found.items()},
                                     planted=[name for name in found if height[name][k] < GROUNDED_CM
                                              and (not heard or feet[k][name[0]][0])]) for k, row in enumerate(rows)]))
    return out


# Sheets -------------------------------------------------------------------------------------------------------------------

def picture(index, part, frame):
    return RAW / f'{index:03d}-{part}-{frame:04d}.png'


def tile(path, text, wide):
    """The middle of one frame, wider for a bed and for a walk past the camera."""
    from PIL import Image, ImageDraw
    if not path.is_file():
        image = Image.new('RGB', TILE, (60, 20, 20))
    else:
        image = Image.open(path).convert('RGB')
        w, h = image.size
        keep = h * TILE[0] * (2 if wide else 1) / TILE[1]
        image = image.crop((round((w - keep) / 2), 0, round((w + keep) / 2), h))
        image.thumbnail((TILE[0] * (2 if wide else 1), TILE[1]), Image.LANCZOS)
    ImageDraw.Draw(image).text((5, 4), text, fill=(255, 240, 120))
    return image


def sheet(index, one, target):
    """The sides below each other, at most 2000 pixels either way."""
    from PIL import Image
    rows = []
    for n, part in enumerate(one['parts']):
        wide = part['side'] == 'pass' or one['spot'] == 'bed'
        tiles = [tile(picture(index, n, frame), f"{one['id']:02d} {one['move']} {part['side']} {frame}", wide) for frame in part['shots']]
        across = 2000 // max(t.width for t in tiles)
        for first in range(0, len(tiles), across):
            line = tiles[first:first + across]
            row, x = Image.new('RGB', (sum(t.width for t in line), max(t.height for t in line))), 0
            for one_tile in line:
                row.paste(one_tile, (x, 0))
                x += one_tile.width
            rows.append(row)
    out, y = Image.new('RGB', (max(r.width for r in rows), sum(r.height for r in rows))), 0
    for row in rows:
        out.paste(row, (0, y))
        y += row.height
    out.thumbnail((2000, 2000), Image.LANCZOS)
    target.parent.mkdir(parents=True, exist_ok=True)
    out.save(target, quality=88)


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1) + '\n', encoding='utf8', newline='\n')


def finish(trial):
    """Sheets and measurements from the raw frames. True when no planted sole slides or sinks."""
    from tools.shuangjin.engine import capture as city
    job, index, summary = json.loads(JOB.read_text(encoding='utf8')), 0, []
    told_feet = json.loads((OUT / 'feet.json').read_text(encoding='utf8')) if (OUT / 'feet.json').is_file() else {}
    for n, some in enumerate(job['segments']):
        meta = (city.HOOK_OUT / signal(n)).with_suffix('.meta.json')
        game = json.loads(meta.read_text(encoding='utf-8-sig')) if meta.is_file() else {}
        for one in some:
            told, base = RAW / f'{index:03d}.json', OUT / f"{one['id']:02d}_{one['key']}" / (one['move'] + '-live' * one['live'])
            if told.is_file():
                parts = judge(one, index, json.loads(told.read_text(encoding='utf8')), sole_points(one['id']), told_feet)
                sheet(index, one, base.with_suffix('.jpg'))
                row = dict(id=one['id'], move=one['move'], spot=one['spot'], live=one['live'], worstMm=max(p['worstMm'] for p in parts),
                           lowestCm=min(p['lowestCm'] for p in parts), sunkCm=max(p['sunkCm'] for p in parts),
                           filmed=all(p['filmed'] for p in parts), sheet=base.with_suffix('.jpg').relative_to(ROOT).as_posix())
                write(base.with_suffix('.json'), dict(row, evidence='trial, no evidence' if trial else 'current build', parts=parts, game=game))
                summary.append(row)
                print(f"{one['id']:02d} {one['key']} {one['move']}: slides {row['worstMm']} mm, sinks {row['sunkCm']} cm, "
                      f"{row['sheet']}{'' if row['filmed'] else ' NOT FILMED, the person was out of view'}")
            index += 1
    write(OUT / 'summary.json', dict(slideLimitMm=SLIDE_MM, sinkLimitCm=SINK_CM, takes=summary))
    return bool(summary) and all(row['filmed'] and row['worstMm'] <= SLIDE_MM and row['sunkCm'] <= SINK_CM for row in summary)


def options(arguments):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--ids', type=int, nargs='+', default=[])
    ap.add_argument('--moves', nargs='+', default=[])
    ap.add_argument('--sides', nargs='+', choices=SIDES, default=list(USUAL_SIDES))
    ap.add_argument('--frames', type=int, default=8, help='pictures per side')
    ap.add_argument('--far', type=float, default=FAR, help='cm from the person, 250 to 400')
    ap.add_argument('--clips', type=Path, default=CLIPS)
    ap.add_argument('--live', action='store_true', help='the game performs: ' + ', '.join(LIVE))
    ap.add_argument('--to', default=GOAL, help='where walkers head for with --live')
    ap.add_argument('--before', action='store_true', help='every move also without the help of the surfaces, as <Move>-before')
    ap.add_argument('--trial', action='store_true')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--sheets', action='store_true')
    args = ap.parse_args(arguments)
    if not 250. <= args.far <= 400.:
        ap.error('--far must be 250 to 400')
    return args


def main(arguments=None):
    args = options(arguments)
    sys.path.insert(0, str(ROOT))
    if args.sheets:
        return 0 if finish(args.trial) else 1
    if args.live and not has_live_command():
        raise SystemExit('The game has no murim.Residents.Do yet. Leave out --live')
    takes = plan(args)
    if not takes:
        raise SystemExit('Nothing to film')
    frames = sum(map(cost, takes))
    print(f'{len(takes)} takes in {len(segments(takes))} sessions of the hook, {frames} frames', flush=True)
    if args.dry_run:
        for one in takes:
            print(f"  {one['id']:02d} {one['move']} at the {one['spot']} {[round(v) for v in one['parts'][0]['start']]}, {cost(one)} frames")
        return 0
    good = run(takes, args)
    return 0 if finish(args.trial) and good else 1


# Everything below runs inside the game --------------------------------------------------------------------------------------

class Player:
    """The resident who acts and the camera that watches."""

    def __init__(self, world, points):
        self.world, self.points = world, points
        self.pilot = ue.GameplayStatics.get_player_controller(world, 0)
        self.eye = self.pilot.get_view_target()
        self.people = {}
        for actor in ue.GameplayStatics.get_all_actors_of_class(world, ue.Actor):
            for part in actor.get_components_by_class(ue.SkeletalMeshComponent):
                mesh = part.get_skeletal_mesh_asset()
                if mesh and mesh.get_name().startswith('SK_SJ2_'):
                    self.people[mesh.get_name()] = actor, part

    def fly(self, on):
        """The controller moves the camera in every frame, back to its own pose."""
        for actor in (self.pilot, self.eye):
            actor.set_actor_tick_enabled(on)

    def look(self, pose):
        self.pose = pose
        x, y, z, yaw, pitch = pose
        self.eye.set_actor_location_and_rotation(ue.Vector(x, y, z), ue.Rotator(pitch=pitch, yaw=yaw, roll=0.), False, True)

    def put(self, one, at, yaw):
        actor, _ = self.people[one['mesh']]
        actor.set_actor_location_and_rotation(ue.Vector(*at), ue.Rotator(pitch=0., yaw=yaw, roll=0.), False, True)

    def tidy(self, one):
        """What somebody left on the ground must not lie about in the next take."""
        for piece in self.people[one['mesh']][0].get_components_by_class(ue.StaticMeshComponent):
            piece.set_visibility(False)

    def run(self, command):
        ue.SystemLibrary.execute_console_command(self.world, command)

    def shoot(self, path):
        self.run(f'Shot filename="{Path(path).as_posix()}" -nosuffix')

    def floor(self, actor, at):
        """Height of what is drawn below a place, or nothing."""
        up = ue.Vector(0., 0., PROBE_CM)
        hit = ue.SystemLibrary.line_trace_single(self.world, at + up, at - up, ue.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [actor],
                                                 ue.DrawDebugTrace.NONE, True)
        return round(hit.to_tuple()[4].z, 4) if hit else None

    def where(self, one, frame):
        """The joints of the pose that was just drawn, in the world, and the floor under each point of the soles."""
        actor, part = self.people[one['mesh']]
        world = ue.RelativeTransformSpace.RTS_WORLD
        ground = {name: self.floor(actor, part.get_socket_transform(joint, world).transform_location(ue.Vector(*at)))
                  for name, (joint, at) in self.points[str(one['id'])].items()}
        joints = {}
        for name in JOINTS:
            t = part.get_socket_transform(name, world)
            joints[name] = [round(v, 5) for v in (*t.translation.to_tuple(), t.rotation.x, t.rotation.y, t.rotation.z, t.rotation.w)]
        at = actor.get_actor_location()
        eye = self.pilot.player_camera_manager.get_camera_location().to_tuple()
        return dict(frame=frame, ground=ground, seen=part.was_recently_rendered(.5), eyeOffCm=round(math.dist(eye, self.pose[:3]), 3), at=[round(v, 4) for v in at.to_tuple()], yaw=round(actor.get_actor_rotation().yaw, 4), joints=joints)


def hold(player, one, clip, frame):
    """The sequence at one frame of the take, on the resident's own mesh."""
    _, part = player.people[one['mesh']]
    now = frame % one['frames'] if one['loop'] else min(frame, one['frames'])
    part.set_position(now / FPS, False)
    # What the game tells the surfaces in a move, see MurimResidentMaterial.h
    if 'helped' in one:
        first, last = one['aside'] if isinstance(one['aside'], list) else (0., 1.) if one['aside'] else (2., 2.)
        part.set_custom_primitive_data_float(3, float(one['id'] * (first <= now / one['frames'] <= last)))
        part.set_custom_primitive_data_float(10, float(one['helped']))


def follow(player, one, view):
    """Keep the camera beside somebody who walks."""
    actor, _ = player.people[one['mesh']]
    gone = [a - b for a, b in zip(actor.get_actor_location().to_tuple(), view['start'])]
    player.look([*(a + b for a, b in zip(view['camera'], gone)), *view['camera'][3:]])


def drive(player, one, view, clip, frame):
    """What this tool or the game does in one frame."""
    if clip:
        hold(player, one, clip, frame)
        if one['speed']:
            dx, dy = ahead(view['yaw'], one['speed'] * frame)
            x, y, z = view['start']
            player.put(one, (x + dx, y + dy, z), view['yaw'])
    for when, order in view.get('orders', ()):
        if when == frame:
            ue.log(f'[FILM] order {order}')
            player.run(order.lstrip('?'))
    if view['follow']:
        follow(player, one, view)


def act(player, one, index, raw):
    """Film all sides of one take. Yields once per frame of the game: what is set before a yield is what gets drawn."""
    actor, part = player.people[one['mesh']]
    home, clip, found = [actor.get_actor_location().to_tuple(), actor.get_actor_rotation().yaw], None, []
    if not one['live']:
        clip = ue.load_asset(one['asset'])
        part.set_bounds_scale(max(1., one['bounds']))
        part.play_animation(clip, False)
        part.set_play_rate(0.)
    for n, view in enumerate(one['parts']):
        player.put(one, view['start'], view['yaw'])
        player.look(view['camera'])
        if clip:
            hold(player, one, clip, 0)
        for _ in range(SETTLE if n else FIRST_SETTLE):
            yield
        rows = []
        for frame in range(view['length'] + 1):
            drive(player, one, view, clip, frame)
            if frame in view['shots']:
                player.shoot(raw / f'{index:03d}-{n}-{frame:04d}.png')
            yield
            rows.append(player.where(one, frame))
            if one['live']:
                ue.log(f'[FILM] feet {index} {n} {frame}')
                player.run(f"murim.Residents.Feet {one['id']}")
        for order in view.get('last', ()):
            player.run(order)
        found.append(rows)
    player.put(one, *home)
    if one['live']:
        player.tidy(one)
    (raw / f'{index:03d}.json').write_text(json.dumps(dict(parts=found)), encoding='utf8')


def the_city():
    return ue.find_object(None, f"{MAP}.{MAP.rsplit('/', 1)[1]}")


def play(job):
    index, raw = 0, Path(job['raw'])
    for signal_file, takes in zip(job['signals'], job['segments']):
        while not Path(signal_file).is_file():
            for _ in range(10):
                yield
        player = Player(the_city(), job['points'])
        ue.log(f'[FILM] {len(takes)} takes, {len(player.people)} residents in the city')
        player.fly(False)
        for one in takes:
            yield from act(player, one, index, raw)
            ue.log(f"[FILM] {one['id']:02d} {one['move']}")
            index += 1
        player.fly(True)
    ue.log('[FILM] done')


def inside():
    job = json.loads(Path(os.environ['FILM_JOB']).read_text(encoding='utf8'))
    frames = play(job)

    def tick(_):
        if frames.gi_running:                     # a loading asset can pump the loop again
            return
        try:
            next(frames)
            return
        except StopIteration:
            pass
        except Exception:
            ue.log_error('[FILM] failed\n' + traceback.format_exc())
            ue.SystemLibrary.execute_console_command(the_city(), 'quit')      # or the hook would wait for the rest in vain
        ue.unregister_slate_post_tick_callback(handle[0])

    handle = [ue.register_slate_post_tick_callback(tick)]


try:
    import unreal as ue
except ImportError:
    ue = None

if __name__ == '__main__':
    if ue:
        inside()
    else:
        raise SystemExit(main())
