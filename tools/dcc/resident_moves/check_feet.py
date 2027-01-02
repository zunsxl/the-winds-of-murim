"""Feet and joints of a clip: sliding, floor, elbows, knees, wrists, neck and jumps. Works on numbers, needs no graphics card."""
import numpy as np

from check_figure import finding
from pose_rig import SIDES, Hand, between, split_twist, turn, unit

TOUCH = .0012                                              # metres: this near to the lowest point of the sole a point carries weight
# Degrees. An elbow has its range by how the bend lies round the upper arm, 0 is forward with a hanging arm and + is inwards. The delivered stances
# lie between -42 and 99. People reach about 90 each way at the shoulder. An almost straight elbow bends nowhere, so it says nothing.
ELBOW, STRAIGHT = (-75., 120.), 15.
KNEE_BACK, KNEE_SIDE = 3., 45.                             # sideways is loose: a thigh that is turned out reads up to 37 degrees in the delivered walk
WRIST_FLEX, WRIST_SIDE, HEAD_YAW, HEAD_TILT = 80., 40., 80., 65.
FAST = 24.                                                 # degrees a frame: 720 a second, faster than anybody works or sits down
JERK = 9.                                                  # degrees a frame that the speed may change from one frame to the next, plus twice the usual
ROLLS = 1.5                                                # degrees between sole and floor from which a foot rolls over heel or toes
HIPS = 70.                                                 # mm a frame: 2.1 m/s
POPS = 12.                                                 # mm a frame that the speed of cloth may change, plus twice the usual: a hem that jumps so far within 1/30 s pops
SPARE = 6.                                                 # degrees allowed on top of what the delivered poses do


def soles(person):
    """The points under each foot in the stance: {'l': indices into the body, 'r': ...}."""
    body, rig = person.parts['Body'], person.rig
    x = body.posed(person.start().world())
    out = {}
    for t in 'lr':
        mine = (np.isin(body.ids, [rig.ids['foot_' + t], rig.ids['ball_' + t]]) * body.w).sum(axis=1) > .5
        found = np.flatnonzero(mine & (x[:, 2] < .012))
        _, one = np.unique(np.round(x[found] / .004).astype(int), axis=0, return_index=True)
        out[t] = found[one]
    return out


def planted(spans, count, loop):
    """For every frame the number of the interval it stands in, or -1. Intervals are shares of the clip and may run past 1 in a loop."""
    out = np.full(count, -1)
    whole = count if loop else max(count - 1, 1)
    for n, (a, b) in enumerate(spans):
        for turns in ((-1, 0, 1) if loop else (0,)):
            t = np.arange(count) / whole + turns
            out[(t >= a - 1e-6) & (t <= b + 1e-6)] = n
    return out


def feet(person, clip, limits):
    body, found, notes = person.parts['Body'], [], []
    count = len(clip.worlds)
    gait = clip.kind == 'Gait'
    ground = np.array([0., clip.cycle_cm / 100. / count, 0.]) if gait else np.zeros(3)          # how far the ground moves in a frame
    if gait and not clip.cycle_cm:
        notes.append('a gait without cycleCm, so its feet are measured as if it stood still')
    for t, dots in soles(person).items():
        m = np.einsum('fnkij,nk->fnij', clip.worlds[:, body.ids[dots]][:, :, :, :3, :], body.w[dots])
        x = np.einsum('fnij,nj->fni', m[:, :, :, :3], body.v[dots]) + m[:, :, :, 3]
        low = x[:, :, 2].min(axis=1)
        name, view = f'Sole {t}', [90 if t == 'l' else 270, 8.]
        k = int(low.argmin())
        if -1000. * low[k] > limits['floor']:
            found.append(finding('floor', k, view, (name, 'Floor'), x[k, x[k, :, 2].argmin()], -1000. * low[k], limits['floor'], 'mm deep'))
        if t not in clip.plant:
            notes.append(f'no plant interval for the {"left" if t == "l" else "right"} foot')
        # A foot that comes down on its heel or leaves over its toes turns on a round edge, so the point that touches wanders.
        tilt = clip.worlds[:, person.rig.ids['foot_' + t], :3, :3] @ person.start().rotation('foot_' + t).T
        rolls = np.degrees(np.arccos(np.clip(tilt[:, 2, 2], -1., 1.))) > ROLLS
        on = planted(clip.plant.get(t, ()), count, clip.loop)
        for mine, limit in ((~rolls, limits['floor']), (rolls, limits['roll above'])):
            high = np.where((on >= 0) & mine, low, 0.)
            k = int(high.argmax())
            if 1000. * high[k] > limit:
                found.append(finding('floor', k, view, (name, 'Floor above'), x[k, x[k, :, 2].argmin()], 1000. * high[k], limit, 'mm above'))
        steps = range(1, 2 * count if clip.loop else count)                    # twice round, so that a contact over the seam is whole
        for tag, use, near in (('slide', on >= 0, .02), ('scuff', on < 0, .0015)):
            touch = use[:, None] & (x[:, :, 2] < low[:, None] + TOUCH) & (low[:, None] < near)
            start = np.where(touch[0][:, None], x[0], np.nan)
            top, limit = (0., 0, 0), np.where(rolls, limits['roll'], limits['slide']) if tag == 'slide' else np.full(count, limits['scuff'])
            for s in steps:
                k, before = s % count, (s - 1) % count
                fresh = touch[k] & ~(touch[before] & ((on[k] == on[before]) | (tag == 'scuff')))
                place = x[k] - s * ground
                start = np.where(fresh[:, None], place, np.where(touch[k][:, None], start, np.nan))
                on_it = np.flatnonzero(np.isfinite(start[:, 0]))
                if len(on_it):
                    # The middle one of the points that touch: where the toes bend, the skin of a few always creeps.
                    off = np.linalg.norm((place - start)[on_it, :2], axis=1)
                    j = np.argsort(off)[len(off) // 2]
                    if off[j] / limit[k] > top[0]:
                        top = float(off[j] / limit[k]), k, on_it[j]
            much, k, j = top
            if 1000. * much > 1.:
                found.append(finding(tag, k, view, (name, 'Floor'), x[k, j], 1000. * much * limit[k], limit[k], 'mm'))
    return found, notes


def angles(person, worlds):
    """{name: degrees per frame} of elbows, knees, wrists and neck."""
    rig = person.rig
    at, turned = rig.at, lambda n: worlds[:, rig.ids[n], :3, :3]
    line = lambda a, b: unit(at(b) - at(a))
    out = {}
    chest = turned('spine_05')
    for t, s in SIDES.items():
        upper = np.einsum('fji,fjk,k->fi', chest, turned('upperarm_' + t), line('upperarm_' + t, 'lowerarm_' + t))
        lower = np.einsum('fji,fjk,k->fi', chest, turned('lowerarm_' + t), line('lowerarm_' + t, 'hand_' + t))
        about = []
        for u, l in zip(upper, lower):
            ahead = between((0., 0., -1.), u) @ (0., -1., 0.)
            e = l - u * (l @ u)
            # Straight overhead there is no telling which way round is forward.
            sure = l @ u < np.cos(np.radians(STRAIGHT)) and u[2] < np.cos(np.radians(40.))
            about.append(np.degrees(np.arctan2(s * (e @ np.cross(u, ahead)), e @ ahead)) if sure else np.nan)
        out['elbow_' + t] = np.array(about)
        hand, axis, flex, side = Hand(rig, t), line('lowerarm_' + t, 'hand_' + t), [], []
        for a, b in zip(turned('lowerarm_' + t), turned('hand_' + t)):
            both = a.T @ b
            roll, _ = split_twist(both, axis)
            q = (turn(axis, roll) @ hand.axes).T @ both @ hand.along            # as pose_rig.arm() measures it
            flex.append(np.degrees(np.arctan2(q[2], q[0])))
            side.append(np.degrees(np.arctan2(q[1], np.hypot(q[0], q[2]))))
        out['wrist_flex_' + t], out['wrist_side_' + t] = np.array(flex), np.array(side)
        u = line('thigh_' + t, 'calf_' + t)
        ahead = unit(np.array((0., -1., 0.)) + u * u[1])
        l = np.einsum('fji,fjk,k->fi', turned('thigh_' + t), turned('calf_' + t), line('calf_' + t, 'foot_' + t))
        out['knee_' + t] = np.degrees(np.arctan2(-l @ ahead, l @ u))
        out['knee_side_' + t] = np.degrees(np.arcsin(np.clip(l @ np.cross(u, ahead), -1., 1.)))
    neck = np.einsum('fji,fjk->fik', chest, turned('head'))
    out['head_yaw'] = np.degrees(np.arctan2(neck[:, 1, 0], neck[:, 0, 0]))
    out['head_tilt'] = np.degrees(np.arccos(np.clip(neck[:, 2, 2], -1., 1.)))
    return out


RANGES = {'elbow': ELBOW, 'wrist_flex': (-WRIST_FLEX, WRIST_FLEX), 'wrist_side': (-WRIST_SIDE, WRIST_SIDE), 'knee': (-KNEE_BACK, 165.),
          'knee_side': (-KNEE_SIDE, KNEE_SIDE), 'head_yaw': (-HEAD_YAW, HEAD_YAW), 'head_tilt': (0., HEAD_TILT)}
BY = {'elbow': 'lowerarm', 'wrist': 'hand', 'knee': 'calf', 'head': 'head'}


def usual_joints(person, worlds):
    """The least and most of every angle in the delivered poses."""
    return {k: [float(np.nanmin(v)), float(np.nanmax(v))] if np.isfinite(v).any() else [0., 0.] for k, v in angles(person, np.asarray(worlds)).items()}


def joints(person, clip, usual):
    rig, found = person.rig, []
    where = lambda joint, k: (clip.worlds[k, rig.ids[joint]] @ np.r_[rig.at(joint), 1.])[:3]
    for name, v in angles(person, clip.worlds).items():
        tail = name[-2:] if name[-2:] in ('_l', '_r') else ''
        kind = name[:-2] if tail else name
        low, high = RANGES[kind]
        low, high = min(low, usual[name][0] - SPARE), max(high, usual[name][1] + SPARE)
        over = np.nan_to_num(np.maximum(low - v, v - high), nan=-1.)
        k = int(over.argmax())
        if over[k] > 0.:
            found.append(finding('joint', k, None, (name, 'range'), where(BY[kind.split('_')[0]] + tail, k), abs(v[k]), abs(high if v[k] > high else low), 'degrees'))
    count = len(clip.worlds)
    if count < 3:
        return found
    # How far every joint turns against its parent from one frame to the next, round the seam of a loop too.
    up = np.array(rig.parent)
    use = np.array([i for i, n in enumerate(rig.names) if up[i] >= 0 and not n.startswith(('ik_', 'interaction', 'center', 'cloth_'))])
    own = np.einsum('fnji,fnjk->fnik', clip.worlds[:, up[use], :3, :3], clip.worlds[:, use, :3, :3])
    after = np.roll(own, -1, axis=0) if clip.loop else own[1:]
    own = own if clip.loop else own[:-1]
    step = np.einsum('fnij,fnkj->fnik', after, own)
    size = np.degrees(np.arccos(np.clip(.5 * (np.trace(step, axis1=2, axis2=3) - 1.), -1., 1.)))
    f, j = np.unravel_index(size.argmax(), size.shape)
    if size[f, j] > FAST:
        n, k = rig.names[use[j]], (f + 1) % count
        found.append(finding('joint', k, None, (n, 'speed'), where(n, k), size[f, j], FAST, 'degrees a frame'))
    speed = np.degrees(.5 * np.stack((step[:, :, 2, 1] - step[:, :, 1, 2], step[:, :, 0, 2] - step[:, :, 2, 0], step[:, :, 1, 0] - step[:, :, 0, 1]), axis=2))
    change = np.linalg.norm(speed - np.roll(speed, 1, axis=0), axis=2)
    if not clip.loop:
        change = change[1:]
    if len(change) > 2:
        usually = np.quantile(change, .9, axis=0)
        over = change - (JERK + 2. * usually)
        f, j = np.unravel_index(over.argmax(), over.shape)
        if over[f, j] > 0.:
            n, k = rig.names[use[j]], (f if clip.loop else f + 1) % count
            found.append(finding('joint', k, None, (n, 'jump'), where(n, k), change[f, j], JERK + 2. * usually[j], 'degrees a frame'))
    # Cloth joints only shift what hangs on them (CLOTH.md), so there the way counts and not the turn.
    cloth = np.array([i for i, n in enumerate(rig.names) if n.startswith('cloth_')], int)
    if len(cloth):
        own = np.linalg.solve(clip.worlds[:, up[cloth]], clip.worlds[:, cloth])
        at = 1000. * (np.einsum('fnij,nj->fni', own[:, :, :3, :3], rig.head[cloth]) + own[:, :, :3, 3])
        speed = (np.roll(at, -1, axis=0) - at) if clip.loop else np.diff(at, axis=0)
        change = np.linalg.norm(speed - np.roll(speed, 1, axis=0), axis=2)[0 if clip.loop else 1:]
        if len(change) > 2:
            usually = np.quantile(change, .75, axis=0)    # not higher, or one pop in a short clip excuses itself
            over = change - (POPS + 2. * usually)
            f, j = np.unravel_index(over.argmax(), over.shape)
            if over[f, j] > 0.:
                n, k = rig.names[cloth[j]], (f if clip.loop else f + 1) % count
                found.append(finding('joint', k, None, (n, 'jump'), where(n, k), change[f, j], POPS + 2. * usually[j], 'mm a frame'))
    # The hips are the only joint of the body that moves by itself.
    hips = np.array([where('pelvis', k) for k in range(count)])
    far = 1000. * np.linalg.norm((np.roll(hips, -1, axis=0) - hips) if clip.loop else np.diff(hips, axis=0), axis=1)
    k = int(far.argmax())
    if far[k] > HIPS:
        found.append(finding('joint', (k + 1) % count, None, ('pelvis', 'speed'), hips[k], far[k], HIPS, 'mm a frame'))
    return found
