"""What may differ between the approved Hua Yan and any later copy of her. NumPy only, so the rules can be tested anywhere.

A copy is a dict: v (n x 3, metres, approved space), w (n x joints), faces (f x 3 vertex numbers), uv (f x 3 x 2),
slot (f names) and, if they were read, normal (f x 3 x 3) and colour (f x 3 x 4). Joints follow one shared list of names.
"""
import copy as copying
import hashlib

import numpy as np

MOVE_MM = .01      # of any vertex
WEIGHT = 1e-4      # Unreal stores weights in steps of 1/65535, and a vertex has up to four
UV = 5e-6          # single precision after flipping V, on coordinates up to 12
NORMAL_DEG = .1
COLOUR = .004      # vertex colour: Unreal cuts it down to steps of 1/255
VALUE = 1e-5       # numbers in a material
# Text that only the two local repairs in ue_materials.py contain. They stay off unless the owner allows them.
REPAIRS = ('float2(1051.5, 1314.5)', 'float2(1211., 3285.)')
SPLIT = {'M_SJ_HuaYan_Eye': 'M_SJ_HuaYan_Body', 'M_SJ_HuaYan_Hair': 'M_SJ_HuaYan_Body', 'M_SJ_HuaYan_Strands': 'M_SJ_Damask'}

# Independent of the brush, its cached mask and its inputs. PREVIOUS_SKIN covers the playable rig
# at 714b5ce28, including the existing hair and sandals, in BodyClean then HuaYan_Lashes order.
PREVIOUS_SKIN = 'c178212e262013f9e2db5a1cdfe97f966beed9931284fb34a1b90229002fd306'
HIP_EDIT = 'e42476a0e78dbb42ee4f4d2eef6a06077bf12c7ffb53f4d79e36fc6cbf50e1b7'
HIP_COLUMNS = ('pelvis', 'thigh_l', 'thigh_twist_01_l', 'thigh_r', 'thigh_twist_01_r')


def proven_hips(source, rig, names):
    """Check the editable rig before any export rounding. Return only the exact rows the copies must reproduce."""
    if source['w'].shape != rig.shape:
        return None, {}, ['the playable skin changed dimensions']
    x, _, z = source['v'].T
    body = np.repeat(source['poly_slot'] == 'M_SJ_HuaYan_Body', source['poly_size'])
    eligible = np.zeros(len(z), bool)
    eligible[source['loop_v'][body]] = True
    eligible[source['loop_v'][~body]] = False
    eligible &= (np.abs(x) < .18) & (z > .66) & (z < .98)
    columns = [names.index(joint) for joint in HIP_COLUMNS]
    rows = np.flatnonzero(eligible & (source['w'][:, columns] != rig[:, columns]).any(1))
    patch = np.ix_(rows, columns)
    digest = hashlib.sha256(rows.astype('<i4').tobytes() + rig[patch].astype('<f4').tobytes()).hexdigest()
    # Restoring just these five columns must recover the entire previous skin byte for byte.
    previous = rig.astype('<f4')
    previous[patch] = source['w'][patch]
    prior = hashlib.sha256('\0'.join(names).encode() + previous.tobytes()).hexdigest()
    faults = []
    if prior != PREVIOUS_SKIN:
        faults.append('the playable skin outside the five repaired hip influences changed')
    if digest != HIP_EDIT:
        faults.append('the hip vertices or their exact weights differ from the pinned repair')
    report = dict(previousSkinSha256=prior, hipEditSha256=digest, vertices=len(rows))
    return (None if faults else (rows, rig[rows])), report, faults


def unpack(runs, count):
    """Vertex runs [first, last, first, last ...] from loose_hair.json as a mask."""
    mask = np.zeros(count, bool)
    for first, last in zip(runs[::2], runs[1::2]):
        mask[first:last + 1] = True
    return mask


def pack(mask):
    edge = np.flatnonzero(np.diff(np.r_[False, mask, False].astype('i1')))
    return [int(v) for pair in zip(edge[::2], edge[1::2] - 1) for v in pair]


def hangs_loose(v):
    """Where loose hair can be at all: behind the face, below the crown, above the hips."""
    return (v[:, 2] > .98) & (v[:, 2] < 1.56) & (np.abs(v[:, 0]) < .20) & (v[:, 1] > -.115)


def handed_to_foot(v, before, after, names, tolerance):
    """Sandal and ankle vertices whose only change is weight the shin of one leg gave to the foot of the same leg."""
    out = np.zeros(len(v), bool)
    for side, sign in (('l', 1.), ('r', -1.)):
        shin, foot = (names.index(f'{joint}_{side}') for joint in ('calf_twist_01', 'foot'))
        change = after - before
        others = np.delete(np.abs(change), (shin, foot), axis=1).max(1) <= tolerance
        handed = (change[:, shin] <= tolerance) & (np.abs(change[:, [shin, foot]].sum(1)) <= 2. * tolerance)
        out |= (v[:, 0] * sign > 0.) & (v[:, 2] < .151) & others & handed
    return out


def weights(v, before, after, names, loose, tolerance=WEIGHT, hips=None):
    """Compare with the study, substituting only the proven hip rows, and check the hair and sandal rules."""
    faults = []
    allowed = loose & hangs_loose(v)
    gap = np.abs(after - before).max(1)
    moved = gap > tolerance
    hip_count = 0
    if hips is not None:
        rows, expected = hips
        hip_count = int(moved[rows].sum())
        gap[rows] = np.abs(after[rows] - expected).max(1)
    feet = handed_to_foot(v, before, after, names, tolerance) & ~allowed
    stray = (gap > tolerance) & ~allowed & ~feet
    if stray.any():
        faults.append(f'{int(stray.sum())} vertices have unapproved weights, first at '
                      + str(v[stray][:3].round(3).tolist()))
    hair = np.array([n.startswith('hair_') for n in names])
    pulled = (after[:, hair] > tolerance).any(1) & ~allowed
    if pulled.any():
        faults.append(f'hair joints pull {int(pulled.sum())} vertices that are not loose hair')
    if not np.isfinite(after).all() or (after < 0.).any():
        faults.append('weights must be finite and nonnegative')
    count, total = (after > 0.).sum(1), after.sum(1)
    if count.min() < 1 or count.max() > 4 or np.abs(total - 1.).max() > 4. * tolerance:
        faults.append(f'{int(count.min())} to {int(count.max())} influences, sums off by {np.abs(total - 1.).max():.2e}')
    quiet = ~allowed & ~feet
    return dict(total=int(moved.sum()), looseHair=int((moved & allowed).sum()), sandalsAndAnkles=int((moved & feet).sum()),
                hipsAndThighs=hip_count, anywhereElse=int(stray.sum()), mayChange=int(allowed.sum()),
                largestDifferenceElsewhere=float(gap[quiet].max(initial=0.))), faults


def same_weights(rig, copy, tolerance=WEIGHT):
    """A copy must hold the proven rig's weights everywhere, hair and sandals included."""
    gap = float(np.abs(rig - copy).max())
    return dict(largestDifference=gap), [] if gap <= tolerance else [f'weights differ from the proven rig by up to {gap:.4f}']


def surface(source, copy):
    """Every vertex, and every face with its slot, corner UVs and normals.

    `source` is given as polygons: poly_start, poly_size, poly_slot and, per loop, loop_v, loop_uv, loop_n. Unreal and the exporters may cut a quad along either diagonal, so faces are matched to the
    polygon that holds all three of their corners.
    """
    faults, v = [], copy['v']
    if len(v) != len(source['v']):
        return {}, [f"{len(v)} vertices instead of {len(source['v'])}"]
    move = np.linalg.norm(v - source['v'], axis=1) * 1000.
    if move.max() > MOVE_MM:
        faults.append(f'{int((move > MOVE_MM).sum())} vertices moved, by up to {move.max():.4f} mm')
    start, size, loop_v = source['poly_start'], source['poly_size'], source['loop_v']
    corners, owner, places = [], [], []
    for a, b, c in ((0, 1, 2), (0, 2, 3), (0, 1, 3), (1, 2, 3)):
        fits = np.flatnonzero(size > max(a, b, c))
        at = start[fits][:, None] + np.array([a, b, c])
        corners.append(loop_v[at])
        owner.append(fits)
        places.append(at)
    corners, owner, places = map(np.concatenate, (corners, owner, places))
    if size.max(initial=3) > 4 or size.min(initial=3) < 3:
        raise ValueError('Only triangles and quads are expected')

    def key(rows):
        rows = np.sort(rows, axis=1).astype('i8')
        return (rows[:, 0] * 200003 + rows[:, 1]) * 200003 + rows[:, 2]

    known = key(corners)
    order = np.argsort(known, kind='stable')
    wanted = key(copy['faces'])
    first = np.searchsorted(known[order], wanted)
    hit = (first < len(known)) & (known[order][np.minimum(first, len(known) - 1)] == wanted)
    if not hit.all():
        faults.append(f'{int((~hit).sum())} faces do not exist in the approved mesh')
    paint = 'colour' in copy and 'loop_colour' in source
    gap_c = np.zeros(len(wanted))
    # Two approved faces can share all three corners, back to back. Take the one with the nearest UVs.
    best = np.full(len(wanted), -1)
    gap_uv, gap_n = np.full(len(wanted), np.inf), np.zeros(len(wanted))
    for step in range(4):
        spot = np.minimum(first + step, len(known) - 1)
        same = hit & (first + step < len(known)) & (known[order][spot] == wanted)
        if not same.any():
            break
        row = order[spot[same]]
        mine, theirs = copy['faces'][same], corners[row]
        turn = np.argmax(mine[:, :, None] == theirs[:, None, :], axis=2)
        loops = np.take_along_axis(places[row], turn, axis=1)
        off = np.abs(copy['uv'][same] - source['loop_uv'][loops]).max((1, 2))
        better = off < gap_uv[same]
        index = np.flatnonzero(same)[better]
        gap_uv[index], best[index] = off[better], row[better]
        if 'normal' in copy:
            dot = (copy['normal'][same] * source['loop_n'][loops]).sum(2)
            size_n = np.linalg.norm(copy['normal'][same], axis=2) * np.linalg.norm(source['loop_n'][loops], axis=2)
            gap_n[index] = np.degrees(np.arccos(np.clip(dot / np.maximum(size_n, 1e-12), -1., 1.))).max(1)[better]
        if paint:
            painted = np.abs(copy['colour'][same] - source['loop_colour'][loops]).max((1, 2))
            gap_c[index] = painted[better]  # not a number where the source has no colour to compare
    found = best >= 0
    wrong = found & (gap_uv > UV)
    if wrong.any():
        faults.append(f'{int(wrong.sum())} faces have other UVs, by up to {gap_uv[found].max():.6f}')
    slots = np.array([SPLIT.get(s, s) for s in copy['slot']])
    moved = found & (slots != source['poly_slot'][owner[best]])
    if moved.any():
        faults.append(f'{int(moved.sum())} faces changed material')
    covered = np.bincount(owner[best[found]], minlength=len(size))
    if not np.array_equal(covered, size - 2):
        faults.append(f'{int((covered != size - 2).sum())} approved faces are missing or doubled')
    bent = found & (gap_n > NORMAL_DEG)
    if bent.any():
        faults.append(f'{int(bent.sum())} faces have other normals, by up to {gap_n.max():.3f} degrees')
    known_colour = found & ~np.isnan(gap_c)
    faded = known_colour & (gap_c > COLOUR)
    if paint and faded.any():
        faults.append(f'{int(faded.sum())} faces have other vertex colours, by up to {gap_c[known_colour].max():.4f}')
    out = dict(vertices=len(v), faces=len(wanted), maxPositionDeltaMm=round(float(move.max()), 6),
               maxUvDelta=float(gap_uv[found].max(initial=0.)), changedUvFaces=int(wrong.sum()), changedSlots=int(moved.sum()),
               unknownFaces=int((~hit).sum()))
    if 'normal' in copy:  # never report a number for what was not compared
        out['maxNormalDegrees'] = round(float(gap_n.max(initial=0.)), 4)
    if paint:
        out.update(colourFaces=int(known_colour.sum()), maxColourDelta=round(float(gap_c[known_colour].max(initial=0.)), 6))
    return out, faults


def inputs(want, have):
    """Files the proof itself rests on, by SHA-256."""
    return [f'{name} is not the pinned file' if have.get(name) else f'{name} is missing' for name in want if have.get(name) != want[name]]


def materials(want, have):
    """Every material against the accepted record: graph, settings, numbers, colours and textures. Repairs are never accepted."""
    faults = []

    def differ(a, b):
        if isinstance(a, (int, float)) and isinstance(b, (int, float)):
            return abs(a - b) > VALUE
        if isinstance(a, list) and isinstance(b, list):
            return len(a) != len(b) or any(differ(x, y) for x, y in zip(a, b))
        return a != b

    for name in sorted({*want, *have}):
        if name not in have or name not in want:
            faults.append(f'material {name} is ' + ('missing' if name in want else 'not in the record'))
            continue
        for part in sorted({*want[name], *have[name]}):
            a, b = want[name].get(part), have[name].get(part)
            if isinstance(a, dict) and isinstance(b, dict):
                wrong = [key for key in sorted({*a, *b}) if key not in a or key not in b or differ(a[key], b[key])]
                faults += [f'{name}: {part} {key} is {b.get(key)}, not {a.get(key)}' for key in wrong]
            elif differ(a, b):
                faults.append(f'{name}: {part} differs from the record')
        if any(mark in str(have[name]) for mark in REPAIRS):
            faults.append(f'{name}: a local repair is switched on')
    return faults


def wrong_inputs(want, have, pinned, found):
    """Damage good materials and input files on purpose. Every one of these must be refused."""
    def spoil(change):
        out = copying.deepcopy(have)
        change(out)
        return bool(materials(want, out))

    def scalar(rows):
        rows['MI_HuaYan_Body']['scalars']['SkinRoughness'] += .05

    def vector(rows):
        rows['MI_HuaYan_Body']['vectors']['SkinReachCm'][0] += .01

    def repair(which):
        def change(rows):
            rows['M_HuaYan_Body']['graph'].append('Custom return ' + REPAIRS[which])
        return change

    def repaired_record():
        rows = copying.deepcopy(have)
        repair(0)(rows)
        return bool(materials(rows, rows))  # even a record that allows it

    first = next(iter(pinned))
    return {'a material number changes': spoil(scalar), 'a material colour changes': spoil(vector),
            'the fleck repair is on': spoil(repair(0)), 'the crease repair is on': spoil(repair(1)),
            'the record itself allows a repair': repaired_record(),
            'an input file is not the pinned one': bool(inputs(pinned, {**found, first: '0' * 64}))}


def wrong_copies(source, copy, before, after, names, loose, hips=None):
    """Damage a good copy on purpose, one way at a time. Every one of these must be refused."""
    v, hair = source['v'], [i for i, n in enumerate(names) if n.startswith('hair_')]
    costume = int(np.flatnonzero(~loose & (v[:, 2] > 1.2) & (v[:, 2] < 1.45) & (v[:, 1] > 0.))[0])
    thigh = int(np.flatnonzero(~loose & (v[:, 2] > .6) & (v[:, 2] < .7))[0])
    shoe = int(np.flatnonzero((v[:, 2] < .05) & (after[:, names.index('foot_l')] > .5))[0])

    def bad_weight(vertex, joint, share):
        out = after.copy()
        out[vertex] *= 1. - share
        out[vertex, joint] += share
        return weights(v, before, out, names, loose, hips=hips)[1]

    def bad_surface(name, change):
        out = {k: (value.copy() if hasattr(value, 'copy') else value) for k, value in copy.items()}
        change(out[name])
        return surface(source, out)[1]

    def nudge(rows):
        rows[costume, 0] += .00002

    def slide(rows):
        rows[len(rows) // 2, 0, 0] += .0001

    def repaint(rows):
        rows[0] = 'M_SJ_HuaYan_Jewelry' if rows[0] != 'M_SJ_HuaYan_Jewelry' else 'M_SJ_HuaYan_Body'

    def tilt(rows):
        rows[len(rows) // 3, 0] += (.02, -.02, .02)

    def rewire(rows):
        rows[0] = rows[1]

    def bleach(rows):
        spots = np.flatnonzero(~np.isnan(source['loop_colour']).any(1))
        loop = source['loop_v'][spots[-1]]
        rows[(copy['faces'] == loop).any(1)] += .05

    tests = {'a hair joint pulls the costume by 1%': lambda: bad_weight(costume, hair[0], .01),
             'the thigh gets 1% of another joint': lambda: bad_weight(thigh, names.index('head'), .01),
             'a sandal takes weight from the wrong leg': lambda: bad_weight(shoe, names.index('foot_r'), .01),
             'a copy loses the proven weights': lambda: same_weights(after, np.where(after > .5, after - .01, after))[1],
             'one vertex moves 0.02 mm': lambda: bad_surface('v', nudge),
             'one UV slides by 0.0001': lambda: bad_surface('uv', slide),
             'one normal bends by a degree': lambda: bad_surface('normal', tilt),
             'one face changes material': lambda: bad_surface('slot', repaint),
             'one face is doubled and one lost': lambda: bad_surface('faces', rewire),
             'one strand fades by 5%': lambda: bad_surface('colour', bleach)}
    if hips is not None:
        rows, _ = hips
        pelvis, leg = names.index('pelvis'), names.index('thigh_l')

        def wrong_hip():
            out = after.copy()
            # A normalised transfer between two already active, permitted joints must still fail.
            hip = rows[np.argmax(np.minimum(out[rows, pelvis], out[rows, leg]))]
            out[hip, pelvis] += .01
            out[hip, leg] -= .01
            return weights(v, before, out, names, loose, hips=hips)[1]

        tests['a repaired vertex gives the pelvis another 1%'] = wrong_hip
    return {name: bool(run()) for name, run in tests.items()}
