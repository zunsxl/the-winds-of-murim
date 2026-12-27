"""Hua Yan (25), the playable heroine: her paths, her source and what is locked.

The owner locked her outfit, jewellery, hair ornaments and sandals on 26 December
2026. `locked` marks them on the pinned mesh and hero_lock.py proves that nothing in
them moved. The marks come from the material slots of the approved Peach Vale body,
whose triangles the pinned study keeps in the same order.
"""
import hashlib
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import core

HERE = core.WORK / 'hero'
MAPS = HERE / 'maps'                       # her working atlas, the pinned file names
DUMP = HERE / 'source.npz'
PART = HERE / 'hair_part.npz'               # triangles of the moulded back hair, from hero_part.py
GROOM = HERE / 'groom.npz'                  # its cards, from hero_groom.py
SURFACE = HERE / 'surface.npz'              # her finished body, from hero_build.py, so that every card can start on it
POSES = HERE / 'poses.npz'                  # her body, pinned weights and the working poses, from hero_build.py
EASE = HERE / 'ease.npz'                    # eased weights of bare skin, from hero_ease.py
SOURCE = core.PINNED_ART / 'HuaYan' / 'SK_HuaYan_Shuangjin.blend'
PINNED_MAPS = core.PINNED_STAGE / 'HuaYan' / 'Textures'
APPROVED = core.ROOT / 'ArtSource/Characters/CHAR_PeachVale_HuaYan/rig/SK_HuaYan.blend'
STEM = 'SK_SJ2_25_HuaYan'
TAGS = core.TAGS
SIZE = 4096
# Slots of the approved body: bare skin with the painted cloth, face island, fused hair, sculpted gold,
# separate jewellery, hair strips. EXTRA marks triangles that the study added at the knees and strips.
SKIN, FACE, HAIR, GOLD, JEWELRY, CARDS = range(6)
LOW = 1.28                                 # metres, the lower end of every texture edit


def stamp(eased=True):
    """The name of her skin weights: the start of the fingerprint of ease.npz, or pinned. Every scene carries it."""
    return hashlib.sha256(EASE.read_bytes()).hexdigest()[:12] if eased and EASE.is_file() else 'pinned'


def dump():
    with np.load(DUMP) as data:
        return {k: data[k] for k in data.files}


def source_slots(d):
    """The approved slot of every pinned triangle. The study's own additions take the slot they stand on."""
    out = np.where(d['body_slot'] == 2, CARDS, np.where(d['body_slot'] == 1, JEWELRY, SKIN))
    out[:len(d['old_slot'])] = d['old_slot']
    return out


def locked(d):
    """Pinned triangles of outfit, jewellery and hair ornaments. Needs one run of hero_maps.py."""
    slots = source_slots(d)
    z = d['body_v'][d['body_tri']][..., 2].mean(1)
    hair = slots == CARDS
    hair[np.load(PART)['hair']] = True
    with np.load(HERE / 'skin_texels.npz') as data:
        key, triangle = data['key'], data['triangle']
    held = np.isin(key, np.load(HERE / 'locked_texels.npz')['key'])
    share = np.bincount(triangle, held, len(slots))/np.maximum(np.bincount(triangle, minlength=len(slots)), 1)
    return (np.isin(slots, (GOLD, JEWELRY)) | (z < LOW) | (share > .5)) & ~hair


def hair_faces(body):
    """Moulded hair and strips on a body mesh in Blender, pinned or rebuilt."""
    mesh = body.data
    layer = mesh.attributes.get('source_slot')
    if layer:
        slot = np.empty(len(mesh.polygons), 'i')
        layer.data.foreach_get('value', slot)
    else:
        slot = source_slots(dump())
    return (slot == HAIR) | (slot == CARDS)


def beside_neck(p):
    """1 where hair is seen from the front between throat, ear and outline, 0 behind and on the shoulders."""
    def ease(low, high, x):
        x = np.clip((x - low)/(high - low), 0., 1.)
        return x*x*(3. - 2.*x)
    return ease(.075, .035, p[..., 1])*ease(.035, .055, abs(p[..., 0]))*ease(1.27, 1.33, p[..., 2])


def closest(p, tri):
    """The nearest point of every triangle to one point."""
    a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
    n = np.cross(b - a, c - a)
    size = (n*n).sum(1)
    inside = size > 1e-24                       # a triangle without area has only its edges
    on = p - n*(((p - a)*n).sum(1)/np.maximum(size, 1e-30))[:, None]
    best, least = on, np.full(len(tri), np.inf)
    for s, e in ((a, b), (b, c), (c, a)):
        way = e - s
        inside &= (np.cross(way, on - s)*n).sum(1) >= 0.
        t = (((p - s)*way).sum(1)/np.maximum((way*way).sum(1), 1e-30)).clip(0., 1.)
        q = s + way*t[:, None]
        far = ((p - q)**2).sum(1)
        best = np.where((far < least)[:, None], q, best)
        least = np.minimum(far, least)
    return np.where(inside[:, None], on, best)
