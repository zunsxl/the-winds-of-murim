"""Read the saved people back in a fresh editor session and compare them with the import report.

Writes unreal.json (slots, sections, bounds and the textures really bound) and poses.json (how far any joint is from
where Blender has it) for the new people, in the form of the first pass's reports, each with the SHA-256 of the FBX it
tested. Rows of people who are not in the job stay.
"""
import json

import unreal as ue

from graph import EDIT
import core
from people import Person, inspect

LIMIT = 1.               # mm
OUT = core.WORK / 'engine'


def astray(clip, frame, joints):
    """How far the worst joint of one frame is from where Blender has it, in millimetres."""
    pose = ue.AnimPoseExtensions.get_anim_pose_at_frame(clip, frame, ue.AnimPoseEvaluationOptions())
    return joint_error(pose, joints)


def joint_error(pose, joints):
    """Largest distance in millimetres between an evaluated pose and component-space joint positions."""
    worst = 0.
    for name, xyz in joints.items():
        t = ue.AnimPoseExtensions.get_bone_pose(pose, name, ue.AnimPoseSpaces.WORLD).translation
        worst = max(worst, 10 * sum((a - b) ** 2 for a, b in zip((t.x, t.y, t.z), xyz)) ** .5)
    return round(worst, 4)


def bindings(mesh):
    """The textures each slot shows, read from its material."""
    out = {}
    for slot in mesh.materials:
        look = slot.material_interface
        names = [str(n) for n in EDIT.get_texture_parameter_names(look)]
        out[str(slot.material_slot_name)] = sorted(
            EDIT.get_material_instance_texture_parameter_value(look, n).get_name() for n in names)
    return out


def row(who, mesh, now):
    """One person as the first pass reported it, with the materials, the helper bones and the files beside it."""
    editor = ue.get_editor_subsystem(ue.SkeletalMeshEditorSubsystem)
    bones = [str(n) for n in ue.AnimPoseExtensions.get_bone_names(mesh.skeleton.get_reference_pose())]
    box, centre = mesh.get_bounds().box_extent, mesh.get_bounds().origin
    return dict(
        asset=who.stem, mesh=mesh.get_name(), joints=now['joints'], helpers=now['helpers'], lods=now['lods'], root=bones[0],
        twists=sum('_twist_' in n for n in bones), vertices=now['vertices'], material_slots=now['slots'],
        section_slots=[[editor.get_lod_material_slot(mesh, n, k) for k in range(editor.get_num_sections(mesh, n))]
                       for n in range(now['lods'])],
        vertex_colours=now['dye'], bounds_cm=[round(2 * v, 3) for v in (box.x, box.y, box.z)],
        centre_cm=[round(v, 3) for v in (centre.x, centre.y, centre.z)], face_shapes=now['shapes'],
        materials=dict(zip(now['slots'], now['materials'])), fbx_sha256=who.tested(mesh))


def keep(path, rows, **head):
    """Replace the rows of these people and leave the others."""
    old = json.loads(path.read_text(encoding='utf-8')) if path.is_file() else []
    old = {r['asset']: r for r in (old['residents'] if head and old else old)}
    rows = sorted({**old, **{r['asset']: r for r in rows}}.values(), key=lambda r: r['asset'])
    path.write_text(json.dumps(dict(head, residents=rows) if head else rows, indent=2) + '\n', encoding='utf-8')


def run(job):
    saved = {(r['person'], r['source']): r for r in json.loads((OUT / 'people.json').read_text(encoding='utf-8'))}
    residents, poses, textures = [], [], {}
    for i, source in job['people']:
        who = Person(i, source)
        mesh = who.mesh()
        now, then = inspect(who, mesh), dict(saved[i, source])
        then.pop('recipe')
        if now != then:
            raise RuntimeError(f'{who.stem} changed on reload: ' + str({k: (then[k], now[k]) for k in now if now[k] != then[k]}))
        if source == 'bare':
            continue
        marks = who.marks()
        joints = {'Stand': dict(frame=0, joints=marks['joints']), **marks.get('halfway', {})}
        others = [name for name in joints if who.stranger(name)]
        joints = {name: at for name, at in joints.items() if name not in others}
        assets = {name: who.clip(name) for name in joints}
        off = {name: astray(assets[name], at['frame'], at['joints']) for name, at in joints.items()}
        if max(off.values()) > LIMIT:
            raise RuntimeError(f'{who.stem} moves away from the Blender pose, in mm: {off}')
        ue.log(f'SJ2_VERIFIED {who.stem} {source} joints within {json.dumps(off)} mm')
        if source == 'r2':
            residents.append(row(who, mesh, now))
            poses.append(dict(asset=who.stem, joints=now['joints'], helpers=now['helpers'], max_joint_error_mm=max(off.values()),
                              limit_mm=LIMIT, clips_mm=off, not_in_the_scene=others, fbx_sha256=who.tested(*assets.values())))
            for slot, names in bindings(mesh).items():       # a slot that is not the same for everybody gets the person's name
                textures[slot if textures.get(slot, names) == names else f'{slot} {who.stem}'] = names
        yield
    if residents:
        path = OUT / 'unreal.json'
        old = json.loads(path.read_text(encoding='utf-8'))['textures'] if path.is_file() else {}
        keep(path, residents, engine=ue.SystemLibrary.get_engine_version(), validation='reopened', textures={**old, **textures})
        keep(OUT / 'poses.json', poses)
