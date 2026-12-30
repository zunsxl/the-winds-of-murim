"""08 · Dumpling cook

The belly keeps the arms wide. The left hand has its place on the sling of the steamers."""
from dataclasses import replace

import moves as m
from body import Reach
from cast.p07 import blend, curved, eating, remade, slower, swapped
from keys import Clip, Track

SIDE = replace(m.HANG, at=(.66, .10, -.93), elbow=(1., -.9, 0.))
S = dict(squat=(0.33, 0.12, 51.44, 72.0, 0.18, 0.12), free='l', hang={'l': SIDE, 'r': SIDE}, seat_ahead=.07, seat_apart=.14)


def round_belly(make, elbow, **shift):
    """A shared move with the hands moved by (out, ahead, up) arm lengths and the elbows held out."""
    return remade(make, lambda t, r: replace(r, at=tuple(a + d for a, d in zip(r.at, shift.get(t, (0., 0., 0.)))), elbow=elbow))


StandUp, StandUpBare = slower(m.StandUp, 60), slower(m.StandUpBare, 60)           # heavy
Eat = eating((1., .3, -.3), bowl=(.16, .20, .06))
Sweep = round_belly(m.Sweep, (1., .3, -.1), l=(.12, .10, .10), r=(.08, .16, 0.))
GestureOut = remade(m.GestureOut, lambda t, r: replace(r, at=(r.at[0] + .10, r.at[1] + .05, r.at[2]), fingers=(r.fingers[0] - .2, *r.fingers[1:]), elbow=(1., -.1, -.8)))


def TakeOff(b, S):
    """The hand reaches the sling knot from outside the belly, then meets the steamers beside the hip and goes down with them."""
    c = curved(swapped(m.TakeOff, lambda t, r: replace(r, at=(.16, .44, -.16), elbow=(1., .2, -.2)) if r.grip == 'hooked' else r),
               ('l', .14, .28, (.10, .02, 0.)))(b, S)
    points, rest = m.own_points(b, 'Load')[0], c.things(b, .5)['ik_hand_gun']
    loop = points[(points @ rest[2, :3]).argmax()]                  # the top of the sling once it stands
    held = lambda k: float(m.ease((k - 28.) / 16.) * m.ease((71. - k) / 14.))           # frames: the hand on the loop
    near = lambda k: float(m.ease((k - 20.) / 20.) * m.ease((57. - k) / 9.))            # the load drawn to the hand, until it stands

    def pose(t):
        out = c.pose(t)
        s = held(t * c.frames)
        if s > 1e-6:
            b.solve(out)
            load = c.things(b, t)['ik_hand_gun']
            out_, back, up = load[:3, :3] @ loop + load[:3, 3] - b.centre
            hand = Reach(at=(out_, -back, up), fingers=(.15, 1., -.25), palm=(0., 0., -1.), elbow=(.9, -.6, .1), space='floor', grip='rest')
            out.hands['l'] = blend(out.hands['l'], hand, s)
        return out

    def things(b, t):
        all_ = c.things(b, t)
        load = all_['ik_hand_gun'].copy()
        load[:3, 3] += near(t * c.frames) * (b.palm_at('l') - load[:3, :3] @ loop - load[:3, 3])
        return {**all_, 'ik_hand_gun': load}
    return replace(c, pose=pose, things=things)


def PickUp(b, S):
    """The bundle rests before the belly, not in it. The shoulders come forward with it, or the upper arms would sink into the chest."""
    c = remade(m.PickUp, lambda t, r: replace(r, at=(r.at[0] + .02, r.at[1] + .14, r.at[2]), elbow=(1., .1, -.5)) if r is m.ROUND[t] else r)(b, S)

    def pose(t):
        out = c.pose(t)
        out.shrug = {k: (0., 12. * float(m.ease((t - .5) / .18))) for k in 'lr'}
        return out
    return replace(c, pose=pose)


def Work(b, S):
    """Turns dumplings in a pan before the belly with the long chopsticks, then lifts one out to see whether it is done."""
    pan = lambda out, ahead, roll: Reach(shift=(out, ahead, -.13), spin=(26., 0., roll), elbow=(1., .1, -.3))
    look = lambda up, tip, roll: Reach(shift=(-.03, .06, up), spin=(tip, 0., roll), elbow=(1., .1, -.3))
    zero = dict(back=(0., 0., 0.), head=(0., 0., 0.), hips=(0., 0., 0.))
    k = Track(1.)
    k.at(0., hands_l=m.keep(S, 'l'), hands_r=m.keep(S, 'r'), **zero)
    k.at(.15, hands_r=pan(.03, .11, 0.), back=(8., 0., 3.), head=(13., 0., 4.), hips=(-.010, -.012, -.004))
    k.at(.23, hands_r=pan(.02, .13, -26.)).at(.31, hands_r=pan(0., .12, 14.))
    k.at(.39, hands_r=pan(-.01, .14, -26.), back=(9., 0., 5.), head=(13., 0., 6.), hips=(-.004, -.014, -.004)).at(.47, hands_r=pan(.02, .13, 14.))
    k.at(.63, hands_r=look(.06, -16., 10.), back=(-2., 0., 2.), head=(-1., 5., 3.), hips=(.012, .006, 0.))
    k.at(.78, hands_r=look(.07, -22., -14.), back=(-3., 0., 2.), head=(3., -4., 3.), hips=(.012, .006, 0.))
    return Clip('Work', 165, k.pose, loop=True)
