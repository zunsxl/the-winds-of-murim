"""Bring the playable Hua Yan into the game project: mesh, skeleton, collision, textures and materials.

  python tools/ue_import/import_hero_character.py                 every step, then read the result back in a second session
  python tools/ue_import/import_hero_character.py physics         chosen steps: mesh, axes, physics, textures, mask,
                                                                  materials, export, verify
  python tools/ue_import/import_hero_character.py physics --new-collision    after the capsule list has changed
  python tools/ue_import/import_hero_character.py mesh --new-mesh replace the mesh. All clips must be checked again afterwards

Runs Unreal through tools/shuangjin/common/dcc.py. Sources are Staging/Characters/HuaYan/*.fbx and the pinned texture
files under Staging/Characters/Shuangjin, which are checked against files.sha256 before each import. `mask` brings in the one
added texture, drawn by tools/dcc/hero/character/worn_mask.py, and leaves the approved ones alone. The same file runs
inside the editor, where it does the work. After any import run the costume proof on the new `export`, then `verify`: it accepts
only the very assets the proof read, and writes Staging/Characters/HuaYan/unreal.json.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import subprocess
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STAGE = ROOT / 'Staging/Characters/HuaYan'
PINNED = ROOT / 'Staging/Characters/Shuangjin'
PINS = ROOT / 'ArtSource/Characters/Shuangjin/files.sha256'
REPORT = STAGE / 'unreal.json'
PROOF = ROOT / 'ArtSource/Characters/HuaYanHero/costume_proof.json'
READY = ROOT / 'Saved/HeroTeam/rig_ready.txt'
FOLDER = '/Game/Characters/HuaYan'
MESH, SKELETON, PHYSICS = 'SK_HuaYan', 'SKEL_HuaYan', 'PHYS_HuaYan'
STEPS = ('mesh', 'axes', 'physics', 'textures', 'mask', 'materials', 'export', 'verify')
ON_REQUEST = ('axes', 'verify')  # never part of a full run. Verify needs a fresh costume proof first
JOINTS = 89
AXES = STAGE / 'joint_axes.json'  # position and rotation of every joint at rest, as the clips expect them
POSES = ROOT / 'Saved/HeroTeam/character/work'
GIRTH_CLIPS, GIRTH_LIMIT = ('Idle', 'Jog', 'Sprint', 'PivotL'), .10
SLOTS = {  # section in the FBX: (material instance, texture family)
    'M_SJ_HuaYan_Body': ('MI_HuaYan_Body', 'HuaYan_Body'),
    'M_SJ_HuaYan_Eye': ('MI_HuaYan_Eye', 'HuaYan_Body'),
    'M_SJ_HuaYan_Hair': ('MI_HuaYan_Hair', 'HuaYan_Body'),
    'M_SJ_HuaYan_Jewelry': ('MI_HuaYan_Jewelry', 'HuaYan_Jewelry'),
    'M_SJ_HuaYan_HairCard': ('MI_HuaYan_HairCard', 'HuaYan_HairCard'),
    'M_SJ_Damask': ('MI_HuaYan_Lashes', 'SJ_Damask'),
    'M_SJ_HuaYan_Strands': ('MI_HuaYan_Strands', 'SJ_Damask'),
}
TEXTURES = {'HuaYan_Body': ('D', 'N', 'ORM', 'MSK'), 'HuaYan_Jewelry': ('D', 'N', 'ORM'),
            'HuaYan_HairCard': ('D', 'N', 'ORM'), 'SJ_Damask': ('D', 'N', 'ORM')}
ADDED = 'T_HuaYan_Worn_MSK'  # ours, beside the approved textures: which parts of the body map are worn
WEARS_MASK = ('M_SJ_HuaYan_Body', 'M_SJ_HuaYan_Hair')
# Capsules: joint, one end, other end, radius. Centimetres, facing +X with +Z up. Hair rests against the upper ones. Together
# they must reach from crown to sole and to the fingertips, because Unreal takes her visible bounds from them. Without the
# legs she vanished whenever the lens saw only her feet.
CAPSULES = (('head', (.5, 0., 151.5), (-1., 0., 159.4), 8.6), ('neck_01', (-1.2, -.3, 138.), (.5, -.3, 146.), 5.2),
            ('spine_05', (0., -6.5, 124.), (0., 6., 124.), 7.4), ('spine_03', (1., -4.5, 109.), (1., 4., 109.), 8.),
            ('pelvis', (1., -6.5, 92.), (1., 6., 92.), 9.), ('upperarm_l', (-1., -14.6, 127.), (-1., -28., 108.), 4.5),
            ('upperarm_r', (-1., 14., 127.), (-1., 27.4, 108.), 4.5),
            ('lowerarm_l', (-1., -28.6, 107.), (4., -46.5, 82.), 4.2), ('lowerarm_r', (-1., 28., 107.), (4., 46., 82.), 4.2),
            ('thigh_l', (1., -10., 82.), (1., -8.9, 50.), 7.5), ('thigh_r', (1., 9.4, 82.), (1., 8.3, 50.), 7.5),
            ('calf_l', (.5, -8.9, 44.), (-1.4, -9.5, 14.), 5.2), ('calf_r', (.5, 8.3, 44.), (-1.4, 8.9, 14.), 5.2),
            ('foot_l', (-3., -9.6, 4.6), (14., -11., 4.), 4.4), ('foot_r', (-3., 9., 4.6), (14., 10.3, 4.), 4.4))
BAD = ('LogPython: Error:', 'Fatal error:', 'Traceback (most recent call last)', 'Failed to compile Material', '[SM6]')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pins():
    lines = PINS.read_text(encoding='utf8').splitlines()
    return {line[66:].strip(): line[:64] for line in lines if line.strip()}


def texture_files():
    """Asset name to source file. The approved files are used where they lie, never copied or edited."""
    out = {}
    for family, tags in TEXTURES.items():
        folder = PINNED / ('Textures' if family.startswith('SJ_') else 'HuaYan/Textures')
        for tag in tags:
            out[f'T_{family}_{tag}'] = folder / f'T_{family}_{tag}.png'
    return out


def texture_settings(name):
    """sRGB colour, linear masks, and green flipped because the maps are OpenGL (+Y) normals."""
    tag = name.rsplit('_', 1)[1]
    return dict(srgb=tag == 'D', flip_green_channel=tag == 'N',
                compression={'D': 'TC_BC7', 'N': 'TC_NORMALMAP'}.get(tag, 'TC_MASKS'))


def check_sources():
    known = pins()
    changed = [p.name for p in texture_files().values() if known.get(p.relative_to(ROOT).as_posix()) != digest(p)]
    if changed:
        raise SystemExit(f'Approved textures changed: {changed}')
    missing = [n for n in ('SK_HuaYan.fbx', 'SK_HuaYan_Collision.fbx', f'Textures/{ADDED}.png') if not (STAGE / n).is_file()]
    if missing:
        raise SystemExit(f'Run tools/dcc/hero/character first. Missing {missing}')


def plan(argument):
    """Sessions to run. Reading back always gets a fresh editor, so it sees what was saved."""
    steps = argument.split(',') if argument else list(STEPS)
    if unknown := [s for s in steps if s not in STEPS]:
        raise SystemExit(f'Unknown step {unknown}. Choose from {", ".join(STEPS)}')
    steps = [s for s in STEPS if s in steps and (s not in ON_REQUEST or argument)]
    if 'verify' in steps and len(steps) > 1:
        raise SystemExit('verify needs a costume proof of what is saved. Run export, then costume_proof.py, then verify alone')
    writes = [s for s in steps if s not in ('export', 'verify')]
    return [run for run in (writes, [s for s in steps if s not in writes]) if run]


def launch(steps, script=__file__, extra=()):
    log = ROOT / 'Saved/HeroTeam/character/logs' / ('hero-' + '-'.join(steps) + '.log')
    log.parent.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, str(ROOT / 'tools/shuangjin/common/dcc.py'), 'ue', '/Engine/Maps/Templates/Template_Default',
           f'-ExecutePythonScript={Path(script).as_posix()}', '-unattended', '-nop4', '-nosplash', '-nosound', '-stdout',
           '-FullStdOutLogOutput', '-RenderOffscreen', *extra]
    env = {**os.environ, 'HERO_STEPS': ','.join(steps), 'PYTHONDONTWRITEBYTECODE': '1'}
    bad, done = [], False
    with log.open('w', encoding='utf8', errors='replace') as out, subprocess.Popen(
            cmd, cwd=ROOT, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            encoding='utf8', errors='replace') as run:
        for line in run.stdout:
            out.write(line)
            done |= '[HERO] COMPLETE' in line
            if '[HERO] M_HuaYan_' in line and ' built with ' in line:  # half-wired states before this line do not count
                name = line.split('[HERO] ')[1].split()[0]
                bad = [b for b in bad if name + '.uasset: Failed to compile' not in b]
            if any(mark in line for mark in BAD):
                bad.append(line.rstrip()[-400:])
            if '[HERO]' in line or line.startswith('[dcc] q') or ('Warning' in line and '/Characters/HuaYan' in line):
                print(line.rstrip()[:400], flush=True)
        run.wait()
    sys.path.insert(0, str(ROOT))
    from tools.shuangjin.engine.run import strip_editor_litter
    strip_editor_litter()
    for line in bad[:12]:
        print(line)
    good = done and not bad
    print('[HERO]', 'OK' if good else 'FAILED', '+'.join(steps), log.relative_to(ROOT).as_posix(), flush=True)
    return good


def unproven(proof, found):
    """Why the assets on disk are not covered by the costume proof. Empty when they are.

    `found` maps asset paths to SHA-256. An asset counts as proven only if the proof read this very package. The import record inside
    it proves nothing: it survives every edit made in Unreal.
    """
    if not proof.get('passed') or proof.get('errors') or 'gameAsset' not in proof:
        return ['the costume proof has not passed on the game asset']
    game = proof['gameAsset']
    known = {game['mesh']['asset']: game['mesh']['sha256'], game['skeleton']['asset']: game['skeleton']['sha256'],
             **{name: row['sha256'] for name, row in {**game['textures'], **game.get('added', {}),
                                                    **game.get('materials', {})}.items()}}
    faults = [f'{name} is not in the proof' for name in found if name not in known]
    faults += [f'{name} is missing' for name in known if name not in found]
    faults += [f'{name} is not the asset the costume proof read' for name, now in found.items() if known.get(name, now) != now]
    if len(game.get('materials', {})) != 2 * len(SLOTS):
        faults.append('the proof does not cover the materials')
    return faults


def missing_evidence(root=ROOT):
    """What has to lie beside the game mesh and does not. Empty also where there is no game mesh to prove."""
    if not (root / 'Content/Characters/HuaYan' / f'{MESH}.uasset').is_file():
        return []
    ours, study = 'ArtSource/Characters/HuaYanHero/', 'ArtSource/Characters/Shuangjin/'
    needed = [ours + n for n in ('costume_proof.json', 'hero_materials.json', 'loose_hair.json')]
    needed += [study + 'files.sha256', 'Staging/Characters/HuaYan/unreal.json']
    return [name for name in needed if not (root / name).is_file()]


def degrees_apart(a, b):
    """Angle between two unit quaternions. Exact for tiny angles, where an arc cosine is all rounding noise."""
    gap = min(math.dist(a, b), math.dist(a, [-v for v in b]))
    return math.degrees(4. * math.asin(min(1., gap / 2.)))


def limbs_hold(name='poses.json'):
    """Skin the approved rig with what Unreal plays and compare limb girth with the rest pose."""
    sys.path.insert(0, str(ROOT / 'tools/dcc/hero/character'))
    import limb_girth
    rows = limb_girth.measure(POSES / name)
    worst = max(rows, key=lambda row: abs(row['ratio'] - 1.), default=None)
    good = worst is not None and abs(worst['ratio'] - 1.) <= GIRTH_LIMIT
    print('[HERO] limb girth', 'OK' if good else 'FAILED', len(rows), 'measures, worst', worst, flush=True)
    if name == 'poses.json' and REPORT.is_file():
        report = json.loads(REPORT.read_text(encoding='utf8'))
        report['limbGirth'] = dict(limit=GIRTH_LIMIT, passed=good, worst=worst, measures=rows)
        REPORT.write_text(json.dumps(report, indent=2) + '\n', encoding='utf8')
    return good


def set_collision_aside():
    """Unreal cannot delete an asset the mesh refers to, so move the file while no editor is open. The mesh finds the new one
    by its path and is not saved."""
    file = ROOT / f'Content/Characters/HuaYan/{PHYSICS}.uasset'
    kept = ROOT / 'Saved/HeroTeam/character/collision_before.uasset'
    kept.parent.mkdir(parents=True, exist_ok=True)
    if file.is_file():
        os.replace(file, kept)
    return file, kept


def main(argument=''):
    check_sources()
    if '--new-collision' in os.environ.get('HERO_ARGS', ''):
        file, kept = set_collision_aside()
        if launch(['physics']) and file.is_file():
            return 0
        if kept.is_file():
            os.replace(kept, file)
            print('[HERO] put the former collision asset back', flush=True)
        return 1
    for steps in plan(argument):
        extra = ['-EnablePlugins=GeometryScripting,MeshModelingToolset'] if 'export' in steps else []
        if not launch(steps, extra=extra) or (steps == ['verify'] and not limbs_hold()):
            return 1
    return 0


# Everything below runs inside Unreal.

def say(text):
    ue.log('[HERO] ' + text)


def save(asset):
    if not ue.EditorAssetLibrary.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError('Could not save ' + asset.get_path_name())


def load(path, kind=None):
    asset = ue.EditorAssetLibrary.load_asset(path)
    if asset is None or (kind and not isinstance(asset, kind)):
        raise RuntimeError('Missing asset ' + path)
    return asset


def import_fbx(source, folder, name, skeleton=None):
    ue.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.FBX 0')
    ui = ue.FbxImportUI()
    for key, value in dict(automated_import_should_detect_type=False, import_mesh=True, import_as_skeletal=True,
                           mesh_type_to_import=ue.FBXImportType.FBXIT_SKELETAL_MESH, import_textures=False,
                           import_materials=False, import_animations=False, create_physics_asset=False,
                           skeleton=skeleton).items():
        ui.set_editor_property(key, value)
    data = ui.skeletal_mesh_import_data
    # Force Front XAxis turns her to +X and also re-orients the axes of every joint. Clips must be imported with it on as well
    # (plus yaw -90, which the engine does not add for them), or every limb is torn although the joint positions agree.
    for key, value in dict(convert_scene=True, convert_scene_unit=True, force_front_x_axis=True, import_uniform_scale=1.,
                           update_skeleton_reference_pose=False, import_mesh_lods=False, preserve_smoothing_groups=False, use_t0_as_ref_pose=False,
                           vertex_color_import_option=ue.VertexColorImportOption.REPLACE,
                           normal_import_method=ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS).items():
        data.set_editor_property(key, value)
    task = ue.AssetImportTask()
    for key, value in dict(filename=str(source), destination_path=folder, destination_name=name, automated=True,
                           replace_existing=True, replace_existing_settings=True, save=False, options=ui,
                           factory=ue.FbxFactory()).items():
        task.set_editor_property(key, value)
    ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    mesh, = [obj for obj in task.get_objects() if isinstance(obj, ue.SkeletalMesh)]
    return mesh


def reference(mesh):
    pose = mesh.skeleton.get_reference_pose()
    names = [str(n) for n in ue.AnimPoseExtensions.get_bone_names(pose)]
    space = ue.AnimPoseSpaces.WORLD
    return {n: ue.AnimPoseExtensions.get_bone_pose(pose, n, space) for n in names}


def rest_pose(mesh):
    """Component-space reference pose of the mesh itself, read from a component that plays nothing. The skeleton asset can differ."""
    world = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    actor = world.spawn_actor_from_class(ue.SkeletalMeshActor, ue.Vector(), ue.Rotator(), transient=True)
    comp = actor.skeletal_mesh_component
    comp.set_skeletal_mesh_asset(mesh)
    space = ue.RelativeTransformSpace.RTS_COMPONENT
    out = {n: comp.get_socket_transform(n, space) for n in reference(mesh)}
    world.destroy_actor(actor)
    return out


def play_bounds(mesh):
    """What Unreal takes as her extent when it decides whether she is on screen."""
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    actor = actors.spawn_actor_from_class(ue.SkeletalMeshActor, ue.Vector(), ue.Rotator(), transient=True)
    actor.skeletal_mesh_component.set_skeletal_mesh_asset(mesh)
    centre, half = actor.get_actor_bounds(False)
    actors.destroy_actor(actor)
    return [[round(v, 1) for v in (p.x, p.y, p.z)] for p in (centre - half, centre + half)]


def flat(pose):
    t, q = pose.translation, pose.rotation
    return [round(v, 6) for v in (t.x, t.y, t.z, q.x, q.y, q.z, q.w)]


def import_md5(path):
    """MD5 of the file Unreal says it imported this asset from, as stored in the asset itself."""
    record = json.loads(str(ue.EditorAssetLibrary.find_asset_data(path).get_tag_value('AssetImportData')))
    return record[0]['FileMD5']


def axes_drift(mesh):
    """Empty when mesh and skeleton both rest exactly like the approved skeleton, in position and in rotation."""
    own, shared = ({n: flat(p) for n, p in pose.items()} for pose in (rest_pose(mesh), reference(mesh)))
    if not AXES.is_file():
        return 'no record in ' + AXES.name
    good = json.loads(AXES.read_text(encoding='utf8'))['joints']
    for name, found in (('mesh', own), ('skeleton', shared)):
        if list(found) != list(good):
            return name + ' has other joints'
        for joint, row in found.items():
            away = max(abs(a - b) for a, b in zip(row[:3], good[joint][:3]))
            turn = degrees_apart(row[3:], good[joint][3:])
            if away > .01 or turn > .05:
                return f'{name} {joint} is {away:.4f} cm and {turn:.3f} degrees away'
    return ''


def dump_poses(mesh, folder=FOLDER + '/Animations', name='poses.json'):
    """Joint transforms of three clips for the limb girth check, which runs in plain Python after the session."""
    lib, out = ue.AnimPoseExtensions, {}
    for clip in GIRTH_CLIPS:
        path = f'{folder}/A_HuaYan_{clip}'
        if not ue.EditorAssetLibrary.does_asset_exist(path):
            continue
        asset = load(path, ue.AnimSequence)
        for share in (0., .25, .5, .75):
            pose = lib.get_anim_pose_at_time(asset, share * asset.get_play_length(), ue.AnimPoseEvaluationOptions())
            out[f'{clip} {share}'] = {n: flat(lib.get_bone_pose(pose, n, ue.AnimPoseSpaces.WORLD)) for n in reference(mesh)}
    POSES.mkdir(parents=True, exist_ok=True)
    (POSES / name).write_text(json.dumps(dict(rest={n: flat(p) for n, p in rest_pose(mesh).items()}, clips=out)), encoding='utf8')


def hair_axis(mesh):
    """The joint axis that runs down the hair, read from the imported skeleton."""
    pose = mesh.skeleton.get_reference_pose()
    at = ue.AnimPoseExtensions.get_bone_pose(pose, 'hair_back_02', ue.AnimPoseSpaces.LOCAL).translation
    axis, value = max(zip('XYZ', (at.x, at.y, at.z)), key=lambda row: abs(row[1]))
    return ('+' if value > 0. else '-') + axis


def clip_twist(mesh):
    """Largest turn of a trunk joint between the reference pose and the idle clip, as seen from outside, in degrees.

    She stands upright in both, so the trunk hardly turns. If clips and skeleton disagree about joint axes this is about 120.
    Joint positions and local rotations look right in that case, so neither can show the fault.
    """
    path = FOLDER + '/Animations/A_HuaYan_Idle'
    if not ue.EditorAssetLibrary.does_asset_exist(path):
        return None
    lib, space = ue.AnimPoseExtensions, ue.AnimPoseSpaces.WORLD
    rest = mesh.skeleton.get_reference_pose()
    pose = lib.get_anim_pose_at_time(load(path, ue.AnimSequence), 0., ue.AnimPoseEvaluationOptions())
    turns = {n: ue.MathLibrary.quat_angular_distance(lib.get_bone_pose(rest, n, space).rotation, lib.get_bone_pose(pose, n, space).rotation)
             for n in ('pelvis', 'spine_01', 'spine_03', 'spine_05', 'neck_01', 'head', 'thigh_l', 'thigh_r')}
    return round(max(turns.values()) * 57.29578, 2)


def step_mesh():
    if ue.EditorAssetLibrary.does_asset_exist(f'{FOLDER}/{MESH}') and '--new-mesh' not in os.environ.get('HERO_ARGS', ''):
        say('mesh and skeleton are kept. The clips are tied to them, so replacing them needs --new-mesh')
        return
    lib = ue.EditorAssetLibrary
    known = f'{FOLDER}/{SKELETON}'
    skeleton = load(known, ue.Skeleton) if lib.does_asset_exist(known) else None
    if lib.does_asset_exist(f'{FOLDER}/{MESH}') and not lib.delete_asset(f'{FOLDER}/{MESH}'):
        raise RuntimeError('Could not replace the mesh')  # importing over it would keep the settings stored in it
    mesh = import_fbx(STAGE / 'SK_HuaYan.fbx', FOLDER, MESH, skeleton)
    if drift := axes_drift(mesh):
        raise RuntimeError('Joint axes differ from the approved skeleton: ' + drift)
    if skeleton is None:
        if not lib.rename_loaded_asset(mesh.skeleton, known):
            raise RuntimeError('Could not name the skeleton')
        old = f'{FOLDER}/{MESH}_Skeleton'
        if lib.does_asset_exist(old):
            lib.delete_asset(old)
    save(mesh.skeleton)
    save(mesh)
    bones = reference(mesh)
    lines = [f'{MESH} and {SKELETON} are saved in {FOLDER}.',
             'The mesh faces +X with +Z up: FBX import with Convert Scene, Convert Scene Unit and Force Front XAxis on.',
             'Clips need the same three switches and Import Rotation yaw -90. See clip_axes_note.txt.',
             f'{len(bones)} joints. The {JOINTS} original joints keep name, order, parent and rest pose.',
             f'Loose hair joints start with hair_ and point along local {hair_axis(mesh)} to the next joint. Never key them.', '',
             'joint, parent, component position in cm']
    editor = ue.get_editor_subsystem(ue.SkeletalMeshEditorSubsystem)
    for name, pose in bones.items():
        at = pose.translation
        lines.append(f'{name}, {editor.get_bone_parent(mesh, name)}, {at.x:.3f} {at.y:.3f} {at.z:.3f}')
    READY.write_text('\n'.join(lines) + '\n', encoding='utf8')
    say(f'mesh saved with {len(bones)} joints, wrote {READY.name}')


def step_axes():
    """Record how the skeleton the clips are tied to rests. Only on request, because every later import is held to it."""
    mesh = load(f'{FOLDER}/{MESH}', ue.SkeletalMesh)
    own, shared = ({n: flat(p) for n, p in pose.items()} for pose in (rest_pose(mesh), reference(mesh)))
    AXES.write_text(json.dumps(dict(schemaVersion=1, unit='cm', order='x y z, quaternion x y z w, component space',
                                    skeletonSha256=digest(ROOT / f'Content/Characters/HuaYan/{SKELETON}.uasset'), joints=shared),
                               indent=1) + '\n', encoding='utf8')
    apart = max(abs(a - b) for n in own for a, b in zip(own[n][:3], shared[n][:3]))
    say(f'recorded {len(shared)} joints, mesh and skeleton {apart:.5f} cm apart')


def capsule(bone, a, b, radius):
    """A capsule in the joint's own space."""
    a, b = (ue.MathLibrary.inverse_transform_location(bone, ue.Vector(*p)) for p in (a, b))
    shape = ue.KSphylElem()
    shape.set_editor_property('center', (a + b) * .5)
    shape.set_editor_property('rotation', ue.MathLibrary.make_rot_from_z(b - a))
    shape.set_editor_property('radius', radius)
    shape.set_editor_property('length', (b - a).length())
    return shape


def step_physics():
    lib, editor = ue.EditorAssetLibrary, ue.get_editor_subsystem(ue.SkeletalMeshEditorSubsystem)
    mesh = load(f'{FOLDER}/{MESH}', ue.SkeletalMesh)
    where = f'{FOLDER}/{PHYSICS}'

    def bodies(asset):
        made = [ue.find_object(asset, f'SkeletalBodySetup_{i}') for i in range(64)]
        return {str(body.get_editor_property('bone_name')): body for body in made if body is not None}

    joints = {row[0] for row in CAPSULES}
    before = play_bounds(mesh)
    if lib.does_asset_exist(where) and set(bodies(load(where, ue.PhysicsAsset))) != joints:
        raise RuntimeError('The capsule list changed. Run physics --new-collision')
    if not lib.does_asset_exist(where):
        proxy = import_fbx(STAGE / 'SK_HuaYan_Collision.fbx', FOLDER + '/_Build', 'SK_Proxy', mesh.skeleton)
        made = editor.create_physics_asset(proxy, True, 0)
        if made is None or not lib.rename_loaded_asset(made, where):
            raise RuntimeError('No physics asset')
        editor.assign_physics_asset(proxy, None)
    asset, bones = load(where, ue.PhysicsAsset), reference(mesh)
    found = bodies(asset)
    if set(found) != joints:
        raise RuntimeError('Unexpected bodies ' + str(sorted(found)))
    for joint, a, b, radius in CAPSULES:
        shape = ue.KAggregateGeom()
        shape.set_editor_property('sphyl_elems', [capsule(bones[joint], a, b, radius)])
        found[joint].set_editor_property('agg_geom', shape)
        found[joint].set_editor_property('physics_type', ue.PhysicsType.PHYS_TYPE_KINEMATIC)
    save(asset)
    bound = mesh.get_editor_property('physics_asset')
    if not editor.assign_physics_asset(mesh, asset):
        raise RuntimeError('Could not assign the physics asset')
    if bound is None and '--new-mesh' in os.environ.get('HERO_ARGS', ''):
        save(mesh)
    say(f'bounds in cm (low corner, high corner) before {before} after {play_bounds(mesh)}')
    if lib.does_directory_exist(FOLDER + '/_Build'):
        lib.delete_directory(FOLDER + '/_Build')
    say(f'collision saved with {len(found)} kinematic capsules')


def bring_in(files):
    ue.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.Texture 0')
    folder = FOLDER + '/Textures'
    for name, source in files.items():
        task = ue.AssetImportTask()
        for key, value in dict(filename=str(source), destination_path=folder, destination_name=name, automated=True,
                               replace_existing=True, replace_existing_settings=True, save=False,
                               factory=ue.TextureFactory()).items():
            task.set_editor_property(key, value)
        ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
        texture = load(f'{folder}/{name}', ue.Texture2D)
        want = texture_settings(name)
        texture.set_editor_property('compression_settings', getattr(ue.TextureCompressionSettings, want['compression']))
        texture.set_editor_property('srgb', want['srgb'])
        texture.set_editor_property('flip_green_channel', want['flip_green_channel'])
        texture.set_editor_property('lod_group', getattr(ue.TextureGroup, 'TEXTUREGROUP_CHARACTER_NORMAL_MAP'
                                                         if want['flip_green_channel'] else 'TEXTUREGROUP_CHARACTER'))
        save(texture)
    say(f'{len(files)} textures saved')


def step_textures():
    bring_in(texture_files())


def step_mask():
    bring_in({ADDED: STAGE / f'Textures/{ADDED}.png'})


def step_materials():
    sys.path.insert(0, str(ROOT / 'tools/dcc/hero/character'))
    import ue_materials
    made = ue_materials.build(FOLDER)
    mesh = load(f'{FOLDER}/{MESH}', ue.SkeletalMesh)
    slots = list(mesh.materials)
    wanted = {str(slot.material_slot_name): made[SLOTS[str(slot.material_slot_name)][0]] for slot in slots}
    if any(slot.get_editor_property('material_interface') != wanted[str(slot.material_slot_name)] for slot in slots):
        if '--new-mesh' not in os.environ.get('HERO_ARGS', ''):
            raise RuntimeError('The mesh does not find its materials. Saving it would change the file the clips are tied to')
        for slot in slots:
            slot.set_editor_property('material_interface', wanted[str(slot.material_slot_name)])
        mesh.set_editor_property('materials', slots)
        save(mesh)
    say(f'{len(made)} material instances bound to {len(slots)} slots')


def step_export():
    """Write down what the saved mesh and textures hold, for costume_proof.py. Changes no asset."""
    sys.path.insert(0, str(ROOT / 'tools/dcc/hero/character'))
    import read_game_asset
    data = read_game_asset.read(ROOT, FOLDER, ROOT / 'Content/Characters/HuaYan', POSES)
    say(f"read {data['description']['vertices']} vertices and {data['description']['triangles']} triangles from {MESH}")


def step_verify():
    mesh = load(f'{FOLDER}/{MESH}', ue.SkeletalMesh)
    editor = ue.get_editor_subsystem(ue.SkeletalMeshEditorSubsystem)
    bones = reference(mesh)
    names, box = list(bones), mesh.get_bounds().box_extent
    hair = [n for n in names if n.startswith('hair_')]
    faults = []

    def need(ok, text):
        if not ok:
            faults.append(text)

    need(mesh.skeleton.get_path_name() == f'{FOLDER}/{SKELETON}.{SKELETON}', 'skeleton')
    physics = mesh.get_editor_property('physics_asset')
    need(physics is not None and physics.get_name() == PHYSICS, 'physics asset')
    need(len(names) - len(hair) == JOINTS and names[0] == 'root', f'{len(names) - len(hair)} original joints')
    need(166. < 2. * box.z < 170., f'height {2. * box.z} cm')
    need(editor.get_lod_count(mesh) == 1, 'detail levels')
    slots = {str(s.material_slot_name): s.get_editor_property('material_interface') for s in mesh.materials}
    need(set(slots) == set(SLOTS), f'slots {sorted(slots)}')
    bound = {}
    for slot, material in slots.items():
        want, family = SLOTS[slot]
        need(material is not None and material.get_name() == want, f'{slot} uses {material}')
        if material is None:
            continue
        maps = {str(n): ue.MaterialEditingLibrary.get_material_instance_texture_parameter_value(material, n)
                for n in ue.MaterialEditingLibrary.get_texture_parameter_names(material)}
        need(('Worn' in maps) == (slot in WEARS_MASK), f'{slot} and the mask of worn parts')
        for tag, texture in maps.items():
            right = ADDED if tag == 'Worn' else f'T_{family}_{tag}'
            need(texture is not None and texture.get_name() == right, f'{slot} {tag} uses {texture}')
        opacity = [str(n) for n in ue.MaterialEditingLibrary.get_scalar_parameter_names(material)]
        need('HeroOpacity' in opacity, f'{slot} has no HeroOpacity')
        bound[slot] = dict(material=material.get_path_name(), parent=material.get_editor_property('parent').get_name(),
                           textures={t: x.get_name() for t, x in maps.items() if x})
    twist = clip_twist(mesh)
    need(twist is None or twist < 45., f'the idle clip turns the trunk by {twist} degrees, so its joint axes do not match')
    drift = axes_drift(mesh)
    need(not drift, 'joint axes differ from the approved skeleton: ' + drift)
    dump_poses(mesh)
    content = ROOT / 'Content/Characters/HuaYan'
    assets = {f.relative_to(ROOT).as_posix(): digest(f) for f in (content / f'{MESH}.uasset', content / f'{SKELETON}.uasset',
                                                                  *sorted((content / 'Textures').glob('*.uasset')),
                                                                  *sorted((content / 'Materials').glob('*.uasset')))}
    source = import_md5(f'{FOLDER}/{MESH}')
    proof = json.loads(PROOF.read_text(encoding='utf8')) if PROOF.is_file() else {}
    faults.extend('costume: ' + fault for fault in unproven(proof, assets))
    settings = {}
    for name in (*texture_files(), ADDED):
        texture, want = load(f'{FOLDER}/Textures/{name}', ue.Texture2D), texture_settings(name)
        got = dict(srgb=texture.get_editor_property('srgb'), flip_green_channel=texture.get_editor_property('flip_green_channel'),
                   size=[texture.blueprint_get_size_x(), texture.blueprint_get_size_y()])
        need(got['srgb'] == want['srgb'] and got['flip_green_channel'] == want['flip_green_channel'], name + ' settings')
        settings[name] = got
    sections = [editor.get_lod_material_slot(mesh, 0, i) for i in range(editor.get_num_sections(mesh, 0))]
    data = dict(schemaVersion=1, engine=ue.SystemLibrary.get_engine_version(), validation='reopened', faults=faults,
                mesh=mesh.get_path_name(), skeleton=mesh.skeleton.get_path_name(),
                physics=dict(asset=physics.get_path_name() if physics else '', capsules=[c[0] for c in CAPSULES]),
                joints=dict(original=len(names) - len(hair), hair=hair, order=names), detailLevels=1,
                vertices=editor.get_num_verts(mesh, 0), sectionSlots=sections, heightCm=round(2. * box.z, 3),
                materials=bound, textures=settings, idleClipTrunkTurnDegrees=twist,
                assetSha256=assets, meshImportedFromMd5=source, costumeProofSha256=digest(PROOF) if PROOF.is_file() else '')
    REPORT.write_text(json.dumps(data, indent=2) + '\n', encoding='utf8')
    if faults:
        raise RuntimeError('Verification failed: ' + '; '.join(faults))
    say(f'verified {len(names)} joints, {len(slots)} slots and {len(settings)} textures after reopening')


def inside():
    try:
        for step in os.environ['HERO_STEPS'].split(','):
            globals()['step_' + step]()
        say('COMPLETE')
    except Exception:  # Unreal exits with 0 here, so the launcher reads the log
        ue.log_error('[HERO] failed\n' + traceback.format_exc())


try:
    import unreal as ue
except ImportError:
    ue = None

if __name__ == '__main__':
    if ue:
        inside()
    else:
        os.environ['HERO_ARGS'] = ' '.join(a for a in sys.argv[1:] if a.startswith('--'))
        raise SystemExit(main(*[a for a in sys.argv[1:] if not a.startswith('--')][:1]))
