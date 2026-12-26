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
FLIGHTS_JSON = Path(__file__).with_name("flights.json")  # every flight of the city, written by survey.py
SOLID = ("Structure", "Door", "Other")
VIEW_TURN_DEG_PER_SEC = 360.0  # how fast the test turns the view, SteerTurnDegPerSec in MurimHeroPlaytest.cpp
CORNER_CM = 200.0              # a command this near to a corner of the route belongs to it
STEP_CLEAR_CM = 2.0        # MurimHeroAnimRuntimeTests.cpp: a sole this far off the floor is lifted, anything lower slides
TURN_STEP_SEC = 1.37       # and the time it gives one turn
FLIGHT_AHEAD_CM = 130.0    # her stride changes this far before a riser at most, AheadMaxCm in MurimHeroStairProbe.cpp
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
    show what it is named for: the gaits, the turn, the changes."""
    show_gaits(log, gaits)
    if turned and abs(np.ptp(np.unwrap(np.radians(log["facing"])))) < math.radians(turned) * 0.95:
        raise BadLog(f"she never turned by {turned} degrees")
    if changes:
        order = log["gait"][log["gait"] > 0]
        seen = {(int(a), int(b)) for a, b in zip(order, order[1:]) if a != b}
        if missing := {(a, b) for a in GAITS.values() for b in GAITS.values() if a != b} - seen:
            raise BadLog(f"{len(missing)} of the six gait changes never happened")
    feet = [(np.stack([log[foot + axis] for axis in "xyz"], 1), log[f"{side}Score"], log[f"{side}Down"] > 0.5,
             log[f"{side}OutOfReach"] > 0.5, log[f"{side}Floor"]) for side, foot in (("left", "l"), ("right", "r"))]
    if any(np.isnan(score).any() for _, score, *_ in feet):
        return [Result(BLOCKED, f"foot contact {subject}", note="no body is drawn")]
    for _, score, _, _, floor in feet:
        if (blind := (score > 0.5) & np.isnan(floor)).any():
            raise BadLog(f"no floor under a planted foot {spot(log, first(blind))}, {log.t[first(blind)]:.2f} s")
    if min(len(runs(score > 0.5)) for _, score, *_ in feet) < 2:
        return [Result(BLOCKED, f"foot contact {subject}", note="the clips plant a foot fewer than two times")]
    out = [*slip_and_steps(log, subject, feet, early_steps(log, turned)), held_enough(log, subject, feet, turned)]
    for result in out:
        result.shown = True
    return out + [held_share(log, subject, name, code, feet) for name, code in (("standing", 0), *GAITS.items())
                  if any(((score > 0.5) & (log["gait"] == code)).any() for _, score, *_ in feet)]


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


def misread_stairs(log, subject):
    """She may only read stairs at a flight of the survey."""
    _, _, near = surveyed_stairs(log)
    wrong = (log["stairs"] > 0.5) & ~near
    row = first(wrong)
    return judge(row is None, f"{subject} reads stairs only where they are", wrong.sum() * log.frame,
                 "0 s away from a surveyed flight", MOVEMENT, log, row, "" if row is None else spot(log, row))


def deepest_tread():
    try:
        return float(json.loads(MOVEMENT_JSON.read_text(encoding="utf-8"))["stairMaxTreadCm"])
    except (OSError, ValueError, KeyError) as error:
        raise BadLog(f"no stair settings in {MOVEMENT_JSON.name}: {error!r}") from error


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


def allowed_pivots(log, route):
    """[(first row, last row, corner, seconds)] where the baseline has her plant and drive the other way.

    Two rows of the baseline meet at such a corner: no slow spell on a route, and "a plant and pivot" for a turn of
    pivotMinAngleDeg or more. This is a limit and not an excuse. The route itself has to ask for the angle at that
    corner, and the command in the log has to change by it there. Only the command would not do: she overshoots a corner
    of 109 degrees a little, and the way back to the line is then more than 120. It starts when the command has changed
    that far, lasts for stopping and starting in that gait plus the 50 ms of the start and stop check, and comes once a
    corner. Her facing and her state are not asked."""
    corners = []
    try:
        config = json.loads(MOVEMENT_JSON.read_text(encoding="utf-8"))
        angle = float(config["pivotMinAngleDeg"])
        spent = {gait: config[f"{gait}StopSec"] + config[f"{gait}StartSec"] + 0.05 for gait in SPEED}
    except (OSError, ValueError, KeyError) as error:
        raise BadLog(f"no pivot settings in {MOVEMENT_JSON.name}: {error!r}") from error
    for a, b, c in zip(route, route[1:], route[2:]):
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
    if any(np.isnan(values).any() for values in turned.values()):
        return [Result(BLOCKED, f"{subject} drawn direction", note="no body is drawn")]
    down = {"leftFootYaw": log["leftDown"][rows] > 0.5, "rightFootYaw": log["rightDown"][rows] > 0.5}
    if not all(mask.any() for mask in down.values()):
        return [Result(BLOCKED, f"{subject} drawn direction", note="a foot was never held on the ground")]
    pelvis = mean_angle(turned["pelvisYaw"])
    left, right = (mean_angle(turned[name][mask]) for name, mask in down.items())
    feet = mean_angle([left, right])
    out = [judge(abs(pelvis) <= 5, f"{subject} pelvis direction", pelvis, "within 5 degrees of her facing", ANIMATION, log,
                 rows[0]),
           judge(abs(feet) <= 10 and max(abs(left), abs(right)) <= 45, f"{subject} feet direction", feet,
                 "within 10 degrees of her facing", ANIMATION, log, rows[0], left=left, right=right)]
    if gait:
        way = mean_angle(turn(np.degrees(np.arctan2(log["vy"][rows], log["vx"][rows])) - log["facing"][rows]))
        out.append(judge(abs(way) <= 5, f"{subject} facing along the way", way, "within 5 degrees of her movement",
                         MOVEMENT, log, rows[0]))
    return out


def snagging(log: Log, subject, route=()):
    """Speed never falls below 80% of the set speed for more than 0.1 s, from first reaching it to the end of the walk.
    When the set speed rises, she has one gait change to follow, see allowed_speed. Where the route sends her the other
    way, she may plant and pivot, see allowed_pivots. At the end of that time she has to be at 80% again."""
    begin = log.need("route_begin")
    end = log.first("route_done", begin) or log.first("route_stuck", begin) or log.first("route_timeout", begin)
    if end is None:
        raise BadLog("the log has no end of the route")
    wanted = allowed_speed(log)
    window = log.between(begin, end)
    reached = window & (log.ground_speed >= 0.97 * wanted)
    done = finished(log, subject)
    if not reached.any():
        row = first(window) or 0
        return [done, judge(False, f"{subject} speed", log.ground_speed[window].max(), "reaches the set speed", MOVEMENT,
                            log, row, log.name("blocker", row)), misread_stairs(log, subject)]
    slow = window & (np.arange(len(log)) >= first(reached)) & (log.ground_speed < 0.8 * wanted)
    pivots, late = [], set()
    for begin, last, (x, y), limit in allowed_pivots(log, route):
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
    last frames in the air say when they would have got there, and the standing frame is the latest it can be."""
    t, z = log.t, log["z"]
    for row in range(top + 1, end + 2):
        if z[row] <= floor + 1e-6:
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


def lens_clear(log, mask=None):
    """AC-009: never the inside of a wall. Nothing solid may be nearer to the lens than the corner of the picture."""
    solid = np.isin(log.surface("lensIn"), SOLID) & (np.ones(len(log), bool) if mask is None else mask)
    row = first(solid)
    return judge(row is None, "lens clear of walls", solid.sum(), "0 frames", CAMERA, log, row,
                 "" if row is None else log.name("lensIn", row))


def lens_gap(log):
    """From the lens to the nearest point of her upright axis, which is what the fade goes by."""
    height = log["cz"] - log["z"]
    return np.sqrt(level_distance(log) ** 2 + (height - np.clip(height, 0, HERO_CM)) ** 2)


def outside_her(log, mask=None):
    """AC-009: never the inside of her head. Within the configured end of the fade nothing of her may be drawn."""
    gone_at, = camera_config("fadeEndCm")
    inside = (lens_gap(log) < gone_at) & (log["opacity"] > 0.05) & (np.ones(len(log), bool) if mask is None else mask)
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
    return [*out, judge(not lost.any(), f"hero in sight at {screen}", lost.sum() * log.frame, "0 s hidden or faded", CAMERA,
                        log, first(lost), log.name("headHiddenBy", first(lost)) if lost.any() else ""), lens_clear(log)]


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
            lens_clear(log)]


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
                  CAMERA, log, bad[0] if bad else None, turns=len(rows)), lens_clear(log)]


def same_path(logs: dict[int, Log]):
    """The path of the camera matches within 2 cm at all three time steps, at the moments they share."""
    if len(logs) < 3:
        raise BadLog(f"needs the same log at three time steps, has {sorted(logs)}")
    for fps, log in logs.items():
        if np.hypot(np.diff(log["x"]), np.diff(log["y"])).sum() < 500:
            raise BadLog(f"she covered less than 5 m at {fps} fps, so the paths say nothing")
        unfinished(log)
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
        out.append(judge(gap.max() <= 2.0, f"camera path {slowest.fps} and {fps} fps", gap.max(), "2 cm at most", CAMERA,
                         slowest, first(gap > 2.0), hero=walked.max()))
    return [*out, *(lens_clear(log) for _, log in sorted(logs.items()))]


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
    out += [lens_clear(log), outside_her(log)]
    wet = lens & (log["lensDry"] < 0.5)
    return [*out, judge(not wet.any(), "no rain indoors", wet.sum(), "0 frames", LEAD, log, first(wet))]


def corner(log: Log, subject, at=None):
    """Back into a corner, then turn fully at 90 degrees a second. The head or its fade stays visible. The lens never
    moves more than 15 cm in a frame except when pulling in."""
    begin, end = log.need("turn_begin"), log.need("turn_end")
    turning = log.between(begin, end)
    before = log.between(0, begin)
    if not ((log.ground_speed[before] > 50).any() or (log["blocker"][before] >= 0).any()):
        raise BadLog("she never backed towards the corner")
    yaw, _ = view_turn(log)
    if abs(yaw[turning]).sum() < 355:
        raise BadLog("the view did not turn all the way round")
    lost = turning & ~head_seen(log)
    out = [judge(not lost.any(), f"{subject} head or fade", lost.sum() * log.frame, "0 s out of sight", CAMERA, log,
                 first(lost), log.name("headHiddenBy", first(lost)) if lost.any() else ""), lens_clear(log, turning),
           outside_her(log, turning)]
    row = first(turning)
    stood = {} if at is None else {"bodyFromCorner": math.hypot(log["x"][row] - at[0], log["y"][row] - at[1])}
    jumpy = np.where(turning, lens_steps(log), 0)
    return [*out, judge(jumpy.max() <= 15.0, f"{subject} lens step", jumpy.max(), "15 cm a frame at most", CAMERA, log,
                        first(jumpy > 15.0), nearest=level_distance(log)[turning].min(), **stood)]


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
                  first(log.t > stops[worst]), total=sum(counts), swing=np.ptp(far)), lens_clear(log),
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
WITH_ROUTE = {"snagging"}  # these also get the points of the route, from the script that played it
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
