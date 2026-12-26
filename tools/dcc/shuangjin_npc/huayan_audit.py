"""Read-only Hua Yan delivery audit. Use --report to archive the native comparison."""
import argparse
from colorsys import rgb_to_hsv
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import binary_dilation

sys.dont_write_bytecode = True
from audit import ART, STAGE, TEX, WORK, check, checksum
import huayan_chains
import huayan_heal
import huayan_pose
import huayan_source
import huayan_weights


NAME = 'SK_HuaYan_Shuangjin'
DEST = ART / 'HuaYan'
EXPORT = STAGE / 'HuaYan'
MAPS = EXPORT / 'Textures'
SOURCE = huayan_source.REF / 'clean'
REPORT = DEST / 'verification.json'
SLOTS = {'M_SJ_HuaYan_' + family: 'T_HuaYan_' + family for family in ('Body', 'HairCard', 'Jewelry')}
SLOTS['M_SJ_Damask'] = 'T_SJ_Damask'
WEAPON = re.compile(rb'sword|scabbard|sheath|weapon|blade', re.I)


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


@lru_cache(maxsize=1)
def approved_body():
    """The approved mesh, and its texels placed on the body."""
    ref = huayan_source.read()
    return ref, huayan_heal.Surface(ref['v'], ref['tri'], ref['uv'], ref['mat'])


def chains(folder=MAPS):
    """Protect the jewelry that is painted on the skin slot.

    Slots cannot show these links. Trace every strand on the approved maps,
    then allow no change in its width and no longer gap on the way to its bead.
    """
    s = approved_body()[1]
    old, new = ({}, {})
    for tag in ('D', 'N', 'ORM', 'MSK'):
        name = 'T_HuaYan_Body_' + tag + '.png'
        for store, root in ((old, SOURCE), (new, folder)):
            with Image.open(root / name) as sheet:
                store[tag] = np.asarray(sheet.convert('RGB'))[s.row, s.col]
    report, faults = {}, []
    # Neck cords, and every gold texel on the chest, back and arms.
    z = s.p[:, 2]
    moved = np.any([np.any(old[t] != new[t], axis=1) for t in old], axis=0)
    for label, owned in (('neck_cords', huayan_chains.cords(s)),
                         ('upper_body_gold', (old['ORM'][:, 2] > 60) & (z > 1090.) & (z < 1440.))):
        check(owned.sum() > 3000, 'Untraced jewelry', label)
        report[label] = dict(texels=int(owned.sum()), changed=int((owned & moved).sum()))
        if report[label]['changed']:
            faults.append(f"{label}: {report[label]['changed']} texels changed")
    for label, low, high in (('waist', (-190., -190., 845.), (190., 190., 1090.)),
                             ('forehead', (-50., -200., 1500.), (50., -80., 1565.))):
        brow = label == 'forehead'
        part, ids = s.part(low, high)
        before, after = ({tag: m[tag][ids] for tag in m} for m in (old, new))
        lines, owned, skin = huayan_heal.strands(part, before, brow)
        check(owned.sum() > (15000 if brow else 90000), 'Untraced chain', label)
        changed = np.any([np.any(before[t] != after[t], axis=1) for t in before], axis=0)
        # The forehead skin was toned for the portrait, so read its links
        # against their own skin.
        tone = huayan_heal.strands(part, after, brow)[2] if brow else skin
        drawn = [owned & (huayan_chains.ink(m['D'].astype(float), m['ORM'][:, 2], base) > .4)
                 for m, base in ((before, skin), (after, tone))]
        gaps = {name: [round(float(huayan_chains.breaks(part, line, d)), 2) for d in drawn]
                for name, line in lines.items()}
        row = dict(strands=len(lines), texels=int(owned.sum()), changed=int((owned & changed).sum()),
                   drawn_share=round(float(drawn[1].sum()/drawn[0].sum()), 4), gaps_mm=gaps)
        if not brow:
            # Gold may go only where a whole fleck lies clear of the jewelry.
            gold = before['ORM'][:, 2] > 60
            kept = owned | huayan_heal.costume(part, before) | gold & ~changed
            close = gold & changed & huayan_heal.near(part.p, part.p[kept], .8)
            row.update(gold_removed=int((gold & changed).sum()), gold_removed_beside_jewelry=int(close.sum()))
            if row['changed'] or close.any():
                faults.append(f"{label}: {row['changed']} strand texels changed, "
                              f"{int(close.sum())} gold texels cut from jewelry")
        elif row['drawn_share'] < .87:
            faults.append(f"{label}: links thinned to {row['drawn_share']:.1%}")
        faults += [f'{label}: {name} gap {a} mm grew to {b} mm' for name, (a, b) in gaps.items() if b > a+.25]
        report[label] = row
    check(not faults, 'Damaged painted jewelry', '; '.join(faults))
    return report


def outfit():
    # Rasterize from the approved GLB, independent of the delivered UVs.
    # Include the gold trim and cloth sharing the skin atlas below the neck.
    ref, s = approved_body()
    selected = np.isin(ref['mat'], [0, 3]) & (ref['v'][ref['tri'], 2].max(axis=1) < 1.35)
    check(ref['names'][3] == 'M_HuaYan_OutfitGold' and selected[ref['mat'] == 3].all(),
          'Incomplete outfit coverage')
    canvas = Image.new('L', (4096, 4096))
    draw = ImageDraw.Draw(canvas)
    xy = ref['uv'][selected] * [4096., -4096.] - [.5, -4095.5]
    for face in xy.round().astype(int).reshape(-1, 6).tolist():
        draw.polygon(face, fill=1)
    mask = np.asarray(canvas, dtype=bool)
    check(mask.any(), 'Empty outfit UV mask')
    old, new = {}, {}
    for suffix in ('D', 'N', 'ORM', 'MSK'):
        name = 'T_HuaYan_Body_' + suffix + '.png'
        with Image.open(SOURCE / name) as first, Image.open(MAPS / name) as second:
            check(first.size == second.size == canvas.size, 'Atlas size', name)
            # MSK carries an additional specular channel in the new delivery.
            old[suffix], new[suffix] = (np.asarray(im.convert('RGB')) for im in (first, second))
    changed = np.zeros(mask.shape, dtype=bool)
    for suffix in old:
        changed |= np.any(old[suffix] != new[suffix], axis=2)

    # Three kinds of bare texel may differ: flat waist skin beside the chains,
    # the tinted skin of the back, and hair packed with the skin. Place every
    # texel on the approved body and judge it by the approved maps only.
    x, y, z = s.p.T
    approved = {k: sheet[s.row, s.col] for k, sheet in old.items()}
    metal = approved['ORM'][:, 2] > 60
    bare = np.zeros(len(x), dtype=np.uint8)
    waist, ids = s.part((-190., -190., 845.), (190., 190., 1090.))
    local = {k: approved[k][ids] for k in approved}
    worn = huayan_heal.costume(waist, local) | huayan_heal.strands(waist, local)[1]
    zone = (waist.p[:, 2] > 850.) & (waist.p[:, 2] < 1085.) & (abs(waist.p[:, 0]) < 185.)
    zone &= (waist.p[:, 1] < 58.) | (waist.p[:, 2] < 985.)    # not the hanging hair
    bare[ids[~worn & zone]] = 1
    bare[(z > 1220.) & (z < 1350.) & (y > 8.) & (abs(x) < 143.) & ~metal] = 2
    # Some loose locks are marked as skin in the approved mask. They hang clear
    # of the back, or have the equal green and blue of the rose dye.
    rose = huayan_heal.skinness(s, approved['D'].astype(float)) < .5
    hair = (approved['MSK'][:, 0] < 60) & (y > 30.) | rose & (y > 40.)
    hair |= y > 62.+30.*huayan_weights.ease(1120., 1185., z)
    hair &= (z > 985.) & (z < 1330.) & ~metal
    bare[hair & (bare == 0)] = 3
    bare[s.mat == 3] = 0
    edits = changed[s.row, s.col] & mask[s.row, s.col] & np.isin(s.mat, [0, 3])
    counts = {name: int((edits & (bare == i)).sum()) for i, name in
              enumerate(('outfit', 'waist_skin', 'back_skin', 'loose_hair'))}
    check(counts['outfit'] == 0, 'Changed outfit texels', counts)
    protected = mask.copy()
    protected[s.row, s.col] = (bare == 0) & (mask[s.row, s.col]) & np.isin(s.mat, [0, 3])
    # Padding may follow a repaired chart for two texels.
    free, owned = np.zeros_like(mask), np.zeros_like(mask)
    free[s.row[bare > 0], s.col[bare > 0]] = True
    owned[s.row, s.col] = True
    hairline = np.zeros_like(mask)
    hairline[s.row[s.mat == 2], s.col[s.mat == 2]] = True
    protected &= owned | ~binary_dilation(free | hairline, iterations=3)
    check(protected.sum() > .75*mask.sum(), 'Too little of the outfit is protected')
    hashes = {}
    for suffix in old:
        name = 'T_HuaYan_Body_' + suffix + '.png'
        a, b = old[suffix][protected].tobytes(), new[suffix][protected].tobytes()
        check(a == b, 'Changed outfit RGB bytes', name)
        hashes[name] = hashlib.sha256(a).hexdigest()
    for family in ('Jewelry', 'HairCard'):
        for suffix in ('D', 'N', 'ORM'):
            name = f'T_HuaYan_{family}_{suffix}.png'
            check(checksum(SOURCE / name) == checksum(MAPS / name), 'Changed original map', name)
    return dict(triangles=int(selected.sum()), texels_per_map=int(mask.sum()),
                protected_texels=int(protected.sum()), changed_texels=counts,
                protected_rgb_sha256=hashes, unchanged_jewelry_and_hair_files=6)


def eyes():
    """Independently check the authored iris disks and swept liner in UV space."""
    y, x = np.indices((1024, 1024))
    iris = np.minimum(np.hypot(x-289, y-223), np.hypot(x-733, y-223)) <= 42.
    liner = (((x >= 171) & (x <= 243)) | ((x >= 785) & (x <= 847)))
    liner &= (y >= 184) & (y <= 240)
    hashes = {}
    for tag in ('D', 'N', 'ORM', 'MSK'):
        name = 'T_HuaYan_Body_' + tag + '.png'
        def chart(source):
            with Image.open(source / name) as sheet:
                tile = sheet.crop((2030,804,3054,1828)).transpose(Image.Transpose.ROTATE_90)
                return np.asarray(tile.convert('RGB'))
        actual = chart(MAPS)
        hashes[tag] = hashlib.sha256(actual[iris].tobytes()).hexdigest()
        if tag == 'D':
            original, colour = chart(SOURCE), actual
        elif tag == 'MSK':
            wet = actual[...,1]
            with Image.open(MAPS / name) as sheet:
                tile = sheet.crop((2030,804,3054,1828)).transpose(Image.Transpose.ROTATE_90)
                specular = np.asarray(tile.getchannel('A')) / 510.
        elif tag == 'ORM':
            rough = actual[...,1] / 255.
        else:
            slope = actual.astype(float) - 127.5

    # Compare pigment in corresponding parts of each eye. The area covered by
    # tear film intentionally differs. A painted white catchlight stays lit in
    # back light, so the iris must hold none. It must have a wet, curved lens
    # that makes a real one instead.
    samples = []
    for cx, side in ((289,-1), (733,1)):
        vx = side * (x - cx)
        amber = (abs(vx)<6) & (y>=245) & (y<=252)
        ink = (vx>63) & (vx<85) & (y>206) & (y<220)
        def med(img, area):
            return np.median(img[area], axis=0)
        gold, lit = med(original,amber), med(colour,amber)
        h0,s0,v0 = rgb_to_hsv(*(gold/255))
        h,s,v = rgb_to_hsv(*(lit/255))
        hue_error = 360*min(abs(h-h0),1.-abs(h-h0))
        check(hue_error < 2. and abs(s-s0)<.06 and .76<v/v0<1.15, 'Amber pigment',cx)
        diff = abs(med(original,ink)-med(colour,ink))
        check(diff.max()<=8, 'Upper liner pigment',cx)
        pupil = (abs(vx)<5) & (y>=221) & (y<=229)
        disk = (np.hypot(x-cx, y-223) < 37.) & (y > 207)
        check(med(colour,pupil).max()<50 and colour[disk].min(axis=1).max()<110,
              'Pupil or painted catchlight',cx)
        lens = (y>=217) & (y<=237) & (abs(vx)<30)
        tilt = [np.median(slope[lens & (abs(x-cx-k)<3)], axis=0) for k in (-22,22)]
        bulge = float(np.degrees(np.arccos(np.clip(tilt[0]@tilt[1]/np.prod(
            [np.linalg.norm(q) for q in tilt]),-1.,1.))))
        check(specular[lens].min()>.45 and rough[lens].max()<.15 and 4.<bulge<20.,
              'Lens has no live highlight',cx,bulge)
        check(wet[221:231,cx-5:cx+6].min()>245 and wet[306:316,cx-5:cx+6].max()<10,
              'Tear film position',cx)
        samples.append(dict(centre=[cx,223], source_amber_rgb=gold.tolist(),
                            amber_rgb=lit.tolist(), hue_delta_degrees=round(hue_error,3),
                            liner_median_rgb_delta=diff.tolist(),
                            brightest_iris_minimum_channel=int(colour[disk].min(axis=1).max()),
                            specular=round(float(np.median(specular[lens])),3),
                            roughness=round(float(np.median(rough[lens])),3),
                            lens_curve_degrees=round(bulge,1)))
    return dict(iris_texels_per_map=int(iris.sum()), liner_base_texels=int(liner.sum()),
                iris_rgb_sha256=hashes, liner_rgb_sha256=hashlib.sha256(colour[liner].tobytes()).hexdigest(),
                samples=samples, palette_passed=True)


def surfaces(doc, buf):
    maps = {p.stem: p for p in MAPS.glob('*.png')}
    check(len(maps) == 10, 'Unexpected staged maps')
    maps.update({p.stem: p for p in TEX.glob('T_SJ_Damask_*.png')})
    images = doc['images']
    check(len(images) == 13 and {im['name'] for im in images} == maps.keys(), 'Embedded image set')
    for im in images:
        path = maps[im['name']]
        view = doc['bufferViews'][im['bufferView']]
        offset = view.get('byteOffset', 0)
        payload = buf[offset:offset + view['byteLength']]
        check('uri' not in im and im['mimeType'] == 'image/png'
              and hashlib.sha256(payload).hexdigest() == checksum(path), 'Embedded image', path)
        with Image.open(path) as image:
            if path.stem.endswith(('HairCard_D', 'Body_MSK')):
                check('A' in image.getbands(), 'Missing alpha', path)
            image.verify()

    def texture(ref):
        return images[doc['textures'][ref['index']]['source']]['name']

    check(len(doc['materials']) == 4 and {m['name'] for m in doc['materials']} == SLOTS.keys(),
          'Unexpected material slots')
    for mat in doc['materials']:
        base = SLOTS[mat['name']]
        pbr = mat['pbrMetallicRoughness']
        check(texture(pbr['baseColorTexture']) == base + '_D'
              and texture(mat['normalTexture']) == base + '_N'
              and texture(pbr['metallicRoughnessTexture']) == texture(mat['occlusionTexture'])
              == base + '_ORM', 'PBR assignments', base)
        if base.endswith('_Body'):
            spec = mat['extensions']['KHR_materials_specular']
            check(texture(spec['specularTexture']) == base + '_MSK', 'Specular mask')
        if base.endswith('_HairCard'):
            check(mat['alphaMode'] == 'MASK' and mat['doubleSided'], 'Hair cutouts')


def jaw_surface(pos, idx, uv):
    """Check the repaired silhouette and neck triangle on the exported body."""
    xyz = pos[:, [0,2,1]] * [1000.,-1000.,1000.]
    tip = xyz[(abs(xyz[:,1]+53.98)<.05) & (abs(xyz[:,2]-1431.89)<.05) & (xyz[:,0]<-40.)]
    check(len(tip) and np.all(abs(tip[:,0]+50.) < .5), 'Protruding jaw corner')
    faces = xyz[idx]
    # Anchor at the two fixed neck corners. A UV seam can split vertices.
    edge = np.array([[-41.39,-27.88,1417.76],[-41.67,-31.04,1421.34]])
    pair = np.ones(len(faces),dtype=bool)
    for point in edge:
        pair &= (np.linalg.norm(faces-point,axis=2)<.05).any(axis=1)
    check(pair.sum()==2, 'Missing neck seam')
    apex = (np.linalg.norm(faces-[-40.57,-30.83,1418.04],axis=2)<.1).any(axis=1)
    check((pair & apex).sum()==1, 'Folded neck corner')
    face = np.flatnonzero(pair & apex)[0]
    shared = np.zeros(idx.shape, dtype=bool)
    for point in faces[face]:
        shared |= (faces==point).all(2)
    ring = shared.sum(1)==2
    a,b,c = faces.transpose(1,0,2)
    n = np.cross(b-a,c-a)
    n /= np.maximum(1.e-12,np.linalg.norm(n,axis=1,keepdims=True))
    angles = np.rad2deg(np.arccos(np.clip(n[ring]@n[face],-1.,1.)))
    check(len(angles)==3 and angles.max()<15. and n[face,0]<-.8, 'Neck normal discontinuity')
    a,b,c = uv[idx[face]]*4096.
    area = abs(np.linalg.det(np.stack((b-a,c-a))))*.5
    check(area>10., 'Collapsed neck UV')
    return dict(jaw_x_mm=round(float(tip[0,0]),4), neck_max_angle_deg=round(float(angles.max()),3),
                neck_triangle_area_texels=round(float(area),2))


def inspect_glb(path, summary):
    data = path.read_bytes()
    magic, version, length, size, tag = struct.unpack_from('<4sIII4s', data)
    check((magic, version, length, tag) == (b'glTF', 2, len(data), b'JSON'), 'GLB header')
    doc = json.loads(data[20:20+size])
    buf = memoryview(data)[28+size:]
    check(struct.unpack_from('<I4s', data, 20+size) == (len(buf), b'BIN\0')
          and len(doc['buffers']) == 1 and 'uri' not in doc['buffers'][0], 'GLB binary')
    check(not WEAPON.search(data[20:20+size]), 'Weapon reference in GLB')
    surfaces(doc, buf)

    def array(index):
        entry = doc['accessors'][index]
        view = doc['bufferViews'][entry['bufferView']]
        offset = view.get('byteOffset', 0) + entry.get('byteOffset', 0)
        dtype = np.dtype({5121: 'u1', 5123: '<u2', 5125: '<u4', 5126: '<f4'}[entry['componentType']])
        dim = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}[entry['type']]
        stride = view.get('byteStride', dtype.itemsize * dim)
        raw = np.ndarray((entry['count'], dim), dtype, buf, offset, (stride, dtype.itemsize))
        return raw / np.iinfo(dtype).max if entry.get('normalized') else raw

    skin, = doc['skins']
    names = [doc['nodes'][j]['name'] for j in skin['joints']]
    matrices = array(skin['inverseBindMatrices']).reshape(-1, 4, 4)
    check(len(names) == len(set(names)) == len(matrices) == summary['bones'] == 89
          and {'root', 'head', 'pelvis'} <= set(names) and np.isfinite(matrices).all()
          and np.allclose(np.linalg.det(matrices), 1., atol=1.e-4), 'Invalid bind data')
    nodes = [n for n in doc['nodes'] if 'mesh' in n]
    check(len(nodes) == len(doc['meshes']) == 2 and {n['mesh'] for n in nodes} == {0, 1}
          and {n['name'] for n in nodes} == summary['meshes'].keys() == {'BodyClean', 'HuaYan_Lashes'},
          'Unexpected mesh nodes')
    points, triangles, error = [], {}, 0.
    body_points = []
    for node in nodes:
        name = node['name']
        check(node['skin'] == 0, 'Unbound mesh', name)
        prims = doc['meshes'][node['mesh']]['primitives']
        expected = {'M_SJ_Damask'} if name == 'HuaYan_Lashes' else SLOTS.keys() - {'M_SJ_Damask'}
        check({doc['materials'][p['material']]['name'] for p in prims} == expected, 'Slots', name)
        triangles[name] = 0
        for prim in prims:
            attrs = {k: array(v) for k, v in prim['attributes'].items()}
            pos = attrs['POSITION']
            check(all(len(x) == len(pos) and np.isfinite(x).all() for x in attrs.values()),
                  'Invalid attribute', name)
            idx = array(prim['indices']).reshape(-1, 3)
            check(prim.get('mode', 4) == 4 and idx.max() < len(pos), 'Bad index', name)
            weights, joints = attrs['WEIGHTS_0'], attrs['JOINTS_0']
            error = max(error, float(abs(weights.sum(axis=1) - 1.).max()))
            check(weights.shape == joints.shape == (len(pos), 4) and weights.min() >= 0
                  and joints.max() < 89 and error < 1.e-5 and 'WEIGHTS_1' not in attrs,
                  'Invalid skin weights', name)
            if name == 'HuaYan_Lashes':
                # The 110 lashes have a fixed dark silk dye. Isolate them
                # from the rose hair sharing the same material and skin.
                lash = np.all(np.isclose(attrs['COLOR_0'][:, :3],
                                         [.03189,.01228,.01161],atol=.00005),axis=1)
                check(lash[idx].all(axis=1).sum() == 3080 and not np.ptp(lash[idx].astype(int),axis=1).any()
                      and np.all(abs(pos[lash, 0]) < .052)
                      and np.all(abs(pos[lash, 1] - 1.493) < .012)
                      and np.all(abs(pos[lash, 2] - .11) < .013), 'Lash placement')
                check((~lash).any() and pos[:, 1].min() > 1.35 and abs(pos[:, 0]).max() < .112
                      and (joints[weights > 0] == names.index('head')).all(), 'Detached hair or lashes')
            points.append(pos)
            if name == 'BodyClean':
                body_points.append(pos)
                if doc['materials'][prim['material']]['name']=='M_SJ_HuaYan_Body':
                    jaw = jaw_surface(pos,idx,attrs['TEXCOORD_0'])
            triangles[name] += len(idx)
        check(triangles[name] == summary['meshes'][name]['triangles'], 'Triangle count', name)
    check(sum(triangles.values()) == summary['triangles'], 'Triangle total')
    xyz = np.vstack(points)
    bounds = np.array([xyz.min(axis=0), xyz.max(axis=0)], dtype=float)
    body = np.vstack(body_points)
    expected = [[-.493227, 0, -.170286], [.493266, summary['height'], .170384]]
    check(np.allclose([body.min(axis=0),body.max(axis=0)],expected,atol=.0005),
          'Changed body bounds',bounds)
    # The highest crown wisps sit 2.02 mm above the original hair mass.
    check(np.isclose(bounds[1,1]-summary['height'],.002024,atol=.0001),
          'Unexpected flyaway height', bounds)
    return dict(triangles=triangles, jaw=jaw, bounds_metres_y_up=bounds.round(6).tolist(),
                max_weight_error=error, joints=len(names), embedded_images=len(doc['images']))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--report', action='store_true')
    ap.add_argument('--chains', type=Path, metavar='MAPS', help='check only the painted jewelry in a map folder')
    args = ap.parse_args()
    if args.chains:
        print(json.dumps(chains(args.chains), indent=2))
        return
    blend = DEST / (NAME + '.blend')
    glb = EXPORT / (NAME + '.glb')
    fbx = EXPORT / (NAME + '.fbx')
    for base in (DEST, EXPORT):
        check(not any(WEAPON.search(p.name.encode()) for p in base.rglob('*')), 'Weapon asset', base)
    with blend.open('rb') as file:
        check(b'BLENDER' in file.read(64), 'Blender signature')
    binary = fbx.read_bytes()
    check(binary.startswith(b'Kaydara FBX Binary') and not WEAPON.search(binary)
          and all(s.encode() in binary for s in [*SLOTS, 'BodyClean', 'HuaYan_Lashes']), 'FBX assets')
    summary = load(DEST / 'summary.json')
    check(summary['asset'] == NAME and summary['name'] == 'Hua Yan'
          and abs(summary['height'] - 1.680074) < .0001, 'Incorrect summary')
    validation, = load(DEST / 'khronos.json')['files']
    check(validation['file'] == glb.name and validation['sha256'] == checksum(glb)
          and validation['errors'] == validation['warnings'] == 0,
          'Khronos validation failed')
    saved = WORK / 'huayan/comparison.json'
    hashes = {p.name: checksum(p) for p in (blend, glb, fbx)}
    if saved.exists() or args.report:
        native = load(saved)
    else:
        archived = load(REPORT)
        check(hashes == archived['sha256'], 'Native comparison is stale')
        native = archived['native']
    check(native['passed'] and not native['errors'] and native['changed_outfit_uvs'] == 0
          and native['changed_slots'] == 0 and native['max_outfit_delta_m'] <= 1.e-6
          and native['max_outfit_normal_degrees'] <= .5
          and native['changed_head_vertices'] > 0 and native['joints'] == summary['bones']
          and native['vertex_counts'] == [60669, summary['meshes']['BodyClean']['vertices']],
          'Native comparison failed')
    # Weights may differ only on the listed bones, inside the listed boxes and
    # limits. The original weights must fail the same poses the delivery passes.
    regions = native['weight_regions']
    check(regions.keys() == huayan_weights.REGIONS.keys() and native['weights_outside_regions'] == 0
          and all(r['max_exchange'] <= huayan_weights.REGIONS[k]['limit']+1.e-6
                  and r['other_bones'] <= .012 for k, r in regions.items())
          and sum(r['vertices'] for r in regions.values()) == native['changed_weights'],
          'Skin weight changes')
    check(not huayan_pose.faults(native['poses']['repaired'])
          and huayan_pose.control(native['poses']['original']), 'Torn skin in motion')
    for fmt in ('glb','fbx'):
        for label, metrics in summary['meshes'].items():
            imported = native['round_trips'][fmt][label]
            check(imported['triangles'] == metrics['triangles'] and imported['max_vertex_error_mm'] < .01,
                  'Bind surface mismatch',fmt,label)
    result = dict(asset=NAME, sha256=hashes, native=native, khronos=validation,
                  glb=inspect_glb(glb, summary), outfit=outfit(), painted_jewelry=chains(), eyes=eyes(), passed=True)
    if args.report:
        REPORT.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
