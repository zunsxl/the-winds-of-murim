"""Collect the accepted builds into ArtSource/Characters/ShuangjinR2 and Staging/Characters/ShuangjinR2.

    python -B tools/dcc/shuangjin_r2/assemble.py BUILD [BUILD ...] --dry       look only, write nothing
    python -B tools/dcc/shuangjin_r2/assemble.py BUILD [BUILD ...]             copy
    python -B tools/dcc/shuangjin_r2/assemble.py BUILD ... --replace           also write over files that differ

A BUILD is any folder that holds the output of check.py (checks/<stem>.json beside rig, and the staging folder next to it)
or of hero_deliver.py (delivery.json beside stage). Nothing is copied if there is one fault:

- a report that says FAIL, or a file that is not the one its report measured
- the same person in two builds, or two versions of a shared map
- a user name, a computer name or a personal path in any file, also inside the packed .blend

After it: check_hair.py, check_head.py, check_khronos.py, the reports from Unreal, the manifest, audit_r2.py.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import inspect
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import core  # noqa: E402
import slot  # noqa: E402

HERO = f'SK_SJ2_{len(core.PEOPLE) + 1}_HuaYan'
STEMS = {core.stem(p) for p in core.PEOPLE} | {HERO}
MESHES = ('GLB', 'FBX', 'LOD1', 'LOD2')


def scan(stream, want, words):
    """Private text in a stream. Fixed words are searched first, which is fast, and the pattern only looks around them."""
    want, tail, found = re.compile(want.encode()), b'', set()
    while part := stream.read(1 << 24):
        data = tail + part
        low = data.lower()
        for word in words:
            at = low.find(word.encode())
            while at >= 0:
                found |= {repr(m.group(0)[:80]) for m in want.finditer(data, max(at - 12, 0), at + 160)}
                at = low.find(word.encode(), at + 1)
        tail = data[-256:]
    return sorted(found)


# The same search for Blender's own Python, which can unpack a .blend.
UNPACK = 'import json, re, sys, zstandard\n' + inspect.getsource(scan) + '''
with open(sys.argv[1], 'rb') as raw:
    packed = raw.read(4) == b'\\x28\\xb5\\x2f\\xfd'
    raw.seek(0)
    data = zstandard.ZstdDecompressor().stream_reader(raw, read_across_frames=True) if packed else raw
    print(json.dumps(scan(data, sys.argv[2], json.loads(sys.argv[3]))))
'''


def private(extra):
    """A pattern for what no delivered file may hold, and the fixed words to find it by.

    The names come from this computer and the command line, never from this file.
    """
    names = {os.getenv(k, '').lower() for k in ('USERNAME', 'USER', 'COMPUTERNAME', 'HOSTNAME')} | {n.lower() for n in extra}
    names = sorted(n for n in names if len(n) > 2)
    # A short name also turns up by chance in compressed pictures, so it counts only as a folder.
    whole = [re.escape(n) for n in names if len(n) > 7]
    folders = [rf'[\\/]{re.escape(n)}[\\/]' for n in names]
    pattern = '|'.join([r'[a-z]:[\\/]+(?:users|\.t3)[\\/]+[\w.-]+', r'/(?:home|users)/[\w.-]+/', *whole, *folders])
    return '(?i)' + pattern, ['users\\', 'users/', '/home/', '\\.t3', '/.t3', *names]


def search(path, want, words):
    """The private names in a file."""
    if path.suffix != '.blend':
        with path.open('rb') as f:
            return scan(f, want, words)
    exe = next((p for p in sorted(slot.BLENDER.parent.glob('*/python/bin/python*')) if p.stem in ('python', 'python3', 'python3.13')), None)
    if exe is None:
        return ['something not searched: no Python beside Blender. Set MURIM_BLENDER']
    done = subprocess.run([exe, '-B', '-I', '-c', UNPACK, path, want, json.dumps(words)], capture_output=True, text=True)
    return json.loads(done.stdout) if done.returncode == 0 else [f'something not searched: {done.stderr.strip()[-200:]}']


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def inside(folder):
    return sorted(p for p in folder.rglob('*') if p.is_file()) if folder.is_dir() else []


def resident(path):
    """Files of one resident as {place: file}, and the hashes that check.py measured, by the last two parts of the name."""
    art, who = path.parents[1], path.stem
    stage = next((s for s in (art.parent / 'staging', art.parent / 'Staging') if s.is_dir()), art.parent / 'staging')
    report = json.loads(path.read_text(encoding='utf-8'))
    bad = [] if report.get('passed') and not report.get('faults') else [f'the report says FAIL: {report.get("faults")}'[:300]]
    said = {'/'.join(k.split('/')[-2:]): v for k, v in report['sha256'].items()}
    out = {core.ART / 'checks' / path.name: path, core.ART / 'rig' / f'{who}.blend': art / 'rig' / f'{who}.blend'}
    out |= {core.STAGE / k / f'{who}{".glb" if k == "GLB" else ".fbx"}': stage / k / f'{who}{".glb" if k == "GLB" else ".fbx"}' for k in MESHES}
    clips = {c: stage / 'Clips' / f'A_{who}_{c}.fbx' for c in report['clip_files']}
    out |= {core.STAGE / 'Clips' / f.name: f for f in clips.values()}
    key = who.split('_', 3)[-1]
    out |= {core.STAGE / f.relative_to(stage): f for f in inside(stage / 'Textures') if f.parent.name in ('Textures', key)}
    return who, out, said, bad


def heroine(path):
    """The same for Hua Yan. delivery.json names each file with its hash. The audit judges her numbers."""
    stage, report = path.parent / 'stage', json.loads(path.read_text(encoding='utf-8'))
    said = {k: v['sha256'] for k, v in report.items() if isinstance(v, dict) and '/' in k and 'sha256' in v}
    out = {core.ART / 'checks' / f'{HERO}.json': path}
    out |= {(core.ART if k.startswith('rig/') else core.STAGE) / k: stage / k for k in said}
    out |= {core.STAGE / f.relative_to(stage): f for f in inside(stage / 'Textures')}
    want = {f'rig/{HERO}.blend', *(f'{k}/{HERO}{".glb" if k == "GLB" else ".fbx"}' for k in MESHES)}
    return HERO, out, said, [f'delivery.json does not name {k}' for k in sorted(want - said.keys())]


def collect(builds):
    """{place: file}, {place: measured hash} and the faults of all builds together."""
    places, measured, faults, seen = {}, {}, [], {}
    for build in builds:
        reports = sorted(build.rglob('checks/SK_SJ2_*.json')) + sorted(build.rglob('delivery.json'))
        if not reports:
            faults.append((build.name, 'holds no report of check.py or hero_deliver.py'))
        for path in reports:
            who, files, said, bad = heroine(path) if path.name == 'delivery.json' else resident(path)
            faults += [(who, text) for text in bad]
            if who not in STEMS:
                faults.append((who, 'is not in the cast'))
            if who in seen:
                faults.append((who, f'is in two builds: {seen[who]} and {build.name}'))
                continue
            seen[who] = build.name
            for place, file in files.items():
                if not file.is_file():
                    faults.append((who, f'{file.parent.name}/{file.name} is missing'))
                    continue
                places.setdefault(place, []).append((who, file))
                if place.parent.name in (*MESHES, 'rig', 'Clips'):
                    measured[place] = said.get(f'{file.parent.name}/{file.name}')
                    if measured[place] is None and place.parent.name != 'Clips':
                        faults.append((who, f'{file.parent.name}/{file.name} was not measured'))
    return places, measured, faults, seen


def compare(places, measured, sums, old, held, replace):
    """Faults of the files against each other, their reports, what they hold and what is already there."""
    faults = []
    for place, some in places.items():
        kinds = {}
        for who, file in some:
            kinds.setdefault(sums[file], []).append(who)
        if len(kinds) > 1:
            faults.append(('shared', f'{place.name} differs: ' + ' / '.join(' '.join(w) for w in kinds.values())))
        who, file = some[0]
        if measured.get(place) not in (None, sums[file]):
            faults.append((who, f'{file.parent.name}/{file.name} is not the file that was measured'))
        for sha in kinds:
            faults += [(who, f'{place.name} holds {text}') for text in held[sha][:5]]
        if place in old and old[place] != sums[file] and not replace:
            faults.append((who, f'{place.name} is already there and differs. Use --replace'))
    return faults


def copy(new, sums):
    """Copy the new files. Returns the names of those that differ from their source afterwards."""
    for place, file in new.items():
        place.parent.mkdir(parents=True, exist_ok=True)
        part = place.with_name(place.name + '.part')
        shutil.copyfile(file, part)
        part.replace(place)
    return [p.name for p, file in new.items() if digest(p) != sums[file]]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('builds', type=Path, nargs='+')
    ap.add_argument('--art', type=Path, help='Write here instead of ArtSource/Characters/ShuangjinR2')
    ap.add_argument('--stage', type=Path, help='Write here instead of Staging/Characters/ShuangjinR2')
    ap.add_argument('--private', nargs='*', default=[], help='More names that no file may hold, such as those of the build computers')
    ap.add_argument('--dry', action='store_true', help='Write nothing')
    ap.add_argument('--replace', action='store_true', help='Write over files that differ')
    args = ap.parse_args()
    core.ART, core.STAGE = args.art or core.ART, args.stage or core.STAGE
    places, measured, faults, seen = collect(args.builds)
    (want, words), every = private(args.private), sorted({file for some in places.values() for _, file in some})
    with ThreadPoolExecutor(8) as pool:
        sums = dict(zip(every, pool.map(digest, every)))
        # Equal files are searched once. Every build brings the same shared maps.
        once = {sums[f]: f for f in every}
        held = dict(zip(once, pool.map(lambda f: search(f, want, words), once.values())))
        there = [p for p in places if p.is_file()]
        old = dict(zip(there, pool.map(digest, there)))
    faults += compare(places, measured, sums, old, held, args.replace)
    new = {place: some[0][1] for place, some in places.items() if old.get(place) != sums[some[0][1]]}
    for who, text in faults:
        print(f'FAULT  {who}: {text}')
    print(f'{len(seen)} people, {len(places)} files, {len(new)} new or changed, {sum(f.stat().st_size for f in new.values()) / 1e9:.2f} GB')
    if absent := sorted(STEMS - seen.keys()):
        print(f'Not in these builds: {" ".join(s.split("_")[2] for s in absent)}')
    if faults:
        print(f'{len(faults)} faults, nothing copied')
        return 1
    if not args.dry:
        wrong = copy(new, sums)
        print(f'Copied. Wrong after copying: {wrong or "none"}')
        return bool(wrong)
    return 0


if __name__ == '__main__':
    sys.exit(main())
