"""Solve every move of every person and write the clip files that Unreal and the checks read.

    python -B clips.py [--ids 1 2] [--moves Sit Eat] [--jobs 6]
    python -B clips.py --pack [--check]

Writes Saved/ResidentMoves/clips_body/<NN>/<Move>.npz and moves.json. Run cloth_solve.py afterwards. A file is rewritten only if its numbers changed.
--pack writes Content/Data/ResidentMoves.json, the compact form that the game reads, from the moves.json of all 24.
With --check it only compares.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import os

for many in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(many, '1')           # one thread a process, there are several processes

import numpy as np  # noqa: E402

from body import Body
from moves import ALL, moves_of, seat, settings, top_of
from person import IDS, ROOT
from pose_rig import quaternion

OUT = ROOT / 'Saved/ResidentMoves/clips_body'                  # bodies alone. cloth_solve.py adds the cloth and writes `clips`
GAME = ROOT / 'Content/Data/ResidentMoves.json'
WHIP, SPREAD = 24., 3.              # degrees a frame, and frames
MOST = 64 * 1024                    # bytes that the game reads


def sampled(b, clip):
    """Local turns as quaternions (w, x, y, z) and moves of every joint, frame by frame."""
    turns, moves, short = [], [], 0.
    for k in range(clip.count()):
        rig = clip.solve(b, k)
        rig.world()
        q = np.array([quaternion(r) for r in rig.turns])
        if turns:
            q = np.where((q * turns[-1]).sum(axis=1, keepdims=True) < 0., -q, q)
        turns.append(q)
        moves.append(rig.moves.copy())
        short = max(short, *b.short.values())
    return calmed(b, clip, np.array(turns)).astype('f'), np.array(moves, 'f'), short


def calmed(b, clip, turns):
    """Where a joint of an arm or its sleeve whips round, the whole arm takes the turn over more frames. A goal behind the shoulder can ask for that."""
    if clip.loop or len(turns) < 12:
        return turns
    n = len(turns)
    far = np.abs(np.arange(n)[:, None] - np.arange(n)[None])
    blur = np.exp(-.5 * (far / SPREAD) ** 2)
    out = turns.copy()
    for t in 'lr':
        arm = [k for k, name in enumerate(b.names) if below(b, k, 'clavicle_' + t)]
        big = [k for k in arm if not b.names[k].startswith(('thumb', 'index', 'middle', 'ring', 'pinky'))]
        speed = np.degrees(2. * np.arccos(np.clip(np.abs((turns[1:, big] * turns[:-1, big]).sum(axis=2)), 0., 1.))).max(axis=1)
        hot = np.flatnonzero(speed > WHIP)
        if not len(hot):
            continue
        share = np.clip(1.6 * np.exp(-.5 * (np.abs(np.arange(n)[:, None] - hot[None] - .5) / (1.5 * SPREAD)) ** 2).max(axis=1), 0., 1.)
        share *= np.clip(np.minimum(np.arange(n), np.arange(n)[::-1]) / 4., 0., 1.)       # the ends belong to the next clip as well
        mean = np.einsum('ab,bjk->ajk', blur, turns[:, arm])
        mean /= np.linalg.norm(mean, axis=2, keepdims=True)
        mixed = turns[:, arm] + share[:, None, None] * (mean - turns[:, arm])
        out[:, arm] = mixed / np.linalg.norm(mixed, axis=2, keepdims=True)
    return out


def below(b, k, name):
    while k >= 0:
        if b.names[k] == name:
            return True
        k = b.rig.parent[k]
    return False


def facts(b, clip, short):
    out = dict(frames=clip.frames, loop=clip.loop, kind=clip.kind, plant={t: [list(map(float, r)) for r in rows] for t, rows in clip.plant.items()},
               aside=clip.aside if isinstance(clip.aside, bool) else [round(float(v), 4) for v in clip.aside], carry=clip.carry, shortMm=round(1000. * short, 1))
    if clip.cycle:
        out['cycleCm'] = round(100. * clip.cycle, 3)
    top = top_of(b, clip.name)
    if top:
        out['top'] = dict(x=top.x, y=top.y, z=top.z, half=[top.half_x, top.half_y])
    return out


def write(i, names=None):
    b, folder = Body(i), OUT / f'{i:02d}'
    folder.mkdir(parents=True, exist_ok=True)
    book = folder / 'moves.json'
    told = json.loads(book.read_text(encoding='utf8')) if book.is_file() else {}
    rows = told.get('moves', {})
    for name, clip in moves_of(b, names).items():
        turns, moves, short = sampled(b, clip)
        path = folder / f'{name}.npz'
        if path.is_file():
            with np.load(path) as old:
                same = old['turns'].shape == turns.shape and np.abs(old['turns'] - turns).max() < 1e-6 and np.abs(old['moves'] - moves).max() < 1e-6
        else:
            same = False
        if not same:
            np.savez_compressed(path, turns=turns, moves=moves, joints=np.array(b.names))
        rows[name] = facts(b, clip, short)
    known = [m.__name__ for m in ALL]
    S = settings(i)
    _, _, middle = seat(b, S)
    top = top_of(b, 'Sleep')
    book.write_text(json.dumps(dict(id=i, key=b.person.key, seatBackCm=round(100. * middle, 2), feetCm=[round(100. * float(v), 3) for v in b.centre[:2]],
                                    bed=dict(aheadCm=round(-100. * (top.y - b.centre[1]), 2), sideCm=round(100. * (top.x - b.centre[0]), 2), head=S['lie']),
                                    doze=S['doze'], free=S['free'], moves={k: rows[k] for k in known if k in rows}), indent=1), encoding='utf8', newline='\n')
    return i, {k: v['shortMm'] for k, v in rows.items() if v['shortMm'] > 5.}


def rotation(q):
    """Rotation matrices of quaternions (w, x, y, z), one per row."""
    w, x, y, z = (q / np.linalg.norm(q, axis=1, keepdims=True)).T
    return np.stack((1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y), 2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x),
                     2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)), axis=1).reshape(-1, 3, 3)


def load(person, name):
    """(frames, joints, 4, 4) motions of a written clip, and its facts."""
    folder = OUT / f'{person.i:02d}'
    told = json.loads((folder / 'moves.json').read_text(encoding='utf8'))['moves'][name]
    with np.load(folder / f'{name}.npz') as data:
        turns, moves = data['turns'].astype('d'), data['moves'].astype('d')
    out = []
    for q, m in zip(turns, moves):
        rig = person.rig
        rig.turns, rig.moves, rig.cache = rotation(q), m.copy(), None
        out.append(rig.world().copy())
    person.start()
    return np.array(out), told


def number(v):
    v = round(float(v), 4)
    return int(v) if v == int(v) else v


def packed():
    """The game's file as text. What is usual is left out, see "Clip files" in the README."""
    people = []
    for i in IDS:
        told = json.loads((OUT / f'{i:02d}/moves.json').read_text(encoding='utf8'))
        missing = [m.__name__ for m in ALL if m.__name__ not in told['moves']]
        if missing:
            raise SystemExit(f'{i:02d} has no {missing}. Run clips.py first')
        moves = {}
        for name, row in told['moves'].items():
            if name in ('Idle', 'Walk'):               # the game knows the delivered two
                continue
            out = {'frames': row['frames']}
            if 'cycleCm' in row:
                out['cycleCm'] = number(row['cycleCm'])
            for t in 'lr':
                flat = [number(v) for pair in row['plant'][t] for v in pair]
                if flat != [0, 1]:
                    out[t] = flat
            if row['aside']:
                out['aside'] = row['aside'] if row['aside'] is True else [number(v) for v in row['aside']]
            if row['carry']:
                out['carry'] = row['carry']
            moves[name] = out
        x, y = told['feetCm']
        person = {'id': i, 'seatBackCm': number(told['seatBackCm']), 'feetCm': [number(-y), number(-x)],
                  'bedCm': [number(told['bed']['aheadCm']), number(-told['bed']['sideCm'])]}
        if told['doze']:
            person['doze'] = True
        if told['free'] == 'r':
            person['right'] = True
        people.append(json.dumps({**person, 'moves': moves}, separators=(',', ':')))
    text = '{"schemaVersion":1,"people":[\n' + ',\n'.join(people) + '\n]}\n'
    if len(text.encode()) > MOST:
        raise SystemExit(f'{len(text.encode())} bytes, the game reads at most {MOST}')
    return text


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--ids', type=int, nargs='+', default=list(IDS))
    ap.add_argument('--moves', nargs='+')
    ap.add_argument('--jobs', type=int, default=6)
    ap.add_argument('--pack', action='store_true')
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    if a.pack:
        text = packed()
        if a.check:
            raise SystemExit(0 if GAME.is_file() and GAME.read_text(encoding='utf8') == text else f'{GAME.name} is out of date')
        GAME.write_text(text, encoding='utf8', newline='\n')
        print(GAME.relative_to(ROOT).as_posix(), len(text.encode()), 'bytes')
        return
    if a.jobs == 1 or len(a.ids) == 1:
        done = [write(i, a.moves) for i in a.ids]
    else:
        with ProcessPoolExecutor(a.jobs) as pool:
            done = list(pool.map(write, a.ids, [a.moves] * len(a.ids)))
    for i, short in done:
        print(f'{i:02d}', 'written.', f'Out of reach by mm: {short}' if short else '')


if __name__ == '__main__':
    main()
