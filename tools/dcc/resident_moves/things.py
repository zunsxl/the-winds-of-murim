"""Which points of a resident are a thing that can come off: in the left hand, in the right hand, or the load.

    mask(person, 'Garments', 'Load')      a boolean per point of that part. person is a person.Person or a number
    hide(person, which=THINGS)            the same for all parts, as render.sheet and render.figure want it

What comes off is data, see things.json. Hats and the pilot's cape stay: there is no head and no shoulder under them.
"""
import functools
import json
from pathlib import Path

import numpy as np

import person as people

THINGS = 'Left', 'Right', 'Load'
HELD = dict(Left=1, Right=2)
AXES = 'xyz'


@functools.cache
def table():
    return {int(i): row for i, row in json.loads((Path(__file__).parent / 'things.json').read_text(encoding='utf8'))['residents'].items()}


def pieces_of(part, names):
    """Points of the named garment pieces. A name that nobody wears is a mistake in things.json."""
    if missing := set(names) - set(part.pieces):
        raise ValueError(f'No such pieces: {sorted(missing)}')
    return np.isin(part.piece, [k for k, name in enumerate(part.pieces) if name in names])


def gear_of(part, joints, rule):
    """Whole groups of joined triangles that hang mostly on one of these joints and lie beyond every limit."""
    out, isles = np.zeros(len(part.v), bool), part.islands()
    wanted = [joints.index(name) for name in rule['joints']]
    for k in np.unique(isles):
        mine = isles == k
        most = np.bincount(part.ids[mine].ravel(), part.w[mine].ravel(), len(joints)).argmax()
        low = 100. * part.v[mine].min(0)
        out |= mine & (most in wanted and all(low[AXES.index(axis)] > least for axis, least in rule.get('above', {}).items()))
    return out & (part.held == 0)


@functools.cache
def _mask(i, name, which):
    who = people.Person(i)
    part, row = who.parts[name], table()[i]
    if row['key'] != who.key:
        raise ValueError(f'things.json calls {who.key} {row["key"]}')
    if which in HELD:
        return part.held == HELD[which]
    if which != 'Load':
        raise ValueError(f'{which} is none of {THINGS}')
    if name == 'Garments':
        return pieces_of(part, row.get('pieces', ()))
    if name == 'Equipment' and 'gear' in row:
        return gear_of(part, who.rig.names, row['gear'])
    return np.zeros(len(part.v), bool)


def mask(person, part_name, which):
    """A boolean per point. which: 'Left', 'Right' or 'Load'."""
    return _mask(getattr(person, 'i', person), part_name, which).copy()


def hide(person, which=THINGS):
    """{part: points to leave out} for render.figure and render.sheet."""
    out = {name: np.any([mask(person, name, w) for w in which], axis=0) for name in person.parts}
    return {name: gone for name, gone in out.items() if gone.any()}


def has(person, which):
    return any(mask(person, name, which).any() for name in person.parts)


def grip(person, side):
    """Where the closed fingers of the delivered stance hold a shaft: (point, unit axis from the little finger to the index finger), side 'l' or 'r'.
    In the bind pose, so the motion of `hand_l` or `hand_r` carries both along, as it carries a held thing."""
    rig = person.rig
    world = rig.world()
    at = lambda name: world[rig.names.index(name)] @ np.r_[rig.rest[rig.names.index(name)][:3, 3], 1.]
    back = np.linalg.inv(world[rig.names.index('hand_' + side)])
    index, little, middle, thumb = ((back @ at(f'{name}_{side}'))[:3] for name in ('index_02', 'pinky_02', 'middle_02', 'thumb_03'))
    return .5 * (middle + thumb), (index - little) / np.linalg.norm(index - little)
