"""Foot contact without a window: what the soles do on the floor, whatever the animation says it plants.

The engine test and the city read contact the same way. Only the sole, the floor under it and the clock count. The flags
"planted", "held" and "out of reach" come from the code under test and are never read here.

A foot is low at 2 cm or less above its floor, also under it. A contact is an unbroken run of low frames while she is on
the ground. Its first and last 1/30 s are touch-down and lift-off, one frame at 30 fps and four at 120, because a foot
that rolls on and off moves a little there. They are a time and not a number of frames, so that every frame rate judges
the same thing. What lies between is the middle. A contact without one is a brush. No floor within reach ends a contact.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from tools.hero.telemetry import runs

LOW_CM, DRAG_CM, DEEP_CM, EDGE_SEC = 2.0, 3.0, 2.0, 1 / 30
SHARE_SLACK, TURN_SLACK, MORE_SLACK = 0.05, 0.10, 0.02
SETTLED_SEC = 1.0  # the start clips last up to 0.95 s and plant longer than the steady ones


@dataclass
class Contact:
    foot: str
    a: int
    b: int
    whole: float         # the furthest the sole gets from where it touched down, in cm on the level
    drag: float | None   # the same within the middle, or None for a brush
    row: int             # where it first passes the limit, or is furthest


def height(log, foot):
    return log[f"{foot[0]}z"] - log[f"{foot}Floor"]


def low(log, foot):
    """No floor is not a number, and that compares as not low."""
    return (height(log, foot) <= LOW_CM) & (log["grounded"] > 0.5)


def contacts(log):
    edge, out = max(1, round(EDGE_SEC / log.frame)), []
    for foot in ("left", "right"):
        sole = np.stack([log[f"{foot[0]}x"], log[f"{foot[0]}y"]], 1)
        for a, b in runs(low(log, foot)):
            whole = float(np.linalg.norm(sole[a:b + 1] - sole[a], axis=1).max())
            if b - a + 1 <= 2 * edge:
                out.append(Contact(foot, a, b, whole, None, a))
                continue
            moved = np.linalg.norm(sole[a + edge:b - edge + 1] - sole[a + edge], axis=1)
            over = moved > DRAG_CM
            out.append(Contact(foot, a, b, whole, float(moved.max()), a + edge + int((over if over.any() else moved).argmax())))
    return out


def deepest(log):
    """(cm above the floor, foot, row) of the lowest sole while she is on the ground."""
    found = []
    for foot in ("left", "right"):
        above = np.where(log["grounded"] > 0.5, height(log, foot), np.nan)
        if not np.isnan(above).all():
            row = int(np.nanargmin(above))
            found.append((float(above[row]), foot, row))
    return min(found, default=None)


def without_floor(log):
    return int(sum((np.isnan(height(log, foot)) & (log["grounded"] > 0.5)).sum() for foot in ("left", "right")))


def settled(log, gait):
    """Rows of this gait, a second and more after it was asked for or after she set off."""
    changed = np.ones(len(log), bool)
    changed[1:] = (np.diff(log["gait"]) != 0) | (log.ground_speed[:-1] <= 1)
    since = log.t - np.maximum.accumulate(np.where(changed, log.t, -np.inf))
    return (log["gait"] == gait) & (since >= SETTLED_SEC - 1e-6) & (log["grounded"] > 0.5) & (log.ground_speed > 1)


def whole_strides(log, mask):
    """The rows of whole strides in each stretch, counted from its first row, and how many strides they are. Part of a
    stride would hold too much or too little of a foot's contact."""
    rows, count = np.zeros(len(log), bool), 0
    for a, b in runs(mask):
        gone = np.unwrap(log["stride"][a:b + 1] * 2 * np.pi) / (2 * np.pi)
        gone -= gone[0]
        whole = int(np.floor(gone[-1] + np.median(np.diff(gone)) + 1e-6)) if b > a else 0
        if whole > 0:
            rows[a:b + 1] |= gone < whole - 1e-6
            count += whole
    return rows, count


def clip_shares(config, names):
    """{foot: (least, most)} of the stride that these clips plant it, from the windows in HeroAnimation.json."""
    clips = {clip["name"]: clip for clip in config["clips"]}
    found = {foot: [sum(end - begin for begin, end in clips[name][foot]) for name in names] for foot in ("left", "right")}
    return {foot: (min(shares), max(shares)) for foot, shares in found.items()}
