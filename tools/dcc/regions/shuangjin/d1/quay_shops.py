"""Fittings measured from the opening in the ground floor at the wharves."""

from .hanging_work import knotwork, needles, pressed, ship_tools
from .quay_awnings import awning
from .quay_badges import badge
from .quay_pegs import curing, hawsers, mending
from .trade_shelves import clerk, loft
from .trade_samples import builder, depot, tea


def make(m):
    if m.number < 4:
        awning(m)
    elif m.number < 8:
        badge(m)
    else:
        (hawsers, mending, curing, loft, clerk, builder, tea, depot,
         needles, knotwork, pressed, ship_tools)[m.number-8](m)
