"""19 · Pot mender"""
from dataclasses import replace

import numpy as np

import moves as m
from body import HOLD, Reach, turn, unit
from keys import Clip, Track, ease

# His chest leans forward, so the arms hang ahead of it and clear of the padded jacket.
HANG = {t: replace(m.HANG, at=(out, .36, -1.02), elbow=(.6, -1., 0.)) for t, out in (('l', .56), ('r', .60))}
KNEE = {'l': replace(m.ON_KNEE, at=(0., .125, .16)), 'r': replace(m.ON_KNEE, at=(0., .150, .13))}          # on top of the wide trousers
S = dict(squat=(0.43, 0.04, 51.03, 65.65, 0.01, 0.09), free='r', free_grip='own', hang=HANG, bare_lap=KNEE, rest={'l': 'upright', 'r': 'lying'}, rest_at=(.25, .32))


ELBOW = .8, -.6, -.3


def Frail(b, S):
    """He stoops over his work already, so age adds only half."""
    return m.gait(b, S, 'Frail', 46, .55 * S['step'], duty=.70, lift=.028, crouch=.045, lean=6., stoop=(7., 0., 0.), head=(-8., 0., 0.), sway=.020, bounce=.004,
                  twist=2.5, heel=5., toe=13., arm=5., width=.095)


def Sweep(b, S):
    """The broom farther out, clear of the beard and the stiff apron."""
    c = m.Sweep(b, S)
    pose = c.pose

    def out(t):
        now = pose(t)
        for side, by in dict(r=(.06, .22, -.04), l=(.0, .14, .12)).items():
            x, y, z = np.add(now.hands[side].at, by)
            now.hands[side] = replace(now.hands[side], at=(.06 + .55 * (x - .06), y, z))
        return now
    return replace(c, pose=out)


def DoorSlide(b, S):
    """The drill comes off the jar before the hand crosses to the leaf, and goes round it again on the way back."""
    c = m.DoorSlide(b, S)
    pose = c.pose

    def round_jar(t):
        now = pose(t)
        w = np.sin(np.pi * np.clip(min(t, 1. - t) / .28, 0., 1.)) if isinstance(now.hands['r'], list) else 0.
        now.hands['r'] = [(k, replace(r, shift=(.12 * w, -.02 * w, .06 * w)) if r.at is None else r) for k, r in now.hands['r']] if w else now.hands['r']
        return now
    return replace(c, pose=round_jar)


def reaching(c, side, more=1.2):
    """A raised arm reaches out farther. Folded tightly it would come through its own sleeve."""
    pose = c.pose

    def out(t):
        now = pose(t)
        rows = [(1., now.hands[side])] if isinstance(now.hands[side], Reach) else now.hands[side]
        now.hands[side] = [(k, replace(r, at=(.34 + more * (r.at[0] - .34), more * r.at[1], more * r.at[2])) if r.at and r.space == 'chest' else r) for k, r in rows]
        return now
    return replace(c, pose=out)


def GestureOut(b, S): return reaching(m.GestureOut(b, S), 'r')  # noqa: E704
def StumbleF(b, S): return reaching(m.StumbleF(b, S), 'r')      # noqa: E704
def StumbleB(b, S): return reaching(m.StumbleB(b, S), 'r', 1.3)               # noqa: E704
def StumbleL(b, S): return reaching(m.StumbleL(b, S), 'r')      # noqa: E704
def StumbleR(b, S): return reaching(m.StumbleR(b, S), 'r')      # noqa: E704


def PickUp(b, S):
    """His elbows stay lower as the hands go down, for his arms are thick."""
    c = m.PickUp(b, S)
    pose = c.pose

    def tucked(t):
        now = pose(t)
        for side in 'lr':
            rows = [(1., now.hands[side])] if isinstance(now.hands[side], Reach) else now.hands[side]
            now.hands[side] = [(k, replace(r, elbow=ELBOW) if r.space == 'floor' else r) for k, r in rows]
        return now
    return replace(c, pose=tucked)


def late(c, side, begin=0.):
    """A tool goes down after the shoulders, not before them, or the arm would be too short on the way. begin: when that part of the clip starts."""
    pose, down = c.pose, begin + .46 * (1. - begin)

    def after(t):
        now = pose(t)
        rows = now.hands[side]
        if begin < t < down and isinstance(rows, list):
            u = ease(((t - begin) / (down - begin) - .28) / .72)
            rest = next((r for _, r in rows if r.fixed is not None), None)
            now.hands[side] = [(1. - u, HOLD), (u, rest)] if rest else rows
        return now
    return replace(c, pose=after)


def round_by(c, side, begin, end, by, much=.8):
    """Between two times a hand swings out past `by` and comes back, in one curve: round a skirt or a thigh instead of through it."""
    pose = c.pose

    def led(t):
        now = pose(t)
        if begin < t < end:
            w = much * np.sin(np.pi * (t - begin) / (end - begin)) ** 2
            rows = [(1., now.hands[side])] if isinstance(now.hands[side], Reach) else now.hands[side]
            now.hands[side] = [(k * (1. - w), r) for k, r in rows] + [(w, by)]
        return now
    return replace(c, pose=led)


def TakeOff(b, S):
    """The jar stands on its foot, so the hand comes from beneath it to its side on the way down."""
    c = late(m.TakeOff(b, S), 'r')
    pose, things, down = c.pose, c.things, .46
    points = m.own_points(b, 'Left')[0]
    rest = m.on_floor(points, b.stance[b.rig.ids['hand_l']][:3, :3], b.centre + (S['rest_at'][0], -S['rest_at'][1], 0.))
    x, y, z = rest[:3, :3] @ points.mean(axis=0) + rest[:3, 3] - b.centre
    beside = Reach(at=(x + .078, -y, z + .01), fingers=(-.15, 1., -.25), palm=(-1., -.1, -.05), elbow=(1., -.3, .4), space='floor', grip='rest')

    ahead = Reach(at=(.42, .62, -.62), fingers=(-.2, .8, -.6), palm=(-.9, 0., -.3), elbow=(.9, -.3, -.6), grip='easy')     # his arms are too short to fold back over the thighs

    def lowered(t):
        now = pose(t)
        u, off = ease((t / down - .28) / .72), ease((t - .50) / .16)
        if t < down:
            now.hands['l'] = [(1. - u, HOLD), (u, beside)]
            return now
        for side in 'lr':                       # once the things stand, the hands rise in front of him
            rows = [(1., now.hands[side])] if isinstance(now.hands[side], Reach) else now.hands[side]
            low = beside if side == 'l' else None
            now.hands[side] = [(k * (1. - off), low or r) for k, r in rows if r.fixed] + [(k * off, ahead) for k, r in rows if r.fixed] + [(k, r) for k, r in rows if not r.fixed]
        return now

    def stands(b, t):
        out = things(b, t)
        if t < down:
            hand = b.world()[b.rig.ids['hand_l']]
            level = rest.copy()
            level[:3, 3] += b.palm_at('l') - at_rest
            out['ik_hand_l'] = m.between_motions(hand, level, ease(t / down), points)
        else:
            out['ik_hand_l'] = rest
        return out
    b.solve(lowered(down))
    at_rest = b.palm_at('l')
    return round_by(replace(c, pose=lowered, things=stands), 'r', .66, 1., replace(HANG['r'], at=(.86, .44, -.86)), .7)          # up beside the wide jacket


def spun(b, tip, way, angle):
    """The right hand of the stance turned about the drill, whose tip stays where it is."""
    r = turn(way, angle)
    off = (r - np.eye(3)) @ (b.at['hand_r'] - tip)
    yaw, lean, pitch = np.degrees((np.arctan2(r[1, 0], r[0, 0]), np.arcsin(-r[2, 0]), np.arctan2(r[2, 1], r[2, 2])))
    return Reach(shift=(-off[0], -off[1], off[2]), spin=(pitch, -lean, -yaw))


def Work(b, S):
    """Twirls the drill on the crack, lifts it off, turns the jar to the light and goes on."""
    b.solve(m.standing(b, S))
    points = b.rig.skin(*m.own_points(b, 'Right'))
    way = unit(np.linalg.svd(points - points.mean(axis=0), full_matrices=False)[2][0])
    ends = points[(points @ way).argmin()], points[(points @ way).argmax()]
    tip = min(ends, key=lambda p: np.linalg.norm(p - b.palm_at('l')))
    k = Track(1.)
    k.at(0., hands_l=HOLD, back=(0., 0., 0.), head=(0., 0., 0.), hips=(0., 0., 0.))
    k.at(.50, hands_l=HOLD, back=(1.5, 0., 0.), head=(2., 0., 0.), hips=(.004, 0., -.004))
    k.at(.66, hands_l=Reach(shift=(.02, .01, .045), spin=(-8., 10., 14.)), back=(-2., 0., 2.), head=(-3., 5., 6.), hips=(.012, 0., 0.))
    k.at(.76, hands_l=Reach(shift=(.02, .01, .045), spin=(-10., -6., -12.)), back=(-2., 0., 2.), head=(-2., -4., 4.), hips=(.012, 0., 0.))
    off = Track(1.).at(0., hips=(0., 0., 0.)).at(.50, hips=(0., 0., 0.)).at(.60, hips=(1., 0., 0.)).at(.82, hips=(1., 0., 0.)).at(.94, hips=(0., 0., 0.))

    def pose(t):
        out, away = k.pose(t), off.pose(t).hips[0]
        drill = spun(b, tip, way, 13. * np.sin(2 * np.pi * 14 * t) * (1. - away))
        out.hands['r'] = replace(drill, shift=tuple(np.array(drill.shift) + away * np.array((.06, .0, .03))))
        return out
    return Clip('Work', 156, pose, loop=True)
