"""The v0.3.0 pass rules of docs/movement-baseline.md and docs/camera-baseline.md, applied to hero logs.

Each rule takes a log and the parameters its script gives and returns one or more results. The limits are the
baselines' own words. Numbers come from the baselines, not from Content/Data, so a changed setting cannot move its own
goalposts. Where a baseline leaves room for reading, the comment beside the rule says which reading was taken.
"""
from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np

from tools.hero import contact
from tools.hero.telemetry import (
    IDLE, JOG, PIVOT, SPRINT, STEADY, WALK, BadLog, Log, crossing, runs, turn,
)

PASS, FAIL, BLOCKED, DEFERRED, RECORDED, REVIEW = "PASS", "FAIL", "BLOCKED", "DEFERRED", "RECORDED", "REVIEW"
MOVEMENT, CAMERA, ANIMATION, LEAD = "movement", "camera", "animation", "lead"

GAITS = {"walk": WALK, "jog": JOG, "sprint": SPRINT}
SPEED = {"walk": 140.0, "jog": 380.0, "sprint": 590.0}
# The baseline gives no walking step rate. 1.9 is the value in Content/Data/HeroMovement.json.
STEPS = {"walk": 1.9, "jog": 3.0, "sprint": 3.75}
START = {"jog": 0.25, "sprint": 0.38}
STOP = {"jog": 0.20, "sprint": 0.25}
REVERSE = {"jog": 0.45, "sprint": 0.65}  # "about 0.65 s, which is the stop plus the start"
STAIR = {WALK: (1, 2.0), JOG: (2, 3.0), SPRINT: (3, 3.75)}  # treads per step, steps per second
HERO_CM, FOLLOW_CM, LENS_CM = 168.0, 140.0, 160.0
DISTANCE_CM, SIDE_CM, PITCH_DEG = 350.0, 75.0, -3.0
HALF_HEIGHT = math.tan(math.radians(37.5)) * 9 / 16  # 75 degrees across at 16:9, the vertical angle is held
GAIT_CHANGE_SEC = 0.30  # Content/Data/HeroMovement.json. The baseline allows 0.2 to 0.4
MOVEMENT_JSON = Path(__file__).resolve().parents[2] / "Content/Data/HeroMovement.json"
CAMERA_JSON = MOVEMENT_JSON.with_name("HeroCamera.json")
ANIMATION_JSON = MOVEMENT_JSON.with_name("HeroAnimation.json")
FLIGHTS_JSON = Path(__file__).with_name("flights.json")  # every flight of the city, written by survey.py
SOLID = ("Structure", "Door", "Other")
CLUTTER = ("Furniture", "Foliage")
CLUTTER_SEC = 0.6       # set by the lead: a lens at rest leaves a post within this time, a moving one has passed it
STANDING_START_SEC = 0.1  # the spell that the snagging rule ignores, after the gait's own start time
VIEW_TURN_DEG_PER_SEC = 360.0  # how fast the test turns the view, SteerTurnDegPerSec in MurimHeroPlaytest.cpp
CORNER_CM = 200.0              # a command this near to a corner of the route belongs to it
STEP_CLEAR_CM = 2.0        # MurimHeroAnimRuntimeTests.cpp: a sole this far off the floor is lifted, anything lower slides
TURN_STEP_SEC = 1.37       # and the time it gives one turn
FLIGHT_AHEAD_CM = 130.0    # her stride changes this far before a riser at most, AheadMaxCm in MurimHeroStairProbe.cpp
# How far ahead her stair probe looks, by its own design in MurimHeroStairProbe.cpp: AheadSec at her speed, never less than
# AheadMinCm and never more than AheadMaxCm. 83.6 cm at a jog. A test compares these with the source.
PROBE_AHEAD_SEC, PROBE_LEAST_CM, PROBE_MOST_CM = 0.22, 15.0, 130.0
# The risers of all public flights stand within 1.5 cm of the survey. measure.py --flights allows 3, and the probe places a
# worn edge to a centimetre or two.
SURVEY_CM = 5.0
# Set by the lead on 26 December 2026, because the probe is not changed in this round. A joint in the paving is about 5.5 cm
# deep and the probe sees an edge from 4.8 cm. It may miss one worn riser, so it takes the far side of a joint for the first
# step of the flight behind it. Readings on e32158ee began 31 to 37 cm too soon that way. Its code would allow 60, and some
# joints lie 58.5 cm before a flight. A reading that early still fails. When the probe leaves joints out, this goes to 0.
JOINT_CM = 37.0
HELD_SHARE, HELD_SHARE_TURNING = 0.90, 0.80
EASE_SEC = 0.4  # the longest gait change the baseline allows


@dataclass
class Result:
    status: str
    what: str
    value: float | None = None
    limit: str = ""
    owner: str = ""
    frame: int | None = None  # first failing row
    time: float | None = None
    note: str = ""
    numbers: dict = field(default_factory=dict)
    shown: bool = False  # listed in the report even when it passes

    def row(self):
        return {key: value for key, value in asdict(self).items() if value not in (None, "", {}, False)}


def judge(ok, what, value, limit, owner, log=None, frame=None, note="", **numbers):
    frame = None if ok or frame is None else int(frame)  # rows come from numpy, which JSON does not know
    return Result(PASS if ok else FAIL, what, None if value is None else round(float(value), 3), limit, owner, frame,
                  round(float(log.t[frame]), 3) if log and frame is not None else None, note,
                  {key: round(float(v), 3) for key, v in numbers.items()})


def worst_row(off, mask):
    """The row that is furthest off among those that count. With an exact match that is the first of them, never row 0."""
    return int(np.where(mask, off, -1.0).argmax())


def first(mask):
    return int(np.argmax(mask)) if np.any(mask) else None


def steady(log, gait, settle=1.0):
    """Rows at the set gait, a second after the keys went down, until they are let go."""
    start = log.need("key_move") + settle
    end = log.first("key_release", start) or log.t[-1]
    mask = log.between(start, end) & (log["gait"] == GAITS[gait])
    if mask.sum() * log.frame < 1.0:
        raise BadLog(f"less than a second of steady {gait}")
    return mask


def strikes(log, mask):
    """Rows where a foot comes down."""
    out = []
    for side in ("leftDown", "rightDown"):
        down = log[side] > 0.5
        out += [row for row in np.flatnonzero(down[1:] & ~down[:-1]) + 1 if mask[row]]
    return sorted(out)


def speed_rhythm(log: Log, gait):
    """Each gait holds its set speed within 3% and its step rate within 5%. Holds: on every frame."""
    mask = steady(log, gait)
    off = np.where(mask, abs(log.ground_speed / SPEED[gait] - 1), 0)
    worst = worst_row(off, mask)
    out = [judge(off[worst] <= 0.03, f"{gait} speed", log.ground_speed[worst], f"{SPEED[gait]:.0f} cm/s within 3%",
                 MOVEMENT, log, first(off > 0.03), mean=log.ground_speed[mask].mean())]
    down = strikes(log, mask)
    if len(down) < 4:
        return [*out, Result(BLOCKED, f"{gait} step rate", note="the animation reports fewer than four foot strikes")]
    # Whole strides only. The left foot's own strikes set the length, so an uneven gait cannot shift the mean.
    count = (len(down) - 1) // 2 * 2
    rate = count / (log.t[down[count]] - log.t[down[0]])
    out.append(judge(abs(rate / STEPS[gait] - 1) <= 0.05, f"{gait} step rate", rate, f"{STEPS[gait]} steps/s within 5%",
                     ANIMATION, log, down[0], strikes=len(down)))
    return out


def first_moving(log, after, level=1.0):
    """The start of the first frame in which the body moves."""
    moving = (log.t > after + log.frame / 2) & (log.ground_speed > level)
    if not moving.any():
        raise BadLog("the hero never moved")
    row = first(moving)
    return float(log.t[row] - log.frame), row


def start_time(log: Log, gait):
    """Times are within 50 ms of the spec. From the first drive to the set speed, less the 3% that the speed rule allows."""
    drive, row = first_moving(log, log.need("key_move"))
    after = log.t >= drive
    full = crossing(log.t[after], log.ground_speed[after], SPEED[gait] * 0.97)
    if full is None:
        return [judge(False, f"{gait} start", None, "reaches its set speed", MOVEMENT, log, row,
                      best=log.ground_speed.max())]
    spent, end = full - drive, first(log.t >= full)
    return [judge(abs(spent - START[gait]) <= 0.05, f"{gait} start", spent, f"{START[gait]} s within 0.05 s", MOVEMENT,
                  log, end, metres=np.hypot(log["x"][end] - log["x"][row - 1], log["y"][end] - log["y"][row - 1]) / 100)]


def stop_time(log: Log, gait):
    """From the frame that sees the key released to rest, less 3% of the set speed."""
    release = log.need("key_release")
    after = log.t >= release - log.frame / 2
    if log.ground_speed[first(after)] < SPEED[gait] * 0.97:
        raise BadLog(f"the hero was not at a full {gait} when the key was released")
    rest = crossing(log.t[after], log.ground_speed[after], SPEED[gait] * 0.03, rising=False)
    if rest is None:
        return [judge(False, f"{gait} stop", None, "comes to rest", MOVEMENT, log, first(after))]
    a, b = first(after), first(log.t >= rest)
    return [judge(abs(rest - release - STOP[gait]) <= 0.05, f"{gait} stop", rest - release,
                  f"{STOP[gait]} s within 0.05 s", MOVEMENT, log, b,
                  metres=np.hypot(log["x"][b] - log["x"][a], log["y"][b] - log["y"][a]) / 100)]


def reverse_time(log: Log, gait):
    """Full speed one way to full speed the other way, measured along the new direction."""
    keys = log.times("key_move")
    if len(keys) < 2:
        raise BadLog("the log has no change of direction")
    after = log.t >= keys[1] - log.frame / 2
    row = first(after)
    before = np.array([log["vx"][row], log["vy"][row]])
    if np.hypot(*before) < SPEED[gait] * 0.97:
        raise BadLog(f"the hero was not at a full {gait} before turning")
    back = -(log["vx"] * before[0] + log["vy"] * before[1]) / np.hypot(*before)
    full = crossing(log.t[after], back[after], SPEED[gait] * 0.97)
    if full is None:
        return [judge(False, f"{gait} reverse", None, "reaches full speed the other way", MOVEMENT, log, row)]
    return [judge(abs(full - keys[1] - REVERSE[gait]) <= 0.05, f"{gait} reverse", full - keys[1],
                  f"{REVERSE[gait]} s within 0.05 s", MOVEMENT, log, first(log.t >= full))]


def foot_contact(log: Log, subject, gaits, turned=0, changes=False):
    """No planted foot slips more than 3 cm over the whole time the clip wants it on the ground, held or not.

    The same reading as T-ENG-48 (ScoreWindow). Slip is measured in any direction from where the sole last came down. A
    step is a sole that goes from the floor to more than 2 cm above it while the clip still plants it. At 2 cm or lower it
    slips, whatever the flags say. No early step is allowed, except where the body has to leave a foot further behind
    than a leg is long: one for each foot in a turn of 90 or 180 degrees, and one for each foot when she starts from a
    stand straight into a flight. The solver has to hold the foot for 90% of the time, 80% in turns. The log also has to
    show what it is named for: the gaits, the turn, the changes.

    The planted time above is what the animation asks for, so it cannot be the only witness. on_the_floor and floor_share
    read the soles alone, by the definition that the engine test shares, see contact.py."""
    shows_its_name(log, gaits, turned, changes)
    feet = [(np.stack([log[foot + axis] for axis in "xyz"], 1), log[f"{side}Score"], log[f"{side}Down"] > 0.5,
             log[f"{side}OutOfReach"] > 0.5, log[f"{side}Floor"]) for side, foot in (("left", "l"), ("right", "r"))]
    if any(np.isnan(score).any() for _, score, *_ in feet):
        return [Result(BLOCKED, f"foot contact {subject}", note="no body is drawn")]
    for _, score, _, _, floor in feet:
        if (blind := (score > 0.5) & np.isnan(floor)).any():
            raise BadLog(f"no floor under a planted foot {spot(log, first(blind))}, {log.t[first(blind)]:.2f} s")
    if min(len(runs(score > 0.5)) for _, score, *_ in feet) < 2:
        return [Result(BLOCKED, f"foot contact {subject}", note="the clips plant a foot fewer than two times")]
    out = [*slip_and_steps(log, subject, feet, early_steps(log, turned)), held_enough(log, subject, feet, turned),
           *on_the_floor(log, subject), *(floor_share_of_turns(log, subject, gaits) if turned or changes else
                                          [one for gait in gaits for one in floor_share(log, subject, gait)])]
    for result in out:
        result.shown = True
    return out + [held_share(log, subject, name, code, feet) for name, code in (("standing", 0), *GAITS.items())
                  if any(((score > 0.5) & (log["gait"] == code)).any() for _, score, *_ in feet)]


def shows_its_name(log, gaits, turned, changes):
    """Raises unless the log has the gaits, the turn and the gait changes that it is named for."""
    show_gaits(log, gaits)
    if turned and abs(np.ptp(np.unwrap(np.radians(log["facing"])))) < math.radians(turned) * 0.95:
        raise BadLog(f"she never turned by {turned} degrees")
    if changes:
        order = log["gait"][log["gait"] > 0]
        seen = {(int(a), int(b)) for a, b in zip(order, order[1:]) if a != b}
        if missing := {(a, b) for a in GAITS.values() for b in GAITS.values() if a != b} - seen:
            raise BadLog(f"{len(missing)} of the six gait changes never happened")


def on_the_floor(log, subject):
    """No sole is dragged along the floor and none sinks into it, planted or not."""
    found = contact.contacts(log)
    middles, brushes = [c for c in found if c.drag is not None], [c for c in found if c.drag is None]
    worst = max(middles, key=lambda c: c.drag, default=None)
    where = min((c.row for c in middles if c.drag > contact.DRAG_CM), default=None)
    note = f"with touch-down and lift-off {max((c.whole for c in middles), default=0):.1f} cm. {len(brushes)} brushes, the " \
           f"longest {max((c.whole for c in brushes), default=0):.1f} cm. {contact.without_floor(log)} frames without a floor"
    if worst and worst.drag > contact.DRAG_CM:
        note = f"{worst.foot} foot {spot(log, worst.row)}. " + note
    depth, foot, row = contact.deepest(log) or (0.0, "", 0)
    return [judge(where is None, f"{subject} drag", worst.drag if worst else 0, "3 cm at most on the floor, planted or not",
                  ANIMATION, log, where, note) if middles else
            Result(BLOCKED, f"{subject} drag", note="no foot was ever on the floor. " + note),
            judge(depth >= -contact.DEEP_CM, f"{subject} depth", depth, "no sole 2 cm or more under its floor", ANIMATION, log,
                  row, "" if depth >= -contact.DEEP_CM else f"{foot} foot {spot(log, row)}")]


def animation_config():
    try:
        return json.loads(ANIMATION_JSON.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise BadLog(f"no planted times in {ANIMATION_JSON.name}: {error!r}") from error


def floor_share(log, subject, gait):
    """How much of a whole stride each foot is on the floor, and how much of it the animation says it plants, against the
    windows of the clip in HeroAnimation.json.

    At least that share less 0.05: a frame at either end is 0.05 of a sprint stride at 1/30 s. At most the share, the two
    edges of a contact and 0.02, so that a foot which glides along all the time is found by its share too. Round a flight
    the stair clip and the flat one follow each other within a stride. There the wider of the two limits holds."""
    _, _, near = surveyed_stairs(log)
    steady_rows, out = contact.settled(log, GAITS[gait]), []
    over = bool(climbs(log))
    for stairs in (False, True):
        rows, count = contact.whole_strides(log, steady_rows & (near == stairs))
        if count < 2:
            if stairs == over:
                out.append(Result(BLOCKED, f"{subject} on the floor",
                                  note=f"fewer than two whole strides at a steady {gait}{' on stairs' if stairs else ''}"))
            continue
        names = [gait.title(), *([f"Stair{way}{gait.title()}" for way in ("Up", "Down")] if stairs else [])]
        rate = (STAIR[GAITS[gait]][1] if stairs else STEPS[gait]) / 2
        limits = {foot: (least - contact.SHARE_SLACK, most + 2 * contact.EDGE_SEC * rate + contact.MORE_SLACK)
                  for foot, (least, most) in contact.clip_shares(animation_config(), names).items()}
        out += share_results(log, f"{subject}, {gait}{' on stairs' if stairs else ''}", rows, limits, f"{count} strides")
    return out


def floor_share_of_turns(log, subject, gaits):
    """No single clip plays through a turn or a change of gait. There only the least of the gaits counts, less 0.10."""
    rows = (log["gait"] > 0) & (log["grounded"] > 0.5) & (log.ground_speed > 20)
    shares = contact.clip_shares(animation_config(), [gait.title() for gait in gaits])
    limits = {foot: (least - contact.TURN_SLACK, 1.0) for foot, (least, _) in shares.items()}
    return share_results(log, subject, rows, limits, f"{rows.sum() * log.frame:.1f} s on the move")


def share_results(log, subject, rows, limits, note):
    """The sole on the floor, then the animation's own planted flag. The flag has no upper limit: held_enough and the slip
    rule already judge all the time that it asks for."""
    out = []
    for what, seen, capped in (("on the floor", {foot: contact.low(log, foot) for foot in limits}, True),
                               ("planted by the animation", {foot: log[f"{foot}Score"] > 0.5 for foot in limits}, False)):
        share = {foot: float(seen[foot][rows].mean()) for foot in limits}
        margin = {foot: min(share[foot] - least, most - share[foot] if capped else 1) for foot, (least, most) in limits.items()}
        foot = min(margin, key=margin.get)
        least, most = limits[foot]
        text = f"{least:.2f} to {most:.2f} of the time" if capped and most < 1 else f"{least:.2f} of the time at least"
        out.append(judge(margin[foot] >= -1e-9, f"{subject} {what}", share[foot], text, ANIMATION, log, first(rows),
                         f"{foot} foot, {note}", **share))
    return out


def early_steps(log, turned):
    """True in the rows where each foot may take its one early step. Nowhere else, also in the same log."""
    rows = np.zeros(len(log), bool)
    if turned:
        keys = log.times("key_move")
        return log.between(keys[1], keys[1] + TURN_STEP_SEC) if len(keys) > 1 else rows
    going = first(log.ground_speed > 1)
    on, _, _ = surveyed_stairs(log)
    entry = first(on >= 0)
    if going is not None and entry is not None and entry >= going:
        way = math.hypot(log["x"][entry] - log["x"][going], log["y"][entry] - log["y"][going])
        if going > 0 and way <= FLIGHT_AHEAD_CM:
            rows[going:entry + round(EASE_SEC / log.frame) + 1] = True
    return rows


def slip_and_steps(log, subject, feet, allowed):
    worst, slipped, steps, extra, late = 0.0, None, [], [], []
    for name, (sole, score, _, _, floor) in zip(("left", "right"), feet):
        low, used = sole[:, 2] - floor <= STEP_CLEAR_CM, 0
        for a, b in runs(score > 0.5):
            if not low[a]:
                late.append(a)
            for c, d in runs(low[a:b + 1]):
                stood = sole[a + c:a + d + 1]
                slip = np.linalg.norm(stood - stood[0], axis=1)
                if slip.max() > 3.0:
                    row = a + c + first(slip > 3.0)
                    slipped = row if slipped is None else min(slipped, row)
                worst = max(worst, float(slip.max()))
                if a + d < b:  # it leaves the floor while the clip still plants it
                    row = a + d + 1
                    steps.append(f"{name} {spot(log, row)}, {log.t[row]:.2f} s")
                    used += bool(allowed[row])
                    if not allowed[row] or used > 1:
                        extra.append(row)
    listed = "; ".join(steps[:6]) + (f"; and {len(steps) - 6} more" if len(steps) > 6 else "")
    return [judge(worst <= 3.0, f"{subject} slip", worst, "3 cm at most while the clip plants the foot", ANIMATION, log,
                  slipped, "" if slipped is None else spot(log, slipped)),
            judge(not extra, f"{subject} early steps", len(steps),
                  "one for each foot at the turn or the first riser" if allowed.any() else "none", ANIMATION, log,
                  min(extra, default=None), listed),
            judge(not late, f"{subject} down in time", len(late), "never in the air when its plant begins", ANIMATION, log,
                  min(late, default=None), "" if not late else spot(log, min(late)))]


def held_enough(log, subject, feet, turned):
    """The solver's own hold, for the worse of the two feet."""
    shares, spells = [], []
    for name, (_, score, down, *_) in zip(("left", "right"), feet):
        asked = score > 0.5
        shares.append((asked & down).sum() / asked.sum())
        spells += [(b - a, a, name) for a, b in runs(asked & ~down)]
    least = HELD_SHARE_TURNING if turned else HELD_SHARE
    longest, row, name = max(spells, default=(0, None, ""))
    ok = min(shares) >= least
    return judge(ok, f"{subject} held", min(shares), f"{least:.0%} of the planted time", ANIMATION, log, row,
                 "" if ok else f"{name} let go longest {spot(log, row)}, for {(longest + 1) * log.frame:.2f} s",
                 left=shares[0], right=shares[1])


def held_share(log, subject, name, code, feet):
    """The same share for one gait, and how the sole stood on the floor. Recorded only, held_enough judges."""
    asked = [(score > 0.5) & (log["gait"] == code) for _, score, *_ in feet]
    loose = [mask & ~down for mask, (_, _, down, *_) in zip(asked, feet)]
    total = sum(mask.sum() for mask in asked)
    share = 1 - sum(mask.sum() for mask in loose) / total
    above = np.concatenate([(sole[:, 2] - floor)[mask] for mask, (sole, *_, floor) in zip(asked, feet)])
    above = above[~np.isnan(above)]
    numbers = {"outOfReach": sum((mask & out).sum() for mask, (*_, out, _) in zip(asked, feet)) / total,
               **({"aboveFloorMean": above.mean(), "aboveFloorMost": above[abs(above).argmax()]} if len(above) else {})}
    note = ""
    if share < 0.95:  # the longest spell says the most about where the leg gave up
        a, b = max((run for mask in loose for run in runs(mask)), key=lambda run: run[1] - run[0])
        note = f"let go longest {spot(log, a)}, for {(b - a + 1) * log.frame:.2f} s"
    return Result(RECORDED, f"{subject} held, {name}", round(float(share), 3), "share of the planted time", ANIMATION,
                  note=note, numbers={key: round(float(value), 3) for key, value in numbers.items()})


def spot(log, row):
    return f"at {log['x'][row]:.0f}, {log['y'][row]:.0f}, {log['z'][row]:.0f}"


def survey(log):
    """Every flight of the city that this log comes near. The log's own `survey`, if a test sets one, stands in for it."""
    if log.survey is None:
        try:
            found = json.loads(FLIGHTS_JSON.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            raise BadLog(f"no survey of the stairs: {error!r}") from error
        (x0, x1), (y0, y1) = ((log[axis].min() - 300, log[axis].max() + 300) for axis in "xy")
        log.survey = [f for f in found if min(f["foot"][0], f["head"][0]) - f["width"] < x1
                      and max(f["foot"][0], f["head"][0]) + f["width"] > x0
                      and min(f["foot"][1], f["head"][1]) - f["width"] < y1
                      and max(f["foot"][1], f["head"][1]) + f["width"] > y0]
    return log.survey


def beside(log, flight):
    """How far she stands along a flight from its first riser, its length, and True where she is level with it."""
    foot, head = np.array(flight["foot"]), np.array(flight["head"])
    run = float(np.hypot(*(head - foot)[:2]))
    ux, uy = (head - foot)[:2] / run
    dx, dy = log["x"] - foot[0], log["y"] - foot[1]
    along, aside = dx * ux + dy * uy, abs(dy * ux - dx * uy)
    level = (aside <= flight["width"] / 2 + 45) & (log["z"] > foot[2] - 45) & (log["z"] < head[2] + 45)
    return along, run, level


def surveyed_stairs(log):
    """For each row: the flight she stands on or -1, the tread along her way in cm, and True where a flight is so near
    that her stride may already or still be changing. By her place in the city and never by her own reading.

    Near: one gait change of 0.30 s before the first riser at her set speed, and half a metre after the last."""
    if getattr(log, "_stairs", None) is None:
        on, tread, near = np.full(len(log), -1), np.zeros(len(log)), np.zeros(len(log), bool)
        ahead = np.maximum(log["setSpeed"] * GAIT_CHANGE_SEC, 50.0)
        for index, flight in enumerate(survey(log)):
            along, run, level = beside(log, flight)
            here = level & (along >= 0) & (along <= run)
            way = (np.array(flight["head"]) - np.array(flight["foot"]))[:2] / run
            moving = np.maximum(log.ground_speed, 1e-6)
            slant = np.maximum(abs(log["vx"] * way[0] + log["vy"] * way[1]) / moving, 0.5)  # up to 60 degrees across it
            slant = np.where(log.ground_speed > 20, slant, 1.0)
            on[here], tread[here] = index, (flight["tread"] / slant)[here]
            near |= level & (along >= -ahead) & (along <= run + ahead)
        log._stairs = on, tread, near
    return log._stairs


def set_speed(log):
    """The speed that the gait asks for here: the flat value, or treads per step x tread depth x steps per second. Where
    the stairs are and how deep their treads, the city survey says. Close to a flight, where her stride changes, the
    surveyed stair speed also holds while she reads stairs."""
    speed = log["setSpeed"].copy()
    on, tread, near = surveyed_stairs(log)
    depth = tread.copy()
    early = near & (on < 0) & (log["stairs"] > 0.5)
    for row in np.flatnonzero(early):
        depth[row] = min((abs(beside_row(log, f, row)), f["tread"]) for f in survey(log))[1]
    for gait, (treads, steps) in STAIR.items():
        flat = SPEED[next(name for name, value in GAITS.items() if value == gait)]
        here = (depth > 0) & (abs(log["setSpeed"] - flat) < 1)
        speed[here] = np.minimum(flat, treads * steps * depth[here])
    return speed


def beside_row(log, flight, row):
    """Level distance from her to the middle of a flight."""
    return math.hypot(log["x"][row] - (flight["foot"][0] + flight["head"][0]) / 2,
                      log["y"][row] - (flight["foot"][1] + flight["head"][1]) / 2)


def riser_ahead(log):
    """For each row: the nearest flight or -1, and how far ahead its first riser is while she comes towards it from below
    or above. Not a number on the flight, past it, or while she stands or leaves. Straight to the riser, not along her way,
    so a slanted approach has a little more room."""
    nearest, best, ahead = np.full(len(log), -1), np.full(len(log), np.inf), np.full(len(log), np.nan)
    for index, flight in enumerate(survey(log)):
        along, run, level = beside(log, flight)
        way = (np.array(flight["head"]) - np.array(flight["foot"]))[:2] / run
        up = log["vx"] * way[0] + log["vy"] * way[1]
        below, above = -flight.get("first", 0.0) - along, along - (run - flight.get("last", 0.0))
        gap = np.maximum(np.maximum(below, above), 0)
        here = level & (gap < best)
        nearest[here], best[here] = index, gap[here]
        ahead[here] = np.where((below > 0) & (up > 1), below, np.where((above > 0) & (up < -1), above, np.nan))[here]
    return nearest, ahead


def misread_stairs(log, subject):
    """She may only read stairs at a flight of the survey, and before it no sooner than her probe is made to look, with one
    joint of the paving taken for the first step.

    Her speed counts as the highest of the last gait change, because she slows down as soon as she reads them. Once a
    reading has begun in reach it may go on. A reading that drops out before the same flight is listed and not failed: a
    longer one than 0.1 s on the flight itself fails in stair_walk."""
    _, _, near = surveyed_stairs(log)
    reads = log["stairs"] > 0.5
    nearest, ahead = riser_ahead(log)
    width = max(1, round(GAIT_CHANGE_SEC / log.frame))
    fastest = np.lib.stride_tricks.sliding_window_view(np.pad(log.ground_speed, (width, 0), "edge"), width + 1).max(1)
    reach = np.clip(fastest * PROBE_AHEAD_SEC, PROBE_LEAST_CM, PROBE_MOST_CM) + JOINT_CM + SURVEY_CM
    wrong, spells = reads & ~near & ~(ahead <= reach), runs(reads)
    for a, b in spells:
        within = first(~(ahead[a:b + 1] > reach[a:b + 1]))
        wrong[a:b + 1 if within is None else a + within] = True
    row = first(wrong)
    early = np.where(wrong & ~np.isnan(ahead), ahead, 0)
    lost = [(c - b - 1, b + 1) for (_, b), (c, _) in zip(spells, spells[1:])
            if nearest[b] == nearest[c] >= 0 and near[b:c + 1].all()]
    note = [] if row is None else [spot(log, row)]
    if early.any():
        worst = int(early.argmax())
        note.append(f"{early[worst]:.1f} cm before the first riser of {survey(log)[nearest[worst]]['name']}, her probe reaches "
                    f"{reach[worst] - JOINT_CM - SURVEY_CM:.1f} and a joint {JOINT_CM:.0f} more")
    if lost:
        note.append(f"the reading drops out {len(lost)} times at one flight, longest {max(lost)[0] * log.frame:.3f} s "
                    f"{spot(log, max(lost)[1])}")
    result = judge(row is None, f"{subject} reads stairs only where they are", wrong.sum() * log.frame,
                   "no sooner than 0.22 s, a joint of 37 cm and 5 cm before a surveyed flight", MOVEMENT, log, row, ". ".join(note),
                   earliest=early.max(), dropsOut=len(lost))
    result.shown = bool(lost)
    return result


def deepest_tread():
    return movement_config("stairMaxTreadCm")[0]


def passes(log, window):
    """[(flight, first row, last row)] for every time she goes over a surveyed flight: a metre of it, or half of a short
    one. Less than that is a corner cut beside the steps."""
    on, _, _ = surveyed_stairs(log)
    deepest, out = deepest_tread(), []
    for index, flight in enumerate(survey(log)):
        if flight["tread"] > deepest:
            continue  # the far side of the south arch: 83 cm treads are walked as level ground
        along, run, _ = beside(log, flight)
        out += [(flight, a, b) for a, b in runs(window & (on == index)) if abs(along[b] - along[a]) > min(100, run / 2)]
    return sorted(out, key=lambda one: one[1])


def allowed_speed(log):
    """The set speed, with the time that the baseline gives her to follow when it rises. Off a stair or a sill it jumps up
    at once, and any change of speed eases over one gait change. So from there the wanted speed climbs in a straight
    line for that time and no longer. It never waits for her: a fall in her own speed counts from its first frame, and
    a set speed that goes down goes down at once."""
    wanted = set_speed(log)
    allowed = wanted.copy()
    begin, low, high = None, 0.0, 0.0
    for row in range(1, len(log)):
        if wanted[row] > wanted[row - 1] + 1:
            begin, low, high = row - 1, allowed[row - 1], wanted[row]
        if begin is not None:
            share = (log.t[row] - log.t[begin]) / GAIT_CHANGE_SEC
            allowed[row] = min(wanted[row], low + (high - low) * share)
            begin = begin if share < 1 else None
    return allowed


def reached(log, gait):
    """True where she really runs at this gait, stairs included. The gait alone only says what the keys ask for."""
    return (abs(log["setSpeed"] - SPEED[gait]) < 1) & (log.ground_speed >= 0.9 * set_speed(log)) & (log["grounded"] > 0.5)


def show_gaits(log, gaits):
    """A log in which she never got going proves nothing about running."""
    if missing := [gait for gait in gaits if not reached(log, gait).any()]:
        raise BadLog(f"she never got up to speed at a {', '.join(missing)}")


def commanded_yaw(log):
    """Where the keys ask her to go, in world degrees. Not a number while none is held."""
    held = (log["forward"] != 0) | (log["right"] != 0)
    return np.where(held, log["camYaw"] + np.degrees(np.arctan2(log["right"], log["forward"])), np.nan)


def commanded_turn(log, seconds):
    """For each row, the most that the command has changed within this time, in degrees."""
    yaw, most = commanded_yaw(log), np.zeros(len(log))
    for back in range(1, round(seconds / log.frame) + 1):
        change = abs(turn(yaw[back:] - yaw[:-back]))
        most[back:] = np.fmax(most[back:], change)
    return most


def allowed_pivots(log, routes):
    """[(first row, last row, corner, seconds)] where the baseline has her plant and drive the other way.

    Two rows of the baseline meet at such a corner: no slow spell on a route, and "a plant and pivot" for a turn of
    pivotMinAngleDeg or more. This is a limit and not an excuse. The route itself has to ask for the angle at that
    corner, and the command in the log has to change by it there. Only the command would not do: she overshoots a corner
    of 109 degrees a little, and the way back to the line is then more than 120. It starts when the command has changed
    that far, lasts for stopping and starting in that gait plus the 50 ms of the start and stop check, and comes once a
    corner. Her facing and her state are not asked."""
    corners = []
    angle, = movement_config("pivotMinAngleDeg")
    spent = {gait: sum(movement_config(f"{gait}StopSec", f"{gait}StartSec")) + 0.05 for gait in SPEED}
    for a, b, c in (three for route in routes for three in zip(route, route[1:], route[2:])):
        into, out = (math.degrees(math.atan2(q[1] - p[1], q[0] - p[0])) for p, q in ((a, b), (b, c)))
        if math.dist(a[:2], b[:2]) and math.dist(b[:2], c[:2]) and abs(turn(out - into)) >= angle:
            corners.append(b)
    if not corners:
        return []
    asked = commanded_turn(log, angle / VIEW_TURN_DEG_PER_SEC + log.frame) >= angle
    out, after = [], 0
    for x, y, *_ in corners:
        here = asked & (np.hypot(log["x"] - x, log["y"] - y) <= CORNER_CM) & (np.arange(len(log)) >= after)
        if here.any():
            begin = first(here)
            gait = min(SPEED, key=lambda name: abs(SPEED[name] - log["setSpeed"][begin]))
            after = min(len(log), begin + math.floor(spent[gait] / log.frame + 1e-6))
            out.append((begin, after - 1, (x, y), spent[gait]))
    return out


def finished(log, what):
    """Every walk in the log reached its end. Otherwise where the first one failed."""
    endings = [e for e in log.events if e["name"] in ("route_done", "route_timeout", "route_stuck")]
    if not endings or len(endings) != len(log.times("route_begin")):
        raise BadLog("the log has no end of the route")
    fell = np.diff(log["rescues"]) > 0
    if fell.any():
        row = first(fell)
        return judge(False, f"{what} completed", None, "never leaves the way", MOVEMENT, log, row,
                     f"fell and was brought back, at {log['x'][row]:.0f}, {log['y'][row]:.0f}, {log['z'][row]:.0f}")
    ending = next((e for e in endings if e["name"] != "route_done"), None)
    if ending is None:
        return judge(True, f"{what} completed", None, "reaches the end", MOVEMENT)
    row = min(len(log) - 1, first(log.t >= ending["t"] - log.frame / 2) or 0)
    held = np.flatnonzero(log["blocker"] >= 0)
    blocker = log.name("blocker", held[-1]) if len(held) else ""
    return judge(False, f"{what} completed", None, "reaches the end", MOVEMENT, log, row, blocker or ending["name"],
                 x=log["x"][row], y=log["y"][row], z=log["z"][row])


def mean_angle(degrees):
    """The middle of a set of directions, on the circle."""
    angles = np.radians(degrees)
    return math.degrees(math.atan2(np.sin(angles).mean(), np.cos(angles).mean()))


def drawn_facing(log: Log, subject, gait=None):
    """The drawn pelvis and feet point along the logged facing. Not in the baselines: the lead asked for it after clips
    arrived turned by 90 degrees. The hips swing with every stride and the feet toe out to both sides, so whole strides
    and the two feet together are compared. A foot counts only while it is held on the ground: in the air it points down
    or backwards, and a level direction means nothing. Left and right weigh the same, however long each is down.
    Limits: 5 degrees for the pelvis and the way she moves, 10 for the feet."""
    mask = steady(log, gait) if gait else (log["phase"] == IDLE) & (log.t > log.t[-1] - 2.0)
    rows = np.flatnonzero(mask)
    wraps = [row for row in rows[1:] if log["stride"][row] < log["stride"][row - 1] - 0.5] if gait else []
    if len(wraps) >= 2:
        rows = np.arange(wraps[0], wraps[-1])
    if len(rows) * log.frame < 0.9:
        raise BadLog("less than a second to read the direction from")
    turned = {name: turn(log[name][rows] - log["facing"][rows]) for name in ("pelvisYaw", "leftFootYaw", "rightFootYaw")}
    if all(np.isnan(values).all() for values in turned.values()):
        return [Result(BLOCKED, f"{subject} drawn direction", note="no body is drawn")]
    down = {"leftFootYaw": log["leftDown"][rows] > 0.5, "rightFootYaw": log["rightDown"][rows] > 0.5}
    if not all(mask.any() for mask in down.values()):
        return [Result(BLOCKED, f"{subject} drawn direction", note="a foot was never held on the ground")]
    # At the end of a plant the foot can stand upright on its toes, and seen from above it then points nowhere. Such
    # frames are left out and counted. More than one in twenty would leave too little to judge.
    none = {name: np.isnan(values) & down.get(name, True) for name, values in turned.items()}
    for name, mask in none.items():
        of = down[name].sum() if name in down else len(rows)
        if mask.sum() > 0.05 * of:
            return [Result(BLOCKED, f"{subject} drawn direction", note=f"{name} has no direction in {mask.sum()} of {of} frames")]
    down = {name: mask & ~none[name] for name, mask in down.items()}
    note = f"{sum(mask.sum() for mask in none.values())} frames without a direction left out" if any(
        mask.any() for mask in none.values()) else ""
    pelvis = mean_angle(turned["pelvisYaw"][~none["pelvisYaw"]])
    left, right = (mean_angle(turned[name][mask]) for name, mask in down.items())
    feet = mean_angle([left, right])
    out = [judge(abs(pelvis) <= 5, f"{subject} pelvis direction", pelvis, "within 5 degrees of her facing", ANIMATION, log,
                 rows[0]),
           judge(abs(feet) <= 10 and max(abs(left), abs(right)) <= 45, f"{subject} feet direction", feet,
                 "within 10 degrees of her facing", ANIMATION, log, rows[0], note, left=left, right=right)]
    if gait:
        way = mean_angle(turn(np.degrees(np.arctan2(log["vy"][rows], log["vx"][rows])) - log["facing"][rows]))
        out.append(judge(abs(way) <= 5, f"{subject} facing along the way", way, "within 5 degrees of her movement",
                         MOVEMENT, log, rows[0]))
    return out


def walks(log):
    """[(begin, end)] of every walk in the log. A door is passed on the way in and again on the way out."""
    out = []
    for begin in log.times("route_begin"):
        ends = [e["t"] for e in log.events if e["name"] in ("route_done", "route_stuck", "route_timeout") and e["t"] >= begin]
        if not ends:
            raise BadLog("the log has no end of the route")
        out.append((begin, min(ends)))
    if not out:
        raise BadLog("the log has no route_begin event")
    return out


def starting(log, begin, wanted):
    """How long after the key she may be slow because she only sets off: the start time of the gait and 0.1 s. It is not
    asked whether she got up to speed. A hero who is held from the first moment never does."""
    row = first(log.t > begin + log.frame / 2)
    if row is None or log.ground_speed[row] >= 0.8 * wanted[row]:
        return begin
    gait = min(SPEED, key=lambda name: abs(SPEED[name] - log["setSpeed"][row]))
    key = log.first("key_move", begin - log.frame / 2)
    pressed = key if key is not None and key <= begin + 2 * log.frame else begin
    return pressed + movement_config(f"{gait}StartSec")[0] + STANDING_START_SEC


def movement_config(*names):
    try:
        config = json.loads(MOVEMENT_JSON.read_text(encoding="utf-8"))
        return [float(config[name]) for name in names]
    except (OSError, ValueError, KeyError) as error:
        raise BadLog(f"no movement settings in {MOVEMENT_JSON.name}: {error!r}") from error


def snagging(log: Log, subject, routes=()):
    """Speed never falls below 80% of the set speed for more than 0.1 s, on every walk of the log, from the moment that
    she has to be under way to the end. When the set speed rises, she has one gait change to follow, see allowed_speed.
    Where the route sends her the other way, she may plant and pivot, see allowed_pivots. At the end of that time she has
    to be at 80% again."""
    wanted, done, slow = allowed_speed(log), finished(log, subject), np.zeros(len(log), bool)
    for begin, end in walks(log):
        window = log.between(begin, end)
        if not (window & (log.ground_speed >= 0.97 * wanted)).any():
            row = first(window) or 0
            return [done, judge(False, f"{subject} speed", log.ground_speed[window].max(initial=0), "reaches the set speed",
                                MOVEMENT, log, row, log.name("blocker", row)), misread_stairs(log, subject)]
        slow |= window & log.between(starting(log, begin, wanted), end) & (log.ground_speed < 0.8 * wanted)
    pivots, late = [], set()
    for begin, last, (x, y), limit in allowed_pivots(log, routes):
        inside = np.flatnonzero(slow[begin:last + 1])
        if not len(inside):
            continue  # she kept her speed, so there is nothing to allow
        slow[begin:last + 1] = False
        if last + 1 < len(log) and slow[last + 1]:
            late.add(last + 1)
        used = (inside[-1] + 1) * log.frame
        pivots.append(Result(RECORDED, f"{subject} pivot", round(float(used), 3), f"{limit:.2f} s at most", MOVEMENT,
                             note=f"pivot at ({x:.0f}, {y:.0f}), {used:.2f} s of {limit:.2f} s allowed"))
    longest, where, note = 0.0, None, ""
    for a, b in runs(slow):
        spent = (b - a + 1) * log.frame
        if (spent > 0.1 + 1e-6 or a in late) and where is None:
            where = a
            names = [log.name("blocker", row) for row in range(a, b + 1) if log["blocker"][row] >= 0]
            note = max(set(names), key=names.count) if names else "nothing in front of the body"
            note += f" at {log['x'][a]:.0f}, {log['y'][a]:.0f}, {log['z'][a]:.0f}"
            note += " while pivoting" if (log["phase"][a:b + 1] == PIVOT).any() else ""
            note += ", still slow at the end of an allowed pivot" if a in late else ""
        longest = max(longest, spent)
    return [done, judge(where is None, f"{subject} slowest spell", longest, "below 80% for 0.1 s at most", MOVEMENT, log,
                        where, note), misread_stairs(log, subject), *pivots]


def furniture(log: Log, subject, at):
    """Pushing for 2 s never lifts the hero onto it. She may stop at the piece or slide past it. What counts is that the
    key was held towards it for 2 s, that she came near, and that she was never on a prop and never lifted beside it.
    Lifted: more than 10 cm above the straight line between the ground where she came near and where she left."""
    start = log.need("key_move")
    push = log.between(start, log.first("key_release", start) or log.t[-1])
    if push.sum() * log.frame < 2.0 - 1e-6:
        return [Result(BLOCKED, f"push {subject}", note="the key was held for less than 2 s")]
    gap = np.hypot(log["x"] - at[0], log["y"] - at[1])
    near = push & (gap <= 110)  # half a piece, her own 34 cm and the way round
    if not near.any():
        return [Result(BLOCKED, f"push {subject}", round(float(gap[push].min()), 1), "within 110 cm",
                       note="she never came near the piece")]
    a, b = first(near), int(np.flatnonzero(near)[-1])
    ends = (a, b) if b < np.flatnonzero(push)[-1] else (a, a)  # she stayed, so only the ground she came from is known
    ground = np.interp(np.arange(len(log)), ends, log["z"][list(ends)]) if ends[0] < ends[1] else log["z"][a]
    lift = np.where(near, log["z"] - ground, 0)
    on = push & (log.surface("floor") == "Furniture")
    bad = on | (lift > 10)
    touched = near & (log.surface("blocker") == "Furniture")
    how = "stood on " + log.name("floor", first(on)) if on.any() else "met it" if touched.any() else "went round it"
    return [judge(not bad.any(), f"push {subject}", lift.max(), "never on it, never lifted by 10 cm", MOVEMENT, log,
                  first(bad), how, nearest=gap[push].min(), touchedSec=touched.sum() * log.frame)]


def smooth(log, values, seconds=0.1):
    """A running mean over 0.1 s, the spell that the snagging rule ignores. One tread edge is not a change of speed."""
    width = max(1, round(seconds / log.frame))
    kernel = np.ones(width)
    return np.convolve(values, kernel, "same") / np.convolve(np.ones(len(values)), kernel, "same")


def walkway(log: Log, subject, stairs=False):
    """Never stuck, never leaves the ground and keeps the set stair speed within 10%."""
    out = [finished(log, subject)]
    window = log.between(log.need("route_begin"), log.t[-1])
    air = window & (log["grounded"] < 0.5)
    out.append(judge(not air.any(), f"{subject} on the ground", air.sum() * log.frame, "0 s in the air", MOVEMENT, log,
                     first(air)))
    if not stairs:
        return out
    return [*out, misread_stairs(log, subject), *stair_walk(log, subject, window)]


def stair_walk(log, subject, window):
    """Every flight she goes over is read as stairs and taken at its set speed, within 10%.

    Which rows count is decided by her place on the surveyed flight, so a reading that comes and goes cannot take them
    away. Changing stride at each end may take the 0.4 s of any gait change. A porch is shorter than two of those. There
    she has to read the steps at all, and go no slower than its stair speed and no faster than on the flat."""
    found = passes(log, window)
    if not found:
        return [judge(False, f"{subject} stairs", None, "goes over a surveyed flight", MOVEMENT, log, first(window))]
    wanted, speed, ease = set_speed(log), smooth(log, log.ground_speed), round(EASE_SEC / log.frame)
    flat, reads = log["setSpeed"], log["stairs"] > 0.5
    unread, off, counted, note = np.zeros(len(log), bool), np.zeros(len(log)), np.zeros(len(log), bool), []
    for flight, a, b in found:
        rows = slice(a + ease, b + 1 - ease)
        if b - a + 1 > 2 * ease:
            off[rows] = abs(speed[rows] / wanted[rows] - 1)
            for c, d in runs(~reads[rows]):  # one bad look is not a flight that ends
                if (d - c + 1) * log.frame > 0.1 + 1e-6:
                    unread[a + ease + c:a + ease + d + 1] = True
        else:
            rows = slice(a, b + 1)
            slow, fast = 1 - speed[rows] / wanted[rows], speed[rows] / flat[rows] - 1
            off[rows] = np.maximum(0, np.maximum(slow, fast))
            unread[a:b + 1] = not reads[max(0, a - ease):b + 1].any()
            note.append(f"{flight['name']} is shorter than two changes of stride")
        counted[rows] = True
    worst, row = worst_row(off, counted), first(unread)
    names = ", ".join(dict.fromkeys(flight["name"] for flight, *_ in found))
    return [judge(row is None, f"{subject} stairs read", unread.sum() * log.frame, "every flight is read as stairs", MOVEMENT,
                  log, row, names if row is None else f"{names}, {spot(log, row)}"),
            judge(off[worst] <= 0.10, f"{subject} stair speed", speed[worst], f"{wanted[worst]:.0f} cm/s within 10%",
                  MOVEMENT, log, first(off > 0.10), "; ".join(dict.fromkeys(note)), flights=len(found))]


def walk_toggle(log: Log, subject, flight=False):
    """Still walking after a door, a flight of stairs and a jump. The last second of the log must be a walk."""
    if len(log.times("key_walk")) != 1:
        raise BadLog("the walk key must be pressed exactly once")
    tail = (log.t > log.t[-1] - 1.0) & (log["forward"] > 0)
    if tail.sum() * log.frame < 0.8:
        raise BadLog("the log does not end with a second of walking")
    if flight and not passes(log, np.ones(len(log), bool)):
        raise BadLog("she never went over a flight of stairs")
    out = finished(log, subject) if log.times("route_begin") else None
    ok = (log["walkOn"][tail] > 0.5) & (abs(log.ground_speed[tail] / SPEED["walk"] - 1) <= 0.03)
    rows = np.flatnonzero(tail)
    result = judge(ok.all(), f"walking after {subject}", log.ground_speed[tail].mean(), "140 cm/s within 3%, still set",
                   MOVEMENT, log, None if ok.all() else int(rows[first(~ok)]))
    return [r for r in (out, result) if r]


def flights_of(log):
    """Every jump: (row of take-off, last airborne row, arc). The arc is a parabola through the airborne frames."""
    out = []
    for row in np.flatnonzero(log["jumpStarted"] > 0.5):
        end = row
        while end + 1 < len(log) and log["grounded"][end + 1] < 0.5:
            end += 1
        out.append((int(row), int(end)))
    return out


def jump(log: Log):
    """Height and air time are within 5% of 55 cm and 0.67 s.

    The air time runs from the press to the moment her feet come back to the level they left, read between two frames.
    Whether she counts as grounded is a question of its own. Her body rests 2.15 cm above the floor and falls that much
    further, about 6.5 ms, and the flag is logged a frame after the landing. So the flag may come at most two frames after
    the frame in which her feet come back, at every frame rate. Counted in frames, because the log knows no time between
    them: back at 0.6700 s is frame 81 at 120 fps, and grounded in frame 83 is two later."""
    jumps = flights_of(log)
    if not jumps:
        raise BadLog("the hero never jumped")
    row, end = jumps[0]
    if row == 0 or end - row < 6 or end + 1 >= len(log):
        raise BadLog("the jump is too short to read")
    press = max((t for t in log.times("key_jump") if t < log.t[row]), default=None)
    if press is None:
        raise BadLog("nobody pressed jump before she left the ground")
    floor = log["z"][row - 1]
    top = row + int(log["z"][row:end + 1].argmax())
    back = feet_back(log, top, end, floor)
    if back is None:
        return [judge(False, "jump air time", None, "comes back to the level she left", MOVEMENT, log, end)]
    flying = (np.arange(len(log)) >= row) & (log.t < back)  # a frame that stands already would bend the arc
    a, b, c = np.polyfit(log.t[flying] - log.t[row], log["z"][flying] - floor, 2)
    if a >= 0:
        return [judge(False, "jump arc", None, "rises and falls", MOVEMENT, log, row)]
    height = c - b * b / (4 * a)
    air, late = back - press, end + 1 - first(log.t >= back - 1e-6)
    shown = [judge(abs(height / 55 - 1) <= 0.05, "jump height", height, "55 cm within 5%", MOVEMENT, log, row,
                   highestFrame=log["z"][row:end + 1].max() - floor),
             judge(abs(air / 0.67 - 1) <= 0.05, "jump air time", air, "0.67 s within 5%, press to feet back", MOVEMENT, log,
                   end),
             judge(late <= 2, "jump grounded flag", late, "2 frames after the feet at most", MOVEMENT, log, end + 1,
                   seconds=log.t[end + 1] - back)]
    for result in shown:
        result.shown = True
    return shown


def feet_back(log, top, end, floor):
    """When her feet come down to this level again. A frame that already stands on the floor hides the moment. Then the
    last frames in the air say when they would have got there, and the standing frame is the latest it can be. She may
    stand up to 1 cm higher than she left, on the next stone. At 1/30 s that frame is often the only one that shows it."""
    t, z = log.t, log["z"]
    for row in range(top + 1, end + 2):
        if z[row] <= floor + (1.0 if row == end + 1 else 1e-6):
            if z[row] < floor - 0.01:
                return float(t[row - 1] + (t[row] - t[row - 1]) * (z[row - 1] - floor) / (z[row - 1] - z[row]))
            a, b, c = np.polyfit(t[row - 3:row] - t[row - 1], z[row - 3:row] - floor, 2)
            fall = (-b - math.sqrt(max(0.0, b * b - 4 * a * c))) / (2 * a) if a < 0 else math.inf
            return float(min(t[row], t[row - 1] + max(0.0, fall)))
    return None


def jump_window(log: Log, kind):
    """Every press inside the early window, 0.15 s before landing, and the late one, 0.10 s after an edge, jumps. The
    windows end there, so a press 0.05 s or more outside must be refused.

    The press and the landing are only known to a frame. Within one frame of the limit either answer is right. Whether a
    window ends where it should is decided at 1/120 s: at 1/30 s one frame is a third of the late window, so there a
    press outside is recorded, and a log without a clear press inside is BLOCKED."""
    limit = {"early": 0.15, "late": 0.10}[kind]
    down, started = log["grounded"] > 0.5, log["jumpStarted"] > 0.5
    out = []
    for press in log.times("key_jump"):
        seen = first(log.t > press + log.frame / 2)  # the frame that reads this key
        if seen is None or seen == 0 or down[seen - 1]:
            continue
        landing = next((row for row in range(seen, len(log)) if down[row] or started[row]), None)
        edge = next(row for row in range(seen - 1, -1, -1) if row == 0 or down[row - 1])
        if kind == "early":
            if landing is None:
                raise BadLog("the hero never landed")
            gap, near = log.t[landing] - press, range(landing, min(len(log), landing + 3))
        else:
            gap, near = press - (log.t[edge] - log.frame), range(seen, min(len(log), seen + 2))
        what = f"jump pressed {gap:.3f} s {'before landing' if kind == 'early' else 'after the edge'}"
        jumped = bool(started[list(near)].any())
        if gap < limit - log.frame:
            out.append(judge(jumped, what, float(jumped), f"jumps within {limit} s", MOVEMENT, log, seen))
        elif gap >= limit + 0.05 - 1e-6 and log.frame < 0.01:
            out.append(judge(not jumped, what, float(jumped), f"refused past {limit} s", MOVEMENT, log, seen))
        else:
            note = "at the limit of the window" if gap <= limit + log.frame else "outside, decided at 1/120 s"
            out.append(Result(RECORDED, what, value=float(jumped), note=note))
    if not any(r.status in (PASS, FAIL) for r in out):
        raise BadLog(f"no press fell clearly inside the {kind} window" + (
            "" if log.frame < 0.01 else f". One frame here is {log.frame:.3f} s, so the window is decided at 1/120 s"))
    return out


def input_delay(log: Log, subject, event="key_move"):
    """Record the time from key press to first visible motion: the body, a sole or the torso."""
    press = log.need(event)
    base = first(log.t >= press - log.frame / 2)
    moved = np.zeros(len(log), bool)
    for names, limit in ((("x", "y", "z"), 0.5), (("lx", "ly", "lz"), 0.5), (("rx", "ry", "rz"), 0.5)):
        moved |= np.linalg.norm(np.stack([log[n] - log[n][base] for n in names]), axis=0) > limit
    moved |= abs(turn(log["torso"] - log["torso"][base])) > 1.0
    moved[:base + 1] = False
    if not moved.any():
        return [judge(False, f"{subject} delay", None, "moves at all", MOVEMENT, log, base)]
    delay = log.t[first(moved)] - press
    return [Result(RECORDED, f"{subject} delay", round(float(delay), 4), "record only at v0.3.0",
                   numbers={"frames": round(delay / log.frame)})]


def water_return(log: Log, water, end, quay, width):
    """AC-007: a drop into water ends with her standing on safe ground under control. Read with these limits, set by the
    lead before any run with them: on her feet within 1 s of touching the water, on level ground, 1.5 m or more from any
    edge (this pier is wide enough for that), within 12 m of where she left the ground, and the held key then moves her
    away from the water. The first version asked for 3 m from the edge she fell off. No document says that."""
    left = first(log["grounded"] < 0.5)
    if left is None:
        raise BadLog("the hero never left the pier")
    wet = first((np.arange(len(log)) >= left) & ((log["z"] <= water) | (log["rescues"] > log["rescues"][left - 1])))
    if wet is None:
        raise BadLog("the hero never touched the water")
    length = math.dist(end[:2], quay[:2])
    ux, uy = (quay[0] - end[0]) / length, (quay[1] - end[1]) / length  # inland
    inland = (log["x"] - end[0]) * ux + (log["y"] - end[1]) * uy
    aside = abs((log["y"] - end[1]) * ux - (log["x"] - end[0]) * uy)
    from_edge = np.where(inland < length, np.minimum(inland, width / 2 - aside), inland - length + 150)
    level = (log["grounded"] > 0.5) & (log["stairs"] < 0.5) & (abs(log["z"] - end[2]) <= 15)
    standing = first((np.arange(len(log)) >= wet) & level)
    if standing is None:
        return [judge(False, "water return", None, "stands on level ground again", MOVEMENT, log, wet)]
    push = log.between(log.need("away"), log.t[-1])
    a, b = first(push), len(log) - 1
    spent = log.t[standing] - log.t[wet]
    way = math.hypot(log["x"][standing] - log["x"][left - 1], log["y"][standing] - log["y"][left - 1])
    moved = inland[b] - inland[a]
    kept = level[a:].all() and log["rescues"][b] == log["rescues"][standing]
    return [judge(spent <= 1.0, "water return, time", spent, "standing within 1 s", MOVEMENT, log, standing),
            judge(from_edge[standing] >= 150, "water return, edge", from_edge[standing], "150 cm or more from any edge",
                  MOVEMENT, log, standing),
            judge(way <= 1200, "water return, way", way, "1200 cm at most from where she fell", MOVEMENT, log, standing),
            judge(moved > 50 and kept, "water return, control", moved, "the held key leads inland, on level ground",
                  MOVEMENT, log, b)]


def fall_lands(log: Log, ground):
    """Decision 4 again: a fall always ends alive, standing, with the keys obeyed."""
    air = log["grounded"] < 0.5
    if not air.any():
        raise BadLog("the hero never fell")
    end = len(log) - 1
    ok = log["grounded"][end] > 0.5 and abs(log["z"][end] - ground) < 60 and log.ground_speed[-10:].max() > 300
    return [judge(ok, "fall", log["z"][end] - ground, "lands on the ground and runs on", MOVEMENT, log, end,
                  airSeconds=air.sum() * log.frame)]


# Camera


def level_distance(log):
    return np.hypot(log["cx"] - log["x"], log["cy"] - log["y"])


def on_screen(aspect, height_above_feet, distance=DISTANCE_CM, side=SIDE_CM, lens=LENS_CM, pitch=PITCH_DEG):
    """Where a point on the hero's axis falls, as fractions of the frame, from the baseline's own framing."""
    a, up = math.radians(pitch), height_above_feet - lens
    depth = distance * math.cos(a) + up * math.sin(a)
    rise = up * math.cos(a) - distance * math.sin(a)
    return 0.5 - side / depth / (2 * HALF_HEIGHT * aspect), 0.5 - rise / depth / (2 * HALF_HEIGHT)


def camera_config(*names):
    try:
        config = json.loads(CAMERA_JSON.read_text(encoding="utf-8"))
        return [config[name] for name in names]
    except (OSError, ValueError, KeyError) as error:
        raise BadLog(f"no camera settings in {CAMERA_JSON.name}: {error!r}") from error


def only_the_first(log, column):
    """Rows in which an older log names clutter at the lens or before her head. It kept only the first piece it met, so
    what stood behind the cabinet is not known."""
    return np.isin(log.surface(column), CLUTTER)


def lens_clear(log):
    """AC-009: never the inside of a wall. Nothing solid may be nearer to the lens than the corner of the picture. Clutter
    may cross that space while the lens passes it, and may not stay there. Two results."""
    solid, unknown = np.isin(log.surface("lensIn"), SOLID), only_the_first(log, "lensIn")
    row = first(solid)
    if row is None and unknown.any():
        walls = Result(BLOCKED, "lens clear of walls", note=f"in {unknown.sum()} frames the log names only the "
                       f"{log.name('lensIn', first(unknown))} at the lens and not what is behind it. Play it again")
    else:
        gap = log["lensGap"][solid] if "lensGap" in log.columns else np.array([])
        nearest = {} if not solid.any() or np.isnan(gap).all() else {"closest": np.nanmin(gap)}  # older logs only name the wall
        note = "" if row is None else log.name("lensIn", row) + "".join(f", {cm:.1f} cm from the lens" for cm in nearest.values())
        walls = judge(row is None, "lens clear of walls", solid.sum(), "0 frames, nothing within 13 cm", CAMERA, log, row, note,
                      **nearest)
    return [walls, clutter_passes(log)]


def clutter_passes(log):
    """Every stretch with clutter nearer to the lens than the corner of the picture, one piece after another counted as
    one. Up to 0.6 s is listed, more fails. Clutter before her head is listed too, for a person to weigh."""
    new = "lensClutter" in log.columns
    column, before = ("lensClutter", "headClutter") if new else ("lensIn", "headHiddenBy")
    found = [((b - a + 1) * log.frame, a, b) for a, b in runs(np.isin(log.surface(column), CLUTTER))]
    found.sort(reverse=True)
    spent, row, _ = found[0] if found else (0.0, None, None)
    listed = "; ".join(f"{log.name(column, a)} for {long:.2f} s at {log.t[a]:.2f} s" for long, a, _ in found[:4])
    listed += f"; and {len(found) - 4} more" if len(found) > 4 else ""
    hidden = max(((b - a + 1) * log.frame for a, b in runs(np.isin(log.surface(before), CLUTTER))), default=0.0)
    result = judge(spent <= CLUTTER_SEC + 1e-6, "clutter at the lens", spent, "0.6 s at most in one stretch", CAMERA, log, row,
                   listed, times=len(found), beforeHerHeadSec=hidden)
    result.shown = bool(found)
    return result


def sight(log, lost, what):
    """The result for rows in which her head is lost. An older log that names only clutter before it proves nothing."""
    row, unknown = first(lost), only_the_first(log, "headHiddenBy")
    if row is None and unknown.any():
        return Result(BLOCKED, what, note=f"in {unknown.sum()} frames the log names only the "
                      f"{log.name('headHiddenBy', first(unknown))} before her head and not what is behind it. Play it again")
    return judge(row is None, what, lost.sum() * log.frame, "0 s out of sight", CAMERA, log, row,
                 "" if row is None else log.name("headHiddenBy", row))


def lens_gap(log):
    """From the lens to the nearest point of her upright axis, which is what the fade goes by."""
    height = log["cz"] - log["z"]
    return np.sqrt(level_distance(log) ** 2 + (height - np.clip(height, 0, HERO_CM)) ** 2)


def outside_her(log):
    """AC-009: never the inside of her head. Within the configured end of the fade nothing of her may be drawn."""
    gone_at, = camera_config("fadeEndCm")
    inside = (lens_gap(log) < gone_at) & (log["opacity"] > 0.05)
    return judge(not inside.any(), "lens never inside her", inside.sum(), "0 frames", CAMERA, log, first(inside))


def head_seen(log):
    """The head or its fade stays visible. A wall in front of the head is never excused. The head may only leave the
    picture while the lens is within the configured fade distance and she really fades there. Lower opacity alone says
    nothing: it once passed a head out of the picture at 0.998."""
    fade_from, = camera_config("fadeStartCm")
    face = log["headY"] + (log["footY"] - log["headY"]) * 10 / HERO_CM  # 10 cm below the crown
    framed = (log["onScreen"] > 0.5) & (log["headX"] > 0) & (log["headX"] < 1) & (face > 0) & (face < 1)
    fading = (lens_gap(log) < fade_from) & (log["opacity"] < 0.999)
    return ~np.isin(log.surface("headHiddenBy"), SOLID) & (framed | fading)


def lens_steps(log):
    """How far the lens moves in each frame, less the part that runs straight in along the pull towards the point it
    orbits. That point lies on her axis between the two configured heights. Moving nearer by a hair excuses only a hair."""
    explore, close = camera_config("explore", "closeFollowHeightCm")
    lens = np.stack([log["cx"], log["cy"], log["cz"]], 1)
    move = np.diff(lens, axis=0)
    best = np.full(len(move), np.inf)
    for height in np.arange(explore["followHeightCm"], close + 1, 2.0):
        inward = np.stack([log["x"], log["y"], log["z"] + height], 1)[1:] - lens[:-1]
        reach = np.linalg.norm(inward, axis=1)
        inward /= np.maximum(reach, 1e-6)[:, None]
        pulled = np.clip((move * inward).sum(1), 0, reach)
        best = np.minimum(best, np.linalg.norm(move - inward * pulled[:, None], axis=1))
    return np.concatenate(([0], best))


def resting_frame(log: Log):
    """Distance within 5 cm, the hero's height and position within 2% of the value worked out for that screen."""
    rest = (log["phase"] == IDLE) & (log.t > log.t[-1] - 1.0)
    if rest.sum() * log.frame < 0.9:
        raise BadLog("the log does not end with a second at rest")
    aspect = log.width / log.height
    (head_x, head_y), (foot_x, foot_y) = on_screen(aspect, HERO_CM), on_screen(aspect, 0)
    screen = f"{log.width}x{log.height}"
    rows = [("distance", log["distance"], DISTANCE_CM, 5.0, "cm"),
            ("hero height", log["footY"] - log["headY"], foot_y - head_y, 0.02 * (foot_y - head_y), "of the frame"),
            ("hero centre", (log["headX"] + log["footX"]) / 2, (head_x + foot_x) / 2, 0.01 * (head_x + foot_x),
             "of the frame")]
    out = []
    for name, values, want, slack, unit in rows:
        off = np.where(rest, abs(values - want), 0)
        worst = worst_row(off, rest)
        out.append(judge(off[worst] <= slack, f"{name} at {screen}", values[worst],
                         f"{want:.3f} {unit} within {slack:.3f}", CAMERA, log, first(off > slack)))
    lost = rest & ~(head_seen(log) & (log["opacity"] >= 0.999))  # the numbers above only say where she would be
    return [*out, sight(log, lost, f"hero in sight at {screen}"), *lens_clear(log)]


def steady_lens(log: Log, gaits=("walk", "jog", "sprint")):
    """The field of view does not change through walk, jog, sprint and stop. Guard is deferred to combat."""
    show_gaits(log, gaits)
    off = abs(log["fov"] - 75.0)
    return [judge(off.max() <= 0.01, "field of view", log["fov"][int(off.argmax())], "75 degrees throughout", CAMERA, log,
                  first(off > 0.01))]


def limit(log: Log):
    """Lens to hero never exceeds 6 m in ordinary play, trailing included. A sprint stands furthest off and a hero who
    stands still proves nothing, so she has to reach the fastest gait that the log asks for."""
    show_gaits(log, [max((name for name in SPEED if (abs(log["setSpeed"] - SPEED[name]) < 1).any()), key=SPEED.get,
                         default="sprint")])
    far = level_distance(log)
    return [judge(far.max() <= 600.0, "lens to hero", far.max(), "600 cm at most", CAMERA, log, first(far > 600.0)),
            *lens_clear(log)]


def view_turn(log):
    """Degrees the view turned in each frame."""
    return np.concatenate(([0], turn(np.diff(log["camYaw"])))), np.concatenate(([0], np.diff(log["camPitch"])))


def hands_off(log: Log):
    """With assists off, the view never turns without look input, for a full city route with stairs. Whether the stairs
    were taken both ways is asked of the walk out and the walk back together, see hands_off_pair."""
    out = [finished(log, "hands-off route")]
    if (abs(log["lookX"]) + abs(log["lookY"])).any():
        raise BadLog("the mouse was used on a hands-off route")
    if not climbs(log):
        raise BadLog("the route went over no stairs")
    yaw, pitch = view_turn(log)
    off = np.maximum(abs(yaw), abs(pitch))
    off[log.t <= log.need("route_begin")] = 0
    return [*out, judge(off.max() <= 0.01, "view without look input", off.max(), "0 degrees a frame", CAMERA, log,
                        first(off > 0.01))]


def climbs(log):
    """How far she went up, or down when negative, on each flight of the survey that she took."""
    return [float(log["z"][b] - log["z"][a]) for _, a, b in passes(log, np.ones(len(log), bool))]


def hands_off_pair(logs):
    """The way out and the way back as the one route the baseline asks for: both walked to the end, stairs up and stairs
    down between them, and no turn of the view without look input in either."""
    out, ways = [], []
    for name, log in logs.items():
        out += [result for result in hands_off(log)]
        ways.append(climbs(log))
        out[-1].what += f", {name}"
    up, down = (any(sign * climb > 0 for way in ways for climb in way) for sign in (1, -1))
    split = any(all(climb > 0 for climb in a) and all(climb < 0 for climb in b) for a in ways for b in ways)
    return [*out, judge(up and down, "stairs both ways", None, "up and down between the two walks", CAMERA,
                        note="one walk up, one walk down" if split else "")]


def mouse_wins(log: Log):
    """Look input stops an automatic turn on the next frame."""
    auto, looked = log["autoTurn"] > 0.5, abs(log["lookX"]) + abs(log["lookY"]) > 0
    rows = [row for row in np.flatnonzero(looked) if row and auto[row - 1] and not looked[row - 1]]
    if not rows:
        raise BadLog("no look input arrived during an automatic turn")
    yaw, _ = view_turn(log)
    extra = abs(yaw - log["lookX"] * log.deg_per_count)
    bad = [row for row in rows if auto[row] or extra[row] > 0.01]
    return [judge(not bad, "mouse stops the turn", max(extra[row] for row in rows), "0 degrees beyond the look input",
                  CAMERA, log, bad[0] if bad else None, turns=len(rows)), *lens_clear(log)]


def pulls_in(log):
    """How often a wall brings the lens nearer by 20 cm or more than it wants to stand."""
    return len(runs((log["pulledIn"] > 0.5) & (log["wantedDistance"] - log["distance"] >= 20.0)))


def same_path(logs: dict[int, Log], pulls=0, passes=0):
    """The path of the camera matches within 2 cm at all three time steps, at the moments they share.

    `pulls` and `passes` are for the walks beside walls: how often the view has to have been pulled in at each time step,
    and how often the lens has to have met a post, by passing it or by being pulled in before it. There she
    touches things herself, and a body that slides along a jamb may end up a little further on at another time step. The
    lens follows her, so a gap that comes with more than 2 cm between her own places says nothing about the camera. It is
    BLOCKED and names her own gap. In the open, without either, it is a failure."""
    if len(logs) < 3:
        raise BadLog(f"needs the same log at three time steps, has {sorted(logs)}")
    for fps, log in logs.items():
        if np.hypot(np.diff(log["x"]), np.diff(log["y"])).sum() < 500:
            raise BadLog(f"she covered less than 5 m at {fps} fps, so the paths say nothing")
        unfinished(log)
        if (found := pulls_in(log)) < pulls:
            raise BadLog(f"the view was pulled in {found} times at {fps} fps and not {pulls}")
        if (found := found + int(clutter_passes(log).numbers["times"])) < passes:
            raise BadLog(f"the lens met the post {found} times at {fps} fps and not {passes}")
    slowest = logs[min(logs)]
    out = []
    for fps, log in sorted(logs.items()):
        if log is slowest:
            continue
        rows = np.searchsorted(log.t, slowest.t - log.frame / 2)
        kept = rows < len(log)
        if kept.mean() < 0.98 or abs(log.t[rows[kept]] - slowest.t[kept]).max() > 1e-3:
            raise BadLog(f"the {fps} fps log does not share its moments with {slowest.fps} fps")
        lens = [np.stack([one[a] for a in ("cx", "cy", "cz")], 1) for one in (slowest, log)]
        body = [np.stack([one[a] for a in "xyz"], 1) for one in (slowest, log)]
        gap = np.linalg.norm(lens[0][kept] - lens[1][rows[kept]], axis=1)
        walked = np.linalg.norm(body[0][kept] - body[1][rows[kept]], axis=1)
        nearer = abs(slowest["distance"][kept] - log["distance"][rows[kept]])
        note = f"her own places differ by {walked.max():.2f} cm, the lens distances by {nearer.max():.2f} cm"
        result = judge(gap.max() <= 2.0, f"camera path {slowest.fps} and {fps} fps", gap.max(), "2 cm at most", CAMERA,
                       slowest, first(gap > 2.0), note, hero=walked.max(), distance=nearer.max(), pulls=pulls_in(log))
        if (pulls or passes) and result.status == FAIL and walked.max() > 2.0:
            touched = sorted({one.name("blocker", row) for one in (slowest, log) for row in np.flatnonzero(one["blocker"] >= 0)})
            result.status, result.note = BLOCKED, f"{note}, {', '.join(touched) or 'nothing named'} in her way"
        result.shown = bool(pulls or passes)
        out.append(result)
    return [*out, *(result for _, log in sorted(logs.items()) for result in lens_clear(log))]


def threshold(log: Log, box):
    """Street to room and back. No solid thing within the picture's near corner, no rain on a lens inside the room."""
    out = [finished(log, "threshold")]
    x0, y0, z0, x1, y1, z1, yaw, px, py = box

    def inside(x, y, z):
        c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        east, south = (x - px) * c + (y - py) * s, -(x - px) * s + (y - py) * c
        return (east > x0) & (east < x1) & (south > y0) & (south < y1) & (z > z0) & (z < z1)

    lens = inside(log["cx"], log["cy"], log["cz"])
    body = inside(log["x"], log["y"], log["z"] + 80)
    if not (body & ~lens).any() or not (lens & ~body).any():
        raise BadLog("the hero and the lens were never on opposite sides of the sill in both directions")
    out += [*lens_clear(log), outside_her(log)]
    wet = lens & (log["lensDry"] < 0.5)
    return [*out, judge(not wet.any(), "no rain indoors", wet.sum(), "0 frames", LEAD, log, first(wet))]


def corner(log: Log, subject, at=None):
    """Back into a corner, then turn fully at 90 degrees a second. The head or its fade stays visible. The lens never
    moves more than 15 cm in a frame except when pulling in. Backing in is half of the check, so every frame of the log is
    judged, from the first step back to the end."""
    begin, end = log.need("turn_begin"), log.need("turn_end")
    turning = log.between(begin, end)
    before = log.between(0, begin)
    if not ((log.ground_speed[before] > 50).any() or (log["blocker"][before] >= 0).any()):
        raise BadLog("she never backed towards the corner")
    yaw, _ = view_turn(log)
    if abs(yaw[turning]).sum() < 355:
        raise BadLog("the view did not turn all the way round")
    out = [sight(log, ~head_seen(log), f"{subject} head or fade"), *lens_clear(log), outside_her(log)]
    row = first(turning)
    stood = {} if at is None else {"bodyFromCorner": math.hypot(log["x"][row] - at[0], log["y"][row] - at[1])}
    jumpy = lens_steps(log)
    return [*out, judge(jumpy.max() <= 15.0, f"{subject} lens step", jumpy.max(), "15 cm a frame at most", CAMERA, log,
                        first(jumpy > 15.0), nearest=level_distance(log).min(), **stood)]


def reversals(values, slack=2.0):
    """Changes between moving out and coming in, ignoring anything under 2 cm."""
    count, direction, extreme = 0, 0, values[0]
    for value in values[1:]:
        if direction >= 0 and value > extreme or direction <= 0 and value < extreme:
            if direction or abs(value - extreme) > slack:
                direction = direction or (1 if value > extreme else -1)
                extreme = value
        elif abs(value - extreme) > slack:
            direction, extreme, count = -direction, value, count + 1
    return count


def pumping(log: Log, subject):
    """Stop and start ten times. The distance reverses no more than once per stop: over one stop and the start that
    follows it, the drawn distance changes direction once at most."""
    stops = log.times("key_release")
    if len(stops) != 10:
        raise BadLog(f"expected ten stops, found {len(stops)}")
    for begin, end in zip(log.times("key_move"), stops):
        if not (log.ground_speed >= 0.8 * log["setSpeed"])[log.between(begin, end)].any():
            raise BadLog(f"she never got going before the stop at {end:.2f} s")
    far = level_distance(log)
    counts = [reversals(far[log.between(a, b)]) for a, b in zip(stops, [*stops[1:], log.t[-1]])]
    worst = int(np.argmax(counts))
    return [judge(max(counts) <= 1, f"{subject} pumping", max(counts), "1 reversal per stop at most", CAMERA, log,
                  first(log.t > stops[worst]), total=sum(counts), swing=np.ptp(far)), *lens_clear(log),
            outside_her(log)]


def framing(log: Log, metres, test_only=False):
    """Evidence for a person to look at. Only says that the picture was taken at the distance it is named for.

    The distance runs along the view, as the baseline states it. At 6 m the camera's own limit counts the way from lens to
    hero, side offset included, and that is what has to be 6 m."""
    frames = [first(log.t >= t - log.frame / 2) for t in log.times("shot")]
    if not frames:
        raise BadLog("the log marks no picture")
    if test_only != (log.test_distance > 0):
        raise BadLog("the camera does not stand where this picture says")
    far = level_distance(log) if test_only else log["distance"]
    worst = max(frames, key=lambda row: abs(far[row] - metres * 100))
    if abs(far[worst] - metres * 100) > 15:
        return [Result(BLOCKED, f"readability at {metres} m", round(float(far[worst]), 1), "within 15 cm",
                       note="the picture was taken at another distance")]
    note = "look at the pictures" + (". Test-only distance, play never stands this far off" if test_only else "")
    return [Result(REVIEW, f"readability at {metres} m", round(float(far[worst]), 1), note=note)]


RULES = {rule.__name__: rule for rule in (
    speed_rhythm, drawn_facing, start_time, stop_time, reverse_time, foot_contact, snagging, furniture, walkway, walk_toggle, jump,
    jump_window, input_delay, water_return, fall_lands, resting_frame, steady_lens, limit, hands_off, mouse_wins, threshold, corner,
    pumping, framing)}
WITH_ROUTES = {"snagging"}  # these also get the points of each walk, from the script that played it
TOGETHER = {"hands_off_pair": hands_off_pair}  # two logs of the same time step
ACROSS = {"same_path": same_path}  # these compare the same log at every time step

DEFERRALS = (
    ("Evade near a wall", "movement-baseline.md", "evade arrives with combat in v0.6.0"),
    ("Deflect", "movement-baseline.md", "deflect arrives with combat in v0.6.0"),
    ("Lock", "camera-baseline.md", "lock-on arrives with combat in v0.6.0"),
    ("Steady lens through guard", "camera-baseline.md", "guard arrives with combat in v0.6.0"),
    ("Readability of a deflection and evade", "both baselines", "both arrive with combat in v0.6.0"),
)


def unfinished(log):
    """Raises when the test itself did not run to its end: a walk cut short, or a moment that never came."""
    ending = next((e for e in log.events if e["name"] in ("route_stuck", "route_timeout", "await_timeout")), None)
    if ending or len(log.times("route_begin")) != len(log.times("route_done")):
        time = ending["t"] if ending else log.t[-1]
        row = min(len(log) - 1, first(log.t >= time - log.frame / 2) or 0)
        name = ending["name"] if ending else "the walk has no end"
        raise BadLog(f"the test did not reach its end: {name} at {time:.2f} s, {spot(log, row)}")


JUDGES_THE_WALK = {"snagging", "walkway", "walk_toggle", "hands_off", "threshold"}  # these fail it themselves


def apply(rule, log, params):
    try:
        if log.test_distance and rule != "framing":
            raise BadLog("the camera stood at a test-only distance")
        if rule not in JUDGES_THE_WALK:  # half a walk may look perfect
            unfinished(log)
        return RULES[rule](log, **params)
    except BadLog as error:
        return [Result(BLOCKED, rule, note=str(error))]
    except Exception as error:  # a fault in one rule must not cost the report of all the others
        return [Result(BLOCKED, rule, owner="playtest", note=f"the rule itself broke: {error!r}")]
