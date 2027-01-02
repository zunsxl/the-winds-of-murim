"""Everything that follows from the designs of the cloth joints, in one go: files, meshes, clips and the proofs.

    python -B tools/dcc/resident_moves/cloth_build.py                       # after cloth_design.py and cloth_solve.py
    python -B tools/dcc/resident_moves/cloth_build.py --only import moves   # chosen steps
    python -B tools/dcc/resident_moves/cloth_build.py --since clips         # this one and all after it

Steps work on all 24. --ids chooses people and leaves out `steps`, which reads everybody. It stops at the first step that fails. What
did not change is kept, so a second run is short. No point moves at rest, so the tables of the surfaces and the things stay as they are. Unreal steps wait for their turn one by one. Logs: Saved/ResidentMoves/build.
"""
import argparse
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
HERE, UE = 'tools/dcc/resident_moves/', 'tools/ue_import/'
VENV = ROOT / 'Saved/ResidentMoves/venv/Scripts/python.exe'
OUT = ROOT / 'Saved/ResidentMoves/build'
BEFORE, AFTER = 'delivered', 'cloth'            # folders of pictures, see things_proof.py same
SHOTS = 'stance', 'stance2', 'walk0', 'walk1', 'walk2', 'walk3'
WHOLE = 'steps',                                # reads everybody at once


def plan(ids, still, moves=()):
    """[(name, program, arguments)]. `ids` empty means all."""
    some = ['--ids', *map(str, ids)] if ids else []
    plain = [str(i) for i in ids]
    mine, venv = [sys.executable, '-B'], [str(VENV), '-B']
    return [
        ('rig', [*mine, HERE + 'cloth_rig.py', *some]),
        ('check', [*mine, HERE + 'cloth_check.py', *plain]),
        ('import', [*mine, UE + 'import_residents.py', 'import', *some]),
        ('clips', [*mine, UE + 'import_resident_moves.py', *some, *(['--still'] if still else []), *(['--moves', *moves] if moves else [])]),
        ('verify', [*mine, UE + 'import_residents.py', 'verify', *some]),
        ('steps', [*mine, HERE + 'steps.py', 'verify']),
        ('readback', [*mine, HERE + 'cloth_readback.py', *some]),
        ('shoot', [*mine, HERE + 'things_proof.py', 'shoot', AFTER, *some, '--states', *SHOTS]),
        ('same', [*venv, HERE + 'things_proof.py', 'same', BEFORE, AFTER, *some]),
    ]


def main(arguments=None):
    names = [name for name, _ in plan([], False)]
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--ids', type=int, nargs='+', default=[])
    parser.add_argument('--only', nargs='+', choices=names)
    parser.add_argument('--since', choices=names, default=names[0])
    parser.add_argument('--still', action='store_true', help='for trials: cloth joints rest')
    parser.add_argument('--moves', nargs='+', default=[], help='only these clips')
    args = parser.parse_args(arguments)
    chosen = args.only or [n for n in names[names.index(args.since):] if not (args.ids and n in WHOLE)]
    OUT.mkdir(parents=True, exist_ok=True)
    for name in names:
        if name not in chosen:
            continue
        command = dict(plan(args.ids, args.still, args.moves))[name]
        start, log = time.monotonic(), OUT / f'{name}.txt'
        with log.open('w', encoding='utf8') as out:
            code = subprocess.run(command, cwd=ROOT, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT).returncode
        print(f'{"FAILED" if code else "done"} {name}, {time.monotonic() - start:.0f} s, {log.relative_to(ROOT).as_posix()}', flush=True)
        if code:
            print(*log.read_text(encoding='utf8', errors='replace').splitlines()[-25:], sep='\n')
            return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
