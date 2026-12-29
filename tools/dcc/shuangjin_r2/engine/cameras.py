"""Every lab camera as plain numbers, shared by the editor and the records.

Unreal axes in centimetres. A person stands at the origin and faces +Y, and azimuth 0
looks them in the face. The close views repeat the Blender cameras in ../views.py, so
an Unreal picture and a Blender picture of one person can be laid side by side.
"""
from math import asin, atan, atan2, cos, degrees, hypot, radians, sin, tan

PORTRAIT = {2: -12, 3: 21, 4: 19, 5: -19, 6: 11, 8: -19, 9: 14, 10: -21, 11: 17, 12: -15, 13: -18,
            14: 19, 15: -20, 16: 14, 17: 9, 18: 17, 19: -17, 20: 19, 21: -16, 22: 17, 23: -21, 24: 19}
HAIR = {'hair': (-31., 5.), 'hair_side': (79., 7.), 'hair_back': (-156., 12.)}
MIRROR = (7, 10, 13, 18, 23, 24)
POLE = (24,)              # a pole in the right hand hides the head from that side, so its side view comes from the left
BRIMS = (2, 6, 17)
GAME_LENS = 75.          # docs/camera-baseline.md, horizontal at 16:9
GAME_FRAME = (2560, 1440)
# The game's detail levels: full up to 5 m, level 1 up to 8 m, level 2 beyond. Judged by eye at the game's lens.
SWITCH = (5., 8.)
# The darkest and brightest EV100 the game's eye may settle on in each light. See stage.py for the source.
METER = dict(noon=(.2, 2.6), shade=(.2, 2.6), rain=(0., 2.), night=(-3.6, -1.6))


def orbit(target, metres, azimuth, elevation, size, span=None, lens=None):
    """A camera `metres` from the target. `span` is the width in metres it covers there."""
    a, e, d = radians(azimuth), radians(elevation), metres * 100.
    at = (target[0] + d * sin(a) * cos(e), target[1] + d * cos(a) * cos(e), target[2] + d * sin(e))
    return dict(at=[round(v, 3) for v in at], pitch=-elevation, yaw=round(degrees(atan2(-cos(a), -sin(a))), 4),
                lens=round(lens or degrees(2 * atan(span / (2 * metres))), 4), size=list(size), metres=metres)


def game(metres, height=160., pitch=-3., aside=75., width=GAME_FRAME[0]):
    """The player's resting lens with the subject `metres` away, beside the hero's place in the frame.

    A smaller `width` keeps only the middle of that frame, at the same size on screen.
    """
    lens = GAME_LENS if width == GAME_FRAME[0] else degrees(2 * atan(tan(radians(GAME_LENS / 2)) * width / GAME_FRAME[0]))
    return dict(at=[aside, metres * 100., height], pitch=pitch, yaw=-90., lens=round(lens, 4),
                size=[width, GAME_FRAME[1]], metres=metres)


def hair_view(name, i, marks):
    """The three views of the hair. Brims, a tall knot or a long beard change the frame."""
    tall, (nx, ny, nz) = marks['height_cm'], marks['nose']
    turn, lift = HAIR[name]
    if i in MIRROR and name != 'hair_back' and not (name == 'hair_side' and i in POLE):
        turn = -turn
    lift = {'hair': -3., 'hair_side': -1., 'hair_back': 1.}[name] if i in BRIMS else lift
    low = nz - (22.4 if i in (3, 19) else 20.3 if i == 25 else 15.2 if i in (9, 14, 22, 24) else 12.5)
    top = tall + 3.6
    return orbit((nx, ny - 10.5, (low + top) / 2), 2., turn, lift, (1440, 1440),
                 max((top - low) / 100., .555 if i in BRIMS else 0.))


def view(name, i, marks):
    """One named view of person i. `marks` are the landmarks measured by export.py."""
    tall, (nx, ny, nz) = marks['height_cm'], marks['nose']
    square = (1440, 1440)
    if name == 'portrait':
        span = max(.627, .00348 * tall) + (.081 if i in BRIMS else 0.)
        return orbit((2.9 if i == 24 else 0., 0., tall + 3.8 - span * 50.), 2., PORTRAIT.get(i, -16), 1.6, square, span)
    if name in ('face', 'face_l', 'face_r', 'face_34'):
        turn = dict(face=0., face_l=90., face_r=-90., face_34=-40.)[name]
        return orbit((nx, ny - 3. - (5. if abs(turn) > 60 else 0.), nz + .4), 2., turn, 1.2, (1600, 1600), tall * .00142)
    if name == 'eyes':
        return orbit((nx, ny - 2., nz + 3.6), 2., 0., 0., (1600, 800), tall * .00072)
    if name in HAIR:
        return hair_view(name, i, marks)
    if name in ('hand_l', 'hand_r'):
        return orbit(marks[name], 2., 35. if name == 'hand_l' else -35., 6., square, .34)
    if name == 'collar':
        return orbit((nx, ny - 8., nz - 4.), 2., -30., 1.6, square, .48)
    if name in ('sleeve_l', 'sleeve_r'):
        return orbit((0., 0., tall * .69), 2., 75. if name == 'sleeve_l' else -75., 3., square, .79)
    if name == 'waist':
        return orbit((0., 0., tall * .51), 2., 13., 4., square, .64)
    if name in ('torso', 'torso_back', 'legs'):
        return orbit((0., 0., tall * (.27 if name == 'legs' else .66)), 2., 155. if name == 'torso_back' else -14., 3.,
                     square, tall * .0052)
    if name.startswith('spot_'):        # spot_22_50: 50 cm of the figure at 22% of its height, for a close look at cloth
        height, wide = map(float, name.split('_')[1:])
        return orbit((0., 0., tall * height / 100.), 2., -14., 3., square, wide / 100.)
    if name.startswith('turn_'):
        return orbit((0., 0., 100.7), 6., float(name[5:]), degrees(asin((157. - 100.7) / 600.)), (960, 1440), 1.4813)
    if name in ('shoulder_2m', 'shoulder_6m'):
        return game(float(name[-2]))
    if name in ('group_2m', 'group_6m'):
        return game(float(name[-2]), aside=0.)
    if name == 'walk':       # from the sunlit side, low enough to see the edge of the shade on the ground
        return orbit((0., 0., 100.), 5., -75., degrees(asin(57. / 500.)), (1440, 1080), 3.9)
    if name.startswith('game_'):
        return game(float(name[5:]), aside=0., width=768)
    raise ValueError(f'Unknown view {name}')


def level(metres):
    """The detail level the game shows at this distance."""
    return sum(metres >= m for m in SWITCH)


def places(count, line=False):
    """Where each person of a group stands. Up to four stand in one row, more in two, the second in the gaps of the first.
    With `line` all stand in one row, for colours: nobody stands in another's shadow."""
    front = count if count <= 4 or line else -(-count // 2)
    gap = 99. if front < 4 else 82.
    rows = [((front - 1) / 2 - k) * gap for k in range(front)], [((front - 1) / 2 - k - .5) * gap for k in range(count - front)]
    return [(round(x, 1), -115. * n) for n, row in enumerate(rows) for x in row]


def group(count, line=False):
    """The whole group from 1.57 m eye height."""
    width = 2 * max(abs(x) for x, _ in places(count, line)) / 100. + 1.7
    metres = 6.4 if line else max(6., width * 1.25)         # a row keeps the garden wall behind the camera, whose light it needs
    return orbit((0., 0., 92.), metres, 0., degrees(asin(65. / (metres * 100.))), GAME_FRAME, max(width, 2.15 * 16 / 9))


def pixels_per_cm(camera):
    """Scale of the picture at the subject."""
    return camera['size'][0] / (200. * camera['metres'] * tan(radians(camera['lens'] / 2)))


def person_box(camera, tall):
    """The part of a level camera's frame that a standing person at the origin fills, in pixels."""
    w, h = camera['size']
    scale, reach = pixels_per_cm(camera), hypot(camera['at'][0], camera['at'][1])
    mid = w / 2 + (camera['at'][0]) * scale
    horizon = h / 2 + scale * reach * tan(radians(camera['pitch']))
    top, base = horizon - (tall + 12 - camera['at'][2]) * scale, horizon + (camera['at'][2] + 4) * scale
    return [int(max(0, mid - 48 * scale)), int(max(0, top)), int(min(w, mid + 48 * scale)), int(min(h, base))]
