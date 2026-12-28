"""Shared paths, per-person settings and scene access for the second Shuangjin pass.

The pinned cast in ArtSource/Characters/Shuangjin is read only. Every output
of these tools goes to the ShuangjinR2 folders. Works in Python 3.12 and in
Blender 5.2.
"""
from dataclasses import dataclass, field
import functools
import importlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
FIRST = HERE.parent / 'shuangjin_npc'
sys.dont_write_bytecode = True
# This folder comes first. Some names, such as build and costume, exist in both passes.
for folder in (FIRST, HERE):
    while str(folder) in sys.path:
        sys.path.remove(str(folder))
    sys.path.insert(0, str(folder))

from roster import PEOPLE  # noqa: E402  The measured roster of the first pass.

PINNED_ART = ROOT / 'ArtSource' / 'Characters' / 'Shuangjin'
PINNED_STAGE = ROOT / 'Staging' / 'Characters' / 'Shuangjin'
ART = ROOT / 'ArtSource' / 'Characters' / 'ShuangjinR2'
STAGE = ROOT / 'Staging' / 'Characters' / 'ShuangjinR2'
WORK = ROOT / 'Saved' / 'ShuangjinR2'
MAPS = WORK / 'maps'        # maps/<Key>/T_SJ2_<Key>[_Face]_<TAG>.png and shared tiles in maps/
SCENES = WORK / 'stage'     # working .blend per person
REVIEW = WORK / 'review'
CAST = HERE / 'cast'
TAGS = ('D', 'N', 'ORM', 'MSK')


def owns(name):
    """Whether this pass has the module. find_spec would also accept one from the first pass."""
    return (HERE / f'{name}.py').is_file()


def first_pass(name):
    """Import a module of the first pass, with its own build, costume or hands behind it."""
    shared = {f.stem for f in HERE.glob('*.py')} & {f.stem for f in FIRST.glob('*.py')}
    ours = {k: sys.modules.pop(k) for k in shared if k in sys.modules}
    sys.path.insert(0, str(FIRST))
    try:
        return importlib.import_module(name)
    finally:
        sys.path.remove(str(FIRST))
        for k in shared:
            sys.modules.pop(k, None)
        sys.modules.update(ours)


def person(i):
    return PEOPLE[i - 1]


def stem(p):
    return f'SK_SJ2_{p.i:02d}_{p.key}'


def settings(i, domain, default=None):
    """cast/<NN>/<domain>.json, the only place for per-person values."""
    path = CAST / f'{i:02d}' / f'{domain}.json'
    if path.is_file():
        return json.loads(path.read_text(encoding='utf-8'))
    return {} if default is None else default


def hook(i, name):
    """Optional cast/<NN>/<name>.py for work only one person needs."""
    path = CAST / f'{i:02d}' / f'{name}.py'
    if not path.is_file():
        return None
    spec = importlib.util.spec_from_file_location(f'cast_{i:02d}_{name}', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def map_path(p, tag, face=False):
    return MAPS / p.key / f"T_SJ2_{p.key}{'_Face' if face else ''}_{tag}.png"


def seed_maps(p, force=False):
    """Start a person's working maps from the pinned textures."""
    folder = MAPS / p.key
    folder.mkdir(parents=True, exist_ok=True)
    for face in (False, True):
        for tag in TAGS:
            dest = map_path(p, tag, face)
            if force or not dest.exists():
                part = '_Face' if face else ''
                shutil.copyfile(PINNED_STAGE / 'Textures' / p.key / f'T_SJ_{p.key}{part}_{tag}.png', dest)
    return folder


@dataclass
class Context:
    """One open person. Stages edit these objects in place."""
    p: object
    scene: object
    collection: object
    arm: object
    body: object
    gear: object
    fibres: object
    notes: dict = field(default_factory=dict)

    def settings(self, domain):
        return settings(self.p.i, domain)

    def hook(self, name):
        return hook(self.p.i, name)

    def name(self, part):
        return f'{stem(self.p)}_{part}'

    def object(self, part):
        import bpy
        return bpy.data.objects.get(self.name(part))

    def link(self, obj):
        """Add a new skinned piece to the character."""
        if obj.name not in self.collection.objects:
            self.collection.objects.link(obj)
        obj.parent = self.arm
        if not any(m.type == 'ARMATURE' for m in obj.modifiers):
            obj.modifiers.new('Deform', 'ARMATURE').object = self.arm
        return obj


def open_person(i, source=None):
    """Open a pinned rig or a working scene, with R2 names. Never saves over the source."""
    import bpy
    p = person(i)
    path = Path(source) if source else PINNED_ART / 'rig' / (p.stem + '.blend')
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
    arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    for obj in arm.children:
        if obj.name.startswith(p.stem):
            obj.name = obj.data.name = obj.name.replace(p.stem, stem(p))
    collection = arm.users_collection[0]
    collection.name = stem(p)
    find = lambda part: bpy.data.objects.get(f'{stem(p)}_{part}')
    return Context(p, bpy.context.scene, collection, arm, find('Body'), find('Equipment'), find('Fibres'))


def vertices(obj):
    import numpy as np
    out = np.empty(3 * len(obj.data.vertices), dtype='f')
    obj.data.vertices.foreach_get('co', out)
    return out.reshape(-1, 3).astype('d')


def corners(mesh):
    """By corner its face, its vertex and its shading normal."""
    import numpy as np
    size, vertex, normal = np.empty(len(mesh.polygons), 'i'), np.empty(len(mesh.loops), 'i'), np.empty(3 * len(mesh.loops), 'f')
    mesh.polygons.foreach_get('loop_total', size)
    mesh.loops.foreach_get('vertex_index', vertex)
    mesh.corner_normals.foreach_get('vector', normal)
    return np.repeat(np.arange(len(size)), size), vertex, normal.reshape(-1, 3)


def keeping(cut):
    """The light keeps falling as on the whole faces: Blender works custom normals out again from the new triangles."""
    @functools.wraps(cut)
    def triangles(objects):
        # The Unreal lab imports the roster and paths without Blender's NumPy.
        import numpy as np

        for obj in objects:
            mesh = obj.data
            if all(f.loop_total == 3 for f in mesh.polygons):
                continue
            face, vertex, normal = corners(mesh)
            many = len(mesh.vertices)
            mesh.attributes.new('whole_face', 'INT', 'FACE').data.foreach_set('value', np.arange(len(mesh.polygons)))
            cut([obj])
            home = np.empty(len(mesh.polygons), 'i')
            mesh.attributes['whole_face'].data.foreach_get('value', home)
            mesh.attributes.remove(mesh.attributes['whole_face'])
            now, at, own = corners(mesh)
            key = face.astype('q') * many + vertex
            order = np.argsort(key)
            want = normal[order[np.searchsorted(key, home[now].astype('q') * many + at, sorter=order)]]
            turned = np.degrees(2 * np.arcsin(np.minimum(np.linalg.norm(want - own, axis=1) / 2, 1))) > .5
            if turned.any():
                want[~turned] = 0.                              # zero means Blender's own normal
                mesh.normals_split_custom_set(want.tolist())
                mesh.update()
    return triangles


@keeping
def triangles(objects):
    """Cut every larger face into triangles, face shapes included, along the diagonals that Blender draws with.

    Those are the diagonals the cloth is solved on and a GLB is written with. Other ones make an FBX a different
    surface that stretches more in a reach.

    Call it before an FBX export and leave use_triangles off. In Blender 5.2 that option exports a copy of the mesh,
    and every face shape curve comes out as zero.
    """
    import bmesh
    for obj in objects:
        mesh = obj.data
        if all(f.loop_total == 3 for f in mesh.polygons):
            continue
        mesh.calc_loop_triangles()
        first = {}
        for t in mesh.loop_triangles:
            first.setdefault(t.polygon_index, set(t.vertices))
        ways = {'FIXED': [], 'ALTERNATE': []}
        for f in mesh.polygons:
            if f.loop_total == 4:
                a, b, c, d = f.vertices
                ways['FIXED' if {a, c} <= first[f.index] else 'ALTERNATE'].append(f.index)
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.faces.ensure_lookup_table()
        ways = {way: [bm.faces[k] for k in rows] for way, rows in ways.items()}
        for way, faces in ways.items():
            if faces:
                bmesh.ops.triangulate(bm, faces=faces, quad_method=way)
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4], ngon_method='EAR_CLIP')
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()


def figure(ctx):
    """Landmarks of the first pass, measured on the bind mesh in units of standing height."""
    from figure import Figure
    return Figure(ctx.p, vertices(ctx.body) / ctx.p.height)


def stamp(ctx):
    """Name the Blender that builds this person and the role of its computer. check.py copies both into the report, audit_r2.py asks for them.

    Deliveries come from one computer, which says MURIM_ROLE=render station. Every other build counts as a trial.
    """
    import os
    import bpy
    ctx.arm['built_with'], ctx.arm['built_role'] = bpy.app.version_string, os.getenv('MURIM_ROLE', 'workstation')


def save(ctx, path=None):
    import bpy
    path = Path(path or SCENES / f'{ctx.p.i:02d}.blend')
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(path), compress=True, relative_remap=False)
    return path
