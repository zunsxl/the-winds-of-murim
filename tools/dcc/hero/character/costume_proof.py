"""Blender: prove that the playable Hua Yan still wears exactly the pinned costume. Fails on any difference.

  python tools/ue_import/import_hero_character.py export                          first, read the game asset out of Unreal
  python tools/shuangjin/common/dcc.py blender tools/dcc/hero/character/costume_proof.py
  ... costume_proof.py accept-materials         after a wanted change in ue_materials.py: write the new record, look at its diff

Holds four things against the pinned study: the editable rig, the staged FBX, the mesh saved in the game project (its stored
mesh description, and Unreal's own export of it) and the 13 textures as Unreal stores them. One added texture is allowed, the
mask of worn parts, and it is listed apart from the approved ones. Positions, faces, UVs, normals and
slots may not differ at all beyond rounding. The loose hair and sandals keep their previous weights. The local hip and
thigh repair must match its exact pin and leave the rest of the playable skin intact. See proof_rules.py. Which vertices
are loose hair comes from the approved source alone, see loose_hair.json.
Normals are held against the study's own pinned FBX. The fine strands have no normals of their own in the Blender file, so the
approved export already worked them out when it cut their squares into triangles.
The 14 materials are held against hero_materials.json: every node, number, colour and texture. The study, its FBX and the list of
loose hair are pinned themselves. Before it may pass, the proof damages a good copy and must refuse every change.
"""
import hashlib
import json
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import kdtree

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
import proof_rules as rules  # noqa: E402
from proof_rules import SPLIT  # noqa: E402
from read_source import MESHES, SOURCE, arrays, column  # noqa: E402

RIG = ROOT / 'ArtSource/Characters/HuaYanHero/SK_HuaYan.blend'
FBX = ROOT / 'Staging/Characters/HuaYan/SK_HuaYan.fbx'
REPORT = ROOT / 'ArtSource/Characters/HuaYanHero/costume_proof.json'
PINS = ROOT / 'ArtSource/Characters/Shuangjin/files.sha256'
STAGED = ROOT / 'Staging/Characters/Shuangjin'
ADDED = 'T_HuaYan_Worn_MSK'  # drawn by worn_mask.py
HAIR = ROOT / 'ArtSource/Characters/HuaYanHero/loose_hair.json'
RECORD = ROOT / 'ArtSource/Characters/HuaYanHero/hero_materials.json'
LOOSE_SHA = 'e06c9d1c09ef247e3872a136f8c48f8822236559dc538c0c5784d942f4ff281d'  # of loose_hair.json with plain line ends
APPROVED_FBX = ROOT / 'Staging/Characters/Shuangjin/HuaYan/SK_HuaYan_Shuangjin.fbx'
MATERIALS = {'MI_HuaYan_Body': 'M_SJ_HuaYan_Body', 'MI_HuaYan_Eye': 'M_SJ_HuaYan_Body', 'MI_HuaYan_Hair': 'M_SJ_HuaYan_Body',
             'MI_HuaYan_Jewelry': 'M_SJ_HuaYan_Jewelry', 'MI_HuaYan_HairCard': 'M_SJ_HuaYan_HairCard',
             'MI_HuaYan_Lashes': 'M_SJ_Damask', 'MI_HuaYan_Strands': 'M_SJ_Damask'}
GAME = ROOT / 'Saved/HeroTeam/character/work/game'
CONTENT = ROOT / 'Content/Characters/HuaYan'
LIMIT_MM = rules.MOVE_MM


def sha(data):
    return hashlib.sha256(data).hexdigest()


def snapshot(path):
    bpy.ops.wm.open_mainfile(filepath=str(path))
    arm = bpy.data.objects['Armature']
    out = dict(joints=[(b.name, b.parent.name if b.parent else '', np.array(b.matrix_local), b.length)
                       for b in arm.data.bones], meshes={}, images={})
    for name in MESHES:
        obj = bpy.data.objects[name]
        data = arrays(obj)
        mesh = obj.data
        data['slots'] = [m.name for m in mesh.materials]
        data['poly_slot'] = column(mesh.polygons, 'material_index', 1, 'i4')
        data['poly_start'] = column(mesh.polygons, 'loop_start', 1, 'i4')
        dye = mesh.color_attributes.get('Dye')
        data['dye'] = column(dye.data, 'color', 4, 'f4') if dye else np.zeros(0)
        data['matrix'] = np.array(obj.matrix_world)
        data['poly_size'] = column(mesh.polygons, 'loop_total', 1, 'i4')
        out['meshes'][name] = data
    for image in bpy.data.images:
        if image.packed_file:
            key = Path(image.filepath.replace('\\', '/')).name or image.name
            out['images'][key] = sha(image.packed_file.data)
    return out


def pinned():
    """What the proof rests on: the wanted and the found hashes."""
    pins = {line[66:].strip(): line[:64] for line in PINS.read_text(encoding='utf8').splitlines() if line.strip()}
    files = {path.relative_to(ROOT).as_posix(): path for path in (SOURCE, APPROVED_FBX, HAIR)}
    want = {name: pins.get(name, 'not in files.sha256') for name in files}
    want[HAIR.relative_to(ROOT).as_posix()] = LOOSE_SHA
    have = {name: sha(path.read_bytes().replace(b'\r\n', b'\n') if path == HAIR else path.read_bytes()) if path.is_file() else ''
            for name, path in files.items()}
    return want, have


def loose_hair(old, errors):
    record = json.loads(HAIR.read_text(encoding='utf8'))
    if record['sourceSha256'] != sha(SOURCE.read_bytes()):
        errors.append('loose_hair.json was made from another source. Run regions.py')
    return {name: rules.unpack(record[name], len(old[name]['v'])) for name in MESHES}


def by_name(data, names):
    table = {str(n): i for i, n in enumerate(data['names'])}
    unknown = [name for name, i in table.items() if name not in names and data['w'][:, i].any()]
    if unknown:
        raise ValueError(f'Unknown groups carry weight: {unknown}')
    out = np.zeros((len(data['v']), len(names)), 'f4')
    for i, name in enumerate(names):
        if name in table:
            out[:, i] = data['w'][:, table[name]]
    return out


def compare_mesh(name, old, new, names, loose, errors, hips=None):
    def check(ok, text):
        if not ok:
            errors.append(f'{name}: {text}')
        return ok

    if not check(len(old['v']) == len(new['v']) and len(old['loop_v']) == len(new['loop_v']), 'topology changed'):
        return {}
    delta = float(np.abs(old['v'] - new['v']).max() * 1000.)
    check(delta <= LIMIT_MM, f'vertex moved {delta:.4f} mm')
    check(np.array_equal(old['loop_v'], new['loop_v']) and np.array_equal(old['poly_start'], new['poly_start']),
          'faces changed')
    uv = int((old['uv'] != new['uv']).any(1).sum())
    check(uv == 0, f'{uv} UV corners changed')
    normal = float(np.abs(old['loop_n'] - new['loop_n']).max())
    check(normal < 1e-4, f'normals changed by {normal}')
    check(np.array_equal(old['dye'], new['dye']), 'vertex dye changed')
    check(np.array_equal(old['matrix'], new['matrix']), 'object transform changed')
    before = np.array(old['slots'])[old['poly_slot']]
    after = np.array([SPLIT.get(s, s) for s in new['slots']])[new['poly_slot']]
    slots = int((before != after).sum())
    check(slots == 0, f'{slots} faces changed material')
    a, b = by_name(old, names), by_name(new, names)
    changed, faults = rules.weights(old['v'], a, b, names, loose, 1e-6, hips)
    errors += [f'{name}: {fault}' for fault in faults]
    count = (b > 0).sum(1)
    return dict(vertices=len(a), corners=len(old['uv']), maxPositionDeltaMm=round(delta, 6), changedUvCorners=uv,
                changedSlots=slots, maxNormalDelta=normal, changedWeights=changed,
                influences=[int(count.min()), int(count.max())])


def compare_joints(old, new, errors):
    kept = [row for row in new if not row[0].startswith('hair_')]
    if [r[:2] for r in kept] != [r[:2] for r in old]:
        errors.append('the 89 joints changed name, order or parent')
        return {}
    move = max(float(np.linalg.norm(a[2][:3, 3] - b[2][:3, 3])) for a, b in zip(old, kept)) * 1000.
    turn = max(float(np.degrees(np.linalg.norm(a[2][:3, :3] - b[2][:3, :3]) / np.sqrt(2.))) for a, b in zip(old, kept))
    if move > .001 or turn > .001:  # Blender rebuilds the rest axes in single precision when joints are added
        errors.append(f'rest pose moved by {move} mm and {turn} degrees')
    added = [row[0] for row in new if row[0].startswith('hair_')]
    roots = [row for row in new if row[0].endswith('_01') and row[0].startswith('hair_')]
    if any(row[1] != 'head' for row in roots):
        errors.append('a hair chain does not start at the head')
    return dict(kept=len(kept), maxRestDeltaMm=round(move, 7), maxRestTurnDegrees=round(turn, 7), added=added)


def textures(old, new, errors):
    pins = {line[66:].strip(): line[:64] for line in PINS.read_text(encoding='utf8').splitlines() if line.strip()}
    rows = {}
    for key, digest in old.items():
        if new.get(key) != digest:
            errors.append('packed texture changed: ' + key)
    for path in sorted([*(STAGED / 'HuaYan/Textures').glob('*.png'), *(STAGED / 'Textures').glob('T_SJ_Damask_*.png')]):
        digest = sha(path.read_bytes())
        rows[path.relative_to(ROOT).as_posix()] = digest
        if pins.get(path.relative_to(ROOT).as_posix()) != digest:
            errors.append('staged texture differs from its pin: ' + path.name)
    return dict(packedCompared=len(old), staged=rows)


def dye(mesh):
    """Colour per corner. The body of the study has none to compare."""
    count = len(mesh['loop_v'])
    rows = mesh['dye'].reshape(-1, 4) if len(mesh['dye']) else np.full((count, 4), np.nan)
    return (rows if len(rows) == count else rows[mesh['loop_v']]).astype('f8')


def together(old, names):
    """The approved body and strands as one mesh, in the order Unreal imported them."""
    a, b = (old[name] for name in MESHES)
    n, loops = len(a['v']), len(a['loop_v'])
    slots = [np.array(m['slots'])[m['poly_slot']] for m in (a, b)]
    return dict(v=np.r_[a['v'], b['v']].astype('f8'), w=np.r_[by_name(a, names), by_name(b, names)].astype('f8'),
                poly_start=np.r_[a['poly_start'], b['poly_start'] + loops], poly_size=np.r_[a['poly_size'], b['poly_size']],
                loop_v=np.r_[a['loop_v'], b['loop_v'] + n], loop_uv=np.r_[a['uv'], b['uv']].astype('f8'),
                loop_n=np.r_[a['loop_n'], b['loop_n']].astype('f8'), loop_colour=np.r_[dye(a), dye(b)], poly_slot=np.r_[slots[0], slots[1]])


def weigh(obj, names):
    out = np.zeros((len(obj.data.vertices), len(names)), 'f8')
    index = {g.index: names.index(g.name) for g in obj.vertex_groups if g.name in names}
    for vert in obj.data.vertices:
        for entry in vert.groups:
            out[vert.index, index[entry.group]] = entry.weight
    return out


def file_mesh(path, names):
    """An exported FBX, read back."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(path), use_custom_normals=True, ignore_leaf_bones=False, colors_type='LINEAR')
    parts, first = [], 0
    for name in MESHES:
        obj = bpy.data.objects[name]
        mesh, world = obj.data, np.array(obj.matrix_world)
        start = column(mesh.polygons, 'loop_start', 1, 'i4')[:, None] + np.arange(3)
        slots = np.array([m.name.partition('.')[0] for m in mesh.materials])
        layer = mesh.color_attributes.active_color or (mesh.color_attributes[0] if len(mesh.color_attributes) else None)
        paint = column(layer.data, 'color', 4, 'f4').astype('f8') if layer else np.full((len(mesh.loops), 4), np.nan)
        parts.append(dict(v=column(mesh.vertices, 'co', 3, 'f4') @ world[:3, :3].T + world[:3, 3], w=weigh(obj, names),
                          faces=column(mesh.loops, 'vertex_index', 1, 'i4')[start] + first,
                          uv=column(mesh.uv_layers[0].data, 'uv', 2, 'f4')[start].astype('f8'),
                          normal=(column(mesh.corner_normals, 'vector', 3, 'f4') @ world[:3, :3].T)[start].astype('f8'),
                          colour=paint[start],
                          slot=slots[column(mesh.polygons, 'material_index', 1, 'i4')]))
        first += len(mesh.vertices)
    return {key: np.concatenate([part[key] for part in parts]) for key in parts[0]}


def as_source(copy):
    """A triangle file in the shape rules.surface() expects of the approved side."""
    count = len(copy['faces'])
    return dict(v=copy['v'].astype('f8'), poly_start=np.arange(count) * 3, poly_size=np.full(count, 3), loop_v=copy['faces'].ravel(),
                loop_uv=copy['uv'].reshape(-1, 2), loop_n=copy['normal'].reshape(-1, 3),
                poly_slot=np.array([SPLIT.get(s, s) for s in copy['slot']]),
                **({'loop_colour': copy['colour'].reshape(-1, 4)} if 'colour' in copy else {}))


def approved_space(points):
    """Unreal centimetres, facing +X, back to the study's metres."""
    return np.stack([-points[..., 1], -points[..., 0], points[..., 2]], -1)


def stored(names):
    """The mesh description inside SK_HuaYan.uasset, as read_game_asset.py wrote it down."""
    data = json.loads((GAME / 'game.json').read_text(encoding='utf8'))
    bones = data['description']['bones']
    points = np.fromfile(GAME / 'points.f64', 'f8').reshape(-1, 3)
    rows = np.fromfile(GAME / 'weights.f64', 'f8').reshape(-1, 3)
    w = np.zeros((len(points), len(bones)))
    np.add.at(w, (rows[:, 0].astype(int), rows[:, 1].astype(int)), rows[:, 2])
    lost = [n for i, n in enumerate(bones) if n not in names and w[:, i].any()]
    if lost:
        raise ValueError(f'Unknown joints carry weight: {lost}')
    uv = np.fromfile(GAME / 'uvs.f64', 'f8').reshape(-1, 3, 2)
    uv[..., 1] = 1. - uv[..., 1]
    # Unreal's reader brightens colours by the sRGB curve, the asset and Unreal's own FBX export hold them plain. Take it off.
    colour = np.fromfile(GAME / 'colours.f64', 'f8').reshape(-1, 3, 4)
    rgb = colour[..., :3]
    colour[..., :3] = np.where(rgb <= .04045, rgb / 12.92, ((np.maximum(rgb, 0.) + .055) / 1.055) ** 2.4)
    return data, dict(v=approved_space(points) / 100., w=w[:, [bones.index(n) for n in names]],
                      faces=np.fromfile(GAME / 'corners.i32', 'i4').reshape(-1, 3), uv=uv,
                      normal=approved_space(np.fromfile(GAME / 'normals.f64', 'f8').reshape(-1, 3, 3)),
                      colour=colour,
                      slot=np.array(data['slotNames'])[np.fromfile(GAME / 'slots.i32', 'i4')])


def exported(source, proven, names, errors):
    """A second reading: Unreal's own FBX export of the asset, split at seams. Every vertex must be one of the proven ones.

    This is not what the graphics card holds. For any mesh Unreal rounds that further when it draws.
    """
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(GAME / 'exported.fbx'), use_custom_normals=True, ignore_leaf_bones=False)
    obj, = [o for o in bpy.data.objects if o.type == 'MESH']
    mesh, world = obj.data, np.array(obj.matrix_world)
    v = column(mesh.vertices, 'co', 3, 'f4') @ world[:3, :3].T + world[:3, 3]
    v = np.stack([v[:, 1], -v[:, 0], v[:, 2]], 1)  # the export keeps her facing +X
    tree = kdtree.KDTree(len(source['v']))
    for i, point in enumerate(source['v']):
        tree.insert(point, i)
    tree.balance()
    w, uv = weigh(obj, names), column(mesh.uv_layers[0].data, 'uv', 2, 'f4').astype('f8')
    loops, own = [[] for _ in range(len(source['v']))], [[] for _ in range(len(v))]
    for loop, vertex in enumerate(source['loop_v'].tolist()):
        loops[vertex].append(loop)
    for loop, vertex in enumerate(column(mesh.loops, 'vertex_index', 1, 'i4').tolist()):
        own[vertex].append(loop)
    far = heavy = slid = 0.
    for i, point in enumerate(v):
        near = tree.find_range(point, LIMIT_MM / 1000.)
        if not near:
            far = max(far, tree.find(point)[2] * 1000.)
            continue
        far = max(far, min(row[2] for row in near) * 1000.)
        heavy = max(heavy, min(np.abs(proven[row[1]] - w[i]).max() for row in near))
        there = source['loop_uv'][[loop for row in near for loop in loops[row[1]]]]
        slid = max(slid, max(np.abs(there - uv[loop]).max(1).min() for loop in own[i]))
    faces = len(mesh.polygons)
    used = np.array([m.name.partition('.')[0] for m in mesh.materials])[column(mesh.polygons, 'material_index', 1, 'i4')]
    want = {str(s): int(((source['poly_size'] - 2) * (source['poly_slot'] == s)).sum()) for s in np.unique(source['poly_slot'])}
    family = np.array([MATERIALS.get(u, u) for u in used])
    have = {s: int((family == s).sum()) for s in want}
    for bad, text in ((far > LIMIT_MM, f'an exported vertex is {far:.4f} mm from any approved one'),
                      (heavy > rules.WEIGHT, f'an exported weight is {heavy:.4f} off'),
                      (slid > rules.UV, f'an exported UV is {slid:.5f} off'), (want != have, f'faces per slot {have}, not {want}')):
        if bad:
            errors.append('game asset as Unreal exports it: ' + text)
    return dict(vertices=len(v), faces=faces, maxPositionDeltaMm=round(far, 6), maxWeightDelta=float(heavy),
                weightSums=[round(float(x), 6) for x in (w.sum(1).min(), w.sum(1).max())], maxUvDelta=float(slid), facesPerSlot=have)


def pixels(path):
    image = bpy.data.images.load(str(path), check_existing=False)
    image.colorspace_settings.name = 'Non-Color'
    out = np.empty(len(image.pixels), 'f4')
    image.pixels.foreach_get(out)
    size = tuple(image.size)
    bpy.data.images.remove(image)
    return size, np.rint(out * 255.).astype('u1')


def stored_textures(data, errors):
    rows = {}
    for path in sorted([*(STAGED / 'HuaYan/Textures').glob('*.png'), *(STAGED / 'Textures').glob('T_SJ_Damask_*.png')]):
        asset = f'{CONTENT.relative_to(ROOT).as_posix()}/Textures/{path.stem}.uasset'
        (size, want), (other, have) = pixels(path), pixels(GAME / path.name)
        off = -1 if size != other else int((want != have).reshape(-1, 4).any(1).sum())
        md5 = hashlib.md5(path.read_bytes()).hexdigest()
        if off or data['textures'][path.stem][0]['md5'] != md5:
            errors.append(f'game texture {path.stem}: {off} pixels differ from the approved picture')
        rows[asset] = dict(sha256=data['assetSha256'][asset], approved=path.relative_to(ROOT).as_posix(), pixels=len(want) // 4,
                           changedPixels=off)
    if len(rows) != 13:
        errors.append(f'{len(rows)} textures instead of 13')
    return rows


def added_texture(data, errors):
    """The one file beside the approved textures. Anything else in the folder fails."""
    path = ROOT / f'Staging/Characters/HuaYan/Textures/{ADDED}.png'
    folder = f'{CONTENT.relative_to(ROOT).as_posix()}/Textures'
    approved = {p.stem for p in (*(STAGED / 'HuaYan/Textures').glob('*.png'), *(STAGED / 'Textures').glob('T_SJ_Damask_*.png'))}
    extra = set(data['textures']) - approved
    if extra != {ADDED}:
        errors.append(f'added textures {sorted(extra)} instead of {ADDED}')
        return {}
    (size, want), (other, have) = pixels(path), pixels(GAME / path.name)
    off = -1 if size != other else int((want != have).reshape(-1, 4).any(1).sum())
    if off or data['textures'][ADDED][0]['md5'] != hashlib.md5(path.read_bytes()).hexdigest():
        errors.append(f'added texture {ADDED}: {off} pixels differ from the drawn mask')
    asset = f'{folder}/{ADDED}.uasset'
    return {asset: dict(sha256=data['assetSha256'][asset], source=path.relative_to(ROOT).as_posix(), sourceSha256=sha(path.read_bytes()),
                        pixels=len(want) // 4, changedPixels=off, status='added, replaces no approved file')}


def stored_materials(data, errors):
    want = json.loads(RECORD.read_text(encoding='utf8'))['materials'] if RECORD.is_file() else {}
    errors += ['game asset: ' + fault for fault in rules.materials(want, data['materials'])]
    folder = f'{CONTENT.relative_to(ROOT).as_posix()}/Materials'
    if len(data['materials']) != 14:
        errors.append(f"{len(data['materials'])} materials instead of 14")
    return {f'{folder}/{name}.uasset': dict(sha256=data['assetSha256'][f'{folder}/{name}.uasset']) for name in sorted(data['materials'])}


def game_asset(source, study, staged, rig, loose, names, errors, hips):
    """The mesh in the game project itself, not the file it once came from."""
    data, copy = stored(names)
    for asset, digest in data['assetSha256'].items():
        if sha((ROOT / asset).read_bytes()) != digest:
            errors.append(f'{asset} changed since it was read. Run the export step again')
    plain = {key: value for key, value in copy.items() if key != 'normal'}
    report, faults = rules.surface(source, plain)
    twin, also = rules.surface(study, copy)
    faults += [fault + ' (against the approved FBX)' for fault in also]
    paint, last = rules.surface(as_source(staged), copy)
    faults += [fault + ' (against the staged FBX)' for fault in last]
    changed, more = rules.weights(source['v'], source['w'], copy['w'], names, loose, hips=hips)
    against, last = rules.same_weights(rig, copy['w'])
    errors += ['game asset: ' + fault for fault in (*faults, *more, *last)]
    mesh, skeleton = (f'{CONTENT.relative_to(ROOT).as_posix()}/{n}_HuaYan.uasset' for n in ('SK', 'SKEL'))
    return dict(readWith='Unreal ' + data['engine'], mesh=dict(asset=mesh, sha256=data['assetSha256'][mesh]),
                skeleton=dict(asset=skeleton, sha256=data['assetSha256'][skeleton]), importedFrom=data['importedFrom'],
                stored=dict(againstApprovedBlend=report, againstApprovedFbx=twin, againstStagedFbx=paint, changedWeights=changed,
                            againstProvenRig=against),
                exportedByUnreal=exported(source, copy['w'], names, errors), textures=stored_textures(data, errors),
                added=added_texture(data, errors), materials=stored_materials(data, errors),
                allowedRounding=dict(positionMm=LIMIT_MM, uv=rules.UV, weight=rules.WEIGHT, normalDegrees=rules.NORMAL_DEG)), copy


def main():
    if not (GAME / 'game.json').is_file():
        raise SystemExit('Run tools/ue_import/import_hero_character.py export first, it reads the game asset this proof judges')
    errors = []
    want, have = pinned()
    errors += rules.inputs(want, have)
    if any(not digest for digest in have.values()):
        raise SystemExit('; '.join(errors))
    if 'accept-materials' in sys.argv:
        found = json.loads((GAME / 'game.json').read_text(encoding='utf8'))['materials']
        note = 'What the 14 materials hold, accepted on purpose. costume_proof.py refuses anything else.'
        RECORD.write_text(json.dumps(dict(schemaVersion=1, note=note, materials=found), indent=1) + '\n', encoding='utf8', newline='\n')
    old, new = snapshot(SOURCE), snapshot(RIG)
    names = [row[0] for row in new['joints']]
    loose = loose_hair(old['meshes'], errors)
    source = together(old['meshes'], names)
    rig = np.r_[tuple(by_name(new['meshes'][name], names) for name in MESHES)].astype('f8')
    hips, skin, faults = rules.proven_hips(source, rig, names)
    errors.extend(faults)
    meshes = {name: compare_mesh(name, old['meshes'][name], new['meshes'][name], names, loose[name], errors,
                                 hips if name == 'BodyClean' else None) for name in MESHES}
    everywhere = np.r_[tuple(loose[name] for name in MESHES)]
    study = as_source(file_mesh(APPROVED_FBX, names))
    del study['loop_colour']  # stored with a curve, the study itself is the better witness
    copy = file_mesh(FBX, names)
    fbx, faults = rules.surface(study, copy)
    dyes, also = rules.surface(source, {key: value for key, value in copy.items() if key != 'normal'})
    faults += [fault + ' (against the study)' for fault in also]
    changed, more = rules.weights(source['v'], source['w'], copy['w'], names, everywhere, hips=hips)
    against, last = rules.same_weights(rig, copy['w'])
    errors += ['staged FBX: ' + fault for fault in (*faults, *more, *last)]
    fbx.update(coloursAgainstStudy={k: dyes.get(k) for k in ('colourFaces', 'maxColourDelta')},
               md5=hashlib.md5(FBX.read_bytes()).hexdigest(), changedWeights=changed, againstProvenRig=against)
    staged = copy
    game, copy = game_asset(source, study, staged, rig, everywhere, names, errors, hips)
    refused = rules.wrong_copies(as_source(staged), copy, source['w'], copy['w'], names, everywhere, hips)
    record = json.loads(RECORD.read_text(encoding='utf8'))['materials'] if RECORD.is_file() else {}
    refused.update(rules.wrong_inputs(record, json.loads((GAME / 'game.json').read_text(encoding='utf8'))['materials'], want, have))
    errors += [f'the proof missed a wrong copy: {name}' for name, seen in refused.items() if not seen]
    report = dict(schemaVersion=2, source=SOURCE.relative_to(ROOT).as_posix(), rig=RIG.relative_to(ROOT).as_posix(), pinnedInputs=have,
                  sha256={p.name: sha(p.read_bytes()) for p in (SOURCE, APPROVED_FBX, RIG, FBX, HAIR)}, gameAsset=game, meshes=meshes,
                  joints=compare_joints(old['joints'], new['joints'], errors), skin=skin,
                  textures=textures(old['images'], new['images'], errors), fbx=fbx, wrongCopiesRefused=refused,
                  limitMm=LIMIT_MM, errors=errors, passed=not errors)
    REPORT.write_text(json.dumps(report, indent=2) + '\n', encoding='utf8')
    print('HERO costume proof', 'PASSED' if not errors else 'FAILED', json.dumps(dict(
        stored={k: v for k, v in game['stored'].items()}, exported=game['exportedByUnreal'], fbx=fbx, refused=refused, errors=errors)))
    if errors:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
