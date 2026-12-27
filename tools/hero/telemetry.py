"""Reads one hero log written by MurimHeroPlaytest.cpp. One row is one simulated frame, as drawn."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

NAMED = ("blocker", "floor", "lensIn", "lensClutter", "headHiddenBy", "headClutter")
IDLE, START, STEADY, STOP, PIVOT, RISE, FALL, LAND = range(8)
WALK, JOG, SPRINT = 1, 2, 3


class BadLog(ValueError):
    """The log is missing, cut short or not what the rules expect. The check is then BLOCKED."""


class Log:
    def __init__(self, data):
        try:
            if data["schemaVersion"] != 1 or data["completed"] is not True:
                raise BadLog("the log was cut short")
            if data["setupFault"]:
                raise BadLog(data["setupFault"])  # whatever she did there says nothing about the check
            self.test_distance = float(data["testDistanceCm"])
            self.columns = {name: index for index, name in enumerate(data["columns"])}
            self.rows = np.array(data["rows"], float)
            self.names, self.events = data["names"], data["events"]
            self.frame = float(data["frameSec"])
            self.width, self.height = data["viewport"]
            self.deg_per_count = data["mouseDegPerCount"] * data["sensitivity"]
        except (KeyError, TypeError, ValueError) as error:
            raise error if isinstance(error, BadLog) else BadLog(f"malformed log: {error!r}") from error
        if self.rows.ndim != 2 or len(self.rows) < 2 or self.rows.shape[1] != len(self.columns):
            raise BadLog("the log has no frames")
        self.data = data
        self.survey = None  # the flights of the city near her. rules.survey fills it in

    def __getitem__(self, name):
        try:
            return self.rows[:, self.columns[name]]
        except KeyError:
            raise BadLog(f"the log has no column {name}") from None

    def __len__(self):
        return len(self.rows)

    @property
    def fps(self):
        return round(1 / self.frame)

    @property
    def t(self):
        return self["t"]

    @property
    def ground_speed(self):
        """What the body covered on the level, in cm/s. Never the speed the model reports."""
        return np.hypot(self["vx"], self["vy"])

    def name(self, column, row):
        index = int(self[column][row])
        return self.names[index] if index >= 0 else ""

    def surface(self, column):
        """The kind of thing named in each row, '' for nothing."""
        kinds = np.array([*(name.partition(":")[0] for name in self.names), ""])
        return kinds[self[column].astype(int)]

    def times(self, *names):
        return [event["t"] for event in self.events if event["name"] in names]

    def first(self, name, after=-1.0):
        """Time of the first such event, or None."""
        return next((t for t in self.times(name) if t >= after), None)

    def need(self, name, after=-1.0):
        time = self.first(name, after)
        if time is None:
            raise BadLog(f"the log has no {name} event")
        return time

    def between(self, start, end):
        """Rows simulated after `start`, up to and including `end`."""
        slack = self.frame / 2
        return (self.t > start + slack) & (self.t <= end + slack)


def load(path: Path) -> Log:
    if not path.is_file():
        raise BadLog(f"no log {path.name}")
    try:
        return Log(json.loads(path.read_text(encoding="utf-8-sig")))
    except json.JSONDecodeError as error:
        raise BadLog(f"unreadable log {path.name}: {error}") from error


def runs(mask):
    """[(first, last)] for every unbroken stretch of true rows."""
    edges = np.flatnonzero(np.diff(np.concatenate(([0], np.asarray(mask, int), [0]))))
    return [(int(a), int(b) - 1) for a, b in zip(edges[::2], edges[1::2])]


def crossing(t, values, level, rising=True):
    """When the values first pass a level, read between two frames. None if they never do."""
    past = values >= level if rising else values <= level
    if not past.any():
        return None
    row = int(np.argmax(past))
    if row == 0 or values[row] == values[row - 1]:
        return float(t[row])
    share = (level - values[row - 1]) / (values[row] - values[row - 1])
    return float(t[row - 1] + (t[row] - t[row - 1]) * share)


def turn(degrees):
    """Smallest signed angle."""
    return (np.asarray(degrees) + 180.0) % 360.0 - 180.0
