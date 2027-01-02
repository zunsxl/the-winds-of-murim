"""Write the residents' everyday movements straight into Unreal sequences. No FBX and no Blender.

  python -B tools/ue_import/import_resident_moves.py                      import what changed, read it back, measure the bounds
  python -B tools/ue_import/import_resident_moves.py import --ids 1 15 --moves Sit Eat
  python -B tools/ue_import/import_resident_moves.py check                the clip files alone, no Unreal
  python -B tools/ue_import/import_resident_moves.py prove --clips Saved/ResidentMoves/sample

check    reads the clip files, stops at gaps, jumps and loops that do not close
import   writes the clips whose source changed, all people in one session (--batch for smaller ones)
verify   opens the saved clips in a new session and compares every joint at every key, as played after compression. A file
         that has passed is not read again until it changes (--all reads every one)
bounds   how far each move reaches, in Saved/ResidentMoves/bounds.json. Needs no Unreal
prove    compares a recomputed Walk with the delivered one. This is the test of the axes

The contract is tools/dcc/resident_moves/README.md. The delivered Idle and Walk are never written. The cloth joints
(tools/dcc/resident_moves/CLOTH.md) have no tracks there and rest, which leaves every point where it was delivered. --still lets them
rest in the other clips too, for trials. NumPy does the maths here and Unreal gets local joint transforms as plain floats. The hash of
those floats is stored in the asset, so a clip that did not change is recognised from its file and not touched.

The editor keeps 32 bytes for every key of every channel. On people with cloth joints, keys that a straight line gives back within
THIN are left out (UMurimAnimKeysLibrary), which makes the assets a third as large. verify still reads every joint at every frame.
"""
from __future__ import annotations

import argparse
import array
import hashlib
import json
import math
import os
import subprocess
import sys
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRATCH = ROOT / 'Saved/ResidentMoves'
CLIPS, HANDOVER, REPORT = SCRATCH / 'clips', SCRATCH / 'handover', SCRATCH / 'verify.json'
WHOLE = SCRATCH / 'whole.json'
RECORD = ROOT / 'Staging/Characters/Residents/game.json'
CONTENT, FOLDER = ROOT / 'Content/Characters/Residents', '/Game/Characters/Residents'
IDS = range(1, 25)
STEPS = ('check', 'import', 'verify', 'bounds', 'prove')
USUAL = ('check', 'import', 'verify', 'bounds')
FPS = 30
TAG, RECIPE = 'MoveStamp', 'moves-1'             # a new recipe writes every clip again
DELIVERED = ('Idle', 'Walk')
PLANTED = ('foot_l', 'foot_r', 'ball_l', 'ball_r', 'hand_l', 'hand_r')
LIMIT_MM = .3                                    # any joint at any key, also after compression. Turning clear of SNAP takes up to .25 at a fingertip
LIMIT_DEG = dict(raw=.05, compressed=.3)         # the engine's codec keeps .1 mm at 3 cm from a joint, which is .19 degrees
# Keys that a straight line gives back within cm and degrees are left out, see `fill`: for cloth joints, and for the body.
# Together they took all 816 clips from 1500 MB to under 500. A clip that misses LIMIT_MM with it goes into WHOLE and keeps its body.
THIN = dict(cloth=(.03, .2), body=(.001, .004))
CLOTH_MM = 1.                                    # what a cloth joint may be off with that, and in the compressed clip
CLOTH_DEG = .5                                   # the same for a cloth joint. Its points lie some 10 cm round it, where this is .9 mm
PROOF_MM, PROOF_DEG = .1, .05
BIND_CM = .01                                    # between the packed rig and Unreal's own bind pose
LOOP_MM, LOOP_DEG = .1, .05
REST_CM, REST_TURN = 2e-6, 2e-7                  # a joint that moves less than this gets one key, repeated
MARGIN_CM = 10.                                  # for what the game adds: other seat heights, steps, aimed hands, the head's turn
EXACT = FOLDER + '/ACL_Residents_Exact'          # full quaternions, for the clips that `lost_mm` picks
EXACT_MM, STEP = .15, 1.2e-7                     # one step of a float at 1
SNAP, CLEAR = 89.915, 89.88                      # degrees. Unreal keeps Euler angles and sets a pitch beyond the first to 90
USUAL_CODEC = '/ACLPlugin/ACLAnimBoneCompressionSettings'
FLOATS = 7                                       # x y z, then the quaternion x y z w
BAD = ('LogPython: Error:', 'Fatal error:', 'Traceback (most recent call last)', 'LogSavePackage: Error', 'LogAnimation: Error')


def asset_name(i, key, move):
    return f'A_SJ2_{i:02d}_{key}_{move}'


def asset_file(i, key, move):
    return CONTENT / key / f'{asset_name(i, key, move)}.uasset'


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + '\n', encoding='utf8', newline='\n')


# Maths --------------------------------------------------------------------------------------------------------------------

def matrices(q):
    """Rotation matrices of quaternions w x y z."""
    import numpy as np
    w, x, y, z = np.moveaxis(q / np.linalg.norm(q, axis=-1, keepdims=True), -1, 0)
    return np.stack((np.stack((1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)), -1),
                     np.stack((2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)), -1),
                     np.stack((2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)), -1)), -2)


def quaternions(r):
    """x y z w of rotation matrices (keys, joints, 3, 3). Neighbouring keys keep the same sign."""
    import numpy as np
    from scipy.spatial.transform import Rotation
    q = Rotation.from_matrix(r.reshape(-1, 3, 3)).as_quat().reshape(*r.shape[:-2], 4)
    q[0] *= np.where(q[0, :, 3:] < 0., -1., 1.)
    flips = np.where((q[1:] * q[:-1]).sum(-1, keepdims=True) < 0., -1., 1.)
    q[1:] *= np.cumprod(flips, axis=0)
    return q


def placed(t):
    """4x4 matrices of rows x y z qx qy qz qw."""
    import numpy as np
    out = np.zeros((*t.shape[:-1], 4, 4))
    out[..., :3, :3], out[..., :3, 3], out[..., 3, 3] = matrices(t[..., [6, 3, 4, 5]]), t[..., :3], 1.
    return out


def inverse(m):
    import numpy as np
    out = np.zeros_like(m)
    turned = np.swapaxes(m[..., :3, :3], -1, -2)
    out[..., :3, :3], out[..., :3, 3], out[..., 3, 3] = turned, -np.einsum('...ij,...j->...i', turned, m[..., :3, 3]), 1.
    return out


def motions(rig, turns, moves):
    """W of pose_rig.Rig.world() for all keys at once: (keys, joints, 4, 4) from the bind pose, in the armature's metres.

    The turns count as they are. A helper that follows a joint got its turn when the clip was made."""
    import numpy as np
    r = matrices(turns)
    m = np.zeros((*r.shape[:2], 4, 4))
    m[..., :3, :3], m[..., 3, 3] = r, 1.
    m[..., :3, 3] = rig.head + moves - np.einsum('kjab,jb->kja', r, rig.head)
    for i in rig.order:
        if rig.parent[i] >= 0:
            m[:, i] = m[:, rig.parent[i]] @ m[:, i]
    return m


def mirrored(w):
    """The same motion in Unreal's component space: centimetres, y turned round."""
    import numpy as np
    flip = np.array((1., -1., 1.))
    out = w.copy()
    out[..., :3, :3] *= flip[:, None] * flip
    out[..., :3, 3] *= 100. * flip
    return out


def unsnapped(world, parent):
    """Turn a joint by up to .3 degrees where the engine would snap its pitch to 90, which moves a foot by .7 mm.

    Only the joint's own skin follows. Its children are worked out from the same world as before and stay where they are."""
    import numpy as np
    out, up = world.copy(), np.array(parent)
    for joint in np.flatnonzero(up >= 0):
        own = inverse(out[:, up[joint]]) @ out[:, joint]
        for key in np.flatnonzero(abs(own[:, 2, 0]) > math.sin(math.radians(SNAP))):
            below = np.flatnonzero(up == joint)
            way = (inverse(out[key, joint]) @ out[key, below[0]])[:3, 3] if len(below) else np.zeros(3)
            way = way / max(np.linalg.norm(way), 1e-9)                  # about the limb, if that helps, so that its child needs no shift
            if np.linalg.norm(way[1:]) < .4:
                way = np.array((0., 1., 0.))
            size = math.radians(90. - CLEAR) / np.linalg.norm(way[1:])
            tries = [out[key, joint, :3, :3] @ spin(way, angle) for angle in (size, -size)]
            above = out[key, up[joint], :3, :3].T
            out[key, joint, :3, :3] = min(tries, key=lambda r: abs((above @ r)[2, 0]))
    return out


def spin(axis, angle):
    """Rotation about a unit axis, in radians."""
    import numpy as np
    x, y, z = axis * math.sin(angle / 2.)
    return matrices(np.array((math.cos(angle / 2.), x, y, z)))


def local(world, parent):
    """Component space to parent space as rows x y z qx qy qz qw."""
    import numpy as np
    up = np.array(parent)
    own = world.copy()
    has = up >= 0
    own[:, has] = inverse(world[:, up[has]]) @ world[:, has]
    return np.concatenate((own[..., :3, 3], quaternions(own[..., :3, :3])), -1)


def astray(have, want):
    """Distances in mm and angles in degrees between two sets of 4x4 transforms in cm."""
    import numpy as np
    away = 10. * np.linalg.norm(have[..., :3, 3] - want[..., :3, 3], axis=-1)
    apart = np.linalg.norm(have[..., :3, :3] - want[..., :3, :3], axis=(-1, -2))       # exact for small angles, unlike arccos
    return away, np.degrees(2. * np.arcsin(np.clip(apart / math.sqrt(8.), 0., 1.)))


def worst(values, names):
    """The largest entry of (keys, joints) with its joint and key."""
    import numpy as np
    k, j = np.unravel_index(int(values.argmax()), values.shape)
    return [round(float(values[k, j]), 4), names[j], int(k)]


# Sources ------------------------------------------------------------------------------------------------------------------

def keys_of(told, turns, moves):
    """Turns and moves with one row per key: a clip of n frames has n + 1 keys, and a loop ends on its first pose."""
    import numpy as np
    n = told['frames']
    if turns.shape != (*moves.shape[:2], 4) or moves.shape[2:] != (3,):
        raise ValueError(f'turns {turns.shape} and moves {moves.shape} do not belong together')
    if len(turns) == n and told['loop']:
        return np.concatenate((turns, turns[:1])), np.concatenate((moves, moves[:1]))
    if len(turns) != n + 1:
        raise ValueError(f'{len(turns)} poses for {n} frames')
    return turns, moves


def packed_person(i):
    folder = str(ROOT / 'tools/dcc/resident_moves')
    if folder not in sys.path:
        sys.path.insert(0, folder)
    from person import Person
    return Person(i)


def resting(person, turns, moves):
    """The same clip with the cloth joints at rest on the joints they hang on. Only for trials."""
    import numpy as np
    from scipy.spatial.transform import Rotation
    still = slice(person.bones, None)
    more = np.roll(Rotation.from_matrix(person.turns[still]).as_quat(), 1, axis=1)
    return (np.concatenate((turns[:, :person.bones], np.tile(more, (len(turns), 1, 1))), 1),
            np.concatenate((moves[:, :person.bones], np.tile(person.moves[still], (len(moves), 1, 1))), 1))


def read_clips(folder, person, chosen=(), still=False):
    """{move: (facts, motions from the bind pose)} of one person, and what is wrong with the files."""
    import numpy as np
    home = folder / f'{person.i:02d}'
    told = json.loads((home / 'moves.json').read_text(encoding='utf8'))
    out, faults = {}, []
    if (told['id'], told['key']) != (person.i, person.key):
        faults.append(f'{home.name}/moves.json belongs to {told["id"]} {told["key"]}')
    if unknown := set(chosen) - set(told['moves']):
        faults.append(f'{person.i:02d} has no {", ".join(sorted(unknown))}')
    for move, facts in told['moves'].items():
        if chosen and move not in chosen:
            continue
        try:
            with np.load(home / f'{move}.npz') as data:
                turns, moves = keys_of(facts, data['turns'].astype('d'), data['moves'].astype('d'))
                if still:
                    turns, moves = resting(person, turns, moves)
                elif 'joints' in data and [str(n) for n in data['joints']] != list(person.rig.names):
                    raise ValueError('it moves other joints than the rig has. Solve the cloth again')
            if turns.shape[1] != len(person.rig.names):
                raise ValueError(f'{turns.shape[1]} joints instead of {len(person.rig.names)}')
            if not (np.isfinite(turns).all() and np.isfinite(moves).all() and abs(np.linalg.norm(turns, axis=-1) - 1.).max() < 1e-3):
                raise ValueError('a turn or move is not a valid number')
            w = motions(person.rig, turns, moves)
            if facts['loop']:
                head = np.concatenate((person.rig.head, np.ones((len(person.rig.head), 1))), 1)
                ends = w[[0, -1]].copy()
                ends[..., :3, 3] = 100. * np.einsum('kjab,jb->kja', w[[0, -1]], head)[..., :3]
                away, turned = astray(ends[1:], ends[:1])
                if away.max() > LOOP_MM or turned.max() > LOOP_DEG:
                    raise ValueError(f'the loop does not close, {worst(away, person.rig.names)} mm, {worst(turned, person.rig.names)} degrees')
            out[move] = facts, w
        except (OSError, KeyError, ValueError) as fault:
            faults.append(f'{asset_name(person.i, person.key, move)}: {fault}')
    return out, faults


# Handing over ---------------------------------------------------------------------------------------------------------------

def bind_file(i):
    return SCRATCH / 'bind' / f'{i:02d}.json'


def skeleton_file(row):
    return ROOT / 'Content' / (row['skeleton'].removeprefix('/Game/') + '.uasset')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def roster():
    return {row['id']: row for row in json.loads(RECORD.read_text(encoding='utf8'))['residents']}


def read_binds(people, rows):
    """Let Unreal write down the bind pose of each skeleton. Kept until a skeleton changes."""
    def known(i):
        path = bind_file(i)
        return path.is_file() and json.loads(path.read_text(encoding='utf8')).get('sha256') == digest(skeleton_file(rows[i]))

    lacking = [i for i in people if not known(i)]
    if not lacking:
        return True
    if not launch('bind', [dict(id=i, skeleton=rows[i]['skeleton'], to=str(bind_file(i))) for i in lacking]):
        return False
    for i in lacking:
        write(bind_file(i), {**json.loads(bind_file(i).read_text(encoding='utf8')), 'sha256': digest(skeleton_file(rows[i]))})
    return True


def bind_pose(person):
    """Unreal's bind pose in component space, in the order of the packed rig."""
    import numpy as np
    told = json.loads(bind_file(person.i).read_text(encoding='utf8'))['joints']
    names = person.rig.names
    if set(told) != set(names):
        raise RuntimeError(f'{person.key} has other joints in Unreal: {sorted(set(told) ^ set(names))}')
    rows = np.array([told[n] for n in names])
    if abs(rows[:, FLOATS:] - 1.).max() > 1e-5:
        raise RuntimeError(f'{person.key} has scaled joints')
    out = placed(rows[:, :FLOATS])
    off = np.linalg.norm(out[:, :3, 3] - 100. * person.rig.head * (1., -1., 1.), axis=1).max()
    if off > BIND_CM:
        raise RuntimeError(f'{person.key}: the packed rig and the skeleton in Unreal are {off:.3f} cm apart')
    return out


def transfer(person, bind, w):
    """Local transforms for Unreal as float32 (joints, keys, 7). A joint at rest repeats its first key exactly."""
    import numpy as np
    out = local(unsnapped(mirrored(w) @ bind, person.rig.parent), person.rig.parent)
    for part, room in ((slice(0, 3), REST_CM), (slice(3, 7), REST_TURN)):
        still = np.ptp(out[..., part], axis=0).max(-1) < room
        out[:, still, part] = out[:1, still, part]
    return out.astype('<f4').transpose(1, 0, 2)


def lost_mm(rows, parent):
    """How far any joint can move when w is worked out from x, y and z in single precision, as the engine's codec does it.

    A thigh hangs almost exactly half a turn from the pelvis, so its w is near 0 and that root loses .03 degrees. At the end
    of the leg this is up to .4 mm, whatever error the codec is allowed. One float step either way bounds it."""
    import numpy as np
    rows, most = rows.astype('d'), 0.
    turn = rows[..., 3:] * np.where(rows[..., 6:] < 0., -1., 1.)
    there = played(rows, parent)
    for step in (-STEP, STEP):
        again = rows.copy()
        again[..., 3:6], again[..., 6] = turn[..., :3], np.sqrt(np.maximum(1. - (turn[..., :3] ** 2).sum(-1) + step, 0.))
        most = max(most, float(astray(played(again, parent), there)[0].max()))
    return most


def thinning(names, kept):
    """[tolerance of cloth joints, of the others]. kept: the body keeps all keys. So do people without cloth joints."""
    return [THIN['cloth'], (0., 0.) if kept else THIN['body']] if any(n.startswith('cloth_') for n in names) else []


def whole():
    """The clips whose body keeps all keys."""
    return set(json.loads(WHOLE.read_text(encoding='utf8'))) if WHOLE.is_file() else set()


def spare(jobs):
    """Give the body of the clips that missed the limits all its keys. False when there are none, or none that this could help."""
    bad = {row['clip'] for row in json.loads(REPORT.read_text(encoding='utf8'))['clips'] if not row['ok']} & {j['name'] for j in jobs if j['thin']}
    if not (more := bad - whole()):
        return False
    print(f'[MOVES] {len(more)} clips again with all keys of the body: {sorted(more)[:12]}', flush=True)
    write(WHOLE, sorted(whole() | more))
    return True


def stamp(names, rows, exact=False, thin=None):
    """The hash of what Unreal gets, so an equal clip from another run of the generator counts as unchanged."""
    head = json.dumps([RECIPE, FPS, list(names), list(rows.shape), *(thinning(names, False) if thin is None else thin), *(['exact'] if exact else [])]).encode()
    return hashlib.sha256(head + rows.tobytes()).hexdigest()


def is_current(path, mark):
    """Whether the saved asset carries this stamp. Unreal keeps metadata as plain text in an uncooked package."""
    return path.is_file() and mark.encode() in path.read_bytes()


def played(rows, parent):
    """Component space of local rows (joints, keys, 7), as Unreal chains them."""
    m = placed(rows.astype('d')).copy()
    for i in sorted(range(len(parent)), key=lambda k: depth(parent, k)):
        if parent[i] >= 0:
            m[i] = m[parent[i]] @ m[i]
    return m.swapaxes(0, 1)


def depth(parent, i):
    n = 0
    while parent[i] >= 0:
        i, n = parent[i], n + 1
    return n


def hand_over(i, folder, chosen, rows, still=False):
    """Write what Unreal needs for one person. Returns its job rows and faults."""
    person = packed_person(i)
    clips, faults = read_clips(folder, person, chosen, still)
    names = person.rig.names
    bind, jobs, kept = bind_pose(person), [], whole()
    for move, (facts, w) in clips.items():
        if move in DELIVERED:
            continue
        data = transfer(person, bind, w)
        path = HANDOVER / f'{i:02d}' / f'{move}.bin'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data.tobytes())
        exact = lost_mm(data, person.rig.parent) > EXACT_MM
        name = asset_name(i, person.key, move)
        thin = thinning(names, name in kept)
        jobs.append(dict(id=i, key=person.key, move=move, name=name, folder=f'{FOLDER}/{person.key}',
                         skeleton=rows[i]['skeleton'], joints=names, parent=person.rig.parent, keys=data.shape[1],
                         data=str(path), read=str(SCRATCH / 'read' / name), exact=exact,
                         thin=thin, stamp=stamp(names, data, exact, thin)))
    return jobs, faults


def gather(people, folder, chosen, rows, still=False):
    """The jobs of all people, or an error that lists every bad file."""
    with ThreadPoolExecutor(4) as pool:
        found = list(pool.map(lambda i: hand_over(i, folder, chosen, rows, still), people))
    if faults := [text for _, bad in found for text in bad]:
        raise SystemExit('\n'.join(faults))
    return [job for jobs, _ in found for job in jobs]


# Steps outside Unreal -------------------------------------------------------------------------------------------------------

def launch(step, jobs):
    """One Unreal session. True when it finished without an error in its log."""
    for folder in (ROOT, ROOT / 'tools/ue_import'):
        if str(folder) not in sys.path:
            sys.path.insert(0, str(folder))
    from tools.shuangjin.engine.run import strip_editor_litter
    logs = SCRATCH / 'logs'
    logs.mkdir(parents=True, exist_ok=True)
    task, log = SCRATCH / f'job_{step}.json', logs / f'{step}.log'
    write(task, dict(step=step, jobs=jobs))
    command = [sys.executable, '-B', str(ROOT / 'tools/shuangjin/common/dcc.py'), 'ue', '/Engine/Maps/Templates/Template_Default',
               f'-ExecutePythonScript={Path(__file__).resolve().as_posix()}', '-unattended', '-nop4', '-nosplash', '-nosound',
               '-nullrhi', '-stdout', '-FullStdOutLogOutput']
    lines, start = [], time.monotonic()
    with log.open('w', encoding='utf8', errors='replace') as out, subprocess.Popen(
            command, cwd=ROOT, env={**os.environ, 'MOVES_JOB': str(task), 'PYTHONDONTWRITEBYTECODE': '1'}, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf8', errors='replace') as run:
        for line in run.stdout:
            out.write(line)
            lines.append(line)
            if '[MOVES]' in line or line.startswith('[dcc]'):
                print(line.rstrip()[:300], flush=True)
        run.wait()
    strip_editor_litter()
    faults = session_faults(lines)
    print('\n'.join(faults[:12] + [f'[MOVES] {"FAILED" if faults else "OK"} {step}, {time.monotonic() - start:.0f} s, '
                                   f'{log.relative_to(ROOT).as_posix()}']), flush=True)
    return not faults


def session_faults(lines):
    bad = [line.rstrip()[-400:] for line in lines if any(mark in line for mark in BAD)]
    return bad if any('[MOVES] COMPLETE' in line for line in lines) else [*bad, 'The session did not finish']


def bring_in(jobs, size):
    """Import what changed. False when a session failed."""
    late = [job for job in jobs if not is_current(asset_file(job['id'], job['key'], job['move']), job['stamp'])]
    print(f'[MOVES] {len(late)} of {len(jobs)} clips changed', flush=True)
    people = sorted({job['id'] for job in late})
    groups = [set(people[k:k + size]) for k in range(0, len(people), size)]
    return all(launch('import', [job for job in late if job['id'] in group]) for group in groups)


def compare(job):
    """One saved clip against its source: every joint at every key, in component space."""
    import numpy as np
    names = job['joints']
    shape = len(names), job['keys'], FLOATS
    want = played(np.fromfile(job['data'], '<f4').reshape(shape), job['parent'])
    path = asset_file(job['id'], job['key'], job['move'])
    row = dict(clip=job['name'], keys=job['keys'], bytes=path.stat().st_size, sha256=digest(path), exact=job.get('exact', False))
    planted, soft = [names.index(n) for n in PLANTED], np.char.startswith(names, 'cloth_')
    for kind in ('raw', 'compressed'):
        have = placed(np.fromfile(f'{job["read"]}.{kind}', '<f4').reshape(shape[1], shape[0], FLOATS).astype('d'))
        away, turned = astray(have, want)
        row[kind] = dict(mm=worst(away * ~soft, names), deg=worst(turned * ~soft, names),
                         clothMm=worst(away * soft, names), clothDeg=worst(turned * soft, names),
                         plantedMm=worst(away[:, planted], PLANTED), plantedDeg=worst(turned[:, planted], PLANTED))
    limits = [dict(mm=LIMIT_MM, deg=most, clothMm=CLOTH_MM, clothDeg=CLOTH_DEG) for most in LIMIT_DEG.values()]
    row['ok'] = all(row[kind][what][0] <= most for kind, limit in zip(LIMIT_DEG, limits) for what, most in limit.items())
    return row


def passed(jobs):
    """{clip: row} of the last report for files that have not changed since."""
    if not REPORT.is_file():
        return {}
    rows = {row['clip']: row for row in json.loads(REPORT.read_text(encoding='utf8'))['clips']}
    return {job['name']: rows[job['name']] for job in jobs if rows.get(job['name'], {}).get('ok')
            and rows[job['name']].get('sha256') == digest(asset_file(job['id'], job['key'], job['move']))}


def read_back(jobs, again=False):
    """The saved clips, opened in a session of their own."""
    if old := [job['name'] for job in jobs if not is_current(asset_file(job['id'], job['key'], job['move']), job['stamp'])]:
        print(f'[MOVES] not imported from these sources: {", ".join(old[:20])}')
        return False
    known = {} if again else passed(jobs)
    late = [job for job in jobs if job['name'] not in known]
    (SCRATCH / 'read').mkdir(parents=True, exist_ok=True)
    if late and not launch('verify', late):
        return False
    with ThreadPoolExecutor(4) as pool:
        rows = [*known.values(), *pool.map(compare, late)]
    for job in late:
        for kind in ('raw', 'compressed'):
            Path(f'{job["read"]}.{kind}').unlink()
    return report(sorted(rows, key=lambda row: row['clip']), len(late))


def report(rows, fresh):
    """Write and print the worst of all clips. True when none is beyond the limits."""
    kinds = [(kind, what) for kind in ('raw', 'compressed') for what in ('mm', 'clothMm', 'deg', 'clothDeg', 'plantedMm', 'plantedDeg')]
    summary = {f'{kind} {what}': max((row[kind][what] + [row['clip']] for row in rows), key=lambda v: v[0]) for kind, what in kinds}
    bad, size = [row['clip'] for row in rows if not row['ok']], sum(row['bytes'] for row in rows) / 1e6
    write(REPORT, dict(limitMm=LIMIT_MM, limitDeg=LIMIT_DEG, megabytes=round(size, 2), exact=[r['clip'] for r in rows if r['exact']],
                       worst=summary, faults=bad, clips=rows))
    for name, value in summary.items():
        print(f'[MOVES] {name}: {value}')
    print(f'[MOVES] {len(rows)} clips, {fresh} read now, {size:.1f} MB, {len(bad)} beyond the limits {bad[:12]}', flush=True)
    return not bad


def corners(person):
    """[(joint, its outermost points)]. A skinned point lies between the places its joints would carry it to, so the box of
    these points holds the whole person."""
    import numpy as np
    from scipy.spatial import ConvexHull, QhullError
    points = [[] for _ in person.rig.names]
    for part in person.parts.values():
        for column in range(part.ids.shape[1]):
            use = part.w[:, column] > 0.
            order = np.argsort(part.ids[use, column], kind='stable')
            joint, at = part.ids[use, column][order], part.v[use][order]
            for piece in np.split(np.arange(len(joint)), np.flatnonzero(np.diff(joint)) + 1):
                if len(piece):
                    points[joint[piece[0]]].append(at[piece])
    out = []
    for joint, found in enumerate(points):
        if found:
            cloud = np.concatenate(found)
            try:
                cloud = cloud[ConvexHull(cloud).vertices]
            except (QhullError, ValueError):                    # too few points, or all in one plane
                pass
            out.append((joint, cloud))
    return out


def span(hulls, w):
    """Lowest and highest corner over all keys, in Unreal's component space."""
    import numpy as np
    low, high = np.full(3, np.inf), np.full(3, -np.inf)
    for joint, cloud in hulls:
        at = np.einsum('kab,nb->kna', w[:, joint, :3, :3], cloud) + w[:, joint, None, :3, 3]
        at = at * (100., -100., 100.)
        low, high = np.minimum(low, at.min((0, 1))), np.maximum(high, at.max((0, 1)))
    return low, high


def scale_for(row, low, high):
    """How much larger than the mesh's own box the component must be. Unreal scales the box about its middle."""
    import numpy as np
    centre, half = np.array(row['centreCm']), np.array(row['boundsCm']) / 2.
    more, less = (np.array(row['widenedCm'][side]) for side in ('positive', 'negative'))
    centre, half = centre + (more - less) / 2., half + (more + less) / 2.
    return max(1., float((np.maximum(high - centre, centre - low) / half).max()))


def measure(i, folder, chosen, row, still=False):
    person = packed_person(i)
    clips, faults = read_clips(folder, person, chosen, still)
    if faults:
        raise SystemExit('\n'.join(faults))
    hulls, out = corners(person), {}
    for move, (_, w) in clips.items():
        low, high = span(hulls, w)
        low, high = low - MARGIN_CM, high + MARGIN_CM
        out[move] = dict(minCm=[round(float(v), 1) for v in low], maxCm=[round(float(v), 1) for v in high],
                         scale=round(scale_for(row, low, high) + .005, 2))
    return dict(id=i, key=person.key, scale=max(m['scale'] for m in out.values()), moves=out)


def reach(people, folder, chosen, rows, still=False):
    """bounds.json: the box of each move in mesh component space, and the BoundsScale that covers it on the delivered mesh."""
    with ThreadPoolExecutor(4) as pool:
        found = list(pool.map(lambda i: measure(i, folder, chosen, rows[i], still), people))
    path = SCRATCH / 'bounds.json'
    old = json.loads(path.read_text(encoding='utf8'))['residents'] if path.is_file() else []
    kept = {r['id']: r for r in old}
    for row in found:
        if chosen and row['id'] in kept:
            moves = {**kept[row['id']]['moves'], **row['moves']}
            row = {**row, 'moves': moves, 'scale': max(m['scale'] for m in moves.values())}
        kept[row['id']] = row
    write(path, dict(space='mesh component space, cm, the person faces +Y, their left is +X', marginCm=MARGIN_CM,
                     scale='for USceneComponent::BoundsScale on the delivered mesh', residents=[kept[k] for k in sorted(kept)]))
    print(f'[MOVES] bounds of {len(found)} people, scale up to {max(r["scale"] for r in found)}', flush=True)
    return True


def prove(people, folder, rows):
    """The recomputed Walk against the asset that came through FBX: raw keys, and what the player sees."""
    import numpy as np
    jobs = []
    for i in people:
        person = packed_person(i)
        clips, faults = read_clips(folder, person, ('Walk',))
        if faults:
            raise SystemExit('\n'.join(faults))
        data = transfer(person, bind_pose(person), clips['Walk'][1])
        path = HANDOVER / f'{i:02d}' / 'Walk.proof'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data.tobytes())
        jobs.append(dict(id=i, key=person.key, move='Walk', name=asset_name(i, person.key, 'Walk'), folder=f'{FOLDER}/{person.key}',
                         joints=person.rig.names, parent=person.rig.parent, keys=data.shape[1], data=str(path), mesh=rows[i]['mesh'],
                         read=str(SCRATCH / 'read' / asset_name(i, person.key, 'Walk'))))
    (SCRATCH / 'read').mkdir(parents=True, exist_ok=True)
    if not launch('verify', jobs):
        return False
    found, good = [], True
    for job in jobs:
        row = compare(job)
        rest = json.loads(Path(job['read'] + '.rest').read_text(encoding='utf8'))
        away, turned = astray(placed(np.array([rest[n] for n in job['joints']])), bind_pose(packed_person(job['id'])))
        row['meshRestsLikeSkeleton'] = [round(float(away.max()), 4), round(float(turned.max()), 4)]
        row['ok'] = max(row['raw']['mm'][0], row['meshRestsLikeSkeleton'][0]) <= PROOF_MM and \
            max(row['raw']['deg'][0], row['meshRestsLikeSkeleton'][1]) <= PROOF_DEG
        good &= row['ok']
        found.append(row)
        print(f"[MOVES] {row['clip']} raw {row['raw']['mm']} mm {row['raw']['deg']} deg, compressed {row['compressed']['mm']} mm, "
              f"mesh rest {row['meshRestsLikeSkeleton']} {'' if row['ok'] else 'FAULT'}", flush=True)
    write(SCRATCH / 'proof.json', dict(limitMm=PROOF_MM, limitDeg=PROOF_DEG, clips=found))
    return good


def options(arguments):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('steps', nargs='*', help=', '.join(STEPS))
    ap.add_argument('--ids', type=int, nargs='+', help='people, all that have clips without it')
    ap.add_argument('--moves', nargs='+', default=[], help='only these moves')
    ap.add_argument('--clips', type=Path, default=CLIPS, help='folder with NN/moves.json')
    ap.add_argument('--all', action='store_true', help='verify also reads clips that have passed before')
    ap.add_argument('--still', action='store_true', help='cloth joints rest, for trials')
    ap.add_argument('--batch', type=int, default=len(IDS), help='people per Unreal session of an import')
    args = ap.parse_args(arguments)
    if unknown := [s for s in args.steps if s not in STEPS]:
        ap.error(f'Unknown step {unknown}. Choose from {", ".join(STEPS)}')
    args.clips = args.clips.resolve()
    args.ids = args.ids or [i for i in IDS if (args.clips / f'{i:02d}' / 'moves.json').is_file()]
    if unknown := [i for i in args.ids if i not in IDS]:
        ap.error(f'{unknown} are not among the 24 residents')
    if not args.ids:
        ap.error(f'No clips in {args.clips}')
    args.steps = args.steps or list(USUAL)
    return args


def main(arguments=None):
    args = options(arguments)
    people, rows = list(dict.fromkeys(args.ids)), roster()
    if 'check' in args.steps:
        with ThreadPoolExecutor(4) as pool:
            found = list(pool.map(lambda i: read_clips(args.clips, packed_person(i), args.moves, args.still), people))
        if faults := [text for _, bad in found for text in bad]:
            raise SystemExit('\n'.join(faults))
        print(f'[MOVES] {sum(len(clips) for clips, _ in found)} clip files of {len(people)} people are sound', flush=True)
    if {'import', 'verify', 'prove'} & set(args.steps) and not read_binds(people, rows):
        return 1
    if {'import', 'verify'} & set(args.steps):
        jobs = gather(people, args.clips, args.moves, rows, args.still)
        if 'import' in args.steps and not bring_in(jobs, args.batch):
            return 1
        if 'verify' in args.steps and not read_back(jobs, args.all):
            if 'import' not in args.steps or not spare(jobs):
                return 1
            jobs = gather(people, args.clips, args.moves, rows, args.still)
            if not bring_in(jobs, args.batch) or not read_back(jobs):
                return 1
    if 'bounds' in args.steps:
        reach(people, args.clips, args.moves, rows, args.still)
    if 'prove' in args.steps and not prove(people, args.clips, rows):
        return 1
    return 0


# Everything below runs inside Unreal ------------------------------------------------------------------------------------------

def say(text):
    ue.log('[MOVES] ' + text)


def numbers(t):
    return *t.translation.to_tuple(), *t.rotation.to_tuple()          # x y z w. Every attribute of a struct costs a copy


def step_bind(jobs):
    pose = ue.AnimPoseExtensions
    for job in jobs:
        rest = ue.load_asset(job['skeleton']).get_reference_pose()
        joints = {}
        for name in pose.get_bone_names(rest):
            t = pose.get_bone_pose(rest, name, ue.AnimPoseSpaces.WORLD)
            joints[str(name)] = [*numbers(t), *t.scale3d.to_tuple()]
        write(Path(job['to']), dict(id=job['id'], joints=joints))
    say(f'{len(jobs)} bind poses read')


def fresh_clip(job):
    """The clip to fill. One that exists keeps its place, so that nothing which refers to it breaks."""
    path = f"{job['folder']}/{job['name']}"
    if ue.EditorAssetLibrary.does_asset_exist(path):
        return ue.load_asset(path)
    factory = ue.AnimSequenceFactory()
    factory.set_editor_property('target_skeleton', ue.load_asset(job['skeleton']))
    return ue.AssetToolsHelpers.get_asset_tools().create_asset(job['name'], job['folder'], ue.AnimSequence, factory)


def fill(clip, job):
    """Replace every key of a clip."""
    data = array.array('f')
    data.frombytes(Path(job['data']).read_bytes())
    keys, one = job['keys'], ue.Vector(1., 1., 1.)
    if len(data) != len(job['joints']) * keys * FLOATS:
        raise RuntimeError(f"{job['name']} got a file of the wrong size")
    control = clip.controller
    control.open_bracket('Resident move', False)
    control.remove_all_bone_tracks(False)
    control.set_frame_rate(ue.FrameRate(FPS, 1), False)
    control.set_number_of_frames(ue.FrameNumber(keys - 1), False)
    for n, joint in enumerate(job['joints']):
        rows = [data[k:k + FLOATS] for k in range(n * keys * FLOATS, (n + 1) * keys * FLOATS, FLOATS)]
        still, turned = all(r[:3] == rows[0][:3] for r in rows), any(r[3:] != rows[0][3:] for r in rows)
        places = [ue.Vector(*rows[0][:3])] * keys if still else [ue.Vector(*r[:3]) for r in rows]
        turns = [ue.Quat(*r[3:]) for r in rows] if turned else [ue.Quat(*rows[0][3:])] * keys
        if not control.add_bone_curve(joint, False) or not control.set_bone_track_keys(joint, places, turns, [one] * keys, False):
            raise RuntimeError(f"{job['name']} takes no keys for {joint}")
    # The editor keeps 32 bytes for each key and channel. Ninety cloth joints made a clip of four seconds 2.6 MB large.
    if thin := job['thin']:
        if ue.MurimAnimKeysLibrary.thin_bone_keys(clip, 'cloth_', *(ue.Vector2D(*t) for t in thin)) < 0:
            raise RuntimeError(f"{job['name']} keeps its keys in a form that cannot be thinned")
    control.close_bracket(False)


def codec(exact):
    """The project's own settings, or full quaternions. Made once."""
    if not exact:
        return ue.load_asset(USUAL_CODEC)
    if not ue.EditorAssetLibrary.does_asset_exist(EXACT):
        made = ue.EditorAssetLibrary.duplicate_asset(USUAL_CODEC, EXACT)
        made.set_editor_property('codecs', [ue.new_object(ue.load_class(None, '/Script/ACLPlugin.AnimBoneCompressionCodec_ACLSafe'), made)])
        if not ue.EditorAssetLibrary.save_loaded_asset(made, only_if_is_dirty=False):
            raise RuntimeError(f'Cannot save {EXACT}')
    return ue.load_asset(EXACT)


def step_import(jobs):
    for n, job in enumerate(jobs, 1):
        start = time.monotonic()
        clip = fresh_clip(job)
        fill(clip, job)
        clip.set_editor_properties(dict(enable_root_motion=False, bone_compression_settings=codec(job['exact'])))
        ue.EditorAssetLibrary.set_metadata_tag(clip, TAG, job['stamp'])
        if not ue.EditorAssetLibrary.save_loaded_asset(clip, only_if_is_dirty=False):
            raise RuntimeError(f"Cannot save {job['name']}")
        say(f"{n}/{len(jobs)} {job['name']} {job['keys']} keys, {time.monotonic() - start:.2f} s")
        if n % 50 == 0:
            ue.SystemLibrary.collect_garbage()


def rest_of(path):
    """The bind pose of the mesh itself, from a component that plays nothing."""
    world = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    actor = world.spawn_actor_from_class(ue.SkeletalMeshActor, ue.Vector(), ue.Rotator(), transient=True)
    part = actor.skeletal_mesh_component
    part.set_skeletal_mesh_asset(ue.load_asset(path))
    out = {str(n): numbers(part.get_socket_transform(n, ue.RelativeTransformSpace.RTS_COMPONENT))
           for n in (part.get_bone_name(k) for k in range(part.get_num_bones()))}
    world.destroy_actor(actor)
    return out


def step_verify(jobs):
    pose, kinds = ue.AnimPoseExtensions, dict(raw=ue.AnimDataEvalType.RAW, compressed=ue.AnimDataEvalType.COMPRESSED)
    read, space = pose.get_bone_pose, ue.AnimPoseSpaces.WORLD
    start = time.monotonic()
    for n, job in enumerate(jobs, 1):
        clip = ue.load_asset(f"{job['folder']}/{job['name']}")
        if not isinstance(clip, ue.AnimSequence):
            raise RuntimeError(f"{job['name']} is missing")
        found = (ue.AnimationLibrary.get_num_keys(clip), round(clip.get_play_length() * FPS, 2), clip.get_editor_property('enable_root_motion'))
        if found != (job['keys'], job['keys'] - 1., False):
            raise RuntimeError(f"{job['name']} has other keys, length or root motion: {found}")
        for name, kind in kinds.items():
            how = ue.AnimPoseEvaluationOptions()
            how.set_editor_property('evaluation_type', kind)
            data, joints = array.array('f'), [ue.Name(joint) for joint in job['joints']]
            for key in range(job['keys']):
                now = pose.get_anim_pose_at_frame(clip, key, how)
                for joint in joints:
                    data.extend(numbers(read(now, joint, space)))
            Path(f"{job['read']}.{name}").write_bytes(data.tobytes())
        if 'mesh' in job:
            write(Path(job['read'] + '.rest'), rest_of(job['mesh']))
        if n % 25 == 0 or n == len(jobs):
            say(f'{n}/{len(jobs)} read, {time.monotonic() - start:.0f} s')
        if n % 50 == 0:
            ue.SystemLibrary.collect_garbage()


def inside():
    try:
        job = json.loads(Path(os.environ['MOVES_JOB']).read_text(encoding='utf8'))
        globals()['step_' + job['step']](job['jobs'])
        say('COMPLETE')
    except Exception:  # Unreal exits with 0 here, so the launcher reads the log
        ue.log_error('[MOVES] failed\n' + traceback.format_exc())


try:
    import unreal as ue
except ImportError:
    ue = None

if __name__ == '__main__':
    if ue:
        inside()
    else:
        raise SystemExit(main())
