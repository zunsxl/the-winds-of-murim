"""Compare matching native 1600 px Blender detail renders, offline.

    python -B tools/dcc/shuangjin_npc/focus_check.py --ids 10 14 25
    python -B tools/dcc/shuangjin_npc/focus_check.py --json

These metrics are visual-review aids. Errors indicate a missing or invalid
pair. A warning calls for inspection at 1:1, particularly near facial hair.
"""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

sys.dont_write_bytecode = True
from cornea import LANDMARKS
from mouth import LIPS
from nose_focus import _NARES
from roster import PEOPLE


WORK = Path(__file__).resolve().parents[3] / 'Saved/ShuangjinNPC'
FEATURES = ('left', 'right', 'nose', 'lips')


def regions(i):
    """Landmark boxes at the detail camera's native 1600 px."""
    if i == 25:
        # Peach Vale's crop has a distinct aim and azimuth (-5 deg).
        return dict(left=(447, 625, 731, 793), right=(971, 618, 1256, 793),
                    nose=(683, 890, 1004, 1040), lips=(645, 1078, 1025, 1246))
    r = PEOPLE[i-1]
    # The 2 m inspection camera frames .142 of standing height, 4 mm
    # above the nose. Project the .11-height, 256-unit facial stencil.
    scale = 1600. * .11 / (.142 * 256.)
    y0 = 800. + 1600. * .004 / (.142 * r.height)
    def rect(x, y, x1, y1):
        return (round(800. + (x-128.)*scale), round(y0 + (y-128.)*scale),
                round(800. + (x1-128.)*scale), round(y0 + (y1-128.)*scale))

    # The small idle turn shifts the recessed eyes slightly relative to
    # the tip of the nose. Corrections below are in native image pixels,
    # measured on the three largest offsets in the matched frames.
    dx = {4: 19, 11: -33, 20: -22}.get(i, 0)
    boxes = {}
    for name, (x, y, x1, y1) in zip(('left', 'right'), LANDMARKS[i][:2]):
        a, b, c, d = rect(x-5, min(y, y1)-13, x1+5, max(y, y1)+13)
        boxes[name] = (a+dx, b, c+dx, d)
    # Stop at the base of the nostrils, above the moustache bristles.
    (lx, ly, lw, _), (rx, ry, rw, _) = _NARES[i-1]
    boxes['nose'] = rect(lx-lw-6, min(ly, ry)-14, rx+rw+6, max(ly, ry)+6)
    x, x1, seam, upper, lower, _ = LIPS[i]
    boxes['lips'] = rect(x-4, min(seam)-upper-3, x1+4, max(seam)+lower+5)
    return boxes


def measure(crop):
    """Measure edge concentration on perceived luminance at native scale.

    Smoothing at 1.25 px suppresses single-pixel grain. Compare narrow and
    broad bands on the same patch so a global contrast boost alone cannot
    raise definition. Clip the most extreme samples to limit the impact of
    isolated glints. Report contrast separately in 8-bit luminance levels.
    """
    fine = gaussian_filter(crop, 1.25)
    medium = gaussian_filter(crop, 3.6)
    broad = gaussian_filter(crop, 8.5)

    def energy(band):
        square = band**2
        return float(np.sqrt(np.minimum(square, np.quantile(square, .995)).mean()))

    narrow = energy(fine-medium)
    wide = energy(medium-broad)
    return dict(definition=narrow/max(.1, wide), narrow=narrow, wide=wide,
                contrast=float(fine.std()), mean=float(crop.mean()),
                clipped=float(((crop <= 2.) | (crop >= 253.)).mean()))


def compare(before, after):
    a, b = measure(before), measure(after)
    delta = abs(before-after)
    change = 100.*(b['definition']-a['definition'])/max(1.e-6, a['definition'])
    gain = max(.1, b['contrast'])/max(a['contrast'], .1)
    flags = []
    if not np.any(delta):
        flags.append('identical')
    elif float(delta.mean()) < .7 and abs(change) < 1.5:
        flags.append('little-change')
    if change < -5.:
        flags.append('softer')
    if (gain > 1.25 and b['contrast'] - a['contrast'] > 3.) or b['clipped']-a['clipped'] > .015:
        flags.append('contrast')
    if abs(a['mean']-b['mean']) > 8.:
        flags.append('tone-shift')
    def rounded(values):
        return {k: round(v, 5) for k, v in values.items()}

    return dict(before=rounded(a), after=rounded(b), definition_change_pct=round(change, 2),
                contrast_ratio=round(gain, 3), mean_abs_change=round(float(delta.mean()), 3),
                warnings=flags)


def read(folder, i, boxes):
    path = folder / f'{i:02d}/detail.png'
    with Image.open(path) as im:
        if im.size != (1600, 1600) or im.format != 'PNG':
            raise ValueError(f'Expected original 1600 px square PNG at {path}')
        out = {}
        for name, box in boxes.items():
            patch = im.crop(box)
            if 'A' in patch.getbands() and patch.getchannel('A').getextrema()[0] < 240:
                raise ValueError(f'Face falls outside the opaque image at {path} ({name})')
            out[name] = np.asarray(patch.convert('RGB'), dtype='f') @ np.array([.299, .587, .114], dtype='f')
        return out


def inspect(i, prior, current):
    boxes = regions(i)
    old = read(prior, i, boxes)
    new = read(current, i, boxes)
    data = {key: dict(box=box, **compare(old[key], new[key])) for key, box in boxes.items()}
    return dict(id=i, role='Hua Yan' if i == 25 else PEOPLE[i-1].role, regions=data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ids', type=int, nargs='+', choices=range(1, 26), default=range(1, 26))
    parser.add_argument('--before', type=Path, default=WORK/'pre_focus/review')
    parser.add_argument('--after', type=Path, default=WORK/'review')
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args()
    results, errors = [], {}
    for i in dict.fromkeys(args.ids):
        try:
            results.append(inspect(i, args.before, args.after))
        except (OSError, ValueError) as exc:
            errors[i] = str(exc)
    median = {key: round(float(np.median([r['regions'][key]['definition_change_pct']
                                         for r in results])), 2) for key in FEATURES if results}
    if args.json:
        print(json.dumps(dict(definition='Ratio of trimmed RMS band energies at 1.25/3.6/8.5 px',
                              median_change_pct=median, characters=results, errors=errors),
                         indent=2, allow_nan=False))
    else:
        print('Definition change (%) at native size. Left and right are from the viewer.')
        print('ID  Left eye Right eye     Nose     Lips  Review')
        for r in results:
            values = r['regions']
            changes = ' '.join(f"{values[k]['definition_change_pct']:+8.1f}" for k in FEATURES)
            issues = ' '.join(k + '=' + ','.join(v['warnings']) for k, v in values.items()
                              if v['warnings'])
            print(f"{r['id']:02} {changes}  {issues}")
        print('Median', median)
        for i, msg in errors.items():
            print(f'{i:02} ERROR {msg}', file=sys.stderr)
    if errors:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
