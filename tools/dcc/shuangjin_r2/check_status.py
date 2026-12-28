"""Join a resident's independent geometry and export checks. No visual verdict."""
from pathlib import Path

import check_hair
import check_seen

# Each export check: its name, what a failure is called, and whether its row is clean.
EXPORTS = (('hair', 'hair cards or roots', lambda row: check_hair.clean(row)),
           ('head', 'head against reference', lambda row: not row['faults']),
           ('Khronos', 'GLB validation', lambda row: not row['errors'] and not row['warnings']))


def unmeasured(native):
    """What the native check of a resident has left out."""
    asset, clips = native['asset'], native.get('clip_files', {})
    measured = {tuple(Path(k).parts[-2:]) for k in native.get('sha256', {})}
    required = {('rig', asset + '.blend'), ('GLB', asset + '.glb')}
    required.update((name, asset + '.fbx') for name in ('FBX', 'LOD1', 'LOD2'))
    required.update(('Clips', f'A_{asset}_{key}.fbx') for key in clips)
    whole = {'native or export sections': all(native.get(part) for part in ('native', 'glb', 'gltf', 'fbx', 'limits')),
             'detail levels': all(native.get('levels', {}).get(key) for key in ('LOD1', 'LOD2')),
             'animation clips': all(clips.get(key) for key in ('Idle', 'Walk', 'Raise')),
             'measured file hashes': required <= measured}
    return [what for what, there in whole.items() if not there]


def exports(glb, rows):
    """Faults and gaps of the checks that must have read this very GLB."""
    faults, missing = [], []
    for (check, fault, clean), row in zip(EXPORTS, rows):
        if not row or not glb or row.get('sha256') != glb:
            missing.append(check + ' for this GLB')
        elif not clean(row):
            faults.append(fault)
    return faults, missing


def cloth(native, seen):
    """Faults and gaps of the check that looks for lower layers showing through."""
    if not seen or seen['asset'] != native['asset']:
        return [], ['cloth visibility']
    if not check_seen.within_limit(seen) or not seen['passed']:
        return ['cloth visibility'], []
    if not seen.get('seen_sha256') or seen['seen_sha256'] != native.get('native', {}).get('seen_sha256'):
        return [], ['cloth visibility for these poses']
    return [], []


def result(native, hair, head, seen, validator):
    """Return a status and reasons. A native pass cannot overrule a failed export."""
    hashes = {Path(k).name: value for k, value in native.get('sha256', {}).items()}
    faults = [] if native.get('passed') and not native.get('faults') else ['native or exported model']
    missing = unmeasured(native)
    for more, gaps in (exports(hashes.get(native['asset'] + '.glb'), (hair, head, validator)), cloth(native, seen)):
        faults += more
        missing += gaps
    if faults:
        return 'FAIL', faults + missing
    if missing:
        return 'INCOMPLETE', missing
    return 'PASS', []
