"""Hua Yan's files for Engine: centimetre FBX of the full model, both detail levels and the clip, her GLB and her maps.

    python -B slot.py blender hero_deliver.py -- [--only full levels clip glb maps blend native]

Writes stage/FBX, stage/LOD1, stage/LOD2 and stage/Clips as engine/people.py expects them, stage/GLB, maps.json and the
editable scene with every map packed, stage/rig. The
full model skips deliver.ready, which repairs UVs, because hers are locked. Every mesh file is read back: points, UVs and
shading normals must be those of the scene. Results go to delivery.json.
"""
import argparse
from contextlib import contextmanager
import copy
import getpass
import hashlib
import io
import json
from pathlib import Path
import re
import socket
import struct
import sys
import time
from types import SimpleNamespace

import bpy
import numpy as np
import zstandard

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check as check_cast
import check_gltf
import core
import deliver
import hero_act
import hero_check
import hero_core as hc

STAGE = hc.HERE/'stage'
KINDS = ('full', 'levels', 'clip', 'glb', 'maps', 'blend', 'native')
core.STAGE = core.ART = STAGE                           # deliver.py names its files from here


def corners(mesh):
    """Points, and by corner the vertex, the UV and the shading normal."""
    n = len(mesh.loops)
    v, ids, uv, normal = np.empty(3*len(mesh.vertices), 'f'), np.empty(n, 'i'), np.empty(2*n, 'f'), np.empty(3*n, 'f')
    mesh.vertices.foreach_get('co', v)
    mesh.loops.foreach_get('vertex_index', ids)
    mesh.uv_layers['UVMap'].uv.foreach_get('vector', uv)
    mesh.corner_normals.foreach_get('vector', normal)
    return v.reshape(-1, 3), ids, uv.reshape(-1, 2), normal.reshape(-1, 3)


def read(path):
    """The same arrays straight from an FBX file, by mesh name."""
    from io_scene_fbx import parse_fbx
    root, _ = parse_fbx.parse(str(path))
    child = lambda e, name: next(c for c in e.elems if c.id == name)
    array = lambda e, name, kind: np.asarray(child(e, name).props[0], kind)
    out = {}
    for e in child(root, b'Objects').elems:
        if e.id != b'Geometry' or e.props[2] != b'Mesh':
            continue
        ids = array(e, b'PolygonVertexIndex', 'i').copy()
        ids[ids < 0] = ~ids[ids < 0]
        normal = child(e, b'LayerElementNormal')
        n = array(normal, b'Normals', 'd').reshape(-1, 3)[array(normal, b'NormalsIndex', 'i')]
        if child(normal, b'MappingInformationType').props[0] == b'ByVertice':        # a mesh without a single hard edge
            n = n[ids]
        layer = next(c for c in e.elems if c.id == b'LayerElementUV' and child(c, b'Name').props[0] == b'UVMap')
        uv = array(layer, b'UV', 'd').reshape(-1, 2)[array(layer, b'UVIndex', 'i')]
        out[e.props[1].split(b'\x00')[0].decode()] = array(e, b'Vertices', 'd').reshape(-1, 3)/100., ids, uv, n
    return out


def check(path, scene):
    """Largest difference between a file and the scene it came from, over all parts."""
    file, worst = read(path), dict(point_mm=0., uv=0., normal_degrees=0.)
    if set(file) != set(scene):
        raise RuntimeError(f'{path.name} holds {sorted(file)}, the scene {sorted(scene)}')
    for name, (v, ids, uv, n) in scene.items():
        fv, fids, fuv, fn = file[name]
        if len(fv) != len(v) or not np.array_equal(fids, ids):
            raise RuntimeError(f'{path.name}: {name} has other corners')
        unit = lambda a: a/np.maximum(np.linalg.norm(a, axis=1, keepdims=True), 1e-12)
        turn = np.degrees(2.*np.arcsin(np.minimum(np.linalg.norm(unit(fn) - unit(n), axis=1)/2., 1.)))
        for key, value in (('point_mm', 1000.*np.abs(fv - v).max()), ('uv', np.abs(fuv - uv).max()), ('normal_degrees', turn.max())):
            worst[key] = max(worst[key], round(float(value), 6))
    if worst['point_mm'] > .001 or worst['uv'] > 1e-6 or worst['normal_degrees'] > .05:
        raise RuntimeError(f'{path.name} differs from the scene: {worst}')
    return worst


@contextmanager
def scene_normals(objects):
    """Let the FBX writer take the normals of the scene as it is in metres.

    The export scales everything to centimetres. Blender then works out the plain normals again, and on faces far below
    a square millimetre the rounding turns them by up to 7 degrees, the locked costume included.
    """
    from io_scene_fbx import export_fbx_bin as writer
    known, plain = {}, writer.nors_transformed
    for obj in objects:
        for source in (obj.data.corner_normals, obj.data.vertex_normals):
            n = np.empty(3*len(source), 'f')
            source.foreach_get('vector', n)
            known.setdefault(len(n), []).append(n)

    def exact(raw, *rest):
        same = [n for n in known.get(len(raw), ()) if (np.abs(n - raw) > .05).mean() < .01]     # the same mesh
        return plain(same[0] if same else raw, *rest)

    writer.nors_transformed = exact
    try:
        yield
    finally:
        writer.nors_transformed = plain


def nameless(path):
    """Take the folders of this computer out of an FBX. Each string keeps its length, so that nothing else in the file moves."""
    data = bytearray(path.read_bytes())
    for root in {str(core.ROOT), core.ROOT.as_posix(), str(Path.home()), Path.home().as_posix()}:
        at = data.find(root.encode())
        while at >= 0:
            size = struct.unpack_from('<I', data, at - 4)[0]
            if data[at - 5:at - 4] != b'S' or not len(root) <= size < 1024:
                raise RuntimeError(f'{path.name} names a folder outside a string')
            end = max(data.rfind(mark, at, at + size) for mark in (b'/', b'\\')) + 1
            data[at:end] = (b'./'*(end - at))[-(end - at):]
            at = data.find(root.encode())
    path.write_bytes(data)


def rest(ctx):
    """Bind pose, no action, face at rest."""
    if ctx.arm.animation_data:
        ctx.arm.animation_data.action = None
    for obj in deliver.parts(ctx):
        keys = obj.data.shape_keys
        if keys:
            keys.animation_data_clear()
            for block in keys.key_blocks[1:]:
                block.value = 0.


def model(scene, folder):
    ctx = hero_act.open_stage(STAGE/scene)
    rest(ctx)
    core.triangles(deliver.parts(ctx))
    for obj in deliver.parts(ctx):
        obj.data.name = obj.name
    kept = {o.data.name: corners(o.data) for o in deliver.parts(ctx)}
    with scene_normals(deliver.parts(ctx)):
        path = deliver.fbx(ctx, STAGE/folder/f'{hc.STEM}.fbx')
    nameless(path)
    facts = dict(weights=ctx.scene.get('built_weights'), parts={k: len(c[1])//3 for k, c in kept.items()}, bones=len(ctx.arm.data.bones),
                 face_shapes=len(ctx.body.data.shape_keys.key_blocks) - 1 if ctx.body.data.shape_keys else 0,
                 difference=check(path, kept))
    return path, facts


def clip():
    ctx = hero_act.open_stage(STAGE/'25_act.blend')
    want, sheet, weights = check_cast.played(ctx), check_cast.Sheet(), ctx.scene.get('built_weights')
    path, = deliver.clips(ctx)
    nameless(path)
    found = check_cast.clip(path.stem, want[path.stem], sheet)     # opens the file and plays it beside the scene
    if sheet.faults:
        raise RuntimeError('; '.join(sheet.faults))
    return path, dict(weights=weights, frames=want[path.stem]['length'] + 1, fps=30, **found)


def made_with():
    """Which Blender built her scene and which one checks it. The audit wants the same for both."""
    scene = hero_act.open_stage().scene
    built, role = scene.get('built_with'), scene.get('built_role')
    if built != bpy.app.version_string:
        raise RuntimeError(f'The scene was built with {built}, this is {bpy.app.version_string}. Run hero_build.py')
    return dict(built_with=built, blender=bpy.app.version_string, role=role)


def pictures(ctx):
    """{slot: {image name: (file, colour space)}} of everything her materials use."""
    out = {}
    for obj in deliver.parts(ctx):
        for mat in obj.data.materials:
            for node in mat.node_tree.nodes:
                if node.type == 'TEX_IMAGE' and node.image:
                    path = Path(bpy.path.abspath(node.image.filepath)).resolve()
                    out.setdefault(mat.name, {})[path.stem] = path, node.image.colorspace_settings.name
    return out


def glb():
    """Her GLB in the bind pose, with every map inside. The locked slots keep the material values of the pinned GLB."""
    ctx = hero_act.open_stage(STAGE/'25.blend')
    rest(ctx)
    core.triangles(deliver.parts(ctx))
    ctx.p = SimpleNamespace(i=ctx.p.i, key=ctx.p.key, height=ctx.p.height, role='Hua Yan')
    found, weights = pictures(ctx), ctx.scene.get('built_weights')
    deliver.maps_of = lambda slot, p: ({name.rsplit('_', 1)[-1]: file for name, (file, _) in found.get(slot, {}).items()}, None)
    want = check_cast.expectation(ctx, True)
    whole, core.WORK = core.WORK, hc.HERE/'tmp'         # the raw export goes there for a moment
    try:
        path = deliver.glb(ctx)
    finally:
        core.WORK = whole
    doc, buf = deliver.first.read_binary(path)
    pinned = json.loads(json.dumps(check_gltf.load(core.PINNED_STAGE/'HuaYan'/'SK_HuaYan_Shuangjin.glb')[0]))
    index = {doc['images'][t['source']]['name']: k for k, t in enumerate(doc['textures'])}
    for name, (file, _) in found['M_SJ_HuaYan_Body'].items():       # the shared tool leaves her mask out
        if name not in index:
            content = file.read_bytes()
            buf.extend(b'\0'*(-len(buf) % 4))
            doc['bufferViews'].append(dict(buffer=0, byteLength=len(content), byteOffset=len(buf)))
            buf.extend(content)
            doc['images'].append(dict(bufferView=len(doc['bufferViews']) - 1, mimeType='image/png', name=name))
            index[name] = len(doc['textures'])
            doc['textures'].append(dict(sampler=0, source=len(doc['images']) - 1))

    def moved(value):
        """The same material with the texture numbers of this file."""
        if isinstance(value, dict):
            return {k: index[pinned['images'][pinned['textures'][v]['source']]['name']] if k == 'index' else moved(v)
                    for k, v in value.items()}
        return value

    old = {m['name']: m for m in pinned['materials']}
    doc['materials'] = [moved(copy.deepcopy(old[m['name']])) if m['name'] in old else m for m in doc['materials']]
    for mat in doc['materials']:
        if mat['name'].endswith('_HuaYan_Hair'):
            mat['pbrMetallicRoughness']['roughnessFactor'] = .54            # the middle of her .46 to .62
    doc['extensionsUsed'] = sorted({*doc.get('extensionsUsed', ()), *(e for m in doc['materials'] for e in m.get('extensions', ()))})
    deliver.first.write_binary(path, doc, buf)
    result = check_gltf.check(path)
    # Read it back as any other program would, and compare joints, weights, counts, shapes, slots and bounds with the scene.
    sheet = check_cast.Sheet()
    check_cast.empty()
    bpy.ops.import_scene.gltf(filepath=str(path), merge_vertices=False)
    parts = check_cast.compare('GLB', sheet, hc.STEM, want, .25)['parts']
    if sheet.faults:
        raise RuntimeError('; '.join(sheet.faults))
    return path, dict(weights=weights, errors=result['errors'], warnings=result['warnings'], slots=[m['name'] for m in doc['materials']],
                      bounds_error_mm=max(p['bounds_error_mm'] for p in parts.values()))


def no_names(path):
    """Unpacks the saved scene without Blender and refuses it if it names a user, a computer or a folder."""
    raw = zstandard.ZstdDecompressor().stream_reader(io.BytesIO(path.read_bytes()), read_across_frames=True).read()
    if raw[:7] != b'BLENDER':
        raise RuntimeError(f'{path.name} could not be unpacked')
    words = [re.escape(name.lower()) for name in (getpass.getuser(), socket.gethostname())]
    look = re.compile(b'|'.join([w.encode(code) for w in words for code in ('utf-8', 'utf-16-le')]
                                + [rb'[a-z]:[\\/]+[\w .-]{2,}[\\/][\w .\\/()+-]{2,}', rb'[\\/]?(?:users|home)[\\/]+[\w .-]{2,}']))
    found = sorted({m[0][:60] for m in look.finditer(raw.lower())})
    if found:
        raise RuntimeError(f'{path.name} names {found}')


def blend():
    """The editable scene with her clip and every map inside."""
    ctx = hero_act.open_stage(STAGE/'25_act.blend')
    ctx.p = SimpleNamespace(i=ctx.p.i, key=ctx.p.key, height=ctx.p.height, role='Hua Yan')
    path = deliver.blend(ctx)
    for image in bpy.data.images:                       # a packed picture remembers the folder it came from
        for packed in image.packed_files:
            packed.filepath = f'//textures/{Path(packed.filepath).name}'
    for block in (*bpy.data.meshes, *bpy.data.armatures):       # so does a block that once came from a library
        if block.library_weak_reference:
            block.library_weak_reference.filepath = f'//{Path(block.library_weak_reference.filepath).name}'
    for space in (s for screen in bpy.data.screens for area in screen.areas for s in area.spaces):
        if space.type == 'FILE_BROWSER' and space.params:
            space.params.directory = b'x'*1000          # a shorter text leaves the end of the longer one in the file
            space.params.directory = b'//'
    core.save(ctx, path)
    no_names(path)
    loose = [i.name for i in bpy.data.images if i.source == 'FILE' and i.users and not i.packed_file]
    if loose:
        raise RuntimeError(f'Not packed: {loose}')
    return path, dict(weights=ctx.scene.get('built_weights'), clips=[a.name for a in bpy.data.actions])


def native(report):
    """The measures of the delivered scene, with the proofs of hero_lock.py and the outlines of hero_levels.py."""
    path = STAGE/'rig'/f'{hc.STEM}.blend'
    load = lambda name: json.loads((hc.HERE/name).read_text(encoding='utf-8'))
    report['native'] = dict(file=path.relative_to(STAGE).as_posix(), sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                            **hero_check.native(hero_act.open_stage(path)),
                            locked={name: load(f'lock_{name}.json') for name in ('mesh', 'touching', 'texels')})
    report['native']['measured_at'] = time.strftime('%Y-%m-%d %H:%M:%S')
    if hc.EASE.is_file():
        report['eased_skin'] = dict(weights=hc.stamp(), **load('ease.json'))
    report['levels'] = {name: {k: row[k] for k in ('body_bounds_change_mm', 'body_outline_mm', 'outline_mm', 'outline_limit_mm', 'retained percent')}
                        for name, row in load('levels.json').items()}


def maps():
    """Every picture her materials use, from the root of the repository, with its fingerprint."""
    out = {slot: {name: dict(file=path.relative_to(core.ROOT).as_posix(), colour_space=space,
                             sha256=hashlib.sha256(path.read_bytes()).hexdigest()) for name, (path, space) in found.items()}
           for slot, found in pictures(hero_act.open_stage()).items()}
    (hc.HERE/'maps.json').write_text(json.dumps(out, indent=1) + '\n', encoding='utf-8')
    print('DELIVER maps', sum(map(len, out.values())), 'pictures in', len(out), 'materials', flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--only', nargs='+', choices=KINDS, default=KINDS)
    only = ap.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []).only
    jobs = [('full', lambda: model('25.blend', 'FBX'))] + [
        ('levels', lambda n=n: model(f'25_LOD{n}.blend', f'LOD{n}')) for n in (1, 2)] + [('clip', clip), ('glb', glb), ('blend', blend)]
    path = hc.HERE/'delivery.json'
    report = json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {}
    report['made_with'] = made_with()
    path.write_text(json.dumps(report, indent=1) + '\n', encoding='utf-8')
    for kind, job in jobs:
        if kind in only:
            file, facts = job()
            name = file.relative_to(STAGE).as_posix()
            report[name] = dict(bytes=file.stat().st_size, sha256=hashlib.sha256(file.read_bytes()).hexdigest(), **facts)
            report[name]['made_at'] = time.strftime('%Y-%m-%d %H:%M:%S')
            if facts['weights'] != hc.stamp():
                raise RuntimeError(f"{name} comes from a scene with the weights {facts['weights']}, not {hc.stamp()}. Build the scenes again")
            print('DELIVER', name, json.dumps(report[name]), flush=True)
            path.write_text(json.dumps(report, indent=1) + '\n', encoding='utf-8')
    if 'maps' in only:
        maps()
    if 'native' in only:
        native(report)
        path.write_text(json.dumps(report, indent=1) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
