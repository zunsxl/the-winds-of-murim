"""Finish and measure one packed resident without touching the delivery.

    python -B tools/dcc/shuangjin_r2/slot.py blender refine.py -- --id 21

Start from the reviewed rig, including its fitted cards, manual paint and
simulation result. Use the LFS object at SOURCE even on a later checkout.
An export always passes through the usual deliver, levels_r2 and check code.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import core

SOURCE = '714b5ce28492c20b53a78ad7088b8b8febf46612'
RESIDENTS = (3, 5, 6, 8, 13, 15, 18, 19, 20, 21, 22, 24)


def original(path, cache):
    """Reuse an unchanged file or materialize its reviewed LFS object in Saved."""
    relative = path.relative_to(core.ROOT).as_posix()
    pointer = subprocess.check_output(['git', 'cat-file', 'blob', f'{SOURCE}:{relative}'], cwd=core.ROOT)
    digest = next(line[11:] for line in pointer.decode('ascii').splitlines() if line.startswith('oid sha256:'))

    def matches(file):
        if not file.is_file():
            return False
        with file.open('rb') as stream:
            return hashlib.file_digest(stream, 'sha256').hexdigest() == digest

    if matches(path):
        return path
    local = cache / path.name
    if not matches(local):
        cache.mkdir(parents=True, exist_ok=True)
        with local.open('wb') as stream:
            subprocess.run(['git', 'lfs', 'smudge', '--', relative], input=pointer, stdout=stream,
                           cwd=core.ROOT, check=True)
        if not matches(local):
            raise ValueError(f'Cannot recover {relative} at {SOURCE}')
    return local


def finish(ctx):
    import finish_cloth
    import finish_drape
    import finish_hair
    import finish_strain
    import pose_clips

    if ctx.p.i not in RESIDENTS or ctx.arm.get('finished_groom'):
        raise ValueError('Expected an unmodified R2 input for this pass')
    changed = set()
    special = ctx.hook('finish')
    if special:
        special.apply(ctx)
        changed.update(getattr(special, 'CLIPS', ()))
    changed.update(a.name.rsplit('_', 1)[-1] for a in pose_clips.replace_pole_clips(ctx))
    finish_cloth.apply(ctx)
    finish_drape.apply(ctx)
    finish_strain.apply(ctx)
    finish_hair.apply(ctx)
    ctx.arm['finished_groom'] = True
    core.stamp(ctx)
    return sorted(changed)


def stage_textures(ctx, folder):
    """Isolate the weaver's retouch from the delivered atlas, including on a rebuild."""
    import deliver

    deliver.stage_textures(ctx)
    if ctx.p.i == 18:
        # The delivered maps already include this correction on a later
        # checkout. Start from the same two original images on every run.
        for tag in ('D', 'ORM'):
            path = core.map_path(ctx.p, tag)
            source = original(path, folder / 'source')
            shutil.copyfile(source, core.STAGE / 'Textures' / ctx.p.key / path.name)
        core.MAPS = core.STAGE / 'Textures'
        ctx.hook('jaw').apply(ctx)


def export(i, folder, clips):
    import deliver
    import levels_r2

    ctx = core.open_person(i, folder / f'{i:02d}.blend')
    deliver.ready(ctx)
    stage_textures(ctx, folder)
    deliver.glb(ctx)
    deliver.fbx(ctx)
    # Keep unedited performances byte-for-byte, including facial animation.
    # check.py still reimports every clip against the finished source.
    changed = set(ctx.arm['finished_clips'].split())
    if changed:
        deliver.clips(ctx)
    out = core.STAGE / 'Clips'
    out.mkdir(exist_ok=True)
    for action in deliver.performances(ctx):
        if action.name.rsplit('_', 1)[-1] not in changed:
            source = original(clips / f'{action.name}.fbx', folder / 'source')
            shutil.copyfile(source, out / source.name)
    deliver.blend(ctx)
    for level in (1, 2):
        levels_r2.generate(i, level, folder)


def measure(i, art, stage):
    import check

    sys.argv = ['check.py', '--', '--ids', str(i)]
    check.main()
    # Name the final locations of the measured bytes. assemble verifies those
    # hashes independently before and after copying from this scratch build.
    path = core.ART / 'checks' / f'{core.stem(core.person(i))}.json'
    report = json.loads(path.read_text(encoding='utf-8'))
    hashes = {}
    for name, digest in report['sha256'].items():
        part, file = Path(name).parts[-2:]
        root = art if part == 'rig' else stage
        hashes[(root / part / file).relative_to(core.ROOT).as_posix()] = digest
    report['sha256'] = hashes
    check.write(path, report)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--id', type=int, choices=RESIDENTS, required=True)
    ap.add_argument('--output', type=Path, default=core.WORK / 'refine')
    ap.add_argument('--only', choices=('finish', 'export', 'measure'))
    args = ap.parse_args(sys.argv[sys.argv.index('--') + 1:])
    i, folder = args.id, args.output.resolve() / f'{args.id:02d}'
    if not folder.is_relative_to(core.WORK):
        ap.error('Choose an output under Saved/ShuangjinR2')
    art, stage = core.ART, core.STAGE
    core.ART, core.STAGE, core.MAPS = folder / 'art', folder / 'staging', stage / 'Textures'
    if args.only in (None, 'finish'):
        source = original(art / 'rig' / f'{core.stem(core.person(i))}.blend', folder / 'source')
        ctx = core.open_person(i, source)
        ctx.arm['finished_clips'] = ' '.join(finish(ctx))
        print('FINISH', i, ctx.notes, ctx.arm['finished_clips'], flush=True)
        core.save(ctx, folder / f'{i:02d}.blend')
    if args.only in (None, 'export'):
        export(i, folder, stage / 'Clips')
    if args.only in (None, 'measure'):
        measure(i, art, stage)


if __name__ == '__main__':
    main()
