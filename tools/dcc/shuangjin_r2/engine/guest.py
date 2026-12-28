"""The cast with Hua Yan (25), whom the first pass keeps beside its roster of 24. She stands for the standard beside
featured people. Used by the command line, by Blender and by the lab editor."""
import hashlib
from types import SimpleNamespace

import core

HUA_YAN = SimpleNamespace(i=25, key='HuaYan', role='Hua Yan', height=1.6801, stem='SK_HuaYan_Shuangjin')
RIGS = core.ART / 'rig'


def source_stamp(path):
    """Distinguish a local bake from a delivered file even if their names, sizes and dates match."""
    stat = path.stat()
    return hashlib.sha256(f'{path.resolve()}\0{stat.st_size}\0{stat.st_mtime_ns}'.encode()).hexdigest()


def person(i):
    return HUA_YAN if i == HUA_YAN.i else core.person(i)


def locked(i, slot):
    """Hua Yan's costume is locked by the owner, so its slots keep the material of the first pass in every version."""
    return i == HUA_YAN.i and slot.startswith('M_SJ_')


def stem(i, source):
    p = person(i)
    return p.stem if source == 'pinned' else core.stem(p)


def scene(i, source, scenes):
    """The Blender file behind a person."""
    if source != 'pinned':
        if scenes.resolve() == RIGS:
            return RIGS / f'{stem(i, source)}.blend'
        return scenes / f'{i:02d}.blend'
    folder = 'HuaYan' if i == HUA_YAN.i else 'rig'
    return core.PINNED_ART / folder / f'{person(i).stem}.blend'


def delivery(i, source):
    """The folder with the full mesh, and the one with its LOD folders."""
    stage = core.PINNED_STAGE if source == 'pinned' else core.STAGE
    return stage / ('HuaYan' if i == HUA_YAN.i and source == 'pinned' else 'FBX'), stage


def textures(i, source):
    if source != 'pinned':
        if i == HUA_YAN.i and core.MAPS == core.WORK / 'maps':
            return core.WORK / 'hero' / 'maps'
        return core.MAPS / person(i).key
    return core.PINNED_STAGE / ('HuaYan/Textures' if i == HUA_YAN.i else f'Textures/{person(i).key}')
