"""Sheets that set the first pass beside the new people. They are for the eye only. Reviewers get the PNG files.

    python -B tools/dcc/shuangjin_r2/engine/pairs.py 10 19 24
    python -B tools/dcc/shuangjin_r2/engine/pairs.py 24 --beside 25

The first form writes <NN>_four_lights, <NN>_in_game_2m and <NN>_bind. The second sets a featured person beside Hua Yan
(or another person of the first pass) for face, eyes, hair and finish. Everything goes to
Saved/ShuangjinR2/engine/pairs. The pictures come from capture.py, sets look, shoulder, close and bind of both sources.
"""
import argparse
from pathlib import Path
import sys

from PIL import Image

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent))
import core  # noqa: E402  It puts the first pass on the path, so this folder goes in front afterwards.
sys.path.insert(0, str(HERE))
from boards import SHOTS, text  # noqa: E402

OUT = SHOTS.parent / 'pairs'
STATES = ('noon', 'shade', 'rain', 'night')


def sheet(name, rows, size, aside=0., tall=None):
    """Rows of (label, file). A wide picture is cut to a square around the person, who stands `aside` left of the middle.
    With `tall` it stays whole, at that height."""
    page = Image.new('RGB', (max(map(len, rows)) * size, len(rows) * (tall or size)), (24, 24, 24))
    for r, row in enumerate(rows):
        for c, (label, file) in enumerate(row):
            im = Image.open(SHOTS / file).convert('RGB')
            side = min(im.size) if im.width > im.height else im.height
            left = round((im.width - side) / 2 - aside * im.width)
            im = im if tall else im.crop((left, 0, left + side, side))
            im = im.resize((size, tall or size), Image.LANCZOS)
            text(im, label, size=26)
            page.paste(im, (c * size, r * (tall or size)))
    OUT.mkdir(exist_ok=True)
    path = OUT / f'{name}.jpg'
    page.save(path, quality=93)
    print(path, page.size)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('ids', type=int, nargs='+')
    ap.add_argument('--beside', type=int, help='A person of the first pass to stand beside')
    args = ap.parse_args()
    for i in args.ids:
        if args.beside:
            views = [(f'{v}_{s}', f'{v}_{s}' + '_{}' * (v == 'face'))
                     for v in ('face', 'hair', 'hair_side', 'hair_back') for s in ('shade', 'noon')]
            finish = [(v, v) for v in ('face_34_shade', 'face_l_shade', 'face_r_shade')]
            for part, some in (('face', views[:2]), ('eyes', [('eyes_shade',) * 2]), ('hair', views[2:]), ('finish', finish)):
                sheet(f'{i:02d}_beside_{args.beside}_{part}', [
                    [(f'{i} {n}', f'r2/{i:02d}/{f.format("new")}.png') for n, f in some],
                    [(f'{args.beside} {n}', f'pinned/{args.beside:02d}/{f.format("plain")}.png') for n, f in some]], *((1600, 0., 800) if part == 'eyes' else (960,)))
            continue
        both = ('First pass', 'pinned', 'plain'), ('Now', 'r2', 'new')
        sheet(f'{i:02d}_four_lights', [[(f'{word}, {s}', f'{source}/{i:02d}/portrait_{s}_{kind}.png') for s in STATES]
                                       for word, source, kind in both], 960)
        sheet(f'{i:02d}_in_game_2m', [[(f'{word}, {s}', f'{source}/{i:02d}/shoulder_2m_{s}.png') for s in STATES]
                                      for word, source, _ in both], 960, .2)
        if (SHOTS / f'r2/{i:02d}/bind_front.png').is_file():
            sheet(f'{i:02d}_bind', [[(f'{word}, bind pose', f'{source}/{i:02d}/{v}.png') for v in ('bind_front', 'bind_portrait')
                                     for word, source, _ in both]], 1200)


if __name__ == '__main__':
    main()
