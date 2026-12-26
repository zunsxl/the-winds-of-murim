"""Read-only Hua Yan delivery audit. Use --report to archive the native comparison."""
import argparse
from colorsys import rgb_to_hsv
import hashlib
import json
import re
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.dont_write_bytecode = True
from audit import ART, STAGE, TEX, WORK, check, checksum
import huayan_source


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


def outfit():
    # Rasterize from the approved GLB, independent of the delivered UVs.
    # Include the gold trim and cloth sharing the skin atlas below the neck.
    ref = huayan_source.read()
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
    hashes = {}
    for suffix in ('D', 'N', 'ORM', 'MSK'):
        name = 'T_HuaYan_Body_' + suffix + '.png'
        with Image.open(SOURCE / name) as old, Image.open(MAPS / name) as new:
            check(old.size == new.size == canvas.size, 'Atlas size', name)
            # MSK carries an additional specular channel in the new delivery.
            a = np.asarray(old.convert('RGB'))[mask].tobytes()
            b = np.asarray(new.convert('RGB'))[mask].tobytes()
            check(a == b, 'Changed outfit RGB bytes', name)
            hashes[name] = hashlib.sha256(a).hexdigest()
    for family in ('Jewelry', 'HairCard'):
        for suffix in ('D', 'N', 'ORM'):
            name = f'T_HuaYan_{family}_{suffix}.png'
            check(checksum(SOURCE / name) == checksum(MAPS / name), 'Changed original map', name)
    return dict(triangles=int(selected.sum()), texels_per_map=int(mask.sum()),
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

    # Compare pigment in corresponding parts of each eye. The shape of the
    # reflection and the area covered by tear film intentionally differ.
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
        glint = (abs(x-cx+9)<3) & (abs(y-218)<3)
        check(med(colour,pupil).max()<50 and med(colour,glint).min()>210,
              'Pupil or catchlight',cx)
        check(wet[221:231,cx-5:cx+6].min()>245 and wet[306:316,cx-5:cx+6].max()<10,
              'Tear film position',cx)
        samples.append(dict(centre=[cx,223], source_amber_rgb=gold.tolist(),
                            amber_rgb=lit.tolist(), hue_delta_degrees=round(hue_error,3),
                            liner_median_rgb_delta=diff.tolist()))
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
    args = ap.parse_args()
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
    check(native['passed'] and not native['errors'] and native['changed_outfit_weights'] == 0
          and not any(native['changed_outfit_uvs'].values()) and native['max_outfit_delta_m'] <= 1.e-6
          and native['changed_head_vertices'] > 0 and native['joints'] == summary['bones']
          and native['vertex_counts'] == [summary['meshes']['BodyClean']['vertices']]*2,
          'Native comparison failed')
    for fmt in ('glb','fbx'):
        for label, metrics in summary['meshes'].items():
            imported = native['round_trips'][fmt][label]
            check(imported['triangles'] == metrics['triangles'] and imported['max_vertex_error_mm'] < .01,
                  'Bind surface mismatch',fmt,label)
    result = dict(asset=NAME, sha256=hashes, native=native, khronos=validation,
                  glb=inspect_glb(glb, summary), outfit=outfit(), eyes=eyes(), passed=True)
    if args.report:
        REPORT.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
