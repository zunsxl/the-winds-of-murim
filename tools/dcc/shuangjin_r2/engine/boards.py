"""Turn a capture record into boards that are quick to judge.

    python -B tools/dcc/shuangjin_r2/engine/boards.py Saved/ShuangjinR2/engine/record_<label>.json

Before and after pairs sit side by side at the same scale. Moving passes become a contact
strip and an animated WebP. Detail levels get a table with the nearest distance at which
swapping them changes the picture less than the eye can follow.
"""
from collections import defaultdict
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent))
import core  # noqa: E402  It puts the first pass on the path, so this folder goes in front afterwards.
sys.path.insert(0, str(HERE))
import cameras  # noqa: E402
import guest  # noqa: E402

SHOTS = core.WORK / 'engine' / 'shots'
WORDS = dict(plain='first pass surfaces', new='new surfaces', bare='without equipment')
SEEN = .012             # mean change over the person, 0 to 1, that still passes as the same picture
SOFT = ImageFilter.GaussianBlur(1.5)      # the grain of single pixels is not a change of shape or tone
PEAK = .10              # change of the worst 1% of the person's pixels


def text(image, words, xy=(10, 6), size=22):
    pen = ImageDraw.Draw(image)
    font = ImageFont.load_default(size)
    pen.text(xy, words, fill=(255, 255, 255), font=font, stroke_width=2, stroke_fill=(0, 0, 0))


def grid(paths, dest, columns, width, names=None, crop=None):
    tiles = []
    for k, path in enumerate(paths):
        im = Image.open(path).convert('RGB')
        if crop:
            im = im.crop(crop)
        im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
        if names:
            text(im, names[k])
        tiles.append(im)
    h = max(t.height for t in tiles)
    rows = -(-len(tiles) // columns)
    sheet = Image.new('RGB', (columns * width, rows * h), (24, 24, 24))
    for k, t in enumerate(tiles):
        sheet.paste(t, (k % columns * width, k // columns * h))
    dest.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(dest, quality=92)
    return dest


def grey(path):
    """A copy without colour at native size, for the values alone."""
    dest = path.with_name(path.stem + '_grey.png')
    Image.open(path).convert('L').save(dest)
    return dest


def moving(paths, dest, fps, width=640):
    frames = [Image.open(p).convert('RGB') for p in paths]
    frames = [f.resize((width, round(f.height * width / f.width)), Image.LANCZOS) for f in frames]
    frames[0].save(dest, save_all=True, append_images=frames[1:], duration=round(1000 / fps), loop=0, quality=82, method=3)
    return dest


def project(camera, point):
    """Where a point in Unreal centimetres lands in the picture."""
    p, y = np.radians(camera['pitch']), np.radians(camera['yaw'])
    ahead = np.array((np.cos(p) * np.cos(y), np.cos(p) * np.sin(y), np.sin(p)))
    right = np.array((-np.sin(y), np.cos(y), 0.))
    d = np.asarray(point) - camera['at']
    scale = camera['size'][0] / 2 / np.tan(np.radians(camera['lens'] / 2)) / (d @ ahead)
    return camera['size'][0] / 2 + d @ right * scale, camera['size'][1] / 2 - d @ np.cross(ahead, right) * scale


def lab_colour(rgb):
    xyz = linear(rgb) @ np.array(((.4124, .2126, .0193), (.3576, .7152, .1192), (.1805, .0722, .9505))) / (.9505, 1., 1.089)
    f = np.where(xyz > .008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack((116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])), -1)


def between(a, b):
    """The smallest turn that takes direction a to direction b."""
    a, b = (np.asarray(v, 'd') / np.linalg.norm(v) for v in (a, b))
    v = np.cross(a, b)
    k = np.array(((0., -v[2], v[1]), (v[2], 0., -v[0]), (-v[1], v[0], 0.)))
    return np.eye(3) + k + k @ k / (1. + a @ b)


def linear(rgb):
    rgb = np.asarray(rgb, 'd')
    return np.where(rgb <= .04045, rgb / 12.92, ((rgb + .055) / 1.055) ** 2.4)


def skin(shot, card=None):
    """Forehead and cheeks beside the approved Blender portrait: lightness, colourfulness and hue.

    The approved portrait shows the first pass's pose. A new pose turns the patches with the head. `card` is what a
    grey card shows in the same light. `neutral` divides that tint out, so the skin itself can be compared.
    """
    i = shot['who'][0][0]
    read = lambda name: json.loads((core.WORK / 'engine' / 'fbx' / f'{name}.json').read_text(encoding='utf-8'))
    first, now = read(guest.person(i).stem), read(shot['assets'][0])
    ahead = lambda marks: np.subtract(marks['nose'], marks['joints']['head'])
    out = {}
    for name, path, marks, camera in (
            ('approved', core.PINNED_ART / 'previews' / f'{i:02d}' / 'portrait.webp', first, cameras.view('portrait', i, first)),
            ('unreal', SHOTS / shot['file'], now, shot['camera'])):
        im = Image.open(path).convert('RGBA')
        im = Image.alpha_composite(Image.new('RGBA', im.size, (127, 133, 133, 255)), im).convert('RGB').resize((1440, 1440))
        a, patches, turn = np.asarray(im, 'f') / 255., [], between(ahead(first), ahead(marks))
        for dx, dz in ((0., 5.6), (-3.4, .6), (3.4, .6)):
            x, y = project(camera, np.add(marks['nose'], turn @ (dx, -2.6, dz)))
            patches.append(a[int(y) - 14:int(y) + 14, int(x) - 14:int(x) + 14].reshape(-1, 3))
        patches = np.concatenate(patches)
        out[name] = describe(patches)
        if name == 'unreal' and card:
            tint = linear(np.divide(card, 255.))
            even = linear(patches) * (tint @ (.2126, .7152, .0722) / tint)
            out['neutral'] = describe(np.where(even <= .0031308, even * 12.92, 1.055 * even.clip(1e-9) ** (1 / 2.4) - .055))
    return out


def describe(patches):
    lab = np.median(lab_colour(patches), axis=0)
    return dict(L=round(float(lab[0]), 1), chroma=round(float(np.hypot(*lab[1:])), 1),
                hue=round(float(np.degrees(np.arctan2(lab[2], lab[1]))), 1))


def levels(shots, folder):
    """Compare neighbouring detail levels from one camera at the game's own lens and frame."""
    by = {(s['camera']['metres'], s.get('level', 0)): s for s in shots}
    tall = json.loads((core.WORK / 'engine' / 'fbx' / f'{shots[0]["assets"][0]}.json').read_text(encoding='utf-8'))['height_cm']
    rows, switch = [], {}
    for metres in sorted({m for m, _ in by}):
        box = cameras.person_box(by[metres, 0]['camera'], tall)
        image = {n: np.asarray(Image.open(SHOTS / by[metres, n]['file']).convert('RGB').filter(SOFT).crop(box), 'f') / 255.
                 for n in range(3) if (metres, n) in by}
        for n in (1, 2):
            if n in image:
                change = abs(image[n] - image[n - 1]).max(-1)
                body = np.sort(change.ravel())[-max(100, change.size // 3):]     # the person fills about a third
                row = dict(metres=metres, swap=f'{n - 1} to {n}', mean=round(float(body.mean()), 4),
                           worst=round(float(np.quantile(body, .97)), 4), pixels_tall=box[3] - box[1])
                rows.append(row)
                if row['mean'] <= SEEN and row['worst'] <= PEAK:
                    switch.setdefault(row['swap'], metres)
                else:
                    switch.pop(row['swap'], None)
    path = folder / 'lod.json'
    path.write_text(json.dumps(dict(limits=dict(mean=SEEN, worst=PEAK), switch_metres=switch, rows=rows), indent=1),
                    encoding='utf-8')
    return path


def jumps(shots, folder):
    """Walking up: how much each picture differs from the last one, as the person grows, and at the changes of level."""
    tall = json.loads((core.WORK / 'engine' / 'fbx' / f'{shots[0]["assets"][0]}.json').read_text(encoding='utf-8'))['height_cm']
    steps, last = [], None
    for s in shots:
        image = np.asarray(Image.open(SHOTS / s['file']).convert('RGB').filter(SOFT).crop(cameras.person_box(s['camera'], tall))
                           .resize((160, 400), Image.LANCZOS), 'f') / 255.        # the person at one size, so that only looks count
        if last is not None:
            steps.append(dict(metres=s['camera']['metres'], level=s['level'], change=round(float(abs(image - last[0]).mean()), 5),
                              switch=s['level'] != last[1]))
        last = image, s['level']
    usual = sorted(r['change'] for r in steps if not r['switch'])
    data = dict(usual=usual[len(usual) // 2], most=usual[-1], switches=[r for r in steps if r['switch']], steps=steps)
    path = folder.parent / 'approach.json'
    path.write_text(json.dumps(data, indent=1), encoding='utf-8')
    print(folder.parent.name, 'approach: usual step', data['usual'], 'most', data['most'], 'at the switches',
          [(r['metres'], r['change']) for r in data['switches']])
    return path


def compared(folder, named):
    """Boards of the single pictures of one person or of the group, the kinds of cast beside each other."""
    group, out = folder.name == 'group', []
    for front in ('all', '2m', '6m') if group else ('portrait', 'face'):
        have = [(state, kind) for kind in WORDS for state in ('noon', 'shade', 'rain', 'night') if f'{front}_{state}_{kind}' in named]
        if not have or not group and len({kind for _, kind in have}) < 2:
            continue
        files = [SHOTS / named[f'{front}_{s}_{k}']['file'] for s, k in have]
        words = [f'{s} · {WORDS[k]}' for s, k in have]
        out.append(grid(files, SHOTS / folder / f'board_{front}.jpg', 2 if group else 4, 1280 if group else 720, words))
        if group:
            files = [grey(f) for f in files]
            out.append(grid(files, SHOTS / folder / f'board_{front}_grey.jpg', 2, 1280, words))
    return out


def skins(record, shots, seen):
    """Measured skin of every portrait beside the approved one. The file, or None without portraits."""
    known = lambda s: (core.WORK / 'engine' / 'fbx' / f'{guest.person(s["who"][0][0]).stem}.json').is_file()      # the first pass was measured
    faces = {s['file']: skin(s, seen.get(s['state'], {}).get('card')) for s in shots
             if s['view'] == 'portrait' and len(Path(s['file']).parts) == 3 and known(s)}
    if not faces:
        return None
    path = SHOTS.parent / Path(record).name.replace('record_', 'skin_')
    path.write_text(json.dumps(faces, indent=1), encoding='utf-8')
    for name, f in faces.items():
        print(f'{name:42s} approved {f["approved"]}  unreal {f["unreal"]}  neutral {f.get("neutral")}')
    return path


def metered(run):
    """Print which fixed exposure comes nearest to the game's own, for every light."""
    read = lambda s: np.asarray(Image.open(SHOTS / s['file']).convert('L').resize((160, 90)), 'f')
    for state in ('noon', 'shade', 'rain', 'night'):
        same = [s for s in run if s['state'] == state]
        if same:
            auto = read(next(s for s in same if s['ev'] == 'auto'))
            gap = sorted((float(abs(read(s) - auto).mean()), s['ev']) for s in same if s['ev'] != 'auto')
            print(f'{state}: the game meters EV {gap[0][1]} (difference {gap[0][0]:.1f} of 255, next {gap[1]})')


def sequence(folder, run):
    """Boards and clips of one series of pictures."""
    run.sort(key=lambda s: s['file'])
    paths, dest = [SHOTS / s['file'] for s in run], SHOTS / folder.parent
    if folder.name == 'meter':
        metered(run)
        return []
    if folder.name == 'lod':
        return [levels(run, SHOTS / folder)]
    if folder.name.startswith(('turn', 'clay', 'bald', 'steps_')):
        nine = folder.name == 'bald'
        return [grid(paths, dest / f'board_{folder.name}.jpg', 9 if nine else min(6, len(paths)), 420 if nine else 480)]
    keep = paths[::max(1, len(paths) // 12)][:12]
    out = [grid(keep, dest / f'board_{folder.name}.jpg', 6, 420),
           moving(paths, dest / f'{folder.name}.webp', 8 if folder.name.startswith('light') else 15)]
    if folder.name == 'approach':
        out.append(jumps(run, SHOTS / folder))
    return out


def make(record):
    record_data = json.loads(Path(record).read_text(encoding='utf-8'))
    shots, seen = record_data['shots'], record_data.get('spots', {})
    runs, singles, out = defaultdict(list), defaultdict(dict), []
    for s in shots:
        path = Path(s['file'])
        if len(path.parts) == 4:
            runs[path.parent].append(s)
        else:
            singles[path.parent][path.stem] = s
    for folder, named in singles.items():
        out += compared(folder, named)
    if path := skins(record, shots, seen):
        out.append(path)
    for folder, run in runs.items():
        out += sequence(folder, run)
    return out


if __name__ == '__main__':
    for made in make(sys.argv[1]):
        print(made)
