"""Package rendered orbits and comparison boards with regular Python and Pillow."""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
import json
import os
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

from details import DETAILS
from figure import step
from roster import PEOPLE, DISTRICTS


ROOT = Path(__file__).resolve().parents[3]
ART = ROOT / 'ArtSource' / 'Characters' / 'Shuangjin'
FRAMES = ROOT / 'Saved' / 'ShuangjinNPC' / 'review'
PREVIEWS = ART / 'previews'
NAMES = ['portrait', 'detail', 'hair', 'hair_side', 'hair_back'] + [f'{a:03d}' for a in range(0, 360, 30)]
REFERENCE = {'portrait': 'Portraits', '000': 'Lineup', '150': 'Equipment'}
HERO_ID = 25
HERO_NAMES = NAMES + ['original']


def package(pair):
    i, name = pair
    if name.startswith('prior_hair'):
        src = FRAMES.parent / 'hair_reference' / f'{i:02d}' / (name[6:] + '.png')
    elif name == 'previous':
        src = FRAMES.parent / 'pre_focus' / 'review' / f'{i:02d}' / 'detail.png'
    else:
        src = FRAMES / f'{i:02d}' / (name + '.png')
    dst = PREVIEWS / f'{i:02d}' / (name + '.webp')
    if dst.exists() and dst.stat().st_mtime >= max(src.stat().st_mtime, Path(__file__).stat().st_mtime):
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(src) as im:
        pixels = im.convert('RGBA')
    if name.startswith(('hair', 'prior_hair')):
        if pixels.size != (1440,1440) or pixels.getpixel((720,720))[3] < 240:
            raise ValueError('Missing head at frame centre ' + str(src))
        pixels.save(dst,quality=97,method=5,exact=True)
        return
    if name in ('detail', 'previous'):
        # The forehead, hat and shoulders can run out of frame on this camera.
        if pixels.size != (1600,1600) or pixels.getpixel((800,800))[3] < 240:
            raise ValueError('Missing face at frame centre ' + str(src))
        pixels.save(dst, quality=98, method=6, exact=True)
        return
    a = np.asarray(pixels.getchannel('A'), dtype='f') / 255.
    h, w = a.shape
    solid = a > .91
    # A portrait intentionally crops the lower chest and shoulders.
    portrait = name in ('portrait', 'original')
    side = solid[:int(.68 * h)] if portrait else solid
    if np.any(solid[:2]) or np.any(side[:, :2]) or np.any(side[:, -2:]):
        raise ValueError('Framing too tight ' + str(src))
    if not portrait:
        if np.any(solid[-2:]) or np.count_nonzero(solid) < w*h*.048:
            raise ValueError('Incomplete figure ' + str(src))
        # Retain the physically rendered foot contact and taper off only the
        # transparent outskirts of the floor shadow before compositing.
        y, x = np.ogrid[0:h, 0:w]
        vignette = step(.0, .227, np.minimum(x / w, 1. - x / w))
        vignette = vignette * step(.0, .043, 1. - y / h)
        weight = step(.74, .965, a)
        a *= weight + (1. - weight) * vignette
        a *= step(.004, .037, a)
        pixels.putalpha(Image.fromarray(np.rint(a * 255.).astype('uint8')))
    pixels.save(dst, quality=95 if portrait else 93, method=5, exact=True)


@lru_cache(maxsize=None)
def font(size, kind='sans'):
    root = Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts'
    family = {'sans': 'segoeui.ttf', 'label': 'seguisb.ttf', 'serif': 'georgia.ttf'}[kind]
    return ImageFont.truetype(str(root / family), size)


def field(w, h):
    # A soft neutral background with a little more reflected light at foot level.
    top = np.array((137., 148., 149.))
    low = np.array((190., 187., 174.))
    u, v = np.linspace(-1., 1., w), np.linspace(0., 1., h)[:, None]
    tone = (top[None, None, :] + (low - top)[None, None, :] * step(0., 1., v[:, :, None]))
    tone = tone + (1. - u*u)[None, :, None] * 8. - 6. * step(.883, 1., v[:, :, None])
    return Image.fromarray(np.rint(tone).astype('uint8'))


def composite(bg, path, rect):
    with Image.open(path) as source:
        im = ImageOps.contain(source.convert('RGBA'), rect[2:], Image.Resampling.LANCZOS)
        x, y, w, h = rect
        bg.paste(im, (round(x + (w - im.width) / 2.), y + h - im.height), im)


def board(name):
    headshot = name == 'portrait'
    col = 458 if headshot else 467
    h = col if headshot else 696
    row = h + 79
    margin, gap, top, bottom = 62, 21, 214, 59
    w = 2*margin + 6*col + 5*gap
    page = Image.new('RGB', (w, top + 4*row + bottom), '#171F22')
    d = ImageDraw.Draw(page)
    white, accent, light = '#F3EBDB', '#E9B26F', '#A9BAB9'
    d.text((margin, 27), 'Shuangjin', font=font(65, 'serif'), fill=white)
    d.text((w - margin, 72), f'{REFERENCE[name]}   /   24 residents', font=font(30, 'sans'),
           fill=light, anchor='rm')
    d.line((margin, 126, w - margin, 126), fill='#465356', width=2)
    for j, district in enumerate(DISTRICTS):
        x = margin + (col + gap) * j
        d.text((x, 172), f'D{j + 1}', font=font(25, 'label'), fill=accent, anchor='lm')
        d.text((x+56, 172), district, font=font(30, 'serif'), fill=white, anchor='lm')
        for k, p in enumerate(PEOPLE[j*4:j*4+4]):
            y = top + k * row
            path = PREVIEWS / f'{p.i:02d}' / f'{name}.webp'
            page.paste(field(col, h), (x, y))
            composite(page, path, (x, y, col, h))
            d.text((x, y+h+31), f'{p.i:02d}', font=font(23, 'label'), fill=accent, anchor='lm')
            d.text((x+52, y+h+31), p.role, font=font(27, 'sans'), fill=white, anchor='lm')
    d.line((margin, page.height-64, w-margin, page.height-64), fill='#465356', width=2)
    d.text((margin, page.height-38), 'THE WINDS OF MURIM    /    CHARACTER STUDIES',
           fill=light, font=font(18, 'label'), anchor='lm')
    caption = 'Portrait view   ·   2 m' if headshot else 'Common scale   ·   6 m'
    d.text((w-margin, page.height-38), caption, font=font(21, 'label'), fill=light, anchor='rm')
    page.save(PREVIEWS / (REFERENCE[name].lower() + '.png'), compress_level=5)


def districts():
    for i in range(1, len(DISTRICTS)+1):
        source = FRAMES.parent / f'district_{i}.png'
        with Image.open(source) as shot:
            if shot.width*9 != shot.height*16:
                raise ValueError(f'Unexpected district framing in {source}')
            shot.convert('RGB').save(PREVIEWS / f'D{i}.webp', quality=95, method=5)


def hero_entry():
    summary = ART / 'HuaYan' / 'summary.json'
    frames = PREVIEWS / f'{HERO_ID:02d}'
    if not summary.is_file() or not all((frames / f'{n}.webp').is_file() for n in NAMES):
        return None
    stats = json.loads(summary.read_text(encoding='utf-8'))
    return dict(id=f'{HERO_ID:02d}', stem='SK_HuaYan_Shuangjin', role='Hua Yan',
                comparison=(frames / 'original.webp').is_file(),
                equipment='Portrait study',
                notes='Compare the amber irises and swept liner with the Peach Vale portrait. Face view shows the new eye reflections and shadow beneath the lids. Look at the swept hair from three angles, then inspect the lashes, brows and lip texture in Face detail. The full figure wears her original Peach Vale outfit, without a sword.',
                height=round(stats['height']*100, 1), triangles=[stats['triangles']], bones=stats['bones'])


def catalogue(require_hero=False):
    hero = hero_entry()
    if require_hero and not (hero and hero['comparison']):
        raise ValueError('Hua Yan needs HuaYan/summary.json and all 18 packaged previews.')
    report = json.loads((ART / 'validation.json').read_text(encoding='utf-8'))
    by_stem = {row['asset']: row for row in report}
    levels = json.loads((ART / 'levels.json').read_text(encoding='utf-8'))
    extra = {row['asset']: row for row in levels}
    cast = []
    for p in PEOPLE:
        data = by_stem[p.stem]
        counts = [data['triangles']] + [extra[p.stem][tag]['triangles'] for tag in ('LOD1', 'LOD2')]
        title, prose = DETAILS[p.i]
        cast.append(dict(id=f'{p.i:02d}', stem=p.stem, role=p.role, district=p.district,
                         equipment=title, notes=prose, height=round(p.height*100, 1), triangles=counts))
    source = (Path(__file__).resolve().parent / 'gallery.html').read_text(encoding='utf8')
    document = source.replace('/*ROSTER*/[]', json.dumps(cast, ensure_ascii=False, indent=2))
    document = document.replace('/*DISTRICTS*/[]', json.dumps(DISTRICTS, ensure_ascii=False))
    document = document.replace('/*HERO*/null', json.dumps(hero, ensure_ascii=False))
    portraits = all((PREVIEWS/'engine'/f'face_{i:02d}.webp').is_file() for i in range(1,26))
    document = document.replace('/*ENGINE*/false',json.dumps(portraits))
    previous = all((PREVIEWS / f'{i:02d}' / 'previous.webp').is_file() for i in range(1,26))
    document = document.replace('/*PRIOR*/false',json.dumps(previous))
    pairs = all((PREVIEWS/f'{i:02d}'/('prior_'+n+'.webp')).is_file()
                for i in range(1,26) for n in NAMES if n.startswith('hair'))
    document = document.replace('/*PRIOR_HAIR*/false',json.dumps(pairs))
    (ART / 'index.html').write_text(document, encoding='utf8')


def main():
    parser = ArgumentParser()
    parser.add_argument('--workers', type=int, default=3)
    parser.add_argument('--ready', action='store_true', help='Package only frames currently present.')
    parser.add_argument('--boards', action='store_true', help='Build the three comparison boards.')
    parser.add_argument('--gallery', action='store_true', help='Build the offline index.')
    parser.add_argument('--hero', action='store_true', help='Package only the frames for Hua Yan.')
    parser.add_argument('--previous', action='store_true', help='Package matched renders of the preceding local studies.')
    parser.add_argument('--prior-hair', action='store_true', help='Package matching pre-hair renders.')
    args = parser.parse_args()
    if args.prior_hair:
        jobs = [(i,'prior_'+n) for i in range(1,26) for n in NAMES if n.startswith('hair')]
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            list(pool.map(package, jobs))
        print('Prior hair frames checked',len(jobs))
    if args.previous:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            list(pool.map(package, [(i, 'previous') for i in range(1,26)]))
        print('Archived previews checked', 25)
    if args.hero or args.ready or not (args.boards or args.gallery or args.previous or args.prior_hair):
        ids = [HERO_ID] if args.hero else [p.i for p in PEOPLE]
        jobs = [(i, name) for i in ids for name in (HERO_NAMES if args.hero else NAMES)]
        if args.ready:
            jobs = [(i, n) for i, n in jobs if (FRAMES / f'{i:02d}' / (n + '.png')).is_file()]
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            list(pool.map(package, jobs))
        print('Frames checked', len(jobs))
    if args.boards:
        districts()
        for name in REFERENCE:
            board(name)
    if args.gallery:
        catalogue(require_hero=args.hero and not args.ready)


if __name__ == '__main__':
    main()
