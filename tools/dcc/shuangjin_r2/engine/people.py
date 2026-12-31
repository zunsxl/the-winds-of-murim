"""Import people into the lab, bind their materials and verify the result after a reload.

A person comes as `pinned` (the first pass, straight from Staging), as `r2` (the new
candidate) or as `bare` (the candidate without equipment, on the same skeleton). Pinned
people keep two sets of materials: the first pass's own plain surfaces, rebuilt with its
own script, and the new ones. Hua Yan, the reference for featured people, has the plain ones.
"""
import hashlib
from importlib import import_module
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import time

import unreal as ue

from graph import ASSET, EDIT, TOOLS, create, props, save
import core
import guest
import materials

FBX = core.WORK / 'engine' / 'fbx'
JOINTS = 89


def home(source, key):
    """The folder of one person. tools/ue_import/import_residents.py sets another one for the game."""
    return f'/Game/{source.title()}/{key}'


def skeleton_name(stem):
    """The importer's own name for a skeleton. The game has another."""
    return stem + '_Skeleton'


def clip_name(stem):
    """A clip is called like its file. The game leaves out the SK."""
    return stem


class Person:
    def __init__(self, i, source):
        self.i, self.source, self.p = i, source, guest.person(i)
        self.whole = Person(i, 'r2') if source == 'bare' else self
        self.stem = guest.stem(i, source) + '_Bare' * (source == 'bare')
        self.folder = home(source, self.p.key)
        self.path = f'{self.folder}/{self.stem}'

    def files(self):
        """Full detail first, then the reduced levels that exist."""
        if self.source == 'bare':
            return [FBX / f'{self.stem}.fbx']
        folder, stage = guest.delivery(self.i, self.source)
        full = folder / f'{self.stem}.fbx'
        if not full.is_file():
            full = FBX / f'{self.stem}.fbx'
        if not full.is_file():
            raise RuntimeError(f'No FBX for {self.stem}. Deliver it or run export.py --mesh')
        base = FBX.parent / 'levels' if full.parent == FBX else stage         # levels.py makes the first kind
        levels = [base / f'LOD{n}' / f'{self.stem}.fbx' for n in (1, 2)]
        return [full, *(f for f in levels if f.is_file())]

    def clips(self):
        """The files of all clips: delivered ones first, then what export.py wrote."""
        found = {f.stem: f for folder in (FBX, core.STAGE / 'Clips') for f in folder.glob(f'A_{self.whole.stem}_*.fbx')}
        return [found[k] for k in sorted(found)] if self.source != 'bare' else []

    def stranger(self, name):
        """A delivered clip that the scene does not hold. export.py performed its own, which may act otherwise."""
        return name == self.marks().get('acted') and (core.STAGE / 'Clips' / f'A_{self.whole.stem}_{name}.fbx').is_file()

    def stamp(self):
        """What the mesh in the lab was made from. A bare one is made again with the whole one, whose skeleton it uses."""
        return stamp(*self.files(), *(self.whole.files() if self.source == 'bare' else ()))

    def tested(self, *assets):
        """SHA-256 of the files behind these assets, or an error if a file is no longer the one that was imported."""
        out, clips = {}, {clip_name(f.stem): f for f in self.whole.clips()}
        for asset in assets or (self.mesh(),):
            clip = clips.get(asset.get_name())
            if ASSET.get_metadata_tag(asset, 'SJ2Stamp') != (stamp(clip) if clip else self.stamp()):
                raise RuntimeError(f'{asset.get_name()} was made from other files. Import it again')
            for f in [clip] if clip else self.files():
                out[f.relative_to(core.ROOT).as_posix()] = hashlib.sha256(f.read_bytes()).hexdigest()
        return out

    def marks(self):
        return json.loads((FBX / f'{self.whole.stem}.json').read_text(encoding='utf-8'))

    def mesh(self):
        mesh = ASSET.load_asset(self.path)
        if not isinstance(mesh, ue.SkeletalMesh):
            raise RuntimeError(f'{self.path} is not in the lab')
        return mesh

    def clip(self, name):
        clip = ASSET.load_asset(f'{self.whole.folder}/' + clip_name(f'A_{self.whole.stem}_{name}'))
        if not isinstance(clip, ue.AnimSequence):
            raise RuntimeError(f'{self.stem} has no clip {name}')
        return clip


def fbx_task(source, folder, name, **ui_fields):
    ui = props(ue.FbxImportUI(), automated_import_should_detect_type=False, import_materials=False,
               import_textures=False, create_physics_asset=False, **ui_fields)
    task = props(ue.AssetImportTask(), filename=str(source), destination_path=folder, destination_name=name,
                 automated=True, save=False, replace_existing=True, replace_existing_settings=True)
    return task, ui


def precise(who):
    """What is kept in full precision. The game adds the weights of people with cloth joints."""
    return ('use_full_precision_u_vs',)


def sharpen(who, editor, mesh, level):
    """Full precision UVs. Detail runs to 30 units, where half precision loses a thread. Every change builds the whole mesh."""
    exact = lambda: all(editor.get_lod_build_settings(mesh, level).get_editor_property(name) for name in precise(who))
    if not exact():
        editor.set_lod_build_settings(mesh, level, props(editor.get_lod_build_settings(mesh, level), **dict.fromkeys(precise(who), True)))
    if not exact():
        raise RuntimeError(f'{who.stem} LOD{level} keeps rounded UVs or weights')


def shadows(who, mesh):
    """Sewing stands a millimetre off the cloth, and in low sun each stitch throws a dark triangle longer than itself."""
    editor = ue.get_editor_subsystem(ue.SkeletalMeshEditorSubsystem)
    bare = set(core.settings(who.i, 'engine').get('Mesh', {}).get('NoShadow', []))
    slots = [str(m.material_slot_name) for m in mesh.materials]
    if bare - set(slots):
        raise RuntimeError(f'{who.stem} has no slot {sorted(bare - set(slots))} to take the shadow from')
    for level in range(editor.get_lod_count(mesh)):
        for section in range(editor.get_num_sections(mesh, level)):
            slot = slots[editor.get_lod_material_slot(mesh, level, section)]
            read = lambda: bool(editor.get_section_cast_shadow(mesh, level, section))
            if read() == (slot in bare):            # every change builds the mesh, so only where it is needed
                editor.set_section_cast_shadow(mesh, level, section, slot not in bare)
                if read() == (slot in bare):
                    raise RuntimeError(f'{who.stem} LOD{level} {slot} keeps its old shadow setting')
                ue.log(f'SJ2_SHADOW {who.stem} LOD{level} {slot} {slot not in bare}')


def clear(who):
    """Start from an empty folder. Unreal keeps the slots of the mesh it replaces and binds new sections to the wrong ones."""
    for folder in (home('bare', who.p.key), who.folder) if who.source == 'r2' else (who.folder,):
        for _ in range(6):               # the file of a mesh that was just read stays locked for some seconds
            if not ASSET.does_directory_exist(folder) or ASSET.delete_directory(folder):
                break
            ue.SystemLibrary.collect_garbage()
            time.sleep(3.)
        else:
            raise RuntimeError(f'Cannot clear {folder}')


def import_mesh(who):
    clear(who)
    ue.SystemLibrary.collect_garbage()
    full, *levels = who.files()
    task, ui = fbx_task(full, who.folder, who.stem, mesh_type_to_import=ue.FBXImportType.FBXIT_SKELETAL_MESH,
                        import_as_skeletal=True, import_mesh=True, import_animations=False,
                        **(dict(skeleton=who.whole.mesh().skeleton) if who.source == 'bare' else {}))
    props(ui.skeletal_mesh_import_data, convert_scene=True, convert_scene_unit=True, force_front_x_axis=False,
          import_uniform_scale=1., import_mesh_lods=False, import_morph_targets=True,
          vertex_color_import_option=ue.VertexColorImportOption.REPLACE,
          normal_import_method=ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
          if who.source != 'pinned' else ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    task.options = ui
    TOOLS.import_asset_tasks([task])
    mesh, = [o for o in task.get_objects() if isinstance(o, ue.SkeletalMesh)]
    editor = ue.get_editor_subsystem(ue.SkeletalMeshEditorSubsystem)
    if who.source != 'pinned':
        sharpen(who, editor, mesh, 0)            # first, so that the reduced levels start with it and need no second build
    for level, path in enumerate(levels, 1):
        if editor.import_lod(mesh, level, str(path)) != level:
            raise RuntimeError(f'{who.stem} lost LOD{level}')
        if who.source != 'pinned':
            sharpen(who, editor, mesh, level)
    if who.source != 'bare':
        name = skeleton_name(who.stem)
        if mesh.skeleton.get_name() != name and not ASSET.rename_loaded_asset(mesh.skeleton, f'{who.folder}/{name}'):
            raise RuntimeError(f'Cannot name the skeleton {name}')
        save(mesh.skeleton)
    return mesh


def stamp(*files):
    return ' '.join(guest.source_stamp(f) for f in files)


def import_clip(who, mesh, path):
    """Import a clip that changed. The old one goes first, because an import over it loses the face shapes."""
    name = clip_name(path.stem)
    asset = f'{who.folder}/{name}'
    if ASSET.does_asset_exist(asset):
        if ASSET.get_metadata_tag(ASSET.load_asset(asset), 'SJ2Stamp') == stamp(path):
            return ASSET.load_asset(asset)
        if not ASSET.delete_asset(asset):
            raise RuntimeError(f'Cannot replace {asset}')
        ue.SystemLibrary.collect_garbage()
    task, ui = fbx_task(path, who.folder, name, mesh_type_to_import=ue.FBXImportType.FBXIT_ANIMATION,
                        skeleton=mesh.skeleton, import_mesh=False, import_animations=True)
    props(ui.anim_sequence_import_data, convert_scene=True, convert_scene_unit=True, force_front_x_axis=False,
          import_uniform_scale=1.)
    task.options = ui
    TOOLS.import_asset_tasks([task])
    clip, = [o for o in task.get_objects() if isinstance(o, ue.AnimSequence)]
    expressions(who, mesh, clip)
    ASSET.set_metadata_tag(clip, 'SJ2Stamp', stamp(path))
    return save(clip)


def expressions(who, mesh, clip):
    """Every face shape that moves in Blender must move as much in the clip, under a name the mesh knows."""
    name = clip.get_name().rsplit('_', 1)[-1]
    want, other = who.marks().get('shapes', {}).get(name, {}), who.stranger(name)       # of another act only that it moves
    kind, known = ue.RawCurveTrackTypes.RCT_FLOAT, {str(t.get_name()) for t in mesh.morph_targets}
    have = {str(n) for n in ue.AnimationLibrary.get_animation_curve_names(clip, kind)}
    lost = {}
    for name, peak in want.items():
        values = ue.AnimationLibrary.get_float_keys(clip, name)[1] if name in have else []
        top = max(map(abs, values), default=0.)
        if peak > .001 and (name not in known or top < .001 if other else name not in known or abs(top - peak) > .01):
            lost[name] = [peak, round(top, 4), name in known]
    if want:
        ue.log(f'SJ2_FACE {clip.get_name()} {len(want)} shapes, {len(known)} on the mesh, lost {json.dumps(lost)}')
    if lost:
        raise RuntimeError(f'{clip.get_name()} lost face shapes {lost}')


def old_recipe():
    """The first pass's own material script in a private namespace, writing to the lab."""
    import sys
    if str(core.FIRST) not in sys.path:
        sys.path.append(str(core.FIRST))
    spec = spec_from_file_location('first_pass_materials', core.FIRST / 'engine_materials.py')
    old = module_from_spec(spec)
    spec.loader.exec_module(old)
    old.BASE, old.MATS, old.TEX, old.LOAD = '/Game/Pinned', '/Game/Pinned/Plain', '/Game/Pinned/PlainMaps', False
    return old


def plain(who, slot, old, bases):
    path = f'/Game/Pinned/Plain/MI_SJ_{slot.removeprefix("M_SJ_")}'
    if ASSET.does_asset_exist(path):
        return ASSET.load_asset(path)
    if who.p is guest.HUA_YAN:
        return import_module('engine_hero').surface(old, slot)[0]
    return old.prepare(slot, who.p.key, bases)[0]


def locked(who, slot, old, bases):
    """The first pass's material, with the pictures of an atlas that was mended since on the skin."""
    first = plain(who, slot, old, bases)
    maps = sorted(guest.textures(who.i, who.source).glob(f'T_{slot.removeprefix("M_SJ_")}_*.png'))
    if who.source == 'pinned' or not maps:
        return first
    mi = create(f'{who.folder}/MI_{slot.removeprefix("M_")}', ue.MaterialInstanceConstant, ue.MaterialInstanceConstantFactoryNew())
    EDIT.set_material_instance_parent(mi, first)
    home, old.TEX = old.TEX, who.folder + '/Maps'          # beside hers, the pinned pictures stay as they are
    for path in maps:
        tag, tex = path.stem.rsplit('_', 1)[1], old.ingest(path)
        EDIT.set_material_instance_texture_parameter_value(mi, tag, tex)
        if EDIT.get_material_instance_texture_parameter_value(mi, tag) != tex:
            raise RuntimeError(f'{mi.get_name()} lost its {tag} map')
    old.TEX = home
    EDIT.update_material_instance(mi)
    return save(mi)


def inspect(who, mesh):
    editor = ue.get_editor_subsystem(ue.SkeletalMeshEditorSubsystem)
    bones = [str(n) for n in ue.AnimPoseExtensions.get_bone_names(mesh.skeleton.get_reference_pose())]
    extra = [b for b in bones if b.startswith(('aux_', 'cloth_'))]        # cloth joints only come with the game's own import
    count = editor.get_lod_count(mesh)
    box = mesh.get_bounds().box_extent
    data = dict(person=who.i, source=who.source, asset=who.stem, joints=len(bones) - len(extra), helpers=sum(b.startswith('aux_') for b in extra),
                lods=count, vertices=[editor.get_num_verts(mesh, n) for n in range(count)],
                slots=[str(m.material_slot_name) for m in mesh.materials],
                materials=[m.material_interface.get_name() for m in mesh.materials],
                shapes=len(mesh.morph_targets), dye=bool(mesh.has_vertex_colors),
                size_cm=[round(2 * v, 2) for v in (box.x, box.y, box.z)])
    if data['joints'] != JOINTS or len(set(data['slots'])) != len(data['slots']):
        raise RuntimeError(f'Unexpected skeleton or slots {data}')
    want = who.marks().get('bare_slots' if who.source == 'bare' else 'slots')
    if want and set(want) != set(data['slots']):
        raise RuntimeError(f'{who.stem} has the wrong slots: {sorted(set(want) ^ set(data["slots"]))}')
    return data


def bind(who, mesh, old=None, bases=None):
    """Assign the new instances to the mesh. The plain set stays beside it for the before pictures."""
    slots, notes = list(mesh.materials), {}
    for slot in slots:
        label = str(slot.material_slot_name)
        if guest.locked(who.i, label):
            instance, notes[label] = locked(who, label, old, bases), dict(family='Plain', missing=[])
        else:
            instance, notes[label] = materials.dress(label.replace('SJ2_Brow', 'SJ2_Hair'), who.p)
        slot.set_editor_property('material_interface', instance)
        if who.source == 'pinned':
            plain(who, label, old, bases)
    mesh.set_editor_property('materials', slots)
    save(mesh)
    return notes


def run(job):
    """Import what changed, bind every slot, then read each asset back from disk."""
    report, old, bases = [], old_recipe(), {}
    for i, source in job['people']:
        who = Person(i, source)
        mark = who.stamp()
        mesh = ASSET.load_asset(who.path) if ASSET.does_asset_exist(who.path) else None
        if mesh is None or ASSET.get_metadata_tag(mesh, 'SJ2Stamp') != mark:
            mesh = import_mesh(who)
            ASSET.set_metadata_tag(mesh, 'SJ2Stamp', mark)
        if source == 'r2':
            shadows(who, mesh)
        for path in who.clips():
            import_clip(who, mesh, path)
        notes = bind(who, mesh, old, bases)
        report.append(dict(inspect(who, mesh), recipe=notes))
        ue.log(f'SJ2_PERSON {who.stem} {source} missing maps '
               + json.dumps({k: v['missing'] for k, v in notes.items() if v['missing']}))
        yield
    path = core.WORK / 'engine' / 'people.json'
    known = {(r['person'], r['source']): r for r in json.loads(path.read_text(encoding='utf-8'))} if path.exists() else {}
    known.update({(r['person'], r['source']): r for r in report})
    path.write_text(json.dumps([known[k] for k in sorted(known)], indent=1) + '\n', encoding='utf-8')
