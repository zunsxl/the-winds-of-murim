"""Check every move of every resident in parallel and say in one table what is left to do.

    python -B tools/dcc/resident_moves/check_all.py [--ids 1 2] [--moves Sit Eat] [--jobs 4] [--full] [--pictures DIR] [--report FILE]

Prints one row per move and one column per person: a dot passes, a letter names the worst finding (see LETTERS), a dash has no file. Below it
come the findings that hit most people. Everything goes to Saved/ResidentMoves/checks/report.json. The processes run below normal
priority and share one graphics card, so more than 4 of them gain little.
"""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
import json
import os
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
from person import IDS, ROOT  # noqa: E402
sys.path.insert(0, str(HERE))                              # person opens the way to another check.py. Ours comes first

REPORT = ROOT / 'Saved/ResidentMoves/checks/report.json'
LETTERS = {'slide': 'S', 'scuff': 'S', 'floor': 'F', 'seen': 'V', 'inside': 'I', 'grasp': 'G', 'seat': 'C', 'joint': 'J', 'error': '!'}
MOST_JOBS = 8


def quiet():
    """Below normal priority."""
    if sys.platform == 'win32':
        import ctypes
        ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)
    else:
        os.nice(10)


def one(job):
    """All asked moves of one person."""
    i, moves, every, pictures = job
    import check
    person, rows = check.Person(i), []
    there = check.moves_of(i)
    for move in moves or there:
        if move not in there:
            continue
        try:
            rows.append(check.check_clip(person, check.load(person, move), every, pictures))
        except Exception as fault:                          # a broken file must not hide the other 600 results
            what = {'check': 'error', 'frame': 0, 'view': None, 'pieces': [type(fault).__name__, str(fault)[:120]], 'place': [0, 0, 0], 'size': 1, 'limit': 0, 'unit': '', 'frames': [0]}
            rows.append({'id': i, 'key': person.key, 'move': move, 'passed': False, 'findings': [what], 'warnings': [], 'notes': [], 'seconds': 0.})
    return rows


def table(rows):
    ids = sorted({r['id'] for r in rows})
    moves = list(dict.fromkeys(r['move'] for r in sorted(rows, key=lambda r: r['id'])))
    cell = {(r['move'], r['id']): '.' if r['passed'] else LETTERS[r['findings'][0]['check']] for r in rows}
    lines = [' ' * 14 + ' '.join(f'{i:2d}' for i in ids)]
    for m in moves:
        lines.append(f'{m:14s}' + ' '.join(f"{cell.get((m, i), '-'):>2s}" for i in ids))
    return '\n'.join(lines)


def common(rows, most=20):
    """The kinds of findings that hit most clips, with the worst example of each."""
    groups = defaultdict(list)
    for r in rows:
        for f in r['findings']:
            groups[f['check'], *f['pieces']].append((f['size'] / max(f['limit'], 1e-6), r, f))
    out = []
    for key, some in sorted(groups.items(), key=lambda q: -len(q[1]))[:most]:
        _, r, f = max(some, key=lambda q: q[0])
        out.append(f"{len(some):4d} x {key[0]:6s} {' <> '.join(key[1:])}: worst {r['id']:02d} {r['move']} frame {f['frame']}, {f['size']:g} {f['unit']}")
    return '\n'.join(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--ids', type=int, nargs='+', default=list(IDS))
    parser.add_argument('--moves', nargs='+')
    parser.add_argument('--jobs', type=int, default=4)
    parser.add_argument('--full', action='store_true', help='every frame')
    parser.add_argument('--pictures')
    parser.add_argument('--report', type=Path, default=REPORT, help='another file, when several people check at the same time')
    args = parser.parse_args()
    start, rows = time.time(), []
    os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
    with ProcessPoolExecutor(max(1, min(args.jobs, MOST_JOBS)), initializer=quiet) as pool:
        waiting = {pool.submit(one, (i, args.moves, 1 if args.full else 3, args.pictures)): i for i in args.ids}
        for done in as_completed(waiting):
            rows += done.result()
            print(f'{waiting[done]:02d} done, {time.time() - start:.0f} s', file=sys.stderr, flush=True)
    rows.sort(key=lambda r: r['id'])
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps({'passed': bool(rows) and all(r['passed'] for r in rows), 'full': args.full, 'clips': rows}, indent=1) + '\n', encoding='utf-8', newline='\n')
    print(table(rows))
    print('. passes   ' + '   '.join(f'{b} {a}' for a, b in LETTERS.items() if a != 'scuff') + '   - no file')
    print(common(rows))
    counts = Counter(r['passed'] for r in rows)
    print(f"{counts[True]} of {len(rows)} clips pass, {time.time() - start:.0f} s, {args.report}")
    sys.exit(not rows or counts[False] > 0)


if __name__ == '__main__':
    main()
