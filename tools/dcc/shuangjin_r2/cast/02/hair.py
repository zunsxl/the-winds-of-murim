"""02: ten cards of the tail that root under the straw cape are left out.

Garments sets the back in there for the straw cape, after the roots are placed (`press` in costume.json). Four short cards at
the very end then stood 10 to 14 mm off the skin and six further up 1.2 to 5.5 mm, between the cape's base and the straw.
Without them at most 4 pixels of 1 mm change in 15 views from behind. Decided by the coordinator on 27 December 2026.

They are told by the place of their root, not by number. They leave the mesh and the groom file, because the detail levels and
check.py read that file again. A new solve brings them back into the file, and the next build takes them out again.
"""
import numpy as np

import hair_refit

# Place of a root and how far around it, mm from the nose. The first takes the four at the end, where the next root is 55 mm away.
PLACES = ((31., 294., -173.6, 10.), (57.3, 271.6, -117.8, 1.), (57.1, 274.1, -123., 1.), (57.2, 277.2, -128.4, 1.),
          (12.4, 292.3, -113.2, 1.), (32.7, 253.1, -117., 1.), (43.6, 254.5, -112.8, 1.))
CARD = ('size', 'dye', 'root', 'layer', 'rank', 'tag')      # one row per card
POINT = ('p', 'n', 'uv')                                    # one row per point


def without(data):
    """The groom without the ten, or None when they are not in it."""
    places = np.array(PLACES)
    gone = (data['tag'] == 3) & (np.linalg.norm(data['root'][:, None]-places[:, :3], axis=2) < places[:, 3]).any(1)
    if not gone.any():
        return None
    if gone.sum() > 10:
        raise ValueError(f'02: {gone.sum()} cards of the tail root there, not ten. Look at them before any is left out')
    stays = np.repeat(~gone, data['size'].prod(1))
    return {k: v[~gone] if k in CARD else v[stays] if k in POINT else v for k, v in data.items()}


def apply(ctx):
    data = hair_refit.lay_again(ctx, without)
    if data is not None:
        print(f"HAIR 02 ten cards under the straw cape left out, {len(data['size'])} cards", flush=True)
