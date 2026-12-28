"""Wear from porters on the Canal Warehouse and Customs House stairs."""
import numpy as np

from tools.shuangjin.arch.joinery import TREAD_X


def finish(m, joints):
    """Seat the risers in the worn boards and rub through the film left by the indoor finish."""
    if not joints:
        return
    treads, risers = map(np.asarray, zip(*joints))
    rows = treads.reshape(len(joints), -1, len(TREAD_X))
    p, c = np.vstack(m.v), np.vstack(m.c)

    # The boards dip as much as 10 mm. A straight riser can leave a slit at
    # the back of the hollow. Let its bottom into the wood by another 1 mm.
    rear = p[rows[:, -1], 2].min(axis=1, keepdims=True)
    z = p[risers, 2]
    bottom = z.min(axis=1, keepdims=True)
    p[risers, 2] = np.where((z == bottom) & (bottom > rear), rear - .001, z)

    # The foot bears hardest where the two facets meet. Leave more film
    # on the upright lip and at the shoulders of the worn hollow.
    centre = rows[:, 1:4, np.abs(TREAD_X) <= .25]
    film = c[centre, 0]
    load = np.array([[.918, .967, .911],
                     [.974, 1.00, .965],
                     [.947, .985, .940]])
    wear = np.clip(load + (.25 - film) * .75, 0, 1)
    wear[:, 1, 1] = 1
    c[centre, 0] = film * (1 - wear ** 2)
    c[centre, 1] = np.maximum(c[centre, 1], wear)
    m.v, m.c = [p], [c]
