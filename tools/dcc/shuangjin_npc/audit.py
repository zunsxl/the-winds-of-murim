"""Check the delivered files without launching Blender or Unreal Engine."""
import argparse
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re
import struct

import numpy as np
from PIL import Image

from roster import PEOPLE, DISTRICTS


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
WORK = ROOT / 'Saved' / 'ShuangjinNPC'
ART = ROOT / 'ArtSource' / 'Characters' / 'Shuangjin'
STAGE = ROOT / 'Staging' / 'Characters' / 'Shuangjin'
TEX = STAGE / 'Textures'
MANIFEST = ART / 'files.sha256'


MOTION = ('rest', 'idle', 'walk', 'stride_l', 'stride_r', 'reach', 'elbow',
          'crouch', 'twist', 'overhead', 'flexed')
# Share of body edges pulled past twice their bind length, in percent. Arms
# overhead still pull at some garments and need cloth simulation, so that pose
# must be measured but has no limit.
STRETCH = dict.fromkeys(MOTION, .2) | {'stride_l': .7, 'stride_r': .7, 'overhead': 100.}


def check(condition, *reason):
    if not condition:
        raise ValueError(' '.join(map(str, reason)))


@lru_cache(maxsize=None)
def checksum(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def read(label):
    return json.loads((ART / f'{label}.json').read_text(encoding='utf-8'))


def ledger(sources):
    log = read('ledger')
    selected = log['residents']
    studies = selected + log['superseded_studies']
    check(len(selected) == 24 and len(studies) == 26, 'Unexpected number of studies')
    for k in ('source', 'model', 'task', 'export_task', 'export', 'source_glb_sha256'):
        check(len({r[k] for r in studies}) == len(studies), 'Repeated', k)
    check(sum(r['estimated_credits'] for r in studies) == log['estimated_credits']
          <= log['credit_limit'] == 1500, 'Credit totals')
    for row, p in zip(selected, PEOPLE):
        check(row['asset'] == p.stem and row['occupation'] == p.role
              and row['source'] == f'sj{p.i:02d}v{p.version}', 'Source mapping', p.stem)
    hero = read('HuaYan/ledger')
    reference = ART.parent / 'CHAR_PeachVale_HuaYan'
    base = json.loads((reference/'ledger.json').read_text(encoding='utf8'))['assets']['body']
    check(hero['credit_limit']==200 and hero['estimated_credits']==10
          and hero['source_model']==base['model_id']
          and hero['source_task']==base['task_id'], 'Hua Yan source and budget')
    for label, digest in hero['original_sha256'].items():
        check(checksum(reference/label)==digest,'Hua Yan reference changed',label)
    if sources:
        raw = WORK/'huayan/upscale.glb'
        check(checksum(raw)==hero['source_glb_sha256'] and raw.stat().st_size==hero['bytes'],
              'Hua Yan upscale checksum')
        for r in studies:
            raw = WORK / 'tripo' / (r['source'] + '.glb')
            check(checksum(raw) == r['source_glb_sha256'], 'Source checksum', raw)


def glb(person, report, maps):
    path = STAGE / 'GLB' / (person.stem + '.glb')
    data = path.read_bytes()
    magic, version, length, n, tag = struct.unpack_from('<4sIII4s', data)
    check((magic, version, length, tag) == (b'glTF', 2, len(data), b'JSON'), 'GLB header', path)
    doc = json.loads(data[20:20+n])
    buf = memoryview(data)[28+n:]
    check(struct.unpack_from('<I4s', data, 20+n) == (len(buf), b'BIN\x00'), 'GLB binary', path)
    check(all('uri' not in item for item in doc['images'] + doc['buffers']), 'External link', path)
    check(len(doc['skins']) == 1 and len(doc['skins'][0]['joints']) == 89, 'Skin', path)
    check(doc['asset']['extras']['resident'] == person.role, 'GLB subject', path)
    check(sorted(m['name'] for m in doc['materials']) == report['materials'], 'Slots', path)
    for item in doc['images']:
        view = doc['bufferViews'][item['bufferView']]
        start = view.get('byteOffset', 0)
        digest = hashlib.sha256(buf[start:start+view['byteLength']]).hexdigest()
        check(digest == checksum(maps[item['name']]), 'Embedded map', item['name'], path)

    def array(index):
        a = doc['accessors'][index]
        view = doc['bufferViews'][a['bufferView']]
        offset = view.get('byteOffset', 0) + a.get('byteOffset', 0)
        dtype = np.dtype({5121: 'u1', 5123: '<u2', 5125: '<u4', 5126: '<f4'}[a['componentType']])
        dim = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}[a['type']]
        stride = view.get('byteStride', dtype.itemsize * dim)
        return np.ndarray((a['count'], dim), dtype, buf, offset, (stride, dtype.itemsize))

    def texture(info):
        return doc['images'][doc['textures'][info['index']]['source']]['name']

    total = 0
    for mesh in doc['meshes']:
        for prim in mesh['primitives']:
            attrs = {k: array(v) for k, v in prim['attributes'].items()}
            mat = doc['materials'][prim['material']]
            name = mat['name']
            base = name.replace('M_SJ_', 'T_SJ_')
            pbr = mat['pbrMetallicRoughness']
            if name.endswith('_Face'):
                face = report['face']
                check(doc['accessors'][prim['indices']]['count'] == 3*face['triangles']
                      == 3*face['source_triangles'], 'Lost facial detail', name)
                head = [doc['nodes'][j]['name'] for j in doc['skins'][0]['joints']].index('head')
                check(np.all(attrs['JOINTS_0'][attrs['WEIGHTS_0'] > 0.] == head),
                      'Facial distortion from non-head weights', name)
                spec = mat['extensions']['KHR_materials_specular']
                check(texture(spec['specularTexture']) == base + '_MSK'
                      and spec['specularFactor'] == .606, 'Eye response', path)
            if name == 'M_SJ_Fibres':
                check(texture(pbr['baseColorTexture']) == base + '_DA'
                      and mat['alphaMode'] == 'MASK' and mat['doubleSided'], 'Cutouts', path)
            else:
                check(texture(pbr['baseColorTexture']) == base + '_D'
                      and texture(pbr['metallicRoughnessTexture']) == base + '_ORM'
                      and texture(mat['occlusionTexture']) == base + '_ORM'
                      and texture(mat['normalTexture']) == base + '_N', 'PBR channels', path, name)
            if not mesh['name'].endswith('_Body'):
                check('COLOR_0' in attrs, 'Missing vertex dye', path, name)
            check(all(np.isfinite(a).all() for a in attrs.values()), 'Invalid vertex', path, name)
            normal, tangent = attrs['NORMAL'], attrs['TANGENT']
            check(np.allclose(np.linalg.norm(normal, axis=1), 1., atol=1e-5)
                  and np.allclose(np.linalg.norm(tangent[:, :3], axis=1), 1., atol=1e-5)
                  and np.all(np.abs(tangent[:, 3]) == 1.)
                  and np.max(np.abs((normal * tangent[:, :3]).sum(axis=1))) < 1e-4,
                  'Tangent frame', path, name)
            weights = attrs['WEIGHTS_0']
            check(weights.shape[1] == 4 and weights.min() >= 0
                  and np.max(np.abs(weights.sum(axis=1) - 1.)) < 1e-6
                  and attrs['JOINTS_0'].max() < 89, 'Skin weights', path, name)
            idx = array(prim['indices']).reshape(-1, 3)
            total += len(idx)
            uv = attrs['TEXCOORD_0'][idx].astype('f8')
            a, b = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]
            collapsed = np.count_nonzero(a[:, 0]*b[:, 1] == a[:, 1]*b[:, 0])
            check(not collapsed, 'Collapsed UV triangles', collapsed, name, path)
    check(total == report['triangles'], 'Triangle count', path)
    return checksum(path)


def inspect_exports():
    expected = {p.stem for p in PEOPLE}
    for directory, ext in [(ART / 'rig', '.blend'), (STAGE / 'GLB', '.glb')] + [
            (STAGE / level, '.fbx') for level in ('FBX', 'LOD1', 'LOD2')]:
        check({f.stem for f in directory.glob('*'+ext)} == expected, 'File set', directory)
    maps = {t.stem: t for t in TEX.rglob('*.png')}
    check(len(maps) == len(list(TEX.rglob('*.png'))) == 208, 'Texture library')
    for label, source in maps.items():
        with Image.open(source) as im:
            choices = (512,) if source.parent == TEX else (2048, 4096) if label.endswith('_D') else (2048,)
            if '_Face_' in label:
                choices = (2048,)
                if label.endswith('_MSK'):
                    check('A' in im.getbands(), 'Missing facial reflectance', source)
            if label.endswith('_DA'):
                choices = (2048,)
                check('A' in im.getbands(), 'Alpha', source)
            check(im.width == im.height and im.width in choices, 'Texture dimensions', source, im.size)
            im.verify()
    alignment = read('retarget')['residents']
    check([r['asset'] for r in alignment] == [p.stem for p in PEOPLE], 'Retarget set')
    for row in alignment:
        check(row['check']['wrist_difference_mm'] <= 5.
              and row['check']['stretched_percent'] <= .2, 'Retarget pose', row['asset'])
    reports = read('validation')
    budgets = read('levels')
    khronos = read('khronos')['files']
    grooming = read('hair')
    cards = grooming['residents']
    for field in ('strips','triangles'):
        check(sum(item[field] for item in cards) == grooming[field], 'Hair count mismatch',field)
    for rows in (reports, budgets, khronos, cards):
        check(len(rows) == len(PEOPLE) == 24, 'Incomplete validation')
    digests = set()
    for p, r, l, k in zip(PEOPLE, reports, budgets, khronos):
        check(p.stem == r['asset'] == l['asset'] == Path(k['file']).stem, 'Order', p.stem)
        check(not (k['warnings'] or k['errors']), 'Validator issues', p.stem)
        check(r['face']['linear_density'] > 1 and r['face']['chart_resolution'] == 2048 and r['face']['head_vertices'] > 0
              and 'M_SJ_' + p.key + '_Face' in r['materials'], 'Face detail', p.stem)
        b = r['parts']['Body']
        check(b['weights']['twists'] == 16 and not (b['open_edges'] or b['overfull_edges']
              or b['degenerate']) and r['joints'] == 89, 'Topology', p.stem)
        check(not r['idle_hand_intersections'] and not any(any(x) for x in
              r['hand_self_intersections'].values()) and max(r['sole_error_mm']) <= .1
              and len(r['bend_test']) == 3, 'Pose', p.stem)
        motion = r['motion_test']
        check(set(motion['poses']) == set(MOTION) and motion['opposite_leg'] <= .02,
              'Motion test', p.stem)
        for pose, row in motion['poses'].items():
            check(row['stretched_percent'] <= STRETCH[pose], 'Stretched skin', pose, p.stem)
        check(r['triangles'] > l['LOD1']['triangles'] > l['LOD2']['triangles'] > 0,
              'LOD budgets', p.stem)
        for level in ('FBX', 'LOD1', 'LOD2'):
            with (STAGE / level / (p.stem + '.fbx')).open('rb') as f:
                check(f.read(18) == b'Kaydara FBX Binary', 'FBX header', level, p.stem)
            if level != 'FBX':
                check(l[level]['joints'] == 89 and not l[level]['idle_hand_intersections']
                      and l[level]['max_body_bounds_change_mm'] < 2., 'LOD', level, p.stem)
        digest = glb(p,r,maps)
        check(digest == k['sha256'], 'Stale Khronos report', p.stem)
        hair = cards[p.i-1]
        check(hair['asset']==p.stem and hair['sha256']==digest and hair['strips']>0
              and 0<hair['triangles']<=r['parts']['Fibres']['triangles']
              and hair['max_influences']<=4 and hair['max_root_mm']<1.
              and not hair['reversed_normals'] and not hair['warnings'],
              'Check hair geometry and refresh hair.json',p.stem)
        digests.add(digest)
    check(len(digests) == 24, 'Duplicate exported bodies')
    return maps, reports, budgets


def inspect_unreal(maps, reports, budgets):
    verified = read('unreal')
    check(verified['validation'] == 'verified' and len(verified['residents']) == len(PEOPLE),
          'Incomplete Unreal verification')
    check(set(maps) == {t for group in verified['textures'].values() for t in group}, 'UE maps')
    from captures import validate
    validate(read('previews/engine/captures'),verified['engine'],'webp',ART/'previews/engine')
    guest = read('HuaYan/unreal')
    row, = guest['residents']
    full_height = read('HuaYan/verification')['glb']['bounds_metres_y_up'][1][1]
    check(guest['engine'] == verified['engine'] and guest['validation'] == 'reopened'
          and row['asset']==row['mesh']=='SK_HuaYan_Shuangjin'
          and row['joints']==89 and row['lods']==1 and row['twists']==16
          and row['root']=='root' and abs(row['bounds_cm'][2]-100*full_height)<.01
          and set(row['material_slots'])==guest['textures'].keys()
          and len(row['material_slots'])==4 and sorted(row['section_slots'][0])==list(range(4)),
          'Hua Yan Unreal validation')
    expected = {p.stem for p in (STAGE/'HuaYan/Textures').glob('*.png')}
    expected.update(p.stem for p in TEX.glob('T_SJ_Damask_*.png'))
    check(expected == {t for group in guest['textures'].values() for t in group},
          'Hua Yan Unreal texture references')
    posed = read('poses')
    check([r['asset'] for r in posed] == [p.stem for p in PEOPLE], 'UE sample set')
    for row in posed:
        check(row['joints'] == 89 and row['max_joint_error_mm'] <= 1., 'UE pose', row['asset'])
    for row, report, levels in zip(verified['residents'], reports, budgets):
        name = row['asset']
        slots = row['material_slots']
        check(name == row['mesh'] == report['asset'] and row['joints'] == 89
              and row['root'] == 'root' and row['twists'] == 16 and row['lods'] == 3
              and row['vertex_colours'] and len(row['section_slots']) == 3, 'UE mesh', name)
        check(row['bounds_cm'][2] >= 100*report['height_m']-.1
              and abs(row['centre_cm'][2] - .5*row['bounds_cm'][2]) < .1, 'UE scale', name)
        check(sorted(slots) == report['materials'], 'UE slots', name)
        for indices, lod in zip(row['section_slots'], [report, levels['LOD1'], levels['LOD2']]):
            check(sorted(slots[i] for i in indices) == lod['materials'], 'UE sections', name)


def gallery(reports, budgets):
    page = (ART / 'index.html').read_text(encoding='utf-8')
    cast = json.loads(re.search(r'const people = (\[.*?\]);', page, re.S)[1])
    check(len(cast) == 24 and (ART / 'Shuangjin.blend').is_file(), 'Missing catalogue')
    check('const engineFaces = true;' in page and 'previews/engine/face_' in page,
          'Unreal portraits missing from gallery')
    prior = [ART / 'previews' / f'{i:02d}' / 'previous.webp' for i in range(1,26)]
    if any(p.exists() for p in prior):
        check('const priorFaces = true;' in page, 'Missing face comparison control')
        unique_prior = set()
        for p in prior:
            with Image.open(p) as im:
                check(im.size == (1600,1600) and im.mode == 'RGBA', 'Prior frame', p)
                im.load()
            digest = checksum(p)
            check(digest != checksum(p.with_name('detail.webp')), 'Identical versions', p)
            unique_prior.add(digest)
        check(len(unique_prior) == len(prior), 'Prior close-up duplicated')
        print('25 paired face close-ups verified')
    before_hair = [ART / 'previews' / f'{i:02d}' / ('prior_'+name+'.webp')
                   for i in range(1,26) for name in ('hair','hair_side','hair_back')]
    if any(p.exists() for p in before_hair):
        check('const priorHair = true;' in page, 'Missing hair comparison control')
        seen = set()
        for frame in before_hair:
            with Image.open(frame) as im:
                check(im.size == (1440,1440) and im.mode == 'RGBA','Prior hair frame',frame)
                im.load()
            digest = checksum(frame)
            check(digest != checksum(frame.with_name(frame.name[6:])), 'Identical hair versions',frame)
            seen.add(digest)
        check(len(seen) == len(before_hair),'Repeated prior hair view')
        print('75 paired hair close-ups verified')
    guest = json.loads(re.search(r'const hero = (\{.*?\});',page,re.S)[1])
    stats = json.loads((ART / 'HuaYan/summary.json').read_text(encoding='utf8'))
    check(guest['comparison'] and guest['role']=='Hua Yan' and guest['id']=='25'
          and guest['stem']==stats['asset'] and guest['triangles']==[stats['triangles']]
          and guest['bones']==stats['bones']==89, 'Hero record')
    unique = set()
    for frame in [f'{a:03d}' for a in range(0,360,30)]+['portrait','original','detail','hair','hair_side','hair_back']:
        file = ART / 'previews/25' / (frame+'.webp')
        size = (960,1440) if frame.isdigit() else (1600,1600) if frame=='detail' else (1440,1440)
        with Image.open(file) as im:
            check(im.size == size and im.mode == 'RGBA','Hero review image',file)
            im.load()
        unique.add(checksum(file))
    check(len(unique)==18,'Repeated hero frame')
    report = json.loads((ART / 'HuaYan/verification.json').read_text(encoding='utf8'))
    check(report['passed'] and report['native']['passed'] and report['eyes']['iris_texels_per_map'] == 11050
          and report['eyes']['liner_base_texels'] == 7752 and report['eyes']['palette_passed']
          and len(report['eyes']['samples']) == 2, 'Hua Yan checks')
    for filename,digest in report['sha256'].items():
        root = ART if filename.endswith('.blend') else STAGE
        check(checksum(root / 'HuaYan' / filename)==digest,'Stale hero report',filename)
    for url in re.findall(r'(?:href|src)="([^"]+)"', page):
        check(url.startswith('#') or (ART / url).is_file(), 'Missing reference', url)
    check("const fileRoot = '../../../Staging/Characters/Shuangjin/'" in page, 'Export path')
    previews = ART / 'previews'
    for name in ('lineup', 'portraits', 'equipment'):
        with Image.open(previews / (name + '.png')) as im:
            check(im.width >= 2900, 'Sheet', name)
            im.verify()
    for i, district in enumerate(DISTRICTS, 1):
        with Image.open(previews / f'D{i}.webp') as im:
            check(im.size == (2048, 1152) and district in page, 'District', district)
            im.load()
    for entry, p, report, levels in zip(cast, PEOPLE, reports, budgets):
        counts = [item['triangles'] for item in (report, levels['LOD1'], levels['LOD2'])]
        check(entry['stem'] == p.stem and entry['id'] == f'{p.i:02d}'
              and entry['district'] == p.district and entry['triangles'] == counts
              and entry['role'] == p.role, 'Gallery record', p.stem)
        unique = set()
        for angle in [f'{a:03d}' for a in range(0, 360, 30)] + ['portrait','detail','hair','hair_side','hair_back']:
            file = previews / entry['id'] / (angle + '.webp')
            size = (1600, 1600) if angle == 'detail' else (1440, 1440) if not angle.isdigit() else (960, 1440)
            with Image.open(file) as im:
                check(im.size == size and 'A' in im.getbands(), 'Review image', file)
                im.load()
            unique.add(checksum(file))
        check(len(unique) == 17, 'Repeated frame', p.stem)


def manifest(write):
    files = sorted(p for tree in (ART, STAGE) for p in tree.rglob('*')
                   if p.is_file() and p != MANIFEST)
    table = ''.join(f'{checksum(p)}  {p.relative_to(ROOT).as_posix()}\n' for p in files)
    if write:
        MANIFEST.write_text(table, encoding='utf8', newline='\n')
    else:
        check(table == MANIFEST.read_text(encoding='utf8'), 'Package changed since checksums were written')
    print(f'{len(files)} files, {sum(p.stat().st_size for p in files) / (1024**3):.2f} GiB')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--sources', action='store_true', help='Also check the 26 resident studies and the separate Hua Yan texture study')
    ap.add_argument('--models-only', action='store_true', help='Skip gallery, engine reports and checksums')
    ap.add_argument('--write-manifest', action='store_true', help='Record a new set of checksums after testing')
    args = ap.parse_args()
    ledger(args.sources)
    maps, reports, budgets = inspect_exports()
    print('24 characters, 24 self-contained GLBs, 72 FBX files and 208 maps verified')
    if not args.models_only:
        inspect_unreal(maps, reports, budgets)
        gallery(reports, budgets)
        print('Hua Yan, Unreal slots, directory links, district sheets, 426 current individual Blender images and 43 Unreal views verified')
        manifest(args.write_manifest)


if __name__ == '__main__':
    main()
