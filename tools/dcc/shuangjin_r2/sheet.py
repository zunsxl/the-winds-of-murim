"""Contact sheets for review: python -B sheet.py out.jpg --size 700 --columns 4 a.png "label=b.png" ..."""
import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def load(path, size, ground=(127, 133, 133)):
    im = Image.open(path).convert('RGBA')
    back = Image.new('RGBA', im.size, (*ground, 255))
    im = Image.alpha_composite(back, im).convert('RGB')
    im.thumbnail((size, size), Image.LANCZOS)
    return im


def sheet(items, dest, size=700, columns=4, title=None):
    font = ImageFont.load_default(max(14, size // 34))
    tiles = [(label, load(path, size)) for label, path in items]
    w = max(t.width for _, t in tiles)
    h = max(t.height for _, t in tiles) + font.size + 12
    rows = -(-len(tiles) // columns)
    out = Image.new('RGB', (w * min(columns, len(tiles)), h * rows), (22, 26, 28))
    draw = ImageDraw.Draw(out)
    for k, (label, tile) in enumerate(tiles):
        x, y = w * (k % columns), h * (k // columns)
        out.paste(tile, (x + (w - tile.width) // 2, y))
        draw.text((x + 8, y + h - font.size - 7), label, font=font, fill=(232, 228, 216))
    Path(dest).parent.mkdir(parents=True, exist_ok=True)
    out.save(dest, quality=92)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('dest')
    ap.add_argument('images', nargs='+')
    ap.add_argument('--size', type=int, default=700)
    ap.add_argument('--columns', type=int, default=4)
    args = ap.parse_args()
    pairs = [a.split('=', 1) if '=' in a else (Path(a).parent.name + ' ' + Path(a).stem, a) for a in args.images]
    sheet(pairs, args.dest, args.size, args.columns)
