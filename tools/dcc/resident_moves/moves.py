"""The everyday moves, written once for any build. cast/pNN.py holds what one person does differently.

    moves_of(body) -> {name: Clip}

Goals are in body-relative units (body.Reach), so the same lines fit a tall inspector and a small orchard grower.
Settings (cast/pNN.py, S = {...}) are listed in DEFAULT with their meaning.
"""
from dataclasses import replace
import functools
import importlib
import json
from pathlib import Path

import numpy as np

from body import HOLD, HOLD_FLOOR, HOLD_HIPS, SPINE, Pose, Reach, X, Y, Z, turn, unit
from keys import Clip, Track, ease, frame_motion
from pose_rig import DIGITS, SIDES
from settle import Top

HERE = Path(__file__).resolve().parent
CAST = HERE.parent / 'shuangjin_r2/cast'
SEAT, BED, BOLSTER = .47, .475, .592
RIM = .01                                   # the surfaces lift cloth a little beyond the edge, so that it does not tear there
OWN_LOAD = (1, 2, 6, 7, 8, 13, 17, 20, 21)         # these walk Loaded under what they carry anyway

SQUAT = .56, .17, 32., 50., .5, .11         # what fit_crouch.py looks for: hips down, hips back, tilt, spine, knees out, feet apart

DEFAULT = dict(
    free='l',               # the hand for doors, salutes and showing the way out
    free_grip='open',       # its fingers then. 'own' if it keeps hold of something small
    step=.46,               # metres a planted foot travels back in a walk
    hold='',                # hands that do not swing in a walk
    on_hips='',             # hands of the stance that go with the hips
    pole='',                # the hand with a staff that stands on the ground
    lap=None,               # seated hands: {'l': Reach, 'r': Reach}
    seat_apart=.115,        # half the distance between the feet when seated
    seat_ahead=0.,          # metres the seated feet stand ahead of the stance, so that calves stay clear of a skirt's back
    seat_tilt=-10., seat_back=7.,      # hips rolled back, spine bent forward again
    doze=False,             # sleeps sitting up, because a wide hat cannot lie down
    squat=SQUAT,            # the deep stoop, from fit_crouch.py
    lie=-1.,                # head to the person's right (-1), where the city's beds have the bolster for somebody on the open edge, or left (+1)
    bed_hands={},           # {'l': .04}: hands that lie higher on the belly, in arm lengths, over a thick sash
    rest='lying',           # own tools on the floor: 'lying', 'upright', or one for each hand {'l': ..., 'r': ...}
    rest_at=(.34, .36),     # where they lie: out to the side of their hand, ahead
    rest_load=None,         # rotation (3, 3) of the load on the ground if it does not stand as on the bind pose
    walk_lean=3.,
    hang=None,              # {'l': Reach, 'r': Reach}: free arms that must hang wider than HANG
    bare_lap=None,          # as lap, once load and tools are put away
)

STICKS = ((1.2, .4, .82), (.52, 0., .7), .15)     # chopsticks in the hand: place, direction, to the food end
PEN = {'index': (38, 36, 14, 2), 'middle': (42, 44, 18, 1), 'ring': (48, 54, 24, 0), 'pinky': (52, 56, 24, -1), 'thumb': (-4, 22, 12, 10)}
CUP = {'index': (6, 16, 10, 5), 'middle': (8, 18, 10, 1), 'ring': (10, 20, 12, -3), 'pinky': (14, 22, 12, -8), 'thumb': (10, 0, 4, 8)}


@functools.lru_cache(None)
def settings(i):
    walk = json.loads((CAST / f'{i:02d}/pose.json').read_text(encoding='utf8')).get('clips', {})
    hold = walk.get('walk', {}).get('hold', '')
    out = dict(DEFAULT, step=walk.get('walk', {}).get('step', .46), hold='lr' if hold is True else ''.join(hold or ''),
               on_hips=''.join({*walk.get('walk', {}).get('on_hips', ()), *walk.get('idle', {}).get('on_hips', ())}))
    own = person_module(i)
    out.update(getattr(own, 'S', {}))
    return out


def person_module(i):
    try:
        return importlib.import_module(f'cast.p{i:02d}')
    except ModuleNotFoundError as missing:
        if missing.name not in ('cast', f'cast.p{i:02d}'):
            raise
        return None


def own(b, S, name):
    """A move as this person makes it, for its reverse."""
    return getattr(person_module(b.person.i), name, globals()[name])(b, S)


# ---------------------------------------------------------------- shared pieces

def other(t):
    return 'r' if t == 'l' else 'l'


HANG = Reach(at=(.40, .13, -1.02), fingers=(-.06, .20, -1.), palm=(-1., -.25, 0.), elbow=(.45, -1., 0.), grip='easy')


def bare(S):
    """The settings of somebody whose load and tools stand aside: both arms are free."""
    return dict(S, hold='', on_hips='', pole='', lap=S.get('bare_lap'), free_grip='open', free='r' if S['free'] == 'r' else 'l', _bare=True)


def keep(S, t):
    """The hand while standing: the stance's own, or hanging free once everything is put away."""
    if S.get('_bare'):
        return S['hang'].get(t, HANG) if S['hang'] else HANG
    return HOLD_HIPS if t in S['on_hips'] else HOLD


def drop_for(b, half, spare=.992):
    """How far the hips sink so that a leg reaches a foot half a step away."""
    level = .5 * (b.at['thigh_l'] + b.at['thigh_r'])[2] - .5 * (b.at['foot_l'] + b.at['foot_r'])[2]
    return max(0., level - np.sqrt((spare * b.leg) ** 2 - half ** 2)) + .012


def over_feet(b):
    """The sideways shift that brings the hips from the stance over the middle of the feet."""
    return float(b.centre[0] - .5 * (b.at['thigh_l'] + b.at['thigh_r'])[0])


def stood(b, t, out, ahead):
    """A foot's shift from the stance to a place beside the middle: out to its side, ahead."""
    ankle = b.at['foot_' + t]
    return SIDES[t] * out + b.centre[0] - ankle[0], ahead - (b.centre[1] - ankle[1]), 0.


def breath(t, times=1):
    return .5 - .5 * np.cos(2 * np.pi * times * t)


# ---------------------------------------------------------------- gaits

def gait(b, S, name, frames, step, duty=.6, lift=.07, crouch=0., lean=3., stoop=(0., 0., 0.), head=(0., 0., 0.), sway=.014, bounce=.010,
         twist=4., heel=14., toe=26., arm=13., width=.085, flat=0., hands=None, **clip):
    """A walk on the spot. The planted foot goes back at one speed, so the game can lock it to the ground.

    duty: share of the loop that a foot stands. heel and toe: degrees of the first and last contact. flat: 1 sets the foot down level.
    """
    hips_x, drop = over_feet(b), drop_for(b, .5 * step) + crouch
    hands = hands or {t: keep(S, t) for t in 'lr'}

    def pose(t):
        swing = np.cos(2 * np.pi * t)
        out = Pose(hips=(hips_x + sway * np.sin(2 * np.pi * t), .012, -drop - bounce * np.cos(4 * np.pi * t)), tilt=(.4 * lean, 0., -twist * swing),
                   back=(.6 * lean + stoop[0], stoop[1], stoop[2] + 1.9 * twist * swing), head=(head[0], head[1], head[2] - .7 * twist * swing),
                   hands=dict(hands), lag=(2. * t, 4.))
        for t_, phase in (('l', t), ('r', t + .5)):
            u = phase % 1.
            if u < duty:
                ahead, up, free = step / 2. - step * u / duty, 0., 0.
                pitch = -(1. - flat) * heel * max(0., 1. - u / .1) + toe * max(0., (u - (duty - .2)) / .2) ** 1.5
            else:
                q = (u - duty) / (1. - duty)
                s = q * q * (3. - 2. * q)
                ahead, up, free = -step / 2. + step * s, lift * np.sin(np.pi * q) ** 1.2, .6 * min(1., 4. * q)
                pitch = toe * (1. - s) ** 1.6 - (1. - flat) * heel * s ** 3
            x, y, _ = stood(b, t_, width, ahead)
            out.feet[t_], out.roll[t_], out.free[t_] = (x, y, up), (pitch, 0.), free
            if t_ not in S['hold'] and (hands[t_].at is None or S.get('_bare')) and hands[t_] is not ROUND[t_]:
                out.swing[t_] = -SIDES[t_] * arm * swing, 5. - SIDES[t_] * .4 * arm * swing
        return out
    return Clip(name, frames, pose, loop=True, kind='Gait', cycle=step / duty, plant={'l': [(0., duty)], 'r': [(.5, .5 + duty)]}, **clip)


BUNDLE = (0., .62, -.42)                    # its middle, in chest units
ROUND = {t: Reach(at=(.385, .66, -.52), fingers=(-.62, .78, .06), palm=(-.80, -.45, .35), elbow=(.5, -.35, -1.), grip='rest') for t in 'lr'}


def bundle_between(b, share=1.):
    """The bundle stays level between the palms: at share 0 as it was gripped on the ground, at 1 as it rests in the arms."""
    _, axes, size = b.home('chest', 'l')
    ahead = unit(axes[:, 1] * (1., 1., 0.))
    middle = .5 * (b.palm_at('l') + b.palm_at('r'))
    rest = np.array(BUNDLE) - .5 * (np.array(ROUND['l'].at) + np.array(ROUND['r'].at)) * (0., 1., 1.)
    level = size * (rest[1] * ahead + rest[2] * Z)
    return {'ik_hand_gun': frame_motion(b.rig, 'ik_hand_gun', upright(b, Z, None, ahead), middle + (1. - share) * .035 * Z + share * level)}


def bundle_in_arms(b, t=0.):
    return bundle_between(b)


def Loaded(b, S):
    if b.person.i in OWN_LOAD:
        return gait(b, S, 'Loaded', 36, .92 * S['step'], duty=.64, lift=.055, crouch=.025, lean=9., head=(-5., 0., 0.), sway=.022, bounce=.012, twist=3., arm=8.)
    return gait(b, S, 'Loaded', 36, .92 * S['step'], duty=.64, lift=.055, crouch=.02, lean=-3., sway=.02, twist=2.5, hands=ROUND,
                aside=True, carry={'ik_hand_gun': 'Bundle'}, things=bundle_in_arms)


def Frail(b, S, name='Frail', arm=5., **more):
    return gait(b, S, name, 46, .55 * S['step'], duty=.70, lift=.028, crouch=.045, lean=10., stoop=(17., 0., 0.), head=(-16., 0., 0.), sway=.020, bounce=.004,
                twist=2.5, heel=5., toe=13., arm=arm, width=.095, **more)


LONG = (5, 7, 9, 10, 11, 12, 13, 15, 16, 18, 21, 22, 24)      # skirts and coats to the calf


def Snow(b, S, name='Snow', arm=9., **more):
    """Knees high and feet set down level. Under a long skirt the steps are lower and wider, so that the knees stay inside it."""
    how = dict(step=.84 * S['step'], lift=.10, crouch=0., width=.12) if b.person.i in LONG else dict(step=.88 * S['step'], lift=.15, crouch=.035, width=.105)
    return gait(b, S, name, 42, duty=.62, lean=8., stoop=(3., 0., 0.), head=(3., 0., 0.), sway=.024, bounce=.014, twist=3., toe=20., arm=arm, flat=1., **how, **more)


# ---------------------------------------------------------------- seated

def seat(b, S, top=SEAT):
    """Fit the seated hips once: how far behind and how high the hip joints are, so that the body presses 18 mm into the seat."""
    if not hasattr(b, 'seat_fit'):
        thigh = b.feet['l']['upper']
        back = thigh - .02
        rise, pose = .095, None
        joints = [b.rig.ids[f'{n}_{t}'] for n in ('thigh', 'thigh_twist_01', 'thigh_twist_02') for t in 'lr'] + [b.rig.ids['pelvis']]
        near = [(q, (np.isin(q.ids, joints) * q.w).sum(axis=1) > .6) for q in (b.person.parts['Body'], b.person.parts['Garments'])]
        for _ in range(4):
            b.solve(_sitting(b, S, back, top + rise))
            w = b.world()
            points = np.concatenate([q.posed(w)[mine] for q, mine in near])
            under = []
            for t in 'lr':
                hip = b.rig.posed('thigh_' + t)
                on = (np.linalg.norm(points[:, :2] - hip[:2] + (0., .03), axis=1) < .05) & (points[:, 2] < hip[2]) & (points[:, 2] > hip[2] - .17)
                if on.any():
                    under.append(np.percentile(points[on][:, 2], 10.))
            if not under:
                break
            rise = np.clip(rise + top - .02 - np.mean(under), .05, .15)
        b.seat_fit = back, top + rise, back + .035
    return b.seat_fit


def sitting(b, S, back, high):
    """The seated pose. The same settings give the same pose, so the slow fit of the hands runs once."""
    name = back, high, bool(S.get('_bare')), S['seat_tilt'], S['seat_back']
    known = b.__dict__.setdefault('sat', {})
    if name not in known:
        known[name] = rested(b, S, _sitting(b, S, back, high)) if hasattr(b, 'seat_fit') else _sitting(b, S, back, high)
    found = known[name]
    return replace(found, hands=dict(found.hands), feet=dict(found.feet), roll=dict(found.roll), knees=dict(found.knees), free=dict(found.free),
                   shrug=dict(found.shrug), swing=dict(found.swing))


def _sitting(b, S, back, high):
    hip = .5 * (b.at['thigh_l'] + b.at['thigh_r'])
    out = Pose(hips=(over_feet(b), -back - (b.centre[1] - hip[1]), high - hip[2]), tilt=(S['seat_tilt'], 0., 0.), back=(S['seat_back'], 0., 0.))
    for t in 'lr':
        out.feet[t] = stood(b, t, S['seat_apart'], S['seat_ahead'])
        out.knees[t] = (.18, 1., .35)
        out.hands[t] = lap(S, t)
    return out


SEATED = ('SitDown', 'Sit', 'StandUp', 'Eat', 'SitDownBare', 'SitBare', 'StandUpBare')
ABED = ('LieDown', 'Sleep', 'GetUp')


def top_of(b, name):
    """The seat or bed that a move uses, in the clip's space, or None. Stools are .34 square, plank beds .95 by 2.0."""
    S = settings(b.person.i)
    if name in SEATED:
        _, _, middle = seat(b, S)
        return Top(b.centre[0], b.centre[1] + middle, SEAT, .17 + RIM, .17 + RIM)
    if name in ABED:
        back, _, _ = seat(b, S)
        return Top(b.centre[0] + S['lie'] * bed_shift(b), b.centre[1] + back - .13 + .475, BED, 1. + RIM, .475 + RIM)
    return None


# In `knee` space the axes turn with the thigh: on a seated one `ahead` is up from the thigh and `up` runs back to the hip.
ON_KNEE = Reach(at=(.0, .10, .13), fingers=(-.25, -.05, -1.), palm=(0., -1., -.05), elbow=(.75, -.45, .5), space='knee', grip='rest')


def lap(S, t):
    if S['lap'] and t in S['lap']:
        return S['lap'][t]
    if t == S['pole']:
        return HOLD_FLOOR
    if (t in S['hold'] or t in S['on_hips']) and not S.get('_bare'):
        return keep(S, t)
    return ON_KNEE


def short(b, pose, t):
    """How far a hand is from its goal, in metres."""
    b.solve(pose)
    return b.short['hand_' + t]


def bent(b, pose, t, spare=.955):
    """How straight an arm is: distance from shoulder to wrist as a share of its length, minus the share wanted."""
    b.solve(pose)
    reach = np.linalg.norm(b.rig.posed('hand_' + t) - b.rig.posed('upperarm_' + t)) + b.short['hand_' + t]
    return reach / b.arm - spare


def rested(b, S, pose):
    """Slide a hand on the thigh towards the hip until the elbow is a little bent."""
    for t in 'lr':
        if pose.hands[t] is not ON_KNEE:
            continue
        for back in np.arange(.06, .34, .02):
            pose.hands[t] = replace(ON_KNEE, at=(ON_KNEE.at[0], ON_KNEE.at[1] + .08 * float(back), float(back)))
            if bent(b, pose, t) < 0.:
                break
    return pose


def goals(pose, **more):
    """A Pose as key goals, for Track.at()."""
    out = dict(hips=pose.hips, tilt=pose.tilt, back=pose.back, head=pose.head)
    for t in 'lr':
        out.update({f'{n}_{t}': getattr(pose, n)[t] for n in ('feet', 'roll', 'hands')})
        if pose.knees[t] is not None:
            out[f'knees_{t}'] = pose.knees[t]
    return {**out, **more}


def standing(b, S):
    return Pose(hands={t: keep(S, t) for t in 'lr'})


ABOVE = Reach(at=(.50, .52, -.66), fingers=(-.10, .75, -.60), palm=(-.45, .05, -.90), elbow=(.8, -.6, -.4), grip='easy')


def round_thighs(clip, hands='lr', via=ABOVE):
    """The hands reach the lap in a curve over the rising thighs instead of straight through them."""
    inner = clip.pose

    def pose(t):
        out = inner(t)
        for t_ in hands:
            rows = out.hands[t_]
            if not isinstance(rows, Reach) and len(rows) == 2 and rows[0][1] is not rows[1][1] and any(r.space == 'knee' for _, r in rows):
                bow = 2. * max(rows[0][0], 0.) * max(rows[1][0], 0.)
                out.hands[t_] = [(w * (1. - bow), r) for w, r in rows] + [(bow, via)]
        return out
    return replace(clip, pose=pose)


def SitDown(b, S):
    back, high, _ = seat(b, S)
    end = sitting(b, S, back, high)
    start = standing(b, S)
    k = Track()
    low = np.array(end.hips)
    # The seat is fitted for the settings at hand, so bare and laden sitting share it.
    # Feet first find their place, then the hips go back before they go down, with the chest forward to stay in balance.
    k.at(0., hips=(0., 0., 0.), tilt=(0., 0., 0.), back=(0., 0., 0.), head=(0., 0., 0.))
    k.at(.16, through=True, hips=(.8 * low[0], -.02, -.03), tilt=(4., 0., 0.), back=(5., 0., 0.), head=(6., 0., 0.))
    k.at(.52, through=True, hips=(low[0], .62 * low[1], .42 * low[2]), tilt=(17., 0., 0.), back=(15., 0., 0.), head=(-4., 0., 0.))
    k.at(.80, through=True, hips=tuple(low + (0., .01, .006)), tilt=(5., 0., 0.), back=(13., 0., 0.), head=(-4., 0., 0.))
    k.at(1., hips=tuple(low), tilt=end.tilt, back=end.back, head=end.head)
    for t, (a, c) in dict(l=(.0, .12), r=(.10, .22)).items():
        k.at(a, **{f'feet_{t}': (0., 0., 0.)}).at(.5 * (a + c), through=True, **{f'feet_{t}': tuple(.5 * np.array(end.feet[t]) + (0., 0., .035))})
        k.at(c, **{f'feet_{t}': end.feet[t]})
        k.at(.1, **{f'hands_{t}': start.hands[t]}).at(.92, **{f'hands_{t}': end.hands[t]})
        k.at(0., **{f'knees_{t}': b.knee[t]}).at(.5, **{f'knees_{t}': end.knees[t]})
    plant = {'l': [(.12, 1.)], 'r': [(0., .10), (.22, 1.)]}
    return round_thighs(Clip('SitDown', 54, k.pose, plant=plant))


def StandUp(b, S):
    back, high, _ = seat(b, S)
    end, start = sitting(b, S, back, high), standing(b, S)
    low = np.array(end.hips)
    k = Track()
    k.at(0., hips=tuple(low), tilt=end.tilt, back=end.back, head=end.head)
    k.at(.26, through=True, hips=tuple(low + (0., .035, .0)), tilt=(10., 0., 0.), back=(22., 0., 0.), head=(-12., 0., 0.))
    k.at(.55, through=True, hips=(low[0], .42 * low[1], .42 * low[2]), tilt=(16., 0., 0.), back=(14., 0., 0.), head=(-6., 0., 0.))
    k.at(.84, through=True, hips=(.6 * low[0], -.01, -.025), tilt=(3., 0., 0.), back=(3., 0., 0.), head=(0., 0., 0.))
    k.at(1., hips=(0., 0., 0.), tilt=(0., 0., 0.), back=(0., 0., 0.), head=(0., 0., 0.))
    for t, (a, c) in dict(l=(.76, .87), r=(.87, .98)).items():
        k.at(a, **{f'feet_{t}': end.feet[t]}).at(.5 * (a + c), through=True, **{f'feet_{t}': tuple(.5 * np.array(end.feet[t]) + (0., 0., .035))})
        k.at(c, **{f'feet_{t}': (0., 0., 0.)})
        k.at(.12, **{f'hands_{t}': end.hands[t]}).at(.9, **{f'hands_{t}': start.hands[t]})
        k.at(.5, **{f'knees_{t}': end.knees[t]}).at(1., **{f'knees_{t}': b.knee[t]})
    return round_thighs(Clip('StandUp', 50, k.pose, plant={'l': [(0., .76), (.87, 1.)], 'r': [(0., .87), (.98, 1.)]}))


def Sit(b, S):
    back, high, _ = seat(b, S)

    def pose(t):
        out = sitting(b, S, back, high)
        air, ease_ = breath(t, 2), np.sin(2 * np.pi * t)
        out.back = (S['seat_back'] - 1.2 * air, .8 * ease_, 0.)
        out.head = (1. * air, -.6 * ease_, 2. * ease_)
        out.shrug = {'l': (1. * air, 0.), 'r': (1. * air, 0.)}
        out.lag = (t, .6)
        return out
    return Clip('Sit', 120, pose, loop=True)


def upright(b, up, about, ahead=-Y):
    """Axes of a thing that stands level, its own -Y towards `ahead`."""
    z = unit(up)
    y = -unit(ahead - z * (ahead @ z))
    return np.stack((np.cross(y, z), y, z), axis=1)


def meal(b, t=0.):
    """Bowl on the left hand, chopsticks in the right."""
    w, rig = b.rig.world(), b.rig
    left, right = b.hand['l'], b.hand['r']
    m = w[rig.ids['hand_l']]
    up = unit(.75 * Z + .25 * (m[:3, :3] @ left.palm))
    at = m[:3, :3] @ left.point(1.12, .02, .42) + m[:3, 3] + .026 * up
    n = w[rig.ids['hand_r']]
    place, way, _ = STICKS
    along = n[:3, :3] @ right.direction(*way)
    grip = n[:3, :3] @ right.point(*place) + n[:3, 3]
    return {'ik_hand_l': frame_motion(rig, 'ik_hand_l', upright(b, up, None), at),
            'ik_hand_r': frame_motion(rig, 'ik_hand_r', upright(b, n[:3, :3] @ right.side, None, along), grip)}


def Eat(b, S):
    S = bare(S)
    back, high, _ = seat(b, S)
    base = sitting(b, S, back, high)
    bowl = lambda up: Reach(at=(-.10, .56, -.42 + up), fingers=(-.72, .62, .12), palm=(.0, -.08, 1.), elbow=(.6, -.2, -1.), grip=CUP)
    at_bowl = lambda x, y: Reach(at=(.10 + x, .56 + y, -.33), fingers=(-.86, .49, -.10), palm=(-.20, -.53, -.82), elbow=(1., -.1, -.4), grip=PEN, tool=STICKS)
    at_lips = Reach(at=(.004, .012, -.004), fingers=(-.80, -.16, .34), palm=(-.35, -.86, -.12), elbow=(1., .15, -.75), space='mouth', grip=PEN, tool=STICKS)
    k = Track(1.)
    k.at(0., hands_r=at_bowl(0., 0.), hands_l=bowl(0.), head=(13., 0., 3.), back=(S['seat_back'] + 5., 0., 0.))
    k.at(.07, hands_r=at_bowl(.03, .02)).at(.14, hands_r=at_bowl(-.02, 0.))
    k.at(.34, hands_r=at_lips, hands_l=bowl(.06), head=(8., 0., 1.), back=(S['seat_back'] + 8., 0., 0.))
    k.at(.42, hands_r=at_lips, hands_l=bowl(.06), head=(6., 0., 1.), back=(S['seat_back'] + 7., 0., 0.))
    k.at(.64, hands_r=at_bowl(0., 0.), hands_l=bowl(0.), head=(5., 0., 0.), back=(S['seat_back'] + 3., 0., 0.))

    def pose(t):
        out = k.pose(t)
        out.hips, out.tilt, out.feet, out.knees = base.hips, base.tilt, base.feet, base.knees
        chew = np.sin(2 * np.pi * 9 * t) * (.45 < t < .8)
        out.head = (out.head[0] + .5 * chew, out.head[1], out.head[2])
        out.lag = (t, .5)
        return out
    return Clip('Eat', 126, pose, loop=True, aside=True, carry={'ik_hand_l': 'Bowl', 'ik_hand_r': 'Chopsticks'}, things=meal)


# ---------------------------------------------------------------- lying

def lying(b, S):
    """On the back, hands on the belly, before the figure is laid down: standing straight on air. The coat hangs as it does
    on somebody who stands, so nothing opens.
    """
    out = Pose(square=1., back=(getattr(b, 'bed_back', 0.), 0., 0.), head=(getattr(b, 'bed_neck', 12.), 0., 0.))
    for t in 'lr':
        out.hands[t] = Reach(at=(.12 if t == 'l' else .02, getattr(b, 'bed_hands', {}).get(t, .34), -.62 if t == 'l' else -.80), fingers=(-1., .06, -.18), palm=(0., -1., 0.), elbow=(1., -.5, -.35), grip='rest')
        out.knees[t] = (0., 0., 1.)
    return out


def abed(b, S, t, out=.105, up=0.):
    """A foot on the bed, toes up: its goals as (shift, roll) in the world. The feet point away from the pillow."""
    f, away, yaw = b.feet[t], -S['lie'], -S['lie'] * 90.
    pitch = -56.                    # toes up, as loose as in sleep
    _, _, ankle, _ = f['points']
    ahead = turn(Z, yaw) @ f['ahead']
    heel = (ankle - f['heel'] * ahead) * (1., 1., 0.)
    from_heel = turn(np.cross(ahead, (0., 0., -1.)), pitch) @ (ankle - heel)
    hip = bed_hip(b, S)
    high = BED - .008 + up + from_heel[2]
    side = SIDES[t] * away * out
    long = np.sqrt((.975 * b.leg) ** 2 - (high - hip[2]) ** 2 - (out - .09) ** 2)
    goal = np.array((hip[0] + away * long, hip[1] + side, high)) - from_heel
    return (float(goal[0] - heel[0]), float(heel[1] - goal[1]), float(goal[2])), (pitch, yaw)


def bed_hip(b, S):
    """Where the middle of the hip joints lies in bed: over the middle line of the mattress."""
    back, _, _ = seat(b, S)
    return np.array((b.centre[0], b.centre[1] + back + .30, getattr(b, 'bed_fit', BED + .10)))


def bed(b, S):
    """Fit the lying figure: hips and shoulders press 20 mm into the mattress, the head rests on the bolster."""
    if hasattr(b, 'bed_fit'):
        return
    b.bed_fit, b.bed_back, b.bed_neck = BED + .10, 0., 10.
    skin, coat = b.person.parts['Body'], b.person.parts['Garments']

    def low(names, joint=None, over=None):
        """The lowest point over these joints within a hand's width of one joint, or of a place along the bed. That strip
        carries, not a hem or a cape that spreads farther out. A coat may hang 1 cm lower than the back in it.
        """
        w = b.world()
        x = b.rig.posed(joint)[0] if over is None else over
        found = []
        for q, loose in ((skin, 0.), (coat, .01)):
            points = q.posed(w)[(np.isin(q.ids, [b.rig.ids[n] for n in names]) * q.w).sum(axis=1) > .7]
            points = points[(abs(points[:, 0] - x) < .07) & (abs(points[:, 1] - b.rig.posed('pelvis')[1]) < .11)]
            if len(points) > 30:
                found.append(float(np.percentile(points[:, 2], 4.)) + loose)
        return min(found, default=BOLSTER if over is not None else BED + .05)
    trunk = np.linalg.norm(b.at['spine_05'] - b.at['pelvis'])
    for _ in range(6):
        b.solve(asleep(b, S))
        b.bed_fit += .8 * (BED - .02 - low(('pelvis', 'spine_01'), 'pelvis'))
        b.bed_back += .8 * np.degrees((BED - .02 - low(('spine_03', 'spine_04', 'spine_05'), 'spine_04')) / trunk)
        b.bed_back = float(np.clip(b.bed_back, -16., 16.))
    pillow = b.centre[0] + S['lie'] * (bed_shift(b) + .82)
    for b.bed_neck in np.arange(-20., 50., 2.):          # the neck bends forward until the head presses into the bolster
        b.solve(asleep(b, S))
        if low(('head', 'neck_02'), over=pillow) > BOLSTER - .02:
            break
    from scipy.spatial import cKDTree
    b.bed_hands = {}
    for t in 'lr':                          # each hand comes down until it touches the belly
        fingers = [b.rig.ids[n] for n in b.names if n.endswith('_' + t) and n.split('_')[0] in ('hand', *DIGITS)]
        mine = np.flatnonzero((np.isin(skin.ids, fingers) * skin.w).sum(axis=1) > .8)[::3]
        trunk_of = [(q, np.flatnonzero((np.isin(q.ids, [b.rig.ids[n] for n in ('pelvis', *(n for n, _ in SPINE))]) * q.w).sum(axis=1) > .5)[::3]) for q in (skin, coat)]
        for ahead in np.arange(.62, .14, -.02):
            b.bed_hands[t] = float(ahead)
            b.solve(asleep(b, S))
            tree = cKDTree(np.concatenate([b.rig.skin(q.v[k], q.ids[k], q.w[k]) for q, k in trunk_of]))
            if tree.query(b.rig.skin(skin.v[mine], skin.ids[mine], skin.w[mine]))[0].min() < .012:
                break
        b.bed_hands[t] += S['bed_hands'].get(t, 0.)


def bed_shift(b):
    """How far the middle of the bed lies from the person, towards the pillow. The skull meets the bolster .82 from the
    middle. For a tall cap or knot the person lies up to 6 cm lower, so that it stays clear of the board at .97.
    """
    q = b.person.parts['Body']
    skull = q.posed(b.stance)[(np.isin(q.ids, b.rig.ids['head']) * q.w).sum(axis=1) > .9]
    hip = .5 * (b.at['thigh_l'] + b.at['thigh_r'])[2]
    good = b.lips[2] + .04 - hip - .82
    return float(np.clip(skull[:, 2].max() - hip - .955, good, good + .06))


def asleep(b, S):
    out, hip = lying(b, S), .5 * (b.at['thigh_l'] + b.at['thigh_r'])
    to = bed_hip(b, S)
    out.lay = -S['lie'] * 90., -90., (float(to[0] - hip[0]), float(hip[1] - to[1]), float(to[2] - hip[2]))
    for t in 'lr':
        out.feet[t], out.roll[t] = abed(b, S, t)
    return out


def Sleep(b, S):
    if S['doze']:
        return doze(b, S)
    bed(b, S)

    def pose(t):
        out, air = asleep(b, S), breath(t, 2)
        out.back = (out.back[0] - 1.2 * air, 0., 0.)
        out.shrug = {'l': (1.2 * air, 0.), 'r': (1.2 * air, 0.)}
        return out
    return Clip('Sleep', 150, pose, loop=True, aside=True, plant={'l': [], 'r': []})


def LieDown(b, S):
    """From the edge of the bed: legs up and round in one swing, then back on the pillow."""
    if S['doze']:
        return replace(SitDown(b, bare(S)), aside=True)
    bed(b, S)
    back, high, _ = seat(b, S)
    end, flat = sitting(b, bare(S), back, high), asleep(b, S)
    hip = .5 * (b.at['thigh_l'] + b.at['thigh_r'])
    sat = np.array((hip[0] + end.hips[0], hip[1] - end.hips[1], hip[2] + end.hips[2]))
    to, away = bed_hip(b, S), -S['lie']
    go = lambda x, y, z: (float(x), float(-y), float(z))
    k = Track()
    start = goals(end, lay=(0., 0., (0., 0., 0.)), square=0.)
    k.at(0., **{n: v for n, v in start.items() if not n.startswith(('feet', 'roll', 'knees'))})
    across = to - sat
    k.at(.10, lay=(0., 0., (0., 0., 0.)))
    k.at(.30, through=True, lay=(away * 32., -20., go(.1 * across[0], .30 * across[1], .01)))
    k.at(.52, lay=(away * 90., -24., go(across[0], across[1], .01)))
    k.at(.94, lay=(away * 90., -90., go(*across)))
    k.at(.52, tilt=end.tilt, hips=end.hips, back=(end.back[0] + 14., 0., 0.), head=(6., 0., 0.), square=.5)
    k.at(.94, tilt=(0., 0., 0.), back=flat.back, square=1.).at(.97, head=flat.head)
    lead = 'l' if away > 0. else 'r'                    # the leg nearer to the foot of the bed goes first
    for t in 'lr':
        late = 0. if t == lead else .05
        lies_, roll = abed(b, S, t)
        over, _ = abed(b, S, t, out=.15, up=.10)
        k.at(0., **{f'feet_{t}': end.feet[t], f'roll_{t}': (0., 0.), f'knees_{t}': end.knees[t]})
        k.at(.08 + late, **{f'feet_{t}': end.feet[t], f'roll_{t}': (0., 0.), f'knees_{t}': end.knees[t]})
        swing = .55 * np.array(end.feet[t]) + .45 * np.array(over) + (0., .30, .15)
        k.at(.27 + late, through=True, **{f'feet_{t}': tuple(swing), f'roll_{t}': (-30., away * 34.), f'knees_{t}': (0., .5, 1.)})
        k.at(.44 + late, through=True, **{f'feet_{t}': over, f'roll_{t}': (-60., away * 80.), f'knees_{t}': (0., 0., 1.)})
        k.at(.55 + late, **{f'feet_{t}': lies_, f'roll_{t}': roll})
        # The arms balance beside the body while the legs swing, then the hands come round to the belly.
        edge = Reach(at=(.56, .02, -.80), fingers=(.25, .35, -1.), palm=(-.6, -.3, -.5), elbow=(.6, -1., 0.), grip='rest')
        k.at(0., **{f'hands_{t}': end.hands[t]}).at(.20, **{f'hands_{t}': edge}).at(.54, **{f'hands_{t}': edge})
        k.at(.74, through=True, **{f'hands_{t}': Reach(at=(.44, .32, -.72), fingers=(-.5, .6, -.6), palm=(-.6, -.6, -.4), elbow=(.8, -.6, -.4), grip='rest')})
        k.at(.93, **{f'hands_{t}': flat.hands[t]})
    return Clip('LieDown', 132, k.pose, aside=True, plant={lead: [(0., .08)], other(lead): [(0., .13)]})


def swept(b, S, clip, high=.05, apart=.10):
    """The legs go round nearly straight, just over the mattress, and only bend over the edge. With raised knees one looks up into a long robe."""
    inner, hip = clip.pose, .5 * (b.at['thigh_l'] + b.at['thigh_r'])
    back, up, _ = seat(b, S)
    end, toes = sitting(b, bare(S), back, up), -56.
    lead = 'l' if S['lie'] < 0. else 'r'

    def beside(t_, middle, yaw, over):
        """The goal of a foot that points along the leg, at this height over the bed."""
        f = b.feet[t_]
        ankle, ahead = f['points'][2], turn(Z, yaw) @ f['ahead']
        heel = (ankle - f['heel'] * ahead) * (1., 1., 0.)
        from_heel = turn(np.cross(ahead, (0., 0., -1.)), toes) @ (ankle - heel)
        level = BED - .008 + over + from_heel[2]
        long = np.sqrt((.965 * b.leg) ** 2 - (level - middle[2]) ** 2 - (apart - .09) ** 2)
        goal = middle * (1., 1., 0.) + turn(Z, yaw) @ (SIDES[t_] * apart, -long, 0.) + (0., 0., level) - from_heel
        return np.array((goal[0] - heel[0], heel[1] - goal[1], goal[2]))

    def pose(t):
        out = inner(t)
        yaw, _, (x, ahead, rise) = out.lay
        middle = hip + (out.hips[0] + x, -out.hips[1] - ahead, out.hips[2] + rise)
        for t_ in 'lr':
            late = 0. if t_ == lead else .05
            on, off = ease((t - .10 - late) / .18), ease((t - .50 - late) / .08)
            if t <= .08 + late or off >= 1.:
                continue
            there = beside(t_, middle, yaw, high)
            share = np.array((on, on, ease((t - .08 - late) / .15)))                  # up first, or the sole would brush the floor
            way = (1. - share) * np.array(end.feet[t_]) + share * there + (0., .10 * np.sin(np.pi * on), 0.)
            out.feet[t_] = tuple((1. - off) * way + off * np.array(out.feet[t_]))
            out.roll[t_] = tuple((1. - off) * np.array((on * toes, on * yaw)) + off * np.array(out.roll[t_]))
            out.knees[t_] = (.18 * (1. - on), 1. - on, .35 + .65 * on)
        return out
    return replace(clip, pose=pose)


def GetUp(b, S):
    if S['doze']:
        return replace(StandUp(b, bare(S)), aside=True)
    there = own(b, S, 'LieDown')
    back = lambda t: 1. - ease(t) * .35 - .65 * t
    lands = {t: next(u for u in np.linspace(0., 1., 500) if back(u) <= rows[0][1]) for t, rows in there.plant.items()}
    return Clip('GetUp', 120, lambda t: there.pose(back(t)), aside=True, plant={t: [(float(u), 1.)] for t, u in lands.items()})


def on_mattress(b, S, clip, press=.015):
    """Turns an arm up at the shoulder until it lies on the bed instead of in it."""
    q, top, first = b.person.parts['Body'], top_of(b, 'LieDown'), clip.after
    arms = {}
    for t in 'lr':
        joints = [b.rig.ids[n] for n in b.names if n.endswith('_' + t) and n.split('_')[0] in ('hand', 'lowerarm', *DIGITS)]
        arms[t] = np.flatnonzero((np.isin(q.ids, joints) * q.w).sum(axis=1) > .6)[::4]

    def after(b, t):
        if first:
            first(b, t)
        for t_, mine in arms.items():
            for _ in range(3):
                points = b.rig.skin(q.v[mine], q.ids[mine], q.w[mine])
                deep = np.where(top.over(points), top.z - press - points[:, 2], 0.)
                k = int(deep.argmax())
                if deep[k] < .001:
                    break
                way = points[k] - b.rig.posed('upperarm_' + t_)
                flat = np.array((way[0], way[1], 0.))
                b.add('upperarm_' + t_, turn(np.cross(flat, Z), np.degrees(deep[k] / max(np.linalg.norm(flat), .15))))
    return replace(clip, after=after)


def doze(b, S):
    """Sits on the bed's edge with the head sunk and the hat over the eyes."""
    S = bare(S)
    back, high, _ = seat(b, S)

    def pose(t):
        out = sitting(b, S, back, high)
        air = breath(t, 2)
        out.back = (S['seat_back'] + 15. - 1.6 * air, 1.5, 0.)
        out.head = (22. + 1. * air, 3., 0.)
        return out
    return Clip('Sleep', 150, pose, loop=True, aside=True)


# ---------------------------------------------------------------- standing actions

def Work(b, S):
    """The trade. cast/pNN.py replaces this with what the person really does."""
    def pose(t):
        out = standing(b, S)
        a = np.sin(2 * np.pi * t)
        out.hips, out.back, out.head = (.012 * a, 0., -.002 * a * a), (4. + 2. * breath(t), 0., 3. * a), (6., 0., -2. * a)
        return out
    return Clip('Work', 90, pose, loop=True)


LIFT = .50                                  # when the bundle leaves the ground
GROUND = (0., .56, .135)                   # the bundle on the floor, its middle (out, ahead, up). Nearer for short arms, see grasp()


def crouch(b, c, lean=0., yaw=0., side=0., squat=None):
    """A stoop between 0, upright, and 1, as deep as this person goes. Under a long coat that is a fold in the hips with the
    knees together, so that it stays closed.
    """
    down, back, tilt, spine, *_ = squat if squat is not None else settings(b.person.i)['squat']
    line = b.at['upperarm_l'] - b.at['upperarm_r']          # a stance may stand askew. Both hands reach the ground from square shoulders
    askew, turned = np.degrees(np.arctan2(-line[2], line[0])), np.degrees(np.arctan2(line[1], line[0]))
    s = min(1., 2. * c)
    return dict(hips=(s * (over_feet(b) + side), -back * c, -down * c * b.leg), tilt=(tilt * c, lean * s, .4 * yaw * s),
                back=(spine * c, s * (1.2 * lean - float(askew)), s * (yaw - float(turned))), head=(-.32 * (tilt + spine) * c, 0., 0.))


def knees_of(b, t, c=1., squat=None):
    """Where a knee points in it."""
    out = (squat if squat is not None else settings(b.person.i)['squat'])[4]
    return tuple((1. - c) * np.array(b.knee[t]) + c * np.array((out, 1., .2)))


def squared(b, t, squat=None):
    """A foot beside the other, as one stands to lift something."""
    return stood(b, t, (squat if squat is not None else settings(b.person.i)['squat'])[5], 0.)


def stooped(b, c, hands, squat=None, **bent_):
    """The whole pose of a stoop, for trying it out."""
    return Pose(**crouch(b, c, squat=squat, **bent_), hands={**{t: HANG for t in 'lr'}, **hands}, feet={t: squared(b, t, squat) for t in 'lr'},
                knees={t: knees_of(b, t, min(1., c), squat) for t in 'lr'})


def square_up(b, k, begin, end):
    """Two small steps that bring the feet beside each other at `begin` and two back that are done at `end`, on a Track.
    Each takes .10 of the clip. Returns when each sole stands.
    """
    plant = {}
    for t, late in (('l', 0.), ('r', .11)):
        to = squared(b, t)
        for a, one, two in ((begin + late, (0., 0., 0.), to), (end - .21 + late, to, (0., 0., 0.))):
            k.at(a, **{f'feet_{t}': one}).at(a + .05, through=True, **{f'feet_{t}': tuple(.5 * (np.array(one) + two) + (0., 0., .035))}).at(a + .10, **{f'feet_{t}': two})
        plant[t] = [(0., begin + late), (begin + late + .10, end - .21 + late), (end - .11 + late, 1.)]
        k.at(0., **{f'roll_{t}': (0., 0.)})
    return plant


def deep(b, hands, limit=.004, **bent_):
    """The least stoop from which all these hands reach their goals: {'l': Reach, ...}."""
    best = np.inf, 0.
    for c in np.arange(.2, 1.26, .05):
        b.solve(stooped(b, float(c), hands, **bent_))
        far = max(b.short['hand_' + t] for t in hands)
        if far < best[0] - .001:
            best = far, float(c)
        if far < limit:
            break
    return crouch(b, best[1], **bent_)


def grasp(b):
    """Hands on both sides of the bundle on the ground, the stoop for it and how far ahead it stands."""
    if not hasattr(b, 'grasp_fit'):
        for ahead in np.arange(GROUND[1], .40, -.02):
            low = {t: Reach(at=(.215, float(ahead), .10), fingers=(-.25, .75, -.62), palm=(-1., .05, .12), elbow=(1., -.2, .1), space='floor', grip='rest') for t in 'lr'}
            stoop = deep(b, low)
            b.solve(Pose(**stoop, hands=low, feet={t: squared(b, t) for t in 'lr'}, knees={t: knees_of(b, t) for t in 'lr'}))
            if max(b.short['hand_l'], b.short['hand_r']) < .006:
                break
        b.grasp_fit = low, stoop, float(ahead)
    return b.grasp_fit


def lifting(b, S):
    """Both arms round the bundle, from the ground to the chest. Returns a Track over 0 to 1."""
    S = bare(S)
    low, stoop, ahead = grasp(b)
    k = Track()
    k.at(0., hips=(0., 0., 0.), tilt=(0., 0., 0.), back=(0., 0., 0.), head=(0., 0., 0.))
    k.at(.34, **stoop).at(.50, **stoop)          # the body is down before the hands close
    k.at(.68, through=True, **{**crouch(b, .80), 'back': (.45 * settings(b.person.i)['squat'][3], 0., 0.), 'head': (-10., 0., 0.)})       # the chest comes up first, so the bundle clears knees and face
    k.at(1., hips=(0., -.01, -.008), tilt=(-1., 0., 0.), back=(-3., 0., 0.), head=(0., 0., 0.))
    for t in 'lr':
        k.at(0., **{f'hands_{t}': keep(S, t)}).at(.22, through=True, **{f'hands_{t}': Reach(at=(.52, .55, -.60), fingers=(-.1, .8, -.6), palm=(-1., 0., 0.), elbow=(.8, -.4, -.6), grip='open')})
        k.at(.31, through=True, **{f'hands_{t}': replace(low[t], at=(.30, ahead + .04, .20))})          # from outside the legs
        k.at(.40, **{f'hands_{t}': low[t]}).at(LIFT, **{f'hands_{t}': low[t]})
        k.at(.68, through=True, **{f'hands_{t}': replace(low[t], at=(.215, ahead, .62 * b.leg), fingers=(-.45, .80, -.25))}).at(.86, **{f'hands_{t}': ROUND[t]})
        k.at(0., **{f'knees_{t}': b.knee[t]}).at(.4, **{f'knees_{t}': knees_of(b, t)}).at(1., **{f'knees_{t}': b.knee[t]})
    return k, square_up(b, k, .02, .99)


def lifted(b, t):
    """The bundle: on the ground, then between the hands, then in the arms."""
    if t <= LIFT:
        return {'ik_hand_gun': frame_motion(b.rig, 'ik_hand_gun', np.eye(3), b.centre + (GROUND[0], -grasp(b)[2], GROUND[2]))}
    return bundle_between(b, ease((t - LIFT) / (.86 - LIFT)))


def _part(r, s):
    from pose_rig import share_of
    return share_of(r, s)


def PickUp(b, S):
    k, plant = lifting(b, S)
    return Clip('PickUp', 78, k.pose, plant=plant, aside=True, carry={'ik_hand_gun': 'Bundle'}, things=lifted)


def mirrored(plant):
    """When each sole stands if a clip runs backwards."""
    return {t: [(1. - z, 1. - a) for a, z in reversed(rows)] for t, rows in plant.items()}


def PutDown(b, S):
    there = own(b, S, 'PickUp')
    return replace(there, pose=lambda t: there.pose(1. - t), plant=mirrored(there.plant), things=lambda b, t: there.things(b, 1. - t))


def broom(b, t=0.):
    """The shaft runs through both fists, upper hand at the grip."""
    a, c = b.palm_at('r'), b.palm_at('l')
    down = unit(c - a)
    return {'ik_hand_gun': frame_motion(b.rig, 'ik_hand_gun', upright(b, -down, None), a)}


def Sweep(b, S):
    def pose(t):
        a, lead = np.sin(2 * np.pi * t), np.sin(2 * np.pi * t + .5)
        fist = dict(grip='fist', curl=.80)
        out = Pose(hips=(over_feet(b) + .02 * a, -.02, -.035), tilt=(6., 0., -5. * a), back=(13., 0., -11. * lead), head=(12., 0., 8. * lead), lag=(t, 1.5))
        out.hands['r'] = Reach(at=(.02 - .06 * a, .42, -.18), fingers=(-.85, .45, .25), palm=(-.35, -.80, -.45), elbow=(1., -.1, -.4), **fist)
        out.hands['l'] = Reach(at=(.10 - .20 * a, .62, -.72), fingers=(-.80, .50, -.30), palm=(-.40, -.75, .50), elbow=(.9, -.4, -.6), **fist)
        return out
    return Clip('Sweep', 60, pose, loop=True, aside=True, carry={'ik_hand_gun': 'Broom'}, things=broom)


def action(b, S, name, frames, keys, back=(), head=(), hips=(), **clip):
    """One free hand does something and returns. keys: [(t, Reach)]. The other hand stays as in the stance."""
    t_ = S['free']
    k = Track().at(0., **{f'hands_{t_}': keep(S, t_)})
    for t, r in keys:
        k.at(t, **{f'hands_{t_}': r})
    if keys[-1][0] < 1. and not clip.pop('stays', False):
        k.at(1., **{f'hands_{t_}': keep(S, t_)})
    for part, rows in (('back', back), ('head', head), ('hips', hips)):
        if rows:
            k.at(0., **{part: (0., 0., 0.)})
            for t, v in rows:
                k.at(t, **{part: v})
            if rows[-1][0] < 1.:
                k.at(1., **{part: (0., 0., 0.)})
    k.at(0., **{f'hands_{other(t_)}': keep(S, other(t_))})
    return Clip(name, frames, k.pose, **clip)


DOOR = 1.05                                 # metres above the floor where a hand meets a leaf


def at_door(b, S, out, ahead, lean, **kw):
    """A hand on the leaf, out and ahead in arm lengths, and the lean of the back that a nearly straight arm needs to get there."""
    t = S['free']
    grip = 'rest' if S['free_grip'] == 'open' else S['free_grip']
    best = np.inf, None, 0.
    for ahead in np.arange(ahead, .42, -.03):       # nobody leans farther than 22 degrees. The game stands them closer instead
        hand = Reach(at=(out * b.arm, float(ahead) * b.arm, DOOR), space='floor', grip=grip, **kw)
        for back in np.arange(lean, 24., 2.):
            far = bent(b, Pose(back=(float(back), 0., 0.), hands={t: hand, other(t): keep(S, other(t))}), t, .97)
            if far < best[0]:
                best = far, hand, float(back)
            if far <= 0.:
                return hand, float(back)
    return best[1:]


def DoorPush(b, S):
    flat = dict(fingers=(-.12, .72, .68), palm=(0., .68, -.72), elbow=(.7, -.5, -.8))
    s = SIDES[S['free']]
    (near, upright_), (far, lean) = at_door(b, S, .30, .86, 2., **flat), at_door(b, S, .26, 1.08, 6., **flat)
    return action(b, S, 'DoorPush', 54, [(.30, near), (.38, near), (.68, far)], back=[(.32, (upright_, 0., 0.)), (.38, (upright_, 0., 0.)), (.68, (lean, 0., s * -5.))])


def DoorPull(b, S):
    hook = dict(fingers=(-.47, .78, -.41), palm=(-.86, -.51, 0.), elbow=(.7, -.6, -.6))
    s = SIDES[S['free']]
    far, lean = at_door(b, S, .30, 1.0, 4., **hook)
    near = replace(far, at=(.46 * b.arm, .66 * b.arm, DOOR), fingers=(-.40, .66, -.63), elbow=(1., -.2, -.5))
    return action(b, S, 'DoorPull', 56, [(.30, far), (.40, far), (.72, near)], back=[(.32, (lean, 0., 0.)), (.40, (lean, 0., 0.)), (.72, (-2., 0., s * 6.))])


def DoorSlide(b, S):
    edge = dict(fingers=(-.2, .72, .68), palm=(.2, .68, -.72), elbow=(.8, -.5, -.7))          # a flat palm takes the leaf along
    s = SIDES[S['free']]
    (start, lean), (end, more) = at_door(b, S, .16, .92, 4., **edge), at_door(b, S, .74, .78, 4., **edge)
    return action(b, S, 'DoorSlide', 56, [(.28, start), (.38, start), (.74, end)], back=[(.32, (lean, 0., 0.)), (.38, (lean, 0., 0.)), (.74, (more, s * 2., s * 5.))])


def GestureOut(b, S):
    """An open hand sweeps towards the way out and stays there, beating once, while the head bids the visitor go."""
    t_ = S['free']
    s = SIDES[t_]
    ready = Reach(at=(.10, .55, -.25), fingers=(-.25, .85, .35), palm=(-.5, .1, .85), elbow=(.6, -.4, -1.), grip=S['free_grip'])
    show = lambda a: Reach(at=(.80 + a, .56, -.13), fingers=(.80, .58, .10), palm=(-.35, .35, .87), elbow=(.4, -.6, -1.), grip=S['free_grip'])
    k = Track(1.)
    k.at(0., hands_l=keep(S, 'l'), hands_r=keep(S, 'r'), back=(0., 0., 0.), head=(0., 0., 0.))
    k.at(.16, **{f'hands_{t_}': ready}, head=(-3., 0., 0.))
    k.at(.34, **{f'hands_{t_}': show(0.)}, back=(3., 0., s * 9.), head=(4., 0., s * 6.))
    k.at(.46, **{f'hands_{t_}': show(-.10)}, head=(-2., 0., s * -4.))
    k.at(.56, **{f'hands_{t_}': show(.02)}, back=(4., 0., s * 10.), head=(5., 0., s * 6.))
    k.at(.74, **{f'hands_{t_}': show(0.)}, back=(3., 0., s * 9.), head=(0., 0., s * -4.))
    k.at(.97, hands_l=keep(S, 'l'), hands_r=keep(S, 'r'), back=(0., 0., 0.), head=(0., 0., 0.))
    return Clip('GestureOut', 108, k.pose, loop=True)


KIND = {**dict.fromkeys((1, 2, 3, 6, 7, 19, 20), 'labour'), **dict.fromkeys((5, 8, 12, 13, 14, 21), 'shop'), **dict.fromkeys((9, 10, 11), 'office'),
        **dict.fromkeys((15, 16), 'fighter'), **dict.fromkeys((17, 18), 'house'), 22: 'shrine', 23: 'watch', 24: 'watch', 4: 'den'}


def nod(b, S, frames, deep, back=0., hold=.0, yaw=0.):
    k = Track()
    k.at(0., hands_l=keep(S, 'l'), hands_r=keep(S, 'r'), back=(0., 0., 0.), head=(0., 0., 0.), hips=(0., 0., 0.), tilt=(0., 0., 0.))
    k.at(.38, back=(back, 0., 0.), head=(deep, 0., yaw), hips=(0., -.0011 * back, -.0003 * back), tilt=(.25 * back, 0., 0.))
    k.at(.46 + hold, back=(back, 0., 0.), head=(deep, 0., yaw), hips=(0., -.0011 * back, -.0003 * back), tilt=(.25 * back, 0., 0.))
    k.at(1., back=(0., 0., 0.), head=(0., 0., 0.), hips=(0., 0., 0.), tilt=(0., 0., 0.))
    return Clip('Salute', frames, k.pose)


def Salute(b, S):
    kind = KIND[b.person.i]
    if kind == 'labour':
        return nod(b, S, 36, 19., 3.)
    if kind == 'shop':
        return nod(b, S, 60, 8., 24., .08)
    if kind == 'office':
        return nod(b, S, 54, 13., 6., .10)
    if kind == 'house':
        return nod(b, S, 66, 10., 27., .10)
    if kind == 'fighter':
        return fist_and_palm(b, S)
    if kind == 'shrine':
        return joined_palms(b, S)
    if kind == 'watch':
        return raised_hand(b, S)
    return shy(b, S)


def fist_and_palm(b, S):
    """Right fist against the left palm before the chest, elbows round, a short bow of the head. A staff stays in the fist."""
    k = Track()
    pole = bool(S['pole'])
    fist = Reach(at=(-.02, .62, -.13), fingers=(-.86, .12, .20), palm=(-.30, -.95, 0.), elbow=(1., .1, -.35), grip='fist')
    if pole:
        fist = Reach(shift=(-.24, .02, .10), spin=(0., 0., -28.), elbow=(1., .1, -.45))
    cover = Reach(at=(.015, .66, -.12), fingers=(-.45, .05, .90), palm=(-.72, -.68, -.1), elbow=(1., .1, -.35), grip='open')
    k.at(0., hands_l=keep(S, 'l'), hands_r=keep(S, 'r'), back=(0., 0., 0.), head=(0., 0., 0.))
    k.at(.34, hands_l=cover, hands_r=fist, back=(0., 0., 0.), head=(0., 0., 0.))
    k.at(.50, back=(10., 0., 0.), head=(7., 0., 0.)).at(.60, back=(10., 0., 0.), head=(7., 0., 0.))
    k.at(.70, hands_l=cover, hands_r=fist)
    k.at(1., hands_l=keep(S, 'l'), hands_r=keep(S, 'r'), back=(0., 0., 0.), head=(0., 0., 0.))
    return Clip('Salute', 78, k.pose)


def joined_palms(b, S):
    t_ = S['free']
    palm = Reach(at=(.02, .56, -.10), fingers=(-.05, .35, 1.), palm=(-1., 0., 0.), elbow=(1., 0., -.7), grip='open')
    k = Track()
    k.at(0., hands_l=keep(S, 'l'), hands_r=keep(S, 'r'), back=(0., 0., 0.), head=(0., 0., 0.))
    k.at(.32, hands_l=palm, hands_r=palm, back=(1., 0., 0.), head=(0., 0., 0.))
    k.at(.50, back=(20., 0., 0.), head=(8., 0., 0.)).at(.62, back=(20., 0., 0.), head=(8., 0., 0.))
    k.at(.74, hands_l=palm, hands_r=palm)
    k.at(1., hands_l=keep(S, 'l'), hands_r=keep(S, 'r'), back=(0., 0., 0.), head=(0., 0., 0.))
    return Clip('Salute', 84, k.pose)


def raised_hand(b, S):
    up = Reach(at=(.46, .42, .12), fingers=(.10, .10, 1.), palm=(-.1, 1., 0.), elbow=(.8, -.1, -1.), grip='open')
    return action(b, S, 'Salute', 60, [(.36, up), (.60, up)], head=[(.40, (7., 0., 0.)), (.5, (7., 0., 0.))], back=[(.36, (1., 0., 0.)), (.6, (1., 0., 0.))])


def shy(b, S):
    """Eyes away, one shoulder up."""
    s = SIDES[S['free']]
    k = Track().at(0., hands_l=keep(S, 'l'), hands_r=keep(S, 'r'), back=(0., 0., 0.), head=(0., 0., 0.), shrug_l=(0., 0.), shrug_r=(0., 0.))
    k.at(.35, back=(5., 0., s * -9.), head=(12., 0., s * -26.), shrug_l=(7., 4.), shrug_r=(4., 2.)).at(.6, back=(5., 0., s * -9.), head=(12., 0., s * -26.), shrug_l=(7., 4.), shrug_r=(4., 2.))
    k.at(1., back=(0., 0., 0.), head=(0., 0., 0.), shrug_l=(0., 0.), shrug_r=(0., 0.))
    return Clip('Salute', 60, k.pose)


def stumble(b, S, name, ahead, left):
    """Thrown off balance. The game moves the body and sets the feet. The free arm flies up and out, the other clings to its load."""
    t_ = S['free']
    s = SIDES[t_]
    fly = Reach(at=(.78, .55 if ahead >= 0 else .30, .02), fingers=(-.09, .84, .53), palm=(.1, .54, -.84), elbow=(.6, -.6, -.6), grip=S['free_grip'])
    k = Track()
    k.at(0., hands_l=keep(S, 'l'), hands_r=keep(S, 'r'), hips=(0., 0., 0.), tilt=(0., 0., 0.), back=(0., 0., 0.), head=(0., 0., 0.))
    k.at(.18, through=True, hips=(.03 * left, .05 * ahead, -.045), tilt=(10. * ahead, -7. * -left, 0.), back=(-9. * ahead, 6. * left, 0.), head=(-13. * ahead, -4. * left, 0.))
    k.at(.38, through=True, hips=(.02 * left, .03 * ahead, -.075), tilt=(9. * ahead + 3., 4. * left, 0.), back=(14. * ahead + 6., -7. * left, 0.), head=(-4., 0., 0.))
    k.at(.66, through=True, hips=(0., 0., -.03), tilt=(2., 0., 0.), back=(5., 0., 0.), head=(-3., 0., 0.))
    k.at(1., hips=(0., 0., 0.), tilt=(0., 0., 0.), back=(0., 0., 0.), head=(0., 0., 0.))
    k.at(.24, **{f'hands_{t_}': fly}).at(.42, **{f'hands_{t_}': replace(fly, at=(.70, .50, -.20))}).at(.95, **{f'hands_{t_}': keep(S, t_)})
    return Clip(name, 42, k.pose, plant={'l': [], 'r': []})


# ---------------------------------------------------------------- with load and tools put away

def Rest(b, S):
    """Stands with free arms and breathes, the weight going from one leg to the other."""
    S = bare(S)

    def pose(t):
        a, air = np.sin(2 * np.pi * t), breath(t, 2)
        out = standing(b, S)
        out.hips, out.tilt = (.012 * a, 0., -.002 * a * a), (0., .7 * a, 0.)
        out.back, out.head, out.lag = (-1.1 * air, -.7 * a, 0.), (.7 * air, 0., 1.5 * a), (t, .8)
        return out
    return Clip('Rest', 120, pose, loop=True, aside=True)


def WalkBare(b, S):
    S = bare(S)
    return gait(b, S, 'WalkBare', 34, S['step'], aside=True, arm=16.)


def FrailBare(b, S): return Frail(b, bare(S), 'FrailBare', 9., aside=True)          # noqa: E704
def SnowBare(b, S): return Snow(b, bare(S), 'SnowBare', 14., aside=True)            # noqa: E704
def SitDownBare(b, S): return replace(SitDown(b, bare(S)), aside=True)          # noqa: E704
def SitBare(b, S): return replace(Sit(b, bare(S)), aside=True)                  # noqa: E704
def StandUpBare(b, S): return replace(StandUp(b, bare(S)), aside=True)          # noqa: E704


THINGS = dict(Left='ik_hand_l', Right='ik_hand_r', Load='ik_hand_gun')


def own_points(b, which):
    """Bind points of a thing, and the joints and weights that carry them."""
    from things import mask
    rows = [(q.v[m], q.ids[m], q.w[m]) for n, q in b.person.parts.items() for m in [mask(b.person, n, which)] if m.any()]
    return [np.concatenate(k) for k in zip(*rows)] if rows else None


def rigid(a, c):
    """The motion that brings points a onto points c best."""
    ma, mc = a.mean(axis=0), c.mean(axis=0)
    u, _, vt = np.linalg.svd((a - ma).T @ (c - mc))
    r = vt.T @ np.diag((1., 1., np.sign(np.linalg.det(vt.T @ u.T)))) @ u.T
    m = np.eye(4)
    m[:3, :3], m[:3, 3] = r, mc - r @ ma
    return m


def on_floor(points, r, at, high=0.):
    """The motion that sets a thing down, turned by r, with its middle over `at`."""
    p = points @ r.T
    m = np.eye(4)
    m[:3, :3] = r
    m[:3, 3] = (at[0] - .5 * (p[:, 0].min() + p[:, 0].max()), at[1] - .5 * (p[:, 1].min() + p[:, 1].max()), high - p[:, 2].min())
    return m


def flat_turn(points, r, how):
    """How a thing lies on the ground: as it was held, or on its long side with the smallest further turn."""
    if how == 'upright':
        return r
    p = points @ r.T
    long = np.linalg.svd(p - p.mean(axis=0), full_matrices=False)[2][0]
    level = unit(long * (1., 1., 0.)) if np.linalg.norm(long[:2]) > .25 else np.array((0., -np.sign(long[2]), 0.))
    from pose_rig import between
    return between(long, level) @ r


def raised(m, high):
    out = m.copy()
    out[2, 3] += high
    return out


def lies(b, S, t, points):
    """The motion of a tool that lies on the ground, in the way and at the place that the hand reaches best from a crouch,
    and how far above that the hand lets go. A hand that carries from below cannot follow a tool down to the floor.
    """
    how = S['rest'] if isinstance(S['rest'], str) else S['rest'][t]
    skin, i = b.person.parts['Body'], b.rig.ids['hand_' + t]
    mine = (np.isin(skin.ids, [k for k, n in enumerate(b.names) if n == 'hand_' + t or n.endswith('_' + t) and n.split('_')[0] in DIGITS]) * skin.w).sum(axis=1) > .9
    held, back = b.stance[i][:3, :3], b.unmove[i]
    hand = np.einsum('ij,nj->ni', back[:3, :3], skin.posed(b.stance)[mine]) + back[:3, 3]
    flat, s, best = flat_turn(points, held, how), SIDES[t], (np.inf, None, 0.)
    ways = [flat]
    if how == 'lying':                      # rolled about its long side until it is flat on the ground, either face up
        long = np.linalg.svd(points - points.mean(axis=0), full_matrices=False)[2][0]
        ways = [turn(flat @ long, over) @ flat for over in np.arange(0., 360., 15.)]
        tall = [float(np.ptp(points @ w[2])) for w in ways]
        ways = [w for w, high in zip(ways, tall) if high < 1.15 * min(tall) + .004]
        ways = ways[::max(1, len(ways) // 4)]
    turns = [turn(Z, s * yaw) @ w for yaw in (0., 35., -35.) for w in ways]
    for r in turns:
        for out, ahead in (S['rest_at'], (.42, .30), (.34, .46), (.26, .42)):
            m = on_floor(points, r, b.centre + (s * out, -ahead, 0.))
            free = max(0., .012 - float((hand @ m[2, :3] + m[2, 3]).min()))
            b.solve(stooped(b, 1., {**{k: ON_KNEE for k in 'lr'}, t: Reach(fixed=tuple(raised(m, free).ravel()), elbow=(.8, -.7, .2))}))
            turned = np.degrees(np.arccos(np.clip((np.trace(r @ held.T) - 1.) / 2., -1., 1.)))
            cost = b.short['hand_' + t] + .0006 * turned + .01 * max(0., turned - 115.) + free + .03 * abs(out - S['rest_at'][0]) + .03 * abs(ahead - S['rest_at'][1])
            if cost < best[0]:
                best = cost, m, free
    return best[1:]


def between_motions(a, c, s, points, lift=0.):
    """From one motion to another, turning about the middle of the thing."""
    middle = points.mean(axis=0)
    r = _part(c[:3, :3] @ a[:3, :3].T, s) @ a[:3, :3]
    at = (1. - s) * (a[:3, :3] @ middle + a[:3, 3]) + s * (c[:3, :3] @ middle + c[:3, 3]) + (0., 0., lift)
    m = np.eye(4)
    m[:3, :3], m[:3, 3] = r, at - r @ middle
    return m


def round_the_side(a, c, u, points, s):
    """From the back to the ground: off the back first, then round the hip, not through the body. s: the side it goes."""
    middle = points.mean(axis=0)
    one, two = (m[:3, :3] @ middle + m[:3, 3] for m in (a, c))
    if u < .001:
        return a
    off = one + (s * .10, .24, -.02)
    beside = np.array((two[0] + s * .10, .5 * (one[1] + two[1]) + .06, .45 * one[2] + .55 * two[2]))
    at = (1. - u) ** 3 * one + 3. * (1. - u) ** 2 * u * off + 3. * (1. - u) * u * u * beside + u ** 3 * two
    m = np.eye(4)
    m[:3, :3] = _part(c[:3, :3] @ a[:3, :3].T, u) @ a[:3, :3]
    m[:3, 3] = at - m[:3, :3] @ middle
    return m


def TakeOff(b, S):
    """The load comes off the back to the side of the free hand, then the tools go down in front of that. Ends with free arms."""
    have = {k: v for k in THINGS for v in [own_points(b, k)] if v is not None}
    free = S['free']
    s, bare_ = SIDES[free], bare(S)
    first, second = 80 if 'Load' in have else 0, 82 if len(have) > ('Load' in have) else 0
    frames = max(first + second, 30)
    a, c = first / frames, 1.
    k = Track()
    zero = dict(hips=(0., 0., 0.), tilt=(0., 0., 0.), back=(0., 0., 0.), head=(0., 0., 0.))
    k.at(0., **zero, hands_l=keep(S, 'l'), hands_r=keep(S, 'r'))
    paths, off = {}, 0.
    b.solve(standing(b, S))
    if first:
        points, ids, w = have['Load']
        at = lambda u: u * a
        off = at(.24)
        rest = on_floor(points, turn(Z, s * 20.) if S['rest_load'] is None else S['rest_load'], b.centre + (s * .47, -.14, 0.))
        knot = Reach(at=(-.10, .34, -.28), fingers=(-.9, .3, .25), palm=(0., -1., 0.), elbow=(.9, -.2, -.7), grip='hooked')
        k.at(at(.24), **{f'hands_{free}': knot}, back=(6., 0., 0.), head=(14., 0., 0.))
        top = rest[:3, :3] @ points.T + rest[:3, 3:4]
        hold = Reach(at=(abs(rest_x(top, b)), rest_y(top, b), float(top[2].max()) + .012), fingers=(.15, 1., -.25), palm=(0., 0., -1.), elbow=(.9, -.6, .1), space='floor', grip='rest')
        stoop = deep(b, {free: hold}, lean=s * 9., yaw=s * 14., side=s * .07)
        k.at(at(.54), **stoop).at(at(.62), **{f'hands_{free}': hold}).at(at(.72), **{f'hands_{free}': hold}).at(at(.74), **stoop).at(a, **zero)
        k.at(at(.90), **{f'hands_{free}': keep(S, free) if free == 'l' and 'Left' in have or free == 'r' and 'Right' in have else keep(bare_, free)})

        def load(t, points=points, ids=ids, w=w, rest=rest):
            now = rigid(points, b.rig.skin(points, ids, w))
            u = ease((t - at(.26)) / at(.36))
            return round_the_side(now, rest, u, points, s) if u < 1. else rest
        paths['Load'] = load
    if second:
        down, up = a + .46 * (1. - a), a + .58 * (1. - a)
        put = {}
        k.at(a, **zero).at(1., **zero)
        for which, t_ in (('Left', 'l'), ('Right', 'r')):
            if which in have:
                points = have[which][0]
                rest_, high = lies(b, S, t_, points)
                goal = put[t_] = Reach(fixed=tuple(raised(rest_, high).ravel()), elbow=(.8, -.7, .2))
                k.at(a, **{f'hands_{t_}': keep(S, t_)}).at(down, **{f'hands_{t_}': goal}).at(down + .03 * (1. - a), **{f'hands_{t_}': goal})
                # The hand lifts off as it is and turns on the way up. To the knee it would have to turn over within a few frames.
                k.at(up, **{f'hands_{t_}': replace(goal, fixed=tuple(raised(rest_, high + .25).ravel()))}).at(1., **{f'hands_{t_}': keep(bare_, t_)})
                paths[which] = tool(b, t_, rest_, down, high, frames)
            else:
                k.at(a, **{f'hands_{t_}': keep(bare_, t_) if first and t_ == free else keep(S, t_)})
                k.at(down - .06 * (1. - a), **{f'hands_{t_}': ON_KNEE}).at(up, **{f'hands_{t_}': ON_KNEE}).at(1., **{f'hands_{t_}': keep(bare_, t_)})
        stoop = deep(b, put)
        k.at(down - .10 * (1. - a), **stoop).at(up, **stoop)
        for t_ in 'lr':
            k.at(a, **{f'knees_{t_}': b.knee[t_]}).at(down, **{f'knees_{t_}': knees_of(b, t_)}).at(1., **{f'knees_{t_}': b.knee[t_]})
        if not first:
            off = .5 * down
    else:
        k.at(.80, **{f'hands_{other(free)}': keep(bare_, other(free))})
    return Clip('TakeOff', frames, k.pose, plant=square_up(b, k, .01, .99), aside=(off, 1.), carry={THINGS[n]: n for n in paths},
                things=lambda b, t: {THINGS[n]: path(t) for n, path in paths.items()})


def rest_x(top, b):
    return top[0].mean() - b.centre[0]


def rest_y(top, b):
    return -(top[1].mean() - b.centre[1])


def tool(b, t_, rest, down, high, frames):
    """Goes with the hand until it lets go, falls the last bit and stays."""
    def at(t):
        if t < down:
            return b.rig.world()[b.rig.ids['hand_' + t_]].copy()
        fallen = (t - down) * frames / 30.
        return raised(rest, max(0., high - .5 * 9.81 * fallen * fallen))
    return at


def PutOn(b, S):
    there = own(b, S, 'TakeOff')
    back = lambda t: 1. - t
    return replace(there, pose=lambda t: there.pose(back(t)), plant=mirrored(there.plant), aside=(0., 1. - there.aside[0]), things=lambda b, t: there.things(b, back(t)))


# ---------------------------------------------------------------- everything of one person

def StumbleF(b, S): return stumble(b, S, 'StumbleF', 1., 0.)            # noqa: E704
def StumbleB(b, S): return stumble(b, S, 'StumbleB', -1., 0.)           # noqa: E704
def StumbleL(b, S): return stumble(b, S, 'StumbleL', .15, 1.)           # noqa: E704
def StumbleR(b, S): return stumble(b, S, 'StumbleR', .15, -1.)          # noqa: E704


ALL = (Loaded, Frail, Snow, SitDown, Sit, StandUp, Eat, LieDown, Sleep, GetUp, Work, PickUp, PutDown, Sweep, DoorPush, DoorPull, DoorSlide,
       GestureOut, Salute, StumbleF, StumbleB, StumbleL, StumbleR, Rest, WalkBare, SitDownBare, SitBare, StandUpBare, TakeOff, PutOn, FrailBare, SnowBare)


def moves_of(b, names=None):
    """All clips of a person. A function of the same name in cast/pNN.py comes first."""
    S, theirs = settings(b.person.i), person_module(b.person.i)
    out = {}
    for make in ALL:
        name = make.__name__
        if names and name not in names:
            continue
        out[name] = getattr(theirs, name, make)(b, S)
        if name in ABED and not S['doze']:
            out[name] = on_mattress(b, S, out[name])
        out[name].name = name
    return out
