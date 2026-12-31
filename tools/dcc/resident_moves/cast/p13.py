"""13 · Teahouse host"""
from dataclasses import replace

import numpy as np

import moves as m
from body import HOLD, HOLD_HIPS, SIDES, SPINE, Reach, euler
from cast.p19 import reaching
from keys import Clip, Track, ease

PALM = {t: replace(m.ON_KNEE, at=(.02, .145, .19)) for t in 'lr'}           # her sleeves and skirt are thick
S = dict(squat=(0.5, 0.07, 64.03, 62.59, 0.09, 0.13), free='l', seat_ahead=.05, bare_lap=PALM)


def level(b, clip, hands='lr', share=1., move=None):
    """Keep what the stance's hands carry as level as in the stance, however the trunk bends. All these hands turn about one middle, as one thing.

    move(t): metres (x, y, z) on top of that.
    """
    middle = np.mean([b.at['hand_' + t] for t in hands], axis=0)
    inner = clip.pose

    def pose(t):
        out = inner(t)
        hips = euler(*out.tilt)
        chest = hips
        for _, part in SPINE:
            chest = euler(*(part * a for a in out.back)) @ chest
        more = (0., 0., 0.) if move is None else move(t)
        for t_ in hands:
            rows = out.hands[t_]
            rows = [(1., rows)] if isinstance(rows, Reach) else rows
            out.hands[t_] = [(w, kept(b, r, hips if r.space == 'hips' else chest, t_, middle, share, more)) for w, r in rows]
        return out
    return replace(clip, pose=pose)


def kept(b, reach, r, t, middle, share, more):
    if reach not in (HOLD, HOLD_HIPS):
        return reach
    yaw = np.degrees(np.arctan2(r[1, 0], r[0, 0]))
    e = m._part(r.T @ m.turn(m.Z, yaw), share)
    x, y, z = e @ (b.at['hand_' + t] - middle) + middle - b.at['hand_' + t] + r.T @ more
    s = SIDES[t]
    pitch, lean, turned = np.degrees((np.arctan2(e[2, 1], e[2, 2]), -np.arcsin(np.clip(e[2, 0], -1., 1.)), np.arctan2(e[1, 0], e[0, 0])))
    return replace(reach, shift=(s * x, -y, z), spin=(pitch, s * lean, s * turned))


def turning(clip, t, via, firm=2):
    """The hand leaves its hold and comes back by way of `via`, so that the palm turns over with the forearm and not all at once.

    firm: 2 only bends the path towards via, 4 all but touches it.
    """
    inner = clip.pose

    def pose(u):
        out = inner(u)
        rows = out.hands[t]
        rows = [(1., rows)] if isinstance(rows, Reach) else rows
        held = [r for _, r in rows if r in (HOLD, HOLD_HIPS)]
        gone = 1. - sum(w for w, r in rows if r in held)
        if held and gone > 1e-6:
            a, c = (1. - gone) ** firm, gone ** firm
            out.hands[t] = [(a, held[0]), (1. - a - c, via)] + [(w * c / gone, r) for w, r in rows if r not in held]
        return out
    return replace(clip, pose=pose)


VIA = Reach(at=(.36, .66, -.42), fingers=(-.30, .95, .05), palm=(-1., -.25, .10), elbow=(.7, -.4, -.8), grip='rest')
CUP = Reach(at=(.135, .905, -.20), fingers=(-.72, .56, -.32), palm=(-.20, .05, -1.), elbow=(.95, -.2, -.5), tool=((1.72, .10, .30), (0., 0., 1.), 0.),
            grip={'index': (26, 30, 14, 1), 'middle': (30, 34, 16, 0), 'ring': (36, 40, 18, 0), 'pinky': (40, 42, 18, -2), 'thumb': (30, 18, 10, 10)})


def Work(b, S):
    """The cup has slipped on the tray. She sets it straight with two fingers, then looks up to the doors and bids the next guest welcome."""
    k = Track(1.)
    over = replace(CUP, at=(.15, .89, -.08))
    k.at(0., hands_l=HOLD, back=(0., 0., 0.), head=(0., 0., 0.), hips=(0., 0., 0.), tilt=(0., 0., 0.))
    k.at(.16, hands_l=over, head=(9., 0., -3.), back=(2., 0., -2.), hips=(-.012, 0., -.002)).at(.24, hands_l=CUP, head=(12., 0., -3.))
    k.at(.31, hands_l=replace(CUP, at=(.105, .925, -.20)), head=(12., 0., -4.)).at(.39, hands_l=CUP).at(.45, hands_l=over, head=(10., 0., -2.), back=(2., 0., -2.))
    k.at(.60, hands_l=HOLD, head=(-3., 0., 3.), hips=(.008, 0., -.001), back=(0., 0., 1.))
    k.at(.70, head=(7., 0., 3.), back=(6., 0., 1.), tilt=(1.5, 0., 0.)).at(.84, head=(-2., 0., 3.), back=(0., 0., 1.), tilt=(0., 0., 0.))
    return level(b, turning(Clip('Work', 150, k.pose, loop=True), 'l', VIA))


def TakeOff(b, S):
    """Both hands lower the tray to a hand's breadth above the ground. Then the fingers slide out to the sides from under it."""
    points = m.own_points(b, 'Right')[0]
    stance = {t: b.stance[b.rig.ids['hand_' + t]] for t in 'lr'}
    rest = m.on_floor(points, stance['r'][:3, :3], b.centre + (-.03, -.45, 0.))
    above = rest.copy()
    above[2, 3] += .055
    goal = {'r': above, 'l': above @ np.linalg.inv(stance['r']) @ stance['l']}

    def beside(t, out, ahead=0., up=0.):
        g = goal[t].copy()
        g[:3, 3] += SIDES[t] * out, -ahead, .25 * out + up
        return Reach(fixed=tuple(g.ravel()), elbow=(.8, -.5, .1))
    low, off, away = ({t: beside(t, out) for t in 'lr'} for out in (0., .03, .09))
    free, down, out = m.bare(S), .44, .56
    zero = dict(hips=(0., 0., 0.), tilt=(0., 0., 0.), back=(0., 0., 0.), head=(0., 0., 0.))
    k = Track().at(0., **zero)
    for t in 'lr':
        # The body goes first, or the arms lock straight. Then the hands pass in front of the skirt, going down and coming up.
        k.at(.10, **{f'hands_{t}': m.keep(S, t)}).at(.32, through=True, **{f'hands_{t}': beside(t, 0., .06, .22)}).at(.38, through=True, **{f'hands_{t}': beside(t, 0., .09, .06)})
        k.at(down, **{f'hands_{t}': low[t]}).at(.5 * (down + out), through=True, **{f'hands_{t}': off[t]})
        k.at(out, **{f'hands_{t}': away[t]}).at(.67, through=True, **{f'hands_{t}': beside(t, .15, .06, .24)}).at(.90, **{f'hands_{t}': m.keep(free, t)})
        k.at(0., **{f'knees_{t}': b.knee[t]}).at(1., **{f'knees_{t}': b.knee[t]})

    def things(b, t):
        sunk = above.copy()
        sunk[2, 3] -= .055 * ease((t - down) / .06)
        return {'ik_hand_r': b.rig.world()[b.rig.ids['hand_r']].copy() if t < down else sunk}
    clip = folded(b, Clip('TakeOff', 82, k.pose, aside=(.5 * down, 1.), carry={'ik_hand_r': 'Right'}, things=things), (0., down - .03), (out + .03, 1.), tilt=(72., 0., 0.), head=(-40., 0., 0.))
    return level(b, clip)


def folded(b, clip, down, up, **more):
    """Bends from the hips where the shared move squats, because a squat pushes the calves out through a skirt.

    down, up: (from, to) shares of the clip in which she goes down and comes up again. more: another tilt or head at the lowest point.
    """
    inner, full = clip.pose, {**dict(hips=(m.over_feet(b), -.02, -.5 * b.leg), tilt=(65., 0., 0.), back=(75., 0., 0.), head=(-25., 0., 0.)), **more}

    def pose(t):
        out = inner(t)
        w = ease((t - down[0]) / (down[1] - down[0])) * (1. - ease((t - up[0]) / (up[1] - up[0])))
        for name, goal in full.items():
            setattr(out, name, tuple((1. - w) * np.array(getattr(out, name)) + w * np.array(goal)))
        for t_ in 'lr' if w > 0. else ():
            out.knees[t_] = tuple((1. - w) * np.array(out.knees[t_]) + w * np.array((.15, 1., .2)))
        return out
    return replace(clip, pose=pose)


def PickUp(b, S):
    return folded(b, m.PickUp(b, S), (.02, .34), (.48, .66))


def clinging(S, clip):
    """Both hands stay with the work, whatever happens."""
    inner = clip.pose
    return replace(clip, pose=lambda t: replace(inner(t), hands={t_: m.keep(S, t_) for t_ in 'lr'}))


def adjusted(clip, **by):
    """The same move with the hands' goals before the chest changed: l=change(reach), r=change(reach)."""
    inner = clip.pose
    changed = lambda q, change: change(q) if q.at is not None and q.space == 'chest' else q

    def pose(t):
        out = inner(t)
        for t_, change in by.items():
            rows = out.hands[t_]
            out.hands[t_] = [(w, changed(q, change)) for w, q in ([(1., rows)] if isinstance(rows, Reach) else rows)]
        return out
    return replace(clip, pose=pose)


def by(*shift):
    """A change for adjusted(): the goal moved by (out, ahead, up)."""
    return lambda q: replace(q, at=tuple(np.add(q.at, shift)))


def Eat(b, S):
    return adjusted(m.Eat(b, S), l=by(.10, .14, .05), r=by(-.10, .14, .05))


def Sweep(b, S):
    return adjusted(m.Sweep(b, S), l=by(.0, .12, .06), r=by(.0, .10, .0))


def _level(name, free=False, both=False, slower=1.):
    def make(b, S):
        c = getattr(m, name)(b, S)
        c = replace(c, frames=round(slower * c.frames))
        return level(b, clinging(S, c) if both else turning(c, 'l', VIA) if free else c)
    return make


globals().update({n: _level(n) for n in ('Loaded', 'Frail', 'Snow', 'SitDown', 'Sit', 'Salute')}, StandUp=_level('StandUp', slower=1.12),
                 **{n: _level(n, free=True) for n in ('DoorPush', 'DoorPull', 'DoorSlide', 'GestureOut')},
                 **{n: _level(n, both=True) for n in ('StumbleF', 'StumbleB', 'StumbleL', 'StumbleR')})


def _farther(make):
    """The open hand passes farther from the chest. Folded that tightly the cuff would come out through the back of the sleeve."""
    return lambda b, S: reaching(make(b, S), 'l', 1.25)


GestureOut = _farther(globals()['GestureOut'])
