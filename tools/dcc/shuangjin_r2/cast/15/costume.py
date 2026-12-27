"""A step of 15's own: what is left of the sculpted waist under sash and coat lies deeper, so that it does not come through."""
import numpy as np

import garment as g


def waist_in(w, high=1.13, fade=.03, much=.005):
    """Draw the sculpted waist in. high: above it, metres, the old cloth keeps its place, over `fade` it goes over. much: metres."""
    b = w.body
    out = b.v - w.spine(b.v[:, 2])
    out[:, 2] = 0.
    k = g.step(high + fade, high, b.v[:, 2]) * (b.arm < .2) * (b.v[:, 2] > high - .12)
    b.reshape(b.v - g.unit(out) * (much * k)[:, None])
    print(f'WAIST IN: {int((k > .5).sum())} points by {1000. * much:.0f} mm', flush=True)


OWN = {'waist_in': waist_in}
