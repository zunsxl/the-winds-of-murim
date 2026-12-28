"""02: leave out eleven cards under the cape and one loose lock. Taper the exposed root at the temple.

Garments sets the back in there for the straw cape, after the roots are placed (`press` in costume.json). Four short cards at
the very end then stood 10 to 14 mm off the skin and seven further up 1.2 to 5.5 mm, between the cape's base and the straw.
Without them at most 4 pixels of 1 mm change in 15 views from behind. Decided by the coordinator on 27 December 2026.
The lock at the front corner on her right lay on the skin with both ends and stood off it in the middle, which check_hair.py calls a gap.

They are told by the place of their root, not by number. They leave the mesh and the groom file, because the detail levels and
check.py read that file again. A new solve brings them back into the file, and the next build takes them out again.
"""
import numpy as np

import hair_refit

# Place of a root and how far around it, mm from the nose. The first takes the four at the end, where the next root is 55 mm away.
PLACES = ((31., 294., -173.6, 10.), (57.3, 271.6, -117.8, 1.), (57.1, 274.1, -123., 1.), (57.2, 277.2, -128.4, 1.),
          (12.4, 292.3, -113.2, 1.), (33.8, 255.1, -117.4, 1.), (43.6, 254.5, -112.8, 1.), (21.4, 256.4, -110.5, 1.))
CORNER = (-88.68, 42.12, 57.09)        # not of the tail
TEMPLE = (-65.91, 36.66, 28.35)
CARD = ('size', 'dye', 'root', 'layer', 'rank', 'tag')      # one row per card
POINT = ('p', 'n', 'uv')                                    # one row per point


def without(data):
    """The fitted groom, or None on the second build with the same solve."""
    places = np.array(PLACES)
    gone = (data['tag'] == 3) & (np.linalg.norm(data['root'][:, None]-places[:, :3], axis=2) < places[:, 3]).any(1)
    gone |= (data['tag'] != 3) & (np.linalg.norm(data['root']-np.array(CORNER), axis=1) < .8)
    if gone.sum() > 12:
        raise ValueError(f'02: {gone.sum()} cards root there, not twelve. Look at them before any is left out')
    if gone.any():
        stays = np.repeat(~gone, data['size'].prod(1))
        data = {k: v[~gone] if k in CARD else v[stays] if k in POINT else v for k, v in data.items()}
    # The broad base of the right lock crossed the temple like a sharp black
    # triangle. Taper just its first row to the rail seated under the lock.
    found = np.flatnonzero((data['layer'] == 0) & (np.linalg.norm(data['root'] - TEMPLE, axis=1) < .5))
    if len(found) != 1 or tuple(data['size'][found[0]]) != (4, 3):
        raise ValueError('02: the temple lock changed. Check the root before tapering it')
    start = data['size'][:found[0]].prod(1).sum()
    row = data['p'][start:start+3]
    if np.linalg.norm(row[-1] - row[0]) < 6.:
        return data if gone.any() else None
    data = {**data, 'p': data['p'].copy()}
    data['p'][start:start+3] = row[-1] + .25*(row - row[-1])
    return data


def apply(ctx):
    data = hair_refit.lay_again(ctx, without)
    if data is not None:
        print(f"HAIR 02 tail clear of the cape, temple tapered, {len(data['size'])} cards", flush=True)
