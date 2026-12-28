"""Join a resident's independent geometry and export checks. No visual verdict."""
from pathlib import Path

import check_hair
import check_seen


def result(native, hair, head, seen, validator):
    """Return a status and reasons. A native pass cannot overrule a failed export."""
    asset = native['asset']
    hashes = {Path(k).name: value for k, value in native.get('sha256', {}).items()}
    glb = hashes.get(asset + '.glb')
    faults, missing = [], []
    if not native.get('passed') or native.get('faults'):
        faults.append('native or exported model')
    clips = native.get('clip_files', {})
    if not all(native.get(part) for part in ('native', 'glb', 'gltf', 'fbx', 'limits')):
        missing.append('native or export sections')
    if not all(native.get('levels', {}).get(key) for key in ('LOD1', 'LOD2')):
        missing.append('detail levels')
    if not all(clips.get(key) for key in ('Idle', 'Walk', 'Raise')):
        missing.append('animation clips')
    measured = {tuple(Path(k).parts[-2:]) for k in native.get('sha256', {})}
    required = {('rig', asset + '.blend'), ('GLB', asset + '.glb')}
    required.update((name, asset + '.fbx') for name in ('FBX', 'LOD1', 'LOD2'))
    required.update(('Clips', f'A_{asset}_{key}.fbx') for key in clips)
    if not required <= measured:
        missing.append('measured file hashes')
    for check, row in [('hair', hair), ('head', head), ('Khronos', validator)]:
        if not row or not glb or row.get('sha256') != glb:
            missing.append(check + ' for this GLB')
        elif check == 'hair' and not check_hair.clean(row):
            faults.append('hair cards or roots')
        elif check == 'head' and row['faults']:
            faults.append('head against reference')
        elif check == 'Khronos' and (row['errors'] or row['warnings']):
            faults.append('GLB validation')
    if not seen or seen['asset'] != asset:
        missing.append('cloth visibility')
    elif not check_seen.within_limit(seen) or not seen['passed']:
        faults.append('cloth visibility')
    elif not seen.get('seen_sha256') or seen['seen_sha256'] != native.get('native', {}).get('seen_sha256'):
        missing.append('cloth visibility for these poses')
    if faults:
        return 'FAIL', faults + missing
    if missing:
        return 'INCOMPLETE', missing
    return 'PASS', []
