"""Crops of the findings of check.py: the frame, seen from the best side, with the place marked."""
import numpy as np
from PIL import Image, ImageDraw

import check_cut
import check_gpu as gpu
from check_gpu import PIXEL, SIZE

CROP, WIDE = 640, .30                                      # pixels, and metres from the middle to the edge of the crop


def save(scenes, report, folder, most=6):
    """Write <NN>_<Move>_<k>_<check>.png for the worst findings and name the file in each."""
    folder.mkdir(parents=True, exist_ok=True)
    for k, f in enumerate(report['findings'][:most]):
        view = tuple(f['view'] or (0, 8.))
        clip = next(iter(scenes.values())).clip
        scene = scenes.get(bool(clip.off(f['frame'])), next(iter(scenes.values())))
        scene.pose(clip.worlds[f['frame']], f['frame'])
        both = Image.new('RGB', (2 * CROP, CROP + 34), (24, 24, 24))
        both.paste(shot(scene, view, f, WIDE), (0, 34))
        both.paste(shot(scene, view, f, 1.05), (CROP, 34))
        pen = ImageDraw.Draw(both)
        pen.text((6, 4), f"{report['id']:02d} {report['key']} {report['move']}  frame {f['frame']}  view {view[0]:.0f}/{view[1]:.0f}", fill=(255, 255, 255))
        pen.text((6, 18), f"{f['check']}: {' <> '.join(f['pieces'])}  {f['size']:g} {f['unit']}, limit {f['limit']:g}", fill=(255, 210, 120))
        name = f"{report['id']:02d}_{report['move']}_{k}_{f['check']}.png"
        both.save(folder / name)
        f['picture'] = name


def shot(scene, view, f, half):
    """half: metres from the middle to the edge. Red is what shines through or the line of a cut, the ring is the place."""
    place = np.array(f['place'])
    middle = place if half < 1. else scene.middle()
    im = scene.card.picture(view, middle, half, CROP)
    _, right, top, _ = gpu.camera(view, middle)
    if f['check'] in ('seen', 'cut'):
        centre = scene.middle()
        many, _ = scene.card.look(view, centre)
        if f['check'] == 'seen':
            cols, rows, *_ = scene.card.hits(many)
        else:                                              # the line, two pixels wide
            t = scene.things
            e = check_cut.lines(scene.card, t.buffer, view, centre, t.part)
            pair = [t.names.index(n) for n in f['pieces']]
            mine = np.isin(t.who[e.a], pair) & np.isin(t.who[e.b], pair)
            cols, rows = (np.clip(np.r_[k[mine], k[mine] + 1], 0, SIZE - 1) for k in (e.col, e.row))
        mask = np.zeros((SIZE, SIZE), bool)
        mask[rows, cols] = True
        row, col = np.mgrid[0:CROP, 0:CROP]
        q = middle - centre
        x = (((col + .5) / CROP * 2. * half - half + q @ right) / PIXEL + SIZE / 2).astype(int)
        y = ((half - (row + .5) / CROP * 2. * half + q @ top) / PIXEL + SIZE / 2).astype(int)
        ok = (x >= 0) & (x < SIZE) & (y >= 0) & (y < SIZE)
        hit = np.zeros((CROP, CROP), bool)
        hit[ok] = mask[y[ok], x[ok]]
        im[hit] = (.35 * im[hit] + .65 * np.array((255, 0, 0))).astype('u1')
    im = Image.fromarray(im)
    pen = ImageDraw.Draw(im)
    q = place - middle
    x, y = CROP / 2 + q @ right / half * CROP / 2, CROP / 2 - q @ top / half * CROP / 2
    r = .05 / half * CROP / 2
    pen.ellipse((x - r, y - r, x + r, y + r), outline=(255, 230, 0), width=2)
    return im
